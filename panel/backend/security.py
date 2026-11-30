"""Authentication, JWT, password, and CSRF primitives for the panel.

The panel is the single auth authority: it hashes passwords, issues the
HS256 JWT stored in the ``gdg_ctf`` cookie, and bootstraps the double-submit
CSRF cookie. The lab reuses the JWT verification half of this module with the
same shared ``JWT_SECRET``.
"""

from __future__ import annotations

import re
import secrets
import time
from typing import Any

import bcrypt
import jwt
from flask import Request, Response, request

# Usernames are stored lowercase; the pattern is applied after lowercasing.
USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_]{3,20}$")
# Pragmatic RFC-ish sanity check; full RFC 5322 validation is intentionally
# avoided because it rejects valid but unusual addresses and invites ReDoS.
EMAIL_PATTERN = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+"
    r"@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$"
)

JWT_ALGORITHM = "HS256"
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_BYTES = 72  # bcrypt truncates input beyond 72 bytes.

CSRF_COOKIE_NAME = "csrf_token"
CSRF_HEADER_NAME = "X-CSRF-Token"
CSRF_TOKEN_BYTES = 32
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
CSRF_EXEMPT_ENDPOINTS = frozenset({"auth.signup", "auth.signin"})

# Pre-computed hash used to equalise the timing of unknown-user and
# wrong-password signin attempts.
_DUMMY_HASH = bcrypt.hashpw(b"gdg-ctf-dummy-timing-value", bcrypt.gensalt()).decode("ascii")


class TokenError(Exception):
    """Raised when a JWT is missing, malformed, expired, or has bad claims."""


# --------------------------------------------------------------------------- #
# Password handling
# --------------------------------------------------------------------------- #
def hash_password(password: str) -> str:
    """Return a bcrypt hash (default work factor) as text."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


def verify_password(password: str, password_hash: str | None) -> bool:
    """Constant-time bcrypt verification; malformed hashes never authenticate."""
    if not password_hash:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("ascii"))
    except (ValueError, TypeError):
        return False


def burn_password_check(password: str) -> None:
    """Run bcrypt against a dummy hash to equalise unknown-user timing."""
    try:
        bcrypt.checkpw(password.encode("utf-8"), _DUMMY_HASH.encode("ascii"))
    except (ValueError, TypeError):
        # Over-long or badly encoded passwords still consume comparable time.
        pass


def validate_password(password: object) -> str | None:
    """Return an error code, or None when the password is acceptable."""
    if not isinstance(password, str) or len(password) < PASSWORD_MIN_LENGTH:
        return "invalid_password"
    encoded = password.encode("utf-8", errors="ignore")
    if len(encoded) > PASSWORD_MAX_BYTES:
        return "invalid_password"
    return None


def normalize_username(value: object) -> str | None:
    """Strip and lowercase a username, returning None when invalid."""
    if not isinstance(value, str):
        return None
    candidate = value.strip()
    if not USERNAME_PATTERN.fullmatch(candidate):
        return None
    return candidate.lower()


def normalize_email(value: object) -> str | None:
    """Strip and lowercase an email, returning None when invalid."""
    if not isinstance(value, str):
        return None
    candidate = value.strip().lower()
    if len(candidate) > 254 or not EMAIL_PATTERN.fullmatch(candidate):
        return None
    return candidate


# --------------------------------------------------------------------------- #
# JWT
# --------------------------------------------------------------------------- #
def create_access_token(
    *, user_id: int, username: str, secret: str, expires_days: int
) -> str:
    """Issue a short-lived HS256 token with the locked claim shape."""
    now = int(time.time())
    payload = {
        "sub": int(user_id),
        "username": username,
        "iat": now,
        "exp": now + (expires_days * 86400),
    }
    return jwt.encode(payload, secret, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str | None, secret: str | None) -> dict[str, Any]:
    """Verify a token and return its claims, or raise ``TokenError``."""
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
    # bool is a subclass of int: reject it explicitly.
    if isinstance(subject, bool) or not isinstance(subject, int) or subject <= 0:
        raise TokenError("invalid subject")
    username = claims.get("username")
    if not isinstance(username, str) or not username or len(username) > 20:
        raise TokenError("invalid username")
    return claims


# --------------------------------------------------------------------------- #
# Cookies
# --------------------------------------------------------------------------- #
def set_auth_cookie(
    response: Response, token: str, *, name: str, max_age: int, secure: bool
) -> None:
    response.set_cookie(
        name,
        token,
        max_age=max_age,
        path="/",
        httponly=True,
        samesite="Lax",
        secure=secure,
    )


def clear_auth_cookie(response: Response, *, name: str, secure: bool) -> None:
    response.set_cookie(
        name,
        "",
        max_age=0,
        expires=0,
        path="/",
        httponly=True,
        samesite="Lax",
        secure=secure,
    )


def new_csrf_token() -> str:
    return secrets.token_hex(CSRF_TOKEN_BYTES)


def set_csrf_cookie(response: Response, token: str, *, secure: bool) -> None:
    # Readable by JavaScript by design: the frontend mirrors it into the
    # X-CSRF-Token header (double-submit pattern).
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


# --------------------------------------------------------------------------- #
# CSRF
# --------------------------------------------------------------------------- #
def csrf_token_valid(http_request: Request | None = None) -> bool:
    """Double-submit check: header must equal the readable cookie."""
    req = http_request or request
    cookie = req.cookies.get(CSRF_COOKIE_NAME)
    header = req.headers.get(CSRF_HEADER_NAME)
    if not cookie or not header:
        return False
    return secrets.compare_digest(cookie, header)


def bootstrap_csrf_cookie(
    response: Response, http_request: Request | None = None, *, secure: bool
) -> None:
    """Set a CSRF cookie when the client does not already have one."""
    req = http_request or request
    if CSRF_COOKIE_NAME in req.cookies:
        return
    if response_sets_cookie(response, CSRF_COOKIE_NAME):
        return
    set_csrf_cookie(response, new_csrf_token(), secure=secure)
