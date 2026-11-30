"""SQLAlchemy models for the panel database.

Phase 2 introduces the challenge catalogue and turns the Phase 1
``submissions`` / ``solves`` placeholders into real foreign-keyed tables.
Raw flags are never stored: ``submissions.submitted_hash`` keeps a SHA-256
digest of the stripped submitted value.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, validates

# Challenge slugs are stable, human-readable identifiers. The database column is
# String(32); this pattern is also enforced by the seed command and the submit
# endpoint as defence in depth.
SLUG_PATTERN = re.compile(r"^[a-z0-9-]{3,32}$")

CATEGORY_POINTS = {"easy": 5, "medium": 15, "hard": 40}


def utcnow() -> datetime:
    """Return a naive UTC timestamp (SQLite does not preserve tzinfo)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    """Declarative base shared by every SQLAlchemy model."""

    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Stored lowercased; the unique index therefore enforces case-insensitive
    # uniqueness for usernames and emails.
    username: Mapped[str] = mapped_column(String(20), nullable=False, unique=True, index=True)
    email: Mapped[str] = mapped_column(String(254), nullable=False, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    def to_public_dict(self) -> dict[str, object]:
        return {"id": self.id, "username": self.username, "email": self.email}


class Challenge(Base):
    """A CTF challenge shown in the panel and (later) in the lab."""

    __tablename__ = "challenges"
    __table_args__ = (
        CheckConstraint(
            "category IN ('easy', 'medium', 'hard')",
            name="ck_challenges_category",
        ),
        CheckConstraint(
            "(category = 'easy' AND points = 5) "
            "OR (category = 'medium' AND points = 15) "
            "OR (category = 'hard' AND points = 40)",
            name="ck_challenges_points",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(
        String(32), nullable=False, unique=True, index=True
    )
    title: Mapped[str] = mapped_column(String(80), nullable=False)
    category: Mapped[str] = mapped_column(String(16), nullable=False)
    points: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    what_to_know: Mapped[str] = mapped_column(Text, nullable=False)
    hint: Mapped[str | None] = mapped_column(Text, nullable=True)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)

    @validates("slug")
    def _validate_slug(self, _key: str, value: str) -> str:
        if not isinstance(value, str) or not SLUG_PATTERN.fullmatch(value):
            raise ValueError(f"invalid challenge slug: {value!r}")
        return value

    def to_public_dict(self) -> dict[str, object]:
        return {
            "slug": self.slug,
            "title": self.title,
            "category": self.category,
            "points": self.points,
            "description": self.description,
            "what_to_know": self.what_to_know,
            "hint": self.hint,
        }


class Submission(Base):
    """Audit trail for flag attempts. Raw flags are never persisted."""

    __tablename__ = "submissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    challenge_id: Mapped[int] = mapped_column(
        ForeignKey("challenges.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Never store raw flags: keep a SHA-256 digest of the stripped value.
    submitted_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )


class Solve(Base):
    """Solve ledger; one row per (user, challenge)."""

    __tablename__ = "solves"
    __table_args__ = (
        UniqueConstraint("user_id", "challenge_id", name="uq_solves_user_challenge"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    challenge_id: Mapped[int] = mapped_column(
        ForeignKey("challenges.id", ondelete="CASCADE"), nullable=False, index=True
    )
    solved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
