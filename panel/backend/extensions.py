"""Shared extension instances and security helpers.

The extensions are created here and bound to Flask apps in application
factories. Keep this module free of app-specific configuration.
"""

from __future__ import annotations

import secrets

from flask import session
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_sqlalchemy import SQLAlchemy

from models import Base

# SQLAlchemy is initialized for later phases; Phase 0 creates no tables.
db = SQLAlchemy(model_class=Base)

# Installed but deliberately not initialised: rate limits are introduced with
# authentication (10 flag submissions / minute / user).
limiter = Limiter(key_func=get_remote_address)

_CSRF_SESSION_KEY = "_csrf_token"


def generate_csrf_token() -> str:
    """Return a per-session CSRF token, creating one if needed.

    Stub for Phase 0. The auth phase will require this token on state-changing
    requests and expose it to the frontend via a same-origin endpoint.
    """
    token = session.get(_CSRF_SESSION_KEY)
    if not isinstance(token, str) or not token:
        token = secrets.token_urlsafe(32)
        session[_CSRF_SESSION_KEY] = token
    return token


def validate_csrf_token(token: str | None) -> bool:
    """Constant-time comparison of a submitted token with the session token."""
    expected = session.get(_CSRF_SESSION_KEY)
    if not isinstance(expected, str) or not expected or not token:
        return False
    return secrets.compare_digest(expected, token)
