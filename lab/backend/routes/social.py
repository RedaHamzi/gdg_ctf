"""Social feed endpoints for the lab (Phase 3).

All routes live under `/lab/api` and require a valid panel-issued JWT. The
global middleware in `app.py` has already verified the cookie, so every handler
only needs to translate `g.auth_claims` into an identity. Mutations are covered
by the same session-bound CSRF middleware; no route here is exempt.

Bodies are stored and returned verbatim (trimmed) and rendered as plain text by
the React app. Nothing in this module derives or checks a flag.
"""

from __future__ import annotations

from typing import Any

from flask import Blueprint, Response, current_app, jsonify, request
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from extensions import db
from identity import Identity, current_identity
from models import (
    UPLOAD_CREDITS_TOTAL,
    AvatarUpload,
    Comment,
    Post,
    Report,
    UploadCredit,
)
from validation import (
    COMMENT_BODY_MAX_LENGTH,
    POST_BODY_MAX_LENGTH,
    TITLE_MAX_LENGTH,
    isoformat_utc,
    json_object,
    normalize_username,
    optional_text,
    parse_before,
    parse_limit,
)

social_bp = Blueprint("social", __name__, url_prefix="/lab/api")

PROFILE_POST_LIMIT = 20
PROFILE_UPLOAD_LIMIT = 50
DETAIL_COMMENT_LIMIT = 100


def _unauthorized() -> tuple[Response, int]:
    return jsonify(error="unauthorized"), 401


def _not_found() -> tuple[Response, int]:
    return jsonify(error="not_found"), 404


def _identity_or_none() -> Identity | None:
    return current_identity()


@social_bp.get("/posts")
def list_posts() -> Response:
    """Newest-first feed with keyset pagination via `before`."""
    if _identity_or_none() is None:
        return _unauthorized()

    limit = parse_limit(request.args.get("limit"))
    if limit is None:
        return jsonify(error="invalid_limit"), 400

    before_raw = request.args.get("before")
    before = parse_before(before_raw)
    if before_raw not in (None, "") and before is None:
        return jsonify(error="invalid_before"), 400

    statement = (
        select(Post, func.count(Comment.id))
        .outerjoin(Comment, Comment.post_id == Post.id)
        .group_by(Post.id)
        .order_by(Post.created_at.desc(), Post.id.desc())
        .limit(limit)
    )
    if before is not None:
        statement = statement.where(Post.created_at < before)

    rows = db.session.execute(statement).all()
    posts = [post.to_summary_dict(int(count)) for post, count in rows]
    next_before = (
        isoformat_utc(rows[-1][0].created_at) if len(rows) == limit and rows else None
    )

    return jsonify(posts=posts, next_before=next_before)


@social_bp.post("/posts")
def create_post() -> Response:
    """Create a post authored by the JWT subject."""
    identity = _identity_or_none()
    if identity is None:
        return _unauthorized()

    payload = json_object()
    if payload is None:
        return jsonify(error="invalid_body"), 400

    title, title_error = optional_text(payload, "title", TITLE_MAX_LENGTH)
    body, body_error = optional_text(payload, "body", POST_BODY_MAX_LENGTH)
    if title_error is not None:
        return jsonify(error=title_error), 400
    if body_error is not None:
        return jsonify(error=body_error), 400
    assert title is not None and body is not None

    post = Post(
        author_id=identity.user_id,
        author_username=identity.username,
        title=title,
        body=body,
    )
    db.session.add(post)
    db.session.commit()

    # Never log user-authored content at INFO.
    current_app.logger.info(
        "post created: post_id=%s user_id=%s title_len=%d body_len=%d",
        post.id,
        identity.user_id,
        len(title),
        len(body),
    )
    return jsonify(post=post.to_dict()), 201


@social_bp.get("/posts/<int:post_id>")
def get_post(post_id: int) -> Response:
    """Post detail plus the newest 100 comments (returned chronologically)."""
    if _identity_or_none() is None:
        return _unauthorized()

    post = db.session.get(Post, post_id)
    if post is None:
        return _not_found()

    comments = db.session.execute(
        select(Comment)
        .where(Comment.post_id == post.id)
        .order_by(Comment.created_at.desc(), Comment.id.desc())
        .limit(DETAIL_COMMENT_LIMIT)
    ).scalars().all()

    return jsonify(
        post=post.to_dict(),
        comments=[comment.to_dict() for comment in reversed(comments)],
    )


@social_bp.post("/posts/<int:post_id>/comments")
def create_comment(post_id: int) -> Response:
    """Add a comment to an existing post."""
    identity = _identity_or_none()
    if identity is None:
        return _unauthorized()

    post = db.session.get(Post, post_id)
    if post is None:
        return _not_found()

    payload = json_object()
    if payload is None:
        return jsonify(error="invalid_body"), 400

    body, body_error = optional_text(payload, "body", COMMENT_BODY_MAX_LENGTH)
    if body_error is not None:
        return jsonify(error=body_error), 400
    assert body is not None

    comment = Comment(
        post_id=post.id,
        author_id=identity.user_id,
        author_username=identity.username,
        body=body,
    )
    db.session.add(comment)
    db.session.commit()

    current_app.logger.info(
        "comment created: comment_id=%s post_id=%s user_id=%s body_len=%d",
        comment.id,
        post.id,
        identity.user_id,
        len(body),
    )
    return jsonify(comment=comment.to_dict()), 201


@social_bp.post("/posts/<int:post_id>/report")
def report_post(post_id: int) -> Response:
    """Idempotently record one report per user and post.

    Deliberately does not notify or visit anything: the admin bot integration is
    Phase 6 work.
    """
    identity = _identity_or_none()
    if identity is None:
        return _unauthorized()

    post = db.session.get(Post, post_id)
    if post is None:
        return _not_found()

    existing = db.session.execute(
        select(Report.id).where(
            Report.post_id == post.id, Report.reporter_id == identity.user_id
        )
    ).scalar_one_or_none()

    if existing is None:
        db.session.add(Report(post_id=post.id, reporter_id=identity.user_id))
        try:
            db.session.commit()
        except IntegrityError:
            # Another request won the race; the unique constraint keeps one row.
            db.session.rollback()
        current_app.logger.info(
            "post reported: post_id=%s reporter_id=%s", post.id, identity.user_id
        )

    return jsonify(reported=True), 200


@social_bp.get("/profile/<username>")
def get_profile(username: str) -> Response:
    """Read-only profile: recent posts, plus own uploads and credit balance.

    The lab has no users table, so an unknown username is simply an empty
    profile. Uploads and credits are only exposed to their owner.
    """
    identity = _identity_or_none()
    if identity is None:
        return _unauthorized()

    normalized = normalize_username(username)
    if normalized is None:
        return _not_found()

    is_self = normalized == identity.username

    rows = db.session.execute(
        select(Post, func.count(Comment.id))
        .outerjoin(Comment, Comment.post_id == Post.id)
        .where(Post.author_username == normalized)
        .group_by(Post.id)
        .order_by(Post.created_at.desc(), Post.id.desc())
        .limit(PROFILE_POST_LIMIT)
    ).all()
    posts = [post.to_summary_dict(int(count)) for post, count in rows]

    credits_remaining: int | None = None
    uploads: list[dict[str, Any]] = []

    if is_self:
        credit = db.session.execute(
            select(UploadCredit).where(UploadCredit.user_id == identity.user_id)
        ).scalar_one_or_none()
        credits_remaining = (
            credit.credits_remaining if credit is not None else UPLOAD_CREDITS_TOTAL
        )
        upload_rows = db.session.execute(
            select(AvatarUpload)
            .where(AvatarUpload.user_id == identity.user_id)
            .order_by(AvatarUpload.created_at.desc(), AvatarUpload.id.desc())
            .limit(PROFILE_UPLOAD_LIMIT)
        ).scalars().all()
        uploads = [upload.to_dict() for upload in upload_rows]

    return jsonify(
        profile={
            "username": normalized,
            "is_self": is_self,
            "credits_remaining": credits_remaining,
            "credits_total": UPLOAD_CREDITS_TOTAL,
            "posts": posts,
            "uploads": uploads,
        }
    )
