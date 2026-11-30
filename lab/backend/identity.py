"""Identity helpers for lab routes.

The lab trusts only claims from a verified panel-issued JWT. `app.py` verifies
the cookie on every request and stores the claims on `flask.g`; these helpers
turn them into a typed identity or `None` without touching any database.
"""

from __future__ import annotations

from typing import NamedTuple

from flask import g

USERNAME_MAX_LENGTH = 20


class Identity(NamedTuple):
    """A verified lab identity derived exclusively from JWT claims."""

    user_id: int
    username: str


def current_identity() -> Identity | None:
    """Return the verified identity for this request, or `None`."""
    claims = getattr(g, "auth_claims", None)
    if not isinstance(claims, dict):
        return None

    subject = claims.get("sub")
    if isinstance(subject, bool) or not isinstance(subject, int) or subject <= 0:
        return None

    username = claims.get("username")
    if not isinstance(username, str):
        return None
    username = username.strip().lower()
    if not username or len(username) > USERNAME_MAX_LENGTH:
        return None

    return Identity(user_id=subject, username=username)
