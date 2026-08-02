"""Deterministic hierarchical SVG population renderer (Phase 4A)."""

from __future__ import annotations

import base64
from collections import Counter
from copy import deepcopy
from pathlib import Path
import re
from typing import Any, Mapping
import xml.etree.ElementTree as ET

from .hierarchical_common import (
    PROFILE, HierarchicalPhase2Error, canonical_sha256, file_sha256, load_json,
    png_dimensions, relative_path,
)
from .runtime_template_validator import validate_runtime_template


SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)
RENDERER_VERSION = "1.0.0"
BACKEND_VERSION = "0.9.0"
MANIFEST_VERSION = "2.0.0"
RENDER_RULE_VERSION = "2.0.0"
BLUE = "#244f88"
WHITE = "#ffffff"
PALETTE = {BLUE, "#eef3f9", WHITE, "#1f2933", "#364152"}
PT_TO_MM = 25.4 / 72.0
RENDER_RULES = {
    "version": RENDER_RULE_VERSION,
    "runtime": "copy the passed Phase 3 runtime SVG and append content only inside its existing placeholders",
    "geometry": "copy every bbox, line x, and baseline verbatim from Flow Layout v2 and Flow Text Layout v2",
    "text": "render only approved immutable Text Layout lines; do not wrap, align, resize, or rewrite",
    "assets": "embed only registry-selected hash-verified PNG bytes into the matching Visual bbox",
    "surfaces": "do not add cards, borders, macro bars, subsection rules, or other structural surfaces",
    "markers": "add one brand_blue circle marker for each bullet TextRegion inside its parent Primitive bbox",
    "palette": "consume resolved Design Contract color roles; never infer a visible text color",
    "fonts": "consume requested/resolved/fallback font metadata and the resolved CSS family list verbatim",
}
RENDER_RULE_HASH = canonical_sha256(RENDER_RULES)


class HierarchicalRendererError(HierarchicalPhase2Error):
    """Raised before a poster is committed when a Phase 4A contract fails."""


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _fmt(value: float) -> str:
    text = f"{float(value):.4f}".rstrip("0").rstrip(".")
    return text if text else "0"


def _safe_id(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "-", value)


def _safe_parse_svg(path: Path) -> ET.ElementTree:
    raw = path.read_bytes()
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise HierarchicalRendererError(f"Unsafe XML declaration in {path}")
    try:
        tree = ET.parse(path)
    except (OSError, ET.ParseError) as exc:
        raise HierarchicalRendererError(f"Cannot parse runtime SVG: {exc}") from exc
    forbidden = {"script", "foreignObject", "iframe", "object", "embed", "use"}
    for element in tree.getroot().iter():
        if _local(element.tag) in forbidden:
            raise HierarchicalRendererError(f"Unsafe SVG element: {_local(element.tag)}")
        for name in element.attrib:
            if _local(name).lower().startswith("on"):
                raise HierarchicalRendererError(f"Unsafe SVG event attribute: {name}")
    return tree


def _input_record(role: str, path: Path, value: Mapping[str, Any] | None, output_dir: Path) -> dict[str, Any]:
    return {
        "artifact_role": role,
        "path": relative_path(path, output_dir),
        "sha256": file_sha256(path),
        "schema_version": value.get("schema_version") if value else None,
        "artifact_type": value.get("artifact_type") if value else "image/svg+xml",
        "document_id": value.get("document_id") if value else None,
    }


def load_phase4a_inputs(
    *, runtime_dir: Path, phase2_dir: Path, module3_dir: Path, output_dir: Path,
) -> tuple[dict[str, Path], dict[str, dict[str, Any]], list[dict[str, Any]]]:
    names = {
        "runtime_template": (runtime_dir, "runtime_template.svg"),
        "runtime_template_record": (runtime_dir, "runtime_template_record.json"),
        "runtime_template_validation": (runtime_dir, "runtime_template_validation_report.json"),
        "fitted_content": (phase2_dir, "fitted_poster_content.flow.json"),
        "resolved_design_tokens": (phase2_dir, "resolved_design_tokens.json"),
        "flow_layout": (phase2_dir, "flow_layout.json"),
        "flow_text_layout": (phase2_dir, "flow_text_layout.json"),
        "slot_assignment": (phase2_dir, "slot_assignment.flow.json"),
        "template_selection": (phase2_dir, "template_selection.flow.json"),
        "phase2_feasibility": (phase2_dir, "phase2_feasibility_report.json"),
        "poster_content": (module3_dir, "poster_content.flow.json"),
        "poster_assets": (module3_dir, "poster_assets.flow.json"),
    }
    paths = {role: (root / name).resolve() for role, (root, name) in names.items()}
    for role, path in paths.items():
        if not path.is_file():
            raise HierarchicalRendererError(f"Missing Phase 4A direct input {role}: {path}")
    values = {role: load_json(path) for role, path in paths.items() if role != "runtime_template"}
    contract_v2 = values["resolved_design_tokens"].get("design_contract_version") == "2.0.0"
    versions = {
        "runtime_template_record": "2.0.0", "fitted_content": "3.0.0",
        "resolved_design_tokens": "2.0.0" if contract_v2 else "1.0.0",
        "flow_layout": "3.0.0" if contract_v2 else "2.0.0",
        "flow_text_layout": "3.0.0" if contract_v2 else "2.0.0", "slot_assignment": "4.0.0",
        "template_selection": "2.0.0", "poster_content": "5.0.0", "poster_assets": "1.1.0",
    }
    for role, version in versions.items():
        if values[role].get("schema_version") != version:
            raise HierarchicalRendererError(f"Unexpected {role} schema version")
    if values["runtime_template_validation"].get("valid") is not True:
        raise HierarchicalRendererError("Phase 3 runtime validation is not passed")
    if values["phase2_feasibility"].get("status") != "passed":
        raise HierarchicalRendererError("Phase 2 feasibility gate is not passed")
    if values["flow_layout"].get("status") != "feasible" or values["flow_text_layout"].get("status") != "placed":
        raise HierarchicalRendererError("Phase 2 layout/text placement is not feasible")
    document_ids = {values[role].get("document_id") for role in versions if role not in {"runtime_template_record"}}
    document_ids.add(values["runtime_template_record"].get("document_id"))
    if len(document_ids) != 1:
        raise HierarchicalRendererError("Phase 1-3 document IDs differ")
    expected_template_id = values["runtime_template_record"].get("template", {}).get("template_id")
    if not expected_template_id:
        raise HierarchicalRendererError("Runtime template record lacks a template identity")
    for role in ("template_selection", "slot_assignment", "fitted_content"):
        template_id = values[role].get("selected_template_id") or values[role].get("template_id")
        if template_id != expected_template_id:
            raise HierarchicalRendererError(
                f"{role} template {template_id!r} differs from runtime template {expected_template_id!r}"
            )
    record = values["runtime_template_record"]
    if record.get("output", {}).get("runtime_template_sha256") != file_sha256(paths["runtime_template"]):
        raise HierarchicalRendererError("Runtime template hash differs from its Phase 3 record")
    independent = validate_runtime_template(
        runtime_svg=paths["runtime_template"], record=record, record_base_dir=runtime_dir,
    )
    if not independent.get("valid"):
        raise HierarchicalRendererError("Independent Phase 3 runtime validation failed at Phase 4A entry")
    phase3_inputs = {item["artifact_role"]: item for item in record.get("direct_inputs", [])}
    for role in ("flow_layout", "flow_text_layout", "fitted_content", "resolved_design_tokens", "poster_content", "poster_assets", "template_selection", "slot_assignment", "phase2_feasibility"):
        if role not in phase3_inputs or phase3_inputs[role].get("sha256") != file_sha256(paths[role]):
            raise HierarchicalRendererError(f"Phase 3 direct-input chain differs for {role}")
    direct = [_input_record(role, paths[role], values.get(role), output_dir) for role in names]
    return paths, values, direct


def _content_indexes(fitted: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    macros: dict[str, Any] = {}; subs: dict[str, Any] = {}; primitives: dict[str, Any] = {}
    for projection in fitted["slot_projections"]:
        macro = projection["macro_section"]; macros[macro["section_id"]] = macro
        for subsection in macro["subsections"]:
            subs[subsection["subsection_id"]] = subsection
            for primitive in subsection["primitives"]:
                primitives[primitive["primitive_id"]] = primitive
    return {"macros": macros, "subsections": subs, "primitives": primitives}


def _grounding(value: Mapping[str, Any]) -> dict[str, Any]:
    source = value.get("grounding", value)
    return {
        "source_ids": list(source.get("source_ids", [])),
        "claim_ids": list(source.get("claim_ids", [])),
        "evidence_ids": list(source.get("evidence_ids", [])),
        "contribution_ids": list(source.get("contribution_ids", [])),
        "semantic_field_lineage": list(source.get("semantic_field_lineage", [])),
    }


def primitive_atoms(primitive: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Return ordered, individually grounded visible atoms for one primitive."""
    primitive_id = primitive["primitive_id"]; kind = primitive["primitive_type"]
    payload = primitive["payload"]; default = _grounding(primitive); atoms: list[dict[str, Any]] = []
    def add(atom_id: str, atom_kind: str, text: str, ground: Mapping[str, Any] | None = None) -> None:
        atoms.append({"atom_id": atom_id, "atom_kind": atom_kind, "text": text, "grounding": _grounding(ground) if ground else default})
    if kind in {"short_lede", "takeaway"}:
        add(f"{primitive_id}:text", kind, payload["text"])
    elif kind == "bullet_list":
        for item in payload["items"]: add(item["item_id"], "bullet_item", item["text"], item)
    elif kind == "numbered_steps":
        for step in payload["steps"]:
            add(step["step_id"], "numbered_step", f"{step['order']}. {step['title']} — {step['description']}", step)
    elif kind == "comparison":
        for item in payload["items"]:
            add(f"{item['item_id']}:label", "comparison_label", item["label"], item)
            add(f"{item['item_id']}:statement", "comparison_body", item["statement"], item)
    elif kind == "compact_table":
        for column_index, column in enumerate(payload["columns"]):
            add(f"{primitive_id}:header:{column_index}", "table_header", column)
        for row in payload["rows"]:
            for cell in row["cells"]:
                add(f"{primitive_id}:row:{row['row_index']}:cell:{cell['column_index']}", "table_body", cell["value"])
    elif kind == "example_box":
        add(f"{primitive_id}:title", "inline_label", payload["title"])
        add(f"{primitive_id}:setup", "example_setup", payload["setup"]["text"], payload["setup"])
        add(f"{primitive_id}:observation", "example_observation", payload["observation"]["text"], payload["observation"])
    elif kind == "figure_caption":
        add(f"{primitive_id}:caption", "caption", payload["text"])
    elif kind == "figure_annotation":
        for index, annotation in enumerate(payload["annotations"], 1):
            add(f"{primitive_id}:annotation:{index}", "annotation", f"{annotation['target_label']}: {annotation['text']}", annotation)
    elif kind == "evidence_interpretation":
        add(f"{primitive_id}:statement", "evidence_interpretation", payload["statement"])
        for index, condition in enumerate(payload["conditions"], 1):
            add(f"{primitive_id}:condition:{index}", "evidence_condition", condition)
    elif kind == "limitation_callout":
        add(f"{primitive_id}:statement", "limitation_statement", payload["statement"])
        add(f"{primitive_id}:scope", "limitation_scope", payload["scope"])
    elif kind == "figure":
        pass
    else:
        raise HierarchicalRendererError(f"Unsupported Phase 4A primitive type: {kind}")
    return atoms


def _trace(layout_id: str, objects: Mapping[str, Mapping[str, Any]], indexes: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    macro = subsection = primitive = slot = None; current: str | None = layout_id; seen: set[str] = set()
    while current and current not in seen:
        seen.add(current)
        if current in indexes["primitives"]: primitive = primitive or current
        if current in indexes["subsections"]: subsection = subsection or current; macro = macro or indexes["subsections"][current]["parent_section_id"]
        if current in indexes["macros"]: macro = macro or current
        obj = objects.get(current)
        if obj and obj.get("slot_id"): slot = slot or obj["slot_id"]
        current = obj.get("parent_id") if obj else None
    return {"macro_section_id": macro, "subsection_id": subsection, "primitive_id": primitive, "slot_id": slot}


def _text_atom_map(text_layout: Mapping[str, Any], indexes: Mapping[str, Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    grouped: dict[str, list[Mapping[str, Any]]] = {}
    for block in text_layout["text_blocks"]:
        if block["parent_id"] in indexes["primitives"]:
            grouped.setdefault(block["parent_id"], []).append(block)
    result: dict[str, dict[str, Any]] = {}
    for primitive_id, blocks in grouped.items():
        atoms = primitive_atoms(indexes["primitives"][primitive_id])
        if len(atoms) != len(blocks):
            raise HierarchicalRendererError(f"Text atom count differs for {primitive_id}: {len(atoms)} != {len(blocks)}")
        for block, atom in zip(blocks, atoms):
            if block["text"] != atom["text"]:
                raise HierarchicalRendererError(f"Text Layout rewrites content atom {atom['atom_id']}")
            result[block["id"]] = atom
    return result


def _placeholder_map(root: ET.Element) -> dict[str, ET.Element]:
    result: dict[str, ET.Element] = {}
    for element in root.iter():
        if element.get("data-p2p-placeholder") != "true": continue
        object_id = element.get("data-p2p-layout-object-id")
        if not object_id or object_id in result:
            raise HierarchicalRendererError(f"Duplicate or missing runtime placeholder object ID: {object_id}")
        result[object_id] = element
    return result


def _asset_records(
    *, assets: Mapping[str, Any], fitted: Mapping[str, Any], layout: Mapping[str, Any], registry_path: Path, output_dir: Path,
) -> dict[str, dict[str, Any]]:
    registry = {item["source_id"]: item for item in assets["assets"]}
    assignments = {item["source_id"]: item for item in fitted["visual_assignments"]}
    visuals = {item["source_id"]: item for item in layout["objects"] if item["object_type"] == "Visual" and item.get("visibility") == "visible"}
    if set(registry) != set(assignments) or set(visuals) != set(assignments):
        raise HierarchicalRendererError("Asset registry, Visual Assignment, and Layout Visual IDs differ")
    records: dict[str, dict[str, Any]] = {}
    registry_root = registry_path.parent.resolve()
    for source_id in sorted(assignments):
        entry = registry[source_id]; candidate = (registry_root / entry["asset_path"]).resolve()
        try: candidate.relative_to(registry_root.parents[2])
        except ValueError as exc: raise HierarchicalRendererError(f"Asset escapes evaluation root: {source_id}") from exc
        if not candidate.is_file() or file_sha256(candidate) != entry["asset_sha256"]:
            raise HierarchicalRendererError(f"Asset hash mismatch: {source_id}")
        width_px, height_px = png_dimensions(candidate); ratio = width_px / height_px; visual = visuals[source_id]
        if abs(ratio - float(visual["source_aspect_ratio"])) > 1e-6:
            raise HierarchicalRendererError(f"Asset aspect ratio differs from Flow Layout: {source_id}")
        assignment = assignments[source_id]
        if entry["section_id"] != assignment["section_id"] or entry["subsection_id"] != assignment["subsection_id"]:
            raise HierarchicalRendererError(f"Asset semantic assignment differs: {source_id}")
        raw = candidate.read_bytes()
        records[source_id] = {
            "source_id": source_id, "registry_path": entry["asset_path"],
            "resolved_path": relative_path(candidate, output_dir), "asset_type": entry["asset_type"],
            "detected_media_type": "image/png", "asset_sha256": entry["asset_sha256"],
            "embedded_payload_sha256": file_sha256(candidate), "pixel_width": width_px, "pixel_height": height_px,
            "source_aspect_ratio": round(ratio, 8), "layout_object_id": visual["id"], "bbox": deepcopy(visual["bbox"]),
            "fit": visual["fit"], "crop": visual["crop"], "section_id": assignment["section_id"],
            "subsection_id": assignment["subsection_id"], "scientific_role": assignment["scientific_role"],
            "communication_role": assignment["communication_role"], "content_intent": assignment["content_intent"],
            "grounding": _grounding(assignment), "data_uri": "data:image/png;base64," + base64.b64encode(raw).decode("ascii"),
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
    typography = block["typography"]; text_id = block["id"]
    contract_v2 = typography.get("design_contract_version") == "2.0.0"
    color_role = typography.get("color_role")
    fill_value = typography.get("fill")
    if contract_v2:
        if not color_role or not fill_value:
            raise HierarchicalRendererError(f"Design Contract 2.0 text lacks color metadata: {text_id}")
        if color_role not in color_roles or str(color_roles[color_role]).lower() != str(fill_value).lower():
            raise HierarchicalRendererError(f"Resolved text color differs from its Design Contract role: {text_id}")
        required_font_fields = {
            "font_family_role", "requested_font_family", "font_family_candidates",
            "resolved_font_family", "font_fallback", "font_fallback_state",
            "font_resolution_method", "font_family_css",
        }
        missing_font_fields = sorted(required_font_fields - set(typography))
        if missing_font_fields:
            raise HierarchicalRendererError(
                f"Design Contract 2.0 text lacks font resolution metadata: {text_id}: {missing_font_fields}"
            )
    fill = str(fill_value if fill_value is not None else (WHITE if block["text_role"] in {"poster_title", "authors", "macro_section_title"} else BLUE)).lower()
    font_family = str(typography.get("font_family_css") if contract_v2 else typography["font_family"])
    group_id = f"render-{_safe_id(text_id)}"
    attrs = {
        "id": group_id, "data-p2p-rendered": "true", "data-p2p-render-kind": "text",
        "data-p2p-object-id": block["layout_object_id"], "data-p2p-parent-id": block["parent_id"],
        "data-p2p-object-type": "TextRegion", "data-p2p-flow-order": str(placeholder.get("data-p2p-flow-order", "")),
        "data-p2p-text-block-id": text_id, "data-p2p-layout-object-id": block["layout_object_id"],
        "data-p2p-text-role": block["text_role"], "data-p2p-token-id": block["design_token_id"],
        "data-p2p-alignment-role": block["alignment_role"], "data-p2p-alignment": block["alignment"],
        "data-p2p-text-anchor": block["text_anchor"], "data-p2p-anchor-x": _fmt(block["anchor_x"]),
        "data-p2p-content-atom-id": atom["atom_id"] if atom else "",
        "data-p2p-content-block-id": atom["atom_id"] if atom else text_id,
        "data-p2p-content-atom-kind": atom["atom_kind"] if atom else "hierarchy_title",
        "data-p2p-visible-text-sha256": canonical_sha256(block["text"]),
        "data-p2p-x": _fmt(block["bbox"]["x"]), "data-p2p-y": _fmt(block["bbox"]["y"]),
        "data-p2p-width": _fmt(block["bbox"]["width"]), "data-p2p-height": _fmt(block["bbox"]["height"]),
        "data-p2p-font-size-pt": _fmt(typography["font_size_pt"]),
        "data-p2p-color-role": str(color_role or "legacy"),
        "data-p2p-resolved-fill": fill,
        "data-p2p-font-family-role": str(typography.get("font_family_role", "legacy")),
        "data-p2p-requested-font-family": str(typography.get("requested_font_family", typography.get("font_family", ""))),
        "data-p2p-resolved-font-family": str(typography.get("resolved_font_family", typography.get("font_family", ""))),
        "data-p2p-font-fallback-state": str(typography.get("font_fallback_state", "legacy")),
    }
    for key, value in lineage.items(): attrs[f"data-p2p-{key.replace('_', '-')}"] = str(value or "")
    group = ET.SubElement(placeholder, f"{{{SVG_NS}}}g", attrs)
    ground = atom["grounding"] if atom else {key: [] for key in ("source_ids", "claim_ids", "evidence_ids", "contribution_ids", "semantic_field_lineage")}
    _record_grounding(group, ground)
    rendered_ids: list[str] = []
    if block["text_role"] == "bullet":
        if primitive_bbox is None: raise HierarchicalRendererError(f"Bullet has no Primitive bbox: {text_id}")
        first = block["line_boxes"][0]; radius = 0.65
        cx = max(float(primitive_bbox["x"]) + radius + 0.15, float(first["bbox"]["x"]) - 2.0)
        cy = float(first["baseline_y"]) - float(typography["font_size_pt"]) * PT_TO_MM * 0.28
        marker_id = f"{group_id}-marker"
        ET.SubElement(group, f"{{{SVG_NS}}}circle", {
            "id": marker_id, "data-p2p-rendered": "true", "data-p2p-render-kind": "bullet-marker",
            "data-p2p-layout-object-id": block["layout_object_id"], "cx": _fmt(cx), "cy": _fmt(cy),
            "r": _fmt(radius), "fill": str(color_roles.get("brand_blue", BLUE)).lower(),
        })
        rendered_ids.append(marker_id)
    if len(block["lines"]) != len(block["line_boxes"]):
        raise HierarchicalRendererError(f"Line boxes incomplete: {text_id}")
    for index, (line, line_box) in enumerate(zip(block["lines"], block["line_boxes"]), 1):
        if line != line_box["text"]:
            raise HierarchicalRendererError(f"Line content differs from line box: {text_id}")
        line_id = f"{group_id}-line-{index}"
        text = ET.SubElement(group, f"{{{SVG_NS}}}text", {
            "id": line_id, "data-p2p-rendered": "true", "data-p2p-render-kind": "text-line",
            "data-p2p-line-index": str(index), "x": _fmt(line_box["anchor_x"]),
            "y": _fmt(line_box["baseline_y"]), "fill": fill,
            "font-family": font_family,
            "font-size": _fmt(float(typography["font_size_pt"]) * PT_TO_MM),
            "font-weight": str(typography["font_weight"]), "text-anchor": line_box["text_anchor"],
        }); text.text = line; rendered_ids.append(line_id)
    return {
        "text_block_id": text_id, "layout_object_id": block["layout_object_id"], "parent_id": block["parent_id"],
        "text_role": block["text_role"], "content_atom_id": atom["atom_id"] if atom else None,
        "content_atom_kind": atom["atom_kind"] if atom else "hierarchy_title",
        "text_sha256": canonical_sha256(block["text"]), "text": block["text"], "lines": deepcopy(block["lines"]),
        "line_boxes": deepcopy(block["line_boxes"]), "bbox": deepcopy(block["bbox"]),
        "font_family": font_family, "font_size_pt": typography["font_size_pt"],
        "font_weight": typography["font_weight"], "alignment_policy": "flow_text_layout_verbatim",
        "design_contract_version": typography.get("design_contract_version", "1.0.0"),
        "alignment_role": block["alignment_role"], "alignment": block["alignment"], "text_anchor": block["text_anchor"], "anchor_x": block["anchor_x"],
        "design_token_id": block["design_token_id"], "color_role": color_role, "fill": fill,
        "font_family_role": typography.get("font_family_role"),
        "requested_font_family": typography.get("requested_font_family"),
        "font_family_candidates": deepcopy(typography.get("font_family_candidates")),
        "resolved_font_family": typography.get("resolved_font_family"),
        "font_fallback": typography.get("font_fallback"),
        "font_fallback_state": typography.get("font_fallback_state"),
        "font_resolution_method": typography.get("font_resolution_method"),
        "font_family_css": typography.get("font_family_css"),
        "grounding": deepcopy(ground),
        "lineage": dict(lineage), "rendered_group_id": group_id, "rendered_element_ids": rendered_ids,
    }, rendered_ids


def _serialize(tree: ET.ElementTree, target: Path) -> None:
    ET.indent(tree, space="  ")
    temporary = target.with_name(f".{target.name}.tmp")
    tree.write(temporary, encoding="utf-8", xml_declaration=True)
    temporary.replace(target)


def crop_warning_records(assets: list[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Expose the deterministic upstream-crop warning policy for contract tests."""
    return [
        {"code": "FIGURE_SOURCE_CAPTION_CROP", "severity": "warning", "source_id": asset["source_id"], "message": "Upstream Layout explicitly requests cropping; source-caption inclusion must be reviewed."}
        for asset in assets if asset.get("crop")
    ]


def render_hierarchical_svg(
    *, runtime_dir: Path, phase2_dir: Path, module3_dir: Path, output_dir: Path,
    paper_slug: str = "resnet",
) -> tuple[Path, dict[str, Any]]:
    """Populate the exact Phase 3 runtime template and return poster + Manifest v2."""
    paths, values, direct = load_phase4a_inputs(
        runtime_dir=runtime_dir, phase2_dir=phase2_dir, module3_dir=module3_dir, output_dir=output_dir,
    )
    layout = values["flow_layout"]; text_layout = values["flow_text_layout"]; fitted = values["fitted_content"]
    color_roles = values["resolved_design_tokens"].get("color_roles", {})
    indexes = _content_indexes(fitted); atom_map = _text_atom_map(text_layout, indexes)
    tree = _safe_parse_svg(paths["runtime_template"]); root = tree.getroot(); placeholders = _placeholder_map(root)
    object_by_id = {item["id"]: item for item in layout["objects"]}
    runtime_records = {item["layout_object_id"]: item for item in values["runtime_template_record"]["hierarchy"]["placeholder_records"]}
    if set(placeholders) != set(runtime_records):
        raise HierarchicalRendererError("Runtime SVG and runtime record placeholder sets differ")
    assets = _asset_records(
        assets=values["poster_assets"], fitted=fitted, layout=layout,
        registry_path=paths["poster_assets"], output_dir=output_dir,
    )
    text_records: list[dict[str, Any]] = []; rendered_by_layout: dict[str, list[str]] = {}
    for block in text_layout["text_blocks"]:
        object_id = block["layout_object_id"]
        if object_id not in placeholders: raise HierarchicalRendererError(f"Missing text placeholder: {object_id}")
        lineage = _trace(object_id, object_by_id, indexes); primitive = lineage["primitive_id"]
        primitive_bbox = object_by_id[primitive]["bbox"] if primitive else None
        atom = atom_map.get(block["id"])
        record, element_ids = _render_text(
            placeholder=placeholders[object_id], block=block, atom=atom, lineage=lineage, primitive_bbox=primitive_bbox,
            color_roles=color_roles,
        )
        text_records.append(record); rendered_by_layout[object_id] = element_ids
    asset_manifest: list[dict[str, Any]] = []
    for source_id in sorted(assets):
        asset = assets[source_id]; object_id = asset["layout_object_id"]; placeholder = placeholders.get(object_id)
        if placeholder is None: raise HierarchicalRendererError(f"Missing Visual placeholder: {object_id}")
        group_id = f"render-visual-{_safe_id(source_id)}"; image_id = f"{group_id}-image"; bbox = asset["bbox"]
        group = ET.SubElement(placeholder, f"{{{SVG_NS}}}g", {
            "id": group_id, "data-p2p-rendered": "true", "data-p2p-render-kind": "visual",
            "data-p2p-object-id": object_id, "data-p2p-parent-id": str(placeholder.get("data-p2p-parent-object-id", "")),
            "data-p2p-object-type": "Visual", "data-p2p-flow-order": str(placeholder.get("data-p2p-flow-order", "")),
            "data-p2p-layout-object-id": object_id, "data-p2p-source-id": source_id,
            "data-p2p-x": _fmt(bbox["x"]), "data-p2p-y": _fmt(bbox["y"]),
            "data-p2p-width": _fmt(bbox["width"]), "data-p2p-height": _fmt(bbox["height"]),
            "data-p2p-section-id": asset["section_id"], "data-p2p-subsection-id": asset["subsection_id"],
        }); _record_grounding(group, asset["grounding"])
        ET.SubElement(group, f"{{{SVG_NS}}}image", {
            "id": image_id, "data-p2p-rendered": "true", "data-p2p-render-kind": "asset-image",
            "data-p2p-layout-object-id": object_id, "data-p2p-source-id": source_id,
            "x": _fmt(bbox["x"]), "y": _fmt(bbox["y"]), "width": _fmt(bbox["width"]),
            "height": _fmt(bbox["height"]), "preserveAspectRatio": "none", "href": asset["data_uri"],
        })
        rendered_by_layout[object_id] = [image_id]
        public = {key: value for key, value in asset.items() if key != "data_uri"}
        public.update({
            "final_viewport_bbox": deepcopy(bbox), "final_fitted_bbox": deepcopy(bbox),
            "embedded_status": "embedded", "rendered_group_id": group_id, "rendered_element_id": image_id,
        })
        asset_manifest.append(public)
    visible_text_by_layout: dict[str, list[str]] = {}
    grounding_by_layout: dict[str, list[dict[str, Any]]] = {}
    for record in text_records:
        visible_text_by_layout.setdefault(record["layout_object_id"], []).append(record["text"])
        grounding_by_layout.setdefault(record["layout_object_id"], []).append(record["grounding"])
    consumption = []
    for record in values["runtime_template_record"]["hierarchy"]["placeholder_records"]:
        object_id = record["layout_object_id"]; rendered = rendered_by_layout.get(object_id, [])
        consumption.append({
            "placeholder_element_id": record["element_id"], "layout_object_id": object_id,
            "object_type": record["object_type"], "parent_object_id": record["parent_object_id"],
            "placeholder_type": record["placeholder_type"], "consumption_count": 1,
            "consumption_mode": "populated" if rendered else "structural",
            "rendered_status": "rendered" if rendered else "structural_preserved",
            "rendered_element_ids": rendered, "bbox": deepcopy(record["bbox"]),
            "design_token_id": record["design_token_id"], "macro_section_id": record.get("macro_section_id"),
            "subsection_id": record.get("subsection_id"), "primitive_id": record.get("primitive_id"),
            "slot_id": record.get("slot_id"), "source_id": record.get("source_id"),
            "flow_order": record.get("flow_order"), "visibility": record.get("visibility"),
            "content_reference": record.get("content_reference"),
            "visible_text_sha256": canonical_sha256(visible_text_by_layout[object_id]) if object_id in visible_text_by_layout else None,
            "grounding_references": grounding_by_layout.get(object_id, []),
        })
    root.set("data-p2p-populated-poster", "true")
    root.set("data-p2p-renderer-version", RENDERER_VERSION)
    root.set("data-p2p-render-rule-hash", RENDER_RULE_HASH)
    root.set("data-p2p-runtime-template-sha256", file_sha256(paths["runtime_template"]))
    root.set("data-p2p-flow-layout-sha256", file_sha256(paths["flow_layout"]))
    root.set("data-p2p-flow-text-layout-sha256", file_sha256(paths["flow_text_layout"]))
    input_hashes = {item["artifact_role"]: item["sha256"] for item in direct}
    build_id = "sha256:" + canonical_sha256({"renderer_version": RENDERER_VERSION, "render_rule_hash": RENDER_RULE_HASH, "direct_input_hashes": input_hashes})
    root.set("data-p2p-render-build-id", build_id)
    output_dir.mkdir(parents=True, exist_ok=True); poster_path = output_dir / "poster_flow.svg"
    _serialize(tree, poster_path)
    hierarchy_counts = {
        "macro_sections": len(indexes["macros"]), "subsections": len(indexes["subsections"]),
        "primitives": len(indexes["primitives"]), "visuals": len(asset_manifest),
        "captions": sum(item["primitive_type"] == "figure_caption" for item in indexes["primitives"].values()),
        "annotations": sum(len(item["payload"]["annotations"]) for item in indexes["primitives"].values() if item["primitive_type"] == "figure_annotation"),
    }
    primitive_counts = dict(sorted(Counter(item["primitive_type"] for item in indexes["primitives"].values()).items()))
    warnings = deepcopy(values["runtime_template_record"].get("warnings", []))
    warnings.extend(crop_warning_records(asset_manifest))
    svg_elements = list(root.iter())
    manifest = {
        "artifact_type": "paper2poster.experimental.svg_flow.hierarchical_render_manifest",
        "schema_version": MANIFEST_VERSION, "profile": PROFILE, "document_id": fitted["document_id"],
        "status": "rendered", "backend": {"backend_id": "experimental_hierarchical_svg_flow", "backend_version": BACKEND_VERSION, "renderer_version": RENDERER_VERSION},
        "build": {"build_id": build_id, "build_timestamp": "1970-01-01T00:00:00Z", "timestamp_policy": "deterministic-epoch-not-written-to-svg", "render_rule_version": RENDER_RULE_VERSION, "render_rule_hash": RENDER_RULE_HASH},
        "template": deepcopy(values["runtime_template_record"]["template"]),
        "direct_inputs": direct,
        "runtime_provenance": {
            "runtime_template_sha256": file_sha256(paths["runtime_template"]),
            "runtime_template_record_sha256": file_sha256(paths["runtime_template_record"]),
            "runtime_template_build_id": values["runtime_template_record"]["build"]["build_id"],
            "runtime_validation_sha256": file_sha256(paths["runtime_template_validation"]),
            "runtime_validation_passed": True, "population_mode": "copy_and_append_inside_existing_placeholders",
        },
        "geometry_truth": {"artifact_role": "flow_layout", "sha256": file_sha256(paths["flow_layout"]), "schema_version": values["flow_layout"].get("schema_version"), "exclusive_final_geometry_truth": True},
        "text_truth": {"artifact_role": "flow_text_layout", "sha256": file_sha256(paths["flow_text_layout"]), "schema_version": values["flow_text_layout"].get("schema_version"), "line_boxes_and_baselines_verbatim": True},
        "hierarchy": {"counts": hierarchy_counts, "primitive_type_counts": primitive_counts, "placeholder_consumption": consumption},
        "rendered_text": text_records, "embedded_assets": asset_manifest,
        "output": {
            "poster_svg_path": "poster_flow.svg", "poster_svg_sha256": file_sha256(poster_path),
            "svg_element_count": len(svg_elements), "svg_element_id_count": sum(bool(item.get("id")) for item in svg_elements),
            "svg_group_count": sum(_local(item.tag) == "g" for item in svg_elements),
            "svg_text_element_count": sum(_local(item.tag) == "text" for item in svg_elements),
            "svg_image_element_count": sum(_local(item.tag) == "image" for item in svg_elements),
            "placeholder_count": len(consumption), "populated_placeholder_count": sum(item["consumption_mode"] == "populated" for item in consumption),
            "structural_placeholder_count": sum(item["consumption_mode"] == "structural" for item in consumption),
            "text_block_count": len(text_records), "text_line_count": sum(len(item["lines"]) for item in text_records),
            "embedded_image_count": len(asset_manifest), "bullet_marker_count": sum(item["text_role"] == "bullet" for item in text_records),
            "renderer_added_surface_count": 0, "renderer_added_stroke_count": 0,
        },
        "header_components": deepcopy(values["runtime_template_record"]["header_components"]),
        "warnings": warnings,
        "phase_boundary": {
            "phase": "4A", "paper": paper_slug, "template_selection_changed": False,
            "runtime_template_modified_in_place": False, "scaffold_generated": False,
            "poster_svg_generated": True, "render_manifest_generated": True,
            "full_validation_requested": True, "preview_generated": False, "phase4b_invoked": False,
            "visual_critic_invoked": False, "revision_invoked": False, "refinement_loop_invoked": False,
            "module5_invoked": False, "external_api_or_network_invoked": False,
        },
    }
    return poster_path, manifest


__all__ = [
    "BACKEND_VERSION", "MANIFEST_VERSION", "PALETTE", "PT_TO_MM", "RENDERER_VERSION",
    "RENDER_RULE_HASH", "RENDER_RULES", "HierarchicalRendererError", "load_phase4a_inputs",
    "crop_warning_records", "primitive_atoms", "render_hierarchical_svg",
]
