"""``flask flag-selfcheck`` diagnostic for panel/lab FLAG_SECRET parity.

The command prints one line per seeded challenge containing the slug, a user id,
and the first six hex characters of the derived flag body. It never prints the
full flag or the secret.
"""

from __future__ import annotations

import click
from sqlalchemy import select

from extensions import db
from models import User
from security import expected_flag
from seed import CHALLENGES

_FLAG_PREFIX = "GdgAlgiers{"


def _flag_prefix(flag: str) -> str:
    """Return the first six hex characters of the flag body."""
    start = len(_FLAG_PREFIX)
    return flag[start : start + 6]


def register_selfcheck_cli(app) -> None:
    """Register ``flask flag-selfcheck`` on the panel app."""

    @app.cli.command("flag-selfcheck")
    def flag_selfcheck_command() -> None:
        """Print per-challenge flag prefixes for the first user (parity check)."""
        user = db.session.execute(select(User).order_by(User.id)).scalars().first()
        if user is None:
            raise click.ClickException(
                "No users in the database; sign up a user before running this check."
            )
        for item in CHALLENGES:
            slug = str(item["slug"])
            click.echo(
                f"{slug}\tuser_id={user.id}\t{_flag_prefix(expected_flag(user.id, slug))}"
            )
