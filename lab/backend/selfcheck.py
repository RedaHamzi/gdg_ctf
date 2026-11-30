"""``flask flag-selfcheck`` diagnostic for panel/lab FLAG_SECRET parity.

The lab has no users table, so the command takes ``--user-id`` explicitly. It
prints one line per challenge containing the slug, the user id, and the first
six hex characters of the derived flag body. It never prints the full flag or
the secret.
"""

from __future__ import annotations

import click

from security import expected_flag

# Stable challenge identifiers; must match panel/backend/seed.py.
CHALLENGE_SLUGS = (
    "cookie-hunt",
    "hidden-in-plain-sight",
    "storage-hunt",
    "dom-clobber",
    "race-upload",
    "csp-xss-chain",
)

_FLAG_PREFIX = "GdgAlgiers{"


def _flag_prefix(flag: str) -> str:
    """Return the first six hex characters of the flag body."""
    start = len(_FLAG_PREFIX)
    return flag[start : start + 6]


def register_selfcheck_cli(app) -> None:
    """Register ``flask flag-selfcheck`` on the lab app."""

    @app.cli.command("flag-selfcheck")
    @click.option(
        "--user-id",
        "user_id",
        type=click.IntRange(min=1),
        required=True,
        help="Panel user id to derive flags for (the lab has no users table).",
    )
    def flag_selfcheck_command(user_id: int) -> None:
        """Print per-challenge flag prefixes for the given user id."""
        for slug in CHALLENGE_SLUGS:
            click.echo(
                f"{slug}\tuser_id={user_id}\t{_flag_prefix(expected_flag(user_id, slug))}"
            )
