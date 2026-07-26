"""Deterministic figure and table extraction for Paper2Poster."""

from .extractor import VisualExtractionError, extract_visual_assets
from .models import VisualExtractionResult

__all__ = [
    "VisualExtractionError",
    "VisualExtractionResult",
    "extract_visual_assets",
]
