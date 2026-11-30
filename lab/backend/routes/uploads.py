"""Avatar upload and static serving for the lab.

The upload endpoint consumes the multipart body only after the global JWT and
CSRF checks have passed. Serving is authenticated too: the browser sends the
same-site cookie for `<img>` requests, and unauthorised callers get JSON 401.

No uploaded file is ever executed. The response `Content-Type` is re-sniffed
from disk, and only images are served inline.
"""

from __future__ import annotations

from pathlib import Path

from flask import Blueprint, Response, current_app, jsonify, request, send_from_directory
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from werkzeug.utils import safe_join

from extensions import db
from identity import current_identity
from models import UPLOAD_CREDITS_TOTAL, AvatarUpload, UploadCredit
from upload_security import (
    MAX_UPLOAD_BYTES,
    display_name,
    sniff_file,
    sniff_upload,
    store_bytes,
)

uploads_bp = Blueprint("uploads", __name__)


def _unauthorized() -> tuple[Response, int]:
    return jsonify(error="unauthorized"), 401


def _not_found() -> tuple[Response, int]:
    return jsonify(error="not_found"), 404


def _reserve_credit(user_id: int) -> bool:
    """Atomically decrement one credit, creating the row with 5 if absent.

    The conditional UPDATE is safe even before Phase 5 adds the rest of the
    race hardening: two concurrent requests can never drive the balance below 0.
    """
    existing = db.session.execute(
        select(UploadCredit.id).where(UploadCredit.user_id == user_id)
    ).scalar_one_or_none()

    if existing is None:
        db.session.add(
            UploadCredit(user_id=user_id, credits_remaining=UPLOAD_CREDITS_TOTAL)
        )
        try:
            db.session.flush()
        except IntegrityError:
            # A concurrent request created the row first; continue with it.
            db.session.rollback()

    result = db.session.execute(
        update(UploadCredit)
        .where(UploadCredit.user_id == user_id, UploadCredit.credits_remaining > 0)
        .values(credits_remaining=UploadCredit.credits_remaining - 1)
    )
    if result.rowcount != 1:
        db.session.rollback()
        return False
    return True


def _remove_quietly(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass


@uploads_bp.post("/lab/api/upload/avatar")
def upload_avatar() -> Response:
    """Store a sniffed avatar within the per-user credit allowance."""
    identity = current_identity()
    if identity is None:
        return _unauthorized()

    storage = request.files.get("file")
    if storage is None or not (storage.filename or "").strip():
        return jsonify(error="missing_file"), 400

    data = storage.stream.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        return jsonify(error="too_large"), 413
    if not data:
        return jsonify(error="empty_file"), 400

    kind = sniff_upload(data)
    if kind is None:
        return jsonify(error="unsupported_type"), 415

    if not _reserve_credit(identity.user_id):
        return jsonify(error="no_credits"), 429

    directory = Path(str(current_app.config["UPLOAD_DIR"]))
    filename = store_bytes(directory, data, kind.extension)
    upload = AvatarUpload(
        user_id=identity.user_id,
        filename=filename,
        original_name=display_name(storage.filename),
        size_bytes=len(data),
    )
    db.session.add(upload)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        _remove_quietly(directory / filename)
        raise

    # Metadata only: never the original filename, never the file body.
    current_app.logger.info(
        "avatar uploaded: upload_id=%s user_id=%s size=%d type=%s",
        upload.id,
        identity.user_id,
        len(data),
        kind.mime,
    )
    return jsonify(
        upload={
            "id": upload.id,
            "filename": upload.filename,
            "url": f"/lab/uploads/{upload.filename}",
        }
    ), 201


@uploads_bp.get("/lab/uploads/<path:filename>")
def serve_upload(filename: str) -> Response:
    """Serve one stored file from the flat uploads directory."""
    if current_identity() is None:
        return _unauthorized()

    directory = Path(str(current_app.config["UPLOAD_DIR"])).resolve()
    joined = safe_join(str(directory), filename)
    if joined is None:
        return _not_found()

    try:
        target = Path(joined).resolve()
    except OSError:
        return _not_found()
    # Flat storage only: reject nested paths and symlink escapes.
    if target.parent != directory or not target.is_file():
        return _not_found()

    kind = sniff_file(target)
    if kind is None:
        return _not_found()

    return send_from_directory(
        str(directory),
        target.name,
        mimetype=kind.mime,
        as_attachment=not kind.inline,
        download_name=target.name,
    )
