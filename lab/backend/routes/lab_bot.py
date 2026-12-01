"""Queue hand-off for the out-of-process review worker.

The worker authenticates with a shared secret header, never with a participant
session. A missing or wrong secret is answered exactly like an unknown route so
the namespace stays invisible to browsers.
"""

from __future__ import annotations

import hmac

from flask import Blueprint, Response, current_app, jsonify, request
from sqlalchemy import select, update

from extensions import db
from models import BotVisit, utcnow
from security import expected_flag
from validation import json_object

lab_bot_bp = Blueprint("lab_bot", __name__, url_prefix="/lab/api/bot")

TERMINAL_STATUSES = frozenset({"ok", "error", "timeout"})
ERROR_MAX_LENGTH = 500


def _not_found() -> tuple[Response, int]:
    return jsonify(error="not_found"), 404


def _authorized() -> bool:
    configured = current_app.config.get("BOT_SECRET")
    supplied = request.headers.get("X-Bot-Secret")
    if not isinstance(configured, str) or not configured or not supplied:
        return False
    return hmac.compare_digest(
        supplied.encode("utf-8", "replace"), configured.encode("utf-8")
    )


def _claim_next() -> BotVisit | None:
    """Move the oldest pending row to in_progress, or return None.

    The conditional UPDATE is the claim: a second worker that selects the same
    row loses the race and retries against the next pending row.
    """
    for _ in range(5):
        candidate = db.session.execute(
            select(BotVisit.id)
            .where(BotVisit.status == "pending")
            .order_by(BotVisit.created_at.asc(), BotVisit.id.asc())
            .limit(1)
        ).scalar_one_or_none()
        if candidate is None:
            return None
        result = db.session.execute(
            update(BotVisit)
            .where(BotVisit.id == candidate, BotVisit.status == "pending")
            .values(status="in_progress")
        )
        if result.rowcount == 1:
            db.session.commit()
            return db.session.get(BotVisit, candidate)
        db.session.rollback()
    return None


@lab_bot_bp.get("/next-visit")
def next_visit() -> Response | tuple[Response, int]:
    """Claim the oldest pending report and return its visit details."""
    if not _authorized():
        return _not_found()

    visit = _claim_next()
    if visit is None:
        return Response(status=204)

    current_app.logger.info(
        "visit claimed: id=%s user_id=%s", visit.id, visit.requester_user_id
    )
    payload = {
        "visit": {
            "id": visit.id,
            "url": visit.url,
            "requester_user_id": visit.requester_user_id,
            "session_data": expected_flag(visit.requester_user_id, "csp-xss-chain"),
        }
    }
    response = jsonify(payload)
    response.headers["Cache-Control"] = "no-store"
    return response


@lab_bot_bp.post("/visit-result/<int:visit_id>")
def visit_result(visit_id: int) -> Response | tuple[Response, int]:
    """Record the terminal outcome of a claimed visit."""
    if not _authorized():
        return _not_found()

    payload = json_object()
    if payload is None:
        return jsonify(error="invalid_body"), 400

    status = payload.get("status")
    if status not in TERMINAL_STATUSES:
        return jsonify(error="invalid_status"), 400

    error = payload.get("error")
    if error is not None and not isinstance(error, str):
        return jsonify(error="invalid_error"), 400
    if isinstance(error, str):
        error = error[:ERROR_MAX_LENGTH] or None

    visit = db.session.get(BotVisit, visit_id)
    if visit is None:
        return _not_found()

    visit.status = status
    visit.error = error
    visit.finished_at = utcnow()
    db.session.commit()

    current_app.logger.info("visit finished: id=%s status=%s", visit.id, status)
    return Response(status=204)
