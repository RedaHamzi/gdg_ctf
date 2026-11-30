"""Database model base.

Phase 0 intentionally defines no tables. Concrete models (users, challenges,
submissions, ...) are added in later phases and must inherit from ``Base``.
"""

from __future__ import annotations

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Declarative base shared by every SQLAlchemy model."""

    pass
