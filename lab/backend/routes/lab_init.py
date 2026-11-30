"""Per-session client preference bootstrap for the lab console.

The lab SPA expects a lightweight client preference to exist once a session
is established. The value is derived per identity, so calling this on every
boot is cheap and safe.
"""

from __future__ import annotations

import base64

from flask import Blueprint, Response, current_app, g, jsonify, request

from security import expected_flag as session_value

lab_init_bp = Blueprint("lab_init", __name__, url_prefix="/lab/api/lab")

_PREFERENCE_COOKIE = "session_pref"
_PREFERENCE_MAX_AGE = 604800


# Establish per-session client preference on first visit.
@lab_init_bp.post("/init")
def init_session() -> Response | tuple[Response, int]:
    claims = getattr(g, "auth_claims", None)
    if not claims:
        # The global middleware already answers unauthenticated mutations;
        # this is a defensive second line.
        return jsonify(error="unauthorized"), 401

    value = base64.b64encode(
        session_value(int(claims["sub"]), "cookie-hunt").encode("utf-8")
    ).decode("ascii")

    response = Response(status=204)
    if request.cookies.get(_PREFERENCE_COOKIE) != value:
        response.set_cookie(
            _PREFERENCE_COOKIE,
            value,
            max_age=_PREFERENCE_MAX_AGE,
            path="/",
            httponly=False,
            samesite="Lax",
            secure=bool(current_app.config["COOKIE_SECURE"]),
        )
    return response
