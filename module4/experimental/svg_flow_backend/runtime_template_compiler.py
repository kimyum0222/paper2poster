"""Deterministic Runtime Template Compiler for hierarchical SVG Flow."""

from __future__ import annotations

from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path
import re
from typing import Any, Mapping
import xml.etree.ElementTree as ET

from .hierarchical_common import PROFILE, HierarchicalPhase2Error, canonical_sha256, file_sha256, load_json, relative_path, schema_errors


SVG_NS = "http://www.w3.org/2000/svg"
COMPILER_VERSION = "1.0.0"
BACKEND_VERSION = "0.8.0"
RECORD_VERSION = "2.0.0"
DERIVATION_RULE_VERSION = "2.0.0"
PALETTE = {"blue": "#244f88", "light_blue": "#eef3f9", "white": "#ffffff"}
RUNTIME_OBJECT_TYPES = {
    "Header", "MacroSection", "MacroHeader", "MacroBody", "Subsection",
    "SubsectionHeader", "Primitive", "Visual", "Caption", "Annotation",
    "ComparisonItem", "ExampleBox", "FigureBundle", "TextRegion",
    "TableCell",
}
STRUCTURAL_TOKEN_IDS = {"header", "macro_body", "figure", "figure_bundle", "primitive_open", "visual_placeholder"}
PRIMITIVE_TOKEN_BY_TYPE = {
    "short_lede": "short_lede", "bullet_list": "bullet", "numbered_steps": "numbered_step",
    "equation_callout": "body", "key_number": "takeaway", "comparison": "comparison_body",
    "compact_table": "body", "example_box": "example_box_body", "figure": "figure",
    "figure_caption": "caption", "figure_annotation": "annotation",
    "evidence_interpretation": "evidence_interpretation", "limitation_callout": "evidence_interpretation",
    "takeaway": "takeaway",
}
DERIVATION_RULES = {
    "version": DERIVATION_RULE_VERSION,
    "source_copy": "parse and deterministically serialize the validated source SVG",
    "dynamic_slot_geometry": "replace marked Slot bbox only with the matching Flow Layout TemplateSlot bbox",
    "hierarchy": "instantiate one metadata-rich placeholder for every supported visible Flow Layout object",
    "geometry": "copy bbox verbatim from flow_layout.json v2; never calculate or repair",
    "text": "copy typography, color-role, requested/resolved font, fallback, alignment, and references from flow_text_layout.json v2; emit no text nodes",
    "surface": "use resolved blue-family roles; only token-declared primitive and structured table-cell surfaces receive local geometry",
    "assets": "emit Visual placeholders without image href or data URI",
    "legacy_patch": "do not call evaluation title-bar resize or author-size patch helpers",
}
DERIVATION_RULE_HASH = canonical_sha256(DERIVATION_RULES)


class RuntimeTemplateCompilerError(HierarchicalPhase2Error):
    """Raised when immutable Phase 3 inputs cannot be compiled safely."""


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _fmt(value: float) -> str:
    text = f"{float(value):.4f}".rstrip("0").rstrip(".")
    return text if text else "0"


def _safe_id(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "-", value)


def _parse_safe_svg(path: Path) -> ET.ElementTree:
    raw = path.read_bytes()
    upper = raw.upper()
    if b"<!DOCTYPE" in upper or b"<!ENTITY" in upper:
        raise RuntimeTemplateCompilerError(f"Unsafe XML declaration in {path}")
    try:
        tree = ET.parse(path)
    except (ET.ParseError, OSError) as exc:
        raise RuntimeTemplateCompilerError(f"Cannot parse source SVG {path}: {exc}") from exc
    forbidden_tags = {"script", "foreignObject", "iframe", "object", "embed", "use"}
    for element in tree.getroot().iter():
        if _local_name(element.tag) in forbidden_tags:
            raise RuntimeTemplateCompilerError(f"Unsafe SVG element {_local_name(element.tag)!r}")
        for name, value in element.attrib.items():
            local = _local_name(name).lower()
            if local.startswith("on") or local in {"href", "src"} and (value.startswith("http:") or value.startswith("https:") or value.startswith("data:")):
                raise RuntimeTemplateCompilerError(f"Unsafe SVG attribute {name!r}")
    return tree


def source_invariant_record(path: Path) -> dict[str, Any]:
    tree = _parse_safe_svg(path)
    root = tree.getroot()
    palette: set[str] = set()
    static_elements: list[dict[str, Any]] = []
    slot_topology: list[dict[str, Any]] = []
    for element in root.iter():
        for name in ("fill", "stroke"):
            value = element.get(name)
            if value and value.startswith("#"):
                palette.add(value.lower())
    for child in list(root):
        if child.get("data-p2p-runtime-generated") == "true":
            continue
        if child.get("data-p2p-slot") == "true":
            box = next((item for item in child.iter() if item.get("data-p2p-slot-box") == "true"), None)
            if box is None:
                raise RuntimeTemplateCompilerError(f"Slot {child.get('data-p2p-slot-id')!r} has no marked box")
            slot_topology.append({
                "slot_id": child.get("data-p2p-slot-id"),
                "placement": child.get("data-p2p-placement"),
                "element_id": child.get("id"),
                "style": {name: box.get(name) for name in ("fill", "stroke", "stroke-width", "rx") if box.get(name) is not None},
            })
            continue
        attrs = {name: value for name, value in sorted(child.attrib.items()) if not name.startswith("data-p2p-runtime-")}
        static_elements.append({"tag": _local_name(child.tag), "attributes": attrs})
    canvas = {
        "width": root.get("width"), "height": root.get("height"), "viewBox": root.get("viewBox"),
        "template_id": root.get("data-p2p-template-id"), "template_version": root.get("data-p2p-template-version"),
        "protocol_version": root.get("data-p2p-protocol-version"),
    }
    payload = {"canvas": canvas, "static_elements": static_elements, "slot_topology": slot_topology, "palette_allowlist": sorted(palette)}
    style_payload = {"static_styles": [{"tag": item["tag"], "style": {key: value for key, value in item["attributes"].items() if key in {"fill", "stroke", "stroke-width", "rx"}}} for item in static_elements], "slot_styles": [item["style"] for item in slot_topology], "palette": sorted(palette)}
    return {**payload, "source_invariant_fingerprint": canonical_sha256(payload), "source_style_fingerprint": canonical_sha256(style_payload)}


def _json_input_record(role: str, path: Path, value: Mapping[str, Any], output_dir: Path) -> dict[str, Any]:
    return {"artifact_role": role, "path": relative_path(path, output_dir), "sha256": file_sha256(path), "schema_version": value.get("schema_version"), "artifact_type": value.get("artifact_type"), "document_id": value.get("document_id")}


def _svg_input_record(role: str, path: Path, manifest: Mapping[str, Any], output_dir: Path) -> dict[str, Any]:
    return {"artifact_role": role, "path": relative_path(path, output_dir), "sha256": file_sha256(path), "schema_version": manifest.get("template_version"), "artifact_type": "image/svg+xml", "document_id": None}


def load_phase3_inputs(*, source_svg: Path, source_manifest: Path, phase2_dir: Path, module3_dir: Path, output_dir: Path) -> tuple[dict[str, Path], dict[str, dict[str, Any]], list[dict[str, Any]]]:
    phase2_names = {
        "template_selection": "template_selection.flow.json", "slot_assignment": "slot_assignment.flow.json",
        "fitted_content": "fitted_poster_content.flow.json", "resolved_design_tokens": "resolved_design_tokens.json",
        "typography_measurement": "flow_typography_measurement.json", "flow_layout": "flow_layout.json",
        "flow_text_layout": "flow_text_layout.json", "phase2_feasibility": "phase2_feasibility_report.json",
    }
    module3_names = {"poster_content": "poster_content.flow.json", "poster_assets": "poster_assets.flow.json"}
    paths = {role: (phase2_dir / name).resolve() for role, name in phase2_names.items()}
    paths.update({role: (module3_dir / name).resolve() for role, name in module3_names.items()})
    paths.update({"source_template_svg": source_svg.resolve(), "source_template_manifest": source_manifest.resolve()})
    values = {role: load_json(path) for role, path in paths.items() if role != "source_template_svg"}
    gate = values["phase2_feasibility"]
    if gate.get("status") != "passed" or not gate.get("checks", {}).get("hash_chain_valid"):
        raise RuntimeTemplateCompilerError("Phase 2 Feasibility Gate is not passed")
    contract_v2 = values["resolved_design_tokens"].get("design_contract_version") == "2.0.0"
    expected_versions = {
        "template_selection": "2.0.0", "slot_assignment": "4.0.0", "fitted_content": "3.0.0",
        "resolved_design_tokens": "2.0.0" if contract_v2 else "1.0.0",
        "typography_measurement": "2.0.0" if contract_v2 else "1.0.0",
        "flow_layout": "3.0.0" if contract_v2 else "2.0.0",
        "flow_text_layout": "3.0.0" if contract_v2 else "2.0.0",
        "poster_content": "5.0.0", "poster_assets": "1.1.0",
    }
    for role, version in expected_versions.items():
        if values[role].get("schema_version") != version:
            raise RuntimeTemplateCompilerError(f"Unexpected {role} schema version")
    for role, record in gate["artifact_chain"].items():
        if role not in paths:
            continue
        if file_sha256(paths[role]) != record["sha256"]:
            raise RuntimeTemplateCompilerError(f"Phase 2 artifact hash changed: {role}")
    document_ids = {values[role].get("document_id") for role in expected_versions}
    if len(document_ids) != 1:
        raise RuntimeTemplateCompilerError("Phase 1/2 document IDs differ")
    selected_template_id = values["template_selection"].get("selected_template_id")
    if not selected_template_id or values["slot_assignment"].get("template_id") != selected_template_id:
        raise RuntimeTemplateCompilerError("Phase 3 template identity differs across selection and assignment")
    manifest = values["source_template_manifest"]
    if manifest.get("template_id") != selected_template_id or manifest.get("template_version") != "2.0.0":
        raise RuntimeTemplateCompilerError("Unexpected source template identity")
    layout_source = values["flow_layout"].get("source", {})
    if layout_source.get("template_svg", {}).get("sha256") != file_sha256(source_svg) or layout_source.get("template_manifest", {}).get("sha256") != file_sha256(source_manifest):
        raise RuntimeTemplateCompilerError("Flow Layout template hashes do not match the direct source template")
    if values["flow_layout"].get("status") != "feasible" or values["flow_text_layout"].get("status") != "placed":
        raise RuntimeTemplateCompilerError("Phase 2 layout/text layout is not feasible")
    assigned_macros = {item["macro_section_id"] for item in values["slot_assignment"]["assignments"]}
    projected_macros = {item["macro_section"]["section_id"] for item in values["fitted_content"]["slot_projections"]}
    if assigned_macros != projected_macros:
        raise RuntimeTemplateCompilerError("Phase 3 assignment and fitted Macro Section sets differ")
    direct = [
        _svg_input_record("source_template_svg", paths["source_template_svg"], manifest, output_dir),
        _json_input_record("source_template_manifest", paths["source_template_manifest"], manifest, output_dir),
    ]
    for role in ("resolved_design_tokens", "typography_measurement", "flow_layout", "flow_text_layout", "fitted_content", "poster_content", "poster_assets", "template_selection", "slot_assignment", "phase2_feasibility"):
        direct.append(_json_input_record(role, paths[role], values[role], output_dir))
    return paths, values, direct


def _content_indexes(fitted: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    macros: dict[str, Any] = {}; subsections: dict[str, Any] = {}; primitives: dict[str, Any] = {}
    for macro_index, projection in enumerate(fitted["slot_projections"]):
        section = projection["macro_section"]; macro_id = section["section_id"]
        macros[macro_id] = {"value": section, "slot_id": projection["target_slot_id"], "reference": f"fitted_poster_content.flow.json#/slot_projections/{macro_index}/macro_section"}
        for subsection_index, subsection in enumerate(section["subsections"]):
            sub_id = subsection["subsection_id"]
            subsections[sub_id] = {"value": subsection, "macro_section_id": macro_id, "slot_id": projection["target_slot_id"], "reference": f"fitted_poster_content.flow.json#/slot_projections/{macro_index}/macro_section/subsections/{subsection_index}"}
            for primitive_index, primitive in enumerate(subsection["primitives"]):
                primitives[primitive["primitive_id"]] = {"value": primitive, "subsection_id": sub_id, "macro_section_id": macro_id, "slot_id": projection["target_slot_id"], "reference": f"fitted_poster_content.flow.json#/slot_projections/{macro_index}/macro_section/subsections/{subsection_index}/primitives/{primitive_index}"}
    return {"macros": macros, "subsections": subsections, "primitives": primitives}


def _trace_content_ids(object_id: str, object_by_id: Mapping[str, Mapping[str, Any]], indexes: Mapping[str, Mapping[str, Any]]) -> dict[str, str | None]:
    current: str | None = object_id; macro_id = subsection_id = primitive_id = slot_id = None
    visited: set[str] = set()
    while current and current not in visited:
        visited.add(current)
        if current in indexes["primitives"]:
            primitive_id = primitive_id or current; record = indexes["primitives"][current]
            subsection_id = subsection_id or record["subsection_id"]; macro_id = macro_id or record["macro_section_id"]; slot_id = slot_id or record["slot_id"]
        if current in indexes["subsections"]:
            subsection_id = subsection_id or current; record = indexes["subsections"][current]
            macro_id = macro_id or record["macro_section_id"]; slot_id = slot_id or record["slot_id"]
        if current in indexes["macros"]:
            macro_id = macro_id or current; slot_id = slot_id or indexes["macros"][current]["slot_id"]
        obj = object_by_id.get(current)
        current = obj.get("parent_id") if obj else None
    if object_id.startswith("text-region-measure-header") or object_id == "header":
        slot_id = "header-slot"
    return {"macro_section_id": macro_id, "subsection_id": subsection_id, "primitive_id": primitive_id, "slot_id": slot_id}


def _content_reference(ids: Mapping[str, str | None], indexes: Mapping[str, Mapping[str, Any]]) -> str | None:
    if ids["primitive_id"]: return indexes["primitives"][ids["primitive_id"]]["reference"]
    if ids["subsection_id"]: return indexes["subsections"][ids["subsection_id"]]["reference"]
    if ids["macro_section_id"]: return indexes["macros"][ids["macro_section_id"]]["reference"]
    return None


def _design_token_id(obj: Mapping[str, Any], text_block: Mapping[str, Any] | None) -> str:
    if text_block: return str(text_block["text_role"])
    object_type = obj["object_type"]
    if object_type in {"MacroSection", "MacroHeader"}: return "macro_section_title"
    if object_type == "MacroBody": return "macro_body"
    if object_type in {"Subsection", "SubsectionHeader"}: return "subsection_title"
    if object_type == "Primitive": return PRIMITIVE_TOKEN_BY_TYPE.get(obj.get("primitive_type", ""), "primitive_open")
    if object_type == "Visual": return "figure"
    if object_type == "Caption": return "caption"
    if object_type == "Annotation": return "annotation"
    if object_type == "ComparisonItem": return "comparison_body"
    if object_type == "TableCell": return "body"
    if object_type == "ExampleBox": return "example_box_body"
    if object_type == "FigureBundle": return "figure_bundle"
    return "header" if object_type == "Header" else "primitive_open"


def _placeholder_type(obj: Mapping[str, Any], text_block: Mapping[str, Any] | None) -> str:
    if text_block:
        role = text_block["text_role"]
        if role == "poster_title": return "header_title"
        if role == "authors": return "header_authors"
        if role == "macro_section_title": return "macro_title"
        if role == "subsection_title": return "subsection_title"
        if obj["object_type"] == "Caption": return "caption"
        if obj["object_type"] == "Annotation": return "annotation"
        return "text"
    return re.sub(r"(?<!^)(?=[A-Z])", "_", obj["object_type"]).lower()


def _add_bbox_attributes(element: ET.Element, bbox: Mapping[str, Any], object_id: str) -> None:
    element.set("data-p2p-layout-object-id", object_id)
    element.set("data-p2p-bbox-ref", f"flow_layout.json#objects/{object_id}")
    for key in ("x", "y", "width", "height"):
        element.set(f"data-p2p-{key}", _fmt(float(bbox[key])))


def _add_shape(group: ET.Element, obj: Mapping[str, Any], token_id: str, runtime_id: str, tokens: Mapping[str, Any]) -> None:
    object_type = obj["object_type"]; primitive_type = obj.get("primitive_type")
    fill = stroke = None; rx = None
    if object_type == "MacroHeader": fill, rx = PALETTE["blue"], "3"
    elif object_type == "MacroBody": fill = PALETTE["white"]
    elif object_type in {"Visual", "ComparisonItem", "TableCell"}: fill, stroke = "none", PALETTE["blue"]
    elif object_type in {"Caption", "TextRegion", "SubsectionHeader"}: fill = "none"
    elif object_type == "ExampleBox": fill, stroke, rx = PALETTE["light_blue"], PALETTE["blue"], "3"
    elif object_type == "Primitive" and primitive_type == "compact_table": fill, stroke = "none", PALETTE["blue"]
    elif object_type == "Primitive" and primitive_type != "example_box":
        token = tokens.get("text_roles", {}).get(token_id, {})
        if token.get("surface_role_id") in {"light_blue_surface", "light_blue_label"}:
            fill, stroke, rx = PALETTE["light_blue"], PALETTE["blue"], "3"
    if fill is None and stroke is None:
        return
    bbox = obj["bbox"]
    attrs = {"id": f"{runtime_id}-shape", "data-p2p-runtime-generated": "true", "data-p2p-layout-object-id": obj["id"], "data-p2p-bbox-ref": f"flow_layout.json#objects/{obj['id']}", "x": _fmt(bbox["x"]), "y": _fmt(bbox["y"]), "width": _fmt(bbox["width"]), "height": _fmt(bbox["height"])}
    if fill is not None: attrs["fill"] = fill
    if stroke is not None: attrs.update({"stroke": stroke, "stroke-width": "0.8"})
    if rx is not None: attrs["rx"] = rx
    ET.SubElement(group, f"{{{SVG_NS}}}rect", attrs)


def _build_runtime_svg(*, source_svg: Path, layout: Mapping[str, Any], text_layout: Mapping[str, Any], fitted: Mapping[str, Any], tokens: Mapping[str, Any], layout_sha256: str, text_layout_sha256: str, build_id: str, output_path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    ET.register_namespace("", SVG_NS)
    tree = _parse_safe_svg(source_svg); root = tree.getroot()
    root.set("data-p2p-runtime-template", "true"); root.set("data-p2p-runtime-compiler-version", COMPILER_VERSION); root.set("data-p2p-runtime-build-id", build_id)
    root.set("data-p2p-runtime-source-svg-sha256", file_sha256(source_svg)); root.set("data-p2p-runtime-flow-layout-sha256", layout_sha256); root.set("data-p2p-runtime-flow-text-layout-sha256", text_layout_sha256)
    object_by_id = {item["id"]: item for item in layout["objects"]}
    slot_objects = {item["id"]: item for item in layout["objects"] if item["object_type"] == "TemplateSlot"}
    source_slot_ids: set[str] = set()
    for group in root.iter():
        slot_id = group.get("data-p2p-slot-id")
        if not slot_id: continue
        source_slot_ids.add(slot_id)
        slot_obj = slot_objects.get(slot_id)
        if slot_obj is None: raise RuntimeTemplateCompilerError(f"Flow Layout lacks source Slot {slot_id}")
        box = next((item for item in group.iter() if item.get("data-p2p-slot-box") == "true"), None)
        if box is None: raise RuntimeTemplateCompilerError(f"Source Slot {slot_id} lacks marked box")
        for key in ("x", "y", "width", "height"): box.set(key, _fmt(slot_obj["bbox"][key]))
        box.set("data-p2p-runtime-derived", "true"); box.set("data-p2p-layout-object-id", slot_id); box.set("data-p2p-bbox-ref", f"flow_layout.json#objects/{slot_id}")
        if slot_obj.get("collapsed") or slot_obj["bbox"]["height"] <= 0:
            group.set("visibility", "hidden"); group.set("data-p2p-runtime-component-state", "collapsed")
        else:
            group.attrib.pop("visibility", None); group.set("data-p2p-runtime-component-state", "active")
    if source_slot_ids != set(slot_objects):
        raise RuntimeTemplateCompilerError("Source template and Flow Layout Slot sets differ")
    hierarchy_root = ET.SubElement(root, f"{{{SVG_NS}}}g", {"id": "p2p-runtime-hierarchy", "data-p2p-runtime-generated": "true", "data-p2p-runtime-role": "hierarchical-placeholder-root"})
    indexes = _content_indexes(fitted)
    text_by_layout_id = {item["layout_object_id"]: (index, item) for index, item in enumerate(text_layout["text_blocks"])}
    relevant = {item["id"]: item for item in layout["objects"] if item["object_type"] in RUNTIME_OBJECT_TYPES and item.get("visibility") == "visible"}
    children: dict[str, list[dict[str, Any]]] = defaultdict(list)
    roots: list[dict[str, Any]] = []
    for obj in relevant.values():
        if obj.get("parent_id") in relevant: children[obj["parent_id"]].append(obj)
        else: roots.append(obj)
    order_key = lambda item: (float(item["bbox"]["y"]), float(item["bbox"]["x"]), int(item.get("flow_order", 0)), item["id"])
    roots.sort(key=order_key)
    for values in children.values(): values.sort(key=order_key)
    placeholder_records: list[dict[str, Any]] = []

    def emit(obj: Mapping[str, Any], parent: ET.Element) -> None:
        object_id = obj["id"]; runtime_id = f"runtime-{_safe_id(object_id)}"; text_entry = text_by_layout_id.get(object_id); text_block = text_entry[1] if text_entry else None
        ids = _trace_content_ids(object_id, object_by_id, indexes); token_id = _design_token_id(obj, text_block); ptype = _placeholder_type(obj, text_block)
        attrs = {"id": runtime_id, "data-p2p-runtime-generated": "true", "data-p2p-placeholder": "true", "data-p2p-placeholder-type": ptype, "data-p2p-object-type": obj["object_type"], "data-p2p-parent-object-id": str(obj.get("parent_id") or ""), "data-p2p-flow-order": str(obj.get("flow_order", 0)), "data-p2p-design-token-id": token_id}
        group = ET.SubElement(parent, f"{{{SVG_NS}}}g", attrs); _add_bbox_attributes(group, obj["bbox"], object_id)
        for name, value in ids.items():
            if value: group.set(f"data-p2p-{name.replace('_', '-')}", value)
        content_ref = _content_reference(ids, indexes)
        if content_ref: group.set("data-p2p-content-ref", content_ref)
        if obj.get("source_id"): group.set("data-p2p-source-id", str(obj["source_id"]))
        if ids["macro_section_id"] and object_id == ids["macro_section_id"]:
            title = indexes["macros"][ids["macro_section_id"]]["value"]["display_title"]
            group.set("data-p2p-display-title", title); group.set("data-p2p-display-title-sha256", canonical_sha256(title))
        if ids["subsection_id"] and object_id == ids["subsection_id"]:
            title = indexes["subsections"][ids["subsection_id"]]["value"]["display_title"]
            group.set("data-p2p-display-title", title); group.set("data-p2p-display-title-sha256", canonical_sha256(title))
        text_ref = None
        if text_block:
            text_ref = f"flow_text_layout.json#/text_blocks/{text_entry[0]}"
            group.set("data-p2p-text-layout-ref", text_ref); group.set("data-p2p-measurement-id", text_block["measurement_id"])
            typography = text_block["typography"]
            runtime_family = typography.get("font_family_css", typography["font_family"])
            group.set("data-p2p-font-family", runtime_family); group.set("data-p2p-font-size-pt", _fmt(typography["font_size_pt"])); group.set("data-p2p-font-weight", str(typography["font_weight"])); group.set("data-p2p-line-count", str(len(text_block["lines"])))
            group.set("data-p2p-font-family-role", str(typography.get("font_family_role", "legacy")))
            group.set("data-p2p-requested-font-family", str(typography.get("requested_font_family", typography["font_family"])))
            group.set("data-p2p-resolved-font-family", str(typography.get("resolved_font_family", typography["font_family"])))
            group.set("data-p2p-font-fallback-state", str(typography.get("font_fallback_state", "legacy")))
            group.set("data-p2p-color-role", str(typography.get("color_role", "legacy")))
            group.set("data-p2p-resolved-fill", str(typography.get("fill", "legacy")))
            group.set("data-p2p-alignment-role", text_block["alignment_role"]); group.set("data-p2p-alignment", text_block["alignment"]); group.set("data-p2p-text-anchor", text_block["text_anchor"]); group.set("data-p2p-anchor-x", _fmt(text_block["anchor_x"]))
        _add_shape(group, obj, token_id, runtime_id, tokens)
        placeholder_records.append({"element_id": runtime_id, "placeholder_type": ptype, "layout_object_id": object_id, "parent_object_id": obj.get("parent_id"), "object_type": obj["object_type"], "bbox": deepcopy(obj["bbox"]), "bbox_reference": f"flow_layout.json#objects/{object_id}", "flow_order": obj.get("flow_order", 0), "visibility": obj.get("visibility"), "design_token_id": token_id, "macro_section_id": ids["macro_section_id"], "subsection_id": ids["subsection_id"], "primitive_id": ids["primitive_id"], "slot_id": ids["slot_id"], "source_id": obj.get("source_id"), "content_reference": content_ref, "text_layout_reference": text_ref, "alignment_role": text_block["alignment_role"] if text_block else None, "alignment": text_block["alignment"] if text_block else None, "text_anchor": text_block["text_anchor"] if text_block else None, "anchor_x": text_block["anchor_x"] if text_block else None})
        for child in children.get(object_id, []): emit(child, group)

    for obj in roots: emit(obj, hierarchy_root)
    ET.indent(tree, space="  ")
    output_path.parent.mkdir(parents=True, exist_ok=True); temporary = output_path.with_name(f".{output_path.name}.tmp")
    tree.write(temporary, encoding="utf-8", xml_declaration=True); temporary.replace(output_path)
    output_tree = _parse_safe_svg(output_path); output_root = output_tree.getroot()
    metrics = {"element_count": sum(1 for _ in output_root.iter()), "element_id_count": sum(1 for item in output_root.iter() if item.get("id")), "embedded_image_count": sum(1 for item in output_root.iter() if _local_name(item.tag) == "image"), "text_node_count": sum(1 for item in output_root.iter() if _local_name(item.tag) == "text")}
    return placeholder_records, metrics


def compile_runtime_template(*, source_svg: Path, source_manifest: Path, phase2_dir: Path, module3_dir: Path, output_dir: Path) -> tuple[Path, dict[str, Any]]:
    paths, values, direct_inputs = load_phase3_inputs(source_svg=source_svg, source_manifest=source_manifest, phase2_dir=phase2_dir, module3_dir=module3_dir, output_dir=output_dir)
    build_payload = {"compiler_version": COMPILER_VERSION, "derivation_rule_hash": DERIVATION_RULE_HASH, "direct_input_hashes": {item["artifact_role"]: item["sha256"] for item in direct_inputs}}
    build_id = f"sha256:{canonical_sha256(build_payload)}"
    runtime_path = output_dir / "runtime_template.svg"
    placeholders, metrics = _build_runtime_svg(source_svg=source_svg, layout=values["flow_layout"], text_layout=values["flow_text_layout"], fitted=values["fitted_content"], tokens=values["resolved_design_tokens"], layout_sha256=file_sha256(paths["flow_layout"]), text_layout_sha256=file_sha256(paths["flow_text_layout"]), build_id=build_id, output_path=runtime_path)
    invariant = source_invariant_record(source_svg)
    object_counts = dict(sorted(Counter(item["object_type"] for item in values["flow_layout"]["objects"]).items()))
    placeholder_counts = dict(sorted(Counter(item["placeholder_type"] for item in placeholders).items()))
    warnings = []
    for flow in values["flow_layout"]["flow_groups"]:
        remaining = round(float(flow["available_height"]) - float(flow["used_height"]), 4)
        if remaining <= 1.0:
            warnings.append({"code": "COLUMN_NEAR_CAPACITY", "column_id": flow["column_id"], "flow_group_id": flow["flow_group_id"], "used_height": flow["used_height"], "available_height": flow["available_height"], "remaining_height": remaining, "severity": "warning"})
    fitted = values["fitted_content"]
    template_id = str(values["template_selection"]["selected_template_id"])
    template_family = str(values["template_selection"]["template_family"])
    template_version = str(values["template_selection"]["selected_template_version"])
    header_title = next(item for item in placeholders if item["placeholder_type"] == "header_title")
    header_authors = [item for item in placeholders if item["placeholder_type"] == "header_authors"]
    record = {
        "artifact_type": "paper2poster.experimental.svg_flow.runtime_template_record", "schema_version": RECORD_VERSION, "profile": PROFILE, "document_id": fitted["document_id"],
        "backend": {"backend_id": "experimental_svg_flow", "backend_version": BACKEND_VERSION, "compiler_version": COMPILER_VERSION},
        "template": {"template_family": template_family, "template_id": template_id, "template_version": template_version},
        "build": {"build_id": build_id, "build_timestamp": "1970-01-01T00:00:00Z", "timestamp_policy": "reproducible_epoch; no wall-clock input", "deterministic": True},
        "direct_inputs": direct_inputs,
        "derivation": {"derivation_rule_version": DERIVATION_RULE_VERSION, "derivation_rule_hash": DERIVATION_RULE_HASH, "compiler_configuration": {"template_id": template_id, "template_family": template_family, "template_version": template_version, "geometry_policy": "verbatim_flow_layout_v2", "text_policy": "metadata_only_verbatim_flow_text_layout_v2", "runtime_manifest_generated": False}, "placeholder_generation_policy": {"one_placeholder_per_supported_visible_layout_object": True, "actual_body_text": False, "embedded_assets": False, "primitive_cards_by_default": False}, "hierarchy_policy": {"preserve_parent_id": True, "preserve_flow_order": True, "slot_ids_are_internal_only": True}, "design_token_policy": {"resolved_token_roles": sorted(values["resolved_design_tokens"]["text_roles"]), "structural_token_ids": sorted(STRUCTURAL_TOKEN_IDS), "palette_allowlist": invariant["palette_allowlist"]}, "source_invariant_fingerprint": invariant["source_invariant_fingerprint"]},
        "source_invariants": {"source_template_sha256": file_sha256(source_svg), "source_manifest_sha256": file_sha256(source_manifest), **invariant},
        "hierarchy": {"object_counts": object_counts, "placeholder_counts": placeholder_counts, "placeholder_records": placeholders, "coverage": {"macro_sections": len(fitted["slot_projections"]), "subsections": sum(len(item["macro_section"]["subsections"]) for item in fitted["slot_projections"]), "primitives": sum(len(sub["primitives"]) for item in fitted["slot_projections"] for sub in item["macro_section"]["subsections"]), "visuals": len(fitted["visual_assignments"]), "captions": sum(item["placeholder_type"] == "caption" for item in placeholders), "annotations": sum(item["placeholder_type"] == "annotation" for item in placeholders)}},
        "header_components": {"title": {"state": "present", "placeholder_id": header_title["element_id"], "text_layout_reference": header_title["text_layout_reference"]}, "authors": {"state": "present" if header_authors else "absent", "placeholder_ids": [item["element_id"] for item in header_authors]}, "affiliations": {"state": "present" if fitted["poster_identity"]["affiliations"] else "absent", "placeholder_ids": []}, "logos": {"state": "present" if fitted["poster_identity"]["logos"] else "absent", "placeholder_ids": []}},
        "output": {"runtime_template_path": relative_path(runtime_path, output_dir), "runtime_template_sha256": file_sha256(runtime_path), **metrics},
        "warnings": warnings,
        "phase_boundary": {"terminal_artifact": "runtime_template.svg", "renderer_invoked": False, "scaffold_generated": False, "poster_svg_generated": False, "render_manifest_generated": False, "render_report_generated": False, "preview_generated": False, "external_api_or_network_invoked": False},
    }
    errors = schema_errors(record, "runtime-template-record.schema.json")
    if errors: raise RuntimeTemplateCompilerError(f"Runtime record schema failure: {errors[0]}")
    return runtime_path, record


__all__ = ["BACKEND_VERSION", "COMPILER_VERSION", "DERIVATION_RULE_HASH", "DERIVATION_RULES", "RECORD_VERSION", "RUNTIME_OBJECT_TYPES", "RuntimeTemplateCompilerError", "STRUCTURAL_TOKEN_IDS", "compile_runtime_template", "load_phase3_inputs", "source_invariant_record"]
