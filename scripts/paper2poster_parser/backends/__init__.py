"""Registry for interchangeable PDF parsing backends."""

from __future__ import annotations

from collections.abc import Callable

from .base import PDFBackend, ParserError


BackendFactory = Callable[[], PDFBackend]


def _create_pymupdf_backend() -> PDFBackend:
    from .pymupdf_backend import PyMuPDFBackend

    return PyMuPDFBackend()


_BACKENDS: dict[str, BackendFactory] = {
    "pymupdf": _create_pymupdf_backend,
}


def register_backend(name: str, factory: BackendFactory) -> None:
    """Register a backend factory, for example a Marker or GROBID adapter."""
    normalized = name.strip().lower()
    if not normalized:
        raise ValueError("Backend name cannot be empty.")
    _BACKENDS[normalized] = factory


def available_backends() -> tuple[str, ...]:
    return tuple(sorted(_BACKENDS))


def get_backend(name: str) -> PDFBackend:
    normalized = name.strip().lower()
    try:
        factory = _BACKENDS[normalized]
    except KeyError as exc:
        choices = ", ".join(available_backends())
        raise ParserError(
            f"Unknown backend '{name}'. Available backends: {choices}."
        ) from exc
    return factory()


__all__ = [
    "PDFBackend",
    "ParserError",
    "available_backends",
    "get_backend",
    "register_backend",
]
