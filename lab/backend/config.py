"""Environment-driven configuration for the CTF backends.

Secrets are read from the environment only. In development, insecure
placeholders keep the scaffold runnable; production refuses to boot without
explicit secrets.
"""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

_DEV_SECRET = "dev-only-insecure-change-me"  # noqa: S105 - development fallback only


def _env(name: str, default: str | None = None) -> str | None:
    """Return a non-empty environment value or ``default``."""
    value = os.environ.get(name)
    return value if value not in (None, "") else default


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_path(name: str, default: Path) -> Path:
    raw = _env(name)
    return Path(raw).expanduser().resolve() if raw else default.resolve()


class Config:
    """Base configuration used by both panel and lab."""

    APP_ENV = (_env("FLASK_ENV", "development") or "development").strip().lower()
    IS_PRODUCTION = APP_ENV == "production"

    # Never ship real defaults in production: validate_config() enforces this.
    SECRET_KEY = _env("FLASK_SECRET_KEY", None if IS_PRODUCTION else _DEV_SECRET)
    JWT_SECRET = _env("JWT_SECRET", None if IS_PRODUCTION else _DEV_SECRET)
    FLAG_SECRET = _env("FLAG_SECRET", None if IS_PRODUCTION else _DEV_SECRET)

    SQLALCHEMY_DATABASE_URI = _env("DATABASE_URL", "sqlite:///./app.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    # Secure cookie baseline. HTTPS deployments must set COOKIE_SECURE=true.
    SESSION_COOKIE_NAME = _env("SESSION_COOKIE_NAME", "gdg_ctf")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _env_bool("COOKIE_SECURE", False)
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_SECURE = SESSION_COOKIE_SECURE

    # Built React app served by the Flask catch-all. Can be overridden in prod.
    SPA_DIST_DIR = str(_env_path("SPA_DIST_DIR", BASE_DIR.parent / "frontend" / "dist"))
    # Panel uses "", lab overrides to "/lab".
    SPA_URL_PREFIX = ""


def validate_config(app) -> None:
    """Fail fast on unsafe production configuration."""
    if app.config["IS_PRODUCTION"]:
        required = {
            "FLASK_SECRET_KEY": "SECRET_KEY",
            "JWT_SECRET": "JWT_SECRET",
            "FLAG_SECRET": "FLAG_SECRET",
        }
        missing = [name for name, key in required.items() if not app.config.get(key)]
        if missing:
            raise RuntimeError(
                "Refusing to start in production without required secrets: "
                + ", ".join(missing)
            )
        if not app.config["SESSION_COOKIE_SECURE"]:
            app.logger.warning(
                "COOKIE_SECURE is false in production; session cookies will be "
                "sent over plain HTTP. Set COOKIE_SECURE=true behind ngrok HTTPS."
            )
    else:
        if app.config.get("SECRET_KEY") == _DEV_SECRET:
            app.logger.warning(
                "Using development secret placeholders. Configure .env before "
                "deploying or sharing the instance."
            )
