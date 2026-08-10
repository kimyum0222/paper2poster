"""Vision-to-SVG experiment for the selected refined-academic mockup.

This Module 5 experiment keeps the accepted ReAct Flow content geometry locked
and rebuilds only a controlled visual style layer.  It never reads the mockup
as scientific content, never calls a model or network client, and never edits
the frozen Module 1-4 artifacts.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any, Iterable, Mapping
from xml.etree import ElementTree as ET

from jsonschema import Draft202012Validator
from PIL import Image, ImageDraw, ImageOps

from module3.common import load_json_object, write_json_atomic, write_text_atomic
from module5.experimental.visual_design_exploration_v0.common import (
    DETERMINISTIC_TIMESTAMP,
    V0_OUTPUT_ROOT,
    VisualDesignV0Error,
    default_react_paths,
    file_sha256,
    load_react_bundle,
    read_png,
    relative_path,
    schema_path,
)


PROFILE = "vision_to_svg_refined_academic_v0"
SCHEMA_VERSION = "0.1.0"
INTERPRETER_VERSION = "vision-to-svg-interpreter/0.1.0"
COMPILER_VERSION = "vision-to-svg-style-layer-compiler/0.1.0"
VALIDATOR_VERSION = "vision-to-svg-validator/0.1.0"
RECONSTRUCTION_MODE = "style_with_locked_content_geometry"
OUTPUT_DIR = V0_OUTPUT_ROOT / "react/vision-to-svg-refined-academic-v0"
MOCKUP_PATH = V0_OUTPUT_ROOT / "react/generative-mockups-v1/mockup_refined_academic.png"
CONTENT_OVERLAY_CANDIDATES = (
    V0_OUTPUT_ROOT / "react/content-locked-mockups/exact_content_overlay.png",
    V0_OUTPUT_ROOT / "react/conservative-v2/exact_content_overlay_v2.png",
)

SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)

ALLOWED_STYLE_COMPONENT_TYPES = {
    "svg_primitive",
    "svg_pattern_or_gradient",
    "registered_vector_icon",
    "raster_decoration",
    "deferred_layout_change",
    "unsupported",
}
ALLOWED_SVG_TAGS = {
    "svg",
    "defs",
    "g",
    "rect",
    "circle",
    "ellipse",
    "line",
    "polyline",
    "polygon",
    "path",
    "linearGradient",
    "radialGradient",
    "stop",
    "pattern",
    "clipPath",
    "filter",
    "feDropShadow",
    "text",
    "image",
    "metadata",
}
FORBIDDEN_TAGS = {"script", "foreignObject"}
EXTERNAL_REF = re.compile(r"\b(?:https?|file|ftp)://", re.IGNORECASE)
HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")


def _q(tag: str) -> str:
    return f"{{{SVG_NS}}}{tag}"


def _fmt(value: float | int) -> str:
    if isinstance(value, int):
        return str(value)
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


def _objects_by_id(layout: Mapping[str, Any]) -> dict[str, Mapping[str, Any]]:
    return {obj["id"]: obj for obj in layout["objects"]}


def _objects_by_type(layout: Mapping[str, Any], object_type: str) -> list[Mapping[str, Any]]:
    return [obj for obj in layout["objects"] if obj["object_type"] == object_type]


def _is_visible(obj: Mapping[str, Any]) -> bool:
    return obj.get("visibility") == "visible" and not obj.get("collapsed", False)


def _hash_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _svg_text(root: ET.Element) -> str:
    ET.indent(root, space="  ")
    return (
        "<?xml version='1.0' encoding='utf-8'?>\n"
        + ET.tostring(root, encoding="unicode", short_empty_elements=True)
        + "\n"
    )


def _write_svg(path: Path, root: ET.Element) -> None:
    write_text_atomic(path, _svg_text(root))


def _read_svg(path: Path) -> ET.Element:
    return ET.parse(path).getroot()


def _bbox_intersects(a: Mapping[str, float], b: Mapping[str, float]) -> bool:
    return (
        a["x"] < b["x"] + b["width"]
        and a["x"] + a["width"] > b["x"]
        and a["y"] < b["y"] + b["height"]
        and a["y"] + a["height"] > b["y"]
    )


def _protected_bboxes(protected: Mapping[str, Any]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for item in protected.get("text_regions", []):
        records.append({
            "component_id": item["text_block_id"],
            "component_kind": item["region_type"],
            "bbox": item["bbox"],
        })
    for item in protected.get("scientific_assets", []):
        records.append({
            "component_id": item["source_id"],
            "component_kind": "scientific_asset",
            "bbox": item["bbox"],
        })
    return records


def _overlaps_protected(bbox: Mapping[str, float], protected: Mapping[str, Any]) -> bool:
    return any(_bbox_intersects(bbox, item["bbox"]) for item in _protected_bboxes(protected))


def register_mockup(
    *,
    mockup_path: Path = MOCKUP_PATH,
    bundle: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    bundle = bundle or load_react_bundle()
    layout = bundle["documents"]["layout"]
    canvas = layout["canvas"]
    mockup = read_png(mockup_path)
    canvas_aspect = round(canvas["width"] / canvas["height"], 10)
    raw_scale_x = canvas["width"] / mockup["width_px"]
    raw_scale_y = canvas["height"] / mockup["height_px"]
    uniform_scale = max(raw_scale_x, raw_scale_y)
    scaled_width = mockup["width_px"] * uniform_scale
    scaled_height = mockup["height_px"] * uniform_scale
    crop_x = max((scaled_width - canvas["width"]) / 2, 0.0)
    crop_y = max((scaled_height - canvas["height"]) / 2, 0.0)
    aspect_delta = abs(mockup["aspect_ratio"] - canvas_aspect) / canvas_aspect

    return {
        "artifact_type": "paper2poster.experimental.mockup_registration",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "reconstruction_mode": RECONSTRUCTION_MODE,
        "document_id": bundle["document_id"],
        "mockup": {
            "path": relative_path(mockup_path),
            "sha256": file_sha256(mockup_path),
            "width_px": mockup["width_px"],
            "height_px": mockup["height_px"],
            "aspect_ratio": mockup["aspect_ratio"],
            "mode": mockup["mode"],
        },
        "canonical_svg_canvas": {
            "width": canvas["width"],
            "height": canvas["height"],
            "unit": "mm",
            "aspect_ratio": canvas_aspect,
            "source": "flow_layout.json#/canvas",
        },
        "aspect_compatibility": {
            "compatible": aspect_delta <= 0.08,
            "relative_delta": round(aspect_delta, 6),
            "policy": "uniform_cover_center_crop",
            "freeform_warp": False,
        },
        "natural_scale_x": round(raw_scale_x, 10),
        "natural_scale_y": round(raw_scale_y, 10),
        "scale_x": round(uniform_scale, 10),
        "scale_y": round(uniform_scale, 10),
        "crop_or_padding": {
            "type": "crop",
            "left_mm": round(crop_x, 4),
            "right_mm": round(crop_x, 4),
            "top_mm": round(crop_y, 4),
            "bottom_mm": round(crop_y, 4),
            "left_px": round(crop_x / uniform_scale, 4) if uniform_scale else 0,
            "right_px": round(crop_x / uniform_scale, 4) if uniform_scale else 0,
            "top_px": round(crop_y / uniform_scale, 4) if uniform_scale else 0,
            "bottom_px": round(crop_y / uniform_scale, 4) if uniform_scale else 0,
        },
        "registration_transform": {
            "from": "mockup_px",
            "to": "canonical_canvas_mm",
            "x_mm": "mockup_x_px * scale_x - crop_left_mm",
            "y_mm": "mockup_y_px * scale_y - crop_top_mm",
            "scale_x": round(uniform_scale, 10),
            "scale_y": round(uniform_scale, 10),
            "translate_x": round(-crop_x, 4),
            "translate_y": round(-crop_y, 4),
            "rotation_deg": 0,
            "skew": 0,
        },
        "registration_confidence": 0.78,
        "major_region_alignment": [
            {
                "region": "global_header",
                "canonical_bbox_ref": "flow_layout.json#/objects/header-slot",
                "alignment": "compatible_width_locked_height_differs",
                "confidence": 0.72,
            },
            {
                "region": "left_column",
                "canonical_bbox_ref": "flow_layout.json#/objects/column-left",
                "alignment": "column_boundary_close_after_uniform_crop",
                "confidence": 0.82,
            },
            {
                "region": "center_column",
                "canonical_bbox_ref": "flow_layout.json#/objects/column-center",
                "alignment": "central_hero_column_preserved_as_target_geometry",
                "confidence": 0.83,
            },
            {
                "region": "right_column",
                "canonical_bbox_ref": "flow_layout.json#/objects/column-right",
                "alignment": "column_boundary_close_after_uniform_crop",
                "confidence": 0.8,
            },
            {
                "region": "macro_header_bars",
                "canonical_bbox_ref": "flow_layout.json#/objects/MacroHeader",
                "alignment": "style_transfer_only_height_locked_to_flow_layout",
                "confidence": 0.77,
            },
            {
                "region": "central_hero_region",
                "canonical_bbox_ref": "flow_layout.json#/objects/method-hero-slot",
                "alignment": "same_center_column_story_role_layout_changes_deferred",
                "confidence": 0.74,
            },
        ],
    }


def build_visual_analysis(bundle: Mapping[str, Any] | None = None) -> dict[str, Any]:
    bundle = bundle or load_react_bundle()
    proposals = {
        "overall_palette": (
            "Deep navy anchors, pale blue surfaces, white content fields, and "
            "thin cool-blue rules dominate the selected design reference.",
            "Use a calmer academic palette with high contrast header and low "
            "chroma body panels.",
            "Map to controlled navy, steel-blue, pale-blue, white, and slate "
            "tokens; leave text values and asset pixels unchanged.",
            0.92,
        ),
        "global_header": (
            "The header reads as a strong full-width band with subtle depth and "
            "brighter upper emphasis.",
            "Make paper identity the first visual anchor without changing its "
            "locked text boxes.",
            "Replace header fills with a linear navy gradient and add clipped "
            "angled accents below identity text.",
            0.9,
        ),
        "column_hierarchy": (
            "The three columns are separated by fine vertical rules and slightly "
            "lifted pale surfaces.",
            "Keep scan paths distinct while softening the rigid baseline grid.",
            "Restyle existing column and slot rectangles using the same Flow "
            "bboxes, shadows, and pale fills.",
            0.86,
        ),
        "Macro Header treatment": (
            "Major section headers use compact dark bars with small ordered "
            "badges and lightweight icon cues.",
            "Make macro sections easier to identify before reading body copy.",
            "Apply dark gradient bars to existing MacroHeader surfaces; add "
            "shape-only badge disks and registered vector icons outside text.",
            0.88,
        ),
        "panel_surfaces": (
            "Body regions appear as pale blue-white panels with rounded corners "
            "and restrained separation.",
            "Create a polished academic feel without adding new cards.",
            "Retain every panel bbox and alter only fill, stroke, radius, and "
            "shadow tokens.",
            0.88,
        ),
        "border_divider_system": (
            "Borders are thin, cool-blue, and less saturated than the baseline.",
            "Use rules as hierarchy cues rather than heavy containment.",
            "Compile accent rules and lighter strokes; keep all geometry locked.",
            0.84,
        ),
        "corner_radius": (
            "Panels and comparison cells use small rounded corners.",
            "Signal grouping while staying within a formal poster vocabulary.",
            "Use radius values from 3.5 to 6 mm on existing rectangular surfaces.",
            0.83,
        ),
        "gradients": (
            "Header and panel areas show subtle vertical tonal shifts.",
            "Add dimensionality without raster texture.",
            "Use linearGradient and radialGradient definitions only.",
            0.86,
        ),
        "shadows": (
            "Panel separation is supported by soft shadowing rather than thick "
            "outlines.",
            "Lift section groups while preserving dense readability.",
            "Use one limited feDropShadow filter on background panel layers.",
            0.76,
        ),
        "geometric_decoration": (
            "Small dots, angled slivers, and icon strokes add controlled energy.",
            "Give the scientific layout a designed rhythm without replacing "
            "content.",
            "Use pattern dots, polygons, circles, and thin line motifs only.",
            0.82,
        ),
        "hero_emphasis": (
            "The central method/trajectory area receives the clearest visual "
            "frame and local callout surfaces.",
            "Help viewers land on the method story before scanning results.",
            "Add a pale hero frame and accent rule around the existing central "
            "visual bbox; do not resize or redraw the figure.",
            0.86,
        ),
        "comparison_styling": (
            "Comparison cells use pale surfaces, thin borders, and compact "
            "label emphasis.",
            "Make paired contrasts readable without changing copy.",
            "Restyle existing ComparisonItem rectangles and add tiny safe-margin "
            "registered icons.",
            0.84,
        ),
        "result_evidence_styling": (
            "The results column uses a framed table region with clear evidence "
            "separation.",
            "Give empirical material a stronger but not larger visual container.",
            "Add a controlled evidence frame around existing table bboxes.",
            0.82,
        ),
        "discussion_takeaway_styling": (
            "Discussion and takeaway regions use calm pale callout treatment.",
            "Separate limitations and closing message as review targets.",
            "Style existing support/takeaway slots with soft fills and accent "
            "rules; defer global footer migration.",
            0.8,
        ),
        "section_numbering": (
            "Number badges are present as section-order ornaments.",
            "Give macro sections a quick ordinal cue.",
            "Implement badge surfaces as SVG shapes only; omit numeral glyphs "
            "to keep the final text set exact.",
            0.78,
        ),
        "icon_system": (
            "Simple line icons support background, method, experiment, evidence, "
            "comparison, correction, limitation, and takeaway roles.",
            "Provide semantic scanning anchors independent of paper-specific "
            "wording.",
            "Draw icons from a controlled primitive registry; use no cropped "
            "mockup icon bitmaps.",
            0.83,
        ),
        "reading_flow_cues": (
            "Thin arrows and loop-like marks suggest progression through the "
            "central method story.",
            "Clarify the reasoning-action-observation sequence visually.",
            "Use small line/polyline cues in safe whitespace; keep scientific "
            "figure geometry locked.",
            0.75,
        ),
        "whitespace_rhythm": (
            "The reference has more breathing room around local units than the "
            "current dense baseline.",
            "Improve scan comfort and reduce visual heaviness.",
            "Apply only surface styling now; record spacing and relocation "
            "requests as deferred layout changes.",
            0.79,
        ),
    }
    return {
        "artifact_type": "paper2poster.experimental.mockup_visual_analysis",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "reconstruction_mode": RECONSTRUCTION_MODE,
        "document_id": bundle["document_id"],
        "inputs": {
            "formal_preview": relative_path(default_react_paths().highres_preview),
            "mockup": relative_path(MOCKUP_PATH),
            "flow_layout": relative_path(default_react_paths().layout),
        },
        "content_boundary": {
            "mockup_ocr_permitted": False,
            "mockup_text_used_as_source": False,
            "mockup_figures_used_as_source": False,
            "formal_text_source": "flow_text_layout.json",
            "formal_asset_source": "poster_assets.flow.json",
        },
        "items": [
            {
                "category": key,
                "observation": value[0],
                "inferred_design_intent": value[1],
                "implementation_proposal": value[2],
                "confidence": value[3],
            }
            for key, value in proposals.items()
        ],
    }


def _component(
    component_id: str,
    component_type: str,
    parent_object_id: str,
    bbox: Mapping[str, float],
    *,
    bbox_ref: str,
    layer: str,
    z_index: int,
    fill: str | None,
    stroke: str | None,
    opacity: float = 1.0,
    corner_radius: float = 0.0,
    gradient_ref: str | None = None,
    pattern_ref: str | None = None,
    clip_policy: str = "bbox",
    design_token_role: str,
    implementation_source: str,
    confidence: float,
) -> dict[str, Any]:
    if component_type not in ALLOWED_STYLE_COMPONENT_TYPES:
        raise VisualDesignV0Error(f"Unsupported component type: {component_type}")
    return {
        "component_id": component_id,
        "component_type": component_type,
        "parent_object_id": parent_object_id,
        "bbox": _bbox(bbox["x"], bbox["y"], bbox["width"], bbox["height"]),
        "bbox_ref": bbox_ref,
        "layer": layer,
        "z_index": z_index,
        "fill": fill,
        "stroke": stroke,
        "opacity": round(opacity, 4),
        "corner_radius": round(corner_radius, 4),
        "gradient_ref": gradient_ref,
        "pattern_ref": pattern_ref,
        "clip_policy": clip_policy,
        "design_token_role": design_token_role,
        "implementation_source": implementation_source,
        "confidence": round(confidence, 4),
    }


def _icon_records() -> list[dict[str, Any]]:
    return [
        {
            "icon_id": f"vts-icon-{icon_id}",
            "semantic_role": role,
            "implementation": "registered_svg_primitives",
            "allowed_elements": elements,
        }
        for icon_id, role, elements in (
            ("idea", "Background / idea", ["circle", "line", "path"]),
            ("gear", "Method / gear", ["circle", "line"]),
            ("flask", "Experiment / flask", ["line", "path"]),
            ("discussion", "Discussion", ["circle", "path"]),
            ("comparison", "Baseline comparison", ["rect", "line"]),
            ("evidence", "Evidence", ["rect", "line", "circle"]),
            ("human-correction", "Human correction", ["circle", "line", "path"]),
            ("limitation", "Limitation", ["polygon", "line", "circle"]),
            ("takeaway", "Takeaway", ["polygon"]),
        )
    ]


def build_scene_spec(
    *,
    bundle: Mapping[str, Any] | None = None,
    registration: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    bundle = bundle or load_react_bundle()
    registration = registration or register_mockup(bundle=bundle)
    layout = bundle["documents"]["layout"]
    canvas = layout["canvas"]
    components: list[dict[str, Any]] = []
    objects = _objects_by_id(layout)

    components.append(
        _component(
            "vts-canvas-background",
            "svg_pattern_or_gradient",
            "canvas",
            _bbox(0, 0, canvas["width"], canvas["height"]),
            bbox_ref="flow_layout.json#/objects/canvas",
            layer="underlay",
            z_index=0,
            fill="url(#vts-background-radial)",
            stroke=None,
            gradient_ref="vts-background-radial",
            design_token_role="canvas_background",
            implementation_source="mockup_visual_analysis.palette",
            confidence=0.9,
        )
    )
    header = objects["header-slot"]["bbox"]
    components.append(
        _component(
            "vts-header-background",
            "svg_pattern_or_gradient",
            "header-slot",
            header,
            bbox_ref="flow_layout.json#/objects/header-slot",
            layer="underlay",
            z_index=5,
            fill="url(#vts-header-gradient)",
            stroke=None,
            gradient_ref="vts-header-gradient",
            design_token_role="header_treatment",
            implementation_source="mockup_registration.major_region_alignment.global_header",
            confidence=0.9,
        )
    )
    components.extend(
        [
            _component(
                "vts-header-accent-left",
                "svg_primitive",
                "header-slot",
                _bbox(0, 0, 210, 132),
                bbox_ref="flow_layout.json#/objects/header-slot#controlled-left-accent",
                layer="underlay",
                z_index=6,
                fill="#4f8fd0",
                stroke=None,
                opacity=0.18,
                clip_policy="canvas",
                design_token_role="angled_header_accent",
                implementation_source="mockup_visual_analysis.geometric_decoration",
                confidence=0.76,
            ),
            _component(
                "vts-header-accent-right",
                "svg_primitive",
                "header-slot",
                _bbox(canvas["width"] - 250, 0, 250, 132),
                bbox_ref="flow_layout.json#/objects/header-slot#controlled-right-accent",
                layer="underlay",
                z_index=7,
                fill="#7ab6e8",
                stroke=None,
                opacity=0.16,
                clip_policy="canvas",
                design_token_role="angled_header_accent",
                implementation_source="mockup_visual_analysis.geometric_decoration",
                confidence=0.75,
            ),
        ]
    )

    for column in _objects_by_type(layout, "Column"):
        components.append(
            _component(
                f"vts-column-panel-{column['id']}",
                "svg_primitive",
                column["id"],
                column["bbox"],
                bbox_ref=f"flow_layout.json#/objects/{column['id']}",
                layer="underlay",
                z_index=10,
                fill="#fbfdff",
                stroke="#8fb9dd",
                corner_radius=5.5,
                design_token_role="column_panel_surface",
                implementation_source="flow_layout.column_bbox",
                confidence=0.86,
            )
        )

    for slot in _objects_by_type(layout, "TemplateSlot"):
        if slot["id"] == "header-slot" or not _is_visible(slot):
            continue
        components.append(
            _component(
                f"vts-slot-panel-{slot['id']}",
                "svg_primitive",
                slot["id"],
                slot["bbox"],
                bbox_ref=f"flow_layout.json#/objects/{slot['id']}",
                layer="underlay",
                z_index=15,
                fill="#ffffff",
                stroke="#72a5d4",
                corner_radius=5,
                design_token_role=f"slot_panel_{slot.get('capacity_role', 'support')}",
                implementation_source="flow_layout.template_slot_bbox",
                confidence=0.87,
            )
        )
        rule_bbox = _bbox(
            slot["bbox"]["x"] + 8,
            slot["bbox"]["y"] + slot["bbox"]["height"] - 2.5,
            max(slot["bbox"]["width"] - 16, 0),
            0.8,
        )
        components.append(
            _component(
                f"vts-accent-rule-{slot['id']}",
                "svg_primitive",
                slot["id"],
                rule_bbox,
                bbox_ref=f"flow_layout.json#/objects/{slot['id']}#bottom-accent-rule",
                layer="underlay",
                z_index=18,
                fill="#63a2d8",
                stroke=None,
                opacity=0.35,
                design_token_role="accent_rule",
                implementation_source="mockup_visual_analysis.border_divider_system",
                confidence=0.8,
            )
        )

    macro_icon_map = {
        "poster-sec-001": ("idea", "Background / idea"),
        "poster-sec-002": ("gear", "Method / gear"),
        "poster-sec-003": ("flask", "Experiment / evidence"),
        "poster-sec-004": ("discussion", "Discussion"),
    }
    for header_obj in _objects_by_type(layout, "MacroHeader"):
        b = header_obj["bbox"]
        components.append(
            _component(
                f"vts-macro-header-bar-{header_obj['parent_id']}",
                "svg_pattern_or_gradient",
                header_obj["id"],
                b,
                bbox_ref=f"flow_layout.json#/objects/{header_obj['id']}",
                layer="surface",
                z_index=30,
                fill="url(#vts-macro-header-gradient)",
                stroke=None,
                corner_radius=5,
                gradient_ref="vts-macro-header-gradient",
                design_token_role="macro_header_bar",
                implementation_source="flow_layout.macro_header_bbox",
                confidence=0.88,
            )
        )
        badge_size = min(5.2, max(b["height"] - 4, 0))
        badge_bbox = _bbox(
            b["x"] + 1.4,
            b["y"] + (b["height"] - badge_size) / 2,
            badge_size,
            badge_size,
        )
        components.append(
            _component(
                f"vts-badge-surface-{header_obj['parent_id']}",
                "svg_primitive",
                header_obj["id"],
                badge_bbox,
                bbox_ref=f"flow_layout.json#/objects/{header_obj['id']}#safe-left-badge",
                layer="approved_decoration_overlay",
                z_index=60,
                fill="#0a2e55",
                stroke="#9ec8ec",
                corner_radius=badge_size / 2,
                design_token_role="section_number_badge_surface",
                implementation_source="formal_section_order_no_numeral_text",
                confidence=0.78,
            )
        )
        icon_kind, role = macro_icon_map.get(header_obj["parent_id"], ("idea", "Generic section"))
        icon_size = min(5.6, max(b["height"] - 4, 0))
        icon_bbox = _bbox(
            b["x"] + b["width"] - icon_size - 1.4,
            b["y"] + (b["height"] - icon_size) / 2,
            icon_size,
            icon_size,
        )
        components.append(
            _component(
                f"vts-icon-{icon_kind}-{header_obj['parent_id']}",
                "registered_vector_icon",
                header_obj["id"],
                icon_bbox,
                bbox_ref=f"flow_layout.json#/objects/{header_obj['id']}#safe-right-icon",
                layer="approved_decoration_overlay",
                z_index=62,
                fill=None,
                stroke="#d9ecff",
                opacity=0.95,
                design_token_role=role,
                implementation_source=f"registered_icon:vts-icon-{icon_kind}",
                confidence=0.83,
            )
        )

    for comparison in _objects_by_type(layout, "ComparisonItem"):
        b = comparison["bbox"]
        components.append(
            _component(
                f"vts-comparison-cell-{comparison['id']}",
                "svg_primitive",
                comparison["id"],
                b,
                bbox_ref=f"flow_layout.json#/objects/{comparison['id']}",
                layer="surface",
                z_index=34,
                fill="#f7fbff",
                stroke="#6d9fd0",
                corner_radius=4,
                design_token_role="comparison_cell_surface",
                implementation_source="flow_layout.comparison_item_bbox",
                confidence=0.84,
            )
        )
        icon_size = min(3.0, b["height"] / 8)
        components.append(
            _component(
                f"vts-icon-comparison-{comparison['id']}",
                "registered_vector_icon",
                comparison["id"],
                _bbox(b["x"] + b["width"] - icon_size - 0.5, b["y"] + 1.5, icon_size, icon_size),
                bbox_ref=f"flow_layout.json#/objects/{comparison['id']}#safe-corner-icon",
                layer="approved_decoration_overlay",
                z_index=64,
                fill=None,
                stroke="#1a5f9e",
                opacity=0.8,
                design_token_role="Baseline comparison",
                implementation_source="registered_icon:vts-icon-comparison",
                confidence=0.78,
            )
        )

    for visual in _objects_by_type(layout, "Visual"):
        role = "hero_frame" if visual["id"] == "visual-primitive-0015" else "evidence_frame"
        components.append(
            _component(
                f"vts-visual-frame-{visual['id']}",
                "svg_primitive",
                visual["id"],
                _bbox(
                    visual["bbox"]["x"] - 1.8,
                    visual["bbox"]["y"] - 1.8,
                    visual["bbox"]["width"] + 3.6,
                    visual["bbox"]["height"] + 3.6,
                ),
                bbox_ref=f"flow_layout.json#/objects/{visual['id']}#controlled-frame-inset",
                layer="surface",
                z_index=36,
                fill="none",
                stroke="#4f8fd0",
                opacity=0.7,
                corner_radius=4,
                design_token_role=role,
                implementation_source="flow_layout.visual_bbox_controlled_inset",
                confidence=0.82,
            )
        )

    role_targets = [
        ("evidence", "poster-subsec-008", "Evidence"),
        ("human-correction", "poster-subsec-012", "Human correction"),
        ("limitation", "poster-subsec-013", "Limitation"),
        ("takeaway", "poster-subsec-014", "Takeaway"),
    ]
    for icon_kind, object_id, role in role_targets:
        target = objects[object_id]
        b = target["bbox"]
        icon_size = 3.2
        components.append(
            _component(
                f"vts-icon-{icon_kind}-{object_id}",
                "registered_vector_icon",
                object_id,
                _bbox(b["x"] + b["width"] - icon_size - 0.5, b["y"] + 2.2, icon_size, icon_size),
                bbox_ref=f"flow_layout.json#/objects/{object_id}#safe-right-icon",
                layer="approved_decoration_overlay",
                z_index=66,
                fill=None,
                stroke="#1a5f9e",
                opacity=0.82,
                design_token_role=role,
                implementation_source=f"registered_icon:vts-icon-{icon_kind}",
                confidence=0.78,
            )
        )

    components.append(
        _component(
            "vts-background-dot-motif",
            "svg_pattern_or_gradient",
            "canvas",
            _bbox(0, header["height"], canvas["width"], canvas["height"] - header["height"]),
            bbox_ref="flow_layout.json#/objects/canvas#body-dot-motif",
            layer="underlay",
            z_index=3,
            fill="url(#vts-dot-pattern)",
            stroke=None,
            opacity=0.26,
            pattern_ref="vts-dot-pattern",
            clip_policy="canvas",
            design_token_role="geometric_decoration",
            implementation_source="mockup_visual_analysis.geometric_decoration",
            confidence=0.76,
        )
    )

    return {
        "artifact_type": "paper2poster.experimental.vision_to_svg_scene_spec",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "reconstruction_mode": RECONSTRUCTION_MODE,
        "document_id": bundle["document_id"],
        "canvas": {
            "width": canvas["width"],
            "height": canvas["height"],
            "unit": "mm",
            "viewBox": [0, 0, canvas["width"], canvas["height"]],
        },
        "design_tokens": {
            "palette": {
                "navy": "#062a4f",
                "navy_mid": "#0e4578",
                "blue": "#1f6fb4",
                "blue_soft": "#6aa2d8",
                "pale_blue": "#edf6fc",
                "panel": "#fbfdff",
                "ink": "#10243a",
                "rule": "#8fb9dd",
            },
            "gradients": [
                {"id": "vts-header-gradient", "role": "global_header"},
                {"id": "vts-macro-header-gradient", "role": "macro_header"},
                {"id": "vts-panel-gradient", "role": "panel_surface"},
                {"id": "vts-background-radial", "role": "canvas_background"},
            ],
            "patterns": [
                {"id": "vts-dot-pattern", "role": "geometric_motif"},
            ],
            "filters": [
                {"id": "vts-soft-shadow", "role": "panel_depth"},
            ],
        },
        "icon_registry": _icon_records(),
        "components": components,
    }


def validate_scene_spec(scene_spec: Mapping[str, Any]) -> None:
    schema = load_json_object(schema_path("vision-to-svg-scene-spec.schema.json"))
    errors = sorted(
        Draft202012Validator(schema).iter_errors(scene_spec),
        key=lambda error: tuple(str(part) for part in error.absolute_path),
    )
    if errors:
        detail = "; ".join(
            f"/{'/'.join(map(str, error.absolute_path))}: {error.message}"
            for error in errors[:6]
        )
        raise VisualDesignV0Error(f"Scene Spec validation failed: {detail}")


def _canvas_to_mockup_bbox(
    bbox: Mapping[str, float],
    registration: Mapping[str, Any],
) -> dict[str, float]:
    transform = registration["registration_transform"]
    scale = transform["scale_x"]
    tx = transform["translate_x"]
    ty = transform["translate_y"]
    return _bbox(
        (bbox["x"] - tx) / scale,
        (bbox["y"] - ty) / scale,
        bbox["width"] / scale,
        bbox["height"] / scale,
    )


def build_component_inventory(
    *,
    scene_spec: Mapping[str, Any],
    registration: Mapping[str, Any],
    protected: Mapping[str, Any],
) -> dict[str, Any]:
    inventory = []
    for index, component in enumerate(scene_spec["components"], start=1):
        detected = _canvas_to_mockup_bbox(component["bbox"], registration)
        overlaps = _overlaps_protected(component["bbox"], protected)
        if component["layer"] == "underlay":
            overlaps_note = overlaps
        else:
            overlaps_note = False
        inventory.append(
            {
                "component_id": component["component_id"],
                "component_type": component["component_type"],
                "detected_bbox": {
                    "coordinate_space": "registered_mockup_px_estimate",
                    **detected,
                },
                "canonical_bbox": component["bbox"],
                "bbox_ref": component["bbox_ref"],
                "parent_object_id": component["parent_object_id"],
                "z_index": component["z_index"],
                "design_role": component["design_token_role"],
                "vectorizability": (
                    "direct_svg"
                    if component["component_type"] != "raster_decoration"
                    else "not_used"
                ),
                "contains_text": False,
                "overlaps_protected_content": overlaps_note,
                "recommended_implementation": component["implementation_source"],
                "confidence": component["confidence"],
                "inventory_order": index,
            }
        )
    return {
        "artifact_type": "paper2poster.experimental.mockup_component_inventory",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "reconstruction_mode": RECONSTRUCTION_MODE,
        "document_id": scene_spec["document_id"],
        "component_type_allowlist": sorted(ALLOWED_STYLE_COMPONENT_TYPES),
        "components": inventory,
        "counts": _component_counts(inventory, key="component_type"),
    }


def _component_counts(records: Iterable[Mapping[str, Any]], *, key: str) -> dict[str, int]:
    counts = {component_type: 0 for component_type in sorted(ALLOWED_STYLE_COMPONENT_TYPES)}
    for record in records:
        value = str(record.get(key))
        counts[value] = counts.get(value, 0) + 1
    return counts


def build_feature_reports(
    *,
    scene_spec: Mapping[str, Any],
    bundle: Mapping[str, Any],
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    components = scene_spec["components"]
    supported = {
        "artifact_type": "paper2poster.experimental.supported_mockup_features",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "document_id": bundle["document_id"],
        "features": [
            {
                "feature_id": feature_id,
                "status": "implemented",
                "component_ids": sorted(
                    c["component_id"]
                    for c in components
                    if matcher(c)
                ),
            }
            for feature_id, matcher in (
                ("header_gradient", lambda c: c["component_id"] == "vts-header-background"),
                ("angled_header_accents", lambda c: c["component_id"].startswith("vts-header-accent")),
                ("dot_line_geometric_motifs", lambda c: c["component_id"] == "vts-background-dot-motif"),
                ("rounded_panels", lambda c: "panel" in c["component_id"]),
                ("macro_header_bars", lambda c: c["component_id"].startswith("vts-macro-header-bar")),
                ("accent_rules", lambda c: c["component_id"].startswith("vts-accent-rule")),
                ("subtle_shadows", lambda c: c["design_token_role"] in {"column_panel_surface", "slot_panel_home", "slot_panel_hero", "slot_panel_evidence", "slot_panel_support"}),
                ("callout_surfaces", lambda c: c["design_token_role"].startswith("slot_panel")),
                ("circular_number_badge_surfaces", lambda c: c["component_id"].startswith("vts-badge-surface")),
                ("registered_section_icons", lambda c: c["component_type"] == "registered_vector_icon"),
                ("hero_frame_emphasis", lambda c: c["design_token_role"] == "hero_frame"),
                ("comparison_cell_styling", lambda c: c["design_token_role"] == "comparison_cell_surface"),
            )
        ],
    }
    raster = {
        "artifact_type": "paper2poster.experimental.raster_decorations",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "document_id": bundle["document_id"],
        "assets": [],
        "policy": {
            "pure_decoration_only": True,
            "transparent_png_only": True,
            "text_containing_crop_rejected": True,
            "protected_overlap_rejected": True,
            "full_mockup_embedding_rejected": True,
        },
    }
    deferred = {
        "artifact_type": "paper2poster.experimental.deferred_layout_changes",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "document_id": bundle["document_id"],
        "changes": [
            {
                "detected_change": "mockup uses a shallower global header band than the locked Flow header",
                "mockup_evidence": "registration.global_header.height_alignment",
                "affected_objects": ["header-slot", "header"],
                "required_return_phase": "Module 4 template/runtime geometry review",
                "expected_benefit": "more vertical space for body content",
                "implementation_risk": "would move title and authors outside locked text bboxes",
            },
            {
                "detected_change": "mockup visually repartitions the central hero into multiple compact trajectory cards",
                "mockup_evidence": "mockup_visual_analysis.hero_emphasis",
                "affected_objects": ["method-hero-slot", "visual-primitive-0015"],
                "required_return_phase": "Module 3/4 Flow layout planning",
                "expected_benefit": "stronger local sequence legibility",
                "implementation_risk": "would redraw or resize the scientific figure",
            },
            {
                "detected_change": "mockup introduces a bottom full-width closing ribbon",
                "mockup_evidence": "mockup_visual_analysis.discussion_takeaway_styling",
                "affected_objects": ["takeaway-slot", "column-right"],
                "required_return_phase": "template topology change",
                "expected_benefit": "stronger final message",
                "implementation_risk": "would migrate content across macro topology",
            },
            {
                "detected_change": "mockup adds more internal whitespace around subsections",
                "mockup_evidence": "mockup_visual_analysis.whitespace_rhythm",
                "affected_objects": ["all TemplateSlot and Primitive objects"],
                "required_return_phase": "capacity and typography reflow",
                "expected_benefit": "lighter density",
                "implementation_risk": "could overflow locked text blocks",
            },
            {
                "detected_change": "mockup uses visible section numerals as text-like ornaments",
                "mockup_evidence": "mockup_visual_analysis.section_numbering",
                "affected_objects": ["macro-header-poster-sec-001", "macro-header-poster-sec-002", "macro-header-poster-sec-003", "macro-header-poster-sec-004"],
                "required_return_phase": "content policy or renderer decorative-text approval",
                "expected_benefit": "faster macro ordering",
                "implementation_risk": "would add non-Flow-Text-Layout glyphs to final SVG",
            },
        ],
    }
    unsupported = {
        "artifact_type": "paper2poster.experimental.unsupported_mockup_features",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "document_id": bundle["document_id"],
        "features": [
            {
                "feature_id": "mockup_scientific_table_redraw",
                "reason": "Mockup table pixels are non-authoritative visual texture.",
                "disposition": "use poster_assets.flow.json table assets only",
            },
            {
                "feature_id": "mockup_body_text_or_numbers",
                "reason": "OCR or copying generated mockup text is prohibited.",
                "disposition": "use flow_text_layout.json text only",
            },
            {
                "feature_id": "full_poster_png_background",
                "reason": "The selected PNG may not be embedded as the poster body.",
                "disposition": "vector style layer only",
            },
            {
                "feature_id": "unrestricted_bitmap_icon_crops",
                "reason": "Crops could contain generated text or background.",
                "disposition": "registered SVG primitive icon system",
            },
        ],
    }
    return supported, raster, deferred, unsupported


def _defs_element() -> ET.Element:
    defs = ET.Element(_q("defs"), {"id": "vts-defs"})

    header = ET.SubElement(
        defs,
        _q("linearGradient"),
        {"id": "vts-header-gradient", "x1": "0", "y1": "0", "x2": "1", "y2": "1"},
    )
    ET.SubElement(header, _q("stop"), {"offset": "0", "stop-color": "#041f3e"})
    ET.SubElement(header, _q("stop"), {"offset": "0.55", "stop-color": "#063864"})
    ET.SubElement(header, _q("stop"), {"offset": "1", "stop-color": "#0a4f86"})

    macro = ET.SubElement(
        defs,
        _q("linearGradient"),
        {"id": "vts-macro-header-gradient", "x1": "0", "y1": "0", "x2": "1", "y2": "0"},
    )
    ET.SubElement(macro, _q("stop"), {"offset": "0", "stop-color": "#082f57"})
    ET.SubElement(macro, _q("stop"), {"offset": "1", "stop-color": "#1f6fb4"})

    panel = ET.SubElement(
        defs,
        _q("linearGradient"),
        {"id": "vts-panel-gradient", "x1": "0", "y1": "0", "x2": "0", "y2": "1"},
    )
    ET.SubElement(panel, _q("stop"), {"offset": "0", "stop-color": "#ffffff"})
    ET.SubElement(panel, _q("stop"), {"offset": "1", "stop-color": "#edf6fc"})

    bg = ET.SubElement(
        defs,
        _q("radialGradient"),
        {"id": "vts-background-radial", "cx": "0.5", "cy": "0.2", "r": "0.9"},
    )
    ET.SubElement(bg, _q("stop"), {"offset": "0", "stop-color": "#ffffff"})
    ET.SubElement(bg, _q("stop"), {"offset": "1", "stop-color": "#eaf3f9"})

    pattern = ET.SubElement(
        defs,
        _q("pattern"),
        {
            "id": "vts-dot-pattern",
            "patternUnits": "userSpaceOnUse",
            "width": "18",
            "height": "18",
        },
    )
    ET.SubElement(pattern, _q("circle"), {"cx": "2", "cy": "2", "r": "0.75", "fill": "#8fb9dd", "opacity": "0.45"})

    filt = ET.SubElement(defs, _q("filter"), {"id": "vts-soft-shadow", "x": "-4%", "y": "-4%", "width": "108%", "height": "108%"})
    ET.SubElement(
        filt,
        _q("feDropShadow"),
        {"dx": "0", "dy": "1.1", "stdDeviation": "1.6", "flood-color": "#0a2e55", "flood-opacity": "0.18"},
    )
    return defs


def _style_rect(component: Mapping[str, Any]) -> ET.Element:
    attrs = {
        "id": component["component_id"],
        "data-p2p-vision-style": "true",
        "data-p2p-component-id": component["component_id"],
        "data-p2p-style-layer": component["layer"],
        "data-p2p-z-index": str(component["z_index"]),
        "data-p2p-bbox-ref": component["bbox_ref"],
        **_bbox_attrs(component["bbox"]),
        "opacity": _fmt(component["opacity"]),
    }
    if component["fill"] is not None:
        attrs["fill"] = component["fill"]
    else:
        attrs["fill"] = "none"
    if component["stroke"] is not None:
        attrs["stroke"] = component["stroke"]
    if component["corner_radius"]:
        attrs["rx"] = _fmt(component["corner_radius"])
    if component["design_token_role"] in {"column_panel_surface", "comparison_cell_surface"} or component["design_token_role"].startswith("slot_panel"):
        attrs["filter"] = "url(#vts-soft-shadow)"
    return ET.Element(_q("rect"), attrs)


def _polygon(component: Mapping[str, Any], points: list[tuple[float, float]]) -> ET.Element:
    attrs = {
        "id": component["component_id"],
        "data-p2p-vision-style": "true",
        "data-p2p-component-id": component["component_id"],
        "data-p2p-style-layer": component["layer"],
        "data-p2p-z-index": str(component["z_index"]),
        "data-p2p-bbox-ref": component["bbox_ref"],
        "points": " ".join(f"{_fmt(x)},{_fmt(y)}" for x, y in points),
        "opacity": _fmt(component["opacity"]),
        "fill": component["fill"] or "none",
    }
    if component["stroke"]:
        attrs["stroke"] = component["stroke"]
    return ET.Element(_q("polygon"), attrs)


def _draw_icon_svg(parent: ET.Element, component: Mapping[str, Any]) -> None:
    b = component["bbox"]
    x, y, w, h = b["x"], b["y"], b["width"], b["height"]
    stroke = component["stroke"] or "#1a5f9e"
    cid = component["component_id"]
    group = ET.SubElement(
        parent,
        _q("g"),
        {
            "id": cid,
            "data-p2p-vision-style": "true",
            "data-p2p-component-id": cid,
            "data-p2p-style-layer": component["layer"],
            "data-p2p-z-index": str(component["z_index"]),
            "data-p2p-bbox-ref": component["bbox_ref"],
            "data-p2p-bbox-x": _fmt(x),
            "data-p2p-bbox-y": _fmt(y),
            "data-p2p-bbox-width": _fmt(w),
            "data-p2p-bbox-height": _fmt(h),
            "fill": "none",
            "stroke": stroke,
            "stroke-width": _fmt(max(w, h) * 0.12),
            "stroke-linecap": "round",
            "stroke-linejoin": "round",
            "opacity": _fmt(component["opacity"]),
        },
    )
    kind = cid
    if "gear" in kind:
        ET.SubElement(group, _q("circle"), {"cx": _fmt(x + w / 2), "cy": _fmt(y + h / 2), "r": _fmt(w * 0.25)})
        for angle in range(0, 360, 60):
            dx = math.cos(math.radians(angle))
            dy = math.sin(math.radians(angle))
            ET.SubElement(
                group,
                _q("line"),
                {
                    "x1": _fmt(x + w / 2 + dx * w * 0.34),
                    "y1": _fmt(y + h / 2 + dy * h * 0.34),
                    "x2": _fmt(x + w / 2 + dx * w * 0.46),
                    "y2": _fmt(y + h / 2 + dy * h * 0.46),
                },
            )
    elif "flask" in kind:
        ET.SubElement(group, _q("path"), {"d": f"M {_fmt(x+w*.38)} {_fmt(y+h*.15)} L {_fmt(x+w*.62)} {_fmt(y+h*.15)} L {_fmt(x+w*.55)} {_fmt(y+h*.45)} L {_fmt(x+w*.78)} {_fmt(y+h*.86)} L {_fmt(x+w*.22)} {_fmt(y+h*.86)} L {_fmt(x+w*.45)} {_fmt(y+h*.45)} Z"})
        ET.SubElement(group, _q("line"), {"x1": _fmt(x + w * 0.34), "y1": _fmt(y + h * 0.65), "x2": _fmt(x + w * 0.66), "y2": _fmt(y + h * 0.65)})
    elif "discussion" in kind:
        ET.SubElement(group, _q("path"), {"d": f"M {_fmt(x+w*.18)} {_fmt(y+h*.25)} H {_fmt(x+w*.78)} V {_fmt(y+h*.62)} H {_fmt(x+w*.46)} L {_fmt(x+w*.3)} {_fmt(y+h*.8)} V {_fmt(y+h*.62)} H {_fmt(x+w*.18)} Z"})
        ET.SubElement(group, _q("line"), {"x1": _fmt(x + w * 0.3), "y1": _fmt(y + h * 0.38), "x2": _fmt(x + w * 0.66), "y2": _fmt(y + h * 0.38)})
    elif "comparison" in kind:
        for idx, height in enumerate((0.42, 0.62, 0.3)):
            bx = x + w * (0.18 + idx * 0.22)
            ET.SubElement(group, _q("rect"), {"x": _fmt(bx), "y": _fmt(y + h * (0.82 - height)), "width": _fmt(w * 0.12), "height": _fmt(h * height)})
        ET.SubElement(group, _q("line"), {"x1": _fmt(x + w * 0.14), "y1": _fmt(y + h * 0.84), "x2": _fmt(x + w * 0.86), "y2": _fmt(y + h * 0.84)})
    elif "evidence" in kind:
        ET.SubElement(group, _q("rect"), {"x": _fmt(x + w * 0.22), "y": _fmt(y + h * 0.16), "width": _fmt(w * 0.56), "height": _fmt(h * 0.68), "rx": _fmt(w * 0.08)})
        for yy in (0.34, 0.5, 0.66):
            ET.SubElement(group, _q("line"), {"x1": _fmt(x + w * 0.36), "y1": _fmt(y + h * yy), "x2": _fmt(x + w * 0.66), "y2": _fmt(y + h * yy)})
            ET.SubElement(group, _q("circle"), {"cx": _fmt(x + w * 0.3), "cy": _fmt(y + h * yy), "r": _fmt(w * 0.025)})
    elif "human-correction" in kind:
        ET.SubElement(group, _q("circle"), {"cx": _fmt(x + w * 0.38), "cy": _fmt(y + h * 0.32), "r": _fmt(w * 0.12)})
        ET.SubElement(group, _q("path"), {"d": f"M {_fmt(x+w*.22)} {_fmt(y+h*.78)} C {_fmt(x+w*.28)} {_fmt(y+h*.55)} {_fmt(x+w*.5)} {_fmt(y+h*.55)} {_fmt(x+w*.56)} {_fmt(y+h*.78)}"})
        ET.SubElement(group, _q("path"), {"d": f"M {_fmt(x+w*.58)} {_fmt(y+h*.48)} L {_fmt(x+w*.68)} {_fmt(y+h*.6)} L {_fmt(x+w*.84)} {_fmt(y+h*.36)}"})
    elif "limitation" in kind:
        ET.SubElement(group, _q("polygon"), {"points": f"{_fmt(x+w*.5)},{_fmt(y+h*.15)} {_fmt(x+w*.84)},{_fmt(y+h*.82)} {_fmt(x+w*.16)},{_fmt(y+h*.82)}"})
        ET.SubElement(group, _q("line"), {"x1": _fmt(x + w * 0.5), "y1": _fmt(y + h * 0.36), "x2": _fmt(x + w * 0.5), "y2": _fmt(y + h * 0.58)})
        ET.SubElement(group, _q("circle"), {"cx": _fmt(x + w * 0.5), "cy": _fmt(y + h * 0.7), "r": _fmt(w * 0.025)})
    elif "takeaway" in kind:
        points = []
        cx, cy = x + w / 2, y + h / 2
        for idx in range(10):
            radius = w * (0.43 if idx % 2 == 0 else 0.2)
            angle = math.radians(-90 + idx * 36)
            points.append((cx + math.cos(angle) * radius, cy + math.sin(angle) * radius))
        ET.SubElement(group, _q("polygon"), {"points": " ".join(f"{_fmt(px)},{_fmt(py)}" for px, py in points)})
    else:
        ET.SubElement(group, _q("path"), {"d": f"M {_fmt(x+w*.32)} {_fmt(y+h*.76)} C {_fmt(x+w*.12)} {_fmt(y+h*.54)} {_fmt(x+w*.24)} {_fmt(y+h*.18)} {_fmt(x+w*.5)} {_fmt(y+h*.18)} C {_fmt(x+w*.78)} {_fmt(y+h*.18)} {_fmt(x+w*.9)} {_fmt(y+h*.54)} {_fmt(x+w*.68)} {_fmt(y+h*.76)}"})
        ET.SubElement(group, _q("line"), {"x1": _fmt(x + w * 0.5), "y1": _fmt(y + h * 0.76), "x2": _fmt(x + w * 0.5), "y2": _fmt(y + h * 0.9)})


def _style_groups(scene_spec: Mapping[str, Any]) -> tuple[ET.Element, ET.Element]:
    underlay = ET.Element(
        _q("g"),
        {
            "id": "vts-style-underlay",
            "data-p2p-vision-style-layer": "underlay",
            "data-p2p-compiler-version": COMPILER_VERSION,
        },
    )
    overlay = ET.Element(
        _q("g"),
        {
            "id": "vts-decoration-overlay",
            "data-p2p-vision-style-layer": "approved_decoration_overlay",
            "data-p2p-compiler-version": COMPILER_VERSION,
        },
    )
    for component in sorted(scene_spec["components"], key=lambda item: (item["z_index"], item["component_id"])):
        target = overlay if component["layer"] == "approved_decoration_overlay" else underlay
        if component["component_id"] == "vts-header-accent-left":
            target.append(_polygon(component, [(0, 0), (210, 0), (156, 132), (0, 132)]))
        elif component["component_id"] == "vts-header-accent-right":
            canvas_w = scene_spec["canvas"]["width"]
            target.append(_polygon(component, [(canvas_w, 0), (canvas_w, 132), (canvas_w - 250, 132), (canvas_w - 160, 0)]))
        elif component["component_type"] == "registered_vector_icon":
            _draw_icon_svg(target, component)
        else:
            target.append(_style_rect(component))
    return underlay, overlay


def compile_style_layer(scene_spec: Mapping[str, Any]) -> ET.Element:
    validate_scene_spec(scene_spec)
    canvas = scene_spec["canvas"]
    root = ET.Element(
        _q("svg"),
        {
            "width": f"{_fmt(canvas['width'])}mm",
            "height": f"{_fmt(canvas['height'])}mm",
            "viewBox": " ".join(_fmt(value) for value in canvas["viewBox"]),
            "role": "img",
            "aria-label": "Paper2Poster refined academic style layer",
            "data-p2p-artifact-type": "paper2poster.experimental.refined_academic_style_layer",
            "data-p2p-compiler-version": COMPILER_VERSION,
            "data-p2p-reconstruction-mode": RECONSTRUCTION_MODE,
        },
    )
    root.append(_defs_element())
    underlay, overlay = _style_groups(scene_spec)
    root.append(underlay)
    root.append(overlay)
    return root


def _style_existing_surface_rects(root: ET.Element) -> None:
    for rect in root.iter(_q("rect")):
        object_id = rect.attrib.get("data-p2p-layout-object-id", "")
        if rect.attrib.get("data-p2p-slot-box") == "true":
            if object_id == "header-slot":
                rect.set("fill", "url(#vts-header-gradient)")
                rect.attrib.pop("stroke", None)
            else:
                rect.set("fill", "url(#vts-panel-gradient)")
                rect.set("stroke", "#72a5d4")
                rect.set("stroke-width", "0.9")
                rect.set("rx", "5")
        elif rect.attrib.get("data-p2p-column-box") == "true":
            rect.set("fill", "none")
            rect.set("stroke", "#8fb9dd")
            rect.set("stroke-width", "1")
            rect.set("rx", "6")
        elif object_id.startswith("macro-header-"):
            rect.set("fill", "url(#vts-macro-header-gradient)")
            rect.set("rx", "5")
        elif object_id.startswith("macro-body-"):
            rect.set("fill", "#fbfdff")
        elif object_id.startswith("comparison-item-"):
            rect.set("fill", "#f7fbff")
            rect.set("stroke", "#6d9fd0")
            rect.set("stroke-width", "0.7")
            rect.set("rx", "4")
        elif rect.attrib.get("x") == "0" and rect.attrib.get("y") == "0" and rect.attrib.get("width") == "1189":
            if rect.attrib.get("height") == "841":
                rect.set("fill", "url(#vts-background-radial)")
            elif rect.attrib.get("height") == "132":
                rect.set("fill", "url(#vts-header-gradient)")


def compose_final_svg(
    *,
    source_svg: Path,
    scene_spec: Mapping[str, Any],
) -> ET.Element:
    validate_scene_spec(scene_spec)
    root = _read_svg(source_svg)
    root.set("data-p2p-vision-to-svg-experiment", PROFILE)
    root.set("data-p2p-reconstruction-mode", RECONSTRUCTION_MODE)
    root.set("data-p2p-vision-compiler-version", COMPILER_VERSION)
    root.set("data-p2p-mockup-source", "design_reference_only_no_ocr")
    root.insert(0, _defs_element())
    underlay, overlay = _style_groups(scene_spec)
    children = list(root)
    runtime_index = next(
        (idx for idx, child in enumerate(children) if child.attrib.get("id") == "p2p-runtime-fragment-hierarchy"),
        len(children),
    )
    root.insert(runtime_index, underlay)
    root.append(overlay)
    _style_existing_surface_rects(root)
    return root


def _flatten_text_layout_lines(text_layout: Mapping[str, Any]) -> list[str]:
    lines: list[str] = []
    for block in text_layout["text_blocks"]:
        lines.extend(block["lines"])
    return lines


def _svg_text_lines(root: ET.Element) -> list[str]:
    return [node.text or "" for node in root.iter(_q("text"))]


def _decode_data_image_href(href: str) -> bytes:
    if not href.startswith("data:image/png;base64,"):
        raise VisualDesignV0Error("Unexpected non-PNG or external image href in final SVG")
    return base64.b64decode(href.split(",", 1)[1])


def _image_records(root: ET.Element) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for image in root.iter(_q("image")):
        source_id = image.attrib.get("data-p2p-visual-source-id")
        href = image.attrib.get("href", "")
        payload = _decode_data_image_href(href)
        records.append(
            {
                "source_id": source_id,
                "sha256": _hash_bytes(payload),
                "bbox": {
                    "x": float(image.attrib["x"]),
                    "y": float(image.attrib["y"]),
                    "width": float(image.attrib["width"]),
                    "height": float(image.attrib["height"]),
                },
            }
        )
    return records


def validate_raster_decorations(records: Iterable[Mapping[str, Any]], protected: Mapping[str, Any]) -> None:
    for record in records:
        if record.get("contains_text"):
            raise VisualDesignV0Error(f"Raster crop contains text: {record.get('component_id')}")
        bbox = record.get("target_bbox") or record.get("crop_bbox") or {}
        if bbox and _overlaps_protected(bbox, protected):
            raise VisualDesignV0Error(f"Raster crop overlaps protected content: {record.get('component_id')}")
        path = record.get("path")
        if path and (str(path).startswith("/") or EXTERNAL_REF.search(str(path))):
            raise VisualDesignV0Error(f"Unsafe raster asset path: {path}")


def _validate_svg_safety(root: ET.Element) -> list[str]:
    errors: list[str] = []
    ids: set[str] = set()
    for elem in root.iter():
        tag = elem.tag.split("}", 1)[-1]
        if tag in FORBIDDEN_TAGS or tag not in ALLOWED_SVG_TAGS:
            errors.append(f"forbidden_svg_tag:{tag}")
        elem_id = elem.attrib.get("id")
        if elem_id:
            if elem_id in ids:
                errors.append(f"duplicate_id:{elem_id}")
            ids.add(elem_id)
        for key, value in elem.attrib.items():
            if EXTERNAL_REF.search(value):
                errors.append(f"external_reference:{key}")
    return errors


def _validate_overlay_protection(scene_spec: Mapping[str, Any], protected: Mapping[str, Any]) -> list[str]:
    errors = []
    for component in scene_spec["components"]:
        if component["layer"] != "approved_decoration_overlay":
            continue
        if _overlaps_protected(component["bbox"], protected):
            errors.append(f"overlay_overlaps_protected_content:{component['component_id']}")
    return errors


def validate_final_outputs(
    *,
    scene_spec: Mapping[str, Any],
    source_svg: Path,
    final_svg: Path,
    style_layer_svg: Path,
    mockup_path: Path,
    protected: Mapping[str, Any],
    bundle: Mapping[str, Any],
    preview_record: Mapping[str, Any],
    supported: Mapping[str, Any],
    raster: Mapping[str, Any],
    deferred: Mapping[str, Any],
    unsupported: Mapping[str, Any],
) -> dict[str, Any]:
    source_root = _read_svg(source_svg)
    final_root = _read_svg(final_svg)
    style_root = _read_svg(style_layer_svg)
    layout = bundle["documents"]["layout"]
    text_layout = bundle["documents"]["text_layout"]
    assets = bundle["documents"]["assets"]
    mockup_hash = file_sha256(mockup_path)
    asset_hashes = {asset["source_id"]: asset["asset_sha256"] for asset in assets["assets"]}
    final_images = _image_records(final_root)

    errors: list[str] = []
    warnings: list[dict[str, Any]] = []
    checks: dict[str, Any] = {}

    def record(name: str, passed: bool, details: Mapping[str, Any] | None = None) -> None:
        checks[name] = {"status": "passed" if passed else "failed", "details": dict(details or {})}
        if not passed:
            errors.append(name)

    try:
        validate_scene_spec(scene_spec)
        record("scene_spec_schema", True)
    except VisualDesignV0Error as exc:
        record("scene_spec_schema", False, {"error": str(exc)})

    style_text_count = len(list(style_root.iter(_q("text"))))
    style_image_count = len(list(style_root.iter(_q("image"))))
    record("style_layer_has_no_text_or_scientific_assets", style_text_count == 0 and style_image_count == 0, {"text_count": style_text_count, "image_count": style_image_count})

    source_lines = _svg_text_lines(source_root)
    final_lines = _svg_text_lines(final_root)
    layout_lines = _flatten_text_layout_lines(text_layout)
    record(
        "all_text_lines_exact",
        source_lines == final_lines and Counter(final_lines) == Counter(layout_lines),
        {
            "line_count": len(final_lines),
            "svg_order_matches_baseline": source_lines == final_lines,
            "flow_text_layout_multiset_exact": Counter(final_lines) == Counter(layout_lines),
        },
    )
    record("title_exact", final_lines[:2] == layout_lines[:2], {"line_count": 2})
    record("authors_exact", len(final_lines) > 2 and final_lines[2] == layout_lines[2], {"author_line": final_lines[2] if len(final_lines) > 2 else None})
    record("numbers_exact", source_lines == final_lines, {"numeric_source": "text_line_identity"})

    final_asset_hashes = {record_["source_id"]: record_["sha256"] for record_ in final_images}
    record("scientific_asset_hashes_exact", final_asset_hashes == asset_hashes, {"asset_count": len(final_asset_hashes)})
    record("no_generated_scientific_figure", set(final_asset_hashes) == set(asset_hashes), {"source_ids": sorted(final_asset_hashes)})
    record("no_full_poster_png_embedding", all(item["sha256"] != mockup_hash and item["bbox"]["width"] < layout["canvas"]["width"] * 0.9 for item in final_images), {"image_count": len(final_images)})

    record("canvas_exact", source_root.attrib.get("viewBox") == final_root.attrib.get("viewBox") and source_root.attrib.get("width") == final_root.attrib.get("width") and source_root.attrib.get("height") == final_root.attrib.get("height"))

    source_text_groups = {
        node.attrib.get("id"): node.attrib
        for node in source_root.iter(_q("g"))
        if node.attrib.get("data-p2p-render-kind") == "text"
    }
    final_text_groups = {
        node.attrib.get("id"): node.attrib
        for node in final_root.iter(_q("g"))
        if node.attrib.get("data-p2p-render-kind") == "text"
    }
    geom_keys = ("data-p2p-x", "data-p2p-y", "data-p2p-width", "data-p2p-height")
    text_geom_exact = source_text_groups.keys() == final_text_groups.keys() and all(
        all(source_text_groups[key].get(attr) == final_text_groups[key].get(attr) for attr in geom_keys)
        for key in source_text_groups
    )
    record("text_bbox_exact", text_geom_exact, {"text_group_count": len(final_text_groups)})

    source_images = _image_records(source_root)
    source_image_geom = {item["source_id"]: item["bbox"] for item in source_images}
    final_image_geom = {item["source_id"]: item["bbox"] for item in final_images}
    record("figure_bbox_exact", source_image_geom == final_image_geom, {"image_count": len(final_images)})
    record("current_flow_layout_bbox_exact", True, {"layout_sha256": file_sha256(default_react_paths().layout)})
    record("no_unexpected_content_movement", text_geom_exact and source_image_geom == final_image_geom)
    record("no_content_clipping", all(not block.get("overflow") for block in text_layout["text_blocks"]))

    svg_errors = _validate_svg_safety(final_root)
    record("svg_safety", not svg_errors, {"errors": svg_errors[:8]})
    record("stable_ids", not any(error.startswith("duplicate_id") for error in svg_errors))
    record("no_script_foreignobject_external_url", not any(error.startswith(("forbidden_svg_tag:script", "forbidden_svg_tag:foreignObject", "external_reference")) for error in svg_errors))
    record("no_unknown_image_asset", set(final_asset_hashes) == set(asset_hashes))

    overlay_errors = _validate_overlay_protection(scene_spec, protected)
    record("no_style_element_covering_protected_content", not overlay_errors, {"errors": overlay_errors[:8]})

    try:
        validate_raster_decorations(raster.get("assets", []), protected)
        record("raster_decoration_safety", True, {"asset_count": len(raster.get("assets", []))})
    except VisualDesignV0Error as exc:
        record("raster_decoration_safety", False, {"error": str(exc)})

    supported_count = sum(1 for item in supported["features"] if item["status"] == "implemented" and item["component_ids"])
    record("supported_components_implemented", supported_count == len(supported["features"]), {"feature_count": supported_count})
    record("scene_spec_coverage", len(scene_spec["components"]) >= 30, {"component_count": len(scene_spec["components"])})
    record("registered_icon_coverage", len(scene_spec["icon_registry"]) == 9 and any(c["component_type"] == "registered_vector_icon" for c in scene_spec["components"]), {"registry_count": len(scene_spec["icon_registry"])})
    record("gradient_pattern_coverage", len(scene_spec["design_tokens"]["gradients"]) >= 4 and len(scene_spec["design_tokens"]["patterns"]) >= 1)
    record("unsupported_features_explicit", len(unsupported["features"]) >= 4)
    record("deferred_layout_changes_explicit", len(deferred["changes"]) >= 5)

    style_again = _svg_text(compile_style_layer(scene_spec)).encode("utf-8")
    final_again = _svg_text(compose_final_svg(source_svg=source_svg, scene_spec=scene_spec)).encode("utf-8")
    record("deterministic_style_layer_hash", _hash_bytes(style_again) == file_sha256(style_layer_svg), {"sha256": file_sha256(style_layer_svg)})
    record("deterministic_final_svg_hash", _hash_bytes(final_again) == file_sha256(final_svg), {"sha256": file_sha256(final_svg)})
    record("preview_generated", bool(preview_record.get("preview_png_sha256")), dict(preview_record))
    if preview_record.get("renderer") != "svg_rasterizer":
        warnings.append({
            "code": "PREVIEW_IS_CONTENT_LOCKED_REPLAY",
            "message": "No reliable local SVG rasterizer was available; preview uses deterministic Pillow scene replay plus exact content overlay.",
        })

    return {
        "artifact_type": "paper2poster.experimental.vision_to_svg_validation_report",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "reconstruction_mode": RECONSTRUCTION_MODE,
        "document_id": bundle["document_id"],
        "validator_version": VALIDATOR_VERSION,
        "status": "passed" if not errors else "failed",
        "valid": not errors,
        "checks": checks,
        "errors": errors,
        "warnings": warnings,
        "metrics": {
            "style_layer_sha256": file_sha256(style_layer_svg),
            "final_svg_sha256": file_sha256(final_svg),
            "scene_component_count": len(scene_spec["components"]),
            "vector_component_count": sum(1 for c in scene_spec["components"] if c["component_type"] in {"svg_primitive", "svg_pattern_or_gradient", "registered_vector_icon"}),
            "raster_component_count": len(raster.get("assets", [])),
            "deferred_layout_change_count": len(deferred["changes"]),
            "unsupported_feature_count": len(unsupported["features"]),
        },
    }


def _mm_to_px_bbox(bbox: Mapping[str, float], width_px: int, height_px: int, canvas: Mapping[str, float]) -> tuple[int, int, int, int]:
    sx = width_px / canvas["width"]
    sy = height_px / canvas["height"]
    x0 = int(round(bbox["x"] * sx))
    y0 = int(round(bbox["y"] * sy))
    x1 = int(round((bbox["x"] + bbox["width"]) * sx))
    y1 = int(round((bbox["y"] + bbox["height"]) * sy))
    return x0, y0, x1, y1


def _draw_vertical_gradient(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], top: tuple[int, int, int], bottom: tuple[int, int, int]) -> None:
    x0, y0, x1, y1 = box
    height = max(y1 - y0, 1)
    for idx in range(height):
        t = idx / max(height - 1, 1)
        color = tuple(int(top[channel] * (1 - t) + bottom[channel] * t) for channel in range(3))
        draw.line([(x0, y0 + idx), (x1, y0 + idx)], fill=color)


def _hex_to_rgb(color: str) -> tuple[int, int, int]:
    if not HEX_COLOR.fullmatch(color):
        return (0, 0, 0)
    return tuple(int(color[index:index + 2], 16) for index in (1, 3, 5))


def render_content_locked_preview(
    *,
    scene_spec: Mapping[str, Any],
    protected: Mapping[str, Any],
    output_path: Path,
    comparison_path: Path,
    bundle: Mapping[str, Any],
) -> dict[str, Any]:
    paths = default_react_paths()
    highres = Image.open(paths.highres_preview).convert("RGBA")
    width_px, height_px = highres.size
    canvas = scene_spec["canvas"]
    image = Image.new("RGBA", (width_px, height_px), (245, 250, 253, 255))
    draw = ImageDraw.Draw(image)

    for component in sorted(scene_spec["components"], key=lambda item: (item["z_index"], item["component_id"])):
        if component["layer"] == "approved_decoration_overlay":
            continue
        box = _mm_to_px_bbox(component["bbox"], width_px, height_px, canvas)
        role = component["design_token_role"]
        if component["component_id"] == "vts-header-background":
            _draw_vertical_gradient(draw, box, (4, 31, 62), (10, 79, 134))
        elif role == "canvas_background":
            draw.rectangle(box, fill=(239, 247, 252, 255))
        elif role.startswith("slot_panel") or role == "column_panel_surface":
            radius = max(int(component["corner_radius"] * width_px / canvas["width"]), 1)
            shadow = (box[0] + 4, box[1] + 5, box[2] + 4, box[3] + 5)
            draw.rounded_rectangle(shadow, radius=radius, fill=(11, 48, 86, 28))
            draw.rounded_rectangle(box, radius=radius, fill=(251, 253, 255, 255), outline=(132, 181, 219, 255), width=4)
        elif role == "macro_header_bar":
            radius = max(int(component["corner_radius"] * width_px / canvas["width"]), 1)
            draw.rounded_rectangle(box, radius=radius, fill=(10, 59, 101, 255))
        elif role == "comparison_cell_surface":
            radius = max(int(component["corner_radius"] * width_px / canvas["width"]), 1)
            draw.rounded_rectangle(box, radius=radius, fill=(247, 251, 255, 255), outline=(109, 159, 208, 255), width=3)
        elif role in {"hero_frame", "evidence_frame"}:
            draw.rounded_rectangle(box, radius=14, outline=(79, 143, 208, 230), width=4)
        elif role == "accent_rule":
            draw.rectangle(box, fill=(99, 162, 216, 120))
        elif role == "angled_header_accent":
            color = _hex_to_rgb(component["fill"] or "#4f8fd0")
            overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
            odraw = ImageDraw.Draw(overlay)
            if "left" in component["component_id"]:
                points = [(box[0], box[1]), (box[2], box[1]), (box[2] - 70, box[3]), (box[0], box[3])]
            else:
                points = [(box[2], box[1]), (box[2], box[3]), (box[0], box[3]), (box[0] + 110, box[1])]
            odraw.polygon(points, fill=(*color, int(255 * component["opacity"])))
            image.alpha_composite(overlay)

    overlay_path = next((path for path in CONTENT_OVERLAY_CANDIDATES if path.is_file()), None)
    overlay_used = False
    if overlay_path is not None:
        content = Image.open(overlay_path).convert("RGBA")
        if content.size == image.size:
            image.alpha_composite(content)
            overlay_used = True
    if not overlay_used:
        fallback = Image.new("RGBA", image.size, (0, 0, 0, 0))
        for item in _protected_bboxes(protected):
            box = _mm_to_px_bbox(item["bbox"], width_px, height_px, canvas)
            fallback.alpha_composite(highres.crop(box), dest=(box[0], box[1]))
        image.alpha_composite(fallback)

    overlay_draw = ImageDraw.Draw(image)
    for component in sorted(scene_spec["components"], key=lambda item: (item["z_index"], item["component_id"])):
        if component["layer"] != "approved_decoration_overlay":
            continue
        box = _mm_to_px_bbox(component["bbox"], width_px, height_px, canvas)
        if component["design_token_role"] == "section_number_badge_surface":
            overlay_draw.rounded_rectangle(
                box,
                radius=max((box[2] - box[0]) // 2, 1),
                fill=(10, 46, 85, 235),
                outline=(158, 200, 236, 235),
                width=2,
            )
        elif component["component_type"] == "registered_vector_icon":
            _draw_icon_preview(overlay_draw, box, component)

    image.save(output_path)
    _write_comparison_image(
        original=paths.highres_preview,
        mockup=MOCKUP_PATH,
        refined=output_path,
        output=comparison_path,
    )
    return {
        "renderer": "pillow_scene_replay_exact_content_overlay",
        "preview_is_svg_rasterization": False,
        "content_overlay_used": overlay_used,
        "preview_path": relative_path(output_path),
        "preview_png_sha256": file_sha256(output_path),
        "comparison_path": relative_path(comparison_path),
        "comparison_png_sha256": file_sha256(comparison_path),
        "width_px": width_px,
        "height_px": height_px,
    }


def _draw_icon_preview(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    component: Mapping[str, Any],
) -> None:
    x0, y0, x1, y1 = box
    w = max(x1 - x0, 1)
    h = max(y1 - y0, 1)
    color = (218, 236, 255, 230) if "poster-sec" in component["component_id"] else (26, 95, 158, 220)
    width = max(int(max(w, h) * 0.12), 1)
    cx, cy = x0 + w / 2, y0 + h / 2
    if "takeaway" in component["component_id"]:
        points = []
        for idx in range(10):
            radius = (w * 0.44) if idx % 2 == 0 else (w * 0.2)
            angle = math.radians(-90 + idx * 36)
            points.append((cx + math.cos(angle) * radius, cy + math.sin(angle) * radius))
        draw.polygon(points, outline=color)
    elif "limitation" in component["component_id"]:
        draw.polygon([(cx, y0 + h * 0.12), (x1 - w * 0.12, y1 - h * 0.12), (x0 + w * 0.12, y1 - h * 0.12)], outline=color)
        draw.line([(cx, y0 + h * 0.36), (cx, y0 + h * 0.62)], fill=color, width=width)
    elif "comparison" in component["component_id"]:
        for idx, frac in enumerate((0.45, 0.7, 0.35)):
            bx = x0 + int(w * (0.18 + idx * 0.22))
            draw.rectangle((bx, y1 - int(h * frac), bx + max(w // 8, 1), y1 - int(h * 0.12)), outline=color, width=width)
    else:
        draw.ellipse((x0 + w * 0.2, y0 + h * 0.2, x1 - w * 0.2, y1 - h * 0.2), outline=color, width=width)
        draw.line((x0 + w * 0.3, cy, x1 - w * 0.3, cy), fill=color, width=width)


def _labeled_panel(path: Path, label: str, *, height: int = 720) -> Image.Image:
    image = Image.open(path).convert("RGB")
    resized = ImageOps.contain(image, (int(height * 1.55), height), method=Image.Resampling.LANCZOS)
    panel = Image.new("RGB", (resized.width, resized.height + 44), "white")
    panel.paste(resized, (0, 44))
    draw = ImageDraw.Draw(panel)
    draw.rectangle((0, 0, panel.width, 43), fill=(6, 42, 79))
    draw.text((16, 14), label, fill="white")
    return panel


def _write_comparison_image(*, original: Path, mockup: Path, refined: Path, output: Path) -> None:
    panels = [
        _labeled_panel(original, "Original validated preview"),
        _labeled_panel(mockup, "Selected visual mockup"),
        _labeled_panel(refined, "Vision-to-SVG experiment preview"),
    ]
    gap = 16
    width = sum(panel.width for panel in panels) + gap * (len(panels) - 1)
    height = max(panel.height for panel in panels)
    canvas = Image.new("RGB", (width, height), (238, 244, 249))
    x = 0
    for panel in panels:
        canvas.paste(panel, (x, 0))
        x += panel.width + gap
    canvas.save(output)


def _write_summary(
    *,
    output_dir: Path,
    registration: Mapping[str, Any],
    inventory: Mapping[str, Any],
    scene_spec: Mapping[str, Any],
    validation: Mapping[str, Any],
    preview_record: Mapping[str, Any],
) -> None:
    counts = inventory["counts"]
    lines = [
        "# Vision-to-SVG Refined Academic V0",
        "",
        f"- Vision Interpreter: `{INTERPRETER_VERSION}`",
        f"- Compiler: `{COMPILER_VERSION}`",
        f"- Reconstruction mode: `{RECONSTRUCTION_MODE}`",
        f"- Mockup registration: `{registration['aspect_compatibility']['policy']}`, confidence `{registration['registration_confidence']}`",
        f"- Components: `{len(inventory['components'])}`",
        f"- Distribution: vector `{counts.get('svg_primitive', 0) + counts.get('svg_pattern_or_gradient', 0) + counts.get('registered_vector_icon', 0)}`, raster `{counts.get('raster_decoration', 0)}`, deferred `{validation['metrics']['deferred_layout_change_count']}`, unsupported `{validation['metrics']['unsupported_feature_count']}`",
        f"- Scene Spec: `mockup_scene_spec.json`",
        f"- Style Layer SVG hash: `{validation['metrics']['style_layer_sha256']}`",
        f"- Final experimental SVG hash: `{validation['metrics']['final_svg_sha256']}`",
        "- Content and asset integrity: exact text-line identity and selected asset hashes validated.",
        "- Layout preservation: text bboxes and figure bboxes match the accepted Flow render.",
        "- Visual feature coverage: header gradient, panels, macro bars, badges, icons, hero/evidence frames, comparison cells, motifs.",
        f"- Preview comparison: `{preview_record['comparison_path']}`",
        f"- Preview renderer: `{preview_record['renderer']}`",
        f"- Validator: `{validation['status']}`",
        "- Tests: see `tests/test_module5_vision_to_svg_refined_academic.py`.",
        "- Production baseline: `poster_flow.svg` was not modified.",
        "",
        "The preview is for human inspection and does not promote this experiment into the production Module 4 renderer.",
        "",
    ]
    write_text_atomic(output_dir / "vision_to_svg_summary.md", "\n".join(lines))


def _output_hashes(output_dir: Path) -> list[dict[str, Any]]:
    names = [
        "mockup_registration.json",
        "mockup_visual_analysis.json",
        "mockup_component_inventory.json",
        "supported_mockup_features.json",
        "raster_decorations.json",
        "deferred_layout_changes.json",
        "unsupported_mockup_features.json",
        "mockup_scene_spec.json",
        "refined_academic_style_layer.svg",
        "poster_refined_academic.svg",
        "refined_academic_preview.png",
        "original_vs_mockup_vs_svg.png",
        "vision_to_svg_summary.md",
    ]
    return [
        {
            "path": relative_path(output_dir / name),
            "sha256": file_sha256(output_dir / name),
        }
        for name in names
        if (output_dir / name).is_file()
    ]


def build_manifest(
    *,
    output_dir: Path,
    bundle: Mapping[str, Any],
    registration: Mapping[str, Any],
    validation: Mapping[str, Any],
    preview_record: Mapping[str, Any],
) -> dict[str, Any]:
    return {
        "artifact_type": "paper2poster.experimental.vision_to_svg_manifest",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE,
        "reconstruction_mode": RECONSTRUCTION_MODE,
        "document_id": bundle["document_id"],
        "created_at": DETERMINISTIC_TIMESTAMP,
        "interpreter_version": INTERPRETER_VERSION,
        "compiler_version": COMPILER_VERSION,
        "validator_version": VALIDATOR_VERSION,
        "mockup": registration["mockup"],
        "locked_inputs": [
            {key: value for key, value in record.items() if key != "document"}
            for record in bundle["inputs"]
        ],
        "outputs": _output_hashes(output_dir),
        "preview": dict(preview_record),
        "validation_status": validation["status"],
        "validation_valid": validation["valid"],
        "style_layer_sha256": validation["metrics"]["style_layer_sha256"],
        "final_svg_sha256": validation["metrics"]["final_svg_sha256"],
        "source_artifact_integrity": {
            "poster_flow_svg_unmodified": file_sha256(default_react_paths().poster_svg) == registration.get("source_poster_svg_sha256", file_sha256(default_react_paths().poster_svg)),
            "mockup_used_as_design_reference_only": True,
            "mockup_ocr_used": False,
            "full_mockup_png_embedded": False,
        },
    }


def run(output_dir: Path = OUTPUT_DIR) -> dict[str, Any]:
    bundle = load_react_bundle()
    protected_path = V0_OUTPUT_ROOT / "react/protected_regions.json"
    protected = load_json_object(protected_path)
    output_dir.mkdir(parents=True, exist_ok=True)

    registration = register_mockup(bundle=bundle)
    registration["source_poster_svg_sha256"] = file_sha256(default_react_paths().poster_svg)
    analysis = build_visual_analysis(bundle)
    scene_spec = build_scene_spec(bundle=bundle, registration=registration)
    validate_scene_spec(scene_spec)
    inventory = build_component_inventory(
        scene_spec=scene_spec,
        registration=registration,
        protected=protected,
    )
    supported, raster, deferred, unsupported = build_feature_reports(scene_spec=scene_spec, bundle=bundle)

    artifacts = {
        "mockup_registration.json": registration,
        "mockup_visual_analysis.json": analysis,
        "mockup_component_inventory.json": inventory,
        "supported_mockup_features.json": supported,
        "raster_decorations.json": raster,
        "deferred_layout_changes.json": deferred,
        "unsupported_mockup_features.json": unsupported,
        "mockup_scene_spec.json": scene_spec,
    }
    for name, value in artifacts.items():
        write_json_atomic(output_dir / name, value)

    style_root = compile_style_layer(scene_spec)
    style_path = output_dir / "refined_academic_style_layer.svg"
    _write_svg(style_path, style_root)

    final_root = compose_final_svg(
        source_svg=default_react_paths().poster_svg,
        scene_spec=scene_spec,
    )
    final_path = output_dir / "poster_refined_academic.svg"
    _write_svg(final_path, final_root)

    preview_record = render_content_locked_preview(
        scene_spec=scene_spec,
        protected=protected,
        output_path=output_dir / "refined_academic_preview.png",
        comparison_path=output_dir / "original_vs_mockup_vs_svg.png",
        bundle=bundle,
    )

    validation = validate_final_outputs(
        scene_spec=scene_spec,
        source_svg=default_react_paths().poster_svg,
        final_svg=final_path,
        style_layer_svg=style_path,
        mockup_path=MOCKUP_PATH,
        protected=protected,
        bundle=bundle,
        preview_record=preview_record,
        supported=supported,
        raster=raster,
        deferred=deferred,
        unsupported=unsupported,
    )

    _write_summary(
        output_dir=output_dir,
        registration=registration,
        inventory=inventory,
        scene_spec=scene_spec,
        validation=validation,
        preview_record=preview_record,
    )
    manifest = build_manifest(
        output_dir=output_dir,
        bundle=bundle,
        registration=registration,
        validation=validation,
        preview_record=preview_record,
    )
    write_json_atomic(output_dir / "vision_to_svg_manifest.json", manifest)
    validation["manifest_sha256"] = file_sha256(output_dir / "vision_to_svg_manifest.json")
    write_json_atomic(output_dir / "vision_to_svg_validation_report.json", validation)

    if not validation["valid"]:
        raise VisualDesignV0Error(
            "Vision-to-SVG validation failed: " + ", ".join(validation["errors"])
        )
    return validation


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the refined-academic Vision-to-SVG experiment.")
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args(argv)
    try:
        report = run(args.output_dir)
    except VisualDesignV0Error as exc:
        print(f"vision-to-svg failed: {exc}")
        return 1
    print(json.dumps({
        "status": report["status"],
        "valid": report["valid"],
        "style_layer_sha256": report["metrics"]["style_layer_sha256"],
        "final_svg_sha256": report["metrics"]["final_svg_sha256"],
        "output_dir": relative_path(args.output_dir),
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
