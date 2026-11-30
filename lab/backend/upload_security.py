"""Upload hardening primitives for the lab.

Two rules drive this module:

* The client's `Content-Type` and filename are untrusted. The stored type comes
  from magic-byte sniffing, and the stored name is generated server-side.
* Stored files are served from a single flat directory. Nothing is executable
  and the served `Content-Type` is re-derived from the bytes on disk.

Accepted types are deliberately small: PNG, JPEG, GIF, WebP, and UTF-8 text.
"""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from pathlib import Path

MAX_UPLOAD_BYTES = 2 * 1024 * 1024  # 2 MB
MAX_ORIGINAL_NAME = 120
READ_CHUNK = MAX_UPLOAD_BYTES + 1


@dataclass(frozen=True)
class UploadKind:
    """A sniffed upload type and the metadata used to serve it."""

    mime: str
    extension: str
    inline: bool

    @property
    def is_image(self) -> bool:
        return self.inline


PNG = UploadKind("image/png", ".png", True)
JPEG = UploadKind("image/jpeg", ".jpg", True)
GIF = UploadKind("image/gif", ".gif", True)
WEBP = UploadKind("image/webp", ".webp", True)
TEXT = UploadKind("text/plain", ".txt", False)

_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_JPEG_SIGNATURE = b"\xff\xd8\xff"
_GIF_SIGNATURES = (b"GIF87a", b"GIF89a")
_UTF8_BOM = b"\xef\xbb\xbf"


def _looks_like_text(data: bytes) -> bool:
    """Accept well-formed UTF-8 with no NULs or non-printable control bytes."""
    if not data:
        return False
    if b"\x00" in data:
        return False
    if data.startswith(_UTF8_BOM):
        data = data[len(_UTF8_BOM) :]
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return all(character in "\n\r\t" or character.isprintable() for character in text)


def sniff_upload(data: bytes) -> UploadKind | None:
    """Identify an allowed upload from its leading bytes, ignoring headers."""
    if data.startswith(_PNG_SIGNATURE):
        return PNG
    if data.startswith(_JPEG_SIGNATURE):
        return JPEG
    if data.startswith(_GIF_SIGNATURES):
        return GIF
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return WEBP
    if _looks_like_text(data):
        return TEXT
    return None


def sniff_file(path: Path) -> UploadKind | None:
    """Re-sniff a stored file; oversized or unreadable files are rejected."""
    try:
        with path.open("rb") as handle:
            data = handle.read(READ_CHUNK)
    except OSError:
        return None
    if len(data) > MAX_UPLOAD_BYTES:
        return None
    return sniff_upload(data)


def display_name(raw_name: str | None) -> str:
    """Return a short, display-only basename. Never used as a path."""
    candidate = (raw_name or "").replace("\\", "/").rsplit("/", 1)[-1]
    candidate = "".join(
        character for character in candidate if character.isprintable()
    ).strip()
    if not candidate:
        return "upload"
    return candidate[:MAX_ORIGINAL_NAME]


def store_bytes(directory: Path, data: bytes, extension: str) -> str:
    """Write bytes to a fresh random filename and return that filename.

    `O_EXCL` makes the create atomic, so two uploads can never overwrite each
    other even if `token_urlsafe` produced the same value.
    """
    directory.mkdir(parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    for _ in range(8):
        filename = f"{secrets.token_urlsafe(24)}{extension}"
        path = directory / filename
        try:
            descriptor = os.open(path, flags, 0o600)
        except FileExistsError:
            continue
        try:
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(data)
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        return filename
    raise RuntimeError("could not allocate a unique upload filename")
