"""SQLAlchemy models for the lab app database.

The lab is stateless with respect to identity: there is no `users` table and no
row ever references the panel database. Author identity is denormalised from
verified JWT claims as a lowercase username so the lab can render its social
surface without a cross-database join.

Phase 3 creates the schema only. Challenge payloads (and any challenge-specific
behaviour) deliberately live in later phases.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    event,
)
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Upload credits granted per participant. Phase 5 owns the reset/race logic;
# Phase 3 only needs the schema and a single atomic decrement.
UPLOAD_CREDITS_TOTAL = 5

TITLE_MAX_LENGTH = 120
POST_BODY_MAX_LENGTH = 4000
COMMENT_BODY_MAX_LENGTH = 1000
PROFILE_BIO_MAX_LENGTH = 500


def utcnow() -> datetime:
    """Return a naive UTC timestamp (SQLite does not preserve tzinfo)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def isoformat_utc(value: datetime) -> str:
    """Serialise a stored naive UTC datetime with an explicit UTC offset."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


class Base(DeclarativeBase):
    """Declarative base shared by every SQLAlchemy model."""

    pass


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
    """Enforce ON DELETE CASCADE on SQLite (off by default per connection)."""
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
        finally:
            cursor.close()


class Post(Base):
    """A feed post authored by a signed-in participant."""

    __tablename__ = "posts"
    __table_args__ = (
        CheckConstraint(
            "length(title) BETWEEN 1 AND 120", name="ck_posts_title_length"
        ),
        CheckConstraint(
            "length(body) BETWEEN 1 AND 4000", name="ck_posts_body_length"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    author_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    # Denormalised from the JWT and stored lowercased; never a FK to the panel.
    author_username: Mapped[str] = mapped_column(
        String(20), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    def to_summary_dict(self, comment_count: int) -> dict[str, object]:
        return {
            "id": self.id,
            "title": self.title,
            "body_preview": self.body[:200],
            "author_username": self.author_username,
            "created_at": isoformat_utc(self.created_at),
            "comment_count": comment_count,
        }

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "title": self.title,
            "body": self.body,
            "author_username": self.author_username,
            "created_at": isoformat_utc(self.created_at),
        }


# SQLite can scan a (created_at) index backwards, so this serves the newest-first
# feed and the `before` keyset pagination without a filesort on small tables.
Index("ix_posts_created_at_desc", Post.created_at.desc())


class Comment(Base):
    """A comment on a feed post. Bodies are always rendered as plain text."""

    __tablename__ = "comments"
    __table_args__ = (
        CheckConstraint(
            "length(body) BETWEEN 1 AND 1000", name="ck_comments_body_length"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    post_id: Mapped[int] = mapped_column(
        ForeignKey("posts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    author_id: Mapped[int] = mapped_column(Integer, nullable=False)
    author_username: Mapped[str] = mapped_column(String(20), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "author_username": self.author_username,
            "body": self.body,
            "created_at": isoformat_utc(self.created_at),
        }


class Report(Base):
    """One report per (post, reporter). Unique so repeat clicks are cheap."""

    __tablename__ = "reports"
    __table_args__ = (
        UniqueConstraint("post_id", "reporter_id", name="uq_reports_post_reporter"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    post_id: Mapped[int] = mapped_column(
        ForeignKey("posts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reporter_id: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )


class AvatarUpload(Base):
    """Metadata for a stored upload. The filesystem name is server-generated."""

    __tablename__ = "avatar_uploads"
    __table_args__ = (
        CheckConstraint("size_bytes BETWEEN 1 AND 2097152", name="ck_uploads_size"),
        Index("ix_avatar_uploads_user_created", "user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    filename: Mapped[str] = mapped_column(String(120), nullable=False)
    original_name: Mapped[str] = mapped_column(String(120), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "filename": self.filename,
            "url": f"/lab/uploads/{self.filename}",
            "original_name": self.original_name,
            "size_bytes": self.size_bytes,
            "created_at": isoformat_utc(self.created_at),
        }


class ProfileBio(Base):
    """Free-form profile text for one participant.

    The username is denormalised from verified JWT claims, exactly like post
    authorship, so the lab can resolve a profile without a users table.
    """

    __tablename__ = "profile_bios"
    __table_args__ = (
        CheckConstraint(
            f"length(bio) BETWEEN 0 AND {PROFILE_BIO_MAX_LENGTH}",
            name="ck_profile_bios_length",
        ),
    )

    user_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(
        String(20), nullable=False, unique=True, index=True
    )
    bio: Mapped[str] = mapped_column(Text, nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )


class ExperimentalUpload(Base):
    """Metadata for files stored through the experimental upload path.

    Kept separate from `avatar_uploads` so the profile page can show the two
    paths independently and the standard uploader's bookkeeping is untouched.
    """

    __tablename__ = "experimental_uploads"
    __table_args__ = (
        CheckConstraint(
            "size_bytes BETWEEN 1 AND 2097152", name="ck_experimental_uploads_size"
        ),
        Index("ix_experimental_uploads_user_created", "user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    filename: Mapped[str] = mapped_column(String(120), nullable=False)
    original_name: Mapped[str] = mapped_column(String(120), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "filename": self.filename,
            "url": f"/lab/uploads/{self.filename}",
            "original_name": self.original_name,
            "size_bytes": self.size_bytes,
            "created_at": isoformat_utc(self.created_at),
        }


class UploadCredit(Base):
    """Per-user upload allowance. Phase 5 owns resets and race hardening."""

    __tablename__ = "upload_credits"
    __table_args__ = (
        CheckConstraint(
            "credits_remaining BETWEEN 0 AND 5", name="ck_upload_credits_range"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    credits_remaining: Mapped[int] = mapped_column(
        Integer, nullable=False, default=UPLOAD_CREDITS_TOTAL
    )
    last_reset_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
