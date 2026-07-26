"""Backend contract for PDF extraction engines."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from ..models import RawDocument


class ParserError(RuntimeError):
    """Raised when a PDF cannot be parsed into the shared raw model."""


class PDFBackend(ABC):
    """Convert a PDF into backend-independent pages and text blocks.

    Marker and GROBID adapters should implement this interface and return the
    same RawDocument model. They must not call an LLM from this pipeline.
    """

    name: str

    @abstractmethod
    def extract(self, pdf_path: Path) -> RawDocument:
        """Extract metadata, pages, and positioned text blocks."""
