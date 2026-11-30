"""Request validation helpers shared by the lab API routes.

Every text field is validated server-side even when the client already caps it.
Errors are short machine-readable codes; the UI maps them to human copy.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from flask import request

USERNAME_PATTERN = re.compile(r"^[a-z0-9_]{3,20}$")

TITLE_MAX_LENGTH = 120
POST_BODY_MAX_LENGTH = 4000
COMMENT_BODY_MAX_LENGTH = 1000

FEED_DEFAULT_LIMIT = 20
FEED_MAX_LIMIT = 50


def json_object() -> dict[str, Any] | None:
    """Return the JSON body when it is an object, else `None`."""
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else None


def optional_text(
    payload: dict[str, Any], field: str, max_length: int
) -> tuple[str | None, str | None]:
    """Validate a required, trimmed text field.

    Returns `(value, None)` on success and `(None, error_code)` on failure.
    """
    value = payload.get(field)
    if not isinstance(value, str):
        return None, f"invalid_{field}"
    value = value.strip()
    if not value:
        return None, f"invalid_{field}"
    if len(value) > max_length:
        return None, f"{field}_too_long"
    return value, None


def parse_limit(raw: object) -> int | None:
    """Clamp `limit` to [1, 50]; non-positive/missing falls back to 20.

    Returns `None` for a non-integer value so the route can answer 400.
    """
    if raw is None or raw == "":
        return FEED_DEFAULT_LIMIT
    try:
        value = int(str(raw))
    except (TypeError, ValueError):
        return None
    if value <= 0:
        return FEED_DEFAULT_LIMIT
    return min(value, FEED_MAX_LIMIT)


def parse_before(raw: object) -> datetime | None:
    """Parse an ISO-8601 cursor into a naive UTC datetime, or `None`."""
    if raw is None or raw == "":
        return None
    if not isinstance(raw, str):
        return None
    try:
        value = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def isoformat_utc(value: datetime) -> str:
    """Render a stored naive UTC datetime as an ISO-8601 UTC string."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


def normalize_username(raw: str) -> str | None:
    """Lowercase and validate a username path segment."""
    candidate = raw.strip().lower()
    if not USERNAME_PATTERN.fullmatch(candidate):
        return None
    return candidate
