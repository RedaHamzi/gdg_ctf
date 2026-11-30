"""GDG Algiers CTF — panel backend application factory."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from flask import Flask, Response, g, jsonify, request, send_from_directory
from flask_limiter.errors import RateLimitExceeded
from werkzeug.exceptions import HTTPException, NotFound
from werkzeug.middleware.proxy_fix import ProxyFix

from config import Config, validate_config
from extensions import db, limiter, migrate
from routes.auth import auth_bp
from routes.challenges import challenges_bp
from routes.health import health_bp
from seed import register_cli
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
    500: "internal_server_error",
}


FLAG_SECRET_MIN_LENGTH = 24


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
    """Security headers, CSRF sync, CSRF enforcement, no-store for APIs."""

    @app.before_request
    def enforce_csrf():
        # Cache the verified claims so after_request can sync the CSRF cookie
        # without decoding the JWT a second time.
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
        # CSP is intentionally omitted until the hard XSS challenge defines it.
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")

        api_prefix = app.config["API_URL_PREFIX"]
        if _is_api_path(request.path, api_prefix):
            # Auth and API responses must never be cached by browsers/proxies.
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
        # Never return HTML for an API call.
        if _is_api_path(request.path, api_prefix):
            code = API_ERROR_CODES.get(error.code or 500, "error")
            return jsonify(error=code), error.code or 500
        return error


def _register_spa_routes(app: Flask, prefix: str) -> None:
    """Serve the built SPA, falling back to index.html for client routes.

    With prefix "/lab", all routes live under /lab; with "" they live at root.
    API namespaces are excluded from the fallback so unknown API calls stay 404.
    """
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
                # Missing asset files should 404; extensionless paths are SPA routes.
                if requested.suffix:
                    raise

        return send_from_directory(dist_dir, "index.html")


def create_app(config_object: type[Config] = Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_object)
    # Surface startup diagnostics and the submission audit trail (no secrets or
    # raw flags are logged).
    app.logger.setLevel(logging.INFO)

    # Caddy is the single trusted hop: use its X-Forwarded-* headers so
    # per-IP rate limits see the real client. Backends must stay loopback-only.
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    _validate_flag_secret(app)
    validate_config(app)
    configure_csrf_secret(str(app.config["JWT_SECRET"]))

    db.init_app(app)
    migrate.init_app(app, db)
    limiter.init_app(app)

    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(challenges_bp)
    register_cli(app)
    register_selfcheck_cli(app)

    _register_request_protection(app)
    _register_error_handlers(app)
    _register_spa_routes(app, app.config["SPA_URL_PREFIX"])

    migrations_dir = Path(app.root_path) / "migrations"
    if not app.config["IS_PRODUCTION"] and not migrations_dir.is_dir():
        # Development convenience only, and only before migrations exist. Once
        # ``migrations/`` is committed every environment uses ``flask db
        # upgrade`` so create_all() can never race the migration history.
        with app.app_context():
            db.create_all()

    return app


app = create_app()
