"""Authentication, JWT, password, and CSRF primitives for the panel.

The panel is the single auth authority: it hashes passwords, issues the
HS256 JWT stored in the ``gdg_ctf`` cookie, and derives the CSRF token from
the JWT's ``jti`` claim. The lab reuses the JWT verification half of this
module with the same shared ``JWT_SECRET``.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import time
import uuid
from typing import Any

import bcrypt
import jwt
from flask import Request, Response, current_app, request

# Usernames are stored lowercase; the pattern is applied after lowercasing.
USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_]{3,20}$")
# Pragmatic RFC-ish sanity check; full RFC 5322 validation is intentionally
# avoided because it rejects valid but unusual addresses and invites ReDoS.
EMAIL_PATTERN = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+"
    r"@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$"
)
# 16 random bytes rendered as lowercase hex (uuid4().hex).
JTI_PATTERN = re.compile(r"^[0-9a-f]{32}$")

JWT_ALGORITHM = "HS256"
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_BYTES = 72  # bcrypt truncates input beyond 72 bytes.

CSRF_COOKIE_NAME = "csrf_token"
CSRF_HEADER_NAME = "X-CSRF-Token"
CSRF_TOKEN_CHARS = 32
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
CSRF_EXEMPT_ENDPOINTS = frozenset({"auth.signup", "auth.signin"})

# Set once at application startup from the shared JWT_SECRET. CSRF tokens are
# HMACs over the per-session ``jti``, so a token is useless with another
# session's JWT.
_csrf_secret: bytes | None = None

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
    """Issue a short-lived HS256 token with the locked claim shape.

    ``jti`` is a fresh 16-byte hex nonce. It both identifies the session for
    CSRF derivation and gives every issued token a unique identity.
    """
    now = int(time.time())
    payload = {
        "sub": int(user_id),
        "username": username,
        "iat": now,
        "exp": now + (expires_days * 86400),
        "jti": uuid.uuid4().hex,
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
                "require": ["sub", "username", "iat", "exp", "jti"],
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
    jti = claims.get("jti")
    # Tokens minted before Phase 1.1 carry no jti and are deliberately rejected;
    # users simply sign in again.
    if not isinstance(jti, str) or not JTI_PATTERN.fullmatch(jti):
        raise TokenError("invalid jti")
    return claims


# --------------------------------------------------------------------------- #
# Flag derivation
# --------------------------------------------------------------------------- #
def expected_flag(user_id: int, slug: str) -> str:
    """Return the expected flag for a (user, challenge slug) pair.

    Formula (documented verbatim in ``code_description.md`` §"Flag formula"):

        GdgAlgiers{hex(hmac_sha256(FLAG_SECRET, f"{user_id}:{slug}"))[:18]}

    ``slug`` is the stable challenge identifier, never the database id. The
    result is 18 lowercase hex characters wrapped in the event prefix. The lab
    uses the same helper with the same shared ``FLAG_SECRET``.
    """
    secret = current_app.config.get("FLAG_SECRET")
    if not secret:
        raise RuntimeError("FLAG_SECRET is not configured")
    digest = hmac.new(
        str(secret).encode("utf-8"),
        f"{int(user_id)}:{slug}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"GdgAlgiers{{{digest[:18]}}}"


def hash_flag(submitted: str) -> str:
    """Return the SHA-256 hex digest stored for a submitted flag."""
    return hashlib.sha256(submitted.strip().encode("utf-8")).hexdigest()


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


def set_csrf_cookie(response: Response, token: str, *, secure: bool) -> None:
    # Readable by JavaScript by design: the frontend mirrors it into the
    # X-CSRF-Token header.
    response.set_cookie(
        CSRF_COOKIE_NAME,
        token,
        path="/",
        httponly=False,
        samesite="Lax",
        secure=secure,
    )


def clear_csrf_cookie(response: Response, *, secure: bool) -> None:
    response.set_cookie(
        CSRF_COOKIE_NAME,
        "",
        max_age=0,
        expires=0,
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
# CSRF (session-bound)
# --------------------------------------------------------------------------- #
def configure_csrf_secret(secret: str) -> None:
    """Bind CSRF derivation to the shared JWT secret at app startup."""
    if not secret:
        raise RuntimeError("CSRF secret must be a non-empty JWT_SECRET")
    global _csrf_secret
    _csrf_secret = secret.encode("utf-8")


def csrf_token_for(jti: str) -> str:
    """Derive the CSRF token for a session from its JWT ``jti``."""
    if _csrf_secret is None:
        raise RuntimeError("configure_csrf_secret() must run before issuing CSRF tokens")
    digest = hmac.new(
        _csrf_secret, f"csrf:{jti}".encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return digest[:CSRF_TOKEN_CHARS]


def verify_csrf(
    header_value: str | None,
    jti: str | None,
    http_request: Request | None = None,
) -> bool:
    """Check the header and readable cookie against the session-derived token.

    The HMAC binding to ``jti`` is authoritative. The cookie must also be
    present and match so a tampered cookie is rejected even when the attacker
    sends a correct header (and vice versa).
    """
    if not header_value or not isinstance(jti, str) or not jti:
        return False
    try:
        expected = csrf_token_for(jti)
    except RuntimeError:
        return False
    req = http_request or request
    cookie_value = req.cookies.get(CSRF_COOKIE_NAME)
    if not cookie_value:
        return False
    # compare_digest(str, str) raises on non-ASCII; compare bytes instead so a
    # malformed header is a clean 403 rather than a 500.
    header_ok = hmac.compare_digest(
        header_value.encode("utf-8", "replace"), expected.encode("ascii")
    )
    cookie_ok = hmac.compare_digest(
        cookie_value.encode("utf-8", "replace"), expected.encode("ascii")
    )
    return header_ok and cookie_ok


def bootstrap_csrf_cookie(
    response: Response,
    claims: dict[str, Any] | None,
    http_request: Request | None = None,
    *,
    secure: bool,
) -> None:
    """Keep the readable CSRF cookie in sync with the current JWT session.

    Only authenticated responses are touched: anonymous browsers have no
    session-bound token worth minting. A cookie set or cleared by the route
    itself (signin/signout) always wins.
    """
    if not claims:
        return
    jti = claims.get("jti")
    if not isinstance(jti, str) or not jti:
        return
    if response_sets_cookie(response, CSRF_COOKIE_NAME):
        return
    req = http_request or request
    expected = csrf_token_for(jti)
    if req.cookies.get(CSRF_COOKIE_NAME) == expected:
        return
    set_csrf_cookie(response, expected, secure=secure)
