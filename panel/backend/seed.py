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
        "description": "Something tasty is hidden in your browser.",
        "what_to_know": (
            "Cookies are small data values set by the server. Check DevTools → "
            "Application → Cookies. Values may be encoded."
        ),
        "hint": (
            "Not every cookie value is readable. Try decoding any base64-looking "
            "string."
        ),
    },
    {
        "slug": "hidden-in-plain-sight",
        "title": "Hidden in Plain Sight",
        "category": "easy",
        "points": 5,
        "order_index": 2,
        "description": "Some elements on the page are not what they seem.",
        "what_to_know": (
            "Inspect the page source. Look for elements hidden with CSS or HTML "
            "comments."
        ),
        "hint": (
            "Right-click → Inspect. Select-all and see what isn't rendered."
        ),
    },
    {
        "slug": "storage-hunt",
        "title": "Local Storage Hunter",
        "category": "easy",
        "points": 5,
        "order_index": 3,
        "description": "Not everything is saved on the server.",
        "what_to_know": (
            "`localStorage` is browser-side persistent storage. DevTools → "
            "Application → Local Storage."
        ),
        "hint": "Look for suspicious keys. The value might be encoded.",
    },
    {
        "slug": "dom-clobber",
        "title": "Clobber Time",
        "category": "medium",
        "points": 15,
        "order_index": 4,
        "description": "Bend the DOM to your will.",
        "what_to_know": (
            "DOM clobbering lets injected HTML shadow JS globals via id/name "
            "attributes. The lab page's JS reads `window.config.isAdmin`."
        ),
        "hint": 'Inject an element with id="config" and name="isAdmin".',
    },
    {
        "slug": "race-upload",
        "title": "Race the Upload",
        "category": "medium",
        "points": 15,
        "order_index": 5,
        "description": "Sometimes two requests are better than one.",
        "what_to_know": (
            "Race conditions occur when a check is separated from the effect. "
            "Parallel requests can overwhelm a quota check."
        ),
        "hint": (
            "Use Burp Intruder or a threaded Python script to fire 30 parallel "
            "uploads."
        ),
    },
    {
        "slug": "csp-xss-chain",
        "title": "The CSP Puzzle",
        "category": "hard",
        "points": 40,
        "order_index": 6,
        "description": "An admin is watching. Impress them.",
        "what_to_know": (
            "CSP limits scripts, but allowlisted CDNs host JSONP endpoints that "
            "bypass it. The admin bot visits reported posts with a flag cookie."
        ),
        "hint": (
            "Examine the CSP header. Find a JSONP endpoint on the whitelisted "
            "CDN. Report your post to trigger the bot."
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
