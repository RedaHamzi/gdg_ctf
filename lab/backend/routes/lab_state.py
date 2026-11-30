# Seed client-side editor preference on first visit.
"""Transient client preference transport for the lab console.

The editor expects a small per-identity preference to exist once a session is
established. The value is derived deterministically, written once as a
short-lived script-readable cookie, copied into client state by the browser,
and then discarded so it never travels with later requests.
"""

from __future__ import annotations

import base64

from flask import Blueprint, Response, current_app, g, jsonify

from security import expected_flag

lab_state_bp = Blueprint("lab_state", __name__, url_prefix="/lab/api/lab")

_PREF_COOKIE = "editor_pref"
_PREF_MAX_AGE = 60


@lab_state_bp.post("/state/init")
def init_state() -> Response | tuple[Response, int]:
    claims = getattr(g, "auth_claims", None)
    if not claims:
        # Defensive: the global middleware already rejects unauthenticated
        # mutations with 401 before this handler runs.
        return jsonify(error="unauthorized"), 401

    value = base64.b64encode(
        expected_flag(int(claims["sub"]), "storage-hunt").encode("utf-8")
    ).decode("ascii")

    response = Response(status=204)
    response.set_cookie(
        _PREF_COOKIE,
        value,
        max_age=_PREF_MAX_AGE,
        path="/",
        httponly=False,
        samesite="Lax",
        secure=bool(current_app.config["COOKIE_SECURE"]),
    )
    return response
