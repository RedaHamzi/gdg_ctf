"""Panel authentication endpoints.

All routes live under ``/api/auth``. Signup/signin are CSRF-exempt (no session
exists yet) but rate-limited; every other mutating route is protected by the
global session-bound CSRF middleware in ``app.py``.
"""

from __future__ import annotations

import hashlib
from typing import Any

from flask import Blueprint, Response, current_app, jsonify, make_response, request
from flask_limiter.util import get_remote_address
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError

from extensions import db, limiter
from models import User
from security import (
    TokenError,
    burn_password_check,
    clear_auth_cookie,
    clear_csrf_cookie,
    create_access_token,
    csrf_token_for,
    decode_access_token,
    hash_password,
    normalize_email,
    normalize_username,
    set_auth_cookie,
    set_csrf_cookie,
    validate_password,
    verify_password,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _error(code: str, status: int) -> tuple[Response, int]:
    return jsonify(error=code), status


def _json_object() -> dict[str, Any] | None:
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else None


def _identifier_key() -> str:
    """Rate-limit key scoped to IP + hashed submitted identifier."""
    payload = _json_object() or {}
    raw = payload.get("username_or_email")
    identifier = raw.strip().lower() if isinstance(raw, str) else ""
    digest = hashlib.sha256(identifier.encode("utf-8", errors="ignore")).hexdigest()
    return f"ident:{digest}"


def _login_response(user: User, status: int) -> Response:
    config = current_app.config
    expires_days = int(config["JWT_EXPIRES_DAYS"])
    token = create_access_token(
        user_id=user.id,
        username=user.username,
        secret=str(config["JWT_SECRET"]),
        expires_days=expires_days,
    )
    response = make_response(jsonify(user=user.to_public_dict()), status)
    set_auth_cookie(
        response,
        token,
        name=str(config["AUTH_COOKIE_NAME"]),
        max_age=expires_days * 86400,
        secure=bool(config["COOKIE_SECURE"]),
    )
    # The CSRF token is derived from the freshly issued session's jti, so it
    # cannot be replayed with another user's JWT.
    claims = decode_access_token(token, config.get("JWT_SECRET"))
    set_csrf_cookie(
        response,
        csrf_token_for(claims["jti"]),
        secure=bool(config["COOKIE_SECURE"]),
    )
    return response


def _claims_from_request() -> dict[str, Any] | None:
    config = current_app.config
    token = request.cookies.get(str(config["AUTH_COOKIE_NAME"]))
    try:
        return decode_access_token(token, config.get("JWT_SECRET"))
    except TokenError:
        return None


@auth_bp.post("/signup")
@limiter.limit("5 per minute", key_func=get_remote_address)
def signup() -> Response:
    payload = _json_object()
    if payload is None:
        return _error("invalid_body", 400)

    username = normalize_username(payload.get("username"))
    email = normalize_email(payload.get("email"))
    password_error = validate_password(payload.get("password"))

    if username is None:
        return _error("invalid_username", 400)
    if email is None:
        return _error("invalid_email", 400)
    if password_error is not None:
        return _error(password_error, 400)

    password = payload["password"]

    # Pre-check for a friendlier server log; the unique indexes remain the
    # authoritative guard against races.
    username_taken = (
        db.session.execute(select(User.id).where(User.username == username)).first()
        is not None
    )
    email_taken = (
        db.session.execute(select(User.id).where(User.email == email)).first() is not None
    )
    if username_taken or email_taken:
        current_app.logger.info(
            "signup rejected: username_taken=%s email_taken=%s",
            username_taken,
            email_taken,
        )
        # Deliberately generic: do not reveal which field collided.
        return _error("registration failed", 409)

    user = User(
        username=username,
        email=email,
        password_hash=hash_password(password),
    )
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        current_app.logger.info("signup rejected: unique constraint race")
        return _error("registration failed", 409)

    return _login_response(user, 201)


@auth_bp.post("/signin")
@limiter.limit("10 per minute", key_func=get_remote_address)
@limiter.limit("10 per minute", key_func=_identifier_key)
def signin() -> Response:
    payload = _json_object()
    if payload is None:
        return _error("invalid_body", 400)

    identifier_raw = payload.get("username_or_email")
    password_raw = payload.get("password")
    if not isinstance(identifier_raw, str) or not isinstance(password_raw, str):
        return _error("invalid_body", 400)

    identifier = identifier_raw.strip().lower()
    if not identifier or not password_raw:
        return _error("invalid_credentials", 401)

    user = db.session.execute(
        select(User).where(or_(User.username == identifier, User.email == identifier))
    ).scalar_one_or_none()

    if user is None:
        # Equalise timing with the wrong-password path.
        burn_password_check(password_raw)
        return _error("invalid_credentials", 401)

    if not verify_password(password_raw, user.password_hash):
        return _error("invalid_credentials", 401)

    return _login_response(user, 200)


@auth_bp.post("/signout")
def signout() -> Response:
    config = current_app.config
    response = make_response("", 204)
    clear_auth_cookie(
        response,
        name=str(config["AUTH_COOKIE_NAME"]),
        secure=bool(config["COOKIE_SECURE"]),
    )
    clear_csrf_cookie(response, secure=bool(config["COOKIE_SECURE"]))
    return response


@auth_bp.get("/me")
def me() -> Response:
    claims = _claims_from_request()
    if claims is None:
        return _error("unauthorized", 401)

    user = db.session.get(User, claims["sub"])
    if user is None:
        return _error("unauthorized", 401)

    return jsonify(user=user.to_public_dict())
