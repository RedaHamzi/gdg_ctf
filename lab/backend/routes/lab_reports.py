"""Report queue and activity log for the lab console.

Reports are queued for the out-of-process review worker; the lab never opens
the reported URL itself. The URL allowlist is deliberately narrow: only the
lab surface on a loopback host is accepted.
"""

from __future__ import annotations

import re
from datetime import timedelta
from typing import Any
from urllib.parse import unquote, urlsplit

from flask import Blueprint, Response, current_app, g, jsonify, request
from flask_limiter.util import get_remote_address
from sqlalchemy import func, select

from extensions import db, limiter
from identity import current_identity
from models import BotVisit, CdnLog, Post, utcnow
from security import TokenError, decode_access_token
from validation import json_object

lab_reports_bp = Blueprint("lab_reports", __name__, url_prefix="/lab/api")

REPORT_URL_MAX_LENGTH = 2000
REPORT_WINDOW = timedelta(minutes=10)
REPORT_LIMIT = 3
DUPLICATE_WINDOW = timedelta(seconds=60)
MINE_LIMIT = 20
LOG_LIMIT = 50

# Only the lab surface on the loopback host is reachable by the worker.
LAB_URL_PATTERN = re.compile(
    r"^https?://(?P<host>localhost|127\.0\.0\.1)(?::(?P<port>\d{1,5}))?/lab/.*$",
    re.ASCII,
)
_UNSAFE_URL_CHARS = re.compile(r"[\x00-\x20\x7f]")


def _no_store(payload: dict[str, Any], status: int = 200) -> Response:
    response = jsonify(payload)
    response.status_code = status
    response.headers["Cache-Control"] = "no-store"
    return response


def _unauthorized() -> tuple[Response, int]:
    return jsonify(error="unauthorized"), 401


def _user_rate_key() -> str:
    """Rate-limit key scoped to the authenticated participant."""
    claims = getattr(g, "auth_claims", None)
    if not isinstance(claims, dict):
        token = request.cookies.get(str(current_app.config["AUTH_COOKIE_NAME"]))
        try:
            claims = decode_access_token(token, current_app.config.get("JWT_SECRET"))
        except TokenError:
            claims = None
    if isinstance(claims, dict):
        subject = claims.get("sub")
        if isinstance(subject, int) and not isinstance(subject, bool) and subject > 0:
            return f"user:{subject}"
    return f"ip:{get_remote_address()}"


def _has_dot_segments(path: str) -> bool:
    """Reject paths that a browser would collapse into another route."""
    decoded = path.replace("\\", "/")
    for _ in range(5):
        next_decoded = unquote(decoded).replace("\\", "/")
        if next_decoded == decoded:
            break
        decoded = next_decoded
    else:
        return True
    return any(segment in (".", "..") for segment in decoded.split("/"))


def _allowed_report_url(url: str) -> bool:
    """Return True only for a loopback lab URL of bounded length."""
    if not url or len(url) > REPORT_URL_MAX_LENGTH:
        return False
    if _UNSAFE_URL_CHARS.search(url):
        return False
    match = LAB_URL_PATTERN.fullmatch(url)
    if match is None:
        return False
    port = match.group("port")
    if port is not None and not 1 <= int(port) <= 65535:
        return False
    try:
        parsed = urlsplit(url)
    except ValueError:
        return False
    if _has_dot_segments(parsed.path):
        return False
    return True


@lab_reports_bp.post("/reports/submit")
@limiter.limit("10 per minute", key_func=_user_rate_key)
def submit_report() -> Response | tuple[Response, int]:
    """Queue one visit for the review worker."""
    identity = current_identity()
    if identity is None:
        return _unauthorized()

    payload = json_object()
    if payload is None:
        return jsonify(error="invalid_body"), 400

    post_id = payload.get("post_id")
    if isinstance(post_id, bool) or not isinstance(post_id, int) or post_id <= 0:
        return jsonify(error="not_found"), 404
    if db.session.get(Post, post_id) is None:
        return jsonify(error="not_found"), 404

    raw_url = payload.get("url")
    if not isinstance(raw_url, str):
        return jsonify(error="invalid_url"), 400
    url = raw_url.strip()
    if not _allowed_report_url(url):
        return jsonify(error="invalid_url"), 400

    now = utcnow()
    recent_count = db.session.execute(
        select(func.count(BotVisit.id)).where(
            BotVisit.requester_user_id == identity.user_id,
            BotVisit.created_at >= now - REPORT_WINDOW,
        )
    ).scalar()
    if int(recent_count or 0) >= REPORT_LIMIT:
        return jsonify(error="rate_limited"), 429

    duplicate = db.session.execute(
        select(BotVisit.id)
        .where(
            BotVisit.requester_user_id == identity.user_id,
            BotVisit.post_id == post_id,
            BotVisit.created_at >= now - DUPLICATE_WINDOW,
        )
        .limit(1)
    ).scalar_one_or_none()
    if duplicate is not None:
        return jsonify(error="rate_limited"), 429

    visit = BotVisit(
        requester_user_id=identity.user_id,
        post_id=post_id,
        url=url,
        status="pending",
    )
    db.session.add(visit)
    db.session.commit()

    current_app.logger.info(
        "visit queued: id=%s user_id=%s post_id=%s",
        visit.id,
        identity.user_id,
        post_id,
    )
    return _no_store({"visit": {"id": visit.id, "status": visit.status}}, 201)


@lab_reports_bp.get("/reports/mine")
def my_reports() -> Response | tuple[Response, int]:
    """Return the caller's last 20 reports, newest first."""
    identity = current_identity()
    if identity is None:
        return _unauthorized()

    rows = db.session.execute(
        select(BotVisit)
        .where(BotVisit.requester_user_id == identity.user_id)
        .order_by(BotVisit.created_at.desc(), BotVisit.id.desc())
        .limit(MINE_LIMIT)
    ).scalars().all()
    return _no_store({"visits": [row.to_dict() for row in rows]})


@lab_reports_bp.get("/logs")
def activity_log() -> Response | tuple[Response, int]:
    """Return the most recent widget beacons for any signed-in participant."""
    if current_identity() is None:
        return _unauthorized()

    rows = db.session.execute(
        select(CdnLog)
        .order_by(CdnLog.created_at.desc(), CdnLog.id.desc())
        .limit(LOG_LIMIT)
    ).scalars().all()
    return _no_store({"logs": [row.to_log_dict() for row in rows]})
