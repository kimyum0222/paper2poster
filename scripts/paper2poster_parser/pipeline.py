"""Public parsing pipeline."""

from __future__ import annotations

from pathlib import Path

from .backends import get_backend
from .models import PaperRepresentation
from .structure import build_representation


def parse_pdf(
    pdf_path: str | Path,
    *,
    backend_name: str = "pymupdf",
) -> PaperRepresentation:
    """Parse a PDF with the selected backend and build basic text structure."""
    backend = get_backend(backend_name)
    raw_document = backend.extract(Path(pdf_path))
    return build_representation(raw_document)
