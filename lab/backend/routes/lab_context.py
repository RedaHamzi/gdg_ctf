# Hydrate client-side profile context.
"""Read-only profile context for the signed-in participant.

The SPA hydrates its settings surface from this payload. Every value is
derived per identity on demand; the lab stores nothing and exposes nothing
for a different account.
"""

from __future__ import annotations

from flask import Blueprint, Response, g, jsonify

from security import expected_flag

lab_context_bp = Blueprint(
    "lab_context", __name__, url_prefix="/lab/api/profile"
)


@lab_context_bp.get("/context")
def get_profile_context() -> Response | tuple[Response, int]:
    claims = getattr(g, "auth_claims", None)
    if not claims:
        # Reads are CSRF-exempt, so authentication is checked here.
        return jsonify(error="unauthorized"), 401

    return jsonify(
        context={
            "theme": "light",
            "locale": "en",
            "layout": "grid",
            "trace_id": expected_flag(
                int(claims["sub"]), "hidden-in-plain-sight"
            ),
            "notifications": {"email": True, "push": False},
        }
    )
