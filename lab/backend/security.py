"""Stateless JWT verification and CSRF primitives for the lab.

The lab never queries the panel database and never issues tokens. It trusts
only an HS256 JWT signed with the shared ``JWT_SECRET`` (same value as the
panel), reads identity from its claims, and derives the session-bound CSRF
token from the JWT's ``jti`` claim.
"""

from __future__ import annotations

import hashlib
import hmac
import re
from typing import Any

import jwt
from flask import Request, Response, current_app, request

JWT_ALGORITHM = "HS256"
# 16 random bytes rendered as lowercase hex (uuid4().hex on the panel).
JTI_PATTERN = re.compile(r"^[0-9a-f]{32}$")

CSRF_COOKIE_NAME = "csrf_token"
CSRF_HEADER_NAME = "X-CSRF-Token"
CSRF_TOKEN_CHARS = 32
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
# The lab has no auth routes. The internal worker namespace authenticates with
# its own shared secret and never presents a participant session.
CSRF_EXEMPT_ENDPOINTS: frozenset[str] = frozenset(
    {"lab_bot.next_visit", "lab_bot.visit_result"}
)

# Set once at application startup from the shared JWT_SECRET.
_csrf_secret: bytes | None = None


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
                "require": ["sub", "username", "iat", "exp", "jti"],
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
    jti = claims.get("jti")
    # Tokens minted before Phase 1.1 carry no jti and are deliberately rejected.
    if not isinstance(jti, str) or not JTI_PATTERN.fullmatch(jti):
        raise TokenError("invalid jti")
    return claims


# --------------------------------------------------------------------------- #
# Flag derivation (shared formula with the panel)
# --------------------------------------------------------------------------- #
def expected_flag(user_id: int, slug: str) -> str:
    """Return the expected flag for a (user, challenge slug) pair.

    Formula (documented verbatim in ``code_description.md`` §"Flag formula"):

        GdgAlgiers{hex(hmac_sha256(FLAG_SECRET, f"{user_id}:{slug}"))[:18]}

    ``slug`` is the stable challenge identifier, never the database id. The lab
    computes the same string as the panel using the shared ``FLAG_SECRET``.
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


def set_csrf_cookie(response: Response, token: str, *, secure: bool) -> None:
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

    The lab stays stateless: ``jti`` comes from the verified JWT claims only.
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
    """Keep the readable CSRF cookie in sync with the current JWT session."""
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
