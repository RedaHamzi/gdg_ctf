"""Response policy for the lab surfaces.

The browser is told which origins may supply executable content. The widget
host is configuration, not a literal, because event deployments expose it on a
different public name.
"""

from __future__ import annotations

import re
from urllib.parse import urlsplit

from flask import Flask, Response

DEFAULT_CDN_ORIGIN = "http://cdn.localhost:8080"

_NETLOC_PATTERN = re.compile(
    r"^[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?(?::(?P<port>\d{1,5}))?$"
)


def normalize_origin(raw: object) -> str:
    """Return a bare ``scheme://host[:port]`` origin, rejecting anything else.

    The value is interpolated into a response header, so it must never carry
    a path, credentials, query, fragment, or whitespace.
    """
    value = raw.strip() if isinstance(raw, str) else ""
    if not value:
        return DEFAULT_CDN_ORIGIN

    parsed = urlsplit(value)
    if parsed.scheme not in ("http", "https"):
        raise RuntimeError("CDN_ORIGIN must use http or https")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise RuntimeError("CDN_ORIGIN must be a bare origin")
    if parsed.path not in ("", "/"):
        raise RuntimeError("CDN_ORIGIN must not contain a path")

    netloc = parsed.netloc.lower()
    match = _NETLOC_PATTERN.fullmatch(netloc)
    if match is None:
        raise RuntimeError("CDN_ORIGIN host is not valid")
    port = match.group("port")
    if port is not None and not 1 <= int(port) <= 65535:
        raise RuntimeError("CDN_ORIGIN port is out of range")
    return f"{parsed.scheme}://{netloc}"


def build_policy(origin: str) -> str:
    """Compose the policy served with every lab response."""
    return (
        "default-src 'self'; "
        f"script-src 'self' {origin}; "
        "style-src 'self' 'unsafe-inline'; "
        f"img-src 'self' data: {origin}; "
        f"connect-src 'self' {origin}; "
        "font-src 'self'; "
        "object-src 'none'; "
        "base-uri 'self'; "
        "frame-ancestors 'none'; "
        f"form-action 'self' {origin}"
    )


def register_csp(app: Flask) -> None:
    """Attach the validated policy to every response of the app."""
    origin = normalize_origin(app.config.get("CDN_ORIGIN"))
    app.config["CDN_ORIGIN"] = origin
    policy = build_policy(origin)

    @app.after_request
    def apply_csp(response: Response) -> Response:
        response.headers["Content-Security-Policy"] = policy
        return response
