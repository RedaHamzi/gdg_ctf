"""GDG Algiers CTF — lab backend application factory (Phase 0).

The lab is mounted under /lab by Caddy; its SPA catch-all, assets, and future
API routes all live below that prefix.
"""

from __future__ import annotations

from pathlib import Path

from flask import Flask, Response, jsonify, redirect, send_from_directory
from werkzeug.exceptions import NotFound

from config import Config, validate_config
from extensions import db
from routes.health import health_bp


class LabConfig(Config):
    """Lab-specific configuration: everything is served under /lab."""

    SPA_URL_PREFIX = "/lab"


def _register_security_headers(app: Flask) -> None:
    @app.after_request
    def add_security_headers(response: Response) -> Response:
        # CSP is intentionally omitted until the hard XSS challenge defines it.
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response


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


def create_app(config_object: type[Config] = LabConfig) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_object)

    validate_config(app)

    db.init_app(app)
    app.register_blueprint(health_bp)

    _register_security_headers(app)
    _register_spa_routes(app, app.config["SPA_URL_PREFIX"])

    @app.get("/")
    def root_redirect() -> Response:
        return redirect("/lab/", code=308)

    return app


app = create_app()
