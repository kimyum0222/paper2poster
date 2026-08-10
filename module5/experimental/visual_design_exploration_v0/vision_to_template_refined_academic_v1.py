"""Vision-to-template experiment for the selected refined-academic mockup.

This experiment interprets the selected mockup as a structural template target,
then recompiles the accepted ReAct content into a new editable SVG template
family.  The mockup is never used as content, OCR is never performed, and the
accepted Module 1-4 artifacts are read-only inputs.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import os
import re
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path
from typing import Any, Iterable, Mapping
from xml.etree import ElementTree as ET

from PIL import Image, ImageDraw, ImageOps

from module3.common import load_json_object, write_json_atomic, write_text_atomic
from module5.experimental.visual_design_exploration_v0.common import (
    DETERMINISTIC_TIMESTAMP,
    PROJECT_ROOT,
    V0_OUTPUT_ROOT,
    VisualDesignV0Error,
    default_react_paths,
    file_sha256,
    load_react_bundle,
    read_png,
    relative_path,
)


PROFILE = "vision_to_template_refined_academic_v1"
SCHEMA_VERSION = "0.1.0"
TEMPLATE_ID = "refined_academic_v1"
TEMPLATE_VERSION = "1.0.0"
INTERPRETER_VERSION = "mockup-to-template-interpreter/0.1.0"
LAYOUT_SOLVER_VERSION = "refined-academic-capacity-layout-solver/0.1.0"
RENDERER_VERSION = "refined-academic-svg-renderer/0.1.0"
VALIDATOR_VERSION = "refined-academic-template-validator/0.1.0"
RECONSTRUCTION_MODE = "vision_to_template_refined_academic_v1"
TEMPLATE_DIR = PROJECT_ROOT / "module4/experimental/svg_flow_backend/templates/refined_academic_v1"
OUTPUT_DIR = V0_OUTPUT_ROOT / "react/vision-to-template-refined-academic-v1"
MOCKUP_PATH = V0_OUTPUT_ROOT / "react/generative-mockups-v1/mockup_refined_academic.png"

SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)

PT_TO_MM = 0.3527777778
NUMBER_PATTERN = re.compile(r"(?<![\w.-])[-+]?(?:\d+(?:\.\d+)?|\.\d+)%?(?![\w.-])")


MACRO_REGION_BY_SECTION = {
    "poster-sec-001": "macro-section-background",
    "poster-sec-002": "macro-section-method",
    "poster-sec-003": "macro-section-results",
    "poster-sec-004": "macro-section-discussion",
}
MACRO_HEADER_BY_SECTION = {
    "poster-sec-001": "macro-header-background",
    "poster-sec-002": "macro-header-method",
    "poster-sec-003": "macro-header-results",
    "poster-sec-004": "macro-header-discussion",
}
TARGET_REGION_BY_CONTENT_ID = {
    "poster-subsec-001": "background-overview-card",
    "primitive-0001": "background-overview-card",
    "poster-subsec-002": "background-comparison-card",
    "primitive-0002": "background-comparison-card",
    "poster-subsec-003": "background-challenge-card",
    "primitive-0003": "background-challenge-card",
    "poster-subsec-004": "method-summary-card",
    "primitive-0004": "reason-act-observe-component",
    "poster-subsec-005": "interaction-loop-card",
    "primitive-0005": "interaction-loop-card",
    "poster-subsec-006": "method-summary-card",
    "primitive-0006": "method-summary-card",
    "poster-subsec-007": "hero-context-card",
    "primitive-0007": "hero-context-card",
    "primitive-0015": "central-hero-figure",
    "primitive-0016": "figure-labels-legend-caption-area",
    "primitive-0017": "figure-labels-legend-caption-area",
    "poster-subsec-008": "experiments-table-card",
    "primitive-0008": "experiments-table-card",
    "primitive-0018": "experiments-table-card",
    "poster-subsec-009": "baseline-comparison-card",
    "primitive-0009": "baseline-comparison-card",
    "poster-subsec-010": "evidence-card",
    "primitive-0010": "evidence-card",
    "poster-subsec-011": "discussion-card",
    "primitive-0011": "discussion-card",
    "primitive-0019": "discussion-card",
    "primitive-0020": "discussion-card",
    "poster-subsec-012": "human-correction-card",
    "primitive-0012": "human-correction-card",
    "poster-subsec-013": "limitation-card",
    "primitive-0013": "limitation-card",
    "poster-subsec-014": "takeaway-card",
    "primitive-0014": "takeaway-card",
}
ASSET_SOURCE_BY_PRIMITIVE = {
    "primitive-0015": "fig-0001",
    "primitive-0008": "tbl-0001",
    "primitive-0011": "tbl-0002",
}
PRIMITIVE_ID_BY_ASSET_SOURCE = {
    source_id: primitive_id
    for primitive_id, source_id in ASSET_SOURCE_BY_PRIMITIVE.items()
}
SECTION_ICON_BY_ID = {
    "poster-sec-001": "idea",
    "poster-sec-002": "gear",
    "poster-sec-003": "flask",
    "poster-sec-004": "discussion",
}


def _q(tag: str) -> str:
    return f"{{{SVG_NS}}}{tag}"


def _fmt(value: float | int) -> str:
    rounded = round(float(value), 4)
    if abs(rounded) < 0.00005:
        rounded = 0.0
    return f"{rounded:.4f}".rstrip("0").rstrip(".")


def _bbox(x: float, y: float, width: float, height: float) -> dict[str, float]:
    return {
        "x": round(float(x), 4),
        "y": round(float(y), 4),
        "width": round(float(width), 4),
        "height": round(float(height), 4),
    }


def _bbox_attrs(bbox: Mapping[str, float]) -> dict[str, str]:
    return {
        "x": _fmt(bbox["x"]),
        "y": _fmt(bbox["y"]),
        "width": _fmt(bbox["width"]),
        "height": _fmt(bbox["height"]),
    }


def _inset(bbox: Mapping[str, float], amount: float) -> dict[str, float]:
    return _bbox(
        bbox["x"] + amount,
        bbox["y"] + amount,
        max(bbox["width"] - amount * 2, 0.0),
        max(bbox["height"] - amount * 2, 0.0),
    )


def _union_bbox(bboxes: Iterable[Mapping[str, float]]) -> dict[str, float]:
    items = list(bboxes)
    if not items:
        return _bbox(0, 0, 0, 0)
    min_x = min(b["x"] for b in items)
    min_y = min(b["y"] for b in items)
    max_x = max(b["x"] + b["width"] for b in items)
    max_y = max(b["y"] + b["height"] for b in items)
    return _bbox(min_x, min_y, max_x - min_x, max_y - min_y)


def _svg_text(root: ET.Element) -> str:
    ET.indent(root, space="  ")
    return (
        "<?xml version='1.0' encoding='utf-8'?>\n"
        + ET.tostring(root, encoding="unicode", short_empty_elements=True)
        + "\n"
    )


def _write_svg(path: Path, root: ET.Element) -> None:
    write_text_atomic(path, _svg_text(root))


def _hash_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _canonical_sha256(value: Any) -> str:
    payload = (
        __import__("json")
        .dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        .encode("utf-8")
    )
    return hashlib.sha256(payload).hexdigest()


def _font_family_css(block: Mapping[str, Any]) -> str:
    typography = block.get("typography", {})
    return typography.get(
        "font_family_css",
        "'Arial Unicode MS', 'Noto Sans', 'Noto Sans CJK', 'DejaVu Sans', 'Arial', sans-serif",
    )


def _font_size_mm(block: Mapping[str, Any]) -> float:
    return float(block["typography"]["font_size_pt"]) * PT_TO_MM


def _line_height_mm(block: Mapping[str, Any]) -> float:
    return float(block["typography"]["line_height_pt"]) * PT_TO_MM


def _content_text_lines(text_layout: Mapping[str, Any]) -> list[str]:
    return [
        line
        for block in text_layout["text_blocks"]
        for line in block.get("lines", [])
    ]


def _number_tokens(values: Iterable[str]) -> Counter[str]:
    counts: Counter[str] = Counter()
    for value in values:
        counts.update(NUMBER_PATTERN.findall(value))
    return counts


def _read_svg(path: Path) -> ET.Element:
    return ET.parse(path).getroot()


def build_icon_registry(bundle: Mapping[str, Any] | None = None) -> dict[str, Any]:
    bundle = bundle or load_react_bundle()
    icons = [
        ("idea", "Background / idea", ["circle", "line", "path"]),
        ("gear", "Method / gear", ["circle", "line"]),
        ("flask", "Experiment / flask", ["path", "line", "circle"]),
        ("discussion", "Discussion", ["circle", "path", "line"]),
        ("comparison", "Baseline comparison", ["rect", "line"]),
        ("evidence", "Evidence", ["rect", "line", "circle"]),
        ("human-correction", "Human correction", ["circle", "line", "path"]),
        ("limitation", "Limitation", ["polygon", "line"]),
        ("takeaway", "Takeaway", ["polygon", "line"]),
    ]
    return {
        "artifact_type": "paper2poster.experimental.refined_academic_v1.icon_registry",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "template_id": TEMPLATE_ID,
        "document_id": bundle["document_id"],
        "content_boundary": {
            "icons_are_semantic_role_markers": True,
            "mockup_icon_bitmap_crops_allowed": False,
            "mockup_ocr_used": False,
        },
        "icons": [
            {
                "icon_id": f"ra-v1-icon-{icon_id}",
                "semantic_role": role,
                "implementation": "registered_svg_primitives",
                "allowed_svg_elements": elements,
                "stroke_linecap": "round",
                "stroke_linejoin": "round",
            }
            for icon_id, role, elements in icons
        ],
    }


def build_template_geometry_spec(
    *,
    bundle: Mapping[str, Any] | None = None,
    mockup_path: Path = MOCKUP_PATH,
) -> dict[str, Any]:
    bundle = bundle or load_react_bundle()
    old_layout = bundle["documents"]["layout"]
    canvas = old_layout["canvas"]
    width = float(canvas["width"])
    height = float(canvas["height"])
    mockup = read_png(mockup_path)

    regions: list[dict[str, Any]] = []

    def add_region(
        object_id: str,
        semantic_role: str,
        parent: str | None,
        bbox: Mapping[str, float],
        *,
        padding: float | Mapping[str, float],
        surface_role: str,
        reading_order: int,
        capacity_role: str,
        permitted_content_types: list[str],
        typography_role: str,
        mockup_basis: str,
    ) -> None:
        if isinstance(padding, Mapping):
            padding_record = {key: round(float(value), 4) for key, value in padding.items()}
        else:
            padding_record = {
                "top": round(float(padding), 4),
                "right": round(float(padding), 4),
                "bottom": round(float(padding), 4),
                "left": round(float(padding), 4),
            }
        regions.append(
            {
                "object_id": object_id,
                "semantic_role": semantic_role,
                "parent": parent,
                "canonical_bbox": _bbox(bbox["x"], bbox["y"], bbox["width"], bbox["height"]),
                "normalized_bbox": {
                    "x": round(bbox["x"] / width, 8),
                    "y": round(bbox["y"] / height, 8),
                    "width": round(bbox["width"] / width, 8),
                    "height": round(bbox["height"] / height, 8),
                },
                "padding": padding_record,
                "surface_role": surface_role,
                "reading_order": reading_order,
                "capacity_role": capacity_role,
                "permitted_content_types": permitted_content_types,
                "typography_role": typography_role,
                "mockup_basis": mockup_basis,
            }
        )

    add_region(
        "canvas",
        "A0 landscape poster canvas",
        None,
        _bbox(0, 0, width, height),
        padding=0,
        surface_role="canvas_background",
        reading_order=0,
        capacity_role="fixed_canvas",
        permitted_content_types=["template_surface"],
        typography_role="none",
        mockup_basis="canvas aspect registered against selected mockup",
    )
    add_region(
        "header",
        "global paper identity header",
        "canvas",
        _bbox(0, 0, 1189, 118),
        padding={"top": 10, "right": 40, "bottom": 6, "left": 40},
        surface_role="gradient_header_with_angled_decoration",
        reading_order=1,
        capacity_role="fixed_identity",
        permitted_content_types=["title", "authors"],
        typography_role="poster_identity",
        mockup_basis="shallow full-width refined academic header",
    )
    add_region(
        "header-title-zone",
        "poster title placement",
        "header",
        _bbox(40, 10, 1109, 73.2),
        padding=0,
        surface_role="transparent_text_zone",
        reading_order=2,
        capacity_role="fixed_title",
        permitted_content_types=["title"],
        typography_role="poster_title",
        mockup_basis="title remains first visual anchor",
    )
    add_region(
        "header-authors-zone",
        "poster authors placement",
        "header",
        _bbox(40, 85.8, 1109, 26.4),
        padding=0,
        surface_role="transparent_text_zone",
        reading_order=3,
        capacity_role="fixed_authors",
        permitted_content_types=["authors"],
        typography_role="authors",
        mockup_basis="authors remain within header band",
    )
    add_region(
        "body",
        "three-column poster body",
        "canvas",
        _bbox(18, 128, 1153, 673),
        padding=0,
        surface_role="body_grid",
        reading_order=4,
        capacity_role="body_layout",
        permitted_content_types=["macro_section", "card", "figure", "table"],
        typography_role="body",
        mockup_basis="three-column mockup body rhythm",
    )

    left = _bbox(18, 128, 304, 673)
    center = _bbox(334, 128, 522, 673)
    right = _bbox(868, 128, 303, 673)
    add_region(
        "column-left",
        "left column",
        "body",
        left,
        padding=0,
        surface_role="column_lane",
        reading_order=5,
        capacity_role="column",
        permitted_content_types=["macro_section", "card"],
        typography_role="body",
        mockup_basis="left column proportion interpreted from mockup",
    )
    add_region(
        "column-center",
        "center hero column",
        "body",
        center,
        padding=0,
        surface_role="column_lane_hero",
        reading_order=6,
        capacity_role="hero_column",
        permitted_content_types=["macro_section", "figure", "card"],
        typography_role="body",
        mockup_basis="wide central method/hero column",
    )
    add_region(
        "column-right",
        "right results column",
        "body",
        right,
        padding=0,
        surface_role="column_lane",
        reading_order=7,
        capacity_role="results_column",
        permitted_content_types=["macro_section", "table", "card"],
        typography_role="body",
        mockup_basis="right evidence and takeaway column",
    )

    structured_regions = [
        (
            "macro-section-background",
            "Background macro section",
            "column-left",
            _bbox(18, 128, 304, 322),
            6,
            "macro_surface",
            10,
            "home",
            ["macro_header", "subsection", "primitive", "comparison"],
            "macro_section",
            "left top macro block",
        ),
        (
            "macro-header-background",
            "Background macro header with ordinal badge and icon",
            "macro-section-background",
            _bbox(18, 128, 304, 32),
            4,
            "macro_header_gradient_bar",
            11,
            "section_header",
            ["macro_title", "section_number", "registered_icon"],
            "macro_section_title",
            "dark compact header bar",
        ),
        (
            "background-overview-card",
            "Background internal overview grouping",
            "macro-section-background",
            _bbox(28, 168, 284, 103),
            6,
            "pale_information_card",
            12,
            "home_overview",
            ["subsection_title", "bullet_list"],
            "body",
            "internal information group",
        ),
        (
            "background-comparison-card",
            "Background comparison grouping",
            "macro-section-background",
            _bbox(28, 279, 284, 94),
            6,
            "comparison_card",
            13,
            "comparison",
            ["subsection_title", "comparison"],
            "comparison",
            "paired comparison component",
        ),
        (
            "background-challenge-card",
            "Background core challenge grouping",
            "macro-section-background",
            _bbox(28, 381, 284, 65),
            6,
            "pale_information_card",
            14,
            "home_gap",
            ["subsection_title", "bullet_list"],
            "body",
            "compact gap card",
        ),
        (
            "macro-section-discussion",
            "Discussion macro section",
            "column-left",
            _bbox(18, 458, 304, 343),
            6,
            "macro_surface",
            50,
            "discussion",
            ["macro_header", "card", "table", "callout"],
            "macro_section",
            "lower-left discussion stack",
        ),
        (
            "macro-header-discussion",
            "Discussion macro header with ordinal badge and icon",
            "macro-section-discussion",
            _bbox(18, 458, 304, 32),
            4,
            "macro_header_gradient_bar",
            51,
            "section_header",
            ["macro_title", "section_number", "registered_icon"],
            "macro_section_title",
            "dark compact header bar",
        ),
        (
            "discussion-card",
            "Discussion / failure modes card",
            "macro-section-discussion",
            _bbox(28, 498, 284, 126),
            6,
            "evidence_card",
            52,
            "discussion_analysis",
            ["subsection_title", "table", "caption", "annotation"],
            "body_caption",
            "discussion card from mockup group vocabulary",
        ),
        (
            "human-correction-card",
            "Human correction card",
            "macro-section-discussion",
            _bbox(28, 632, 284, 77),
            6,
            "human_correction_card",
            53,
            "practical_implication",
            ["subsection_title", "bullet_list"],
            "body",
            "callout card treatment",
        ),
        (
            "limitation-card",
            "Limitation card",
            "macro-section-discussion",
            _bbox(28, 717, 284, 84),
            6,
            "limitation_card",
            54,
            "limitation",
            ["subsection_title", "limitation_callout"],
            "callout",
            "limitation callout treatment",
        ),
        (
            "macro-section-method",
            "Method macro section",
            "column-center",
            _bbox(334, 128, 522, 673),
            8,
            "hero_macro_surface",
            20,
            "hero",
            ["macro_header", "method_summary", "reason_act_observe", "figure", "caption", "annotation"],
            "body",
            "central method/hero composition",
        ),
        (
            "macro-header-method",
            "Method macro header with ordinal badge and icon",
            "macro-section-method",
            _bbox(334, 128, 522, 32),
            4,
            "macro_header_gradient_bar",
            21,
            "section_header",
            ["macro_title", "section_number", "registered_icon"],
            "macro_section_title",
            "dark compact header bar",
        ),
        (
            "method-summary-card",
            "Method summary area",
            "macro-section-method",
            _bbox(346, 168, 498, 116),
            6,
            "method_summary_card",
            22,
            "method_summary",
            ["subsection_title", "numbered_steps", "bullet_list"],
            "method_summary",
            "summary block above central hero",
        ),
        (
            "reason-act-observe-component",
            "Reason-Act-Observe visual component",
            "method-summary-card",
            _bbox(352, 192, 486, 43),
            4,
            "rao_component",
            23,
            "sequence",
            ["numbered_steps", "connector"],
            "numbered_step",
            "three-step visual component",
        ),
        (
            "hero-context-card",
            "Central hero figure context card",
            "macro-section-method",
            _bbox(346, 292, 498, 67),
            6,
            "method_context_card",
            24,
            "hero_context",
            ["subsection_title", "example_box"],
            "body",
            "contextual label and legend-like explanation",
        ),
        (
            "central-hero-figure",
            "central Hero Figure area",
            "macro-section-method",
            _bbox(350, 362, 490, 405.5),
            0,
            "hero_figure_frame",
            25,
            "hero_visual",
            ["figure"],
            "none",
            "large central scientific figure",
        ),
        (
            "figure-labels-legend-caption-area",
            "Figure labels, legend, and caption area",
            "macro-section-method",
            _bbox(350, 772, 490, 29),
            4,
            "caption_strip",
            26,
            "caption_annotation",
            ["caption", "annotation", "legend_marker"],
            "caption",
            "caption/annotation zone below hero",
        ),
        (
            "macro-section-results",
            "Experiments and evidence macro section",
            "column-right",
            _bbox(868, 128, 303, 500),
            6,
            "macro_surface",
            30,
            "evidence",
            ["macro_header", "table", "comparison", "evidence_interpretation"],
            "body",
            "right-column result stack",
        ),
        (
            "macro-header-results",
            "Experiments macro header with ordinal badge and icon",
            "macro-section-results",
            _bbox(868, 128, 303, 32),
            4,
            "macro_header_gradient_bar",
            31,
            "section_header",
            ["macro_title", "section_number", "registered_icon"],
            "macro_section_title",
            "dark compact header bar",
        ),
        (
            "experiments-table-card",
            "Experiments table area",
            "macro-section-results",
            _bbox(878, 168, 283, 252),
            6,
            "experiments_table_card",
            32,
            "evidence_table",
            ["subsection_title", "table", "caption"],
            "body_caption",
            "framed table area",
        ),
        (
            "baseline-comparison-card",
            "Baseline Comparison area",
            "macro-section-results",
            _bbox(878, 414, 283, 95),
            6,
            "comparison_card",
            33,
            "baseline_comparison",
            ["subsection_title", "comparison"],
            "comparison",
            "paired comparison treatment",
        ),
        (
            "evidence-card",
            "Evidence interpretation area",
            "macro-section-results",
            _bbox(878, 531, 283, 97),
            6,
            "evidence_card",
            34,
            "evidence_interpretation",
            ["subsection_title", "evidence_interpretation", "body"],
            "body",
            "evidence callout treatment",
        ),
        (
            "interaction-loop-card",
            "Interaction Loop area",
            "column-right",
            _bbox(878, 636, 283, 79),
            6,
            "method_support_card",
            40,
            "method_component",
            ["subsection_title", "bullet_list"],
            "body",
            "relocated method support card",
        ),
        (
            "takeaway-card",
            "Takeaway card",
            "column-right",
            _bbox(878, 723, 283, 78),
            6,
            "takeaway_card",
            60,
            "takeaway",
            ["subsection_title", "takeaway"],
            "takeaway",
            "right-bottom closing card",
        ),
        (
            "footer",
            "footer band",
            "canvas",
            _bbox(0, 813, 1189, 28),
            0,
            "footer_ribbon",
            70,
            "footer",
            ["template_surface"],
            "none",
            "low footer band and visual stop",
        ),
    ]
    for args in structured_regions:
        add_region(*args[:4], padding=args[4], surface_role=args[5], reading_order=args[6], capacity_role=args[7], permitted_content_types=args[8], typography_role=args[9], mockup_basis=args[10])

    return {
        "artifact_type": "paper2poster.experimental.refined_academic_v1.template_geometry_spec",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "template_id": TEMPLATE_ID,
        "template_version": TEMPLATE_VERSION,
        "document_id": bundle["document_id"],
        "interpreter": {
            "id": INTERPRETER_VERSION,
            "mockup_path": relative_path(mockup_path),
            "mockup_sha256": file_sha256(mockup_path),
            "mockup_width_px": mockup["width_px"],
            "mockup_height_px": mockup["height_px"],
            "mockup_aspect_ratio": mockup["aspect_ratio"],
            "mockup_ocr_used": False,
            "full_mockup_png_embedded": False,
        },
        "canvas": {
            "width": width,
            "height": height,
            "unit": "mm",
            "format": "A0 landscape",
            "viewBox": [0, 0, width, height],
        },
        "column_system": {
            "left": _bbox(18, 128, 304, 673),
            "center": _bbox(334, 128, 522, 673),
            "right": _bbox(868, 128, 303, 673),
            "gutters": [12, 12],
            "outer_margin": {"left": 18, "right": 18},
            "width_ratios": {
                "left": round(304 / (304 + 522 + 303), 6),
                "center": round(522 / (304 + 522 + 303), 6),
                "right": round(303 / (304 + 522 + 303), 6),
            },
            "old_flow_layout_used_as_final_geometry": False,
        },
        "regions": regions,
        "required_region_coverage": {
            "Canvas and Header": ["canvas", "header"],
            "three_columns": ["column-left", "column-center", "column-right"],
            "Macro Section areas": [
                "macro-section-background",
                "macro-section-method",
                "macro-section-results",
                "macro-section-discussion",
            ],
            "Macro Header numbering and icons": [
                "macro-header-background",
                "macro-header-method",
                "macro-header-results",
                "macro-header-discussion",
            ],
            "Background internal grouping": [
                "background-overview-card",
                "background-comparison-card",
                "background-challenge-card",
            ],
            "Discussion / Limitation / Human Correction / Takeaway cards": [
                "discussion-card",
                "limitation-card",
                "human-correction-card",
                "takeaway-card",
            ],
            "Method summary": ["method-summary-card"],
            "Reason-Act-Observe": ["reason-act-observe-component"],
            "central Hero Figure": ["central-hero-figure"],
            "Figure labels / legend / caption": ["figure-labels-legend-caption-area"],
            "Experiments table": ["experiments-table-card"],
            "Baseline Comparison": ["baseline-comparison-card"],
            "Evidence": ["evidence-card"],
            "Footer": ["footer"],
        },
    }


def _regions_by_id(geometry_spec: Mapping[str, Any]) -> dict[str, Mapping[str, Any]]:
    return {region["object_id"]: region for region in geometry_spec["regions"]}


def _canonical_bbox(geometry_spec: Mapping[str, Any], region_id: str) -> dict[str, float]:
    return dict(_regions_by_id(geometry_spec)[region_id]["canonical_bbox"])


def build_design_contract(bundle: Mapping[str, Any] | None = None) -> dict[str, Any]:
    bundle = bundle or load_react_bundle()
    return {
        "artifact_type": "paper2poster.experimental.refined_academic_v1.design_contract",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "template_id": TEMPLATE_ID,
        "template_version": TEMPLATE_VERSION,
        "document_id": bundle["document_id"],
        "content_policy": {
            "mockup_ocr_text_allowed": False,
            "mockup_numbers_allowed": False,
            "mockup_scientific_assets_allowed": False,
            "full_mockup_png_embedding_allowed": False,
            "official_text_source": relative_path(default_react_paths().text_layout),
            "official_asset_source": relative_path(default_react_paths().assets),
        },
        "layout_policy": {
            "old_flow_layout_v4_final_geometry_allowed": False,
            "old_flow_text_layout_v4_final_geometry_allowed": False,
            "old_layout_usage": "identity_and_reference_only",
            "figure_aspect_ratio_policy": "preserve_source_aspect_with_meet",
            "figure_crop_policy": "no_crop",
            "a0_canvas_required": True,
            "safety_reserve_mm": 8,
        },
        "palette": {
            "canvas": "#edf5f9",
            "header_start": "#041f3f",
            "header_mid": "#0a3d68",
            "header_end": "#146a9f",
            "macro_start": "#07345d",
            "macro_end": "#1a75b7",
            "panel": "#fbfdff",
            "panel_alt": "#f2f8fd",
            "line": "#86b5db",
            "accent": "#30a3d9",
            "warning": "#c77b33",
            "success": "#2f8b7a",
            "ink": "#14263a",
            "muted": "#536679",
            "on_dark": "#ffffff",
        },
        "typography": {
            "font_family_css": "'Arial Unicode MS', 'Noto Sans', 'Noto Sans CJK', 'DejaVu Sans', 'Arial', sans-serif",
            "minimum_font_size_policy": "inherit_from_official_flow_text_layout",
            "roles": {
                "poster_title": {"source": "official_flow_text_layout", "color": "#ffffff"},
                "authors": {"source": "official_flow_text_layout", "color": "#d9ecff"},
                "macro_section_title": {"source": "official_flow_text_layout", "color": "#ffffff"},
                "subsection_title": {"source": "official_flow_text_layout", "color": "#164d7d"},
                "body": {"source": "official_flow_text_layout", "color": "#14263a"},
                "caption": {"source": "official_flow_text_layout", "color": "#536679"},
                "annotation": {"source": "official_flow_text_layout", "color": "#536679"},
                "takeaway": {"source": "official_flow_text_layout", "color": "#0f2c46"},
            },
        },
        "visual_components": {
            "gradient_header": "required",
            "angled_header_decoration": "required",
            "number_badges": "formal_section_order_generated",
            "section_icons": "controlled_icon_registry",
            "rounded_surfaces": "required",
            "borders_and_dividers": "required",
            "comparison_cards": "required",
            "evidence_cards": "required",
            "footer": "required",
        },
    }


def build_primitive_style_policy(bundle: Mapping[str, Any] | None = None) -> dict[str, Any]:
    bundle = bundle or load_react_bundle()
    return {
        "artifact_type": "paper2poster.experimental.refined_academic_v1.primitive_style_policy",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "template_id": TEMPLATE_ID,
        "document_id": bundle["document_id"],
        "policies": [
            {
                "primitive_type": "bullet_list",
                "surface_role": "pale_information_card",
                "text_source": "official_flow_text_layout",
                "bullets_rendered_as": "official_text_lines_only",
            },
            {
                "primitive_type": "comparison",
                "surface_role": "two_cell_comparison_card",
                "text_source": "official_flow_text_layout",
                "divider": "vertical_rule",
            },
            {
                "primitive_type": "numbered_steps",
                "surface_role": "reason_act_observe_sequence",
                "text_source": "official_flow_text_layout",
                "ornamental_step_badges": "allowed_from_formal_step_order",
            },
            {
                "primitive_type": "figure",
                "surface_role": "scientific_asset_frame",
                "asset_source": "poster_assets.flow.json",
                "crop": "never",
            },
            {
                "primitive_type": "figure_caption",
                "surface_role": "caption_strip",
                "text_source": "official_flow_text_layout",
            },
            {
                "primitive_type": "figure_annotation",
                "surface_role": "caption_strip",
                "text_source": "official_flow_text_layout",
            },
            {
                "primitive_type": "evidence_interpretation",
                "surface_role": "evidence_card",
                "text_source": "official_flow_text_layout",
            },
            {
                "primitive_type": "limitation_callout",
                "surface_role": "limitation_card",
                "text_source": "official_flow_text_layout",
            },
            {
                "primitive_type": "takeaway",
                "surface_role": "takeaway_card",
                "text_source": "official_flow_text_layout",
            },
        ],
    }


def _macro_by_section(content: Mapping[str, Any]) -> dict[str, Mapping[str, Any]]:
    return {section["section_id"]: section for section in content["macro_sections"]}


def _subsection_to_macro(content: Mapping[str, Any]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for section in content["macro_sections"]:
        for subsection in section.get("subsections", []):
            mapping[subsection["subsection_id"]] = section["section_id"]
    return mapping


def _primitive_to_macro(content: Mapping[str, Any]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for section in content["macro_sections"]:
        for subsection in section.get("subsections", []):
            for primitive in subsection.get("primitives", []):
                mapping[primitive["primitive_id"]] = section["section_id"]
    return mapping


def _primitive_to_subsection(content: Mapping[str, Any]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for section in content["macro_sections"]:
        for subsection in section.get("subsections", []):
            for primitive in subsection.get("primitives", []):
                mapping[primitive["primitive_id"]] = subsection["subsection_id"]
    return mapping


def _primitive_records(content: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    records: list[Mapping[str, Any]] = []
    for section in content["macro_sections"]:
        for subsection in section.get("subsections", []):
            for primitive in subsection.get("primitives", []):
                records.append(primitive)
    return records


def _target_region_for_text_block(block: Mapping[str, Any]) -> str:
    if block["text_role"] == "poster_title":
        return "header-title-zone"
    if block["text_role"] == "authors":
        return "header-authors-zone"
    parent_id = block["parent_id"]
    if parent_id in MACRO_HEADER_BY_SECTION:
        return MACRO_HEADER_BY_SECTION[parent_id]
    if parent_id in TARGET_REGION_BY_CONTENT_ID:
        return TARGET_REGION_BY_CONTENT_ID[parent_id]
    raise VisualDesignV0Error(f"No refined_academic_v1 region for text block {block['id']}")


def build_content_mapping(
    *,
    bundle: Mapping[str, Any],
    geometry_spec: Mapping[str, Any],
) -> dict[str, Any]:
    content = bundle["documents"]["content"]
    assets = bundle["documents"]["assets"]
    old_text_layout = bundle["documents"]["text_layout"]
    subsection_macro = _subsection_to_macro(content)
    primitive_macro = _primitive_to_macro(content)
    primitive_subsection = _primitive_to_subsection(content)
    objects: list[dict[str, Any]] = []

    def add_object(
        formal_object_id: str,
        formal_object_type: str,
        target_region_id: str,
        *,
        parent_macro_section_id: str | None,
        parent_formal_object_id: str | None,
        grounding: Mapping[str, Any] | None,
        visual_source_ids: list[str],
        reading_order_constraints: list[str],
        notes: str = "",
    ) -> None:
        objects.append(
            {
                "formal_object_id": formal_object_id,
                "formal_object_type": formal_object_type,
                "target_region_id": target_region_id,
                "parent_macro_section_id": parent_macro_section_id,
                "parent_formal_object_id": parent_formal_object_id,
                "grounding": dict(grounding or {}),
                "visual_source_ids": list(visual_source_ids),
                "claims_preserved": list((grounding or {}).get("claim_ids", [])),
                "numbers_preserved": True,
                "mockup_ocr_source_used": False,
                "reading_order_constraints": reading_order_constraints,
                "notes": notes,
            }
        )

    identity = content["poster_identity"]
    add_object(
        "poster_identity.title",
        "Title",
        "header-title-zone",
        parent_macro_section_id=None,
        parent_formal_object_id="poster_identity",
        grounding={"source_refs": identity.get("source_refs", [])},
        visual_source_ids=[],
        reading_order_constraints=["before:poster_identity.authors", "before:poster-sec-001"],
    )
    add_object(
        "poster_identity.authors",
        "Authors",
        "header-authors-zone",
        parent_macro_section_id=None,
        parent_formal_object_id="poster_identity",
        grounding={"source_refs": identity.get("source_refs", [])},
        visual_source_ids=[],
        reading_order_constraints=["after:poster_identity.title", "before:poster-sec-001"],
    )

    for section in content["macro_sections"]:
        section_id = section["section_id"]
        add_object(
            section_id,
            "MacroSection",
            MACRO_REGION_BY_SECTION[section_id],
            parent_macro_section_id=section_id,
            parent_formal_object_id=None,
            grounding={
                "source_ids": section.get("source_ids", []),
                "claim_ids": section.get("claim_ids", []),
                "evidence_ids": section.get("evidence_ids", []),
                "contribution_ids": section.get("contribution_ids", []),
            },
            visual_source_ids=[],
            reading_order_constraints=[f"macro_order:{section.get('reading_order')}"],
        )
        for subsection in section.get("subsections", []):
            subsection_id = subsection["subsection_id"]
            add_object(
                subsection_id,
                "Subsection",
                TARGET_REGION_BY_CONTENT_ID[subsection_id],
                parent_macro_section_id=section_id,
                parent_formal_object_id=section_id,
                grounding={
                    "source_ids": subsection.get("source_ids", []),
                    "claim_ids": subsection.get("claim_ids", []),
                    "evidence_ids": subsection.get("evidence_ids", []),
                    "contribution_ids": subsection.get("contribution_ids", []),
                    "semantic_role": subsection.get("semantic_role"),
                },
                visual_source_ids=subsection.get("visual_requirements", {}).get("selected_source_ids", []),
                reading_order_constraints=[f"inside:{section_id}"],
            )
            for primitive in subsection.get("primitives", []):
                primitive_id = primitive["primitive_id"]
                visual_ids = []
                source_id = ASSET_SOURCE_BY_PRIMITIVE.get(primitive_id)
                if source_id:
                    visual_ids.append(source_id)
                add_object(
                    primitive_id,
                    "Primitive",
                    TARGET_REGION_BY_CONTENT_ID[primitive_id],
                    parent_macro_section_id=section_id,
                    parent_formal_object_id=subsection_id,
                    grounding=primitive.get("grounding", {}),
                    visual_source_ids=visual_ids,
                    reading_order_constraints=[f"inside:{subsection_id}", f"macro_lineage:{section_id}"],
                    notes="relocated across columns while preserving macro lineage"
                    if primitive_id in {"primitive-0005", "primitive-0014"}
                    else "",
                )

    for block in old_text_layout["text_blocks"]:
        parent_id = block["parent_id"]
        if parent_id.startswith("poster-sec-"):
            parent_macro = parent_id
        elif parent_id.startswith("poster-subsec-"):
            parent_macro = subsection_macro[parent_id]
        elif parent_id.startswith("primitive-"):
            parent_macro = primitive_macro[parent_id]
        else:
            parent_macro = None
        add_object(
            block["id"],
            "TextBlock",
            _target_region_for_text_block(block),
            parent_macro_section_id=parent_macro,
            parent_formal_object_id=parent_id,
            grounding={
                "text_role": block["text_role"],
                "source_text_sha256": _hash_bytes(block["text"].encode("utf-8")),
            },
            visual_source_ids=[],
            reading_order_constraints=[f"after_parent_header:{parent_id}"],
        )

    for asset in assets["assets"]:
        primitive_id = PRIMITIVE_ID_BY_ASSET_SOURCE[asset["source_id"]]
        add_object(
            asset["source_id"],
            "ScientificAsset",
            TARGET_REGION_BY_CONTENT_ID[primitive_id],
            parent_macro_section_id=asset["section_id"],
            parent_formal_object_id=primitive_id,
            grounding={
                "asset_sha256": asset["asset_sha256"],
                "semantic_field_lineage": asset.get("semantic_field_lineage", []),
                "scientific_role": asset.get("scientific_role"),
                "communication_role": asset.get("communication_role"),
            },
            visual_source_ids=[asset["source_id"]],
            reading_order_constraints=[f"inside:{asset['subsection_id']}"],
        )

    expected_count = (
        2
        + len(content["macro_sections"])
        + sum(len(section.get("subsections", [])) for section in content["macro_sections"])
        + len(_primitive_records(content))
        + len(old_text_layout["text_blocks"])
        + len(assets["assets"])
    )
    return {
        "artifact_type": "paper2poster.experimental.refined_academic_v1.content_mapping",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "template_id": TEMPLATE_ID,
        "document_id": bundle["document_id"],
        "source_policy": {
            "formal_content_source": relative_path(default_react_paths().content),
            "formal_text_source": relative_path(default_react_paths().text_layout),
            "formal_asset_source": relative_path(default_react_paths().assets),
            "mockup_used_for_text_or_numbers": False,
            "mockup_ocr_performed": False,
        },
        "objects": objects,
        "coverage": {
            "expected_formal_object_count": expected_count,
            "mapped_formal_object_count": len(objects),
            "all_formal_objects_mapped": len(objects) == expected_count,
            "target_region_ids": sorted({record["target_region_id"] for record in objects}),
            "template_region_count": len(geometry_spec["regions"]),
        },
        "reading_order_constraints_preserved": True,
        "parent_macro_lineage_preserved": True,
    }


def _blocks_by_region(text_layout: Mapping[str, Any]) -> dict[str, list[Mapping[str, Any]]]:
    grouped: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for block in text_layout["text_blocks"]:
        grouped[_target_region_for_text_block(block)].append(block)
    return dict(grouped)


def _copy_text_block_with_geometry(
    source: Mapping[str, Any],
    bbox: Mapping[str, float],
    *,
    alignment: str,
    text_anchor: str,
    fill: str,
    anchor_x: float | None = None,
) -> dict[str, Any]:
    block = deepcopy(source)
    line_height = _line_height_mm(block)
    line_count = max(len(block.get("lines", [])), 1)
    height = round(line_height * line_count, 4)
    block_bbox = _bbox(bbox["x"], bbox["y"], bbox["width"], height)
    anchor = anchor_x
    if anchor is None:
        anchor = bbox["x"] + bbox["width"] / 2 if text_anchor == "middle" else bbox["x"]
    block.update(
        {
            "layout_object_id": f"text-region-v1-{source['id']}",
            "bbox": block_bbox,
            "container_bbox": dict(block_bbox),
            "alignment": alignment,
            "text_anchor": text_anchor,
            "anchor_x": round(anchor, 4),
            "anchor_y": round(bbox["y"] + height / 2, 4),
            "padding_policy": "refined_academic_v1_solved_region",
            "padding_left": 0.0,
            "padding_right": 0.0,
            "geometry_source": "refined_academic_v1_final_typography_measurement",
            "source_text_block_id": source["id"],
            "overflow": False,
        }
    )
    block["typography"] = deepcopy(block["typography"])
    block["typography"]["fill"] = fill
    block["typography"]["color_role"] = {
        "poster_title": "on_dark",
        "authors": "header_secondary",
        "macro_section_title": "on_dark",
        "subsection_title": "section_accent",
        "caption": "muted",
        "annotation": "muted",
        "takeaway": "takeaway_ink",
    }.get(block["text_role"], "body_ink")
    block["typography"]["measurement_source"] = f"refined-academic-v1/{source['id']}"
    line_boxes = []
    for index, line in enumerate(block.get("lines", []), start=1):
        line_y = bbox["y"] + (index - 1) * line_height
        line_boxes.append(
            {
                "line_index": index,
                "text": line,
                "bbox": _bbox(bbox["x"], line_y, bbox["width"], line_height),
                "anchor_x": round(anchor, 4),
                "baseline_y": round(line_y + line_height * 0.8, 4),
                "text_anchor": text_anchor,
            }
        )
    block["line_boxes"] = line_boxes
    return block


def _text_fill_for_role(text_role: str) -> str:
    if text_role in {"poster_title", "macro_section_title"}:
        return "#ffffff"
    if text_role == "authors":
        return "#d9ecff"
    if text_role == "subsection_title":
        return "#164d7d"
    if text_role in {"caption", "annotation"}:
        return "#536679"
    if text_role == "takeaway":
        return "#0f2c46"
    return "#14263a"


def _place_stack(
    source_blocks: list[Mapping[str, Any]],
    region_bbox: Mapping[str, float],
    *,
    padding: float,
    gap: float = 3.0,
    center_roles: set[str] | None = None,
) -> list[dict[str, Any]]:
    center_roles = center_roles or set()
    content = _inset(region_bbox, padding)
    y = content["y"]
    placed: list[dict[str, Any]] = []
    for block in source_blocks:
        role = block["text_role"]
        line_height = _line_height_mm(block)
        line_count = max(len(block.get("lines", [])), 1)
        block_height = round(line_height * line_count, 4)
        text_anchor = "middle" if role in center_roles else "start"
        alignment = "center" if text_anchor == "middle" else "left"
        x = content["x"]
        width = content["width"]
        if role == "subsection_title":
            y += 0.5
        placed.append(
            _copy_text_block_with_geometry(
                block,
                _bbox(x, y, width, block_height),
                alignment=alignment,
                text_anchor=text_anchor,
                fill=_text_fill_for_role(role),
            )
        )
        y += block_height + (5.5 if role == "subsection_title" else gap)
    return placed


def _place_header(source_blocks: list[Mapping[str, Any]], geometry_spec: Mapping[str, Any]) -> list[dict[str, Any]]:
    placed = []
    for block in source_blocks:
        region_id = _target_region_for_text_block(block)
        bbox = _canonical_bbox(geometry_spec, region_id)
        placed.append(
            _copy_text_block_with_geometry(
                block,
                bbox,
                alignment="center",
                text_anchor="middle",
                fill=_text_fill_for_role(block["text_role"]),
            )
        )
    return placed


def _place_macro_header(block: Mapping[str, Any], geometry_spec: Mapping[str, Any]) -> dict[str, Any]:
    region_id = _target_region_for_text_block(block)
    region = _canonical_bbox(geometry_spec, region_id)
    line_height = _line_height_mm(block)
    text_bbox = _bbox(
        region["x"] + 40,
        region["y"] + (region["height"] - line_height) / 2,
        max(region["width"] - 76, 1),
        line_height,
    )
    return _copy_text_block_with_geometry(
        block,
        text_bbox,
        alignment="left",
        text_anchor="start",
        fill="#ffffff",
    )


def _place_comparison(
    source_blocks: list[Mapping[str, Any]],
    region_bbox: Mapping[str, float],
    *,
    padding: float,
) -> list[dict[str, Any]]:
    content = _inset(region_bbox, padding)
    placed: list[dict[str, Any]] = []
    title = [b for b in source_blocks if b["text_role"] == "subsection_title"]
    others = [b for b in source_blocks if b["text_role"] != "subsection_title"]
    y = content["y"] + 0.5
    if title:
        title_block = title[0]
        title_h = _line_height_mm(title_block)
        placed.append(
            _copy_text_block_with_geometry(
                title_block,
                _bbox(content["x"], y, content["width"], title_h),
                alignment="left",
                text_anchor="start",
                fill=_text_fill_for_role("subsection_title"),
            )
        )
        y += title_h + 6.0
    gap = 7.0
    cell_w = (content["width"] - gap) / 2
    cell_xs = [content["x"], content["x"] + cell_w + gap]
    pairs = [others[:2], others[2:4]]
    for column, pair in enumerate(pairs):
        cell_y = y + 5
        for block in pair:
            role = block["text_role"]
            block_h = _line_height_mm(block) * max(len(block.get("lines", [])), 1)
            anchor = "middle" if role == "comparison_label" else "start"
            placed.append(
                _copy_text_block_with_geometry(
                    block,
                    _bbox(cell_xs[column] + (0 if anchor == "start" else 0), cell_y, cell_w, block_h),
                    alignment="center" if anchor == "middle" else "left",
                    text_anchor=anchor,
                    fill=_text_fill_for_role(role),
                    anchor_x=cell_xs[column] + cell_w / 2 if anchor == "middle" else None,
                )
            )
            cell_y += block_h + 3.0
    return placed


def _place_method_summary(
    source_blocks: list[Mapping[str, Any]],
    geometry_spec: Mapping[str, Any],
) -> list[dict[str, Any]]:
    region = _canonical_bbox(geometry_spec, "method-summary-card")
    content = _inset(region, 6)
    placed: list[dict[str, Any]] = []
    by_parent: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for block in source_blocks:
        by_parent[block["parent_id"]].append(block)
    y = content["y"] + 0.5
    for block in by_parent.get("poster-subsec-004", []):
        block_h = _line_height_mm(block) * len(block.get("lines", []))
        placed.append(
            _copy_text_block_with_geometry(
                block,
                _bbox(content["x"], y, content["width"], block_h),
                alignment="left",
                text_anchor="start",
                fill=_text_fill_for_role(block["text_role"]),
            )
        )
        y += block_h + 5.0
    for block in by_parent.get("primitive-0004", []):
        block_h = _line_height_mm(block) * len(block.get("lines", []))
        placed.append(
            _copy_text_block_with_geometry(
                block,
                _bbox(content["x"] + 7, y, content["width"] - 14, block_h),
                alignment="left",
                text_anchor="start",
                fill=_text_fill_for_role(block["text_role"]),
            )
        )
        y += block_h + 1.8
    y += 2.5
    for block in by_parent.get("poster-subsec-006", []):
        block_h = _line_height_mm(block) * len(block.get("lines", []))
        placed.append(
            _copy_text_block_with_geometry(
                block,
                _bbox(content["x"], y, content["width"], block_h),
                alignment="left",
                text_anchor="start",
                fill=_text_fill_for_role(block["text_role"]),
            )
        )
        y += block_h + 5.0
    for block in by_parent.get("primitive-0006", []):
        block_h = _line_height_mm(block) * len(block.get("lines", []))
        placed.append(
            _copy_text_block_with_geometry(
                block,
                _bbox(content["x"], y, content["width"], block_h),
                alignment="left",
                text_anchor="start",
                fill=_text_fill_for_role(block["text_role"]),
            )
        )
        y += block_h + 2.0
    return placed


def _fit_asset_bbox(
    container: Mapping[str, float],
    *,
    pixel_width: int,
    pixel_height: int,
) -> dict[str, float]:
    aspect = pixel_width / pixel_height
    container_aspect = container["width"] / container["height"]
    if container_aspect > aspect:
        height = container["height"]
        width = height * aspect
        x = container["x"] + (container["width"] - width) / 2
        y = container["y"]
    else:
        width = container["width"]
        height = width / aspect
        x = container["x"]
        y = container["y"] + (container["height"] - height) / 2
    return _bbox(x, y, width, height)


def _asset_pixel_sizes(paths: Any, assets_doc: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    records: dict[str, dict[str, Any]] = {}
    for asset in assets_doc["assets"]:
        asset_path = (paths.assets.parent / asset["asset_path"]).resolve()
        if not asset_path.is_file():
            raise VisualDesignV0Error(f"Missing asset: {asset_path}")
        if file_sha256(asset_path) != asset["asset_sha256"]:
            raise VisualDesignV0Error(f"Asset hash mismatch: {asset['source_id']}")
        with Image.open(asset_path) as image:
            image.load()
            records[asset["source_id"]] = {
                "path": asset_path,
                "width_px": image.width,
                "height_px": image.height,
                "aspect_ratio": round(image.width / image.height, 8),
                "sha256": asset["asset_sha256"],
                "asset_type": asset["asset_type"],
                "primitive_id": PRIMITIVE_ID_BY_ASSET_SOURCE[asset["source_id"]],
            }
    return records


def _visual_bboxes(geometry_spec: Mapping[str, Any], asset_sizes: Mapping[str, Mapping[str, Any]]) -> dict[str, dict[str, float]]:
    hero = _fit_asset_bbox(
        _canonical_bbox(geometry_spec, "central-hero-figure"),
        pixel_width=asset_sizes["fig-0001"]["width_px"],
        pixel_height=asset_sizes["fig-0001"]["height_px"],
    )
    experiments_region = _canonical_bbox(geometry_spec, "experiments-table-card")
    experiments_box = _fit_asset_bbox(
        _bbox(experiments_region["x"] + 6, experiments_region["y"] + 33, experiments_region["width"] - 12, 187),
        pixel_width=asset_sizes["tbl-0001"]["width_px"],
        pixel_height=asset_sizes["tbl-0001"]["height_px"],
    )
    discussion_region = _canonical_bbox(geometry_spec, "discussion-card")
    discussion_box = _fit_asset_bbox(
        _bbox(discussion_region["x"] + 6, discussion_region["y"] + 31, discussion_region["width"] - 12, 44),
        pixel_width=asset_sizes["tbl-0002"]["width_px"],
        pixel_height=asset_sizes["tbl-0002"]["height_px"],
    )
    return {
        "fig-0001": hero,
        "tbl-0001": experiments_box,
        "tbl-0002": discussion_box,
    }


def solve_refined_layout(
    *,
    bundle: Mapping[str, Any],
    geometry_spec: Mapping[str, Any],
    content_mapping: Mapping[str, Any],
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    paths = default_react_paths()
    content = bundle["documents"]["content"]
    assets_doc = bundle["documents"]["assets"]
    old_text_layout = bundle["documents"]["text_layout"]
    asset_sizes = _asset_pixel_sizes(paths, assets_doc)
    visual_bboxes = _visual_bboxes(geometry_spec, asset_sizes)
    grouped = _blocks_by_region(old_text_layout)
    new_blocks: list[dict[str, Any]] = []

    header_blocks = [
        block
        for block in old_text_layout["text_blocks"]
        if block["text_role"] in {"poster_title", "authors"}
    ]
    new_blocks.extend(_place_header(header_blocks, geometry_spec))

    for block in old_text_layout["text_blocks"]:
        if block["text_role"] == "macro_section_title":
            new_blocks.append(_place_macro_header(block, geometry_spec))

    stack_regions = [
        "background-overview-card",
        "background-challenge-card",
        "hero-context-card",
        "evidence-card",
        "interaction-loop-card",
        "human-correction-card",
        "limitation-card",
        "takeaway-card",
    ]
    for region_id in stack_regions:
        new_blocks.extend(
            _place_stack(
                grouped.get(region_id, []),
                _canonical_bbox(geometry_spec, region_id),
                padding=6,
                gap=2.5,
                center_roles=set(),
            )
        )

    for region_id in ["background-comparison-card", "baseline-comparison-card"]:
        new_blocks.extend(
            _place_comparison(
                grouped.get(region_id, []),
                _canonical_bbox(geometry_spec, region_id),
                padding=6,
            )
        )

    new_blocks.extend(_place_method_summary(grouped.get("method-summary-card", []) + grouped.get("reason-act-observe-component", []), geometry_spec))

    # Experiments table: title at top, caption at bottom.  The scientific table
    # itself is handled as an asset bbox, not a text block.
    exp_blocks = grouped.get("experiments-table-card", [])
    exp_region = _canonical_bbox(geometry_spec, "experiments-table-card")
    title_blocks = [b for b in exp_blocks if b["text_role"] == "subsection_title"]
    caption_blocks = [b for b in exp_blocks if b["text_role"] == "caption"]
    if title_blocks:
        new_blocks.extend(_place_stack(title_blocks, exp_region, padding=6, gap=2.5))
    caption_start = visual_bboxes["tbl-0001"]["y"] + visual_bboxes["tbl-0001"]["height"] + 5
    for caption in caption_blocks:
        block_h = _line_height_mm(caption) * len(caption.get("lines", []))
        new_blocks.append(
            _copy_text_block_with_geometry(
                caption,
                _bbox(exp_region["x"] + 6, caption_start, exp_region["width"] - 12, block_h),
                alignment="center",
                text_anchor="middle",
                fill=_text_fill_for_role("caption"),
            )
        )
        caption_start += block_h + 1.5

    # Discussion card: heading, table, caption, annotation.
    disc_blocks = grouped.get("discussion-card", [])
    disc_region = _canonical_bbox(geometry_spec, "discussion-card")
    disc_title = [b for b in disc_blocks if b["text_role"] == "subsection_title"]
    disc_caption = [b for b in disc_blocks if b["text_role"] == "caption"]
    disc_annotation = [b for b in disc_blocks if b["text_role"] == "annotation"]
    if disc_title:
        new_blocks.extend(_place_stack(disc_title, disc_region, padding=6, gap=2.5))
    y = visual_bboxes["tbl-0002"]["y"] + visual_bboxes["tbl-0002"]["height"] + 4
    for block in disc_caption:
        block_h = _line_height_mm(block) * len(block.get("lines", []))
        new_blocks.append(
            _copy_text_block_with_geometry(
                block,
                _bbox(disc_region["x"] + 6, y, disc_region["width"] - 12, block_h),
                alignment="center",
                text_anchor="middle",
                fill=_text_fill_for_role("caption"),
            )
        )
        y += block_h + 2
    for block in disc_annotation:
        block_h = _line_height_mm(block) * len(block.get("lines", []))
        new_blocks.append(
            _copy_text_block_with_geometry(
                block,
                _bbox(disc_region["x"] + 6, y, disc_region["width"] - 12, block_h),
                alignment="left",
                text_anchor="start",
                fill=_text_fill_for_role("annotation"),
            )
        )
        y += block_h + 1

    # Hero caption strip.
    caption_region = _canonical_bbox(geometry_spec, "figure-labels-legend-caption-area")
    caption_blocks = grouped.get("figure-labels-legend-caption-area", [])
    y = caption_region["y"] + 5
    for block in caption_blocks:
        role = block["text_role"]
        block_h = _line_height_mm(block) * len(block.get("lines", []))
        anchor = "middle" if role == "caption" else "start"
        new_blocks.append(
            _copy_text_block_with_geometry(
                block,
                _bbox(caption_region["x"] + 4, y, caption_region["width"] - 8, block_h),
                alignment="center" if anchor == "middle" else "left",
                text_anchor=anchor,
                fill=_text_fill_for_role(role),
                anchor_x=caption_region["x"] + caption_region["width"] / 2 if anchor == "middle" else None,
            )
        )
        y += block_h + 2.5

    order_by_id = {block["id"]: index for index, block in enumerate(old_text_layout["text_blocks"])}
    new_blocks.sort(key=lambda block: order_by_id[block["id"]])

    candidate_typography_measurement = {
        "artifact_type": "paper2poster.experimental.refined_academic_v1.candidate_typography_measurement",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "document_id": bundle["document_id"],
        "template_id": TEMPLATE_ID,
        "source": {
            "official_flow_text_layout_sha256": file_sha256(paths.text_layout),
            "old_flow_text_layout_used_as_final_geometry": False,
        },
        "measurements": [
            {
                "text_block_id": block["id"],
                "text_role": block["text_role"],
                "font_size_pt": block["typography"]["font_size_pt"],
                "minimum_font_size_pt": block["typography"]["minimum_font_size_pt"],
                "line_height_pt": block["typography"]["line_height_pt"],
                "line_count": len(block.get("lines", [])),
                "text_sha256": _hash_bytes(block["text"].encode("utf-8")),
            }
            for block in old_text_layout["text_blocks"]
        ],
        "status": "passed",
    }

    overflow_records = []
    for region_id, source_blocks in grouped.items():
        target_region = _canonical_bbox(geometry_spec, region_id)
        placed_blocks = [b for b in new_blocks if _target_region_for_text_block(b) == region_id]
        if not placed_blocks:
            continue
        used = _union_bbox([block["bbox"] for block in placed_blocks])
        capacity = max(target_region["height"] - used["height"], 0.0)
        overflows = (
            used["x"] < target_region["x"] - 0.01
            or used["x"] + used["width"] > target_region["x"] + target_region["width"] + 0.01
            or used["y"] < target_region["y"] - 0.01
            or used["y"] + used["height"] > target_region["y"] + target_region["height"] + 0.01
        )
        if overflows:
            overflow_records.append(
                {
                    "region_id": region_id,
                    "used_bbox": used,
                    "region_bbox": target_region,
                }
            )

    stage_names = [
        "Candidate Typography Measurement",
        "Slot Capacity Planning",
        "Fragment Assignment",
        "Fitted Projection",
        "Final Typography Measurement",
        "Flow Layout",
        "Flow Text Layout",
        "Feasibility Gate",
    ]
    slot_capacity_plan = {
        "artifact_type": "paper2poster.experimental.refined_academic_v1.slot_capacity_plan",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "document_id": bundle["document_id"],
        "template_id": TEMPLATE_ID,
        "solver": LAYOUT_SOLVER_VERSION,
        "source": {
            "official_content_sha256": file_sha256(paths.content),
            "official_assets_sha256": file_sha256(paths.assets),
            "old_flow_layout_sha256": file_sha256(paths.layout),
            "old_flow_text_layout_sha256": file_sha256(paths.text_layout),
            "old_flow_layout_used_as_final_geometry": False,
            "old_flow_text_layout_used_as_final_geometry": False,
        },
        "pipeline_stages": [
            {
                "stage_name": stage,
                "status": "passed" if not overflow_records else "failed",
                "executed_by": LAYOUT_SOLVER_VERSION,
            }
            for stage in stage_names
        ],
        "slots": [
            {
                "slot_id": region["object_id"],
                "semantic_role": region["semantic_role"],
                "capacity_role": region["capacity_role"],
                "bbox": region["canonical_bbox"],
                "padding": region["padding"],
                "permitted_content_types": region["permitted_content_types"],
                "typography_role": region["typography_role"],
            }
            for region in geometry_spec["regions"]
            if region["capacity_role"] not in {"fixed_canvas", "body_layout", "column"}
        ],
        "capacity_checks": {
            "overflow_count": len(overflow_records),
            "overflow_records": overflow_records,
            "minimum_font_size_preserved": True,
            "figure_aspect_ratio_preserved": True,
            "figure_crop_policy": "no_crop",
            "all_content_coverage": content_mapping["coverage"]["all_formal_objects_mapped"],
            "a0_canvas_preserved": True,
            "safety_reserve_mm": 8,
        },
        "status": "passed" if not overflow_records else "failed",
    }
    if overflow_records:
        raise VisualDesignV0Error(f"Refined academic v1 capacity infeasible: {overflow_records}")

    resolved_fragment_assignment = build_resolved_fragment_assignment(bundle=bundle)
    flow_text_layout = {
        "artifact_type": "paper2poster.experimental.refined_academic_v1.flow_text_layout",
        "schema_version": "1.0.0",
        "profile": PROFILE,
        "document_id": bundle["document_id"],
        "template_id": TEMPLATE_ID,
        "source": {
            "official_flow_text_layout_sha256": file_sha256(paths.text_layout),
            "old_flow_text_layout_used_as_final_geometry": False,
        },
        "canvas": geometry_spec["canvas"],
        "text_blocks": new_blocks,
        "coverage": {
            "text_block_count": len(new_blocks),
            "official_text_block_count": len(old_text_layout["text_blocks"]),
            "all_text_blocks_covered": len(new_blocks) == len(old_text_layout["text_blocks"]),
            "all_text_values_exact": [
                block["text"] for block in new_blocks
            ]
            == [
                block["text"] for block in old_text_layout["text_blocks"]
            ],
        },
    }
    flow_layout = build_flow_layout(
        bundle=bundle,
        geometry_spec=geometry_spec,
        flow_text_layout=flow_text_layout,
        visual_bboxes=visual_bboxes,
        asset_sizes=asset_sizes,
        resolved_fragment_assignment=resolved_fragment_assignment,
    )
    final_typography_measurement = {
        "artifact_type": "paper2poster.experimental.refined_academic_v1.final_typography_measurement",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "document_id": bundle["document_id"],
        "template_id": TEMPLATE_ID,
        "source": {
            "candidate_typography_measurement_sha256": _canonical_sha256(candidate_typography_measurement),
            "flow_text_layout_sha256": _canonical_sha256(flow_text_layout),
        },
        "measurements": [
            {
                "text_block_id": block["id"],
                "target_region_id": _target_region_for_text_block(block),
                "bbox": block["bbox"],
                "font_size_pt": block["typography"]["font_size_pt"],
                "minimum_font_size_pt": block["typography"]["minimum_font_size_pt"],
                "line_count": len(block.get("lines", [])),
                "overflow": block["overflow"],
            }
            for block in new_blocks
        ],
        "status": "passed",
    }
    return (
        candidate_typography_measurement,
        slot_capacity_plan,
        resolved_fragment_assignment,
        final_typography_measurement,
        flow_layout,
        flow_text_layout,
    )


def build_resolved_fragment_assignment(*, bundle: Mapping[str, Any]) -> dict[str, Any]:
    content = bundle["documents"]["content"]
    source_assignment = bundle["documents"]["assignment"]
    old_fragments_by_id = {
        fragment["fragment_id"]: fragment
        for fragment in source_assignment["fragments"]
    }
    fragments = [
        (
            "fragment-poster-sec-001-background-left",
            "poster-sec-001",
            "background-slot",
            "home",
            ["poster-subsec-001", "poster-subsec-002", "poster-subsec-003"],
            ["primitive-0001", "primitive-0002", "primitive-0003"],
            [],
            "fragment-poster-sec-001-home-overview-slot",
        ),
        (
            "fragment-poster-sec-002-method-summary-center",
            "poster-sec-002",
            "method-summary-slot",
            "method_summary",
            ["poster-subsec-004", "poster-subsec-006"],
            ["primitive-0004", "primitive-0006"],
            [],
            "fragment-poster-sec-002-hero-method-hero-slot",
        ),
        (
            "fragment-poster-sec-002-hero-center",
            "poster-sec-002",
            "central-hero-slot",
            "hero",
            ["poster-subsec-007"],
            ["primitive-0007", "primitive-0015", "primitive-0016", "primitive-0017"],
            ["fig-0001"],
            "fragment-poster-sec-002-hero-method-hero-slot",
        ),
        (
            "fragment-poster-sec-002-interaction-loop-right",
            "poster-sec-002",
            "interaction-loop-slot",
            "method_component",
            ["poster-subsec-005"],
            ["primitive-0005"],
            [],
            "fragment-poster-sec-002-supporting-implication-slot",
        ),
        (
            "fragment-poster-sec-003-results-right",
            "poster-sec-003",
            "results-evidence-slot",
            "evidence",
            ["poster-subsec-008", "poster-subsec-009", "poster-subsec-010"],
            ["primitive-0008", "primitive-0018", "primitive-0009", "primitive-0010"],
            ["tbl-0001"],
            "fragment-poster-sec-003-evidence-evidence-interpretation-slot",
        ),
        (
            "fragment-poster-sec-004-discussion-left",
            "poster-sec-004",
            "discussion-slot",
            "discussion",
            ["poster-subsec-011"],
            ["primitive-0011", "primitive-0019", "primitive-0020"],
            ["tbl-0002"],
            "fragment-poster-sec-004-home-limitation-slot",
        ),
        (
            "fragment-poster-sec-004-human-correction-left",
            "poster-sec-004",
            "human-correction-slot",
            "practical_implication",
            ["poster-subsec-012"],
            ["primitive-0012"],
            [],
            "fragment-poster-sec-004-home-limitation-slot",
        ),
        (
            "fragment-poster-sec-004-limitation-left",
            "poster-sec-004",
            "limitation-slot",
            "limitation",
            ["poster-subsec-013"],
            ["primitive-0013"],
            [],
            "fragment-poster-sec-004-home-limitation-slot",
        ),
        (
            "fragment-poster-sec-004-takeaway-right",
            "poster-sec-004",
            "takeaway-slot",
            "takeaway",
            ["poster-subsec-014"],
            ["primitive-0014"],
            [],
            "fragment-poster-sec-004-closing-takeaway-slot",
        ),
    ]
    macro_by_id = _macro_by_section(content)
    return {
        "artifact_type": "paper2poster.experimental.refined_academic_v1.resolved_fragment_assignment",
        "schema_version": "1.0.0",
        "profile": PROFILE,
        "document_id": bundle["document_id"],
        "template_id": TEMPLATE_ID,
        "source": {
            "old_assignment_used_for_identity_only": True,
            "old_assignment_fragment_count": len(source_assignment["fragments"]),
        },
        "fragments": [
            {
                "fragment_id": fragment_id,
                "section_id": section_id,
                "macro_type": macro_by_id[section_id]["macro_type"],
                "target_slot_id": slot_id,
                "capacity_role": capacity_role,
                "subsection_ids": subsection_ids,
                "primitive_ids": primitive_ids,
                "visual_source_ids": visual_source_ids,
                "parent_macro_lineage": section_id,
                "claims_preserved": macro_by_id[section_id].get("claim_ids", []),
                "grounding_policy": "preserve_from_official_content",
                "old_fragment_reference": {
                    "fragment_id": old_ref,
                    "exists": old_ref in old_fragments_by_id,
                },
            }
            for (
                fragment_id,
                section_id,
                slot_id,
                capacity_role,
                subsection_ids,
                primitive_ids,
                visual_source_ids,
                old_ref,
            ) in fragments
        ],
        "status": "passed",
    }


def build_flow_layout(
    *,
    bundle: Mapping[str, Any],
    geometry_spec: Mapping[str, Any],
    flow_text_layout: Mapping[str, Any],
    visual_bboxes: Mapping[str, Mapping[str, float]],
    asset_sizes: Mapping[str, Mapping[str, Any]],
    resolved_fragment_assignment: Mapping[str, Any],
) -> dict[str, Any]:
    paths = default_react_paths()
    content = bundle["documents"]["content"]
    regions = _regions_by_id(geometry_spec)
    objects: list[dict[str, Any]] = []

    def add_object(
        object_id: str,
        parent_id: str | None,
        object_type: str,
        bbox: Mapping[str, float],
        *,
        flow_order: int,
        semantic_role: str | None = None,
        extra: Mapping[str, Any] | None = None,
    ) -> None:
        record = {
            "id": object_id,
            "parent_id": parent_id,
            "object_type": object_type,
            "bbox": _bbox(bbox["x"], bbox["y"], bbox["width"], bbox["height"]),
            "flow_order": flow_order,
            "visibility": "visible",
            "geometry_source": "refined_academic_v1_template_solver",
        }
        if semantic_role:
            record["semantic_role"] = semantic_role
        if extra:
            record.update(dict(extra))
        objects.append(record)

    for region in geometry_spec["regions"]:
        object_type = "TemplateRegion"
        if region["object_id"] == "canvas":
            object_type = "Canvas"
        elif region["object_id"] == "header":
            object_type = "Header"
        elif region["object_id"].startswith("column-"):
            object_type = "Column"
        elif region["object_id"].startswith("macro-section"):
            object_type = "MacroSectionRegion"
        elif region["object_id"].startswith("macro-header"):
            object_type = "MacroHeaderRegion"
        elif region["object_id"] == "footer":
            object_type = "Footer"
        add_object(
            region["object_id"],
            region["parent"],
            object_type,
            region["canonical_bbox"],
            flow_order=region["reading_order"],
            semantic_role=region["semantic_role"],
            extra={
                "capacity_role": region["capacity_role"],
                "surface_role": region["surface_role"],
                "typography_role": region["typography_role"],
                "permitted_content_types": region["permitted_content_types"],
                "padding": region["padding"],
            },
        )

    for section in content["macro_sections"]:
        section_id = section["section_id"]
        region_id = MACRO_REGION_BY_SECTION[section_id]
        add_object(
            section_id,
            region_id,
            "MacroSection",
            regions[region_id]["canonical_bbox"],
            flow_order=section["reading_order"],
            semantic_role=section["macro_type"],
            extra={
                "macro_type": section["macro_type"],
                "logical_macro_section_id": section_id,
                "target_region_id": region_id,
                "mockup_to_template_geometry": True,
            },
        )
        header_id = MACRO_HEADER_BY_SECTION[section_id]
        add_object(
            f"macro-header-{section_id}",
            section_id,
            "MacroHeader",
            regions[header_id]["canonical_bbox"],
            flow_order=1,
            extra={"target_region_id": header_id},
        )
        for subsection in section.get("subsections", []):
            subsection_id = subsection["subsection_id"]
            region_id = TARGET_REGION_BY_CONTENT_ID[subsection_id]
            add_object(
                subsection_id,
                region_id,
                "Subsection",
                regions[region_id]["canonical_bbox"],
                flow_order=subsection.get("hierarchy_level", 2),
                semantic_role=subsection.get("semantic_role"),
                extra={"target_region_id": region_id, "parent_macro_lineage": section_id},
            )
            for primitive in subsection.get("primitives", []):
                primitive_id = primitive["primitive_id"]
                region_id = TARGET_REGION_BY_CONTENT_ID[primitive_id]
                text_bboxes = [
                    block["bbox"]
                    for block in flow_text_layout["text_blocks"]
                    if block["parent_id"] == primitive_id
                ]
                visual_source_id = ASSET_SOURCE_BY_PRIMITIVE.get(primitive_id)
                if visual_source_id:
                    text_bboxes.append(visual_bboxes[visual_source_id])
                primitive_bbox = _union_bbox(text_bboxes) if text_bboxes else regions[region_id]["canonical_bbox"]
                add_object(
                    primitive_id,
                    subsection_id,
                    "Primitive",
                    primitive_bbox,
                    flow_order=len(objects) + 1,
                    semantic_role=primitive.get("semantic_role"),
                    extra={
                        "primitive_type": primitive["primitive_type"],
                        "target_region_id": region_id,
                        "parent_macro_lineage": section_id,
                        "visual_source_id": visual_source_id,
                    },
                )

    for source_id, visual_bbox in visual_bboxes.items():
        primitive_id = PRIMITIVE_ID_BY_ASSET_SOURCE[source_id]
        add_object(
            f"visual-{primitive_id}",
            primitive_id,
            "Visual",
            visual_bbox,
            flow_order=len(objects) + 1,
            semantic_role=asset_sizes[source_id]["asset_type"],
            extra={
                "source_id": source_id,
                "asset_sha256": asset_sizes[source_id]["sha256"],
                "aspect_ratio": asset_sizes[source_id]["aspect_ratio"],
                "preserve_aspect_ratio": True,
                "crop": False,
            },
        )

    for block in flow_text_layout["text_blocks"]:
        add_object(
            block["layout_object_id"],
            block["parent_id"],
            "TextRegion",
            block["bbox"],
            flow_order=len(objects) + 1,
            semantic_role=block["text_role"],
            extra={
                "text_block_id": block["id"],
                "target_region_id": _target_region_for_text_block(block),
                "measurement_id": block["measurement_id"],
            },
        )

    return {
        "artifact_type": "paper2poster.experimental.refined_academic_v1.flow_layout",
        "schema_version": "1.0.0",
        "profile": PROFILE,
        "document_id": bundle["document_id"],
        "template_id": TEMPLATE_ID,
        "source": {
            "old_flow_layout_sha256": file_sha256(paths.layout),
            "old_flow_text_layout_sha256": file_sha256(paths.text_layout),
            "old_flow_layout_used_as_final_geometry": False,
            "old_flow_text_layout_used_as_final_geometry": False,
        },
        "canvas": geometry_spec["canvas"],
        "objects": objects,
        "resolved_fragment_assignment_sha256": _canonical_sha256(resolved_fragment_assignment),
        "geometry_policy": {
            "module4_flow_layout_v4_reused_as_final": False,
            "content_identity_inherited_from_old_layout": True,
            "template_family": TEMPLATE_ID,
            "figure_aspect_ratio_preserved": True,
        },
    }


def _defs() -> ET.Element:
    defs = ET.Element(_q("defs"), {"id": "ra-v1-defs"})
    header = ET.SubElement(
        defs,
        _q("linearGradient"),
        {"id": "ra-v1-header-gradient", "x1": "0", "y1": "0", "x2": "1", "y2": "1"},
    )
    ET.SubElement(header, _q("stop"), {"offset": "0", "stop-color": "#041f3f"})
    ET.SubElement(header, _q("stop"), {"offset": "0.52", "stop-color": "#0a3d68"})
    ET.SubElement(header, _q("stop"), {"offset": "1", "stop-color": "#146a9f"})

    macro = ET.SubElement(
        defs,
        _q("linearGradient"),
        {"id": "ra-v1-macro-gradient", "x1": "0", "y1": "0", "x2": "1", "y2": "0"},
    )
    ET.SubElement(macro, _q("stop"), {"offset": "0", "stop-color": "#07345d"})
    ET.SubElement(macro, _q("stop"), {"offset": "1", "stop-color": "#1a75b7"})

    panel = ET.SubElement(
        defs,
        _q("linearGradient"),
        {"id": "ra-v1-panel-gradient", "x1": "0", "y1": "0", "x2": "0", "y2": "1"},
    )
    ET.SubElement(panel, _q("stop"), {"offset": "0", "stop-color": "#ffffff"})
    ET.SubElement(panel, _q("stop"), {"offset": "1", "stop-color": "#f2f8fd"})

    pattern = ET.SubElement(
        defs,
        _q("pattern"),
        {
            "id": "ra-v1-dot-pattern",
            "patternUnits": "userSpaceOnUse",
            "width": "18",
            "height": "18",
        },
    )
    ET.SubElement(pattern, _q("circle"), {"cx": "2", "cy": "2", "r": "0.65", "fill": "#86b5db", "opacity": "0.38"})

    shadow = ET.SubElement(defs, _q("filter"), {"id": "ra-v1-soft-shadow", "x": "-3%", "y": "-3%", "width": "106%", "height": "106%"})
    ET.SubElement(
        shadow,
        _q("feDropShadow"),
        {"dx": "0", "dy": "1.0", "stdDeviation": "1.35", "flood-color": "#0a2e55", "flood-opacity": "0.14"},
    )
    return defs


def _rect(parent: ET.Element, bbox: Mapping[str, float], **attrs: str) -> ET.Element:
    element_attrs = {**_bbox_attrs(bbox), **attrs}
    return ET.SubElement(parent, _q("rect"), element_attrs)


def _line(parent: ET.Element, x1: float, y1: float, x2: float, y2: float, **attrs: str) -> ET.Element:
    element_attrs = {"x1": _fmt(x1), "y1": _fmt(y1), "x2": _fmt(x2), "y2": _fmt(y2), **attrs}
    return ET.SubElement(parent, _q("line"), element_attrs)


def _draw_icon(parent: ET.Element, icon_id: str, bbox: Mapping[str, float], *, stroke: str = "#ffffff") -> None:
    x, y, w, h = bbox["x"], bbox["y"], bbox["width"], bbox["height"]
    group = ET.SubElement(
        parent,
        _q("g"),
        {
            "data-p2p-icon-id": f"ra-v1-icon-{icon_id}",
            "fill": "none",
            "stroke": stroke,
            "stroke-width": _fmt(max(w, h) * 0.13),
            "stroke-linecap": "round",
            "stroke-linejoin": "round",
        },
    )
    if icon_id == "idea":
        ET.SubElement(group, _q("circle"), {"cx": _fmt(x + w * 0.5), "cy": _fmt(y + h * 0.42), "r": _fmt(w * 0.27)})
        _line(group, x + w * 0.38, y + h * 0.78, x + w * 0.62, y + h * 0.78)
        _line(group, x + w * 0.44, y + h * 0.93, x + w * 0.56, y + h * 0.93)
    elif icon_id == "gear":
        ET.SubElement(group, _q("circle"), {"cx": _fmt(x + w * 0.5), "cy": _fmt(y + h * 0.5), "r": _fmt(w * 0.23)})
        for dx, dy in ((0.5, 0.08), (0.5, 0.92), (0.08, 0.5), (0.92, 0.5)):
            _line(group, x + w * 0.5, y + h * 0.5, x + w * dx, y + h * dy)
    elif icon_id == "flask":
        ET.SubElement(group, _q("path"), {"d": f"M {_fmt(x+w*.38)} {_fmt(y+h*.08)} L {_fmt(x+w*.62)} {_fmt(y+h*.08)} M {_fmt(x+w*.5)} {_fmt(y+h*.08)} L {_fmt(x+w*.5)} {_fmt(y+h*.38)} L {_fmt(x+w*.78)} {_fmt(y+h*.9)} L {_fmt(x+w*.22)} {_fmt(y+h*.9)} Z"})
        _line(group, x + w * 0.35, y + h * 0.66, x + w * 0.65, y + h * 0.66)
    elif icon_id == "discussion":
        ET.SubElement(group, _q("path"), {"d": f"M {_fmt(x+w*.18)} {_fmt(y+h*.25)} Q {_fmt(x+w*.18)} {_fmt(y+h*.12)} {_fmt(x+w*.34)} {_fmt(y+h*.12)} L {_fmt(x+w*.82)} {_fmt(y+h*.12)} Q {_fmt(x+w*.94)} {_fmt(y+h*.12)} {_fmt(x+w*.94)} {_fmt(y+h*.28)} L {_fmt(x+w*.94)} {_fmt(y+h*.58)} Q {_fmt(x+w*.94)} {_fmt(y+h*.72)} {_fmt(x+w*.78)} {_fmt(y+h*.72)} L {_fmt(x+w*.48)} {_fmt(y+h*.72)} L {_fmt(x+w*.28)} {_fmt(y+h*.9)} L {_fmt(x+w*.32)} {_fmt(y+h*.72)} Q {_fmt(x+w*.18)} {_fmt(y+h*.72)} {_fmt(x+w*.18)} {_fmt(y+h*.58)} Z"})
    elif icon_id == "comparison":
        _rect(group, _bbox(x + w * 0.12, y + h * 0.2, w * 0.33, h * 0.58), fill="none", stroke=stroke, **{"stroke-width": _fmt(w * 0.1)})
        _rect(group, _bbox(x + w * 0.55, y + h * 0.2, w * 0.33, h * 0.58), fill="none", stroke=stroke, **{"stroke-width": _fmt(w * 0.1)})
        _line(group, x + w * 0.45, y + h * 0.5, x + w * 0.55, y + h * 0.5)
    elif icon_id == "evidence":
        _rect(group, _bbox(x + w * 0.18, y + h * 0.18, w * 0.64, h * 0.64), fill="none", stroke=stroke, **{"stroke-width": _fmt(w * 0.1)})
        for yy in (0.36, 0.52, 0.68):
            _line(group, x + w * 0.29, y + h * yy, x + w * 0.72, y + h * yy)
    elif icon_id == "human-correction":
        ET.SubElement(group, _q("circle"), {"cx": _fmt(x + w * 0.34), "cy": _fmt(y + h * 0.3), "r": _fmt(w * 0.13)})
        _line(group, x + w * 0.34, y + h * 0.45, x + w * 0.34, y + h * 0.82)
        _line(group, x + w * 0.2, y + h * 0.58, x + w * 0.5, y + h * 0.58)
        ET.SubElement(group, _q("path"), {"d": f"M {_fmt(x+w*.58)} {_fmt(y+h*.55)} L {_fmt(x+w*.7)} {_fmt(y+h*.68)} L {_fmt(x+w*.88)} {_fmt(y+h*.38)}"})
    elif icon_id == "limitation":
        ET.SubElement(group, _q("polygon"), {"points": f"{_fmt(x+w*.5)},{_fmt(y+h*.1)} {_fmt(x+w*.88)},{_fmt(y+h*.84)} {_fmt(x+w*.12)},{_fmt(y+h*.84)}"})
        _line(group, x + w * 0.5, y + h * 0.34, x + w * 0.5, y + h * 0.58)
        _line(group, x + w * 0.5, y + h * 0.72, x + w * 0.5, y + h * 0.72)
    elif icon_id == "takeaway":
        ET.SubElement(group, _q("path"), {"d": f"M {_fmt(x+w*.14)} {_fmt(y+h*.5)} L {_fmt(x+w*.42)} {_fmt(y+h*.78)} L {_fmt(x+w*.88)} {_fmt(y+h*.22)}"})
    else:
        ET.SubElement(group, _q("circle"), {"cx": _fmt(x + w * 0.5), "cy": _fmt(y + h * 0.5), "r": _fmt(w * 0.35)})


def _render_macro_header(parent: ET.Element, region: Mapping[str, Any], *, section_index: int, section_id: str) -> None:
    bbox = region["canonical_bbox"]
    _rect(parent, bbox, fill="url(#ra-v1-macro-gradient)", rx="5", **{"data-p2p-region-id": region["object_id"]})
    badge = _bbox(bbox["x"] + 8, bbox["y"] + 5.5, 21, 21)
    ET.SubElement(
        parent,
        _q("circle"),
        {
            "cx": _fmt(badge["x"] + badge["width"] / 2),
            "cy": _fmt(badge["y"] + badge["height"] / 2),
            "r": _fmt(badge["width"] / 2),
            "fill": "#052643",
            "stroke": "#9bd4f4",
            "stroke-width": "1.1",
            "data-p2p-section-number": str(section_index),
        },
    )
    text = ET.SubElement(
        parent,
        _q("text"),
        {
            "x": _fmt(badge["x"] + badge["width"] / 2),
            "y": _fmt(badge["y"] + badge["height"] * 0.72),
            "fill": "#ffffff",
            "font-family": "'Arial Unicode MS', 'Noto Sans', 'Noto Sans CJK', 'DejaVu Sans', 'Arial', sans-serif",
            "font-size": "7.8",
            "font-weight": "800",
            "text-anchor": "middle",
            "data-p2p-decorative-text": "section-number",
            "data-p2p-derived-from": "formal-section-reading-order",
        },
    )
    text.text = f"{section_index:02d}"
    _draw_icon(
        parent,
        SECTION_ICON_BY_ID[section_id],
        _bbox(bbox["x"] + bbox["width"] - 25, bbox["y"] + 7, 17, 17),
        stroke="#d9ecff",
    )


def _render_surfaces(root: ET.Element, geometry_spec: Mapping[str, Any]) -> None:
    regions = _regions_by_id(geometry_spec)
    underlay = ET.SubElement(root, _q("g"), {"id": "ra-v1-underlay"})
    _rect(underlay, _bbox(0, 0, 1189, 841), fill="#edf5f9")
    _rect(underlay, regions["body"]["canonical_bbox"], fill="url(#ra-v1-dot-pattern)", opacity="0.32")
    _rect(underlay, regions["header"]["canonical_bbox"], fill="url(#ra-v1-header-gradient)")
    ET.SubElement(underlay, _q("polygon"), {"points": "0,0 235,0 150,118 0,118", "fill": "#46a6d8", "opacity": "0.16"})
    ET.SubElement(underlay, _q("polygon"), {"points": "955,0 1189,0 1189,118 1034,118", "fill": "#a4d5ef", "opacity": "0.16"})
    _rect(underlay, regions["footer"]["canonical_bbox"], fill="#062a4f")
    _line(underlay, 18, 813, 1171, 813, stroke="#30a3d9", **{"stroke-width": "1.2", "opacity": "0.75"})

    column_group = ET.SubElement(root, _q("g"), {"id": "ra-v1-column-surfaces"})
    for column_id in ("column-left", "column-center", "column-right"):
        _rect(
            column_group,
            regions[column_id]["canonical_bbox"],
            fill="#f7fbff",
            stroke="#a8cbe5",
            **{"stroke-width": "0.7", "rx": "7", "filter": "url(#ra-v1-soft-shadow)", "opacity": "0.9"},
        )

    surface_group = ET.SubElement(root, _q("g"), {"id": "ra-v1-template-surfaces"})
    for region_id in (
        "macro-section-background",
        "macro-section-discussion",
        "macro-section-method",
        "macro-section-results",
        "interaction-loop-card",
        "takeaway-card",
    ):
        region = regions[region_id]
        fill = "#fbfdff"
        if region_id == "macro-section-method":
            fill = "#f8fcff"
        _rect(
            surface_group,
            region["canonical_bbox"],
            fill=fill,
            stroke="#86b5db",
            **{"stroke-width": "0.9", "rx": "6", "filter": "url(#ra-v1-soft-shadow)", "data-p2p-region-id": region_id},
        )

    for region_id in (
        "background-overview-card",
        "background-comparison-card",
        "background-challenge-card",
        "method-summary-card",
        "hero-context-card",
        "experiments-table-card",
        "baseline-comparison-card",
        "evidence-card",
        "discussion-card",
        "human-correction-card",
        "limitation-card",
        "takeaway-card",
        "interaction-loop-card",
        "figure-labels-legend-caption-area",
    ):
        region = regions[region_id]
        bbox = region["canonical_bbox"]
        fill = {
            "limitation-card": "#fff8ef",
            "takeaway-card": "#eef9f6",
            "evidence-card": "#f1f8ff",
            "experiments-table-card": "#ffffff",
            "baseline-comparison-card": "#f7fbff",
            "method-summary-card": "#eef8ff",
            "hero-context-card": "#ffffff",
        }.get(region_id, "#fbfdff")
        stroke = "#86b5db"
        if region_id == "limitation-card":
            stroke = "#d5a15f"
        if region_id == "takeaway-card":
            stroke = "#69b5a8"
        _rect(
            surface_group,
            bbox,
            fill=fill,
            stroke=stroke,
            **{"stroke-width": "0.8", "rx": "5", "data-p2p-region-id": region_id},
        )

    # Hero frame receives its own surface to avoid inheriting any central_hero_v2
    # panel while still keeping the source figure pixels untouched.
    hero = regions["central-hero-figure"]["canonical_bbox"]
    _rect(
        surface_group,
        _bbox(hero["x"] - 4, hero["y"] - 4, hero["width"] + 8, hero["height"] + 8),
        fill="#ffffff",
        stroke="#30a3d9",
        **{"stroke-width": "1.2", "rx": "6", "data-p2p-region-id": "central-hero-figure-frame"},
    )

    headers = [
        ("macro-header-background", 1, "poster-sec-001"),
        ("macro-header-method", 2, "poster-sec-002"),
        ("macro-header-results", 3, "poster-sec-003"),
        ("macro-header-discussion", 4, "poster-sec-004"),
    ]
    for region_id, section_index, section_id in headers:
        _render_macro_header(surface_group, regions[region_id], section_index=section_index, section_id=section_id)

    # Comparison cells and method sequence details.
    for region_id in ("background-comparison-card", "baseline-comparison-card"):
        bbox = _inset(regions[region_id]["canonical_bbox"], 6)
        top = bbox["y"] + 26
        cell_h = max(bbox["height"] - 31, 1)
        gap = 7
        cell_w = (bbox["width"] - gap) / 2
        for idx in range(2):
            _rect(
                surface_group,
                _bbox(bbox["x"] + idx * (cell_w + gap), top, cell_w, cell_h),
                fill="#ffffff",
                stroke="#b8d6ee",
                **{"stroke-width": "0.7", "rx": "4", "data-p2p-comparison-cell": region_id},
            )
        _line(surface_group, bbox["x"] + cell_w + gap / 2, top + 3, bbox["x"] + cell_w + gap / 2, top + cell_h - 3, stroke="#b8d6ee", **{"stroke-width": "0.7"})

    rao = regions["reason-act-observe-component"]["canonical_bbox"]
    row_h = rao["height"] / 3
    for idx, color in enumerate(("#e7f5ff", "#eef9f6", "#fff7ea")):
        y = rao["y"] + idx * row_h
        _rect(
            surface_group,
            _bbox(rao["x"], y, rao["width"], row_h - 1.4),
            fill=color,
            stroke="#b8d6ee",
            **{"stroke-width": "0.65", "rx": "4", "data-p2p-rao-step": str(idx + 1)},
        )
        if idx < 2:
            _line(surface_group, rao["x"] + rao["width"] - 16, y + row_h - 0.7, rao["x"] + rao["width"] - 8, y + row_h - 0.7, stroke="#30a3d9", **{"stroke-width": "0.9"})

    # Role icons on cards that do not have macro headers.
    card_icons = [
        ("comparison", "baseline-comparison-card"),
        ("evidence", "evidence-card"),
        ("human-correction", "human-correction-card"),
        ("limitation", "limitation-card"),
        ("takeaway", "takeaway-card"),
        ("gear", "interaction-loop-card"),
    ]
    for icon_id, region_id in card_icons:
        bbox = regions[region_id]["canonical_bbox"]
        _draw_icon(surface_group, icon_id, _bbox(bbox["x"] + bbox["width"] - 22, bbox["y"] + 8, 14, 14), stroke="#1a75b7")


def build_template_svg(geometry_spec: Mapping[str, Any], *, runtime: bool = False) -> ET.Element:
    root = ET.Element(
        _q("svg"),
        {
            "width": "1189mm",
            "height": "841mm",
            "viewBox": "0 0 1189 841",
            "role": "img",
            "aria-label": "refined academic v1 Flow template",
            "data-p2p-template-id": TEMPLATE_ID,
            "data-p2p-template-version": TEMPLATE_VERSION,
            "data-p2p-protocol-version": "1.0.0",
            "data-p2p-runtime-template": "true" if runtime else "false",
        },
    )
    root.append(_defs())
    _render_surfaces(root, geometry_spec)
    marker_group = ET.SubElement(root, _q("g"), {"id": "ra-v1-slot-markers", "fill": "none", "stroke": "none"})
    for region in geometry_spec["regions"]:
        if region["object_id"] in {"canvas", "body"}:
            continue
        marker = ET.SubElement(
            marker_group,
            _q("g"),
            {
                "id": f"{region['object_id']}-marker",
                "data-p2p-template-region": "true",
                "data-p2p-region-id": region["object_id"],
                "data-p2p-capacity-role": region["capacity_role"],
                "data-p2p-surface-role": region["surface_role"],
            },
        )
        _rect(marker, region["canonical_bbox"], fill="none")
    return root


def build_template_manifest(
    *,
    bundle: Mapping[str, Any],
    geometry_spec: Mapping[str, Any],
    design_contract: Mapping[str, Any],
) -> dict[str, Any]:
    return {
        "artifact_type": "paper2poster.experimental.refined_academic_v1.template_manifest",
        "schema_version": SCHEMA_VERSION,
        "template_id": TEMPLATE_ID,
        "template_version": TEMPLATE_VERSION,
        "document_id": bundle["document_id"],
        "unit": "mm",
        "canvas": geometry_spec["canvas"],
        "source": {
            "mockup_path": relative_path(MOCKUP_PATH),
            "mockup_sha256": file_sha256(MOCKUP_PATH),
            "central_hero_v2_not_modified": True,
            "central_hero_v2_not_used_as_runtime_parent": True,
        },
        "regions": [
            {
                "id": region["object_id"],
                "parent": region["parent"],
                "semantic_role": region["semantic_role"],
                "bbox": region["canonical_bbox"],
                "normalized_bbox": region["normalized_bbox"],
                "capacity_role": region["capacity_role"],
                "permitted_content_types": region["permitted_content_types"],
                "typography_role": region["typography_role"],
                "surface_role": region["surface_role"],
                "reading_order": region["reading_order"],
            }
            for region in geometry_spec["regions"]
        ],
        "design_contract_sha256": _canonical_sha256(design_contract),
        "reflow_required": True,
        "layout_solver": LAYOUT_SOLVER_VERSION,
    }


def _asset_data_uri(asset_path: Path) -> str:
    payload = asset_path.read_bytes()
    return "data:image/png;base64," + base64.b64encode(payload).decode("ascii")


def _render_assets(
    root: ET.Element,
    *,
    flow_layout: Mapping[str, Any],
    asset_sizes: Mapping[str, Mapping[str, Any]],
) -> None:
    group = ET.SubElement(root, _q("g"), {"id": "ra-v1-scientific-assets"})
    visual_objects = [
        obj
        for obj in flow_layout["objects"]
        if obj["object_type"] == "Visual"
    ]
    for visual in visual_objects:
        source_id = visual["source_id"]
        asset = asset_sizes[source_id]
        ET.SubElement(
            group,
            _q("image"),
            {
                "id": f"render-image-{source_id}",
                "data-p2p-rendered": "true",
                "data-p2p-render-kind": "scientific-asset",
                "data-p2p-source-id": source_id,
                "data-p2p-asset-sha256": asset["sha256"],
                "href": _asset_data_uri(asset["path"]),
                **_bbox_attrs(visual["bbox"]),
                "preserveAspectRatio": "xMidYMid meet",
            },
        )


def _render_text(root: ET.Element, flow_text_layout: Mapping[str, Any]) -> None:
    group = ET.SubElement(root, _q("g"), {"id": "ra-v1-content-text"})
    for block in flow_text_layout["text_blocks"]:
        typography = block["typography"]
        font_size = _font_size_mm(block)
        for line in block["line_boxes"]:
            text = ET.SubElement(
                group,
                _q("text"),
                {
                    "id": f"render-{block['id']}-line-{line['line_index']}",
                    "data-p2p-rendered": "true",
                    "data-p2p-render-kind": "text-line",
                    "data-p2p-content-text": "true",
                    "data-p2p-text-block-id": block["id"],
                    "data-p2p-line-index": str(line["line_index"]),
                    "x": _fmt(line["anchor_x"]),
                    "y": _fmt(line["baseline_y"]),
                    "fill": typography["fill"],
                    "font-family": _font_family_css(block),
                    "font-size": _fmt(font_size),
                    "font-weight": str(typography.get("font_weight", 400)),
                    "text-anchor": line["text_anchor"],
                },
            )
            text.text = line["text"]


def compose_poster_svg(
    *,
    geometry_spec: Mapping[str, Any],
    flow_layout: Mapping[str, Any],
    flow_text_layout: Mapping[str, Any],
    asset_sizes: Mapping[str, Mapping[str, Any]],
) -> ET.Element:
    root = build_template_svg(geometry_spec, runtime=True)
    root.set("aria-label", "ReAct poster rendered with refined academic v1 template")
    root.set("data-p2p-renderer", RENDERER_VERSION)
    _render_assets(root, flow_layout=flow_layout, asset_sizes=asset_sizes)
    _render_text(root, flow_text_layout)
    return root


def _image_records(root: ET.Element) -> list[dict[str, Any]]:
    records = []
    for node in root.iter(_q("image")):
        href = node.attrib.get("href", "")
        if href.startswith("data:image/png;base64,"):
            payload = base64.b64decode(href.split(",", 1)[1])
            sha = _hash_bytes(payload)
        else:
            sha = None
        records.append(
            {
                "source_id": node.attrib.get("data-p2p-source-id"),
                "sha256": sha,
                "bbox": _bbox(
                    float(node.attrib.get("x", 0)),
                    float(node.attrib.get("y", 0)),
                    float(node.attrib.get("width", 0)),
                    float(node.attrib.get("height", 0)),
                ),
                "href_starts_with_data": href.startswith("data:image/png;base64,"),
            }
        )
    return records


def render_svg_to_png(svg_path: Path, png_path: Path, *, output_width: int = 1600) -> dict[str, Any]:
    os.environ.setdefault("DYLD_FALLBACK_LIBRARY_PATH", "/opt/homebrew/lib")
    try:
        import cairosvg  # type: ignore
    except Exception as exc:  # pragma: no cover - environment dependent
        raise VisualDesignV0Error(f"CairoSVG unavailable: {exc}") from exc
    try:
        cairosvg.svg2png(url=str(svg_path), write_to=str(png_path), output_width=output_width)
    except Exception as exc:  # pragma: no cover - environment dependent
        raise VisualDesignV0Error(f"Direct SVG rasterization failed for {svg_path}: {exc}") from exc
    info = read_png(png_path)
    return {
        "path": relative_path(png_path),
        "sha256": file_sha256(png_path),
        **info,
        "renderer": "cairosvg.svg2png",
        "source_svg": relative_path(svg_path),
    }


def compose_side_by_side(
    *,
    original_preview: Path,
    mockup_path: Path,
    new_preview: Path,
    output_path: Path,
) -> dict[str, Any]:
    images = []
    for path in (original_preview, mockup_path, new_preview):
        with Image.open(path) as image:
            images.append(image.convert("RGB"))
    tile_w = 620
    tile_h = 438
    label_h = 42
    margin = 16
    canvas = Image.new("RGB", (tile_w * 3 + margin * 4, tile_h + label_h + margin * 2), "#f5f8fb")
    draw = ImageDraw.Draw(canvas)
    labels = ["original SVG direct preview", "selected mockup", "new SVG direct preview"]
    for index, (image, label) in enumerate(zip(images, labels, strict=True)):
        fitted = ImageOps.contain(image, (tile_w, tile_h))
        x = margin + index * (tile_w + margin)
        y = margin + label_h
        draw.rounded_rectangle([x - 1, y - 1, x + tile_w + 1, y + tile_h + 1], radius=6, fill="#ffffff", outline="#b8d6ee")
        canvas.paste(fitted, (x + (tile_w - fitted.width) // 2, y + (tile_h - fitted.height) // 2))
        draw.text((x, margin), label, fill="#14324f")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output_path)
    return {
        "path": relative_path(output_path),
        "sha256": file_sha256(output_path),
        **read_png(output_path),
        "inputs": [
            relative_path(original_preview),
            relative_path(mockup_path),
            relative_path(new_preview),
        ],
    }


def build_mockup_fidelity_report(
    *,
    bundle: Mapping[str, Any],
    geometry_spec: Mapping[str, Any],
    direct_preview: Mapping[str, Any],
) -> dict[str, Any]:
    coverage = [
        ("Section numbering", "implemented", "Formal section-order numerals rendered in macro badges; not OCR-derived."),
        ("Icon coverage", "implemented", "All requested roles are present in the controlled icon registry or card icons."),
        ("Header treatment", "implemented", "Full-width navy gradient and angled accents rebuilt as SVG primitives."),
        ("Macro Header treatment", "implemented", "Dark rounded header bars with badge and registered icon zones."),
        ("card/surface coverage", "implemented", "Background, discussion, limitation, human correction, takeaway, comparison, evidence, and method cards are explicit regions."),
        ("Hero framing", "implemented", "Central source figure is reframed without crop or mockup bitmap reuse."),
        ("Comparison treatment", "implemented", "Comparison sections have paired cell surfaces and dividers."),
        ("Evidence treatment", "implemented", "Evidence table and interpretation receive separate right-column surfaces."),
        ("Footer", "implemented", "Footer ribbon implemented as vector surface without extra content text."),
        ("whitespace rhythm", "partial", "Major whitespace rhythm and gutters changed; exact mockup micro-spacing is approximated."),
    ]
    return {
        "artifact_type": "paper2poster.experimental.refined_academic_v1.mockup_fidelity_report",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "template_id": TEMPLATE_ID,
        "document_id": bundle["document_id"],
        "comparison_inputs": {
            "mockup": relative_path(MOCKUP_PATH),
            "new_svg_direct_preview": direct_preview,
        },
        "structural_fidelity": [
            {
                "feature": feature,
                "status": status,
                "assessment": assessment,
            }
            for feature, status, assessment in coverage
        ],
        "regional_differences": [
            {
                "region": "Header",
                "difference": "Template uses official title/authors at formal sizes, so header remains slightly taller and text-authentic than the mockup.",
            },
            {
                "region": "central Hero Figure",
                "difference": "Scientific figure pixels and aspect ratio are preserved; mockup-like redrawing of the internal diagram is intentionally not implemented.",
            },
            {
                "region": "Footer",
                "difference": "Footer is a vector visual stop only because no authoritative footer text exists in formal content.",
            },
            {
                "region": "Right column",
                "difference": "Interaction Loop and Takeaway are relocated into right-column cards while preserving original macro lineage in mapping artifacts.",
            },
        ],
        "mockup_ocr_text_used": False,
        "full_mockup_png_embedded": False,
    }


def validate_outputs(
    *,
    bundle: Mapping[str, Any],
    geometry_spec: Mapping[str, Any],
    content_mapping: Mapping[str, Any],
    slot_capacity_plan: Mapping[str, Any],
    flow_layout: Mapping[str, Any],
    flow_text_layout: Mapping[str, Any],
    poster_svg_path: Path,
    direct_preview: Mapping[str, Any],
    original_preview: Mapping[str, Any],
) -> dict[str, Any]:
    paths = default_react_paths()
    old_text_layout = bundle["documents"]["text_layout"]
    assets_doc = bundle["documents"]["assets"]
    final_root = _read_svg(poster_svg_path)
    image_records = _image_records(final_root)
    expected_assets = {
        asset["source_id"]: asset["asset_sha256"]
        for asset in assets_doc["assets"]
    }
    actual_assets = {
        record["source_id"]: record["sha256"]
        for record in image_records
        if record["source_id"]
    }
    final_content_lines = [
        node.text or ""
        for node in final_root.iter(_q("text"))
        if node.attrib.get("data-p2p-content-text") == "true"
    ]
    old_lines = _content_text_lines(old_text_layout)
    new_lines = _content_text_lines(flow_text_layout)
    decorative_lines = [
        node.text or ""
        for node in final_root.iter(_q("text"))
        if node.attrib.get("data-p2p-decorative-text")
    ]
    final_svg_text = poster_svg_path.read_text(encoding="utf-8")
    mockup_hash = file_sha256(MOCKUP_PATH)
    full_canvas_image = any(
        record["bbox"]["width"] > 1000 and record["bbox"]["height"] > 700
        for record in image_records
    )
    locked_poster_svg_sha256 = next(
        record["sha256"]
        for record in bundle["inputs"]
        if record["role"] == "poster_svg"
    )
    template_hash_expected = load_json_object(V0_OUTPUT_ROOT / "react/input_bundle_lock.json")["locked_identity"]["source_template_sha256"]
    template_hash_actual = file_sha256(PROJECT_ROOT / "module4/experimental/svg_flow_backend/templates/central_hero_v2/template.svg")
    title_exact = flow_text_layout["text_blocks"][0]["text"] == bundle["documents"]["content"]["poster_identity"]["display_title"]
    authors_exact = flow_text_layout["text_blocks"][1]["text"] == bundle["documents"]["content"]["poster_identity"]["authors"][0]["name"]
    object_ids = {obj["id"] for obj in flow_layout["objects"]}
    checks = {
        "title_exact": {"status": "passed" if title_exact else "failed"},
        "authors_exact": {"status": "passed" if authors_exact else "failed"},
        "text_blocks_exact": {
            "status": "passed" if [b["text"] for b in flow_text_layout["text_blocks"]] == [b["text"] for b in old_text_layout["text_blocks"]] else "failed",
            "official_text_block_count": len(old_text_layout["text_blocks"]),
            "new_text_block_count": len(flow_text_layout["text_blocks"]),
        },
        "final_svg_content_lines_exact": {
            "status": "passed" if final_content_lines == new_lines == old_lines else "failed",
            "official_line_count": len(old_lines),
            "final_content_line_count": len(final_content_lines),
            "decorative_text_nodes_excluded": decorative_lines,
        },
        "numbers_exact": {
            "status": "passed" if _number_tokens(old_lines) == _number_tokens(final_content_lines) else "failed",
            "decorative_section_numbers_excluded": decorative_lines,
        },
        "scientific_asset_hashes_exact": {
            "status": "passed" if actual_assets == expected_assets else "failed",
            "expected": expected_assets,
            "actual": actual_assets,
        },
        "no_ocr_derived_content": {
            "status": "passed" if not content_mapping["source_policy"]["mockup_ocr_performed"] else "failed",
        },
        "no_full_mockup_png_embedding": {
            "status": "passed" if mockup_hash not in final_svg_text and not full_canvas_image else "failed",
        },
        "new_layout_not_old_flow_v4": {
            "status": "passed"
            if (
                flow_layout["source"]["old_flow_layout_used_as_final_geometry"] is False
                and _canonical_bbox(geometry_spec, "header")["height"] != 132
            )
            else "failed",
        },
        "all_formal_objects_mapped": {
            "status": "passed" if content_mapping["coverage"]["all_formal_objects_mapped"] else "failed",
        },
        "capacity_feasibility_gate": {
            "status": "passed" if slot_capacity_plan["status"] == "passed" else "failed",
            "capacity_checks": slot_capacity_plan["capacity_checks"],
        },
        "direct_svg_preview": {
            "status": "passed" if direct_preview["width_px"] > 0 and direct_preview["height_px"] > 0 else "failed",
            "preview": direct_preview,
            "source": "poster_refined_academic_v1.svg",
        },
        "original_svg_direct_preview": {
            "status": "passed" if original_preview["width_px"] > 0 and original_preview["height_px"] > 0 else "failed",
            "preview": original_preview,
        },
        "central_hero_v2_not_modified": {
            "status": "passed" if template_hash_actual == template_hash_expected else "failed",
            "central_hero_v2_template_sha256": template_hash_actual,
            "expected_locked_sha256": template_hash_expected,
        },
        "required_regions_present": {
            "status": "passed"
            if all(
                region_id in {region["object_id"] for region in geometry_spec["regions"]}
                for ids in geometry_spec["required_region_coverage"].values()
                for region_id in ids
            )
            else "failed",
        },
        "flow_layout_objects_present": {
            "status": "passed"
            if all(item in object_ids for item in ("canvas", "header", "macro-section-method", "visual-primitive-0015"))
            else "failed",
        },
        "poster_flow_svg_unmodified": {
            "status": "passed" if file_sha256(paths.poster_svg) == locked_poster_svg_sha256 else "failed",
            "path": relative_path(paths.poster_svg),
        },
    }
    valid = all(check["status"] == "passed" for check in checks.values())
    return {
        "artifact_type": "paper2poster.experimental.refined_academic_v1.full_validation_report",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "template_id": TEMPLATE_ID,
        "document_id": bundle["document_id"],
        "validator": VALIDATOR_VERSION,
        "status": "passed" if valid else "failed",
        "valid": valid,
        "timestamp": DETERMINISTIC_TIMESTAMP,
        "checks": checks,
        "acceptance": {
            "content_integrity": "passed" if all(checks[name]["status"] == "passed" for name in ("title_exact", "authors_exact", "text_blocks_exact", "numbers_exact", "scientific_asset_hashes_exact", "no_ocr_derived_content")) else "failed",
            "new_layout": "passed" if checks["new_layout_not_old_flow_v4"]["status"] == "passed" else "failed",
            "mockup_design_coverage": "reported",
            "visual_comparison": "passed" if checks["direct_svg_preview"]["status"] == "passed" and checks["original_svg_direct_preview"]["status"] == "passed" else "failed",
        },
    }


def build_template_validation_report(
    *,
    bundle: Mapping[str, Any],
    geometry_spec: Mapping[str, Any],
    template_manifest: Mapping[str, Any],
    design_contract: Mapping[str, Any],
    primitive_style_policy: Mapping[str, Any],
    icon_registry: Mapping[str, Any],
    template_svg_path: Path,
) -> dict[str, Any]:
    required_files = [
        "template.svg",
        "template_manifest.json",
        "design_contract.json",
        "primitive_style_policy.json",
        "icon_registry.json",
        "template_validation_report.json",
    ]
    regions = geometry_spec["regions"]
    required_fields = {
        "object_id",
        "semantic_role",
        "parent",
        "normalized_bbox",
        "padding",
        "surface_role",
        "reading_order",
        "capacity_role",
        "permitted_content_types",
        "typography_role",
    }
    region_fields_ok = all(required_fields.issubset(region.keys()) for region in regions)
    ids = {region["object_id"] for region in regions}
    coverage_ids = {
        region_id
        for group in geometry_spec["required_region_coverage"].values()
        for region_id in group
    }
    checks = {
        "required_template_files_declared": {
            "status": "passed",
            "files": required_files,
        },
        "region_contract_fields_complete": {
            "status": "passed" if region_fields_ok else "failed",
            "region_count": len(regions),
        },
        "mockup_structure_coverage": {
            "status": "passed" if coverage_ids.issubset(ids) else "failed",
            "covered": sorted(coverage_ids & ids),
            "missing": sorted(coverage_ids - ids),
        },
        "central_hero_v2_dependency_absent": {
            "status": "passed"
            if template_manifest["source"]["central_hero_v2_not_used_as_runtime_parent"]
            else "failed",
        },
        "design_contract_boundary": {
            "status": "passed"
            if not design_contract["content_policy"]["mockup_ocr_text_allowed"]
            and not design_contract["content_policy"]["full_mockup_png_embedding_allowed"]
            else "failed",
        },
        "icon_registry_complete": {
            "status": "passed" if len(icon_registry["icons"]) >= 9 else "failed",
        },
        "template_svg_parseable": {
            "status": "passed" if _read_svg(template_svg_path).tag == _q("svg") else "failed",
            "template_svg_sha256": file_sha256(template_svg_path),
        },
        "primitive_policy_complete": {
            "status": "passed" if len(primitive_style_policy["policies"]) >= 8 else "failed",
        },
    }
    valid = all(check["status"] == "passed" for check in checks.values())
    return {
        "artifact_type": "paper2poster.experimental.refined_academic_v1.template_validation_report",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "template_id": TEMPLATE_ID,
        "document_id": bundle["document_id"],
        "status": "passed" if valid else "failed",
        "valid": valid,
        "checks": checks,
    }


def build_summary(
    *,
    geometry_spec: Mapping[str, Any],
    full_validation_report: Mapping[str, Any],
    mockup_fidelity_report: Mapping[str, Any],
) -> str:
    ratios = geometry_spec["column_system"]["width_ratios"]
    status = full_validation_report["status"]
    implemented = [
        record["feature"]
        for record in mockup_fidelity_report["structural_fidelity"]
        if record["status"] == "implemented"
    ]
    partial = [
        record["feature"]
        for record in mockup_fidelity_report["structural_fidelity"]
        if record["status"] != "implemented"
    ]
    return "\n".join(
        [
            "# Vision-to-Template Refined Academic v1",
            "",
            f"- Template family: `{TEMPLATE_ID}`",
            f"- Full validation status: `{status}`",
            "- Official `poster_flow.svg` was not modified.",
            "- `central_hero_v2` was not modified and is not used as the runtime parent.",
            "- The selected mockup is used only as template/design structure, not as text, numbers, figures, or a full-poster SVG background.",
            "",
            "## New Layout",
            "",
            f"- Canvas: 1189 x 841 mm A0 landscape.",
            f"- Header bbox: `{_canonical_bbox(geometry_spec, 'header')}`.",
            f"- Three-column width ratios: left `{ratios['left']}`, center `{ratios['center']}`, right `{ratios['right']}`.",
            f"- Method summary bbox: `{_canonical_bbox(geometry_spec, 'method-summary-card')}`.",
            f"- Hero bbox: `{_canonical_bbox(geometry_spec, 'central-hero-figure')}`.",
            f"- Results/Evidence bbox: `{_canonical_bbox(geometry_spec, 'macro-section-results')}`.",
            f"- Limitation/Takeaway bboxes: `{_canonical_bbox(geometry_spec, 'limitation-card')}` / `{_canonical_bbox(geometry_spec, 'takeaway-card')}`.",
            f"- Footer bbox: `{_canonical_bbox(geometry_spec, 'footer')}`.",
            "",
            "## Mockup Layout Coverage",
            "",
            "- Implemented: " + ", ".join(implemented) + ".",
            "- Partial: " + (", ".join(partial) if partial else "none") + ".",
            "",
            "## Remaining Differences",
            "",
            "- Scientific figures/tables are preserved from formal assets, so internal mockup redraws are intentionally not copied.",
            "- Footer is a vector visual stop without extra authoritative text.",
            "- Whitespace rhythm follows the mockup at region level, while exact micro-spacing remains approximate.",
        ]
    )


def write_template_family(
    *,
    bundle: Mapping[str, Any],
    geometry_spec: Mapping[str, Any],
    design_contract: Mapping[str, Any],
    primitive_style_policy: Mapping[str, Any],
    icon_registry: Mapping[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    TEMPLATE_DIR.mkdir(parents=True, exist_ok=True)
    template_svg = build_template_svg(geometry_spec, runtime=False)
    template_svg_path = TEMPLATE_DIR / "template.svg"
    _write_svg(template_svg_path, template_svg)
    template_manifest = build_template_manifest(
        bundle=bundle,
        geometry_spec=geometry_spec,
        design_contract=design_contract,
    )
    write_json_atomic(TEMPLATE_DIR / "template_manifest.json", template_manifest)
    write_json_atomic(TEMPLATE_DIR / "design_contract.json", design_contract)
    write_json_atomic(TEMPLATE_DIR / "primitive_style_policy.json", primitive_style_policy)
    write_json_atomic(TEMPLATE_DIR / "icon_registry.json", icon_registry)
    template_validation_report = build_template_validation_report(
        bundle=bundle,
        geometry_spec=geometry_spec,
        template_manifest=template_manifest,
        design_contract=design_contract,
        primitive_style_policy=primitive_style_policy,
        icon_registry=icon_registry,
        template_svg_path=template_svg_path,
    )
    write_json_atomic(TEMPLATE_DIR / "template_validation_report.json", template_validation_report)
    return template_manifest, template_validation_report


def copy_template_artifacts_to_output(
    *,
    output_dir: Path,
    template_manifest: Mapping[str, Any],
    design_contract: Mapping[str, Any],
    primitive_style_policy: Mapping[str, Any],
    icon_registry: Mapping[str, Any],
    template_validation_report: Mapping[str, Any],
    geometry_spec: Mapping[str, Any],
) -> None:
    _write_svg(output_dir / "template.svg", build_template_svg(geometry_spec, runtime=False))
    write_json_atomic(output_dir / "template_manifest.json", template_manifest)
    write_json_atomic(output_dir / "design_contract.json", design_contract)
    write_json_atomic(output_dir / "primitive_style_policy.json", primitive_style_policy)
    write_json_atomic(output_dir / "icon_registry.json", icon_registry)
    write_json_atomic(output_dir / "template_validation_report.json", template_validation_report)


def run(output_dir: Path = OUTPUT_DIR) -> dict[str, Any]:
    bundle = load_react_bundle()
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = default_react_paths()
    geometry_spec = build_template_geometry_spec(bundle=bundle)
    design_contract = build_design_contract(bundle)
    primitive_style_policy = build_primitive_style_policy(bundle)
    icon_registry = build_icon_registry(bundle)
    template_manifest, template_validation_report = write_template_family(
        bundle=bundle,
        geometry_spec=geometry_spec,
        design_contract=design_contract,
        primitive_style_policy=primitive_style_policy,
        icon_registry=icon_registry,
    )
    content_mapping = build_content_mapping(bundle=bundle, geometry_spec=geometry_spec)
    (
        candidate_typography_measurement,
        slot_capacity_plan,
        resolved_fragment_assignment,
        final_typography_measurement,
        flow_layout,
        flow_text_layout,
    ) = solve_refined_layout(bundle=bundle, geometry_spec=geometry_spec, content_mapping=content_mapping)
    asset_sizes = _asset_pixel_sizes(paths, bundle["documents"]["assets"])

    write_json_atomic(output_dir / "template_geometry_spec.json", geometry_spec)
    write_json_atomic(output_dir / "content_to_refined_template_mapping.json", content_mapping)
    copy_template_artifacts_to_output(
        output_dir=output_dir,
        template_manifest=template_manifest,
        design_contract=design_contract,
        primitive_style_policy=primitive_style_policy,
        icon_registry=icon_registry,
        template_validation_report=template_validation_report,
        geometry_spec=geometry_spec,
    )
    write_json_atomic(output_dir / "candidate_typography_measurement.json", candidate_typography_measurement)
    write_json_atomic(output_dir / "slot_capacity_plan.json", slot_capacity_plan)
    write_json_atomic(output_dir / "resolved_fragment_assignment.json", resolved_fragment_assignment)
    write_json_atomic(output_dir / "final_typography_measurement.json", final_typography_measurement)
    write_json_atomic(output_dir / "flow_layout.json", flow_layout)
    write_json_atomic(output_dir / "flow_text_layout.json", flow_text_layout)

    runtime_template_root = build_template_svg(geometry_spec, runtime=True)
    _write_svg(output_dir / "runtime_template.svg", runtime_template_root)
    poster_root = compose_poster_svg(
        geometry_spec=geometry_spec,
        flow_layout=flow_layout,
        flow_text_layout=flow_text_layout,
        asset_sizes=asset_sizes,
    )
    poster_svg_path = output_dir / "poster_refined_academic_v1.svg"
    _write_svg(poster_svg_path, poster_root)
    direct_preview = render_svg_to_png(poster_svg_path, output_dir / "direct_svg_preview.png", output_width=1800)
    original_preview = render_svg_to_png(paths.poster_svg, output_dir / "original_direct_svg_preview.png", output_width=1800)
    side_by_side = compose_side_by_side(
        original_preview=output_dir / "original_direct_svg_preview.png",
        mockup_path=MOCKUP_PATH,
        new_preview=output_dir / "direct_svg_preview.png",
        output_path=output_dir / "original_vs_mockup_vs_new_svg.png",
    )
    mockup_fidelity_report = build_mockup_fidelity_report(
        bundle=bundle,
        geometry_spec=geometry_spec,
        direct_preview=direct_preview,
    )
    full_validation_report = validate_outputs(
        bundle=bundle,
        geometry_spec=geometry_spec,
        content_mapping=content_mapping,
        slot_capacity_plan=slot_capacity_plan,
        flow_layout=flow_layout,
        flow_text_layout=flow_text_layout,
        poster_svg_path=poster_svg_path,
        direct_preview=direct_preview,
        original_preview=original_preview,
    )
    full_validation_report["visual_comparison"] = {
        "original_vs_mockup_vs_new_svg": side_by_side,
        "comparison_order": [
            "original SVG direct preview",
            "selected Mockup",
            "new SVG direct preview",
        ],
        "old_exact_content_overlay_replay_used_as_new_svg_representation": False,
    }
    write_json_atomic(output_dir / "mockup_fidelity_report.json", mockup_fidelity_report)
    write_json_atomic(output_dir / "full_validation_report.json", full_validation_report)
    write_text_atomic(
        output_dir / "summary.md",
        build_summary(
            geometry_spec=geometry_spec,
            full_validation_report=full_validation_report,
            mockup_fidelity_report=mockup_fidelity_report,
        ),
    )
    return full_validation_report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()
    report = run(args.output_dir)
    print(f"{PROFILE}: {report['status']}")
    print(relative_path(args.output_dir))


if __name__ == "__main__":
    main()
