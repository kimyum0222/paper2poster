"""Fragment-aware Runtime Template Compiler for Slot Capacity v2 Phase 3.

This compiler is intentionally population-free.  It copies the immutable blue
source skeleton, applies only Flow Layout v4 geometry, and emits metadata-only
placeholders.  Fragment ownership is consumed verbatim from Resolved Fragment
Assignment v3; no route, Slot, title, or paper content is used to infer it.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path
import re
from typing import Any, Mapping
import xml.etree.ElementTree as ET

from .hierarchical_common import (
    PROFILE,
    HierarchicalPhase2Error,
    canonical_sha256,
    file_sha256,
    load_json,
    relative_path,
    schema_errors,
)


SVG_NS = "http://www.w3.org/2000/svg"
BACKEND_ID = "paper2poster.experimental.svg_flow.hierarchical_blue"
BACKEND_VERSION = "0.10.0"
COMPILER_VERSION = "2.0.0"
RECORD_VERSION = "3.0.0"
DERIVATION_RULE_VERSION = "3.0.0"
RUNTIME_OBJECT_TYPES = {
    "Header", "MacroSection", "MacroSectionFragment", "MacroHeader",
    "MacroBody", "Subsection", "SubsectionHeader", "Primitive", "Visual",
    "Caption", "Annotation", "ComparisonItem", "ExampleBox", "FigureBundle",
    "TextRegion", "TableCell",
}
STRUCTURAL_TOKENS = {
    "header", "home_fragment", "support_fragment", "macro_body", "primitive",
    "visual_placeholder", "figure_bundle", "comparison", "example_box",
}
DERIVATION_RULES = {
    "version": DERIVATION_RULE_VERSION,
    "source": "copy the validated source SVG without changing source-owned static topology or style",
    "slot_geometry": "copy every TemplateSlot bbox verbatim from Flow Layout v4",
    "fragment_ownership": "copy placement, target, membership, and route fields verbatim from Resolved Fragment Assignment v3",
    "home_fragment": "instantiate the layout MacroSection container and its sole Macro Header",
    "support_fragment": "instantiate the layout MacroSectionFragment container without a Macro Header",
    "geometry": "copy every visible placeholder bbox verbatim from Flow Layout v4",
    "typography": "copy metadata and references verbatim from Flow Text Layout v4 without emitting text",
    "content": "record references and hashes only; emit no authored payload",
    "assets": "emit Visual and Figure Bundle placeholders without href, image, or data URI",
    "capacity": "record validated Capacity lineage and warnings without reallocation or repair",
}
DERIVATION_RULE_HASH = canonical_sha256(DERIVATION_RULES)


class FragmentRuntimeCompilerError(HierarchicalPhase2Error):
    """Raised when immutable Fragment-aware Phase 3 inputs are inconsistent."""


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
        raise FragmentRuntimeCompilerError(f"Unsafe XML declaration in {path}")
    try:
        tree = ET.parse(path)
    except (OSError, ET.ParseError) as exc:
        raise FragmentRuntimeCompilerError(f"Cannot parse SVG {path}: {exc}") from exc
    forbidden = {"script", "foreignObject", "iframe", "object", "embed", "use"}
    for element in tree.getroot().iter():
        if _local(element.tag) in forbidden:
            raise FragmentRuntimeCompilerError(f"Unsafe SVG element {_local(element.tag)!r}")
        for name, value in element.attrib.items():
            local = _local(name).lower()
            if local.startswith("on"):
                raise FragmentRuntimeCompilerError(f"Unsafe SVG event attribute {name!r}")
            if local in {"href", "src"} and re.match(r"^(?:https?:|data:)", value, re.I):
                raise FragmentRuntimeCompilerError(f"Unsafe SVG resource attribute {name!r}")
    return tree


def source_invariant_record(path: Path) -> dict[str, Any]:
    """Fingerprint source-owned structure/style while excluding Slot bbox changes."""

    root = _safe_svg(path).getroot()
    palette: set[str] = set()
    static: list[dict[str, Any]] = []
    slots: list[dict[str, Any]] = []
    for element in root.iter():
        for name in ("fill", "stroke"):
            value = element.get(name)
            if value and value.startswith("#"):
                palette.add(value.lower())
    for child in list(root):
        if child.get("data-p2p-runtime-generated") == "true":
            continue
        if child.get("data-p2p-slot") == "true":
            box = next((node for node in child.iter() if node.get("data-p2p-slot-box") == "true"), None)
            if box is None:
                raise FragmentRuntimeCompilerError(f"Source Slot {child.get('data-p2p-slot-id')!r} lacks a box")
            slots.append({
                "slot_id": child.get("data-p2p-slot-id"),
                "placement": child.get("data-p2p-placement"),
                "element_id": child.get("id"),
                "style": {key: box.get(key) for key in ("fill", "stroke", "stroke-width", "rx") if box.get(key) is not None},
            })
        else:
            static.append({
                "tag": _local(child.tag),
                "attributes": {key: value for key, value in sorted(child.attrib.items()) if not key.startswith("data-p2p-runtime-")},
            })
    canvas = {
        "width": root.get("width"), "height": root.get("height"), "viewBox": root.get("viewBox"),
        "template_id": root.get("data-p2p-template-id"),
        "template_version": root.get("data-p2p-template-version"),
        "protocol_version": root.get("data-p2p-protocol-version"),
    }
    payload = {"canvas": canvas, "static_elements": static, "slot_topology": slots, "palette_allowlist": sorted(palette)}
    styles = {
        "static": [{"tag": item["tag"], "style": {k: v for k, v in item["attributes"].items() if k in {"fill", "stroke", "stroke-width", "rx"}}} for item in static],
        "slots": [item["style"] for item in slots], "palette": sorted(palette),
    }
    return {
        **payload,
        "source_invariant_fingerprint": canonical_sha256(payload),
        "source_style_fingerprint": canonical_sha256(styles),
    }


def _route_contract(manifest: Mapping[str, Any]) -> dict[str, Any]:
    routes = sorted(
        manifest["hierarchical_capabilities"]["slot_capacity_v2"]["support_routes"],
        key=lambda item: item["route_id"],
    )
    return {
        "sha256": canonical_sha256(routes),
        "route_hashes": {item["route_id"]: canonical_sha256(item) for item in routes},
        "derivation_source": "manifest_route.destination_placement_role",
    }


def _json_record(role: str, path: Path, value: Mapping[str, Any], output_dir: Path) -> dict[str, Any]:
    return {
        "role": role, "path": relative_path(path, output_dir), "sha256": file_sha256(path),
        "schema_version": value.get("schema_version"), "artifact_type": value.get("artifact_type"),
        "document_id": value.get("document_id"),
    }


def _svg_record(path: Path, manifest: Mapping[str, Any], output_dir: Path) -> dict[str, Any]:
    return {
        "role": "source_template_svg", "path": relative_path(path, output_dir),
        "sha256": file_sha256(path), "schema_version": manifest.get("template_version"),
        "artifact_type": "image/svg+xml", "document_id": None,
    }


PHASE2_FILES = {
    "template_selection": "template_selection.flow.json",
    "resolved_design_tokens": "resolved_design_tokens.json",
    "slot_capacity_policy": "slot_capacity_policy.json",
    "candidate_typography_measurement": "candidate_typography_measurement.json",
    "slot_capacity_plan": "slot_capacity_plan.json",
    "resolved_fragment_assignment": "resolved_fragment_assignment.json",
    "fitted_fragment_projection": "fitted_fragment_projection.json",
    "typography_measurement": "flow_typography_measurement.json",
    "flow_layout": "flow_layout.json",
    "flow_text_layout": "flow_text_layout.json",
    "capacity_feasibility": "capacity_typography_feasibility_report.json",
    "slot_capacity_validation": "slot_capacity_validation_report.json",
    "fragment_assignment_validation": "resolved_fragment_assignment_validation_report.json",
    "flow_layout_validation": "flow_layout_validation_report.json",
    "flow_text_layout_validation": "flow_text_layout_validation_report.json",
}
MODULE3_FILES = {
    "poster_content": "poster_content.flow.json",
    "poster_spec": "poster_spec.flow.json",
    "poster_assets": "poster_assets.flow.json",
}
EXPECTED_VERSIONS = {
    "template_selection": "2.0.0", "resolved_design_tokens": "2.0.0",
    "slot_capacity_policy": "2.0.0", "candidate_typography_measurement": "2.0.0",
    "slot_capacity_plan": "2.0.0", "resolved_fragment_assignment": "3.0.0",
    "fitted_fragment_projection": "4.0.0", "typography_measurement": "3.0.0",
    "flow_layout": "4.0.0", "flow_text_layout": "4.0.0",
    "poster_content": "5.0.0", "poster_spec": "3.0.0", "poster_assets": "1.1.0",
}


def load_fragment_phase3_inputs(
    *, source_svg: Path, source_manifest: Path, phase2_dir: Path,
    module3_dir: Path, output_dir: Path,
) -> tuple[dict[str, Path], dict[str, dict[str, Any]], list[dict[str, Any]]]:
    paths = {role: (phase2_dir / name).resolve() for role, name in PHASE2_FILES.items()}
    paths.update({role: (module3_dir / name).resolve() for role, name in MODULE3_FILES.items()})
    paths.update({"source_template_svg": source_svg.resolve(), "source_template_manifest": source_manifest.resolve()})
    values = {role: load_json(path) for role, path in paths.items() if role != "source_template_svg"}
    manifest = values["source_template_manifest"]
    if manifest.get("schema_version") != "3.0.0" or manifest.get("template_version") != "2.0.0":
        raise FragmentRuntimeCompilerError("Phase 3 v2 requires Template Manifest Schema 3.0.0 and template version 2.0.0")
    for role, version in EXPECTED_VERSIONS.items():
        if values[role].get("schema_version") != version:
            raise FragmentRuntimeCompilerError(f"Unexpected {role} version; expected {version}")
    policy = values["slot_capacity_policy"]
    if policy.get("policy_version") != "2.1.0":
        raise FragmentRuntimeCompilerError("Slot Capacity Policy 2.1.0 is required")
    gate = values["capacity_feasibility"]
    if gate.get("status") != "passed" or gate.get("runtime_allowed") is not True:
        raise FragmentRuntimeCompilerError("Capacity/Typography Feasibility Gate is not passed")
    if not all(gate.get("checks", {}).get("validation_reports_valid", {}).values()):
        raise FragmentRuntimeCompilerError("A Phase 2 validation report is not valid")
    if not all(gate.get("checks", {}).get("validation_reports_feasible", {}).values()):
        raise FragmentRuntimeCompilerError("A Phase 2 feasibility report is not feasible")
    for role in ("slot_capacity_validation", "fragment_assignment_validation", "flow_layout_validation", "flow_text_layout_validation"):
        if values[role].get("valid") is not True:
            raise FragmentRuntimeCompilerError(f"Required validation report failed: {role}")
    for role, record in gate.get("artifact_chain", {}).items():
        path = phase2_dir / record["path"]
        if not path.is_file() or file_sha256(path) != record["sha256"]:
            raise FragmentRuntimeCompilerError(f"Phase 2 gate hash mismatch: {role}")
    document_ids = {values[role].get("document_id") for role in EXPECTED_VERSIONS if values[role].get("document_id") is not None}
    if len(document_ids) != 1:
        raise FragmentRuntimeCompilerError("Phase 2/Module 3 document IDs differ")
    selection = values["template_selection"]
    if selection.get("selected_template_id") != manifest.get("template_id"):
        raise FragmentRuntimeCompilerError("Template Selection and source Manifest differ")
    if manifest["template_id"] != "central_hero_v2":
        raise FragmentRuntimeCompilerError("This Phase 3 integration input is not the locked central_hero_v2 template")
    contract_ref = manifest["blue_family_design_contract"]
    contract_path = (source_manifest.parent / contract_ref["path"]).resolve()
    values["blue_design_contract"] = load_json(contract_path)
    paths["blue_design_contract"] = contract_path
    if file_sha256(contract_path) != contract_ref["sha256"] or values["blue_design_contract"].get("contract_version") != "2.0.0":
        raise FragmentRuntimeCompilerError("Blue Design Contract reference is invalid")
    policy_ref = manifest["slot_capacity_policy"]
    if file_sha256(paths["slot_capacity_policy"]) != policy_ref["sha256"] or policy_ref.get("policy_version") != "2.1.0":
        raise FragmentRuntimeCompilerError("Slot Capacity Policy reference is invalid")
    route_contract = _route_contract(manifest)
    for role in ("candidate_typography_measurement", "slot_capacity_plan"):
        if values[role].get("support_route_contract") != route_contract:
            raise FragmentRuntimeCompilerError(f"Route Contract mismatch: {role}")
    assignment = values["resolved_fragment_assignment"]
    if assignment.get("source", {}).get("support_route_contract") != route_contract:
        raise FragmentRuntimeCompilerError("Resolved Fragment Assignment Route Contract mismatch")
    layout_source = values["flow_layout"].get("source", {})
    if layout_source.get("template_svg", {}).get("sha256") != file_sha256(source_svg):
        raise FragmentRuntimeCompilerError("Flow Layout source SVG hash differs")
    if layout_source.get("template_manifest", {}).get("sha256") != file_sha256(source_manifest):
        raise FragmentRuntimeCompilerError("Flow Layout Manifest hash differs")
    if values["flow_layout"].get("status") != "feasible" or values["flow_text_layout"].get("status") != "placed":
        raise FragmentRuntimeCompilerError("Flow Layout/Text Layout is not feasible")
    direct = [_svg_record(source_svg, manifest, output_dir), _json_record("source_template_manifest", source_manifest, manifest, output_dir)]
    ordered = [
        "blue_design_contract", "slot_capacity_policy", "candidate_typography_measurement",
        "slot_capacity_plan", "resolved_fragment_assignment", "fitted_fragment_projection",
        "resolved_design_tokens", "typography_measurement", "flow_layout", "flow_text_layout",
        "poster_content", "poster_spec", "poster_assets", "template_selection",
        "capacity_feasibility", "slot_capacity_validation", "fragment_assignment_validation",
        "flow_layout_validation", "flow_text_layout_validation",
    ]
    direct.extend(_json_record(role, paths[role], values[role], output_dir) for role in ordered)
    return paths, values, direct


def _indexes(fitted: Mapping[str, Any]) -> dict[str, Any]:
    macros: dict[str, Any] = {}
    subsections: dict[str, Any] = {}
    primitives: dict[str, Any] = {}
    fragments: dict[str, Any] = {}
    for fi, fragment in enumerate(fitted["fragments"]):
        fragment_id = fragment["fragment_id"]
        fragments[fragment_id] = {"value": fragment, "reference": f"fitted_fragment_projection.json#/fragments/{fi}"}
        macro = fragment["macro_section"]
        macro_id = macro["section_id"]
        title_hash = canonical_sha256(macro["display_title"])
        if macro_id in macros and macros[macro_id]["display_title_sha256"] != title_hash:
            raise FragmentRuntimeCompilerError(f"Macro display title changed between Fragments: {macro_id}")
        macros.setdefault(macro_id, {
            "value": macro, "display_title_sha256": title_hash,
            "reference": f"fitted_fragment_projection.json#/fragments/{fi}/macro_section",
        })
        for si, subsection in enumerate(macro["subsections"]):
            sub_id = subsection["subsection_id"]
            if sub_id in subsections:
                raise FragmentRuntimeCompilerError(f"Duplicate Subsection in fitted fragments: {sub_id}")
            subsections[sub_id] = {
                "value": subsection, "macro_section_id": macro_id, "fragment_id": fragment_id,
                "reference": f"fitted_fragment_projection.json#/fragments/{fi}/macro_section/subsections/{si}",
            }
            for pi, primitive in enumerate(subsection["primitives"]):
                primitive_id = primitive["primitive_id"]
                if primitive_id in primitives:
                    raise FragmentRuntimeCompilerError(f"Duplicate Primitive in fitted fragments: {primitive_id}")
                primitives[primitive_id] = {
                    "value": primitive, "subsection_id": sub_id, "macro_section_id": macro_id,
                    "fragment_id": fragment_id,
                    "reference": f"fitted_fragment_projection.json#/fragments/{fi}/macro_section/subsections/{si}/primitives/{pi}",
                }
    return {"macros": macros, "subsections": subsections, "primitives": primitives, "fragments": fragments}


def _trace(
    object_id: str, object_by_id: Mapping[str, Mapping[str, Any]], indexes: Mapping[str, Any],
    assignment_by_fragment: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    current: str | None = object_id
    fragment_id = macro_id = subsection_id = primitive_id = None
    visited: set[str] = set()
    while current and current not in visited:
        visited.add(current)
        obj = object_by_id.get(current)
        if obj and obj.get("fragment_id"):
            fragment_id = fragment_id or obj["fragment_id"]
        if current in indexes["primitives"]:
            rec = indexes["primitives"][current]
            primitive_id = primitive_id or current; subsection_id = subsection_id or rec["subsection_id"]
            macro_id = macro_id or rec["macro_section_id"]; fragment_id = fragment_id or rec["fragment_id"]
        if current in indexes["subsections"]:
            rec = indexes["subsections"][current]
            subsection_id = subsection_id or current; macro_id = macro_id or rec["macro_section_id"]
            fragment_id = fragment_id or rec["fragment_id"]
        current = obj.get("parent_id") if obj else None
    fragment = assignment_by_fragment.get(fragment_id) if fragment_id else None
    return {
        "fragment_id": fragment_id, "parent_macro_section_id": macro_id,
        "subsection_id": subsection_id, "primitive_id": primitive_id,
        "target_slot_id": fragment.get("target_slot_id") if fragment else ("header-slot" if object_id.startswith("text-region-measure-header") or object_id == "header" else None),
        "route_id": fragment.get("route_id") if fragment else None,
        "placement_role": fragment.get("placement_role") if fragment else None,
        "slot_capacity_role": fragment.get("target_slot_capacity_role") if fragment else None,
    }


def _content_reference(ids: Mapping[str, Any], indexes: Mapping[str, Any]) -> str | None:
    for key, bucket in (("primitive_id", "primitives"), ("subsection_id", "subsections"), ("fragment_id", "fragments"), ("parent_macro_section_id", "macros")):
        value = ids.get(key)
        if value and value in indexes[bucket]:
            return indexes[bucket][value]["reference"]
    return None


def _placeholder_type(obj: Mapping[str, Any], block: Mapping[str, Any] | None, ids: Mapping[str, Any]) -> str:
    if obj["object_type"] == "MacroSection": return "home_fragment"
    if obj["object_type"] == "MacroSectionFragment": return "support_fragment"
    if obj["object_type"] == "MacroBody": return "macro_body"
    if obj["object_type"] == "Subsection": return "subsection"
    if obj["object_type"] == "Primitive": return "primitive"
    if obj["object_type"] == "Visual": return "visual"
    if obj["object_type"] == "FigureBundle": return "figure_bundle"
    if obj["object_type"] == "ComparisonItem": return "comparison_item"
    if obj["object_type"] == "ExampleBox": return "example_box"
    if obj["object_type"] == "TableCell": return "table_cell"
    if block:
        role = block["text_role"]
        return {
            "poster_title": "poster_title", "authors": "authors",
            "macro_section_title": "macro_header", "subsection_title": "subsection_header",
            "caption": "caption", "annotation": "annotation",
        }.get(role, "inline_text")
    return re.sub(r"(?<!^)(?=[A-Z])", "_", obj["object_type"]).lower()


def _token_id(obj: Mapping[str, Any], block: Mapping[str, Any] | None) -> str:
    if block:
        return str(block.get("design_token_id") or block["text_role"])
    return {
        "Header": "header", "MacroSection": "home_fragment", "MacroSectionFragment": "support_fragment",
        "MacroHeader": "macro_section_title", "MacroBody": "macro_body", "Subsection": "subsection_title",
        "SubsectionHeader": "subsection_title", "Primitive": "primitive", "Visual": "visual_placeholder",
        "Caption": "caption", "Annotation": "annotation", "ComparisonItem": "comparison",
        "ExampleBox": "example_box", "FigureBundle": "figure_bundle", "TableCell": "body",
    }.get(obj["object_type"], "primitive")


def _add_bbox(element: ET.Element, obj: Mapping[str, Any]) -> None:
    element.set("data-p2p-layout-object-id", obj["id"])
    element.set("data-p2p-bbox-ref", f"flow_layout.json#/objects/{obj['id']}")
    for key in ("x", "y", "width", "height"):
        element.set(f"data-p2p-{key}", _fmt(obj["bbox"][key]))


def _add_surface(
    parent: ET.Element, obj: Mapping[str, Any], runtime_id: str,
    tokens: Mapping[str, Any], layout_ref: str,
) -> None:
    roles = tokens["color_roles"]
    object_type = obj["object_type"]
    fill = stroke = rx = None
    if object_type == "MacroHeader": fill, rx = roles["brand_blue"], "3"
    elif object_type == "MacroBody": fill = roles["on_blue"]
    elif object_type == "ExampleBox": fill, stroke, rx = roles["light_blue_surface"], roles["brand_blue"], "3"
    elif object_type == "ComparisonItem": fill, stroke = "none", roles["brand_blue"]
    if fill is None and stroke is None:
        return
    bbox = obj["bbox"]
    attrs = {
        "id": f"{runtime_id}-surface", "data-p2p-runtime-generated": "true",
        "data-p2p-layout-object-id": obj["id"], "data-p2p-bbox-ref": layout_ref,
        "x": _fmt(bbox["x"]), "y": _fmt(bbox["y"]),
        "width": _fmt(bbox["width"]), "height": _fmt(bbox["height"]),
    }
    if fill is not None: attrs["fill"] = fill
    if stroke is not None: attrs.update({"stroke": stroke, "stroke-width": "0.8"})
    if rx is not None: attrs["rx"] = rx
    ET.SubElement(parent, f"{{{SVG_NS}}}rect", attrs)


def _build_svg(
    *, source_svg: Path, layout: Mapping[str, Any], text_layout: Mapping[str, Any],
    fitted: Mapping[str, Any], assignment: Mapping[str, Any], tokens: Mapping[str, Any],
    route_contract: Mapping[str, Any], layout_sha256: str, text_layout_sha256: str,
    assignment_sha256: str, build_id: str, output_path: Path,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    ET.register_namespace("", SVG_NS)
    tree = _safe_svg(source_svg); root = tree.getroot()
    root.set("data-p2p-runtime-template", "true")
    root.set("data-p2p-fragment-aware", "true")
    root.set("data-p2p-runtime-compiler-version", COMPILER_VERSION)
    root.set("data-p2p-runtime-build-id", build_id)
    root.set("data-p2p-runtime-source-svg-sha256", file_sha256(source_svg))
    root.set("data-p2p-runtime-flow-layout-sha256", layout_sha256)
    root.set("data-p2p-runtime-flow-text-layout-sha256", text_layout_sha256)
    root.set("data-p2p-runtime-assignment-sha256", assignment_sha256)
    root.set("data-p2p-runtime-route-contract-sha256", route_contract["sha256"])
    object_by_id = {item["id"]: item for item in layout["objects"]}
    slot_objects = {item["id"]: item for item in layout["objects"] if item["object_type"] == "TemplateSlot"}
    source_slots: set[str] = set()
    for group in root.iter():
        slot_id = group.get("data-p2p-slot-id")
        if not slot_id:
            continue
        source_slots.add(slot_id)
        obj = slot_objects.get(slot_id)
        if obj is None:
            raise FragmentRuntimeCompilerError(f"Flow Layout lacks source Slot {slot_id}")
        box = next((node for node in group.iter() if node.get("data-p2p-slot-box") == "true"), None)
        if box is None:
            raise FragmentRuntimeCompilerError(f"Source Slot {slot_id} lacks marked box")
        for key in ("x", "y", "width", "height"):
            box.set(key, _fmt(obj["bbox"][key]))
        box.set("data-p2p-runtime-derived", "true")
        box.set("data-p2p-layout-object-id", slot_id)
        box.set("data-p2p-bbox-ref", f"flow_layout.json#/objects/{slot_id}")
        if obj.get("collapsed") or float(obj["bbox"]["height"]) <= 0:
            group.set("visibility", "hidden"); group.set("data-p2p-runtime-component-state", "collapsed")
        else:
            group.attrib.pop("visibility", None); group.set("data-p2p-runtime-component-state", "active")
    if source_slots != set(slot_objects):
        raise FragmentRuntimeCompilerError("Source Slot topology and Flow Layout TemplateSlots differ")
    indexes = _indexes(fitted)
    assignment_by_fragment = {item["fragment_id"]: item for item in assignment["fragments"]}
    if set(indexes["fragments"]) != set(assignment_by_fragment):
        raise FragmentRuntimeCompilerError("Fitted and Resolved Fragment sets differ")
    text_by_object = {item["layout_object_id"]: (index, item) for index, item in enumerate(text_layout["text_blocks"])}
    relevant = {item["id"]: item for item in layout["objects"] if item["object_type"] in RUNTIME_OBJECT_TYPES and item.get("visibility") == "visible"}
    children: dict[str, list[Mapping[str, Any]]] = defaultdict(list); roots: list[Mapping[str, Any]] = []
    for obj in relevant.values():
        (children[obj["parent_id"]] if obj.get("parent_id") in relevant else roots).append(obj)
    order = lambda item: (float(item["bbox"]["y"]), float(item["bbox"]["x"]), int(item.get("flow_order", 0)), item["id"])
    roots.sort(key=order)
    for values in children.values(): values.sort(key=order)
    hierarchy = ET.SubElement(root, f"{{{SVG_NS}}}g", {"id": "p2p-runtime-fragment-hierarchy", "data-p2p-runtime-generated": "true", "data-p2p-runtime-role": "fragment-placeholder-root"})
    records: list[dict[str, Any]] = []

    def emit(obj: Mapping[str, Any], parent: ET.Element) -> None:
        object_id = obj["id"]; runtime_id = f"runtime-{_safe_id(object_id)}"
        text_entry = text_by_object.get(object_id); block = text_entry[1] if text_entry else None
        ids = _trace(object_id, object_by_id, indexes, assignment_by_fragment)
        placeholder_type = _placeholder_type(obj, block, ids); token_id = _token_id(obj, block)
        attrs = {
            "id": runtime_id, "data-p2p-runtime-generated": "true", "data-p2p-placeholder": "true",
            "data-p2p-placeholder-type": placeholder_type, "data-p2p-object-type": obj["object_type"],
            "data-p2p-parent-object-id": str(obj.get("parent_id") or ""),
            "data-p2p-design-token-id": token_id, "data-p2p-flow-order": str(obj.get("flow_order", 0)),
        }
        group = ET.SubElement(parent, f"{{{SVG_NS}}}g", attrs); _add_bbox(group, obj)
        attr_names = {
            "fragment_id": "fragment-id", "parent_macro_section_id": "parent-macro-section-id",
            "subsection_id": "subsection-id", "primitive_id": "primitive-id",
            "target_slot_id": "target-slot-id", "route_id": "route-id",
            "placement_role": "placement-role", "slot_capacity_role": "slot-capacity-role",
        }
        for key, attr in attr_names.items():
            if ids.get(key) is not None: group.set(f"data-p2p-{attr}", str(ids[key]))
        source_id = obj.get("source_id")
        if source_id is not None: group.set("data-p2p-visual-source-id", str(source_id))
        content_ref = _content_reference(ids, indexes)
        if content_ref: group.set("data-p2p-content-ref", content_ref)
        approved_title_hash = None
        if obj["object_type"] == "MacroHeader" and ids.get("parent_macro_section_id"):
            approved_title_hash = indexes["macros"][ids["parent_macro_section_id"]]["display_title_sha256"]
        if obj["object_type"] == "SubsectionHeader" and ids.get("subsection_id"):
            approved_title_hash = canonical_sha256(indexes["subsections"][ids["subsection_id"]]["value"]["display_title"])
        if approved_title_hash: group.set("data-p2p-approved-title-sha256", approved_title_hash)
        text_ref = None; text_contract_hash = None
        if block:
            text_ref = f"flow_text_layout.json#/text_blocks/{text_entry[0]}"
            group.set("data-p2p-text-layout-ref", text_ref)
            group.set("data-p2p-measurement-id", block["measurement_id"])
            typography = block["typography"]
            for attr, value in (
                ("font-family-role", typography["font_family_role"]),
                ("requested-font-family", typography["requested_font_family"]),
                ("resolved-font-family", typography["resolved_font_family"]),
                ("font-fallback-state", typography["font_fallback_state"]),
                ("font-size-pt", _fmt(typography["font_size_pt"])),
                ("font-weight", str(typography["font_weight"])),
                ("color-role", typography["color_role"]), ("resolved-fill", typography["fill"]),
                ("alignment-role", block["alignment_role"]), ("alignment", block["alignment"]),
                ("text-anchor", block["text_anchor"]), ("anchor-x", _fmt(block["anchor_x"])),
                ("line-count", str(len(block["lines"]))),
            ): group.set(f"data-p2p-{attr}", str(value))
            text_contract_hash = canonical_sha256({
                "typography": typography, "alignment_role": block["alignment_role"],
                "alignment": block["alignment"], "text_anchor": block["text_anchor"],
                "anchor_x": block["anchor_x"], "anchor_y": block["anchor_y"],
                "lines": block["lines"], "line_boxes": block["line_boxes"],
            })
            group.set("data-p2p-text-contract-sha256", text_contract_hash)
        layout_ref = f"flow_layout.json#/objects/{object_id}"
        _add_surface(group, obj, runtime_id, tokens, layout_ref)
        records.append({
            "element_id": runtime_id, "object_id": object_id, "parent_id": obj.get("parent_id"),
            "object_type": obj["object_type"], "placeholder_type": placeholder_type,
            **ids, "visual_source_id": source_id, "design_token_id": token_id,
            "bbox": deepcopy(obj["bbox"]), "bbox_reference": layout_ref,
            "text_layout_reference": text_ref, "text_contract_sha256": text_contract_hash,
            "content_artifact_reference": content_ref,
        })
        for child in children.get(object_id, []): emit(child, group)

    for obj in roots: emit(obj, hierarchy)
    ET.indent(tree, space="  ")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = output_path.with_name(f".{output_path.name}.tmp")
    tree.write(temporary, encoding="utf-8", xml_declaration=True); temporary.replace(output_path)
    output_root = _safe_svg(output_path).getroot(); elements = list(output_root.iter())
    metrics = {
        "element_count": len(elements), "element_id_count": sum(item.get("id") is not None for item in elements),
        "placeholder_count": len(records), "text_element_count": sum(_local(item.tag) == "text" for item in elements),
        "image_element_count": sum(_local(item.tag) == "image" for item in elements),
        "data_uri_count": output_path.read_bytes().lower().count(b"data:"),
        "generated_surface_count": sum(item.get("data-p2p-runtime-generated") == "true" and _local(item.tag) == "rect" for item in elements),
    }
    return records, metrics


def compile_fragment_runtime_template(
    *, source_svg: Path, source_manifest: Path, phase2_dir: Path,
    module3_dir: Path, output_dir: Path,
) -> tuple[Path, dict[str, Any]]:
    paths, values, direct_inputs = load_fragment_phase3_inputs(
        source_svg=source_svg, source_manifest=source_manifest, phase2_dir=phase2_dir,
        module3_dir=module3_dir, output_dir=output_dir,
    )
    manifest = values["source_template_manifest"]; assignment = values["resolved_fragment_assignment"]
    route_contract = _route_contract(manifest)
    build_payload = {
        "compiler_version": COMPILER_VERSION, "derivation_rule_hash": DERIVATION_RULE_HASH,
        "direct_input_hashes": {item["role"]: item["sha256"] for item in direct_inputs},
    }
    build_id = f"sha256:{canonical_sha256(build_payload)}"
    runtime_path = output_dir / "runtime_template.svg"
    placeholders, metrics = _build_svg(
        source_svg=source_svg, layout=values["flow_layout"], text_layout=values["flow_text_layout"],
        fitted=values["fitted_fragment_projection"], assignment=assignment,
        tokens=values["resolved_design_tokens"], route_contract=route_contract,
        layout_sha256=file_sha256(paths["flow_layout"]),
        text_layout_sha256=file_sha256(paths["flow_text_layout"]),
        assignment_sha256=file_sha256(paths["resolved_fragment_assignment"]),
        build_id=build_id, output_path=runtime_path,
    )
    assignment_by_id = {item["fragment_id"]: item for item in assignment["fragments"]}
    layout_by_fragment = {
        item["fragment_id"]: item for item in values["flow_layout"]["objects"]
        if item["object_type"] in {"MacroSection", "MacroSectionFragment"} and item.get("fragment_id")
    }
    fragment_records = []
    for fragment in assignment["fragments"]:
        container = layout_by_fragment.get(fragment["fragment_id"])
        if container is None:
            raise FragmentRuntimeCompilerError(f"Fragment lacks Flow Layout container: {fragment['fragment_id']}")
        fragment_records.append({
            **deepcopy(fragment), "layout_container_id": container["id"], "bbox": deepcopy(container["bbox"]),
            "bbox_reference": f"flow_layout.json#/objects/{container['id']}",
        })
    counts = Counter(item["placement_role"] for item in assignment["fragments"])
    object_counts = Counter(item["object_type"] for item in values["flow_layout"]["objects"] if item.get("visibility") == "visible")
    placeholder_counts = Counter(item["placeholder_type"] for item in placeholders)
    content = values["poster_content"]
    warnings = deepcopy(values["slot_capacity_plan"]["warnings"])
    invariant = source_invariant_record(source_svg)
    record = {
        "artifact_type": "paper2poster.experimental.svg_flow.fragment_runtime_template_record",
        "schema_version": RECORD_VERSION, "profile": PROFILE, "document_id": assignment["document_id"],
        "identity": {
            "backend_id": BACKEND_ID, "backend_version": BACKEND_VERSION,
            "compiler_version": COMPILER_VERSION, "build_id": build_id,
        },
        "template": {
            "template_family": values["template_selection"]["template_family"],
            "template_id": manifest["template_id"], "template_version": manifest["template_version"],
            "manifest_schema_version": manifest["schema_version"],
        },
        "direct_inputs": direct_inputs,
        "capacity_lineage": {
            "support_route_contract": route_contract,
            "policy_id": values["slot_capacity_policy"]["policy_id"],
            "policy_version": values["slot_capacity_policy"]["policy_version"],
            "capacity_allocation_hash": values["slot_capacity_plan"]["allocation_hash"],
            "resolved_allocation_hash": assignment["allocation_hash"],
            "flow_groups": deepcopy(values["slot_capacity_plan"]["flow_groups"]),
            "warnings": warnings,
        },
        "hierarchy": {
            "logical_macro_count": len(content["macro_sections"]),
            "home_fragment_count": sum(item["route_id"] is None for item in assignment["fragments"]),
            "support_fragment_count": sum(item["route_id"] is not None for item in assignment["fragments"]),
            "macro_header_count": object_counts["MacroHeader"],
            "subsection_count": assignment["integrity"]["subsection_count"],
            "primitive_count": assignment["integrity"]["primitive_count"],
            "visual_count": object_counts["Visual"], "caption_count": object_counts["Caption"],
            "annotation_count": object_counts["Annotation"],
            "placement_role_distribution": dict(sorted(counts.items())),
            "fragment_records": fragment_records, "placeholder_records": placeholders,
            "placeholder_counts": dict(sorted(placeholder_counts.items())),
        },
        "derivation": {
            "compiler_version": COMPILER_VERSION, "rule_version": DERIVATION_RULE_VERSION,
            "rule_hash": DERIVATION_RULE_HASH, "rules": DERIVATION_RULES,
            "fragment_policy": "resolved_fragment_assignment_v3_verbatim",
            "placeholder_policy": "metadata_only_no_population",
            "design_token_policy": "flow_text_layout_v4_and_resolved_tokens_v2_verbatim",
            "source_invariant_fingerprint": invariant["source_invariant_fingerprint"],
            "source_style_fingerprint": invariant["source_style_fingerprint"],
        },
        "source_invariants": {**invariant, "source_template_sha256": file_sha256(source_svg)},
        "output": {
            "path": relative_path(runtime_path, output_dir), "sha256": file_sha256(runtime_path),
            **metrics, "object_counts": dict(sorted(object_counts.items())),
        },
        "warnings": warnings,
        "phase_boundary": {
            "terminal_artifact": "runtime_template.svg", "runtime_record_generated": True,
            "renderer_invoked": False, "poster_svg_generated": False,
            "render_manifest_generated": False, "render_report_generated": False,
            "preview_generated": False, "visual_critic_invoked": False,
            "revision_or_refinement_invoked": False, "module5_invoked": False,
            "external_api_or_network_invoked": False,
        },
    }
    errors = schema_errors(record, "fragment-runtime-template-record.schema.json")
    if errors:
        raise FragmentRuntimeCompilerError(f"Runtime Record v3 schema failure: {errors[0]}")
    return runtime_path, record


__all__ = [
    "BACKEND_ID", "BACKEND_VERSION", "COMPILER_VERSION", "DERIVATION_RULE_HASH",
    "DERIVATION_RULES", "RECORD_VERSION", "RUNTIME_OBJECT_TYPES", "STRUCTURAL_TOKENS",
    "FragmentRuntimeCompilerError", "compile_fragment_runtime_template",
    "load_fragment_phase3_inputs", "source_invariant_record",
]
