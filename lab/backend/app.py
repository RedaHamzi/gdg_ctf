"""GDG Algiers CTF — lab backend application factory.

The lab is mounted under /lab by Caddy; its SPA catch-all, assets, and API
routes all live below that prefix. Auth is stateless: the lab only verifies
panel-issued JWTs with the shared JWT_SECRET and never touches the panel DB.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

from flask import Flask, Response, g, jsonify, redirect, request, send_from_directory
from flask_limiter.errors import RateLimitExceeded
from werkzeug.exceptions import HTTPException, NotFound
from werkzeug.middleware.proxy_fix import ProxyFix

from config import Config, validate_config
from csp import register_csp
from extensions import db, limiter
from routes.auth import auth_bp
from routes.health import health_bp
from routes.lab_bot import lab_bot_bp
from routes.lab_cdn import lab_cdn_bp
from routes.lab_context import lab_context_bp
from routes.lab_experimental import lab_experimental_bp
from routes.lab_init import lab_init_bp
from routes.lab_reports import lab_reports_bp
from routes.lab_state import lab_state_bp
from routes.lab_workspace import lab_workspace_bp
from routes.social import social_bp
from routes.uploads import uploads_bp
from selfcheck import register_selfcheck_cli
from security import (
    CSRF_EXEMPT_ENDPOINTS,
    CSRF_HEADER_NAME,
    SAFE_METHODS,
    TokenError,
    bootstrap_csrf_cookie,
    configure_csrf_secret,
    decode_access_token,
    verify_csrf,
)

API_ERROR_CODES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    413: "payload_too_large",
    415: "unsupported_media_type",
    429: "rate_limited",
    500: "internal_server_error",
}


class LabConfig(Config):
    """Lab-specific configuration: everything is served under /lab."""

    SPA_URL_PREFIX = "/lab"
    API_URL_PREFIX = "/lab/api"
    # Hard ceiling for multipart requests; the route enforces the real 2 MB cap
    # on the file itself so multipart overhead never rejects a valid upload.
    MAX_CONTENT_LENGTH = 3 * 1024 * 1024


FLAG_SECRET_MIN_LENGTH = 24

# Access logs must never carry a beacon payload: strip the query string of the
# telemetry path before the development server writes the request line.
_BEACON_QUERY = re.compile(r"(/_cdn/log)\?\S*")


class _BeaconQueryFilter(logging.Filter):
    """Redact telemetry query strings from access-log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except Exception:  # pragma: no cover - defensive
            return True
        if "/_cdn/log?" not in message:
            return True
        record.msg = _BEACON_QUERY.sub(r"\1", message)
        record.args = ()
        return True


def _install_access_log_redaction() -> None:
    """Attach the filter once to the loggers that print request lines."""
    for name in ("werkzeug", "waitress"):
        logger = logging.getLogger(name)
        if not any(isinstance(item, _BeaconQueryFilter) for item in logger.filters):
            logger.addFilter(_BeaconQueryFilter())


def _validate_flag_secret(app: Flask) -> None:
    """Fail closed unless FLAG_SECRET is present and long enough."""
    secret = app.config.get("FLAG_SECRET")
    if not isinstance(secret, str) or len(secret) < FLAG_SECRET_MIN_LENGTH:
        raise RuntimeError(
            "FLAG_SECRET must be at least 24 chars; panel and lab must share "
            "the same value"
        )
    app.logger.info(
        "FLAG_SECRET loaded (len=%d). Ensure panel and lab share the same value.",
        len(secret),
    )


def _is_api_path(path: str, api_prefix: str) -> bool:
    return path == api_prefix or path.startswith(f"{api_prefix}/")


def _request_claims(app: Flask) -> dict[str, Any] | None:
    """Return verified JWT claims for the current request, or None."""
    token = request.cookies.get(str(app.config["AUTH_COOKIE_NAME"]))
    try:
        return decode_access_token(token, app.config.get("JWT_SECRET"))
    except TokenError:
        return None


def _register_request_protection(app: Flask) -> None:
    @app.before_request
    def enforce_csrf():
        g.auth_claims = _request_claims(app)

        if request.method in SAFE_METHODS:
            return None
        if request.endpoint in CSRF_EXEMPT_ENDPOINTS:
            return None
        if g.auth_claims is None:
            return jsonify(error="unauthorized"), 401
        if not verify_csrf(
            request.headers.get(CSRF_HEADER_NAME), g.auth_claims.get("jti")
        ):
            return jsonify(error="csrf"), 403
        return None

    @app.after_request
    def finalize_response(response: Response) -> Response:
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")

        api_prefix = app.config["API_URL_PREFIX"]
        if _is_api_path(request.path, api_prefix):
            response.headers["Cache-Control"] = "no-store"

        bootstrap_csrf_cookie(
            response,
            getattr(g, "auth_claims", None),
            secure=bool(app.config["COOKIE_SECURE"]),
        )
        return response


def _register_error_handlers(app: Flask) -> None:
    api_prefix = app.config["API_URL_PREFIX"]

    @app.errorhandler(RateLimitExceeded)
    def handle_rate_limited(error: RateLimitExceeded):
        retry_after = 60
        try:
            retry_after = int(error.limit.limit.get_expiry())
        except Exception:  # pragma: no cover - defensive fallback
            retry_after = 60
        response = jsonify(error="rate_limited", retry_after=retry_after)
        response.status_code = 429
        response.headers["Retry-After"] = str(retry_after)
        return response

    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException):
        if _is_api_path(request.path, api_prefix):
            code = API_ERROR_CODES.get(error.code or 500, "error")
            return jsonify(error=code), error.code or 500
        return error


def _register_spa_routes(app: Flask, prefix: str) -> None:
    """Serve the built SPA, falling back to index.html for client routes."""
    dist_dir = Path(app.config["SPA_DIST_DIR"])
    normalized = prefix.rstrip("/")
    route_base = f"{normalized}/"

    @app.get(route_base)
    @app.get(f"{route_base}<path:path>")
    def spa(path: str = "") -> Response:
        if path == "api" or path.startswith("api/"):
            raise NotFound()

        if not dist_dir.is_dir():
            if app.config["IS_PRODUCTION"]:
                return jsonify(error="frontend_build_missing"), 503
            return jsonify(
                status="ok",
                message=(
                    "Frontend build not found. Run `npm run build`, or use the "
                    "Vite dev server (panel :5173, lab :5174)."
                ),
            )

        if path:
            requested = dist_dir / path
            try:
                return send_from_directory(dist_dir, path)
            except NotFound:
                if requested.suffix:
                    raise

        return send_from_directory(dist_dir, "index.html")


def create_app(config_object: type[Config] = LabConfig) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_object)
    # Surface startup diagnostics; no secret values are logged.
    app.logger.setLevel(logging.INFO)

    # Caddy is the single trusted hop (see infra/README.md).
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    _validate_flag_secret(app)
    validate_config(app)
    configure_csrf_secret(str(app.config["JWT_SECRET"]))

    db.init_app(app)
    limiter.init_app(app)

    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(lab_init_bp)
    app.register_blueprint(lab_state_bp)
    app.register_blueprint(lab_context_bp)
    app.register_blueprint(lab_workspace_bp)
    app.register_blueprint(social_bp)
    app.register_blueprint(uploads_bp)
    app.register_blueprint(lab_experimental_bp)
    app.register_blueprint(lab_cdn_bp)
    app.register_blueprint(lab_reports_bp)
    app.register_blueprint(lab_bot_bp)
    register_selfcheck_cli(app)

    # The lab owns its upload directory; it is gitignored and safe to recreate.
    Path(app.config["UPLOAD_DIR"]).mkdir(parents=True, exist_ok=True)

    _register_request_protection(app)
    register_csp(app)
    _install_access_log_redaction()
    _register_error_handlers(app)
    _register_spa_routes(app, app.config["SPA_URL_PREFIX"])

    if not app.config["IS_PRODUCTION"]:
        # Development-only bootstrap: the lab schema has no migration history
        # yet. Pre-event reset is "delete lab/backend/app.db and restart".
        with app.app_context():
            db.create_all()

    @app.get("/")
    def root_redirect() -> Response:
        return redirect("/lab/", code=308)

    return app


app = create_app()
