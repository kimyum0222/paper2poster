"""Portable document identity and file-integrity helpers."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "1.0.0"


def file_sha256(path: str | Path) -> str:
    """Return a lowercase SHA-256 digest without loading the file at once."""
    source = Path(path).expanduser().resolve()
    digest = hashlib.sha256()
    with source.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_source_descriptor(
    path: str | Path,
    *,
    page_count: int,
) -> tuple[str, dict[str, Any]]:
    """Build a portable source record shared by all component artifacts."""
    source = Path(path).expanduser().resolve()
    sha256 = file_sha256(source)
    return (
        f"sha256:{sha256}",
        {
            "file_name": source.name,
            "sha256": sha256,
            "media_type": "application/pdf",
            "size_bytes": source.stat().st_size,
            "page_count": page_count,
        },
    )
