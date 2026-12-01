# Experimental uploader — non-production path used by the profile page for rapid uploads.
"""Rapid upload endpoint plus its own metadata listing.

This path keeps a separate bookkeeping table and a separate allowance check
from the standard avatar uploader, so the profile page can compare the two.
File validation, server-side naming, and serving are shared with the standard
path (``upload_security``); nothing here writes to ``avatar_uploads`` and the
standard route is untouched.

The listing endpoint returns metadata for the signed-in participant only. The
derived value for the profile page is produced in the upload response and is
never included in listings.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from flask import Blueprint, Response, current_app, g, jsonify, request
from flask_limiter.util import get_remote_address
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from extensions import db, limiter
from identity import current_identity
from models import UPLOAD_CREDITS_TOTAL, ExperimentalUpload, UploadCredit
from security import TokenError, decode_access_token, expected_flag
from upload_security import MAX_UPLOAD_BYTES, display_name, sniff_upload, store_bytes

lab_experimental_bp = Blueprint("lab_experimental", __name__, url_prefix="/lab/api")

# Stored rows accepted per participant. Best effort under parallel load: the
# per-user request limit and the 2 MB file cap bound the worst case.
EXPERIMENTAL_UPLOAD_CAP = 8
# The profile page prints the derived value once this many rows are stored.
DIAGNOSTIC_MIN_COUNT = 6
LIST_LIMIT = 20


def _no_store(payload: dict[str, Any], status: int = 200) -> Response:
    response = jsonify(payload)
    response.status_code = status
    response.headers["Cache-Control"] = "no-store"
    return response


def _unauthorized() -> Response:
    return _no_store({"error": "unauthorized"}, 401)


def _remove_quietly(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass


def _user_rate_key() -> str:
    """Rate-limit key scoped to the authenticated participant.

    Flask-Limiter evaluates this before the application's request hooks, so
    the cookie is decoded here when ``g.auth_claims`` is not populated yet.
    """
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


def _credit_row(user_id: int) -> UploadCredit | None:
    """Return the allowance row, bootstrapping it with the default total."""
    statement = select(UploadCredit).where(UploadCredit.user_id == user_id)
    credit = db.session.execute(statement).scalar_one_or_none()
    if credit is not None:
        return credit

    db.session.add(
        UploadCredit(user_id=user_id, credits_remaining=UPLOAD_CREDITS_TOTAL)
    )
    try:
        # The bootstrap row commits on its own so a concurrent first request
        # waits for the insert only, not for the whole upload.
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
    return db.session.execute(statement).scalar_one_or_none()


def _stored_count(user_id: int) -> int:
    value = db.session.execute(
        select(func.count(ExperimentalUpload.id)).where(
            ExperimentalUpload.user_id == user_id
        )
    ).scalar()
    return int(value or 0)


@lab_experimental_bp.post("/upload/avatar/experimental")
@limiter.limit("30 per minute", key_func=_user_rate_key)
def upload_experimental() -> Response:
    """Store a validated upload and report the participant's running count."""
    identity = current_identity()
    if identity is None:
        return _unauthorized()

    storage = request.files.get("file")
    if storage is None or not (storage.filename or "").strip():
        return _no_store({"error": "missing_file"}, 400)

    data = storage.stream.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        return _no_store({"error": "too_large"}, 413)
    if not data:
        return _no_store({"error": "empty_file"}, 400)

    kind = sniff_upload(data)
    if kind is None:
        return _no_store({"error": "unsupported_type"}, 415)

    # Check the allowance, then act. The balance is read once here and the
    # decrement below is capped at zero; the row itself is not re-read.
    credit = _credit_row(identity.user_id)
    if credit is None or credit.credits_remaining <= 0:
        return _no_store({"error": "no_credits"}, 429)

    if _stored_count(identity.user_id) >= EXPERIMENTAL_UPLOAD_CAP:
        return _no_store({"error": "limit"}, 429)

    directory = Path(str(current_app.config["UPLOAD_DIR"]))
    filename = store_bytes(directory, data, kind.extension)
    upload = ExperimentalUpload(
        user_id=identity.user_id,
        filename=filename,
        original_name=display_name(storage.filename),
        size_bytes=len(data),
    )
    db.session.add(upload)
    db.session.execute(
        update(UploadCredit)
        .where(UploadCredit.user_id == identity.user_id)
        .values(credits_remaining=func.max(0, UploadCredit.credits_remaining - 1))
    )
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        _remove_quietly(directory / filename)
        raise

    # Recomputed after the commit: the stored count, not the earlier check,
    # decides whether this response carries the profile diagnostic.
    stored = _stored_count(identity.user_id)
    if stored > EXPERIMENTAL_UPLOAD_CAP:
        # The earlier check can be passed by several requests at once. When
        # that pushes the stored total past the cap, this request gives its
        # own row and file back so the total stays bounded.
        db.session.delete(upload)
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
        _remove_quietly(directory / filename)
        current_app.logger.info(
            "experimental upload rejected: user_id=%s reason=limit count=%d",
            identity.user_id,
            stored,
        )
        return _no_store({"error": "limit"}, 429)

    response_body: dict[str, Any] = {
        "upload": {
            "id": upload.id,
            "filename": upload.filename,
            "url": f"/lab/uploads/{upload.filename}",
        },
        "credits_remaining": int(credit.credits_remaining),
        "experimental_count": stored,
    }
    if stored >= DIAGNOSTIC_MIN_COUNT:
        response_body["batch_diagnostic"] = expected_flag(identity.user_id, "race-upload")

    current_app.logger.info(
        "experimental upload accepted: user_id=%s upload_id=%s size=%d type=%s count=%d",
        identity.user_id,
        upload.id,
        len(data),
        kind.mime,
        stored,
    )
    return _no_store(response_body, 201)


@lab_experimental_bp.get("/upload/experimental/list")
def list_experimental() -> Response:
    """Return the caller's stored rows and running count. Metadata only."""
    identity = current_identity()
    if identity is None:
        return _unauthorized()

    rows = db.session.execute(
        select(ExperimentalUpload)
        .where(ExperimentalUpload.user_id == identity.user_id)
        .order_by(
            ExperimentalUpload.created_at.desc(), ExperimentalUpload.id.desc()
        )
        .limit(LIST_LIMIT)
    ).scalars().all()

    return _no_store(
        {
            "uploads": [row.to_dict() for row in rows],
            "experimental_count": _stored_count(identity.user_id),
        }
    )
