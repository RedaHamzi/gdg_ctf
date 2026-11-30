"""Shared extension instances.

The extensions are created here and bound to Flask apps in application
factories. Keep this module free of app-specific configuration.
"""

from __future__ import annotations

from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy

from models import Base

db = SQLAlchemy(model_class=Base)
# Schema migrations. Production runs ``flask db upgrade``; development uses the
# same migration history once it exists.
migrate = Migrate()

# In-memory limiter. Panel applies explicit per-route limits in routes/auth.py;
# the lab initialises the extension without rules for now.
limiter = Limiter(
    key_func=get_remote_address,
    storage_uri="memory://",
    headers_enabled=True,
)
