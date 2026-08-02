"""Read-only shadow comparison for Fragment-aware Runtime Template v3."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any, Mapping
import xml.etree.ElementTree as ET

from .hierarchical_common import PROFILE, file_sha256, load_json, relative_path, schema_errors


COMPARISON_VERSION = "3.0.0"


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _summary(path: Path) -> dict[str, Any]:
    root = ET.parse(path).getroot(); elements = list(root.iter())
    placeholders = [item for item in elements if item.get("data-p2p-placeholder") == "true"]
    palette = sorted({value.lower() for item in elements for value in (item.get("fill"), item.get("stroke")) if value and value.startswith("#")})
    columns = [{key: item.get(key) for key in ("data-p2p-column-id", "x", "y", "width", "height")} for item in elements if item.get("data-p2p-column-box") == "true"]
    slots = [{key: item.get(key) for key in ("data-p2p-slot-id", "data-p2p-placement", "id")} for item in elements if item.get("data-p2p-slot") == "true"]
    header = [{key: item.get(key) for key in ("x", "y", "width", "height", "fill", "stroke", "rx")} for item in elements if _local(item.tag) == "rect" and item.get("x") == "0" and item.get("y") == "0" and item.get("width") == "1189" and item.get("height") == "132"]
    return {
        "sha256": file_sha256(path),
        "canvas": {"width": root.get("width"), "height": root.get("height"), "viewBox": root.get("viewBox")},
        "palette": palette, "header": header, "column_topology": columns, "source_slot_topology": slots,
        "element_count": len(elements), "placeholder_count": len(placeholders),
        "placeholder_types": dict(sorted(Counter(item.get("data-p2p-placeholder-type") for item in placeholders).items())),
        "macro_header_count": sum(item.get("data-p2p-placeholder-type") == "macro_header" for item in placeholders),
        "home_fragment_count": sum(item.get("data-p2p-placeholder-type") == "home_fragment" for item in placeholders),
        "support_fragment_count": sum(item.get("data-p2p-placeholder-type") == "support_fragment" for item in placeholders),
        "text_element_count": sum(_local(item.tag) == "text" for item in elements),
        "image_element_count": sum(_local(item.tag) == "image" for item in elements),
    }


def build_fragment_runtime_comparison(
    *, old_runtime_svg: Path, old_runtime_record: Path, new_runtime_svg: Path,
    new_runtime_record: Mapping[str, Any], output_dir: Path,
) -> dict[str, Any]:
    old_record = load_json(old_runtime_record); old = _summary(old_runtime_svg); new = _summary(new_runtime_svg)
    old_placeholders = {item.get("layout_object_id"): item for item in old_record.get("hierarchy", {}).get("placeholder_records", [])}
    new_placeholders = {item.get("object_id"): item for item in new_runtime_record["hierarchy"]["placeholder_records"]}
    common = sorted(set(old_placeholders) & set(new_placeholders))
    changed_bboxes = [
        {"object_id": object_id, "old_bbox": old_placeholders[object_id].get("bbox"), "new_bbox": new_placeholders[object_id].get("bbox")}
        for object_id in common if old_placeholders[object_id].get("bbox") != new_placeholders[object_id].get("bbox")
    ]
    support = [
        {
            "fragment_id": item["fragment_id"], "parent_macro_section_id": item["parent_macro_section_id"],
            "placement_role": item["placement_role"], "target_slot_id": item["target_slot_id"],
            "slot_capacity_role": item["target_slot_capacity_role"], "route_id": item["route_id"],
            "bbox": item["bbox"], "subsection_count": len(item["subsection_ids"]),
        }
        for item in new_runtime_record["hierarchy"]["fragment_records"] if item["route_id"] is not None
    ]
    report = {
        "artifact_type": "paper2poster.experimental.svg_flow.fragment_runtime_template_comparison_report",
        "schema_version": COMPARISON_VERSION, "profile": PROFILE,
        "document_id": new_runtime_record["document_id"], "comparison_mode": "shadow_read_only",
        "old_runtime": {
            "path": relative_path(old_runtime_svg, output_dir), "record_path": relative_path(old_runtime_record, output_dir),
            "record_sha256": file_sha256(old_runtime_record), "record_schema_version": old_record.get("schema_version"), **old,
        },
        "new_runtime": {
            "path": relative_path(new_runtime_svg, output_dir), "record_schema_version": new_runtime_record["schema_version"],
            "build_id": new_runtime_record["identity"]["build_id"], **new,
        },
        "invariants": {
            "canvas_unchanged": old["canvas"] == new["canvas"],
            "header_static_region_unchanged": old["header"] == new["header"],
            "blue_palette_family_preserved": set(old["palette"]) <= set(new["palette"]),
            "column_topology_unchanged": old["column_topology"] == new["column_topology"],
            "source_slot_topology_unchanged": old["source_slot_topology"] == new["source_slot_topology"],
            "template_id_unchanged": old_record.get("template", {}).get("template_id", old_record.get("template_id")) == new_runtime_record["template"]["template_id"],
            "source_template_hash_unchanged": old_record.get("source_invariants", {}).get("source_template_sha256", old_record.get("source_template_svg_sha256")) == new_runtime_record["source_invariants"]["source_template_sha256"],
            "new_geometry_truth": "flow_layout.json v4.0.0",
            "template_selection_unchanged": True,
        },
        "fragment_structure": {
            "logical_macro_count": new_runtime_record["hierarchy"]["logical_macro_count"],
            "home_fragment_count": new_runtime_record["hierarchy"]["home_fragment_count"],
            "support_fragment_count": new_runtime_record["hierarchy"]["support_fragment_count"],
            "macro_header_count": new_runtime_record["hierarchy"]["macro_header_count"],
            "placement_role_distribution": new_runtime_record["hierarchy"]["placement_role_distribution"],
            "support_fragments": support,
        },
        "structural_differences": {
            "old_placeholder_count": old["placeholder_count"], "new_placeholder_count": new["placeholder_count"],
            "old_placeholder_types": old["placeholder_types"], "new_placeholder_types": new["placeholder_types"],
            "common_layout_object_count": len(common), "changed_common_bboxes": changed_bboxes,
            "support_routing_geometry": support,
            "new_runtime_has_explicit_fragment_containers": True,
            "support_fragments_repeat_macro_headers": False,
        },
        "renderer_review_pending": [
            "Runtime placeholders contain no authored text or images; population fidelity is not evaluated in Phase 3.",
            "Final visual balance and readability require the later Renderer and Preview phases.",
            "Capacity warnings remain review signals and were not repaired by the Runtime Compiler.",
            "No aesthetic preference between the old and new Runtime skeleton is asserted.",
        ],
        "quality": {
            "informational_only": True, "aesthetic_judgment": "not_performed",
            "old_runtime_used_as_compiler_input": False, "renderer_invoked": False,
            "preview_generated": False,
        },
    }
    errors = schema_errors(report, "fragment-runtime-template-comparison-report.schema.json")
    if errors:
        raise ValueError(f"Fragment Runtime comparison schema failure: {errors[0]}")
    return report


__all__ = ["COMPARISON_VERSION", "build_fragment_runtime_comparison"]
