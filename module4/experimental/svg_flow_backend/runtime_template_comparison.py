"""Read-only shadow comparison between legacy and hierarchical runtimes."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any, Mapping
import xml.etree.ElementTree as ET

from .hierarchical_common import PROFILE, file_sha256, load_json, relative_path, schema_errors


COMPARISON_VERSION = "1.0.0"


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _svg_summary(path: Path) -> dict[str, Any]:
    root = ET.parse(path).getroot(); elements = list(root.iter())
    palette = sorted({value.lower() for element in elements for value in (element.get("fill"), element.get("stroke")) if value and value.startswith("#")})
    top_bars = [element for element in elements if element.get("data-p2p-slot-decoration") == "top-bar"]
    placeholders = [element for element in elements if element.get("data-p2p-placeholder") == "true"]
    columns = [{"column_id": item.get("data-p2p-column-id"), "x": item.get("x"), "y": item.get("y"), "width": item.get("width"), "height": item.get("height")} for item in elements if item.get("data-p2p-column-box") == "true"]
    header_rects = [{"x": item.get("x"), "y": item.get("y"), "width": item.get("width"), "height": item.get("height"), "fill": item.get("fill")} for item in elements if _local(item.tag) == "rect" and item.get("x") == "0" and item.get("y") == "0" and item.get("width") == "1189" and item.get("height") == "132"]
    slot_styles = [{key: item.get(key) for key in ("fill", "stroke", "stroke-width", "rx")} for item in elements if item.get("data-p2p-slot-box") == "true"]
    return {
        "sha256": file_sha256(path), "canvas": {"width": root.get("width"), "height": root.get("height"), "viewBox": root.get("viewBox")},
        "palette": palette, "element_count": len(elements), "runtime_title_bar_count": len(top_bars),
        "placeholder_count": len(placeholders), "placeholder_types": dict(sorted(Counter(item.get("data-p2p-placeholder-type") for item in placeholders).items())),
        "macro_header_count": sum(item.get("data-p2p-object-type") == "MacroHeader" for item in placeholders),
        "header_static_region": header_rects, "column_topology": columns, "source_slot_styles": slot_styles,
        "text_node_count": sum(_local(item.tag) == "text" for item in elements), "image_count": sum(_local(item.tag) == "image" for item in elements),
    }


def build_shadow_comparison(
    *, old_runtime_svg: Path, old_runtime_record: Path, new_runtime_svg: Path,
    new_runtime_record: Mapping[str, Any], output_dir: Path,
) -> dict[str, Any]:
    old_record = load_json(old_runtime_record); old = _svg_summary(old_runtime_svg); new = _svg_summary(new_runtime_svg)
    old_adjustments = old_record.get("adjustments", [])
    removed_patches = [item.get("field") for item in old_adjustments]
    report = {
        "artifact_type": "paper2poster.experimental.svg_flow.runtime_template_comparison_report", "schema_version": COMPARISON_VERSION,
        "profile": PROFILE, "document_id": new_runtime_record["document_id"], "comparison_mode": "shadow_read_only",
        "old_runtime": {"path": relative_path(old_runtime_svg, output_dir), "record_path": relative_path(old_runtime_record, output_dir), "record_sha256": file_sha256(old_runtime_record), "record_schema_version": old_record.get("schema_version"), **old},
        "new_runtime": {"path": relative_path(new_runtime_svg, output_dir), "record_schema_version": new_runtime_record["schema_version"], "build_id": new_runtime_record["build"]["build_id"], **new},
        "invariants": {
            "canvas_unchanged": old["canvas"] == new["canvas"], "blue_palette_unchanged": old["palette"] == new["palette"],
            "header_static_region_unchanged": old["header_static_region"] == new["header_static_region"],
            "three_column_topology_unchanged": old["column_topology"] == new["column_topology"],
            "static_slot_borders_and_rounding_unchanged": old["source_slot_styles"] == new["source_slot_styles"],
            "template_id_unchanged": old_record.get("template_id") == new_runtime_record["template"]["template_id"],
            "source_template_svg_hash_unchanged": old_record.get("source_template_svg_sha256") == new_runtime_record["source_invariants"]["source_template_sha256"],
            "source_template_core_not_modified": old_record.get("core_template_modified") is False,
            "source_invariant_fingerprint": new_runtime_record["source_invariants"]["source_invariant_fingerprint"],
            "source_style_fingerprint": new_runtime_record["source_invariants"]["source_style_fingerprint"],
            "new_geometry_truth": "flow_layout.json v2.0.0", "template_selection_unchanged": True,
        },
        "differences": [
            {"kind": "title_bar_derivation", "old": "evaluation helper adds bars from assigned legacy Slots", "new": "compiler instantiates four MacroHeader placeholders at exact Flow Layout bboxes", "old_count": old["runtime_title_bar_count"], "new_count": new["macro_header_count"]},
            {"kind": "hierarchy", "old": "source Slots plus evaluation bars", "new": "Macro Section -> Subsection -> Primitive/Visual metadata placeholders", "new_placeholder_count": new["placeholder_count"]},
            {"kind": "slot_geometry", "old": "legacy content-rich Slot geometry", "new": "verbatim hierarchical Vertical Reflow TemplateSlot geometry"},
            {"kind": "typography_patch", "old": "legacy evaluation-time typography adjustments, if present", "new": "verbatim Phase 2 typography and alignment placement", "removed_patches": removed_patches},
            {"kind": "wrapped_header", "old": "evaluation helper resizes one title bar", "new": "MacroHeader height is already finalized by Typography and Flow Layout"},
            {"kind": "embedded_content", "old": {"text_nodes": old["text_node_count"], "images": old["image_count"]}, "new": {"text_nodes": new["text_node_count"], "images": new["image_count"]}},
        ],
        "renderer_review_pending": [
            "Phase 4 must populate text from flow_text_layout without moving compiler placeholders.",
            "Phase 4 must preserve figure/caption/annotation bundle ownership and asset hashes.",
            "Phase 4 visual inspection must confirm blue-v2 appearance after actual content population.",
            "Any column-capacity warning is preserved from Phase 2 and must not be repaired in Phase 3.",
        ],
        "quality": {"informational_only": True, "promotion_decision": "not_evaluated", "old_runtime_used_as_input": False, "legacy_adjustments_observed": removed_patches, "renderer_or_preview_invoked": False},
    }
    errors = schema_errors(report, "runtime-template-comparison-report.schema.json")
    if errors:
        raise ValueError(f"Comparison report schema failure: {errors[0]}")
    return report


__all__ = ["COMPARISON_VERSION", "build_shadow_comparison"]
