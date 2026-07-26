"""Models shared by visual-asset extraction stages."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


BBox = tuple[float, float, float, float]
BlockKey = tuple[int, int]


@dataclass(frozen=True)
class PageTextBlock:
    page: int
    index: int
    bbox: BBox
    text: str
    font_size: float
    line_count: int

    @property
    def key(self) -> BlockKey:
        return (self.page, self.index)

    def to_debug_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "bbox": list(self.bbox),
            "text": self.text,
            "font_size": self.font_size,
            "line_count": self.line_count,
        }


@dataclass(frozen=True)
class CaptionCandidate:
    kind: str
    asset_id: str
    label_token: str
    caption: str
    bbox: BBox
    page: int
    block_keys: tuple[BlockKey, ...]
    confidence: float

    def to_debug_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "id": self.asset_id,
            "label_token": self.label_token,
            "caption": self.caption,
            "bbox": list(self.bbox),
            "page": self.page,
            "block_keys": [list(key) for key in self.block_keys],
            "confidence": self.confidence,
        }


@dataclass(frozen=True)
class VisualPrimitive:
    kind: str
    bbox: BBox
    xref: int | None = None

    def to_debug_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "kind": self.kind,
            "bbox": list(self.bbox),
        }
        if self.xref is not None:
            result["xref"] = self.xref
        return result


@dataclass(frozen=True)
class FigureAsset:
    asset_id: str
    id: str
    image_path: str
    caption: str
    caption_bbox: BBox
    page: int
    bbox: BBox
    context: str
    extraction_method: str
    image_sha256: str
    width_px: int
    height_px: int
    confidence: dict[str, float]

    def to_dict(self) -> dict[str, Any]:
        return {
            "asset_id": self.asset_id,
            "id": self.id,
            "image_path": self.image_path,
            "asset": {
                "path": self.image_path,
                "media_type": "image/png",
                "sha256": self.image_sha256,
                "width_px": self.width_px,
                "height_px": self.height_px,
            },
            "caption": self.caption,
            "caption_bbox": list(self.caption_bbox),
            "page": self.page,
            "bbox": list(self.bbox),
            "context": self.context,
            "extraction_method": self.extraction_method,
            "confidence": self.confidence,
        }


@dataclass(frozen=True)
class TableAsset:
    asset_id: str
    id: str
    caption: str
    caption_bbox: BBox
    content: tuple[tuple[str, ...], ...]
    page: int
    bbox: BBox
    image_path: str
    extraction_method: str
    image_sha256: str
    width_px: int
    height_px: int
    confidence: dict[str, float]

    def to_dict(self) -> dict[str, Any]:
        return {
            "asset_id": self.asset_id,
            "id": self.id,
            "caption": self.caption,
            "caption_bbox": list(self.caption_bbox),
            "content": [list(row) for row in self.content],
            "page": self.page,
            "bbox": list(self.bbox),
            "image_path": self.image_path,
            "asset": {
                "path": self.image_path,
                "media_type": "image/png",
                "sha256": self.image_sha256,
                "width_px": self.width_px,
                "height_px": self.height_px,
            },
            "extraction_method": self.extraction_method,
            "confidence": self.confidence,
        }


@dataclass(frozen=True)
class VisualExtractionResult:
    document_id: str
    source: dict[str, Any]
    figures: tuple[FigureAsset, ...]
    tables: tuple[TableAsset, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "artifact_type": "paper2poster.visuals",
            "schema_version": "1.0.0",
            "document_id": self.document_id,
            "source": self.source,
            "figures": [figure.to_dict() for figure in self.figures],
            "tables": [table.to_dict() for table in self.tables],
        }
