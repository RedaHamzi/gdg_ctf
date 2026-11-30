"""Lab authentication endpoint (stateless).

There is no signin/signup here: the panel is the auth authority. The lab only
verifies the panel-issued JWT cookie and echoes the claims it already trusts.
"""

from __future__ import annotations

from flask import Blueprint, Response, current_app, jsonify, request

from security import TokenError, decode_access_token

auth_bp = Blueprint("auth", __name__, url_prefix="/lab/api/auth")


@auth_bp.get("/me")
def me() -> Response:
    config = current_app.config
    token = request.cookies.get(str(config["AUTH_COOKIE_NAME"]))
    try:
        claims = decode_access_token(token, config.get("JWT_SECRET"))
    except TokenError:
        return jsonify(error="unauthorized"), 401

    # Identity comes exclusively from verified claims — no DB access.
    return jsonify(user={"id": claims["sub"], "username": claims["username"]})
