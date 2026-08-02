"""Independent Full Validator v3 for Fragment-aware Runtime Templates."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
import re
from typing import Any, Mapping
import xml.etree.ElementTree as ET

from .fragment_runtime_template_compiler import (
    COMPILER_VERSION,
    DERIVATION_RULE_HASH,
    RUNTIME_OBJECT_TYPES,
    STRUCTURAL_TOKENS,
    source_invariant_record,
)
from .hierarchical_common import PROFILE, canonical_sha256, file_sha256, issue, load_json, schema_errors


VALIDATOR_VERSION = "3.0.0"
REPORT_VERSION = "3.0.0"


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _same(left: Any, right: Any) -> bool:
    try:
        return abs(float(left) - float(right)) <= 0.0001
    except (TypeError, ValueError):
        return left == right


def _add(errors: list[dict[str, Any]], condition: bool, code: str, path: str, message: str) -> None:
    if not condition:
        errors.append(issue(code, path, message))


def _safe_parse(path: Path) -> tuple[ET.Element | None, bytes, list[dict[str, Any]]]:
    errors: list[dict[str, Any]] = []
    try:
        raw = path.read_bytes()
    except OSError as exc:
        return None, b"", [issue("RUNTIME_SVG_MISSING", "runtime_template.svg", str(exc))]
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        errors.append(issue("UNSAFE_XML", "runtime_template.svg", "DOCTYPE/ENTITY is forbidden"))
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        return None, raw, errors + [issue("INVALID_XML", "runtime_template.svg", str(exc))]
    forbidden = {"script", "foreignObject", "iframe", "object", "embed", "use"}
    for element in root.iter():
        if _local(element.tag) in forbidden:
            errors.append(issue("UNSAFE_SVG_ELEMENT", f"runtime_template.svg#{element.get('id', _local(element.tag))}", "Forbidden SVG element"))
        for name, value in element.attrib.items():
            local = _local(name).lower()
            if local.startswith("on"):
                errors.append(issue("UNSAFE_EVENT_ATTRIBUTE", f"runtime_template.svg#{element.get('id', _local(element.tag))}", name))
            if local in {"href", "src"} and re.match(r"^(?:https?:|data:)", value, re.I):
                errors.append(issue("UNSAFE_RESOURCE", f"runtime_template.svg#{element.get('id', _local(element.tag))}", value[:80]))
    return root, raw, errors


def _route_contract(manifest: Mapping[str, Any]) -> dict[str, Any]:
    routes = sorted(manifest["hierarchical_capabilities"]["slot_capacity_v2"]["support_routes"], key=lambda item: item["route_id"])
    return {
        "sha256": canonical_sha256(routes),
        "route_hashes": {item["route_id"]: canonical_sha256(item) for item in routes},
        "derivation_source": "manifest_route.destination_placement_role",
    }


def _resolve_inputs(record: Mapping[str, Any], base: Path) -> tuple[dict[str, Path], dict[str, dict[str, Any]], list[dict[str, Any]]]:
    paths: dict[str, Path] = {}; values: dict[str, dict[str, Any]] = {}; errors: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, item in enumerate(record.get("direct_inputs", [])):
        role = item.get("role"); path = f"$.direct_inputs[{index}]"
        if not role or role in seen:
            errors.append(issue("DIRECT_INPUT_ROLE_DUPLICATE", f"{path}.role", "Direct-input roles must be unique")); continue
        seen.add(role)
        target = Path(str(item.get("path", "")))
        target = target.resolve() if target.is_absolute() else (base / target).resolve()
        paths[role] = target
        if not target.is_file():
            errors.append(issue("DIRECT_INPUT_MISSING", f"{path}.path", f"Missing direct input {role}")); continue
        if file_sha256(target) != item.get("sha256"):
            errors.append(issue("DIRECT_INPUT_HASH_MISMATCH", f"{path}.sha256", f"Hash changed for {role}")); continue
        if role != "source_template_svg":
            try:
                value = load_json(target); values[role] = value
            except Exception as exc:  # validation must publish a report
                errors.append(issue("DIRECT_INPUT_JSON", f"{path}.path", str(exc))); continue
            if value.get("schema_version") != item.get("schema_version") or value.get("artifact_type") != item.get("artifact_type"):
                errors.append(issue("DIRECT_INPUT_IDENTITY", path, f"Recorded identity differs for {role}"))
    return paths, values, errors


def _descendants(object_id: str, layout_by_id: Mapping[str, Mapping[str, Any]]) -> set[str]:
    result: set[str] = set(); changed = True
    while changed:
        changed = False
        for child_id, obj in layout_by_id.items():
            if child_id not in result and obj.get("parent_id") in ({object_id} | result):
                result.add(child_id); changed = True
    return result


def validate_fragment_runtime_template(
    *, runtime_svg: Path, record: Mapping[str, Any], record_base_dir: Path,
) -> dict[str, Any]:
    errors = schema_errors(record, "fragment-runtime-template-record.schema.json")
    warnings: list[dict[str, Any]] = []
    paths, values, input_errors = _resolve_inputs(record, record_base_dir); errors.extend(input_errors)
    root, raw, xml_errors = _safe_parse(runtime_svg); errors.extend(xml_errors)
    metrics = {
        "element_count": 0, "element_id_count": 0, "unique_element_id_count": 0,
        "placeholder_count": 0, "text_element_count": 0, "image_element_count": 0,
        "data_uri_count": raw.lower().count(b"data:"),
    }
    required_roles = {
        "source_template_svg", "source_template_manifest", "blue_design_contract",
        "slot_capacity_policy", "candidate_typography_measurement", "slot_capacity_plan",
        "resolved_fragment_assignment", "fitted_fragment_projection", "resolved_design_tokens",
        "typography_measurement", "flow_layout", "flow_text_layout", "poster_content",
        "poster_spec", "poster_assets", "template_selection", "capacity_feasibility",
    }
    _add(errors, required_roles <= set(paths), "DIRECT_INPUT_SET", "$.direct_inputs", "Required direct inputs are incomplete")
    if runtime_svg.is_file():
        _add(errors, file_sha256(runtime_svg) == record.get("output", {}).get("sha256"), "RUNTIME_HASH_MISMATCH", "$.output.sha256", "Runtime SVG hash differs")
    if root is not None:
        elements = list(root.iter()); ids = [item.get("id") for item in elements if item.get("id")]
        placeholders = [item for item in elements if item.get("data-p2p-placeholder") == "true"]
        metrics.update({
            "element_count": len(elements), "element_id_count": len(ids), "unique_element_id_count": len(set(ids)),
            "placeholder_count": len(placeholders),
            "text_element_count": sum(_local(item.tag) == "text" for item in elements),
            "image_element_count": sum(_local(item.tag) == "image" for item in elements),
        })
        _add(errors, len(ids) == len(set(ids)), "DUPLICATE_ELEMENT_ID", "runtime_template.svg", "SVG IDs must be unique")
        _add(errors, root.get("data-p2p-runtime-template") == "true" and root.get("data-p2p-fragment-aware") == "true", "RUNTIME_ROOT", "runtime_template.svg", "Fragment Runtime root markers are missing")
        _add(errors, root.get("data-p2p-runtime-compiler-version") == COMPILER_VERSION, "COMPILER_VERSION", "runtime_template.svg", "Compiler marker differs")
        _add(errors, root.get("data-p2p-runtime-build-id") == record.get("identity", {}).get("build_id"), "BUILD_ID", "runtime_template.svg", "Build ID differs")
    else:
        elements = []; placeholders = []

    manifest = values.get("source_template_manifest")
    policy = values.get("slot_capacity_policy")
    candidates = values.get("candidate_typography_measurement")
    plan = values.get("slot_capacity_plan")
    assignment = values.get("resolved_fragment_assignment")
    fitted = values.get("fitted_fragment_projection")
    tokens = values.get("resolved_design_tokens")
    layout = values.get("flow_layout")
    text_layout = values.get("flow_text_layout")
    content = values.get("poster_content")
    assets = values.get("poster_assets")
    gate = values.get("capacity_feasibility")

    if manifest and policy and candidates and plan and assignment:
        route_contract = _route_contract(manifest); routes = {item["route_id"]: item for item in manifest["hierarchical_capabilities"]["slot_capacity_v2"]["support_routes"]}
        _add(errors, manifest.get("schema_version") == "3.0.0", "MANIFEST_VERSION", "source_template_manifest", "Manifest Schema 3.0.0 is required")
        _add(errors, policy.get("schema_version") == "2.0.0" and policy.get("policy_version") == "2.1.0", "CAPACITY_POLICY_VERSION", "slot_capacity_policy", "Policy Schema 2.0/Policy 2.1 is required")
        _add(errors, record.get("capacity_lineage", {}).get("support_route_contract") == route_contract, "ROUTE_CONTRACT_HASH_MISMATCH", "$.capacity_lineage.support_route_contract", "Recorded Route Contract differs")
        _add(errors, candidates.get("support_route_contract") == route_contract and plan.get("support_route_contract") == route_contract and assignment.get("source", {}).get("support_route_contract") == route_contract, "ROUTE_CONTRACT_HASH_MISMATCH", "direct_inputs", "A Phase 2 Route Contract differs")
        slot_roles = {item["id"]: item["height_v2"]["capacity_role"] for item in manifest["slots"]}
        candidate_by_key = {(item["subsection_id"], item["destination_slot_id"]): item for item in candidates["candidates"] if item.get("status") == "measured"}
        seen_subs: list[str] = []; seen_primitives: list[str] = []
        for index, fragment in enumerate(assignment["fragments"]):
            path = f"resolved_fragment_assignment.json#/fragments/{index}"
            target = fragment["target_slot_id"]
            _add(errors, target in slot_roles and fragment.get("target_slot_capacity_role") == slot_roles.get(target), "TARGET_SLOT_CAPACITY_ROLE_MISMATCH", path, "Target Slot capacity role differs")
            route_id = fragment.get("route_id")
            if route_id is not None:
                route = routes.get(route_id)
                _add(errors, route is not None, "INVALID_ROUTE", path, "Support Route is not declared")
                if route is not None:
                    _add(errors, fragment.get("placement_role") == route.get("destination_placement_role") == fragment.get("destination_placement_role"), "FRAGMENT_PLACEMENT_ROLE_MISMATCH", path, "Fragment role differs from selected Route")
                    _add(errors, fragment.get("route_contract_sha256") == canonical_sha256(route), "ROUTE_CONTRACT_HASH_MISMATCH", path, "Fragment Route hash differs")
            else:
                _add(errors, fragment.get("route_contract_sha256") is None, "HOME_ROUTE_CONTRACT", path, "Home Fragment may not claim a Support Route hash")
            expected_measures = []
            for sub_id in fragment["subsection_ids"]:
                seen_subs.append(sub_id); candidate = candidate_by_key.get((sub_id, target))
                if candidate is None:
                    errors.append(issue("DESTINATION_MEASUREMENT_MISSING", path, f"Missing destination measurement for {sub_id}"))
                else: expected_measures.append(candidate["measurement_hash"])
            seen_primitives.extend(fragment["primitive_ids"])
            _add(errors, fragment.get("destination_measurement_hash") == canonical_sha256(expected_measures), "DESTINATION_MEASUREMENT_HASH", path, "Destination measurement lineage differs")
        _add(errors, len(seen_subs) == len(set(seen_subs)), "DUPLICATE_SUBSECTION", "resolved_fragment_assignment.json#/fragments", "Subsection occurs more than once")
        _add(errors, len(seen_primitives) == len(set(seen_primitives)), "DUPLICATE_PRIMITIVE", "resolved_fragment_assignment.json#/fragments", "Primitive occurs more than once")
        _add(errors, plan.get("allocation_hash") == (plan.get("selected_candidate") or {}).get("allocation_hash"), "CAPACITY_PLAN_TAMPER", "slot_capacity_plan.json#/allocation_hash", "Capacity allocation hash differs from selected candidate")
        expected_resolved_hash = canonical_sha256({"fragments": assignment["fragments"], "capacity_allocation_hash": plan["allocation_hash"], "support_route_contract_sha256": route_contract["sha256"]})
        _add(errors, assignment.get("allocation_hash") == expected_resolved_hash, "RESOLVED_ALLOCATION_HASH", "resolved_fragment_assignment.json#/allocation_hash", "Resolved allocation hash differs")
        _add(errors, record.get("capacity_lineage", {}).get("capacity_allocation_hash") == plan.get("allocation_hash") and record.get("capacity_lineage", {}).get("resolved_allocation_hash") == assignment.get("allocation_hash"), "CAPACITY_LINEAGE", "$.capacity_lineage", "Allocation lineage differs")
        _add(errors, record.get("capacity_lineage", {}).get("flow_groups") == plan.get("flow_groups"), "FLOW_GROUP_LINEAGE", "$.capacity_lineage.flow_groups", "Flow Group capacity values differ")
        _add(errors, record.get("warnings") == plan.get("warnings") == record.get("capacity_lineage", {}).get("warnings"), "CAPACITY_WARNING_MISMATCH", "$.warnings", "Capacity warnings were changed or dropped")
        warnings.extend(plan.get("warnings", []))
    else:
        route_contract = None

    if gate:
        _add(errors, gate.get("status") == "passed" and gate.get("runtime_allowed") is True, "PHASE2_GATE", "capacity_feasibility", "Capacity/Typography Gate is not passed")

    if root is not None and "source_template_svg" in paths and paths["source_template_svg"].is_file():
        try:
            source_inv = source_invariant_record(paths["source_template_svg"])
            runtime_inv = source_invariant_record(runtime_svg)
        except Exception as exc:  # unsafe/tampered runtime must produce a failed report
            errors.append(issue("SOURCE_INVARIANT_PARSE", "runtime_template.svg", str(exc)))
        else:
            _add(errors, file_sha256(paths["source_template_svg"]) == record.get("source_invariants", {}).get("source_template_sha256"), "SOURCE_TEMPLATE_HASH", "$.source_invariants", "Source SVG hash differs")
            _add(errors, source_inv["source_invariant_fingerprint"] == runtime_inv["source_invariant_fingerprint"] == record.get("derivation", {}).get("source_invariant_fingerprint"), "SOURCE_INVARIANT", "runtime_template.svg", "Source topology/canvas changed")
            _add(errors, source_inv["source_style_fingerprint"] == runtime_inv["source_style_fingerprint"] == record.get("derivation", {}).get("source_style_fingerprint"), "SOURCE_STYLE_FINGERPRINT", "runtime_template.svg", "Source style changed")
            _add(errors, root.get("data-p2p-runtime-source-svg-sha256") == file_sha256(paths["source_template_svg"]), "SOURCE_ROOT_HASH", "runtime_template.svg", "Source hash marker differs")

    placeholder_by_object: dict[str, list[ET.Element]] = {}
    for element in placeholders:
        placeholder_by_object.setdefault(str(element.get("data-p2p-layout-object-id")), []).append(element)
    if root is not None and layout and text_layout and fitted and assignment and tokens and content:
        layout_by_id = {item["id"]: item for item in layout["objects"]}
        expected = {item["id"]: item for item in layout["objects"] if item["object_type"] in RUNTIME_OBJECT_TYPES and item.get("visibility") == "visible"}
        _add(errors, set(placeholder_by_object) == set(expected), "PLACEHOLDER_COVERAGE", "runtime_template.svg", "Visible Flow Layout placeholder coverage differs")
        for object_id, obj in expected.items():
            matches = placeholder_by_object.get(object_id, [])
            _add(errors, len(matches) == 1, "PLACEHOLDER_CARDINALITY", f"flow_layout.json#/objects/{object_id}", "Expected one placeholder")
            if len(matches) != 1: continue
            group = matches[0]
            _add(errors, group.get("data-p2p-object-type") == obj["object_type"] and group.get("data-p2p-parent-object-id", "") == str(obj.get("parent_id") or ""), "PLACEHOLDER_METADATA", f"runtime_template.svg#{group.get('id')}", "Object type/parent differs")
            for key in ("x", "y", "width", "height"):
                _add(errors, _same(group.get(f"data-p2p-{key}"), obj["bbox"][key]), "BBOX_MISMATCH", f"runtime_template.svg#{group.get('id')}", f"{key} differs from Flow Layout")
        for element in elements:
            if element.get("data-p2p-runtime-generated") == "true" and _local(element.tag) == "rect":
                object_id = element.get("data-p2p-layout-object-id"); obj = layout_by_id.get(str(object_id))
                _add(errors, obj is not None, "GENERATED_GEOMETRY_SOURCE", f"runtime_template.svg#{element.get('id')}", "Generated surface lacks a layout object")
                if obj:
                    for key in ("x", "y", "width", "height"):
                        _add(errors, _same(element.get(key), obj["bbox"][key]), "GENERATED_GEOMETRY_MISMATCH", f"runtime_template.svg#{element.get('id')}", f"Surface {key} differs")
        for slot in (item for item in layout["objects"] if item["object_type"] == "TemplateSlot"):
            boxes = [item for item in elements if item.get("data-p2p-slot-box") == "true" and item.get("data-p2p-layout-object-id") == slot["id"]]
            _add(errors, len(boxes) == 1, "SLOT_BOX_CARDINALITY", f"flow_layout.json#/objects/{slot['id']}", "Source Slot box missing/duplicated")
            if len(boxes) == 1:
                for key in ("x", "y", "width", "height"):
                    _add(errors, _same(boxes[0].get(key), slot["bbox"][key]), "SLOT_GEOMETRY_MISMATCH", f"runtime_template.svg#{slot['id']}", f"Slot {key} differs")
        text_index = {item["layout_object_id"]: (index, item) for index, item in enumerate(text_layout["text_blocks"])}
        for object_id, (index, block) in text_index.items():
            matches = placeholder_by_object.get(object_id, [])
            if len(matches) != 1: continue
            group = matches[0]; typography = block["typography"]
            expected_hash = canonical_sha256({"typography": typography, "alignment_role": block["alignment_role"], "alignment": block["alignment"], "text_anchor": block["text_anchor"], "anchor_x": block["anchor_x"], "anchor_y": block["anchor_y"], "lines": block["lines"], "line_boxes": block["line_boxes"]})
            _add(errors, group.get("data-p2p-text-layout-ref") == f"flow_text_layout.json#/text_blocks/{index}" and group.get("data-p2p-text-contract-sha256") == expected_hash, "TEXT_LAYOUT_MISMATCH", f"runtime_template.svg#{group.get('id')}", "Text Layout reference/hash differs")
            for attr, value in (("font-size-pt", typography["font_size_pt"]), ("font-weight", typography["font_weight"]), ("color-role", typography["color_role"]), ("resolved-fill", typography["fill"]), ("alignment-role", block["alignment_role"]), ("alignment", block["alignment"]), ("text-anchor", block["text_anchor"]), ("anchor-x", block["anchor_x"]), ("line-count", len(block["lines"]))):
                actual = group.get(f"data-p2p-{attr}")
                _add(errors, _same(actual, value), "TYPOGRAPHY_MISMATCH", f"runtime_template.svg#{group.get('id')}", f"{attr} differs")
            _add(errors, typography["color_role"] in tokens["color_roles"] and tokens["color_roles"][typography["color_role"]] == typography["fill"], "PALETTE_TOKEN_MISMATCH", f"flow_text_layout.json#/text_blocks/{index}", "Color role/fill is not resolved by Design Tokens")
        allowed_tokens = set(tokens["text_roles"]) | STRUCTURAL_TOKENS
        for group in placeholders:
            _add(errors, group.get("data-p2p-design-token-id") in allowed_tokens, "UNKNOWN_DESIGN_TOKEN", f"runtime_template.svg#{group.get('id')}", "Unknown design token")
        assignment_by_id = {item["fragment_id"]: item for item in assignment["fragments"]}
        fragment_records = {item["fragment_id"]: item for item in record.get("hierarchy", {}).get("fragment_records", [])}
        container_by_fragment = {item["fragment_id"]: item for item in layout["objects"] if item["object_type"] in {"MacroSection", "MacroSectionFragment"} and item.get("fragment_id")}
        _add(errors, set(fragment_records) == set(assignment_by_id) == set(container_by_fragment), "FRAGMENT_COVERAGE", "$.hierarchy.fragment_records", "Fragment sets differ")
        macro_headers = [item for item in layout["objects"] if item["object_type"] == "MacroHeader" and item.get("visibility") == "visible"]
        header_count_by_macro: Counter[str] = Counter()
        for fragment_id, fragment in assignment_by_id.items():
            container = container_by_fragment.get(fragment_id)
            if not container: continue
            descendants = _descendants(container["id"], layout_by_id)
            headers = [item for item in macro_headers if item["id"] in descendants]
            if fragment["route_id"] is None:
                header_count_by_macro[fragment["parent_macro_section_id"]] += len(headers)
                _add(errors, len(headers) == 1 and container["object_type"] == "MacroSection", "HOME_MACRO_HEADER", f"flow_layout.json#/objects/{container['id']}", "Home Fragment requires one Macro Header")
            else:
                _add(errors, len(headers) == 0 and container["object_type"] == "MacroSectionFragment", "SUPPORT_MACRO_HEADER", f"flow_layout.json#/objects/{container['id']}", "Support Fragment must not contain a Macro Header")
            rec = fragment_records.get(fragment_id)
            if rec:
                for key in ("placement_role", "destination_placement_role", "target_slot_id", "target_slot_capacity_role", "route_id", "subsection_ids", "primitive_ids", "visual_source_ids", "flow_order"):
                    _add(errors, rec.get(key) == fragment.get(key), "FRAGMENT_RECORD_MISMATCH", f"$.hierarchy.fragment_records.{fragment_id}", f"{key} differs from assignment")
                _add(errors, rec.get("bbox") == container["bbox"] and rec.get("layout_container_id") == container["id"], "FRAGMENT_BBOX_MISMATCH", f"$.hierarchy.fragment_records.{fragment_id}", "Fragment bbox/container differs")
            group = placeholder_by_object.get(container["id"], [None])[0]
            if group is not None:
                _add(errors, group.get("data-p2p-fragment-id") == fragment_id and group.get("data-p2p-placement-role") == fragment["placement_role"] and group.get("data-p2p-target-slot-id") == fragment["target_slot_id"] and group.get("data-p2p-slot-capacity-role") == fragment["target_slot_capacity_role"], "FRAGMENT_PLACEHOLDER_MISMATCH", f"runtime_template.svg#{group.get('id')}", "Fragment placeholder metadata differs")
        macro_ids = {item["section_id"] for item in content["macro_sections"]}
        _add(errors, set(header_count_by_macro) == macro_ids and all(value == 1 for value in header_count_by_macro.values()), "MACRO_HEADER_COUNT", "flow_layout.json#/objects", "Every Logical Macro requires exactly one Header")
        _add(errors, len(macro_ids) == record.get("hierarchy", {}).get("logical_macro_count") and len(macro_headers) == record.get("hierarchy", {}).get("macro_header_count"), "LOGICAL_MACRO_COUNT", "$.hierarchy", "Logical Macro/Header counts differ")
        expected_subs = [sub["subsection_id"] for section in content["macro_sections"] for sub in section["subsections"]]
        expected_primitives = [primitive["primitive_id"] for section in content["macro_sections"] for sub in section["subsections"] for primitive in sub["primitives"]]
        _add(errors, Counter(expected_subs) == Counter(item for fragment in assignment["fragments"] for item in fragment["subsection_ids"]), "SUBSECTION_COVERAGE", "resolved_fragment_assignment.json", "Subsection coverage differs from content")
        _add(errors, Counter(expected_primitives) == Counter(item for fragment in assignment["fragments"] for item in fragment["primitive_ids"]), "PRIMITIVE_COVERAGE", "resolved_fragment_assignment.json", "Primitive coverage differs from content")
        for sub_id in expected_subs: _add(errors, len(placeholder_by_object.get(sub_id, [])) == 1, "SUBSECTION_PLACEHOLDER", f"runtime_template.svg#{sub_id}", "Subsection placeholder missing/duplicated")
        for primitive_id in expected_primitives: _add(errors, len(placeholder_by_object.get(primitive_id, [])) == 1, "PRIMITIVE_PLACEHOLDER", f"runtime_template.svg#{primitive_id}", "Primitive placeholder missing/duplicated")
        layout_visuals = [item for item in layout["objects"] if item["object_type"] == "Visual" and item.get("visibility") == "visible"]
        assigned_visuals = [item for fragment in assignment["fragments"] for item in fragment["visual_source_ids"]]
        _add(errors, Counter(item["source_id"] for item in layout_visuals) == Counter(assigned_visuals), "VISUAL_COVERAGE", "flow_layout.json#/objects", "Visual coverage differs")
        asset_visuals = [item["source_id"] for item in (assets or {}).get("assets", [])]
        _add(
            errors,
            assignment.get("integrity", {}).get("visual_source_ids_sha256") == canonical_sha256(assigned_visuals)
            and Counter(asset_visuals) == Counter(assigned_visuals),
            "VISUAL_SOURCE_HASH_MISMATCH",
            "resolved_fragment_assignment.json#/integrity/visual_source_ids_sha256",
            "Visual source ID lineage differs from the Assignment or Asset Registry",
        )
        for hero_fragment in (item for item in assignment["fragments"] if item["placement_role"] == "hero"):
            container = container_by_fragment.get(hero_fragment["fragment_id"]); descendants = _descendants(container["id"], layout_by_id) if container else set()
            hero_visuals = [item for item in layout_visuals if item["id"] in descendants]
            bundles = [item for item in layout["objects"] if item["object_type"] == "FigureBundle" and item["id"] in descendants]
            _add(errors, hero_fragment["route_id"] is None and Counter(item["source_id"] for item in hero_visuals) == Counter(hero_fragment["visual_source_ids"]), "HERO_ANCHOR_MOVED", "resolved_fragment_assignment.json", "Hero Visual membership/anchor differs")
            _add(errors, all(item["source_id"] in hero_fragment["visual_source_ids"] for item in bundles), "HERO_BUNDLE_SPLIT", "flow_layout.json", "Hero Figure Bundle is incomplete")
        _add(errors, record.get("hierarchy", {}).get("subsection_count") == len(expected_subs) and record.get("hierarchy", {}).get("primitive_count") == len(expected_primitives), "HIERARCHY_COUNTS", "$.hierarchy", "Recorded coverage counts differ")
        record_placeholders = {item["object_id"]: item for item in record.get("hierarchy", {}).get("placeholder_records", [])}
        _add(errors, len(record_placeholders) == len(record.get("hierarchy", {}).get("placeholder_records", [])) == len(placeholders), "PLACEHOLDER_RECORD_COVERAGE", "$.hierarchy.placeholder_records", "Runtime Record placeholder coverage differs")
        for object_id, obj in expected.items():
            entry = record_placeholders.get(object_id)
            _add(errors, entry is not None and entry.get("bbox") == obj["bbox"] and entry.get("parent_id") == obj.get("parent_id"), "PLACEHOLDER_RECORD_MISMATCH", f"$.hierarchy.placeholder_records.{object_id}", "Recorded placeholder geometry/parent differs")
        _add(errors, root.get("data-p2p-runtime-flow-layout-sha256") == file_sha256(paths["flow_layout"]), "LAYOUT_ROOT_HASH", "runtime_template.svg", "Flow Layout root hash differs")
        _add(errors, root.get("data-p2p-runtime-flow-text-layout-sha256") == file_sha256(paths["flow_text_layout"]), "TEXT_LAYOUT_ROOT_HASH", "runtime_template.svg", "Flow Text Layout root hash differs")
        _add(errors, root.get("data-p2p-runtime-assignment-sha256") == file_sha256(paths["resolved_fragment_assignment"]), "ASSIGNMENT_ROOT_HASH", "runtime_template.svg", "Assignment root hash differs")
        if route_contract:
            _add(errors, root.get("data-p2p-runtime-route-contract-sha256") == route_contract["sha256"], "ROUTE_ROOT_HASH", "runtime_template.svg", "Route Contract root hash differs")

    _add(errors, metrics["text_element_count"] == 0, "ACTUAL_CONTENT_LEAKAGE", "runtime_template.svg", "Runtime must contain zero text elements")
    _add(errors, metrics["image_element_count"] == 0 and metrics["data_uri_count"] == 0, "IMAGE_DATA_URI_LEAKAGE", "runtime_template.svg", "Runtime must contain zero images/data URIs")
    visible_text = " ".join((item.text or "") for item in elements if _local(item.tag) == "text")
    internal_values: list[str] = []
    if assignment:
        internal_values.extend(item["fragment_id"] for item in assignment["fragments"])
        internal_values.extend(item["target_slot_id"] for item in assignment["fragments"])
        internal_values.extend(item["route_id"] for item in assignment["fragments"] if item.get("route_id"))
        internal_values.extend(item["placement_role"] for item in assignment["fragments"])
    _add(errors, not any(value and value in visible_text for value in internal_values), "INTERNAL_ROLE_VISIBLE_LEAKAGE", "runtime_template.svg", "Slot/Route/Fragment/placement role leaked as visible text")

    build_payload = {"compiler_version": COMPILER_VERSION, "derivation_rule_hash": DERIVATION_RULE_HASH, "direct_input_hashes": {item["role"]: item["sha256"] for item in record.get("direct_inputs", [])}}
    _add(errors, record.get("identity", {}).get("build_id") == f"sha256:{canonical_sha256(build_payload)}", "BUILD_ID_DERIVATION", "$.identity.build_id", "Build ID is not deterministic")
    output = record.get("output", {})
    for key in ("element_count", "element_id_count", "placeholder_count", "text_element_count", "image_element_count", "data_uri_count"):
        _add(errors, output.get(key) == metrics.get(key), "OUTPUT_METRIC_MISMATCH", f"$.output.{key}", f"Recorded {key} differs")
    boundary = record.get("phase_boundary", {})
    forbidden_flags = ("renderer_invoked", "poster_svg_generated", "render_manifest_generated", "render_report_generated", "preview_generated", "visual_critic_invoked", "revision_or_refinement_invoked", "module5_invoked", "external_api_or_network_invoked")
    for key in forbidden_flags: _add(errors, boundary.get(key) is False, "PHASE_BOUNDARY", f"$.phase_boundary.{key}", f"Phase 3 boundary flag must be false: {key}")
    _add(errors, record.get("derivation", {}).get("rule_hash") == DERIVATION_RULE_HASH, "DERIVATION_RULE_HASH", "$.derivation.rule_hash", "Derivation rule hash differs")

    codes = {item["code"] for item in errors}
    checks = {
        "01_xml_svg_safe": not codes & {"UNSAFE_XML", "INVALID_XML", "UNSAFE_SVG_ELEMENT", "UNSAFE_EVENT_ATTRIBUTE", "UNSAFE_RESOURCE"},
        "02_source_template_hash": "SOURCE_TEMPLATE_HASH" not in codes,
        "03_template_manifest_hash": not any(item["code"] == "DIRECT_INPUT_HASH_MISMATCH" and "source_template_manifest" in item["message"] for item in errors),
        "04_blue_contract_hash": not any(item["code"] == "DIRECT_INPUT_HASH_MISMATCH" and "blue_design_contract" in item["message"] for item in errors),
        "05_capacity_policy_hash": not any(item["code"] == "DIRECT_INPUT_HASH_MISMATCH" and "slot_capacity_policy" in item["message"] for item in errors),
        "06_route_contract_hash": "ROUTE_CONTRACT_HASH_MISMATCH" not in codes and "ROUTE_ROOT_HASH" not in codes,
        "07_candidate_measurement_hash": not any(item["code"] == "DIRECT_INPUT_HASH_MISMATCH" and "candidate_typography_measurement" in item["message"] for item in errors),
        "08_capacity_plan_allocation": not codes & {"CAPACITY_PLAN_TAMPER", "CAPACITY_LINEAGE"},
        "09_resolved_assignment_hash": not codes & {"RESOLVED_ALLOCATION_HASH", "ASSIGNMENT_ROOT_HASH"},
        "10_route_destination_role": "FRAGMENT_PLACEMENT_ROLE_MISMATCH" not in codes,
        "11_slot_capacity_role_independent": "TARGET_SLOT_CAPACITY_ROLE_MISMATCH" not in codes,
        "12_layout_text_hashes": not codes & {"LAYOUT_ROOT_HASH", "TEXT_LAYOUT_ROOT_HASH"},
        "13_runtime_svg_hash": "RUNTIME_HASH_MISMATCH" not in codes,
        "14_unique_ids": "DUPLICATE_ELEMENT_ID" not in codes,
        "15_logical_macro_count": not codes & {"LOGICAL_MACRO_COUNT", "MACRO_HEADER_COUNT"},
        "16_home_support_fragment_counts": "FRAGMENT_COVERAGE" not in codes,
        "17_macro_header_once": not codes & {"HOME_MACRO_HEADER", "MACRO_HEADER_COUNT"},
        "18_support_has_no_macro_header": "SUPPORT_MACRO_HEADER" not in codes,
        "19_subsection_primitive_once": not codes & {"DUPLICATE_SUBSECTION", "DUPLICATE_PRIMITIVE", "SUBSECTION_COVERAGE", "PRIMITIVE_COVERAGE"},
        "20_hero_bundle_complete": not codes & {"HERO_ANCHOR_MOVED", "HERO_BUNDLE_SPLIT"},
        "21_fragment_bbox_exact": not codes & {"BBOX_MISMATCH", "FRAGMENT_BBOX_MISMATCH"},
        "22_text_placeholder_exact": not codes & {"TEXT_LAYOUT_MISMATCH", "TYPOGRAPHY_MISMATCH"},
        "23_design_tokens_palette": not codes & {"UNKNOWN_DESIGN_TOKEN", "PALETTE_TOKEN_MISMATCH"},
        "24_internal_fields_not_visible": "INTERNAL_ROLE_VISIBLE_LEAKAGE" not in codes,
        "25_no_actual_content": "ACTUAL_CONTENT_LEAKAGE" not in codes,
        "26_no_image_or_data_uri": "IMAGE_DATA_URI_LEAKAGE" not in codes,
        "27_source_style_fingerprint": "SOURCE_STYLE_FINGERPRINT" not in codes,
        "28_route_fragment_role_exact": not codes & {"INVALID_ROUTE", "FRAGMENT_RECORD_MISMATCH", "FRAGMENT_PLACEHOLDER_MISMATCH"},
        "29_capacity_warnings_transmitted": "CAPACITY_WARNING_MISMATCH" not in codes,
        "30_no_capacity_or_geometry_reallocation": not codes & {"FLOW_GROUP_LINEAGE", "SLOT_GEOMETRY_MISMATCH", "GENERATED_GEOMETRY_MISMATCH", "PLACEHOLDER_RECORD_MISMATCH"},
        "31_destination_measurements_present": not codes & {"DESTINATION_MEASUREMENT_MISSING", "DESTINATION_MEASUREMENT_HASH"},
        "32_direct_inputs_hash_locked": not any(item["code"].startswith("DIRECT_INPUT") for item in errors),
        "33_phase_boundary_respected": "PHASE_BOUNDARY" not in codes,
        "34_deterministic_build_id": "BUILD_ID_DERIVATION" not in codes,
        "35_visual_source_hash": "VISUAL_SOURCE_HASH_MISMATCH" not in codes,
    }
    report = {
        "artifact_type": "paper2poster.experimental.svg_flow.fragment_runtime_template_validation_report",
        "schema_version": REPORT_VERSION, "validator_version": VALIDATOR_VERSION,
        "profile": PROFILE, "document_id": record.get("document_id"),
        "valid": not errors, "checks": checks, "metrics": metrics,
        "errors": errors, "warnings": warnings,
        "phase_boundary": {"validated_artifact": "runtime_template.svg", "renderer_invoked": False, "poster_outputs_validated": False},
    }
    report_errors = schema_errors(report, "fragment-runtime-template-validation-report.schema.json")
    if report_errors:
        report["errors"].extend(report_errors); report["valid"] = False
    return report


__all__ = ["REPORT_VERSION", "VALIDATOR_VERSION", "validate_fragment_runtime_template"]
