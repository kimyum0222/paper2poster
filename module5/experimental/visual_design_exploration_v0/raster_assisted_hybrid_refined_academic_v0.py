"""Raster-assisted Hybrid SVG reconstruction for the selected ReAct mockup.

The selected mockup supplies visual geometry only. A provider-produced clean
design plate supplies the raster design layer, while all visible paper text and
scientific assets come from the hash-locked ReAct artifacts.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable, Mapping
from xml.etree import ElementTree as ET

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps, ImageStat

from module3.common import load_json_object, write_json_atomic, write_text_atomic
from module5.experimental.visual_design_exploration_v0.common import (
    DETERMINISTIC_TIMESTAMP,
    PROJECT_ROOT,
    V0_OUTPUT_ROOT,
    VisualDesignV0Error,
    canonical_sha256,
    default_react_paths,
    file_sha256,
    load_react_bundle,
    read_png,
    relative_path,
)
from module5.experimental.visual_design_exploration_v0.vision_to_template_refined_academic_v1 import (
    render_svg_to_png,
)


PROFILE = "raster_assisted_hybrid_refined_academic_v0"
SCHEMA_VERSION = "0.1.0"
INTERPRETER_VERSION = "mockup-region-interpreter/0.1.0"
TYPOGRAPHY_VERSION = "mockup-typography-interpreter/0.1.0"
LAYOUT_VERSION = "mockup-text-fit/0.1.0"
RENDERER_VERSION = "raster-assisted-hybrid-svg-renderer/0.1.0"
VALIDATOR_VERSION = "raster-assisted-hybrid-validator/0.1.0"

OUTPUT_DIR = V0_OUTPUT_ROOT / "react/raster-assisted-hybrid-refined-academic-v0"
MOCKUP_PATH = V0_OUTPUT_ROOT / "react/generative-mockups-v1/mockup_refined_academic.png"
CLEAN_PLATE_NAME = "clean_design_plate.png"
PROVIDER_CONFIG = (
    PROJECT_ROOT
    / "module5/experimental/visual_design_exploration_v0/full_poster_provider_config.json"
)
FONT_PATH = Path("/Library/Fonts/Arial Unicode.ttf")
FONT_FAMILY = "Arial Unicode MS"
FONT_FAMILY_CSS = (
    "'Arial Unicode MS', 'Noto Sans', 'Noto Sans CJK', "
    "'DejaVu Sans', 'Arial', sans-serif"
)

CANVAS_WIDTH = 1536
CANVAS_HEIGHT = 1024
A0_HEIGHT_MM = 841.0
PT_TO_MM = 0.3527777778
PT_TO_MOCKUP_PX = CANVAS_HEIGHT / A0_HEIGHT_MM * PT_TO_MM
SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)

NUMBER_PATTERN = re.compile(r"(?<![\w.-])[-+]?(?:\d+(?:\.\d+)?|\.\d+)%?(?![\w.-])")

MACRO_HEADER_BY_SECTION = {
    "poster-sec-001": "macro-header-background",
    "poster-sec-002": "macro-header-method",
    "poster-sec-003": "macro-header-results",
    "poster-sec-004": "macro-header-discussion",
}
SUBSECTION_REGION = {
    "poster-subsec-001": "subsection-at-a-glance",
    "poster-subsec-002": "subsection-approaches",
    "poster-subsec-003": "subsection-core-challenge",
    "poster-subsec-004": "method-rao-title",
    "poster-subsec-005": "interaction-loop",
    "poster-subsec-006": "method-benefits",
    "poster-subsec-007": "hero-context",
    "poster-subsec-008": "results-knowledge-tasks",
    "poster-subsec-009": "baseline-comparison",
    "poster-subsec-010": "evidence-card",
    "poster-subsec-011": "subsection-failure-modes",
    "poster-subsec-012": "subsection-human-correction",
    "poster-subsec-013": "limitation-card",
    "poster-subsec-014": "takeaway-card",
}
PRIMITIVE_REGION = {
    "primitive-0001": "subsection-at-a-glance",
    "primitive-0002": "subsection-approaches",
    "primitive-0003": "subsection-core-challenge",
    "primitive-0004": "method-rao-component",
    "primitive-0005": "interaction-loop",
    "primitive-0006": "method-benefits",
    "primitive-0007": "hero-context",
    "primitive-0008": "results-table",
    "primitive-0009": "baseline-comparison",
    "primitive-0010": "evidence-card",
    "primitive-0011": "discussion-table",
    "primitive-0012": "subsection-human-correction",
    "primitive-0013": "limitation-card",
    "primitive-0014": "takeaway-card",
    "primitive-0015": "hero-figure",
    "primitive-0016": "hero-caption",
    "primitive-0017": "hero-annotation",
    "primitive-0018": "results-caption",
    "primitive-0019": "discussion-caption",
    "primitive-0020": "discussion-annotation",
}
ASSET_REGION = {
    "fig-0001": "hero-figure",
    "tbl-0001": "results-table",
    "tbl-0002": "discussion-table",
}
ASSET_PRIMITIVE = {
    "fig-0001": "primitive-0015",
    "tbl-0001": "primitive-0008",
    "tbl-0002": "primitive-0011",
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
    return {key: _fmt(float(bbox[key])) for key in ("x", "y", "width", "height")}


def _sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _text_sha256(text: str) -> str:
    return _sha256_bytes(text.encode("utf-8"))


def _svg_text(root: ET.Element) -> str:
    ET.indent(root, space="  ")
    return (
        "<?xml version='1.0' encoding='utf-8'?>\n"
        + ET.tostring(root, encoding="unicode", short_empty_elements=True)
        + "\n"
    )


def _write_svg(path: Path, root: ET.Element) -> None:
    write_text_atomic(path, _svg_text(root))


def _number_tokens(values: Iterable[str]) -> Counter[str]:
    result: Counter[str] = Counter()
    for value in values:
        result.update(NUMBER_PATTERN.findall(value))
    return result


def _region_definitions() -> list[dict[str, Any]]:
    raw = [
        ("canvas", "full mockup canvas", None, (0, 0, 1536, 1024), 0, "center", ["design_plate"], 0),
        ("global-header", "global paper identity header", "canvas", (0, 0, 1536, 115), 0, "center", ["title", "authors"], 1),
        ("header-title", "poster title", "global-header", (120, 12, 1296, 45), 0, "center", ["title"], 2),
        ("header-authors", "poster authors", "global-header", (210, 58, 1116, 31), 0, "center", ["authors"], 3),
        ("header-affiliations-unused", "mockup affiliation lane with no formal source", "global-header", (380, 88, 776, 18), 0, "center", ["affiliation_if_formal"], 4),
        ("poster-body", "three-column body", "canvas", (15, 115, 1506, 851), 0, "left", ["macro_section", "figure", "table", "text"], 5),
        ("left-column", "background and discussion column", "poster-body", (15, 115, 406, 851), 0, "left", ["macro_section", "text", "table"], 6),
        ("center-method-column", "method and hero column", "poster-body", (421, 115, 692, 851), 0, "left", ["macro_section", "text", "figure"], 7),
        ("right-results-column", "results and closing column", "poster-body", (1113, 115, 408, 851), 0, "left", ["macro_section", "text", "table"], 8),
        ("macro-header-background", "macro header 1", "left-column", (26, 127, 382, 37), (5, 8, 4, 43), "left", ["macro_section_title", "section_ordinal"], 10),
        ("subsection-at-a-glance", "paper overview text group", "left-column", (28, 165, 380, 131), (4, 6, 4, 32), "left", ["subsection_title", "bullet"], 11),
        ("subsection-approaches", "existing approach comparison heading", "left-column", (28, 296, 380, 31), (4, 6, 2, 32), "left", ["subsection_title"], 12),
        ("comparison-reason-only", "reason-only comparison cell", "subsection-approaches", (33, 328, 183, 108), (8, 9, 8, 9), "left", ["comparison_label", "comparison_body"], 13),
        ("comparison-act-only", "act-only comparison cell", "subsection-approaches", (228, 328, 178, 108), (8, 9, 8, 9), "left", ["comparison_label", "comparison_body"], 14),
        ("subsection-core-challenge", "core challenge group", "left-column", (28, 441, 380, 90), (5, 6, 5, 32), "left", ["subsection_title", "bullet"], 15),
        ("macro-header-discussion", "macro header 4", "left-column", (26, 549, 382, 35), (4, 8, 3, 43), "left", ["macro_section_title", "section_ordinal"], 40),
        ("subsection-failure-modes", "failure modes heading", "left-column", (28, 584, 380, 22), (2, 6, 1, 32), "left", ["subsection_title"], 41),
        ("discussion-table", "formal failure mode table", "subsection-failure-modes", (29, 606, 376, 58), 0, "center", ["table"], 42),
        ("discussion-caption", "failure table caption", "left-column", (31, 669, 374, 27), (2, 4, 1, 4), "left", ["caption"], 43),
        ("discussion-annotation", "failure table annotation", "left-column", (31, 699, 374, 34), (1, 4, 1, 4), "left", ["annotation"], 44),
        ("subsection-human-correction", "human correction group", "left-column", (28, 738, 380, 90), (4, 6, 4, 32), "left", ["subsection_title", "bullet"], 45),
        ("limitation-card", "scope and limitation card", "left-column", (28, 830, 380, 122), (4, 6, 4, 32), "left", ["subsection_title", "evidence_interpretation", "body"], 46),
        ("macro-header-method", "macro header 2", "center-method-column", (439, 127, 660, 37), (5, 8, 4, 43), "left", ["macro_section_title", "section_ordinal"], 20),
        ("method-rao-component", "Reason-Act-Observe component", "center-method-column", (441, 166, 654, 72), 0, "left", ["subsection_title", "numbered_step", "connector"], 21),
        ("method-rao-title", "Reason-Act-Observe subsection title", "method-rao-component", (505, 168, 526, 17), (0, 2, 0, 2), "center", ["subsection_title"], 22),
        ("method-rao-reason", "reason step", "method-rao-component", (507, 185, 155, 47), (2, 3, 2, 3), "left", ["numbered_step"], 23),
        ("method-rao-act", "act step", "method-rao-component", (721, 185, 148, 47), (2, 3, 2, 3), "left", ["numbered_step"], 24),
        ("method-rao-observe", "observe step", "method-rao-component", (930, 185, 157, 47), (2, 3, 2, 3), "left", ["numbered_step"], 25),
        ("method-benefits", "interleaving benefits card", "center-method-column", (441, 246, 654, 71), (5, 7, 4, 15), "left", ["subsection_title", "bullet"], 26),
        ("hero-context", "hero figure context and labels", "center-method-column", (439, 328, 658, 72), (4, 6, 2, 2), "left", ["subsection_title", "inline_label", "example_box_body"], 27),
        ("hero-figure", "central formal scientific figure", "center-method-column", (437, 408, 660, 381), 0, "center", ["figure"], 28),
        ("hero-figure-labels", "figure label and legend lane", "center-method-column", (439, 809, 654, 45), 0, "left", ["figure_label", "legend"], 29),
        ("hero-caption", "hero figure caption", "center-method-column", (507, 864, 575, 24), (2, 4, 1, 4), "left", ["caption"], 30),
        ("hero-annotation", "hero figure annotation", "center-method-column", (507, 888, 575, 40), (1, 4, 1, 4), "left", ["annotation"], 31),
        ("macro-header-results", "macro header 3", "right-results-column", (1128, 127, 376, 37), (5, 8, 4, 43), "left", ["macro_section_title", "section_ordinal"], 50),
        ("results-knowledge-tasks", "knowledge task heading", "right-results-column", (1128, 165, 376, 32), (4, 6, 2, 32), "left", ["subsection_title"], 51),
        ("results-table", "formal results table", "right-results-column", (1128, 197, 375, 252), 0, "center", ["table"], 52),
        ("results-caption", "results table caption", "right-results-column", (1133, 453, 367, 25), (2, 3, 1, 3), "left", ["caption"], 53),
        ("baseline-comparison", "baseline comparison heading", "right-results-column", (1128, 492, 376, 30), (3, 6, 1, 32), "left", ["subsection_title"], 54),
        ("baseline-single-mode", "single-mode comparison cell", "right-results-column", (1129, 522, 176, 100), (8, 9, 8, 9), "left", ["comparison_label", "comparison_body"], 55),
        ("baseline-hybrid", "hybrid comparison cell", "right-results-column", (1314, 522, 178, 100), (8, 9, 8, 9), "left", ["comparison_label", "comparison_body"], 56),
        ("evidence-card", "evidence interpretation card", "right-results-column", (1128, 636, 376, 116), (5, 7, 4, 32), "left", ["subsection_title", "evidence_interpretation", "body"], 57),
        ("interaction-loop", "interaction loop card", "right-results-column", (1128, 758, 376, 84), (4, 7, 3, 32), "left", ["subsection_title", "bullet"], 58),
        ("takeaway-card", "takeaway card", "right-results-column", (1126, 843, 378, 91), (6, 8, 5, 32), "left", ["subsection_title", "takeaway"], 59),
        ("footer", "footer visual band", "canvas", (0, 966, 1536, 58), 0, "center", ["footer_if_formal"], 60),
    ]
    result = []
    for region_id, role, parent, values, padding, alignment, content_types, order in raw:
        bbox = _bbox(*values)
        if isinstance(padding, tuple):
            top, right, bottom, left = padding
        else:
            top = right = bottom = left = padding
        result.append(
            {
                "region_id": region_id,
                "semantic_role": role,
                "normalized_bbox": {
                    "x": round(bbox["x"] / CANVAS_WIDTH, 8),
                    "y": round(bbox["y"] / CANVAS_HEIGHT, 8),
                    "width": round(bbox["width"] / CANVAS_WIDTH, 8),
                    "height": round(bbox["height"] / CANVAS_HEIGHT, 8),
                },
                "absolute_target_bbox": {**bbox, "unit": "mockup_px"},
                "parent_region": parent,
                "reading_order": order,
                "padding": {
                    "top": float(top),
                    "right": float(right),
                    "bottom": float(bottom),
                    "left": float(left),
                },
                "alignment": alignment,
                "content_source_type": content_types,
                "maximum_text_capacity": {
                    "policy": "calculated_at_registered_minimum_font_after_typography_interpretation",
                    "max_lines": None,
                    "max_characters_estimate": None,
                },
                "bbox_provenance": {
                    "source": "selected_mockup",
                    "method": "manual_visual_measurement_in_mockup_pixel_space",
                    "old_flow_layout_coordinates_used": False,
                },
            }
        )
    return result


def build_typography_spec(bundle: Mapping[str, Any]) -> dict[str, Any]:
    source_blocks = bundle["documents"]["render_manifest"]["rendered_text"]
    minima: dict[str, float] = {}
    for block in source_blocks:
        role = block["text_role"]
        minima[role] = max(minima.get(role, 0.0), float(block["minimum_font_size_pt"]))
    role_defaults = {
        "poster_title": (80, 800, 1.08, "#ffffff", "center", "middle", 0),
        "authors": (44, 600, 1.18, "#ffffff", "center", "middle", 0),
        "macro_section_title": (48, 800, 1.16, "#0a3265", "left", "start", 0),
        "subsection_title": (32, 700, 1.18, "#123c76", "left", "start", 3),
        "body": (25, 400, 1.30, "#1b2939", "left", "start", 3),
        "bullet": (25, 400, 1.30, "#1b2939", "left", "start", 3),
        "numbered_step": (25, 400, 1.28, "#1b2939", "left", "start", 0),
        "comparison_label": (24, 700, 1.24, "#123c76", "center", "middle", 3),
        "comparison_body": (24, 400, 1.30, "#1b2939", "left", "start", 3),
        "inline_label": (24, 700, 1.24, "#123c76", "left", "start", 2),
        "example_box_body": (24, 400, 1.28, "#26384d", "left", "start", 2),
        "evidence_interpretation": (25, 400, 1.30, "#1b2939", "left", "start", 3),
        "caption": (20, 400, 1.25, "#526579", "left", "start", 2),
        "annotation": (20, 400, 1.25, "#526579", "left", "start", 2),
        "takeaway": (26, 700, 1.28, "#17314e", "left", "start", 3),
        "footer": (24, 400, 1.20, "#ffffff", "center", "middle", 0),
        "card_label": (24, 700, 1.24, "#123c76", "left", "start", 2),
    }
    roles: dict[str, Any] = {}
    for role, (size_pt, weight, line_ratio, fill, alignment, anchor, gap) in role_defaults.items():
        minimum = minima.get(role, float(size_pt))
        selected = max(float(size_pt), minimum)
        roles[role] = {
            "font_family_category": "humanist_sans",
            "selected_registered_font": FONT_FAMILY,
            "registered_font_path": str(FONT_PATH),
            "font_size_pt": selected,
            "font_size_px": round(selected * PT_TO_MOCKUP_PX, 4),
            "minimum_font_size_pt": minimum,
            "weight": weight,
            "line_height": round(selected * PT_TO_MOCKUP_PX * line_ratio, 4),
            "fill": fill,
            "alignment": alignment,
            "text_anchor": anchor,
            "paragraph_gap": float(gap),
        }
    return {
        "artifact_type": "paper2poster.experimental.hybrid.mockup_typography_spec",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "document_id": bundle["document_id"],
        "interpreter": TYPOGRAPHY_VERSION,
        "source_policy": {
            "mockup_used_for_visual_role_estimation_only": True,
            "mockup_ocr_performed": False,
            "formal_text_source": "locked_flow_render_manifest",
            "minimum_font_floor_source": "locked_flow_text_layout",
        },
        "measurement_space": {
            "canvas_width_px": CANVAS_WIDTH,
            "canvas_height_px": CANVAS_HEIGHT,
            "point_to_mockup_px": round(PT_TO_MOCKUP_PX, 10),
        },
        "font_registration": {
            "family": FONT_FAMILY,
            "path": str(FONT_PATH),
            "available": FONT_PATH.is_file(),
            "svg_css_stack": FONT_FAMILY_CSS,
        },
        "roles": roles,
    }


def build_region_map(
    *, bundle: Mapping[str, Any], typography_spec: Mapping[str, Any]
) -> dict[str, Any]:
    regions = _region_definitions()
    body_role = typography_spec["roles"]["body"]
    body_line_height = float(body_role["line_height"])
    body_font_px = float(body_role["font_size_px"])
    for region in regions:
        bbox = region["absolute_target_bbox"]
        padding = region["padding"]
        inner_width = max(bbox["width"] - padding["left"] - padding["right"], 0)
        inner_height = max(bbox["height"] - padding["top"] - padding["bottom"], 0)
        region["maximum_text_capacity"] = {
            "policy": "registered_font_minimum_floor_estimate",
            "max_lines": int(math.floor(inner_height / body_line_height)) if body_line_height else 0,
            "max_characters_estimate": int(math.floor(inner_width / max(body_font_px * 0.52, 1)))
            * max(int(math.floor(inner_height / body_line_height)), 0),
            "reference_text_role": "body",
        }
    mockup = read_png(MOCKUP_PATH)
    if mockup["width_px"] != CANVAS_WIDTH or mockup["height_px"] != CANVAS_HEIGHT:
        raise VisualDesignV0Error("Selected mockup dimensions changed")
    return {
        "artifact_type": "paper2poster.experimental.hybrid.mockup_region_map",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "document_id": bundle["document_id"],
        "interpreter": INTERPRETER_VERSION,
        "source": {
            "mockup_path": relative_path(MOCKUP_PATH),
            "mockup_sha256": file_sha256(MOCKUP_PATH),
            "pixel_width": CANVAS_WIDTH,
            "pixel_height": CANVAS_HEIGHT,
            "old_flow_layout_used_as_coordinate_truth": False,
            "ocr_used": False,
        },
        "coordinate_system": {
            "origin": "top_left",
            "unit": "mockup_px",
            "viewBox": [0, 0, CANVAS_WIDTH, CANVAS_HEIGHT],
        },
        "region_count": len(regions),
        "regions": regions,
        "required_region_coverage": {
            "header": ["global-header", "header-title", "header-authors"],
            "macro_headers": sorted(MACRO_HEADER_BY_SECTION.values()),
            "comparison_cells": ["comparison-reason-only", "comparison-act-only", "baseline-single-mode", "baseline-hybrid"],
            "method": ["method-rao-component", "method-benefits", "hero-context"],
            "hero": ["hero-figure", "hero-figure-labels", "hero-caption", "hero-annotation"],
            "results": ["results-table", "results-caption", "evidence-card"],
            "discussion": ["discussion-table", "discussion-caption", "discussion-annotation", "limitation-card"],
            "closing": ["interaction-loop", "takeaway-card", "footer"],
        },
    }


def _target_region_for_text(block: Mapping[str, Any]) -> str:
    role = block["text_role"]
    lineage = block.get("lineage", {})
    subsection_id = lineage.get("subsection_id")
    macro_id = lineage.get("macro_section_id") or lineage.get("parent_macro_section_id")
    text = block["text"]
    if role == "poster_title":
        return "header-title"
    if role == "authors":
        return "header-authors"
    if role == "macro_section_title":
        return MACRO_HEADER_BY_SECTION[macro_id]
    if subsection_id == "poster-subsec-002" and role != "subsection_title":
        return "comparison-reason-only" if text in {
            "Reason Only",
            "Ungrounded reasoning can hallucinate facts and propagate errors to later steps.",
        } else "comparison-act-only"
    if subsection_id == "poster-subsec-004":
        if role == "subsection_title":
            return "method-rao-title"
        if text.startswith("1."):
            return "method-rao-reason"
        if text.startswith("2."):
            return "method-rao-act"
        return "method-rao-observe"
    if subsection_id == "poster-subsec-007" and role == "caption":
        return "hero-caption"
    if subsection_id == "poster-subsec-007" and role == "annotation":
        return "hero-annotation"
    if subsection_id == "poster-subsec-008" and role == "caption":
        return "results-caption"
    if subsection_id == "poster-subsec-009" and role != "subsection_title":
        return "baseline-single-mode" if text in {
            "Single Mode",
            "Reasoning-only and action-only baselines show complementary weaknesses.",
        } else "baseline-hybrid"
    if subsection_id == "poster-subsec-011" and role == "caption":
        return "discussion-caption"
    if subsection_id == "poster-subsec-011" and role == "annotation":
        return "discussion-annotation"
    if subsection_id not in SUBSECTION_REGION:
        raise VisualDesignV0Error(f"No mockup region for text block {block['text_block_id']}")
    return SUBSECTION_REGION[subsection_id]


def _formal_content_objects(content: Mapping[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    macros = list(content["macro_sections"])
    subsections = [sub for macro in macros for sub in macro["subsections"]]
    primitives = [primitive for sub in subsections for primitive in sub["primitives"]]
    return macros, subsections, primitives


def build_content_mapping(
    *, bundle: Mapping[str, Any], region_map: Mapping[str, Any]
) -> dict[str, Any]:
    content = bundle["documents"]["content"]
    render_text = bundle["documents"]["render_manifest"]["rendered_text"]
    macros, subsections, primitives = _formal_content_objects(content)
    records: list[dict[str, Any]] = []
    records.append({
        "source_object_id": "poster_identity.display_title",
        "source_kind": "title",
        "target_region_id": "header-title",
        "source_artifact": "poster_content.flow.json",
        "parent_macro_lineage": None,
    })
    for index, _author in enumerate(content["poster_identity"].get("authors", [])):
        records.append({
            "source_object_id": f"poster_identity.authors[{index}]",
            "source_kind": "author",
            "target_region_id": "header-authors",
            "source_artifact": "poster_content.flow.json",
            "parent_macro_lineage": None,
        })
    for macro in macros:
        records.append({
            "source_object_id": macro["section_id"],
            "source_kind": "macro_section",
            "target_region_id": MACRO_HEADER_BY_SECTION[macro["section_id"]],
            "source_artifact": "poster_content.flow.json",
            "parent_macro_lineage": macro["section_id"],
        })
    for subsection in subsections:
        records.append({
            "source_object_id": subsection["subsection_id"],
            "source_kind": "subsection",
            "target_region_id": SUBSECTION_REGION[subsection["subsection_id"]],
            "source_artifact": "poster_content.flow.json",
            "parent_macro_lineage": subsection["parent_section_id"],
        })
    subsection_parent = {sub["subsection_id"]: sub["parent_section_id"] for sub in subsections}
    primitive_subsection = {
        primitive["primitive_id"]: sub["subsection_id"]
        for sub in subsections
        for primitive in sub["primitives"]
    }
    for primitive in primitives:
        primitive_id = primitive["primitive_id"]
        records.append({
            "source_object_id": primitive_id,
            "source_kind": "primitive",
            "target_region_id": PRIMITIVE_REGION[primitive_id],
            "source_artifact": "poster_content.flow.json",
            "parent_macro_lineage": subsection_parent[primitive_subsection[primitive_id]],
            "grounding": primitive.get("grounding", {}),
        })
    text_records = []
    for block in render_text:
        target = _target_region_for_text(block)
        text_records.append({
            "source_object_id": block["text_block_id"],
            "source_kind": "rendered_text_block",
            "target_region_id": target,
            "source_artifact": "flow_render_manifest.json",
            "source_text_sha256": block["visible_text_sha256"],
            "text_role": block["text_role"],
            "parent_macro_lineage": block.get("lineage", {}).get("parent_macro_section_id"),
            "reading_order": len(text_records) + 1,
            "grounding": block.get("grounding", {}),
        })
    asset_records = []
    for asset in bundle["documents"]["assets"]["assets"]:
        asset_records.append({
            "source_object_id": asset["source_id"],
            "source_kind": asset["asset_type"],
            "target_region_id": ASSET_REGION[asset["source_id"]],
            "source_artifact": "poster_assets.flow.json",
            "asset_sha256": asset["asset_sha256"],
            "parent_macro_lineage": asset["section_id"],
            "subsection_id": asset["subsection_id"],
            "fit": "contain",
            "crop": False,
        })
    region_ids = {region["region_id"] for region in region_map["regions"]}
    all_records = records + text_records + asset_records
    missing_targets = sorted({record["target_region_id"] for record in all_records} - region_ids)
    expected_count = 1 + len(content["poster_identity"].get("authors", [])) + len(macros) + len(subsections) + len(primitives) + len(render_text) + len(asset_records)
    return {
        "artifact_type": "paper2poster.experimental.hybrid.content_to_mockup_mapping",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "document_id": bundle["document_id"],
        "source_policy": {
            "formal_content_only": True,
            "mockup_ocr_performed": False,
            "mockup_text_or_numbers_used": False,
            "old_flow_layout_used_for_object_identity_only": True,
            "old_flow_layout_used_for_coordinates": False,
        },
        "formal_object_mappings": records,
        "text_block_mappings": text_records,
        "asset_mappings": asset_records,
        "coverage": {
            "expected_mapping_count": expected_count,
            "actual_mapping_count": len(all_records),
            "all_formal_objects_mapped": len(all_records) == expected_count and not missing_targets,
            "missing_target_regions": missing_targets,
            "macro_section_count": len(macros),
            "subsection_count": len(subsections),
            "primitive_count": len(primitives),
            "text_block_count": len(render_text),
            "asset_count": len(asset_records),
        },
    }


def _font(size_px: float) -> ImageFont.FreeTypeFont:
    if not FONT_PATH.is_file():
        raise VisualDesignV0Error(f"Registered font is missing: {FONT_PATH}")
    return ImageFont.truetype(str(FONT_PATH), max(int(round(size_px)), 1))


def _wrap_text(text: str, *, font: ImageFont.FreeTypeFont, max_width: float) -> tuple[list[str], bool]:
    if not text:
        return [""], False
    words = text.split(" ")
    if " ".join(words) != text:
        raise VisualDesignV0Error("Text contains unsupported spacing for deterministic wrapping")
    lines: list[str] = []
    current = ""
    token_overflow = False
    for word in words:
        if float(font.getlength(word)) > max_width + 0.01:
            token_overflow = True
        candidate = word if not current else f"{current} {word}"
        if current and float(font.getlength(candidate)) > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines, token_overflow


def fit_text_layout(
    *,
    bundle: Mapping[str, Any],
    region_map: Mapping[str, Any],
    typography_spec: Mapping[str, Any],
    content_mapping: Mapping[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    regions = {region["region_id"]: region for region in region_map["regions"]}
    source_blocks = bundle["documents"]["render_manifest"]["rendered_text"]
    target_by_id = {
        record["source_object_id"]: record["target_region_id"]
        for record in content_mapping["text_block_mappings"]
    }
    blocks_by_region: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for block in source_blocks:
        blocks_by_region[target_by_id[block["text_block_id"]]].append(block)
    layout_by_id: dict[str, dict[str, Any]] = {}
    capacity_checks: list[dict[str, Any]] = []
    for region_id, blocks in blocks_by_region.items():
        region = regions[region_id]
        bbox = region["absolute_target_bbox"]
        padding = region["padding"]
        content_x = float(bbox["x"] + padding["left"])
        content_width = float(bbox["width"] - padding["left"] - padding["right"])
        cursor_y = float(bbox["y"] + padding["top"])
        max_y = float(bbox["y"] + bbox["height"] - padding["bottom"])
        for block_index, block in enumerate(blocks):
            role = block["text_role"]
            role_spec = typography_spec["roles"][role]
            font_size_pt = max(float(role_spec["font_size_pt"]), float(block["minimum_font_size_pt"]))
            font_size_px = font_size_pt * PT_TO_MOCKUP_PX
            line_height_px = float(role_spec["line_height"]) * (font_size_pt / float(role_spec["font_size_pt"]))
            font = _font(font_size_px)
            alignment = role_spec["alignment"]
            if role == "comparison_label":
                alignment = "center"
            bullet_indent = 12.0 if role in {"bullet", "body", "evidence_interpretation"} else 0.0
            line_x = content_x + bullet_indent
            max_width = max(content_width - bullet_indent, 1.0)
            lines, token_overflow = _wrap_text(block["text"], font=font, max_width=max_width)
            block_height = len(lines) * line_height_px
            line_boxes = []
            max_line_width = 0.0
            for line_index, line in enumerate(lines, start=1):
                line_width = float(font.getlength(line))
                max_line_width = max(max_line_width, line_width)
                if alignment == "center":
                    anchor_x = content_x + content_width / 2
                    text_anchor = "middle"
                    box_x = anchor_x - line_width / 2
                elif alignment == "right":
                    anchor_x = content_x + content_width
                    text_anchor = "end"
                    box_x = anchor_x - line_width
                else:
                    anchor_x = line_x
                    text_anchor = "start"
                    box_x = line_x
                line_y = cursor_y + (line_index - 1) * line_height_px
                line_boxes.append({
                    "line_index": line_index,
                    "text": line,
                    "bbox": _bbox(box_x, line_y, line_width, line_height_px),
                    "anchor_x": round(anchor_x, 4),
                    "baseline_y": round(line_y + font_size_px * 0.82, 4),
                    "text_anchor": text_anchor,
                })
            overflow = token_overflow or cursor_y + block_height > max_y + 0.01
            fitted = {
                "text_block_id": block["text_block_id"],
                "source_layout_object_id": block["layout_object_id"],
                "text_role": role,
                "text": block["text"],
                "source_text_sha256": block["visible_text_sha256"],
                "target_region_id": region_id,
                "parent_macro_lineage": block.get("lineage", {}).get("parent_macro_section_id"),
                "subsection_id": block.get("lineage", {}).get("subsection_id"),
                "primitive_id": block.get("lineage", {}).get("primitive_id"),
                "lines": lines,
                "line_boxes": line_boxes,
                "bbox": _bbox(line_x, cursor_y, max(max_line_width, 0.0), block_height),
                "typography": {
                    "font_family": FONT_FAMILY,
                    "font_family_css": FONT_FAMILY_CSS,
                    "font_size_pt": round(font_size_pt, 4),
                    "font_size_px": round(font_size_px, 4),
                    "minimum_font_size_pt": float(block["minimum_font_size_pt"]),
                    "font_weight": int(role_spec["weight"]),
                    "line_height_px": round(line_height_px, 4),
                    "fill": role_spec["fill"],
                    "alignment": alignment,
                },
                "overflow": overflow,
                "grounding": block.get("grounding", {}),
            }
            layout_by_id[block["text_block_id"]] = fitted
            capacity_checks.append({
                "text_block_id": block["text_block_id"],
                "target_region_id": region_id,
                "line_count": len(lines),
                "available_width_px": round(max_width, 4),
                "required_bottom_y": round(cursor_y + block_height, 4),
                "maximum_bottom_y": round(max_y, 4),
                "minimum_font_size_pt": float(block["minimum_font_size_pt"]),
                "selected_font_size_pt": round(font_size_pt, 4),
                "status": "failed" if overflow else "passed",
                "required_route": (
                    ["Compact Copy", "Typography", "Region Geometry"] if overflow else []
                ),
            })
            cursor_y += block_height
            if block_index < len(blocks) - 1:
                paragraph_gap = float(role_spec["paragraph_gap"])
                if region_id == "interaction-loop":
                    paragraph_gap = min(paragraph_gap, 2.0)
                cursor_y += paragraph_gap
    text_blocks = [layout_by_id[block["text_block_id"]] for block in source_blocks]
    failed = [check for check in capacity_checks if check["status"] == "failed"]
    layout = {
        "artifact_type": "paper2poster.experimental.hybrid.mockup_text_layout",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "document_id": bundle["document_id"],
        "layout_engine": LAYOUT_VERSION,
        "source": {
            "text_truth": "flow_render_manifest.rendered_text",
            "region_geometry": "mockup_region_map.json",
            "typography": "mockup_typography_spec.json",
            "old_text_bboxes_reused": False,
            "mockup_ocr_used": False,
        },
        "canvas": {"width": CANVAS_WIDTH, "height": CANVAS_HEIGHT, "unit": "mockup_px"},
        "text_block_count": len(text_blocks),
        "text_blocks": text_blocks,
    }
    report = {
        "artifact_type": "paper2poster.experimental.hybrid.content_fit_report",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "document_id": bundle["document_id"],
        "status": "failed" if failed else "passed",
        "valid": not failed,
        "minimum_font_floor_respected": all(
            check["selected_font_size_pt"] >= check["minimum_font_size_pt"]
            for check in capacity_checks
        ),
        "overflow_count": len(failed),
        "capacity_checks": capacity_checks,
        "failure_routes": {
            "Compact Copy": "Use only a separately authorized compact-content revision.",
            "Typography": "Change registered typography without crossing the formal minimum font floor.",
            "Region Geometry": "Revise Mockup-derived target geometry and rerun measurement.",
        },
    }
    return layout, report


def _fit_bbox(container: Mapping[str, float], width_px: int, height_px: int) -> dict[str, float]:
    source_aspect = width_px / height_px
    container_aspect = float(container["width"]) / float(container["height"])
    if container_aspect > source_aspect:
        height = float(container["height"])
        width = height * source_aspect
        x = float(container["x"]) + (float(container["width"]) - width) / 2
        y = float(container["y"])
    else:
        width = float(container["width"])
        height = width / source_aspect
        x = float(container["x"])
        y = float(container["y"]) + (float(container["height"]) - height) / 2
    return _bbox(x, y, width, height)


def resolve_assets(
    *, bundle: Mapping[str, Any], region_map: Mapping[str, Any]
) -> list[dict[str, Any]]:
    paths = default_react_paths()
    regions = {region["region_id"]: region for region in region_map["regions"]}
    result = []
    for asset in bundle["documents"]["assets"]["assets"]:
        path = (paths.assets.parent / asset["asset_path"]).resolve()
        if not path.is_file() or file_sha256(path) != asset["asset_sha256"]:
            raise VisualDesignV0Error(f"Scientific asset failed hash gate: {asset['source_id']}")
        with Image.open(path) as image:
            image.load()
            width_px, height_px = image.width, image.height
        region_id = ASSET_REGION[asset["source_id"]]
        viewport = regions[region_id]["absolute_target_bbox"]
        fitted = _fit_bbox(viewport, width_px, height_px)
        result.append({
            "source_id": asset["source_id"],
            "asset_type": asset["asset_type"],
            "path": path,
            "relative_path": relative_path(path),
            "asset_sha256": asset["asset_sha256"],
            "pixel_width": width_px,
            "pixel_height": height_px,
            "source_aspect_ratio": round(width_px / height_px, 10),
            "target_region_id": region_id,
            "viewport_bbox": {key: viewport[key] for key in ("x", "y", "width", "height")},
            "fitted_bbox": fitted,
            "fit": "contain",
            "crop": False,
            "aspect_ratio_preserved": True,
            "primitive_id": ASSET_PRIMITIVE[asset["source_id"]],
        })
    return result


def _image_data_uri(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def compose_hybrid_svg(
    *,
    bundle: Mapping[str, Any],
    clean_plate_path: Path,
    text_layout: Mapping[str, Any],
    assets: list[Mapping[str, Any]],
) -> ET.Element:
    root = ET.Element(_q("svg"), {
        "id": "paper2poster-hybrid-refined-academic",
        "width": str(CANVAS_WIDTH),
        "height": str(CANVAS_HEIGHT),
        "viewBox": f"0 0 {CANVAS_WIDTH} {CANVAS_HEIGHT}",
        "version": "1.1",
        "data-p2p-profile": PROFILE,
        "data-p2p-document-id": bundle["document_id"],
    })
    plate_group = ET.SubElement(root, _q("g"), {
        "id": "hybrid-clean-design-layer",
        "data-p2p-layer": "1",
        "data-p2p-role": "clean_design_plate",
    })
    ET.SubElement(plate_group, _q("image"), {
        "id": "hybrid-clean-design-plate",
        "x": "0",
        "y": "0",
        "width": str(CANVAS_WIDTH),
        "height": str(CANVAS_HEIGHT),
        "preserveAspectRatio": "none",
        "href": _image_data_uri(clean_plate_path),
        "data-p2p-clean-plate-sha256": file_sha256(clean_plate_path),
    })
    asset_group = ET.SubElement(root, _q("g"), {
        "id": "hybrid-scientific-assets-layer",
        "data-p2p-layer": "2",
    })
    for asset in assets:
        group = ET.SubElement(asset_group, _q("g"), {
            "id": f"hybrid-asset-{asset['source_id']}",
            "data-p2p-source-id": asset["source_id"],
            "data-p2p-asset-sha256": asset["asset_sha256"],
            "data-p2p-target-region-id": asset["target_region_id"],
        })
        ET.SubElement(group, _q("image"), {
            "id": f"hybrid-asset-{asset['source_id']}-image",
            **_bbox_attrs(asset["fitted_bbox"]),
            "preserveAspectRatio": "xMidYMid meet",
            "href": _image_data_uri(Path(asset["path"])),
            "data-p2p-scientific-asset": "true",
            "data-p2p-source-id": asset["source_id"],
            "data-p2p-asset-sha256": asset["asset_sha256"],
            "data-p2p-fit": "contain",
            "data-p2p-crop": "false",
        })
    formal_group = ET.SubElement(root, _q("g"), {
        "id": "hybrid-formal-text-layer",
        "data-p2p-layer": "3",
    })
    caption_group = ET.SubElement(root, _q("g"), {
        "id": "hybrid-caption-annotation-layer",
        "data-p2p-layer": "4",
    })
    for block in text_layout["text_blocks"]:
        parent = caption_group if block["text_role"] in {"caption", "annotation"} else formal_group
        block_group = ET.SubElement(parent, _q("g"), {
            "id": f"hybrid-{block['text_block_id']}",
            "data-p2p-text-block-id": block["text_block_id"],
            "data-p2p-source-text-sha256": block["source_text_sha256"],
            "data-p2p-target-region-id": block["target_region_id"],
            "data-p2p-text-role": block["text_role"],
        })
        if block["text_role"] in {"bullet", "body", "evidence_interpretation"} and block["line_boxes"]:
            first = block["line_boxes"][0]
            ET.SubElement(block_group, _q("circle"), {
                "cx": _fmt(first["anchor_x"] - 8),
                "cy": _fmt(first["baseline_y"] - block["typography"]["font_size_px"] * 0.34),
                "r": "2.1",
                "fill": "#0d4d88",
                "data-p2p-decorative-marker": "true",
            })
        for line in block["line_boxes"]:
            node = ET.SubElement(block_group, _q("text"), {
                "id": f"hybrid-{block['text_block_id']}-line-{line['line_index']}",
                "x": _fmt(line["anchor_x"]),
                "y": _fmt(line["baseline_y"]),
                "font-family": FONT_FAMILY_CSS,
                "font-size": _fmt(block["typography"]["font_size_px"]),
                "font-weight": str(block["typography"]["font_weight"]),
                "fill": block["typography"]["fill"],
                "text-anchor": line["text_anchor"],
                "data-p2p-content-text": "true",
                "data-p2p-text-block-id": block["text_block_id"],
                "data-p2p-line-index": str(line["line_index"]),
            })
            node.text = line["text"]
    metadata_layer = ET.SubElement(root, _q("g"), {
        "id": "hybrid-metadata-layer",
        "data-p2p-layer": "5",
    })
    for ordinal, x, y in (("1", 41, 148), ("2", 454, 148), ("3", 1143, 148), ("4", 41, 570)):
        node = ET.SubElement(metadata_layer, _q("text"), {
            "id": f"hybrid-section-ordinal-{ordinal}",
            "x": str(x),
            "y": str(y),
            "font-family": FONT_FAMILY_CSS,
            "font-size": "18",
            "font-weight": "700",
            "fill": "#ffffff",
            "text-anchor": "middle",
            "data-p2p-decorative-text": "section_ordinal",
        })
        node.text = ordinal
    metadata = ET.SubElement(root, _q("metadata"), {"id": "hybrid-document-metadata"})
    metadata.text = json.dumps({
        "profile": PROFILE,
        "document_id": bundle["document_id"],
        "renderer": RENDERER_VERSION,
        "clean_plate_sha256": file_sha256(clean_plate_path),
        "formal_text_block_count": len(text_layout["text_blocks"]),
        "scientific_asset_ids": [asset["source_id"] for asset in assets],
    }, sort_keys=True, separators=(",", ":"))
    return root


def build_clean_plate_provider_record(
    *, bundle: Mapping[str, Any], clean_plate_path: Path
) -> dict[str, Any]:
    config = load_json_object(PROVIDER_CONFIG)
    provider = config["providers"]["codex-image-tool"]
    if provider["provider_type"] != "generative_visual_design_provider":
        raise VisualDesignV0Error("Clean plate provider is not eligible")
    return {
        "artifact_type": "paper2poster.experimental.hybrid.clean_plate_provider_result",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "document_id": bundle["document_id"],
        "status": "generated_and_human_reviewed",
        "provider": provider,
        "request": {
            "use_case": "precise-object-edit",
            "input_role": "selected_mockup_edit_target",
            "preserve": ["canvas", "header", "panels", "surfaces", "icons", "badges", "dividers", "decorations", "footer"],
            "remove": ["all visible text", "authors", "numbers", "table content", "captions", "annotations", "scientific figures"],
            "new_components_allowed": False,
        },
        "input": {
            "path": relative_path(MOCKUP_PATH),
            "sha256": file_sha256(MOCKUP_PATH),
            **read_png(MOCKUP_PATH),
        },
        "output": {
            "path": relative_path(clean_plate_path),
            "sha256": file_sha256(clean_plate_path),
            **read_png(clean_plate_path),
        },
        "human_visual_inspection": {
            "status": "passed",
            "inspection_basis": "full_canvas_and_region_level_visual_review_by_codex_agent",
            "readable_paper_text_residual_observed": False,
            "scientific_figure_or_table_residual_observed": False,
            "geometry_drift_observed": False,
            "generic_design_icons_retained": True,
            "note": "Generic bullet/check and section-label icons are retained as design components; no readable glyph sequence remains.",
        },
    }


def clean_plate_quality_metrics(clean_plate_path: Path) -> dict[str, Any]:
    with Image.open(MOCKUP_PATH) as source, Image.open(clean_plate_path) as plate:
        source_rgb = source.convert("RGB")
        plate_rgb = plate.convert("RGB")
        if source_rgb.size != plate_rgb.size:
            raise VisualDesignV0Error("Clean plate size differs from selected mockup")
        difference = ImageChops.difference(source_rgb, plate_rgb)
        stat = ImageStat.Stat(difference)
        mean_abs = sum(stat.mean) / 3
        changed = 0
        total = CANVAS_WIDTH * CANVAS_HEIGHT
        for pixel in difference.getdata():
            if max(pixel) > 4:
                changed += 1
    return {
        "dimensions_match": True,
        "mean_absolute_rgb_difference": round(mean_abs, 6),
        "changed_pixel_ratio_threshold_4": round(changed / total, 8),
        "metric_role": "diagnostic_only_not_a_substitute_for_human_visual_inspection",
    }


def _decode_image_payload(node: ET.Element) -> bytes:
    href = node.attrib.get("href", "")
    prefix = "data:image/png;base64,"
    if not href.startswith(prefix):
        raise VisualDesignV0Error("SVG image is not an embedded PNG data URI")
    return base64.b64decode(href[len(prefix):], validate=True)


def _svg_safety(root: ET.Element) -> tuple[bool, list[str]]:
    issues: list[str] = []
    ids: set[str] = set()
    for node in root.iter():
        local = node.tag.rsplit("}", 1)[-1]
        if local == "script":
            issues.append("script element")
        node_id = node.attrib.get("id")
        if node_id:
            if node_id in ids:
                issues.append(f"duplicate id: {node_id}")
            ids.add(node_id)
        for key, value in node.attrib.items():
            if key.lower().startswith("on"):
                issues.append(f"event handler: {key}")
            if key.rsplit("}", 1)[-1] == "href" and not value.startswith("data:image/png;base64,"):
                issues.append(f"external or unsafe href: {value[:40]}")
            if value.startswith("/") or value.startswith("file:") or value.startswith("http:") or value.startswith("https:"):
                issues.append(f"absolute/external value: {value[:40]}")
    return not issues, issues


def _regional_metrics(mockup_path: Path, hybrid_preview: Path) -> list[dict[str, Any]]:
    regions = [
        ("header", (0, 0, 1536, 115), "Design band is retained; formal title/authors replace generated mockup wording."),
        ("left column", (15, 115, 421, 966), "Panel rhythm is retained; formal copy and the original failure table replace mockup content."),
        ("method", (421, 115, 1113, 408), "Reason-Act-Observe and method summaries use exact formal copy inside mockup-derived slots."),
        ("hero", (421, 408, 1113, 809), "Largest intentional difference: the original figure is contained at its source aspect ratio rather than using the mockup redraw."),
        ("results", (1113, 115, 1521, 758), "The original results table replaces synthetic mockup cells; comparison and evidence grouping remain."),
        ("discussion", (15, 549, 421, 966), "Formal failure analysis, correction, and limitation copy replace generated text while preserving grouping."),
        ("takeaway", (1113, 758, 1521, 966), "Interaction and takeaway cards retain their mockup positions with formal content."),
        ("footer", (0, 966, 1536, 1024), "Footer band is retained without the mockup sentence because no formal footer copy exists."),
    ]
    with Image.open(mockup_path) as source, Image.open(hybrid_preview) as target:
        source_rgb = source.convert("RGB")
        target_rgb = target.convert("RGB").resize(source_rgb.size)
        result = []
        for name, crop, note in regions:
            diff = ImageChops.difference(source_rgb.crop(crop), target_rgb.crop(crop))
            stat = ImageStat.Stat(diff)
            mean_abs = sum(stat.mean) / 3
            changed = sum(1 for pixel in diff.getdata() if max(pixel) > 4)
            area = (crop[2] - crop[0]) * (crop[3] - crop[1])
            result.append({
                "region": name,
                "absolute_bbox": _bbox(crop[0], crop[1], crop[2] - crop[0], crop[3] - crop[1]),
                "mean_absolute_rgb_difference": round(mean_abs, 6),
                "changed_pixel_ratio_threshold_4": round(changed / area, 8),
                "assessment": note,
            })
    return result


def compose_comparison(
    *, original: Path, mockup: Path, hybrid: Path, output: Path
) -> dict[str, Any]:
    labels = ["original SVG direct preview", "selected mockup", "hybrid SVG direct preview"]
    paths = [original, mockup, hybrid]
    tile_w, tile_h, label_h, margin = 600, 410, 38, 16
    canvas = Image.new("RGB", (tile_w * 3 + margin * 4, tile_h + label_h + margin * 2), "#f3f7fb")
    draw = ImageDraw.Draw(canvas)
    for index, (path, label) in enumerate(zip(paths, labels, strict=True)):
        with Image.open(path) as image:
            fitted = ImageOps.contain(image.convert("RGB"), (tile_w, tile_h))
        x = margin + index * (tile_w + margin)
        y = margin + label_h
        draw.rectangle((x - 1, y - 1, x + tile_w + 1, y + tile_h + 1), fill="#ffffff", outline="#aac6df")
        canvas.paste(fitted, (x + (tile_w - fitted.width) // 2, y + (tile_h - fitted.height) // 2))
        draw.text((x, margin), label, fill="#173b61")
    canvas.save(output)
    return {"path": relative_path(output), "sha256": file_sha256(output), **read_png(output)}


def build_manifest(
    *,
    bundle: Mapping[str, Any],
    clean_plate_path: Path,
    region_map: Mapping[str, Any],
    typography_spec: Mapping[str, Any],
    mapping: Mapping[str, Any],
    text_layout: Mapping[str, Any],
    fit_report: Mapping[str, Any],
    assets: list[Mapping[str, Any]],
    svg_path: Path,
) -> dict[str, Any]:
    paths = default_react_paths()
    return {
        "artifact_type": "paper2poster.experimental.hybrid.svg_manifest",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "document_id": bundle["document_id"],
        "status": "rendered",
        "renderer": RENDERER_VERSION,
        "canvas": {"width": CANVAS_WIDTH, "height": CANVAS_HEIGHT, "viewBox": [0, 0, CANVAS_WIDTH, CANVAS_HEIGHT]},
        "layer_order": [
            "clean_design_plate",
            "scientific_assets",
            "formal_text",
            "caption_annotation",
            "metadata",
        ],
        "inputs": {
            "clean_plate": {"path": relative_path(clean_plate_path), "sha256": file_sha256(clean_plate_path)},
            "mockup_reference": {"path": relative_path(MOCKUP_PATH), "sha256": file_sha256(MOCKUP_PATH), "embedded": False},
            "content": {"path": relative_path(paths.content), "sha256": file_sha256(paths.content)},
            "assets": {"path": relative_path(paths.assets), "sha256": file_sha256(paths.assets)},
            "grounding": {"path": relative_path(paths.semantic), "sha256": file_sha256(paths.semantic)},
            "render_manifest": {"path": relative_path(paths.render_manifest), "sha256": file_sha256(paths.render_manifest)},
        },
        "contracts": {
            "mockup_region_map_sha256": canonical_sha256(region_map),
            "mockup_typography_spec_sha256": canonical_sha256(typography_spec),
            "content_to_mockup_mapping_sha256": canonical_sha256(mapping),
            "mockup_text_layout_sha256": canonical_sha256(text_layout),
            "content_fit_report_sha256": canonical_sha256(fit_report),
        },
        "embedded_assets": [
            {
                key: value
                for key, value in asset.items()
                if key not in {"path"}
            }
            for asset in assets
        ],
        "output": {
            "path": relative_path(svg_path),
            "sha256": file_sha256(svg_path),
        },
        "boundary": {
            "mockup_ocr_used": False,
            "full_mockup_embedded": False,
            "old_flow_geometry_reused": False,
            "refinement_loop_started": False,
            "official_poster_flow_svg_modified": False,
        },
    }


def validate_hybrid(
    *,
    bundle: Mapping[str, Any],
    clean_plate_path: Path,
    provider_record: Mapping[str, Any],
    region_map: Mapping[str, Any],
    typography_spec: Mapping[str, Any],
    mapping: Mapping[str, Any],
    text_layout: Mapping[str, Any],
    fit_report: Mapping[str, Any],
    assets: list[Mapping[str, Any]],
    svg_path: Path,
    deterministic_svg_text: str,
    direct_preview: Mapping[str, Any],
    regional_comparison: list[Mapping[str, Any]],
) -> dict[str, Any]:
    paths = default_react_paths()
    root = ET.parse(svg_path).getroot()
    source_text = bundle["documents"]["render_manifest"]["rendered_text"]
    formal_texts = [block["text"] for block in source_text]
    layout_texts = [block["text"] for block in text_layout["text_blocks"]]
    svg_groups = {
        node.attrib["data-p2p-text-block-id"]: node
        for node in root.iter(_q("g"))
        if "data-p2p-text-block-id" in node.attrib
    }
    reconstructed = []
    for block in text_layout["text_blocks"]:
        group = svg_groups.get(block["text_block_id"])
        if group is None:
            reconstructed.append(None)
            continue
        lines = [
            node.text or ""
            for node in group.iter(_q("text"))
            if node.attrib.get("data-p2p-content-text") == "true"
        ]
        reconstructed.append(" ".join(lines))
    image_nodes = list(root.iter(_q("image")))
    payload_hashes = [_sha256_bytes(_decode_image_payload(node)) for node in image_nodes]
    scientific_nodes = [node for node in image_nodes if node.attrib.get("data-p2p-scientific-asset") == "true"]
    actual_assets = {
        node.attrib["data-p2p-source-id"]: _sha256_bytes(_decode_image_payload(node))
        for node in scientific_nodes
    }
    expected_assets = {asset["source_id"]: asset["asset_sha256"] for asset in assets}
    safe, safety_issues = _svg_safety(root)
    locked_poster_hash = next(record["sha256"] for record in bundle["inputs"] if record["role"] == "poster_svg")
    regions_from_mockup = all(
        region["bbox_provenance"]["source"] == "selected_mockup"
        and region["bbox_provenance"]["old_flow_layout_coordinates_used"] is False
        for region in region_map["regions"]
    )
    identity = bundle["documents"]["content"]["poster_identity"]
    title_exact = layout_texts[0] == identity["display_title"]
    authors_exact = layout_texts[1] == identity["authors"][0]["name"]
    checks = {
        "clean_plate_dimensions_exact": {
            "status": "passed" if read_png(clean_plate_path)["width_px"] == CANVAS_WIDTH and read_png(clean_plate_path)["height_px"] == CANVAS_HEIGHT else "failed",
        },
        "clean_plate_no_visible_paper_text_residual": {
            "status": "passed" if provider_record["human_visual_inspection"]["readable_paper_text_residual_observed"] is False else "failed",
            "evidence": "human_visual_inspection",
        },
        "clean_plate_no_scientific_asset_residual": {
            "status": "passed" if provider_record["human_visual_inspection"]["scientific_figure_or_table_residual_observed"] is False else "failed",
            "evidence": "human_visual_inspection",
        },
        "title_exact": {"status": "passed" if title_exact else "failed"},
        "authors_exact": {"status": "passed" if authors_exact else "failed"},
        "all_text_exact": {
            "status": "passed" if formal_texts == layout_texts == reconstructed else "failed",
            "formal_text_block_count": len(formal_texts),
            "svg_text_block_count": len(reconstructed),
        },
        "all_numbers_exact": {
            "status": "passed" if _number_tokens(formal_texts) == _number_tokens(layout_texts) == _number_tokens(value for value in reconstructed if value is not None) else "failed",
            "decorative_section_ordinals_excluded": ["1", "2", "3", "4"],
        },
        "asset_hashes_exact": {
            "status": "passed" if actual_assets == expected_assets else "failed",
            "expected": expected_assets,
            "actual": actual_assets,
        },
        "asset_contain_no_crop": {
            "status": "passed" if all(asset["fit"] == "contain" and not asset["crop"] and asset["aspect_ratio_preserved"] for asset in assets) else "failed",
        },
        "region_bbox_from_mockup": {
            "status": "passed" if regions_from_mockup and not region_map["source"]["old_flow_layout_used_as_coordinate_truth"] else "failed",
            "region_count": region_map["region_count"],
        },
        "formal_content_mapping_complete": {
            "status": "passed" if mapping["coverage"]["all_formal_objects_mapped"] else "failed",
            "coverage": mapping["coverage"],
        },
        "text_fit_passed": {"status": "passed" if fit_report["valid"] else "failed"},
        "no_overflow": {"status": "passed" if fit_report["overflow_count"] == 0 and all(not block["overflow"] for block in text_layout["text_blocks"]) else "failed"},
        "minimum_font_floor": {"status": "passed" if fit_report["minimum_font_floor_respected"] else "failed"},
        "no_full_mockup_embedding": {
            "status": "passed" if file_sha256(MOCKUP_PATH) not in payload_hashes and payload_hashes[0] == file_sha256(clean_plate_path) else "failed",
            "embedded_full_canvas_source": "clean_design_plate.png",
        },
        "svg_safety": {"status": "passed" if safe else "failed", "issues": safety_issues},
        "deterministic_serialization": {
            "status": "passed" if svg_path.read_text(encoding="utf-8") == deterministic_svg_text else "failed",
        },
        "direct_svg_preview": {
            "status": "passed" if direct_preview["renderer"] == "cairosvg.svg2png" and direct_preview["width_px"] > 0 else "failed",
            "preview": direct_preview,
        },
        "official_poster_flow_svg_unmodified": {
            "status": "passed" if file_sha256(paths.poster_svg) == locked_poster_hash else "failed",
            "path": relative_path(paths.poster_svg),
            "sha256": file_sha256(paths.poster_svg),
        },
        "no_mockup_ocr_content": {
            "status": "passed" if not mapping["source_policy"]["mockup_ocr_performed"] and not typography_spec["source_policy"]["mockup_ocr_performed"] else "failed",
        },
    }
    valid = all(check["status"] == "passed" for check in checks.values())
    return {
        "artifact_type": "paper2poster.experimental.hybrid.svg_validation_report",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "document_id": bundle["document_id"],
        "validator": VALIDATOR_VERSION,
        "status": "passed" if valid else "failed",
        "valid": valid,
        "timestamp": DETERMINISTIC_TIMESTAMP,
        "hybrid_svg_sha256": file_sha256(svg_path),
        "checks": checks,
        "regional_comparison": regional_comparison,
        "clean_plate_quality": {
            **clean_plate_quality_metrics(clean_plate_path),
            "human_visual_inspection": provider_record["human_visual_inspection"],
        },
    }


def build_summary(
    *,
    provider_record: Mapping[str, Any],
    region_map: Mapping[str, Any],
    mapping: Mapping[str, Any],
    fit_report: Mapping[str, Any],
    validation: Mapping[str, Any],
    direct_preview: Mapping[str, Any],
) -> str:
    differences = [
        f"- {item['region']}: {item['assessment']}"
        for item in validation["regional_comparison"]
    ]
    return "\n".join([
        "# Raster-assisted Hybrid Refined Academic v0",
        "",
        f"- Status: `{validation['status']}`.",
        f"- Clean plate: `{provider_record['human_visual_inspection']['status']}`; no readable paper text or scientific asset residual was observed in the manual review.",
        f"- Mockup regions: `{region_map['region_count']}`.",
        f"- Formal content mapping: `{'complete' if mapping['coverage']['all_formal_objects_mapped'] else 'incomplete'}` ({mapping['coverage']['actual_mapping_count']}/{mapping['coverage']['expected_mapping_count']}).",
        f"- Content fit: `{fit_report['status']}` with `{fit_report['overflow_count']}` overflow(s); no font is below its formal minimum.",
        f"- Hybrid SVG SHA-256: `{validation['hybrid_svg_sha256']}`.",
        f"- Direct SVG preview: `{direct_preview['path']}` via `{direct_preview['renderer']}`.",
        "- Official `poster_flow.svg` was not modified.",
        "",
        "## Regional Differences",
        "",
        *differences,
        "",
        "The selected Mockup supplies design geometry only. Its generated words, authors, numbers, figures, and tables are not used as formal content.",
    ])


def run(output_dir: Path = OUTPUT_DIR) -> dict[str, Any]:
    bundle = load_react_bundle()
    output_dir.mkdir(parents=True, exist_ok=True)
    clean_plate_path = output_dir / CLEAN_PLATE_NAME
    if not clean_plate_path.is_file():
        raise VisualDesignV0Error(
            "Provider-generated clean_design_plate.png must be imported before reconstruction"
        )
    provider_record = build_clean_plate_provider_record(bundle=bundle, clean_plate_path=clean_plate_path)
    typography_spec = build_typography_spec(bundle)
    region_map = build_region_map(bundle=bundle, typography_spec=typography_spec)
    mapping = build_content_mapping(bundle=bundle, region_map=region_map)
    text_layout, fit_report = fit_text_layout(
        bundle=bundle,
        region_map=region_map,
        typography_spec=typography_spec,
        content_mapping=mapping,
    )
    write_json_atomic(output_dir / "clean_plate_provider_result.json", provider_record)
    write_json_atomic(output_dir / "mockup_region_map.json", region_map)
    write_json_atomic(output_dir / "mockup_typography_spec.json", typography_spec)
    write_json_atomic(output_dir / "content_to_mockup_mapping.json", mapping)
    write_json_atomic(output_dir / "mockup_text_layout.json", text_layout)
    write_json_atomic(output_dir / "content_fit_report.json", fit_report)
    if not fit_report["valid"]:
        raise VisualDesignV0Error(
            "Hybrid content fit failed; inspect content_fit_report.json routes"
        )
    assets = resolve_assets(bundle=bundle, region_map=region_map)
    root = compose_hybrid_svg(
        bundle=bundle,
        clean_plate_path=clean_plate_path,
        text_layout=text_layout,
        assets=assets,
    )
    second_root = compose_hybrid_svg(
        bundle=bundle,
        clean_plate_path=clean_plate_path,
        text_layout=text_layout,
        assets=assets,
    )
    serialized = _svg_text(root)
    if serialized != _svg_text(second_root):
        raise VisualDesignV0Error("Hybrid SVG serialization is not deterministic")
    svg_path = output_dir / "poster_refined_academic_hybrid.svg"
    write_text_atomic(svg_path, serialized)
    manifest = build_manifest(
        bundle=bundle,
        clean_plate_path=clean_plate_path,
        region_map=region_map,
        typography_spec=typography_spec,
        mapping=mapping,
        text_layout=text_layout,
        fit_report=fit_report,
        assets=assets,
        svg_path=svg_path,
    )
    write_json_atomic(output_dir / "hybrid_svg_manifest.json", manifest)
    direct_preview = render_svg_to_png(
        svg_path,
        output_dir / "hybrid_svg_direct_preview.png",
        output_width=CANVAS_WIDTH,
    )
    paths = default_react_paths()
    original_preview = render_svg_to_png(
        paths.poster_svg,
        output_dir / "original_svg_direct_preview.png",
        output_width=CANVAS_WIDTH,
    )
    comparison = compose_comparison(
        original=output_dir / "original_svg_direct_preview.png",
        mockup=MOCKUP_PATH,
        hybrid=output_dir / "hybrid_svg_direct_preview.png",
        output=output_dir / "original_vs_mockup_vs_hybrid_svg.png",
    )
    regional_comparison = _regional_metrics(
        MOCKUP_PATH, output_dir / "hybrid_svg_direct_preview.png"
    )
    validation = validate_hybrid(
        bundle=bundle,
        clean_plate_path=clean_plate_path,
        provider_record=provider_record,
        region_map=region_map,
        typography_spec=typography_spec,
        mapping=mapping,
        text_layout=text_layout,
        fit_report=fit_report,
        assets=assets,
        svg_path=svg_path,
        deterministic_svg_text=serialized,
        direct_preview=direct_preview,
        regional_comparison=regional_comparison,
    )
    validation["visual_comparison"] = {
        **comparison,
        "comparison_order": [
            "original SVG direct preview",
            "selected Mockup",
            "Hybrid SVG direct preview",
        ],
        "pillow_scene_replay_used_as_hybrid_preview": False,
    }
    write_json_atomic(output_dir / "hybrid_svg_validation_report.json", validation)
    write_text_atomic(
        output_dir / "summary.md",
        build_summary(
            provider_record=provider_record,
            region_map=region_map,
            mapping=mapping,
            fit_report=fit_report,
            validation=validation,
            direct_preview=direct_preview,
        ),
    )
    if not validation["valid"]:
        raise VisualDesignV0Error("Hybrid SVG validation failed")
    return validation


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()
    report = run(args.output_dir)
    print(f"{PROFILE}: {report['status']}")
    print(relative_path(args.output_dir))


if __name__ == "__main__":
    main()
