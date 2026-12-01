"""Environment-driven configuration for the CTF backends.

Secrets are read from the environment only. In development, insecure
placeholders keep the scaffold runnable; production refuses to boot without
explicit secrets.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

# Load backend/.env when present. ``override=False`` keeps real process
# environment variables authoritative (important for containers and Waitress).
load_dotenv(BASE_DIR / ".env", override=False)

_DEV_SECRET = "dev-only-insecure-change-me"  # noqa: S105 - development fallback only


def _env(name: str, default: str | None = None) -> str | None:
    """Return a non-empty environment value or ``default``."""
    value = os.environ.get(name)
    return value if value not in (None, "") else default


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int, *, minimum: int = 1) -> int:
    raw = _env(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return value if value >= minimum else default


def _env_path(name: str, default: Path) -> Path:
    raw = _env(name)
    return Path(raw).expanduser().resolve() if raw else default.resolve()


def _database_uri() -> str:
    """Resolve SQLite URLs relative to the backend directory."""
    raw = _env("DATABASE_URL")
    if not raw:
        return f"sqlite:///{(BASE_DIR / 'app.db').as_posix()}"
    if raw.startswith("sqlite:///") and not raw.startswith("sqlite:////"):
        path = Path(raw[len("sqlite:///") :])
        if not path.is_absolute():
            path = (BASE_DIR / path).resolve()
        return "sqlite:///" + path.as_posix()
    return raw


class Config:
    """Base configuration used by both panel and lab."""

    APP_ENV = (_env("FLASK_ENV", "development") or "development").strip().lower()
    IS_PRODUCTION = APP_ENV == "production"

    # Never ship real defaults in production: validate_config() enforces this.
    SECRET_KEY = _env("FLASK_SECRET_KEY", None if IS_PRODUCTION else _DEV_SECRET)
    JWT_SECRET = _env("JWT_SECRET", None if IS_PRODUCTION else _DEV_SECRET)
    # No development fallback: a missing flag key must fail closed in every
    # environment. Panel and lab must share the same value.
    FLAG_SECRET = _env("FLAG_SECRET", None)

    SQLALCHEMY_DATABASE_URI = _database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    # The lab never issues tokens; it verifies panel-issued JWTs with the same
    # JWT_SECRET read from the environment.
    JWT_ALGORITHM = "HS256"
    JWT_EXPIRES_DAYS = _env_int("JWT_EXPIRES_DAYS", 7)
    AUTH_COOKIE_NAME = "gdg_ctf"

    # Secure cookie baseline. HTTPS deployments must set COOKIE_SECURE=true.
    SESSION_COOKIE_NAME = _env("SESSION_COOKIE_NAME", "gdg_ctf")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _env_bool("COOKIE_SECURE", False)
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_SECURE = SESSION_COOKIE_SECURE
    COOKIE_SECURE = _env_bool("COOKIE_SECURE", False)

    # JSON error surface. Lab overrides to "/lab/api".
    API_URL_PREFIX = "/api"

    # Built React app served by the Flask catch-all. Can be overridden in prod.
    SPA_DIST_DIR = str(_env_path("SPA_DIST_DIR", BASE_DIR.parent / "frontend" / "dist"))
    # Panel uses "", lab overrides to "/lab".
    SPA_URL_PREFIX = ""

    # Lab avatar uploads. Flat directory, gitignored, created on boot.
    UPLOAD_DIR = str(_env_path("UPLOAD_DIR", BASE_DIR / "uploads"))

    # Public origin of the widget host. It must stay a *different* origin from
    # the app so the browser's source policy is meaningful; event deployments
    # override it with the public name. Validated in csp.register_csp().
    CDN_ORIGIN = _env("CDN_ORIGIN", "http://cdn.localhost:8080")

    # Shared secret for the out-of-process review worker. Empty disables the
    # internal namespace entirely (every request is answered as 404).
    BOT_SECRET = _env("BOT_SECRET", None)


def validate_config(app) -> None:
    """Fail fast on unsafe production configuration."""
    if app.config["IS_PRODUCTION"]:
        required = {
            "FLASK_SECRET_KEY": "SECRET_KEY",
            "JWT_SECRET": "JWT_SECRET",
            "FLAG_SECRET": "FLAG_SECRET",
        }
        missing = [name for name, key in required.items() if not app.config.get(key)]
        if missing:
            raise RuntimeError(
                "Refusing to start in production without required secrets: "
                + ", ".join(missing)
            )
        if app.config["JWT_SECRET"] == _DEV_SECRET:
            raise RuntimeError(
                "Refusing to start in production with the development JWT_SECRET."
            )
        bot_secret = app.config.get("BOT_SECRET")
        if not isinstance(bot_secret, str) or len(bot_secret) < 32:
            raise RuntimeError(
                "Refusing to start in production without a 32+ char BOT_SECRET "
                "shared with the review worker."
            )
        if not app.config["COOKIE_SECURE"]:
            raise RuntimeError(
                "Refusing to start in production with COOKIE_SECURE=false. "
                "Set COOKIE_SECURE=true behind ngrok HTTPS."
            )
    else:
        if app.config.get("SECRET_KEY") == _DEV_SECRET:
            app.logger.warning(
                "Using development secret placeholders. Configure .env before "
                "deploying or sharing the instance."
            )
