# Workspace settings and profile metadata.
"""Workspace settings and profile metadata endpoints.

Every route is scoped to the verified JWT identity. Mutations rely on the
global session-bound CSRF check; reads are exempt and authenticate here. Profile
text is stored verbatim and returned verbatim: the client decides how it is
displayed.
"""

from __future__ import annotations

from flask import Blueprint, Response, current_app, jsonify
from sqlalchemy import select

from extensions import db
from identity import current_identity
from models import PROFILE_BIO_MAX_LENGTH, ProfileBio
from security import expected_flag
from validation import json_object, normalize_username

lab_workspace_bp = Blueprint("lab_workspace", __name__, url_prefix="/lab/api")


def _unauthorized() -> tuple[Response, int]:
    return jsonify(error="unauthorized"), 401


def _not_found() -> tuple[Response, int]:
    return jsonify(error="not_found"), 404


@lab_workspace_bp.get("/lab/workspace")
def get_workspace() -> Response | tuple[Response, int]:
    """Return the signed-in participant's workspace preferences."""
    identity = current_identity()
    if identity is None:
        return _unauthorized()

    response = jsonify(
        workspace={
            "layout": "grid",
            "sidebar": True,
            "trace": expected_flag(identity.user_id, "dom-clobber"),
        }
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@lab_workspace_bp.patch("/profile/bio")
def update_profile_bio() -> Response | tuple[Response, int]:
    """Replace the caller's profile text after length validation."""
    identity = current_identity()
    if identity is None:
        return _unauthorized()

    payload = json_object()
    if payload is None:
        return jsonify(error="invalid_body"), 400

    raw = payload.get("bio")
    if not isinstance(raw, str):
        return jsonify(error="invalid_bio"), 400

    bio = raw.strip()
    if len(bio) > PROFILE_BIO_MAX_LENGTH:
        return jsonify(error="bio_too_long"), 400

    record = db.session.get(ProfileBio, identity.user_id)
    if record is None:
        record = ProfileBio(
            user_id=identity.user_id,
            username=identity.username,
            bio=bio,
        )
        db.session.add(record)
    else:
        record.username = identity.username
        record.bio = bio
    db.session.commit()

    # Metadata only: never the profile text itself.
    current_app.logger.info(
        "profile bio updated: user_id=%s length=%d",
        identity.user_id,
        len(bio),
    )
    return jsonify(bio=record.bio), 200


@lab_workspace_bp.get("/profile/<username>/bio")
def get_profile_bio(username: str) -> Response | tuple[Response, int]:
    """Return a participant's profile text, or an empty string if unset."""
    if current_identity() is None:
        return _unauthorized()

    normalized = normalize_username(username)
    if normalized is None:
        return _not_found()

    bio = db.session.execute(
        select(ProfileBio.bio).where(ProfileBio.username == normalized)
    ).scalar_one_or_none()
    return jsonify(bio=bio or ""), 200
