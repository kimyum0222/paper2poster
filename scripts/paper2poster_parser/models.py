"""Shared models used by PDF backends and the structure builder."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


BBox = tuple[float, float, float, float]


@dataclass(frozen=True)
class TextBlock:
    page_index: int
    order: int
    bbox: BBox
    text: str
    font_size: float
    max_font_size: float
    bold_ratio: float
    line_count: int

    @property
    def key(self) -> tuple[int, int]:
        return (self.page_index, self.order)


@dataclass(frozen=True)
class RawPage:
    index: int
    width: float
    height: float
    blocks: tuple[TextBlock, ...]
    structure_type: str = "single_column"
    reading_order_confidence: float = 0.9


@dataclass(frozen=True)
class RawDocument:
    source_path: Path
    pdf_metadata: dict[str, str]
    pages: tuple[RawPage, ...]
    pdf_type: str
    diagnostics: dict[str, Any] = field(default_factory=dict)

    @property
    def page_count(self) -> int:
        return len(self.pages)


@dataclass(frozen=True)
class Paragraph:
    text: str
    page_start: int
    page_end: int
    bbox: BBox
    role: str
    confidence: dict[str, float]

    def to_dict(self, *, paragraph_id: str) -> dict[str, Any]:
        return {
            "id": paragraph_id,
            "text": self.text,
            "page_start": self.page_start,
            "page_end": self.page_end,
            "bbox": list(self.bbox),
            "role": self.role,
            "confidence": self.confidence,
        }


@dataclass
class Section:
    title: str
    level: int
    heading_page: int
    heading_bbox: BBox
    confidence: dict[str, float]
    paragraphs: list[Paragraph] = field(default_factory=list)

    def to_dict(
        self,
        *,
        section_id: str,
        parent_id: str | None,
    ) -> dict[str, Any]:
        pages = [self.heading_page]
        for paragraph in self.paragraphs:
            pages.extend((paragraph.page_start, paragraph.page_end))
        result: dict[str, Any] = {
            "id": section_id,
            "title": self.title,
            "level": self.level,
            "parent_id": parent_id,
            "heading_page": self.heading_page,
            "heading_bbox": list(self.heading_bbox),
            "text": "\n\n".join(
                paragraph.text for paragraph in self.paragraphs
            ),
            "page_start": min(pages),
            "page_end": max(pages),
            "confidence": self.confidence,
            "paragraphs": [
                paragraph.to_dict(
                    paragraph_id=(
                        f"{section_id}-p{index + 1:04d}"
                    )
                )
                for index, paragraph in enumerate(self.paragraphs)
            ],
        }
        return result


@dataclass(frozen=True)
class PaperRepresentation:
    document_id: str
    source: dict[str, Any]
    metadata: dict[str, Any]
    sections: tuple[Section, ...]

    def to_dict(self) -> dict[str, Any]:
        section_values: list[dict[str, Any]] = []
        ancestors: dict[int, str] = {}
        for index, section in enumerate(self.sections):
            section_id = f"sec-{index + 1:04d}"
            parent_candidates = [
                (level, candidate_id)
                for level, candidate_id in ancestors.items()
                if level < section.level
            ]
            parent_id = (
                max(parent_candidates, key=lambda item: item[0])[1]
                if parent_candidates
                else None
            )
            section_values.append(
                section.to_dict(
                    section_id=section_id,
                    parent_id=parent_id,
                )
            )
            ancestors = {
                level: candidate_id
                for level, candidate_id in ancestors.items()
                if level < section.level
            }
            ancestors[section.level] = section_id
        return {
            "artifact_type": "paper2poster.text",
            "schema_version": "1.0.0",
            "document_id": self.document_id,
            "source": self.source,
            "metadata": self.metadata,
            "sections": section_values,
            "figures": [],
            "tables": [],
        }
