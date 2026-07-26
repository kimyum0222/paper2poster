"""Extract text and visual element geometry plus page column structure."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
import re
from typing import Any

from paper2poster_common import build_source_descriptor
from paper2poster_parser.backends import get_backend
from paper2poster_visuals.geometry import (
    area,
    clamp,
    expand,
    intersection_area,
    overlap_fraction,
    union,
    width,
)
from paper2poster_visuals.io import write_json_atomic
from paper2poster_visuals.models import BBox

from .models import LayoutElement, LayoutResult, PageLayout


class LayoutExtractionError(RuntimeError):
    """Raised when a PDF layout cannot be extracted."""


def _safe_ref(value: str) -> str:
    normalized = re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")
    return normalized or "asset"


def _parse_bbox(value: Any) -> BBox | None:
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        return None
    try:
        bbox = tuple(float(item) for item in value)
    except (TypeError, ValueError):
        return None
    if bbox[2] <= bbox[0] or bbox[3] <= bbox[1]:
        return None
    return tuple(round(item, 3) for item in bbox)


def _visuals_by_page(
    visual_assets: dict[str, Any] | None,
) -> dict[int, list[dict[str, Any]]]:
    result: dict[int, list[dict[str, Any]]] = {}
    source = visual_assets or {}
    for kind, key in (("figure", "figures"), ("table", "tables")):
        values = source.get(key, [])
        if not isinstance(values, list):
            raise LayoutExtractionError(f"'{key}' must be a JSON array.")
        for value in values:
            if not isinstance(value, dict):
                continue
            bbox = _parse_bbox(value.get("bbox"))
            page = value.get("page")
            ref_id = value.get("id")
            asset_id = value.get("asset_id", ref_id)
            if (
                bbox is None
                or not isinstance(page, int)
                or not isinstance(ref_id, str)
                or not isinstance(asset_id, str)
            ):
                continue
            result.setdefault(page, []).append(
                {
                    "type": kind,
                    "id": asset_id,
                    "label": ref_id,
                    "bbox": bbox,
                    "confidence": value.get("confidence", {}),
                }
            )
    return result


def _column_bbox(
    boxes: Iterable[BBox],
    page_width: float,
    page_height: float,
) -> BBox:
    values = list(boxes)
    if not values:
        return (0.0, 0.0, page_width, page_height)
    return clamp(expand(union(values), 4.0), page_width, page_height)


def _infer_structure(
    *,
    page_number: int,
    page_width: float,
    page_height: float,
    text_elements: list[LayoutElement],
    visual_boxes: list[BBox],
) -> tuple[dict[str, Any], dict[str, Any]]:
    body = [
        element
        for element in text_elements
        if element.text is not None
        and len(element.text.strip()) >= 18
        and not any(
            overlap_fraction(element.bbox, visual_bbox) >= 0.55
            for visual_bbox in visual_boxes
        )
    ]
    midpoint = page_width / 2
    left = [
        element
        for element in body
        if (element.bbox[0] + element.bbox[2]) / 2 < midpoint
        and element.bbox[2] <= page_width * 0.64
    ]
    right = [
        element
        for element in body
        if (element.bbox[0] + element.bbox[2]) / 2 >= midpoint
        and element.bbox[0] >= page_width * 0.36
    ]
    spanning = [
        element
        for element in body
        if width(element.bbox) >= page_width * 0.68
    ]

    if len(left) >= 2 and len(right) >= 2:
        structure_type = "two_column"
        confidence = min(0.96, 0.72 + min(len(left), len(right)) * 0.04)
        columns = [
            {
                "id": f"p{page_number + 1:04d}-col-1",
                "bbox": list(
                    _column_bbox(
                        (element.bbox for element in left),
                        page_width,
                        page_height,
                    )
                ),
            },
            {
                "id": f"p{page_number + 1:04d}-col-2",
                "bbox": list(
                    _column_bbox(
                        (element.bbox for element in right),
                        page_width,
                        page_height,
                    )
                ),
            },
        ]
    elif body:
        structure_type = "single_column"
        confidence = 0.9 if len(body) >= 3 else 0.72
        columns = [
            {
                "id": f"p{page_number + 1:04d}-col-1",
                "bbox": list(
                    _column_bbox(
                        (element.bbox for element in body),
                        page_width,
                        page_height,
                    )
                ),
            }
        ]
    else:
        structure_type = "empty"
        confidence = 0.5
        columns = []

    structure = {
        "type": structure_type,
        "columns": columns,
        "spanning_element_ids": [
            element.id for element in spanning
        ],
        "confidence": round(confidence, 3),
    }
    evidence = {
        "body_element_count": len(body),
        "left_candidate_ids": [element.id for element in left],
        "right_candidate_ids": [element.id for element in right],
        "spanning_candidate_ids": [element.id for element in spanning],
    }
    return structure, evidence


def _assign_columns(
    elements: list[LayoutElement],
    structure: dict[str, Any],
) -> list[LayoutElement]:
    columns = structure["columns"]
    if not columns:
        return []
    column_boxes = [
        (column["id"], tuple(column["bbox"])) for column in columns
    ]
    spanning: list[LayoutElement] = []

    for element in elements:
        overlaps = [
            (
                column_id,
                intersection_area(element.bbox, column_bbox),
            )
            for column_id, column_bbox in column_boxes
        ]
        overlaps.sort(key=lambda item: item[1], reverse=True)
        if (
            len(overlaps) > 1
            and overlaps[0][1] > 0
            and overlaps[1][1] / max(1.0, area(element.bbox)) >= 0.2
        ):
            element.column = None
            spanning.append(element)
        elif overlaps and overlaps[0][1] > 0:
            element.column = overlaps[0][0]
        else:
            element.column = None
            spanning.append(element)

    structure["spanning_element_ids"] = [
        element.id for element in spanning
    ]
    return spanning


def _ordered_elements(
    elements: list[LayoutElement],
    structure: dict[str, Any],
    spanning: list[LayoutElement],
) -> list[LayoutElement]:
    if structure["type"] != "two_column":
        return sorted(
            elements,
            key=lambda element: (
                round(element.bbox[1], 1),
                round(element.bbox[0], 1),
                element.source_order,
            ),
        )

    spanning_ids = {element.id for element in spanning}
    spanners = sorted(
        spanning,
        key=lambda element: (element.bbox[1], element.bbox[0]),
    )
    remaining = [
        element for element in elements if element.id not in spanning_ids
    ]
    ordered: list[LayoutElement] = []
    top = 0.0

    for spanner in spanners:
        band = [
            element
            for element in remaining
            if top <= (element.bbox[1] + element.bbox[3]) / 2
            < spanner.bbox[1]
        ]
        for column in structure["columns"]:
            column_elements = [
                element
                for element in band
                if element.column == column["id"]
            ]
            ordered.extend(
                sorted(
                    column_elements,
                    key=lambda element: (
                        element.bbox[1],
                        element.bbox[0],
                    ),
                )
            )
        ordered.append(spanner)
        remaining = [
            element for element in remaining if element not in band
        ]
        top = max(top, spanner.bbox[3])

    for column in structure["columns"]:
        column_elements = [
            element
            for element in remaining
            if element.column == column["id"]
        ]
        ordered.extend(
            sorted(
                column_elements,
                key=lambda element: (
                    element.bbox[1],
                    element.bbox[0],
                ),
            )
        )
    ordered.extend(
        sorted(
            (
                element
                for element in remaining
                if element not in ordered
            ),
            key=lambda element: (element.bbox[1], element.bbox[0]),
        )
    )
    return ordered


def _attach_visual_containers(elements: list[LayoutElement]) -> None:
    visuals = [
        element
        for element in elements
        if element.type in {"figure", "table"}
    ]
    for element in elements:
        if element.type != "text":
            continue
        matches = [
            visual
            for visual in visuals
            if overlap_fraction(element.bbox, visual.bbox) >= 0.5
        ]
        if matches:
            matches.sort(
                key=lambda visual: overlap_fraction(
                    element.bbox, visual.bbox
                ),
                reverse=True,
            )
            element.container_id = matches[0].id


def extract_layout(
    pdf_path: str | Path,
    *,
    visual_assets: dict[str, Any] | None,
    debug_dir: str | Path,
    backend_name: str = "pymupdf",
) -> LayoutResult:
    """Extract positioned elements and deterministic page structure."""
    source_path = Path(pdf_path).expanduser().resolve()
    debug_path = Path(debug_dir).expanduser().resolve()
    debug_path.mkdir(parents=True, exist_ok=True)

    try:
        raw_document = get_backend(backend_name).extract(source_path)
    except Exception as exc:
        raise LayoutExtractionError(str(exc)) from exc

    visual_pages = _visuals_by_page(visual_assets)
    text_extraction_confidence = {
        "digital": 0.99,
        "hybrid": 0.84,
        "scanned": 0.25,
    }.get(raw_document.pdf_type, 0.75)
    page_layouts: list[PageLayout] = []
    manifest_pages: list[dict[str, Any]] = []

    for raw_page in raw_document.pages:
        elements: list[LayoutElement] = []
        for block in raw_page.blocks:
            elements.append(
                LayoutElement(
                    id=f"p{raw_page.index + 1:04d}-text-{block.order + 1:04d}",
                    type="text",
                    page=raw_page.index,
                    bbox=block.bbox,
                    text=block.text,
                    ref_id=None,
                    label=None,
                    source_order=block.order,
                    confidence={
                        "extraction": text_extraction_confidence,
                        "reading_order": 0.0,
                    },
                )
            )

        visual_source_order = len(elements)
        for visual_index, visual in enumerate(
            visual_pages.get(raw_page.index, [])
        ):
            confidence = {
                str(key): round(float(value), 3)
                for key, value in visual.get("confidence", {}).items()
                if isinstance(value, (int, float))
            }
            confidence["layout_assignment"] = 0.99
            elements.append(
                LayoutElement(
                    id=(
                        f"p{raw_page.index + 1:04d}-"
                        f"{visual['type']}-"
                        f"{_safe_ref(visual['id'])}-{visual_index + 1:03d}"
                    ),
                    type=visual["type"],
                    page=raw_page.index,
                    bbox=visual["bbox"],
                    text=None,
                    ref_id=visual["id"],
                    label=visual["label"],
                    source_order=visual_source_order + visual_index,
                    confidence=confidence,
                )
            )

        visual_boxes = [
            element.bbox
            for element in elements
            if element.type in {"figure", "table"}
        ]
        text_elements = [
            element for element in elements if element.type == "text"
        ]
        structure, evidence = _infer_structure(
            page_number=raw_page.index,
            page_width=raw_page.width,
            page_height=raw_page.height,
            text_elements=text_elements,
            visual_boxes=visual_boxes,
        )
        spanning = _assign_columns(elements, structure)
        _attach_visual_containers(elements)
        ordered = _ordered_elements(elements, structure, spanning)
        reading_confidence = (
            0.96
            if structure["type"] == "single_column"
            else 0.84
            if structure["type"] == "two_column"
            else 0.5
        )
        for reading_order, element in enumerate(ordered):
            element.reading_order = reading_order
            element.confidence["reading_order"] = reading_confidence

        page_layout = PageLayout(
            page=raw_page.index,
            width=raw_page.width,
            height=raw_page.height,
            structure=structure,
            elements=tuple(ordered),
        )
        page_layouts.append(page_layout)
        debug_page = {
            **page_layout.to_dict(),
            "column_detection_evidence": evidence,
        }
        debug_name = f"page-{raw_page.index + 1:04d}.json"
        write_json_atomic(debug_path / debug_name, debug_page)
        manifest_pages.append(
            {
                "page": raw_page.index,
                "debug_json": debug_name,
                "element_count": len(elements),
                "structure": structure["type"],
                "confidence": structure["confidence"],
            }
        )

    document_id, source = build_source_descriptor(
        source_path,
        page_count=raw_document.page_count,
    )
    result = LayoutResult(
        document_id=document_id,
        source=source,
        pages=tuple(page_layouts),
    )
    write_json_atomic(debug_path / "layout.json", result.to_dict())
    write_json_atomic(
        debug_path / "manifest.json",
        {
            "source_file": source_path.name,
            "backend": backend_name,
            "pdf_type": raw_document.pdf_type,
            "page_count": raw_document.page_count,
            "pages": manifest_pages,
        },
    )
    return result
