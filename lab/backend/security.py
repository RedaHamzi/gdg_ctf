"""Stateless JWT verification and CSRF primitives for the lab.

The lab never queries the panel database and never issues tokens. It trusts
only an HS256 JWT signed with the shared ``JWT_SECRET`` (same value as the
panel), and reads identity from its claims.
"""

from __future__ import annotations

import secrets
from typing import Any

import jwt
from flask import Request, Response, request

JWT_ALGORITHM = "HS256"

CSRF_COOKIE_NAME = "csrf_token"
CSRF_HEADER_NAME = "X-CSRF-Token"
CSRF_TOKEN_BYTES = 32
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
# No authentication routes exist on the lab, so nothing is exempt.
CSRF_EXEMPT_ENDPOINTS: frozenset[str] = frozenset()


class TokenError(Exception):
    """Raised when a JWT is missing, malformed, expired, or has bad claims."""


def decode_access_token(token: str | None, secret: str | None) -> dict[str, Any]:
    """Verify a panel-issued token and return its claims, or raise TokenError."""
    if not token or not secret:
        raise TokenError("missing token or secret")
    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=[JWT_ALGORITHM],
            options={
                "require": ["sub", "username", "iat", "exp"],
                "verify_exp": True,
                "verify_iat": True,
                "verify_signature": True,
            },
        )
    except jwt.PyJWTError as exc:
        raise TokenError("invalid token") from exc

    subject = claims.get("sub")
    if isinstance(subject, bool) or not isinstance(subject, int) or subject <= 0:
        raise TokenError("invalid subject")
    username = claims.get("username")
    if not isinstance(username, str) or not username or len(username) > 20:
        raise TokenError("invalid username")
    return claims


def new_csrf_token() -> str:
    return secrets.token_hex(CSRF_TOKEN_BYTES)


def set_csrf_cookie(response: Response, token: str, *, secure: bool) -> None:
    response.set_cookie(
        CSRF_COOKIE_NAME,
        token,
        path="/",
        httponly=False,
        samesite="Lax",
        secure=secure,
    )


def response_sets_cookie(response: Response, name: str) -> bool:
    prefix = f"{name}="
    for header in response.headers.getlist("Set-Cookie"):
        if header.startswith(prefix):
            return True
    return False


def csrf_token_valid(http_request: Request | None = None) -> bool:
    req = http_request or request
    cookie = req.cookies.get(CSRF_COOKIE_NAME)
    header = req.headers.get(CSRF_HEADER_NAME)
    if not cookie or not header:
        return False
    return secrets.compare_digest(cookie, header)


def bootstrap_csrf_cookie(
    response: Response, http_request: Request | None = None, *, secure: bool
) -> None:
    req = http_request or request
    if CSRF_COOKIE_NAME in req.cookies:
        return
    if response_sets_cookie(response, CSRF_COOKIE_NAME):
        return
    set_csrf_cookie(response, new_csrf_token(), secure=secure)
