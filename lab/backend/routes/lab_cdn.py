"""Widget delivery routes for the lab analytics loader.

These resources are public by design: a browser fetches them from the widget
host without credentials. Only the telemetry route writes to the database, and
it stores the submitted payload without interpreting it.
"""

from __future__ import annotations

import base64

from flask import Blueprint, Response, current_app, request
from flask_limiter.util import get_remote_address
from sqlalchemy.exc import SQLAlchemyError

from extensions import db, limiter
from identity import current_identity
from models import CDN_DATA_MAX_LENGTH, CdnLog

lab_cdn_bp = Blueprint("lab_cdn", __name__)

_TRANSPARENT_GIF = base64.b64decode(
    "R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"
)

_WIDGET_JS = (
    "/* widget bootstrap */\n"
    "(function () {\n"
    "  window.widgetLoaded = true;\n"
    "})();\n"
)


@lab_cdn_bp.get("/_cdn/jsonp")
def jsonp() -> Response:
    """Return the requested callback body as JavaScript."""
    callback = request.args.get("callback")
    if callback is None:
        callback = ""
    response = Response(callback, mimetype="application/javascript")
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@lab_cdn_bp.get("/_cdn/widget.js")
def widget_js() -> Response:
    """Static bootstrap script for pages that embed the widget."""
    response = Response(_WIDGET_JS, mimetype="application/javascript")
    response.headers["Cache-Control"] = "public, max-age=300"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@lab_cdn_bp.get("/_cdn/log")
@limiter.limit("100 per minute", key_func=get_remote_address)
def log_beacon() -> Response:
    """Record one telemetry payload and answer with a 1x1 transparent image."""
    data = request.args.get("data")
    if data is None:
        data = ""
    if len(data) > CDN_DATA_MAX_LENGTH:
        response = Response(
            '{"error":"data_too_long"}',
            status=400,
            mimetype="application/json",
        )
        response.headers["Cache-Control"] = "no-store"
        return response

    identity = current_identity()
    user_id = identity.user_id if identity is not None else None
    user_agent = (request.user_agent.string or "")[:300] or None
    row = CdnLog(
        data=data,
        requester_user_id=user_id,
        requester_ip=(request.remote_addr or "")[:45] or None,
        user_agent=user_agent,
    )
    db.session.add(row)
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.warning(
            "cdn log write failed: len=%d user_id=%s", len(data), user_id
        )
    else:
        # Content is never logged; the row is the only copy.
        current_app.logger.info(
            "cdn log received: len=%d user_id=%s", len(data), user_id
        )

    response = Response(_TRANSPARENT_GIF, mimetype="image/gif")
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response
