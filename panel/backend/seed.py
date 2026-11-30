# Copy is player-facing. Do not name the vulnerability class (cookies, localStorage, DOM clobbering, race condition, CSP, XSS) in description or hint.
"""Idempotent challenge seed data for the panel.

``flask seed-challenges`` upserts these rows by ``slug``. Re-running the
command never creates duplicates and refreshes any edited copy.
"""

from __future__ import annotations

import click
from sqlalchemy import select

from extensions import db
from models import CATEGORY_POINTS, SLUG_PATTERN, Challenge

CHALLENGES: list[dict[str, object]] = [
    {
        "slug": "cookie-hunt",
        "title": "Cookie Monster",
        "category": "easy",
        "points": 5,
        "order_index": 1,
        "description": "Your session is sweeter than you think. Take a bite and see.",
        "what_to_know": (
            "Sessions are tracked in your browser. Every request carries proof of "
            "who you are. Where do you keep that proof?"
        ),
        "hint": "Not everything stored looks readable. Some strings just need the right decoder.",
    },
    {
        "slug": "hidden-in-plain-sight",
        "title": "Hidden in Plain Sight",
        "category": "easy",
        "points": 5,
        "order_index": 2,
        "description": "The page shows you what it wants you to see. What is it not showing you?",
        "what_to_know": (
            "A rendered page is not the same as its source. Browsers will happily "
            "draw things you never notice."
        ),
        "hint": "What you see is a filtered version. Look at what is there but not drawn.",
    },
    {
        "slug": "storage-hunt",
        "title": "Local Storage Hunter",
        "category": "easy",
        "points": 5,
        "order_index": 3,
        "description": "Some memories don't live on the server. They stay with you.",
        "what_to_know": (
            "Browsers store more than cookies. Some storage survives reloads and "
            "lives entirely on the client."
        ),
        "hint": (
            "Keys are cheap to hide. Values are what matter. Check what the app "
            "remembers about you."
        ),
    },
    {
        "slug": "dom-clobber",
        "title": "Clobber Time",
        "category": "medium",
        "points": 15,
        "order_index": 4,
        "description": "The page trusts its own reflection. Make it see something that isn't there.",
        "what_to_know": (
            "Web apps often read configuration from the DOM. What happens when "
            "user input and page config share the same namespace?"
        ),
        "hint": (
            "Names matter in the DOM. Two things can share one. Look at what the "
            "page reads before it decides."
        ),
    },
    {
        "slug": "race-upload",
        "title": "Race the Upload",
        "category": "medium",
        "points": 15,
        "order_index": 5,
        "description": "The uploader promises you only so many chances. Promises are just words.",
        "what_to_know": (
            "Any system that checks a limit and then enforces it has two steps. "
            "Two steps means a gap."
        ),
        "hint": (
            "Sequential requests respect the limit. Requests that arrive together "
            "might not agree on the count."
        ),
    },
    {
        "slug": "csp-xss-chain",
        "title": "The CSP Puzzle",
        "category": "hard",
        "points": 40,
        "order_index": 6,
        "description": (
            "An admin reviews every reported post. Whatever you leave in your post, "
            "they will see — but only if you can get past the walls first."
        ),
        "what_to_know": (
            "Modern pages defend against injected scripts. The defense is a "
            "policy, and policies have edges."
        ),
        "hint": (
            "Read the security policy the server sends. Not every allowed source is "
            "as safe as it looks. When the walls are up, borrow the walls' own tools."
        ),
    },
]


def _validate_seed() -> None:
    seen_slugs: set[str] = set()
    seen_order: set[int] = set()
    for item in CHALLENGES:
        slug = str(item["slug"])
        if not SLUG_PATTERN.fullmatch(slug):
            raise ValueError(f"invalid slug in seed data: {slug!r}")
        if slug in seen_slugs:
            raise ValueError(f"duplicate slug in seed data: {slug!r}")
        seen_slugs.add(slug)

        order_index = int(item["order_index"])  # type: ignore[arg-type]
        if order_index in seen_order:
            raise ValueError(f"duplicate order_index in seed data: {order_index}")
        seen_order.add(order_index)

        category = str(item["category"])
        if CATEGORY_POINTS.get(category) != item["points"]:
            raise ValueError(
                f"points mismatch for {slug}: {category} requires "
                f"{CATEGORY_POINTS.get(category)}"
            )


def seed_challenges() -> int:
    """Upsert every seeded challenge by slug; return the number of rows."""
    _validate_seed()
    # Upsert keyed on the immutable slug, never the database id: re-seeding
    # refreshes copy in place, so solves/submissions keep their challenge_id.
    for item in CHALLENGES:
        existing = db.session.execute(
            select(Challenge).where(Challenge.slug == item["slug"])
        ).scalar_one_or_none()
        if existing is None:
            db.session.add(Challenge(**item))
        else:
            for field, value in item.items():
                setattr(existing, field, value)
    db.session.commit()
    return len(CHALLENGES)


def register_cli(app) -> None:
    """Register the ``flask seed-challenges`` command on the panel app."""

    @app.cli.command("seed-challenges")
    def seed_challenges_command() -> None:
        """Create or update the six built-in challenges (idempotent)."""
        count = seed_challenges()
        click.echo(f"Seeded {count} challenges.")
