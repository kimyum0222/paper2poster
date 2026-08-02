"""Fragment-aware deterministic population renderer for Phase 4A v2.

The renderer consumes the validated Fragment Runtime as its only SVG skeleton.
It appends approved text lines and hash-verified PNG payloads inside existing
placeholders; assignment, geometry, typography, and capacity are never
recomputed here.
"""

from __future__ import annotations

import base64
from collections import Counter
from copy import deepcopy
from pathlib import Path
import re
from typing import Any, Mapping
import xml.etree.ElementTree as ET

from .fragment_runtime_template_validator import validate_fragment_runtime_template
from .hierarchical_common import (
    PROFILE,
    HierarchicalPhase2Error,
    canonical_sha256,
    file_sha256,
    load_json,
    png_dimensions,
    relative_path,
)
from .hierarchical_renderer import primitive_atoms


SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)
BACKEND_VERSION = "0.11.0"
RENDERER_VERSION = "2.0.0"
MANIFEST_VERSION = "3.0.0"
RENDER_RULE_VERSION = "3.0.0"
PT_TO_MM = 25.4 / 72.0
RENDER_RULES = {
    "version": RENDER_RULE_VERSION,
    "runtime": "parse and copy the validated Fragment Runtime v3; never synthesize a replacement skeleton",
    "ownership": "copy Fragment placement, route, Slot, and membership verbatim from Resolved Fragment Assignment v3",
    "geometry": "consume every bbox verbatim from Flow Layout v4 without margin, padding, fit, or painted-bound repair",
    "text": "consume every approved line, line box, baseline, font, color, and alignment verbatim from Flow Text Layout v4",
    "assets": "embed only selected, path-safe, hash-verified PNG bytes in the existing Visual bbox",
    "surfaces": "add no surface, card, border, divider, section bar, annotation overlay, or structural stroke",
    "markers": "add only one brand-blue circle per approved bullet TextRegion inside its Primitive bbox",
    "fragment_headers": "render Macro titles only for Home Fragment MacroHeader objects; Support Fragments repeat no Macro title",
    "insets": "consume Layout content boxes exactly; apply no renderer-owned padding or column gap",
}
RENDER_RULE_HASH = canonical_sha256(RENDER_RULES)


class FragmentHierarchicalRendererError(HierarchicalPhase2Error):
    """Raised before publication when a Fragment population contract fails."""


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _fmt(value: Any) -> str:
    result = f"{float(value):.4f}".rstrip("0").rstrip(".")
    return result or "0"


def _safe_id(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "-", value)


def _safe_svg(path: Path) -> ET.ElementTree:
    raw = path.read_bytes()
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise FragmentHierarchicalRendererError(f"Unsafe XML declaration in {path}")
    try:
        tree = ET.parse(path)
    except (OSError, ET.ParseError) as exc:
        raise FragmentHierarchicalRendererError(f"Cannot parse Fragment Runtime SVG: {exc}") from exc
    forbidden = {"script", "foreignObject", "iframe", "object", "embed", "use"}
    for element in tree.getroot().iter():
        if _local(element.tag) in forbidden:
            raise FragmentHierarchicalRendererError(f"Unsafe Runtime SVG element: {_local(element.tag)}")
        for name, value in element.attrib.items():
            local = _local(name).lower()
            if local.startswith("on"):
                raise FragmentHierarchicalRendererError(f"Unsafe Runtime SVG event attribute: {name}")
            if local in {"href", "src"} and re.match(r"^(?:https?:|file:|data:)", value, re.I):
                raise FragmentHierarchicalRendererError(f"Runtime SVG contains a forbidden resource: {name}")
    return tree


def _input_record(role: str, path: Path, value: Mapping[str, Any] | None, output_dir: Path) -> dict[str, Any]:
    return {
        "role": role,
        "path": relative_path(path, output_dir),
        "sha256": file_sha256(path),
        "schema_version": value.get("schema_version") if value else None,
        "artifact_type": value.get("artifact_type") if value else "image/svg+xml",
        "document_id": value.get("document_id") if value else None,
    }


def load_fragment_phase4a_inputs(
    *, runtime_dir: Path, phase2_dir: Path, module3_dir: Path, output_dir: Path,
) -> tuple[dict[str, Path], dict[str, dict[str, Any]], list[dict[str, Any]]]:
    names = {
        "runtime_template": (runtime_dir, "runtime_template.svg"),
        "runtime_template_record": (runtime_dir, "runtime_template_record.json"),
        "runtime_template_validation": (runtime_dir, "runtime_template_validation_report.json"),
        "poster_content": (module3_dir, "poster_content.flow.json"),
        "poster_spec": (module3_dir, "poster_spec.flow.json"),
        "poster_assets": (module3_dir, "poster_assets.flow.json"),
        "resolved_design_tokens": (phase2_dir, "resolved_design_tokens.json"),
        "slot_capacity_policy": (phase2_dir, "slot_capacity_policy.json"),
        "candidate_typography_measurement": (phase2_dir, "candidate_typography_measurement.json"),
        "slot_capacity_plan": (phase2_dir, "slot_capacity_plan.json"),
        "resolved_fragment_assignment": (phase2_dir, "resolved_fragment_assignment.json"),
        "fitted_fragment_projection": (phase2_dir, "fitted_fragment_projection.json"),
        "typography_measurement": (phase2_dir, "flow_typography_measurement.json"),
        "flow_layout": (phase2_dir, "flow_layout.json"),
        "flow_text_layout": (phase2_dir, "flow_text_layout.json"),
        "capacity_feasibility": (phase2_dir, "capacity_typography_feasibility_report.json"),
        "template_selection": (phase2_dir, "template_selection.flow.json"),
    }
    paths = {role: (root / name).resolve() for role, (root, name) in names.items()}
    for role, path in paths.items():
        if not path.is_file():
            raise FragmentHierarchicalRendererError(f"Missing Phase 4A v2 direct input {role}: {path}")
    values = {role: load_json(path) for role, path in paths.items() if role != "runtime_template"}
    versions = {
        "runtime_template_record": "3.0.0",
        "runtime_template_validation": "3.0.0",
        "poster_content": "5.0.0",
        "poster_spec": "3.0.0",
        "poster_assets": "1.1.0",
        "resolved_design_tokens": "2.0.0",
        "slot_capacity_policy": "2.0.0",
        "candidate_typography_measurement": "2.0.0",
        "slot_capacity_plan": "2.0.0",
        "resolved_fragment_assignment": "3.0.0",
        "fitted_fragment_projection": "4.0.0",
        "typography_measurement": "3.0.0",
        "flow_layout": "4.0.0",
        "flow_text_layout": "4.0.0",
        "template_selection": "2.0.0",
    }
    for role, version in versions.items():
        if values[role].get("schema_version") != version:
            raise FragmentHierarchicalRendererError(f"Unexpected {role} version; expected {version}")
    if values["slot_capacity_policy"].get("policy_version") != "2.1.0":
        raise FragmentHierarchicalRendererError("Slot Capacity Policy 2.1.0 is required")
    if values["capacity_feasibility"].get("status") != "passed" or values["capacity_feasibility"].get("runtime_allowed") is not True:
        raise FragmentHierarchicalRendererError("Capacity/Typography Feasibility Gate is not passed")
    if values["runtime_template_validation"].get("valid") is not True:
        raise FragmentHierarchicalRendererError("Fragment Runtime Validator v3 is not valid")
    record = values["runtime_template_record"]
    if record.get("identity", {}).get("compiler_version") != "2.0.0":
        raise FragmentHierarchicalRendererError("Fragment Runtime Compiler 2.0.0 is required")
    if record.get("output", {}).get("sha256") != file_sha256(paths["runtime_template"]):
        raise FragmentHierarchicalRendererError("Fragment Runtime SVG hash differs from Runtime Record v3")
    independent = validate_fragment_runtime_template(
        runtime_svg=paths["runtime_template"], record=record, record_base_dir=runtime_dir,
    )
    if not independent.get("valid"):
        raise FragmentHierarchicalRendererError("Fragment Runtime failed independent entry revalidation")
    document_ids = {
        value.get("document_id") for role, value in values.items()
        if role not in {"runtime_template_validation", "capacity_feasibility"} and value.get("document_id")
    }
    if document_ids != {record.get("document_id")}:
        raise FragmentHierarchicalRendererError("Phase 2/3/Runtime document IDs differ")
    if values["flow_layout"].get("status") != "feasible" or values["flow_text_layout"].get("status") != "placed":
        raise FragmentHierarchicalRendererError("Flow Layout/Text Layout v4 is not feasible")
    assignment = values["resolved_fragment_assignment"]
    if assignment.get("allocation_hash") != record.get("capacity_lineage", {}).get("resolved_allocation_hash"):
        raise FragmentHierarchicalRendererError("Resolved Fragment Assignment allocation hash differs from Runtime lineage")
    phase3_inputs = {item["role"]: item for item in record.get("direct_inputs", [])}
    for role in (
        "poster_content", "poster_spec", "poster_assets", "resolved_design_tokens",
        "slot_capacity_policy", "candidate_typography_measurement", "slot_capacity_plan",
        "resolved_fragment_assignment", "fitted_fragment_projection", "typography_measurement",
        "flow_layout", "flow_text_layout", "capacity_feasibility", "template_selection",
    ):
        if role in phase3_inputs and phase3_inputs[role].get("sha256") != file_sha256(paths[role]):
            raise FragmentHierarchicalRendererError(f"Phase 3 direct-input chain differs for {role}")
    token_source = values["resolved_design_tokens"]["source"]
    manifest_path = Path(token_source["template_manifest"]["path"]).resolve()
    contract_path = (phase2_dir / token_source["blue_family_design_contract"]["path"]).resolve()
    paths.update({"source_template_manifest": manifest_path, "blue_design_contract": contract_path})
    values.update({"source_template_manifest": load_json(manifest_path), "blue_design_contract": load_json(contract_path)})
    for role, source in (("source_template_manifest", token_source["template_manifest"]), ("blue_design_contract", token_source["blue_family_design_contract"])):
        if not paths[role].is_file() or file_sha256(paths[role]) != source["sha256"]:
            raise FragmentHierarchicalRendererError(f"Resolved Design Token source hash differs: {role}")
    direct_roles = list(names) + ["source_template_manifest", "blue_design_contract"]
    direct = [_input_record(role, paths[role], values.get(role), output_dir) for role in direct_roles]
    return paths, values, direct


def _content_indexes(fitted: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    macros: dict[str, Any] = {}
    subsections: dict[str, Any] = {}
    primitives: dict[str, Any] = {}
    for fragment in fitted["fragments"]:
        macro = fragment["macro_section"]
        macro_id = macro["section_id"]
        if macro_id in macros and macros[macro_id]["display_title"] != macro["display_title"]:
            raise FragmentHierarchicalRendererError(f"Macro title differs across fragments: {macro_id}")
        macros.setdefault(macro_id, macro)
        for subsection in macro["subsections"]:
            sub_id = subsection["subsection_id"]
            if sub_id in subsections:
                raise FragmentHierarchicalRendererError(f"Duplicate fitted Subsection: {sub_id}")
            subsections[sub_id] = subsection
            for primitive in subsection["primitives"]:
                primitive_id = primitive["primitive_id"]
                if primitive_id in primitives:
                    raise FragmentHierarchicalRendererError(f"Duplicate fitted Primitive: {primitive_id}")
                primitives[primitive_id] = primitive
    return {"macros": macros, "subsections": subsections, "primitives": primitives}


def _grounding(value: Mapping[str, Any]) -> dict[str, list[str]]:
    source = value.get("grounding", value)
    return {
        key: list(source.get(key, []))
        for key in ("source_ids", "claim_ids", "evidence_ids", "contribution_ids", "semantic_field_lineage")
    }


def _atom_map(text_layout: Mapping[str, Any], indexes: Mapping[str, Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    grouped: dict[str, list[Mapping[str, Any]]] = {}
    for block in text_layout["text_blocks"]:
        if block["parent_id"] in indexes["primitives"]:
            grouped.setdefault(block["parent_id"], []).append(block)
    result: dict[str, dict[str, Any]] = {}
    for primitive_id, blocks in grouped.items():
        atoms = primitive_atoms(indexes["primitives"][primitive_id])
        if len(atoms) != len(blocks):
            raise FragmentHierarchicalRendererError(f"Text atom count differs for {primitive_id}")
        for block, atom in zip(blocks, atoms):
            if block["text"] != atom["text"]:
                raise FragmentHierarchicalRendererError(f"Flow Text Layout rewrites atom {atom['atom_id']}")
            result[block["id"]] = atom
    return result


def _verify_hierarchy_text(
    block: Mapping[str, Any], content: Mapping[str, Any], indexes: Mapping[str, Mapping[str, Any]], atom: Mapping[str, Any] | None,
) -> None:
    if atom is not None:
        return
    role = block["text_role"]
    if role == "poster_title":
        approved = content["poster_identity"]["display_title"]
    elif role == "authors":
        approved = ", ".join(item["name"] for item in content["poster_identity"]["authors"])
    elif role == "macro_section_title":
        approved = indexes["macros"][block["parent_id"]]["display_title"]
    elif role == "subsection_title":
        approved = indexes["subsections"][block["parent_id"]]["display_title"]
    else:
        raise FragmentHierarchicalRendererError(f"Text block lacks an approved content atom: {block['id']}")
    if block["text"] != approved:
        raise FragmentHierarchicalRendererError(f"Visible hierarchy text differs from Content Artifact: {block['id']}")


def _placeholder_map(root: ET.Element) -> dict[str, ET.Element]:
    result: dict[str, ET.Element] = {}
    for element in root.iter():
        if element.get("data-p2p-placeholder") != "true":
            continue
        object_id = element.get("data-p2p-layout-object-id")
        if not object_id or object_id in result:
            raise FragmentHierarchicalRendererError(f"Duplicate or missing Runtime placeholder object ID: {object_id}")
        result[object_id] = element
    return result


def _asset_records(
    *, assets: Mapping[str, Any], assignment: Mapping[str, Any], layout: Mapping[str, Any],
    registry_path: Path, output_dir: Path,
) -> dict[str, dict[str, Any]]:
    registry = {item["source_id"]: item for item in assets["assets"]}
    visuals = {
        item["source_id"]: item for item in layout["objects"]
        if item["object_type"] == "Visual" and item.get("visibility") == "visible"
    }
    membership: dict[str, Mapping[str, Any]] = {}
    for fragment in assignment["fragments"]:
        for source_id in fragment["visual_source_ids"]:
            if source_id in membership:
                raise FragmentHierarchicalRendererError(f"Visual appears in multiple Fragments: {source_id}")
            membership[source_id] = fragment
    if set(registry) != set(visuals) or set(registry) != set(membership):
        raise FragmentHierarchicalRendererError("Asset Registry, Assignment, and Layout Visual IDs differ")
    evaluation_root = next((parent for parent in registry_path.resolve().parents if parent.name == "evaluation"), None)
    if evaluation_root is None:
        raise FragmentHierarchicalRendererError("Asset Registry is outside the evaluation tree")
    records: dict[str, dict[str, Any]] = {}
    for source_id in sorted(registry):
        entry = registry[source_id]
        candidate = (registry_path.parent / entry["asset_path"]).resolve()
        try:
            candidate.relative_to(evaluation_root)
        except ValueError as exc:
            raise FragmentHierarchicalRendererError(f"Asset escapes the evaluation tree: {source_id}") from exc
        if not candidate.is_file() or file_sha256(candidate) != entry["asset_sha256"]:
            raise FragmentHierarchicalRendererError(f"Asset hash mismatch: {source_id}")
        raw = candidate.read_bytes()
        if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
            raise FragmentHierarchicalRendererError(f"Selected asset is not a PNG: {source_id}")
        width_px, height_px = png_dimensions(candidate)
        ratio = width_px / height_px
        visual = visuals[source_id]
        if abs(ratio - float(visual["source_aspect_ratio"])) > 1e-6:
            raise FragmentHierarchicalRendererError(f"Asset aspect ratio differs from Flow Layout: {source_id}")
        fragment = membership[source_id]
        if entry["section_id"] != fragment["parent_macro_section_id"] or entry["subsection_id"] not in fragment["subsection_ids"]:
            raise FragmentHierarchicalRendererError(f"Asset semantic assignment differs from Fragment membership: {source_id}")
        records[source_id] = {
            "source_id": source_id,
            "registry_path": entry["asset_path"],
            "resolved_path": relative_path(candidate, output_dir),
            "registry_sha256": file_sha256(registry_path),
            "asset_sha256": entry["asset_sha256"],
            "payload_sha256": file_sha256(candidate),
            "media_type": "image/png",
            "pixel_width": width_px,
            "pixel_height": height_px,
            "source_aspect_ratio": round(ratio, 8),
            "layout_object_id": visual["id"],
            "bbox": deepcopy(visual["bbox"]),
            "fit": visual["fit"],
            "crop": visual["crop"],
            "minimum_readable_height": visual["minimum_readable_height"],
            "fragment_id": fragment["fragment_id"],
            "parent_macro_section_id": fragment["parent_macro_section_id"],
            "subsection_id": entry["subsection_id"],
            "target_slot_id": fragment["target_slot_id"],
            "route_id": fragment["route_id"],
            "placement_role": fragment["placement_role"],
            "slot_capacity_role": fragment["target_slot_capacity_role"],
            "scientific_role": entry["scientific_role"],
            "communication_role": entry["communication_role"],
            "grounding": {"semantic_field_lineage": list(entry.get("semantic_field_lineage", []))},
            "data_uri": "data:image/png;base64," + base64.b64encode(raw).decode("ascii"),
        }
    return records


def _record_grounding(element: ET.Element, grounding: Mapping[str, Any]) -> None:
    for key in ("source_ids", "claim_ids", "evidence_ids", "contribution_ids", "semantic_field_lineage"):
        element.set(f"data-p2p-{key.replace('_', '-')}", "|".join(grounding.get(key, [])))


def _render_text(
    *, placeholder: ET.Element, block: Mapping[str, Any], atom: Mapping[str, Any] | None,
    lineage: Mapping[str, Any], primitive_bbox: Mapping[str, Any] | None,
    color_roles: Mapping[str, str],
) -> tuple[dict[str, Any], list[str]]:
    typography = block["typography"]
    required = {
        "font_family_role", "requested_font_family", "font_family_candidates",
        "resolved_font_family", "font_family_css", "font_fallback",
        "font_fallback_state", "font_resolution_method", "color_role", "fill",
    }
    if typography.get("design_contract_version") != "2.0.0" or required - set(typography):
        raise FragmentHierarchicalRendererError(f"Text lacks Blue Contract 2.0 metadata: {block['id']}")
    color_role = typography["color_role"]
    fill = str(typography["fill"]).lower()
    if color_role not in color_roles or str(color_roles[color_role]).lower() != fill:
        raise FragmentHierarchicalRendererError(f"Resolved text color differs from Design Tokens: {block['id']}")
    if len(block["lines"]) != len(block["line_boxes"]):
        raise FragmentHierarchicalRendererError(f"Text line boxes are incomplete: {block['id']}")
    group_id = f"render-{_safe_id(block['id'])}"
    attrs = {
        "id": group_id,
        "data-p2p-rendered": "true",
        "data-p2p-render-kind": "text",
        "data-p2p-object-id": block["layout_object_id"],
        "data-p2p-parent-id": block["parent_id"],
        "data-p2p-object-type": "TextRegion",
        "data-p2p-layout-object-id": block["layout_object_id"],
        "data-p2p-text-block-id": block["id"],
        "data-p2p-text-role": block["text_role"],
        "data-p2p-design-token-id": block["design_token_id"],
        "data-p2p-alignment-role": block["alignment_role"],
        "data-p2p-alignment": block["alignment"],
        "data-p2p-text-anchor": block["text_anchor"],
        "data-p2p-anchor-x": _fmt(block["anchor_x"]),
        "data-p2p-content-block-id": atom["atom_id"] if atom else block["id"],
        "data-p2p-content-item-id": atom["atom_id"] if atom else "",
        "data-p2p-visible-text-sha256": canonical_sha256(block["text"]),
        "data-p2p-x": _fmt(block["bbox"]["x"]),
        "data-p2p-y": _fmt(block["bbox"]["y"]),
        "data-p2p-width": _fmt(block["bbox"]["width"]),
        "data-p2p-height": _fmt(block["bbox"]["height"]),
        "data-p2p-font-size-pt": _fmt(typography["font_size_pt"]),
        "data-p2p-font-weight": str(typography["font_weight"]),
        "data-p2p-color-role": color_role,
        "data-p2p-resolved-fill": fill,
        "data-p2p-font-family-role": typography["font_family_role"],
        "data-p2p-requested-font-family": typography["requested_font_family"],
        "data-p2p-resolved-font-family": typography["resolved_font_family"],
        "data-p2p-font-fallback-state": typography["font_fallback_state"],
        "data-p2p-flow-order": str(placeholder.get("data-p2p-flow-order", "")),
    }
    for key, value in lineage.items():
        attrs[f"data-p2p-{key.replace('_', '-')}"] = str(value or "")
    group = ET.SubElement(placeholder, f"{{{SVG_NS}}}g", attrs)
    grounding = atom["grounding"] if atom else {key: [] for key in ("source_ids", "claim_ids", "evidence_ids", "contribution_ids", "semantic_field_lineage")}
    _record_grounding(group, grounding)
    rendered_ids: list[str] = []
    if block["text_role"] == "bullet":
        if primitive_bbox is None:
            raise FragmentHierarchicalRendererError(f"Bullet has no Primitive bbox: {block['id']}")
        first = block["line_boxes"][0]
        radius = 0.65
        cx = max(float(primitive_bbox["x"]) + radius + 0.15, float(first["bbox"]["x"]) - 2.0)
        cy = float(first["baseline_y"]) - float(typography["font_size_pt"]) * PT_TO_MM * 0.28
        marker_id = f"{group_id}-marker"
        ET.SubElement(group, f"{{{SVG_NS}}}circle", {
            "id": marker_id,
            "data-p2p-rendered": "true",
            "data-p2p-render-kind": "bullet-marker",
            "data-p2p-layout-object-id": block["layout_object_id"],
            "cx": _fmt(cx), "cy": _fmt(cy), "r": _fmt(radius),
            "fill": str(color_roles["brand_blue"]).lower(),
        })
        rendered_ids.append(marker_id)
    for index, (line, line_box) in enumerate(zip(block["lines"], block["line_boxes"]), 1):
        if line != line_box["text"]:
            raise FragmentHierarchicalRendererError(f"Line text differs from its line box: {block['id']}")
        line_id = f"{group_id}-line-{index}"
        text = ET.SubElement(group, f"{{{SVG_NS}}}text", {
            "id": line_id,
            "data-p2p-rendered": "true",
            "data-p2p-render-kind": "text-line",
            "data-p2p-line-index": str(index),
            "x": _fmt(line_box["anchor_x"]),
            "y": _fmt(line_box["baseline_y"]),
            "fill": fill,
            "font-family": typography["font_family_css"],
            "font-size": _fmt(float(typography["font_size_pt"]) * PT_TO_MM),
            "font-weight": str(typography["font_weight"]),
            "text-anchor": line_box["text_anchor"],
        })
        text.text = line
        rendered_ids.append(line_id)
    return {
        "text_block_id": block["id"],
        "layout_object_id": block["layout_object_id"],
        "parent_id": block["parent_id"],
        "text_role": block["text_role"],
        "content_item_id": atom["atom_id"] if atom else None,
        "content_atom_kind": atom["atom_kind"] if atom else "hierarchy_title",
        "visible_text_sha256": canonical_sha256(block["text"]),
        "text": block["text"],
        "lines": deepcopy(block["lines"]),
        "line_boxes": deepcopy(block["line_boxes"]),
        "bbox": deepcopy(block["bbox"]),
        "font_family": typography["font_family_css"],
        "font_size_pt": typography["font_size_pt"],
        "minimum_font_size_pt": typography["minimum_font_size_pt"],
        "font_weight": typography["font_weight"],
        "color_role": color_role,
        "fill": fill,
        "alignment_role": block["alignment_role"],
        "alignment": block["alignment"],
        "text_anchor": block["text_anchor"],
        "anchor_x": block["anchor_x"],
        "design_token_id": block["design_token_id"],
        "padding_policy": block["padding_policy"],
        "grounding": deepcopy(grounding),
        "lineage": dict(lineage),
        "rendered_group_id": group_id,
        "rendered_element_ids": rendered_ids,
        "rendered_status": "rendered",
    }, rendered_ids


def _serialize(tree: ET.ElementTree, target: Path) -> None:
    ET.indent(tree, space="  ")
    temporary = target.with_name(f".{target.name}.tmp")
    tree.write(temporary, encoding="utf-8", xml_declaration=True)
    temporary.replace(target)


def render_fragment_hierarchical_svg(
    *, runtime_dir: Path, phase2_dir: Path, module3_dir: Path, output_dir: Path,
) -> tuple[Path, dict[str, Any]]:
    paths, values, direct = load_fragment_phase4a_inputs(
        runtime_dir=runtime_dir, phase2_dir=phase2_dir, module3_dir=module3_dir, output_dir=output_dir,
    )
    layout = values["flow_layout"]
    text_layout = values["flow_text_layout"]
    fitted = values["fitted_fragment_projection"]
    assignment = values["resolved_fragment_assignment"]
    assignment_by_id = {item["fragment_id"]: item for item in assignment["fragments"]}
    runtime_record = values["runtime_template_record"]
    tokens = values["resolved_design_tokens"]
    indexes = _content_indexes(fitted)
    atoms = _atom_map(text_layout, indexes)
    tree = _safe_svg(paths["runtime_template"])
    root = tree.getroot()
    placeholders = _placeholder_map(root)
    runtime_records = {item["object_id"]: item for item in runtime_record["hierarchy"]["placeholder_records"]}
    if set(placeholders) != set(runtime_records):
        raise FragmentHierarchicalRendererError("Runtime SVG and Runtime Record placeholder sets differ")
    layout_by_id = {item["id"]: item for item in layout["objects"]}
    color_roles = tokens["color_roles"]
    text_records: list[dict[str, Any]] = []
    rendered_by_object: dict[str, list[str]] = {}
    text_by_object: dict[str, list[str]] = {}
    grounding_by_object: dict[str, list[dict[str, Any]]] = {}
    for block in text_layout["text_blocks"]:
        object_id = block["layout_object_id"]
        placeholder = placeholders.get(object_id)
        if placeholder is None:
            raise FragmentHierarchicalRendererError(f"Missing Runtime text placeholder: {object_id}")
        source = runtime_records[object_id]
        fragment = assignment_by_id.get(source.get("fragment_id"))
        macro_section_id = source.get("parent_macro_section_id") or (
            fragment.get("parent_macro_section_id") if fragment else None
        )
        atom = atoms.get(block["id"])
        _verify_hierarchy_text(block, values["poster_content"], indexes, atom)
        lineage = {
            "fragment_id": source.get("fragment_id"),
            "macro_section_id": macro_section_id,
            "parent_macro_section_id": macro_section_id,
            "subsection_id": source.get("subsection_id"),
            "primitive_id": source.get("primitive_id"),
            "target_slot_id": source.get("target_slot_id"),
            "route_id": source.get("route_id"),
            "placement_role": source.get("placement_role"),
            "slot_capacity_role": source.get("slot_capacity_role"),
        }
        primitive_bbox = layout_by_id[source["primitive_id"]]["bbox"] if source.get("primitive_id") else None
        record, rendered = _render_text(
            placeholder=placeholder, block=block, atom=atom, lineage=lineage,
            primitive_bbox=primitive_bbox, color_roles=color_roles,
        )
        text_records.append(record)
        rendered_by_object[object_id] = rendered
        text_by_object.setdefault(object_id, []).append(block["text"])
        grounding_by_object.setdefault(object_id, []).append(record["grounding"])
    assets = _asset_records(
        assets=values["poster_assets"], assignment=assignment, layout=layout,
        registry_path=paths["poster_assets"], output_dir=output_dir,
    )
    asset_records: list[dict[str, Any]] = []
    for source_id in sorted(assets):
        asset = assets[source_id]
        object_id = asset["layout_object_id"]
        placeholder = placeholders.get(object_id)
        if placeholder is None:
            raise FragmentHierarchicalRendererError(f"Missing Runtime Visual placeholder: {object_id}")
        bbox = asset["bbox"]
        group_id = f"render-visual-{_safe_id(source_id)}"
        image_id = f"{group_id}-image"
        group = ET.SubElement(placeholder, f"{{{SVG_NS}}}g", {
            "id": group_id,
            "data-p2p-rendered": "true",
            "data-p2p-render-kind": "visual",
            "data-p2p-object-id": object_id,
            "data-p2p-parent-id": str(runtime_records[object_id].get("parent_id") or ""),
            "data-p2p-object-type": "Visual",
            "data-p2p-layout-object-id": object_id,
            "data-p2p-visual-source-id": source_id,
            "data-p2p-fragment-id": asset["fragment_id"],
            "data-p2p-macro-section-id": asset["parent_macro_section_id"],
            "data-p2p-subsection-id": asset["subsection_id"],
            "data-p2p-target-slot-id": asset["target_slot_id"],
            "data-p2p-route-id": str(asset["route_id"] or ""),
            "data-p2p-placement-role": asset["placement_role"],
            "data-p2p-slot-capacity-role": asset["slot_capacity_role"],
            "data-p2p-design-token-id": runtime_records[object_id]["design_token_id"],
            "data-p2p-flow-order": str(runtime_records[object_id].get("flow_order", 0)),
            "data-p2p-x": _fmt(bbox["x"]), "data-p2p-y": _fmt(bbox["y"]),
            "data-p2p-width": _fmt(bbox["width"]), "data-p2p-height": _fmt(bbox["height"]),
        })
        _record_grounding(group, asset["grounding"])
        ET.SubElement(group, f"{{{SVG_NS}}}image", {
            "id": image_id,
            "data-p2p-rendered": "true",
            "data-p2p-render-kind": "asset-image",
            "data-p2p-layout-object-id": object_id,
            "data-p2p-visual-source-id": source_id,
            "x": _fmt(bbox["x"]), "y": _fmt(bbox["y"]),
            "width": _fmt(bbox["width"]), "height": _fmt(bbox["height"]),
            "preserveAspectRatio": "none",
            "href": asset["data_uri"],
        })
        rendered_by_object[object_id] = [image_id]
        public = {key: value for key, value in asset.items() if key != "data_uri"}
        public.update({
            "viewport_bbox": deepcopy(bbox), "fitted_bbox": deepcopy(bbox),
            "embedded": True, "rendered_group_id": group_id, "rendered_element_id": image_id,
        })
        asset_records.append(public)
    consumption = []
    for runtime_entry in runtime_record["hierarchy"]["placeholder_records"]:
        object_id = runtime_entry["object_id"]
        rendered = rendered_by_object.get(object_id, [])
        consumption.append({
            **deepcopy(runtime_entry),
            "consumption_count": 1,
            "consumption_mode": "populated" if rendered else "structural",
            "rendered_status": "rendered" if rendered else "structural_preserved",
            "rendered_element_ids": rendered,
            "visible_text_sha256": canonical_sha256(text_by_object[object_id]) if object_id in text_by_object else None,
            "grounding_references": grounding_by_object.get(object_id, []),
        })
    root.set("data-p2p-populated-poster", "true")
    root.set("data-p2p-fragment-aware-population", "true")
    root.set("data-p2p-renderer-version", RENDERER_VERSION)
    root.set("data-p2p-render-rule-hash", RENDER_RULE_HASH)
    root.set("data-p2p-runtime-template-sha256", file_sha256(paths["runtime_template"]))
    root.set("data-p2p-flow-layout-sha256", file_sha256(paths["flow_layout"]))
    root.set("data-p2p-flow-text-layout-sha256", file_sha256(paths["flow_text_layout"]))
    root.set("data-p2p-fragment-assignment-sha256", file_sha256(paths["resolved_fragment_assignment"]))
    input_hashes = {item["role"]: item["sha256"] for item in direct}
    build_id = "sha256:" + canonical_sha256({
        "renderer_version": RENDERER_VERSION,
        "render_rule_hash": RENDER_RULE_HASH,
        "direct_input_hashes": input_hashes,
    })
    root.set("data-p2p-render-build-id", build_id)
    output_dir.mkdir(parents=True, exist_ok=True)
    poster_path = output_dir / "poster_flow.svg"
    _serialize(tree, poster_path)
    elements = list(root.iter())
    primitive_counts = dict(sorted(Counter(item["primitive_type"] for item in indexes["primitives"].values()).items()))
    warning_records = deepcopy(values["slot_capacity_plan"].get("warnings", []))
    warning_records.extend({
        "code": "FIGURE_SOURCE_CAPTION_CROP", "severity": "warning", "source_id": item["source_id"],
        "message": "Upstream Flow Layout explicitly requests crop; source-caption inclusion requires review.",
    } for item in asset_records if item["crop"])
    hierarchy_counts = {
        "logical_macro_sections": runtime_record["hierarchy"]["logical_macro_count"],
        "home_fragments": runtime_record["hierarchy"]["home_fragment_count"],
        "support_fragments": runtime_record["hierarchy"]["support_fragment_count"],
        "macro_headers": runtime_record["hierarchy"]["macro_header_count"],
        "subsections": runtime_record["hierarchy"]["subsection_count"],
        "primitives": runtime_record["hierarchy"]["primitive_count"],
        "text_blocks": len(text_records),
        "visuals": runtime_record["hierarchy"]["visual_count"],
        "captions": runtime_record["hierarchy"]["caption_count"],
        "annotations": runtime_record["hierarchy"]["annotation_count"],
        "comparison_cells": sum(item["object_type"] == "ComparisonItem" for item in runtime_record["hierarchy"]["placeholder_records"]),
        "example_boxes": sum(item["object_type"] == "ExampleBox" for item in runtime_record["hierarchy"]["placeholder_records"]),
    }
    manifest = {
        "artifact_type": "paper2poster.experimental.svg_flow.fragment_hierarchical_render_manifest",
        "schema_version": MANIFEST_VERSION,
        "profile": PROFILE,
        "document_id": runtime_record["document_id"],
        "status": "rendered",
        "identity": {
            "backend_id": "paper2poster.experimental.svg_flow.hierarchical_blue",
            "backend_version": BACKEND_VERSION,
            "renderer_version": RENDERER_VERSION,
            "build_id": build_id,
            "build_timestamp": "1970-01-01T00:00:00Z",
            "timestamp_policy": "deterministic_epoch_not_written_to_svg",
        },
        "template": deepcopy(runtime_record["template"]),
        "direct_inputs": direct,
        "runtime_provenance": {
            "runtime_template_sha256": file_sha256(paths["runtime_template"]),
            "runtime_template_record_sha256": file_sha256(paths["runtime_template_record"]),
            "runtime_build_id": runtime_record["identity"]["build_id"],
            "runtime_validation_sha256": file_sha256(paths["runtime_template_validation"]),
            "runtime_validation_passed": True,
            "population_mode": "copy_and_append_inside_fragment_runtime_placeholders",
        },
        "render_rules": {"version": RENDER_RULE_VERSION, "sha256": RENDER_RULE_HASH, "rules": RENDER_RULES},
        "geometry_truth": {"role": "flow_layout", "schema_version": "4.0.0", "sha256": file_sha256(paths["flow_layout"]), "exclusive": True},
        "text_truth": {"role": "flow_text_layout", "schema_version": "4.0.0", "sha256": file_sha256(paths["flow_text_layout"]), "verbatim": True},
        "hierarchy": {
            "counts": hierarchy_counts,
            "placement_role_distribution": deepcopy(runtime_record["hierarchy"]["placement_role_distribution"]),
            "primitive_type_counts": primitive_counts,
            "fragment_records": deepcopy(runtime_record["hierarchy"]["fragment_records"]),
            "placeholder_consumption": consumption,
        },
        "rendered_text": text_records,
        "embedded_assets": asset_records,
        "capacity": {
            "policy_version": values["slot_capacity_policy"]["policy_version"],
            "allocation_hash": values["slot_capacity_plan"]["allocation_hash"],
            "resolved_allocation_hash": assignment["allocation_hash"],
            "support_route_contract": deepcopy(runtime_record["capacity_lineage"]["support_route_contract"]),
            "flow_groups": deepcopy(values["slot_capacity_plan"]["flow_groups"]),
            "support_fragments": [deepcopy(item) for item in assignment["fragments"] if item["route_id"] is not None],
            "warnings": warning_records,
        },
        "output": {
            "poster_svg_path": "poster_flow.svg",
            "poster_svg_sha256": file_sha256(poster_path),
            "svg_element_count": len(elements),
            "svg_element_id_count": sum(item.get("id") is not None for item in elements),
            "svg_group_count": sum(_local(item.tag) == "g" for item in elements),
            "svg_text_element_count": sum(_local(item.tag) == "text" for item in elements),
            "svg_image_element_count": sum(_local(item.tag) == "image" for item in elements),
            "runtime_placeholder_count": len(consumption),
            "populated_placeholder_count": sum(item["consumption_mode"] == "populated" for item in consumption),
            "structural_placeholder_count": sum(item["consumption_mode"] == "structural" for item in consumption),
            "text_block_count": len(text_records),
            "text_line_count": sum(len(item["lines"]) for item in text_records),
            "embedded_image_count": len(asset_records),
            "bullet_marker_count": sum(item["text_role"] == "bullet" for item in text_records),
            "renderer_added_surface_count": 0,
            "renderer_added_stroke_count": 0,
        },
        "warnings": warning_records,
        "phase_boundary": {
            "phase": "4A-v2", "runtime_template_modified_in_place": False,
            "capacity_allocator_invoked": False, "renderer_invoked": True,
            "poster_svg_generated": True, "render_manifest_generated": True,
            "full_validation_requested": True, "preview_generated": False,
            "side_by_side_generated": False, "visual_critic_invoked": False,
            "revision_or_refinement_invoked": False, "module5_invoked": False,
            "external_api_or_network_invoked": False,
        },
    }
    return poster_path, manifest


__all__ = [
    "BACKEND_VERSION", "MANIFEST_VERSION", "RENDERER_VERSION", "RENDER_RULE_HASH",
    "RENDER_RULES", "FragmentHierarchicalRendererError", "load_fragment_phase4a_inputs",
    "render_fragment_hierarchical_svg",
]
