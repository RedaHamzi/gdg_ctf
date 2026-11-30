"""Challenge listing, progress, leaderboard, and flag submission.

Every endpoint here requires a valid panel JWT. ``POST /api/submit`` is also
protected by the global CSRF middleware and a per-user 10/min rate limit.
"""

from __future__ import annotations

import hmac
from datetime import datetime, timezone
from typing import Any

from flask import Blueprint, Response, current_app, g, jsonify, request
from flask_limiter.util import get_remote_address
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from extensions import db, limiter
from models import SLUG_PATTERN, Challenge, Solve, Submission, User
from security import TokenError, decode_access_token, expected_flag, hash_flag

challenges_bp = Blueprint("challenges", __name__, url_prefix="/api")

CATEGORIES = ("easy", "medium", "hard")


def _unauthorized() -> tuple[Response, int]:
    return jsonify(error="unauthorized"), 401


def _current_user() -> User | None:
    """Load the authenticated user from the claims cached by app.py."""
    claims = getattr(g, "auth_claims", None)
    if not isinstance(claims, dict):
        return None
    subject = claims.get("sub")
    if isinstance(subject, bool) or not isinstance(subject, int):
        return None
    return db.session.get(User, subject)


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


def _user_rate_key() -> str:
    """Rate-limit key scoped to the authenticated user id.

    Flask-Limiter's ``before_request`` may run before the app's CSRF hook, so
    decode the cookie directly when ``g.auth_claims`` is not populated yet.
    Anonymous requests fall back to the remote address (they are rejected with
    401 by the view anyway).
    """
    claims = getattr(g, "auth_claims", None)
    if not isinstance(claims, dict):
        token = request.cookies.get(str(current_app.config["AUTH_COOKIE_NAME"]))
        try:
            claims = decode_access_token(token, current_app.config.get("JWT_SECRET"))
        except TokenError:
            claims = None
    if isinstance(claims, dict):
        subject = claims.get("sub")
        if isinstance(subject, int) and not isinstance(subject, bool):
            return f"user:{subject}"
    return f"ip:{get_remote_address()}"


def _leaderboard_rows(limit: int | None = None):
    """Aggregate solves per user, ordered by the scoreboard tie-break rules."""
    total_score = func.sum(Challenge.points).label("total_score")
    solved_count = func.count(Solve.id).label("solved_count")
    last_solve_at = func.max(Solve.solved_at).label("last_solve_at")

    statement = (
        select(User.id, User.username, total_score, solved_count, last_solve_at)
        .join(Solve, Solve.user_id == User.id)
        .join(Challenge, Challenge.id == Solve.challenge_id)
        .group_by(User.id, User.username)
        .order_by(total_score.desc(), last_solve_at.asc(), User.username.asc())
    )
    if limit is not None:
        statement = statement.limit(limit)
    return db.session.execute(statement).all()


def _rank_for(user_id: int) -> int:
    rows = _leaderboard_rows()
    for index, row in enumerate(rows, start=1):
        if row.id == user_id:
            return index
    # A user with no solves sits just below everyone on the board.
    return len(rows) + 1


def _score_for(user_id: int) -> int:
    value = db.session.scalar(
        select(func.coalesce(func.sum(Challenge.points), 0))
        .select_from(Solve)
        .join(Challenge, Challenge.id == Solve.challenge_id)
        .where(Solve.user_id == user_id)
    )
    return int(value or 0)


@challenges_bp.get("/challenges")
def list_challenges() -> Response:
    user = _current_user()
    if user is None:
        return _unauthorized()

    challenges = (
        db.session.execute(select(Challenge).order_by(Challenge.order_index))
        .scalars()
        .all()
    )
    solves = {
        row.challenge_id: row.solved_at
        for row in db.session.execute(
            select(Solve).where(Solve.user_id == user.id)
        ).scalars()
    }

    payload = []
    for challenge in challenges:
        item: dict[str, Any] = challenge.to_public_dict()
        item["solved"] = challenge.id in solves
        item["solved_at"] = _iso(solves.get(challenge.id))
        payload.append(item)
    return jsonify(challenges=payload)


@challenges_bp.get("/me/progress")
def my_progress() -> Response:
    user = _current_user()
    if user is None:
        return _unauthorized()

    solved_rows = db.session.execute(
        select(Challenge.slug, Challenge.points, Solve.solved_at)
        .join(Solve, Solve.challenge_id == Challenge.id)
        .where(Solve.user_id == user.id)
        .order_by(Solve.solved_at)
    ).all()

    per_category: dict[str, dict[str, int]] = {}
    for category in CATEGORIES:
        total = db.session.scalar(
            select(func.count(Challenge.id)).where(Challenge.category == category)
        )
        solved = db.session.scalar(
            select(func.count(Solve.id))
            .select_from(Solve)
            .join(Challenge, Challenge.id == Solve.challenge_id)
            .where(Solve.user_id == user.id, Challenge.category == category)
        )
        per_category[category] = {
            "solved": int(solved or 0),
            "total": int(total or 0),
        }

    submissions_count = db.session.scalar(
        select(func.count(Submission.id)).where(Submission.user_id == user.id)
    )

    return jsonify(
        total_score=_score_for(user.id),
        solved_count=len(solved_rows),
        rank=_rank_for(user.id),
        per_category=per_category,
        solved=[
            {
                "slug": row.slug,
                "points": row.points,
                "solved_at": _iso(row.solved_at),
            }
            for row in solved_rows
        ],
        submissions_count=int(submissions_count or 0),
    )


@challenges_bp.get("/leaderboard")
def leaderboard() -> Response:
    user = _current_user()
    if user is None:
        return _unauthorized()

    rows = _leaderboard_rows(limit=100)
    entries = [
        {
            "rank": index,
            "username": row.username,
            "total_score": int(row.total_score or 0),
            "solved_count": int(row.solved_count or 0),
        }
        for index, row in enumerate(rows, start=1)
    ]
    return jsonify(
        entries=entries,
        updated_at=datetime.now(timezone.utc).isoformat(),
    )


@challenges_bp.post("/submit")
@limiter.limit("10 per minute", key_func=_user_rate_key)
def submit_flag() -> Response:
    user = _current_user()
    if user is None:
        return _unauthorized()

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="invalid_flag"), 400

    slug = payload.get("slug")
    if not isinstance(slug, str) or not SLUG_PATTERN.fullmatch(slug):
        return jsonify(error="not_found"), 404

    challenge = db.session.execute(
        select(Challenge).where(Challenge.slug == slug)
    ).scalar_one_or_none()
    if challenge is None:
        return jsonify(error="not_found"), 404

    raw_flag = payload.get("flag")
    if not isinstance(raw_flag, str):
        return jsonify(error="invalid_flag"), 400
    submitted = raw_flag.strip()
    if not submitted or len(raw_flag) > 200:
        return jsonify(error="invalid_flag"), 400

    digest = hash_flag(submitted)

    # Idempotent: an existing solve never double-scores and never penalises.
    existing_solve = db.session.execute(
        select(Solve).where(
            Solve.user_id == user.id, Solve.challenge_id == challenge.id
        )
    ).scalar_one_or_none()
    if existing_solve is not None:
        db.session.add(
            Submission(
                user_id=user.id,
                challenge_id=challenge.id,
                submitted_hash=digest,
                is_correct=True,
            )
        )
        db.session.commit()
        current_app.logger.info(
            "repeat submission: user_id=%s slug=%s hash=%s",
            user.id,
            slug,
            digest,
        )
        return jsonify(correct=True, already_solved=True, points_earned=0)

    expected = expected_flag(user.id, challenge.slug)
    if not hmac.compare_digest(submitted, expected):
        db.session.add(
            Submission(
                user_id=user.id,
                challenge_id=challenge.id,
                submitted_hash=digest,
                is_correct=False,
            )
        )
        db.session.commit()
        # Log only the hash, never the raw submitted flag.
        current_app.logger.info(
            "wrong flag: user_id=%s slug=%s hash=%s", user.id, slug, digest
        )
        return jsonify(correct=False, reason="wrong")

    # Correct: audit row + solve in one transaction. The composite unique
    # constraint makes a concurrent duplicate collapse to already_solved.
    db.session.add(
        Submission(
            user_id=user.id,
            challenge_id=challenge.id,
            submitted_hash=digest,
            is_correct=True,
        )
    )
    db.session.add(Solve(user_id=user.id, challenge_id=challenge.id))
    try:
        # Flush (not commit) so the audit row and solve participate in one
        # transaction while the new total/rank are computed from the same
        # transaction's view.
        db.session.flush()
        total_score = _score_for(user.id)
        rank = _rank_for(user.id)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        current_app.logger.info(
            "race resolved: user_id=%s slug=%s hash=%s", user.id, slug, digest
        )
        return jsonify(correct=True, already_solved=True, points_earned=0)

    current_app.logger.info(
        "correct flag: user_id=%s slug=%s hash=%s", user.id, slug, digest
    )
    return jsonify(
        correct=True,
        already_solved=False,
        points_earned=challenge.points,
        total_score=total_score,
        rank=rank,
    )
