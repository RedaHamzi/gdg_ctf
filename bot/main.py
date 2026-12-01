"""Out-of-process review worker.

Claims one queued URL at a time from the lab and opens it in a fresh browser
context. The signed-in browser state is a synthetic session cookie plus the
submitted session payload; nothing from the worker's own environment is shared
between visits. Every failure is reported without the payload.
"""

from __future__ import annotations

import json
import logging
import os
import re
import sys
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable
from urllib.parse import unquote, urlsplit

import jwt
import requests
from dotenv import load_dotenv
from playwright.sync_api import Browser, Error as PlaywrightError, sync_playwright
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

LOGGER = logging.getLogger("review-worker")

DEFAULT_LAB_BASE_URL = "http://localhost:8080"
DEFAULT_COOKIE_NAME = "gdg_ctf"
USERNAME_PATTERN = re.compile(r"^[a-z0-9_]{3,20}$")
COOKIE_NAME_PATTERN = re.compile(r"^[A-Za-z0-9_]{1,64}$")
LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1"})
MAX_URL_LENGTH = 2000


@dataclass(frozen=True)
class Settings:
    lab_base_url: str
    bot_secret: str
    jwt_secret: str
    admin_user_id: int
    admin_username: str
    session_cookie_name: str
    poll_interval: float
    visit_timeout_ms: int


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"{name} is required")
    return value


def _positive_int(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = os.environ.get(name, str(default))
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise RuntimeError(f"{name} must be an integer") from None
    if not minimum <= value <= maximum:
        raise RuntimeError(f"{name} must be between {minimum} and {maximum}")
    return value


def load_settings() -> Settings:
    load_dotenv()

    base_url = os.environ.get("LAB_BASE_URL", DEFAULT_LAB_BASE_URL).strip().rstrip("/")
    parsed = urlsplit(base_url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise RuntimeError("LAB_BASE_URL must be an absolute http(s) URL")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise RuntimeError("LAB_BASE_URL must be a bare base URL")

    username = os.environ.get("ADMIN_USERNAME", "admin").strip().lower()
    if not USERNAME_PATTERN.fullmatch(username):
        raise RuntimeError("ADMIN_USERNAME must match [a-z0-9_]{3,20}")

    cookie_name = os.environ.get("SESSION_COOKIE_NAME", DEFAULT_COOKIE_NAME).strip()
    if not COOKIE_NAME_PATTERN.fullmatch(cookie_name):
        raise RuntimeError("SESSION_COOKIE_NAME is not a valid cookie name")

    poll_interval = _positive_int("BOT_POLL_INTERVAL", 2, 1, 60)
    visit_timeout_ms = _positive_int("BOT_VISIT_TIMEOUT_MS", 15000, 5000, 60000)

    return Settings(
        lab_base_url=base_url,
        bot_secret=_required("BOT_SECRET"),
        jwt_secret=_required("JWT_SECRET"),
        admin_user_id=_positive_int("ADMIN_USER_ID", 1, 1, 2**31 - 1),
        admin_username=username,
        session_cookie_name=cookie_name,
        poll_interval=float(poll_interval),
        visit_timeout_ms=visit_timeout_ms,
    )


def build_admin_token(settings: Settings) -> str:
    now = datetime.now(timezone.utc)
    claims = {
        "sub": settings.admin_user_id,
        "username": settings.admin_username,
        "iat": now,
        "exp": now + timedelta(hours=12),
        "jti": uuid.uuid4().hex,
    }
    return jwt.encode(claims, settings.jwt_secret, algorithm="HS256")


def session_cookie(
    settings: Settings, token: str, url: str | None = None
) -> dict[str, Any]:
    parsed = urlsplit(url or settings.lab_base_url)
    return {
        "name": settings.session_cookie_name,
        "value": token,
        "url": f"{parsed.scheme}://{parsed.netloc}/",
        "httpOnly": True,
        "secure": parsed.scheme == "https",
        "sameSite": "Lax",
    }


def allowed_hosts(settings: Settings) -> frozenset[str]:
    parsed = urlsplit(settings.lab_base_url)
    host = (parsed.hostname or "").lower()
    hosts = set(LOOPBACK_HOSTS) if host in LOOPBACK_HOSTS else set()
    if host:
        hosts.add(host)
    return frozenset(hosts)


def _has_dot_segments(path: str) -> bool:
    decoded = path.replace("\\", "/")
    for _ in range(5):
        next_decoded = unquote(decoded).replace("\\", "/")
        if next_decoded == decoded:
            break
        decoded = next_decoded
    else:
        return True
    return any(segment in (".", "..") for segment in decoded.split("/"))


def validate_visit_url(raw: object, settings: Settings) -> str:
    if not isinstance(raw, str):
        raise ValueError("visit URL is not text")
    url = raw.strip()
    if not url or len(url) > MAX_URL_LENGTH:
        raise ValueError("visit URL length is invalid")
    if any(ord(char) < 0x21 or ord(char) == 0x7F for char in url):
        raise ValueError("visit URL contains control or whitespace characters")

    parsed = urlsplit(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("visit URL scheme is not allowed")
    if parsed.username or parsed.password:
        raise ValueError("visit URL must not carry credentials")
    host = (parsed.hostname or "").lower()
    if host not in allowed_hosts(settings):
        raise ValueError("visit URL host is not allowed")
    try:
        port = parsed.port
    except ValueError:
        raise ValueError("visit URL port is invalid") from None
    if port is not None and not 1 <= port <= 65535:
        raise ValueError("visit URL port is out of range")
    base = urlsplit(settings.lab_base_url)
    if parsed.scheme != base.scheme:
        raise ValueError("visit URL scheme is not the lab scheme")
    base_port = base.port or (443 if base.scheme == "https" else 80)
    effective_port = port or (443 if parsed.scheme == "https" else 80)
    if effective_port != base_port:
        raise ValueError("visit URL port is not the lab port")
    if not (parsed.path == "/lab" or parsed.path.startswith("/lab/")):
        raise ValueError("visit URL path is not on the lab")
    if _has_dot_segments(parsed.path):
        raise ValueError("visit URL path contains dot segments")
    return url


def init_script(settings: Settings, session_data: str) -> str:
    host_literal = json.dumps(urlsplit(settings.lab_base_url).hostname or "")
    value_literal = json.dumps(session_data)
    return (
        "(() => {\n"
        "  try {\n"
        "    const host = window.location.hostname;\n"
        f"    if (host === 'localhost' || host === '127.0.0.1' || host === {host_literal}) {{\n"
        f"      window.localStorage.setItem('session_data', {value_literal});\n"
        "    }\n"
        "  } catch (error) {\n"
        "    /* storage can be unavailable on opaque origins */\n"
        "  }\n"
        "})();\n"
    )


def scrub(text: str, secrets: Iterable[str]) -> str:
    cleaned = text
    for secret in secrets:
        if secret:
            cleaned = cleaned.replace(secret, "[redacted]")
    return cleaned[:500]


def run_visit(
    browser: Browser,
    settings: Settings,
    visit: dict[str, Any],
) -> tuple[str, str | None]:
    url = validate_visit_url(visit.get("url"), settings)
    session_data = visit.get("session_data")
    if not isinstance(session_data, str) or not session_data:
        raise ValueError("visit payload is incomplete")

    token = build_admin_token(settings)
    context = browser.new_context()
    try:
        context.set_default_timeout(settings.visit_timeout_ms)
        context.add_cookies([session_cookie(settings, token, url)])
        context.add_init_script(script=init_script(settings, session_data))
        page = context.new_page()
        page.goto(url, wait_until="load", timeout=settings.visit_timeout_ms)
        page.wait_for_timeout(3000)
        if page.is_closed():
            return "error", "page closed before the visit finished"
        return "ok", None
    finally:
        context.close()


def report_result(
    http: requests.Session,
    settings: Settings,
    visit_id: int,
    status: str,
    error: str | None,
) -> None:
    payload: dict[str, Any] = {"status": status}
    if error:
        payload["error"] = error
    response = http.post(
        f"{settings.lab_base_url}/lab/api/bot/visit-result/{visit_id}",
        json=payload,
        headers={"X-Bot-Secret": settings.bot_secret, "Accept": "application/json"},
        timeout=10,
    )
    response.raise_for_status()


def poll_visit(http: requests.Session, settings: Settings) -> dict[str, Any] | None:
    response = http.get(
        f"{settings.lab_base_url}/lab/api/bot/next-visit",
        headers={"X-Bot-Secret": settings.bot_secret, "Accept": "application/json"},
        timeout=15,
    )
    if response.status_code == 204:
        return None
    if response.status_code == 404:
        raise RuntimeError("worker namespace is not configured on the lab")
    response.raise_for_status()
    payload = response.json()
    visit = payload.get("visit") if isinstance(payload, dict) else None
    if not isinstance(visit, dict) or not isinstance(visit.get("id"), int):
        raise RuntimeError("visit response is malformed")
    return visit


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    try:
        settings = load_settings()
    except RuntimeError as error:
        LOGGER.error("%s", error)
        return 2

    http = requests.Session()
    LOGGER.info("review worker starting: lab=%s", settings.lab_base_url)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            while True:
                try:
                    visit = poll_visit(http, settings)
                except RuntimeError as error:
                    LOGGER.error("%s", error)
                    return 3
                except (requests.RequestException, ValueError) as error:
                    LOGGER.warning("poll failed: %s", type(error).__name__)
                    time.sleep(settings.poll_interval)
                    continue

                if visit is None:
                    time.sleep(settings.poll_interval)
                    continue

                visit_id = int(visit["id"])
                session_data = visit.get("session_data")
                secrets = [
                    settings.bot_secret,
                    settings.jwt_secret,
                    session_data if isinstance(session_data, str) else "",
                ]
                status = "error"
                error_text: str | None = "visit failed"
                try:
                    status, error_text = run_visit(browser, settings, visit)
                except PlaywrightTimeoutError:
                    status, error_text = "timeout", "visit timed out"
                except (PlaywrightError, ValueError, RuntimeError) as error:
                    status = "error"
                    error_text = scrub(f"{type(error).__name__}: {error}", secrets)
                except Exception as error:  # pragma: no cover - defensive
                    status = "error"
                    error_text = scrub(f"{type(error).__name__}: {error}", secrets)

                try:
                    report_result(http, settings, visit_id, status, error_text)
                    LOGGER.info("visit id=%s status=%s", visit_id, status)
                except requests.RequestException as error:
                    LOGGER.warning(
                        "visit id=%s result post failed: %s",
                        visit_id,
                        type(error).__name__,
                    )
        except KeyboardInterrupt:
            LOGGER.info("review worker stopping")
        finally:
            browser.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
