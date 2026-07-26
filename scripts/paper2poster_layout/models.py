"""Output models for page layout extraction."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from paper2poster_visuals.models import BBox


@dataclass
class LayoutElement:
    id: str
    type: str
    page: int
    bbox: BBox
    text: str | None
    ref_id: str | None
    label: str | None
    source_order: int
    confidence: dict[str, float]
    reading_order: int = -1
    column: str | None = None
    container_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "id": self.id,
            "type": self.type,
            "bbox": list(self.bbox),
            "reading_order": self.reading_order,
            "column": self.column,
            "confidence": self.confidence,
        }
        if self.text is not None:
            result["text"] = self.text
        if self.ref_id is not None:
            result["ref_id"] = self.ref_id
        if self.label is not None:
            result["label"] = self.label
        if self.container_id is not None:
            result["container_id"] = self.container_id
        return result


@dataclass(frozen=True)
class PageLayout:
    page: int
    width: float
    height: float
    structure: dict[str, Any]
    elements: tuple[LayoutElement, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "page": self.page,
            "width": self.width,
            "height": self.height,
            "structure": self.structure,
            "elements": [element.to_dict() for element in self.elements],
        }


@dataclass(frozen=True)
class LayoutResult:
    document_id: str
    source: dict[str, Any]
    pages: tuple[PageLayout, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "artifact_type": "paper2poster.layout",
            "schema_version": "1.0.0",
            "document_id": self.document_id,
            "source": self.source,
            "layout": {
                "coordinate_system": {
                    "origin": "top-left",
                    "unit": "pdf-point",
                    "bbox_format": ["x0", "y0", "x1", "y1"],
                },
                "pages": [page.to_dict() for page in self.pages],
            }
        }
