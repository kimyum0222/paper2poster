"""Independent Full Validator v3 for Fragment-aware populated SVG output."""

from __future__ import annotations

import base64
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path
import re
from typing import Any, Mapping
import xml.etree.ElementTree as ET

from .fragment_hierarchical_renderer import RENDERER_VERSION, RENDER_RULE_HASH
from .fragment_runtime_template_validator import validate_fragment_runtime_template
from .hierarchical_common import canonical_sha256, file_sha256, issue, load_json, png_dimensions, schema_errors


VALIDATOR_VERSION = "3.0.0"
REPORT_VERSION = "3.0.0"
EPSILON = 0.001


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _same(left: Any, right: Any, epsilon: float = EPSILON) -> bool:
    try:
        return abs(float(left) - float(right)) <= epsilon
    except (TypeError, ValueError):
        return left == right


def _error(errors: list[dict[str, Any]], code: str, path: str, message: str, route: str = "phase4a") -> None:
    record = issue(code, path, message)
    record["route"] = route
    errors.append(record)


def _check(checks: dict[str, Any], errors: list[dict[str, Any]], key: str, before: int, details: Mapping[str, Any] | None = None) -> None:
    checks[key] = {
        "status": "passed" if len(errors) == before else "failed",
        "error_count": len(errors) - before,
        "details": dict(details or {}),
    }


def _safe_parse(path: Path, errors: list[dict[str, Any]], *, runtime: bool = False) -> tuple[ET.Element | None, bytes]:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        _error(errors, "SVG_MISSING", str(path), str(exc))
        return None, b""
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        _error(errors, "UNSAFE_XML", path.name, "DOCTYPE/ENTITY is forbidden")
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        _error(errors, "INVALID_XML", path.name, str(exc))
        return None, raw
    forbidden = {"script", "foreignObject", "iframe", "object", "embed", "use"}
    for element in root.iter():
        local = _local(element.tag)
        if local in forbidden:
            _error(errors, "UNSAFE_SVG_ELEMENT", f"{path.name}#{element.get('id', local)}", f"Forbidden element {local}")
        for name, value in element.attrib.items():
            attribute = _local(name).lower()
            if attribute.startswith("on"):
                _error(errors, "UNSAFE_SVG_ATTRIBUTE", f"{path.name}#{element.get('id', local)}", name)
            if attribute in {"href", "src"}:
                if value.startswith(("http:", "https:", "file:")):
                    _error(errors, "EXTERNAL_RESOURCE", f"{path.name}#{element.get('id', local)}", value[:100])
                if value.startswith("data:") and (runtime or not value.startswith("data:image/png;base64,")):
                    _error(errors, "UNSAFE_DATA_URI", f"{path.name}#{element.get('id', local)}", "Only final embedded PNG data is allowed")
    return root, raw


ROOT_RENDER_MARKERS = {
    "data-p2p-populated-poster", "data-p2p-fragment-aware-population",
    "data-p2p-renderer-version", "data-p2p-render-rule-hash",
    "data-p2p-runtime-template-sha256", "data-p2p-flow-layout-sha256",
    "data-p2p-flow-text-layout-sha256", "data-p2p-fragment-assignment-sha256",
    "data-p2p-render-build-id",
}


def _structural_payload(element: ET.Element, *, root: bool = False) -> Any:
    if element.get("data-p2p-rendered") == "true":
        return None
    attributes = {
        key: value for key, value in sorted(element.attrib.items())
        if not (root and key in ROOT_RENDER_MARKERS)
    }
    children = []
    for child in list(element):
        value = _structural_payload(child)
        if value is not None:
            children.append(value)
    return {"tag": _local(element.tag), "attributes": attributes, "text": (element.text or "").strip(), "children": children}


def runtime_skeleton_fingerprint(root: ET.Element) -> str:
    return canonical_sha256(_structural_payload(root, root=True))


def _resolve_inputs(manifest: Mapping[str, Any], base: Path, errors: list[dict[str, Any]]) -> tuple[dict[str, Path], dict[str, dict[str, Any]]]:
    paths: dict[str, Path] = {}
    values: dict[str, dict[str, Any]] = {}
    for index, record in enumerate(manifest.get("direct_inputs", [])):
        role = record.get("role")
        if not role or role in paths:
            _error(errors, "DIRECT_INPUT_ROLE", f"$.direct_inputs[{index}]", f"Missing/duplicate input role {role}")
            continue
        candidate = Path(str(record.get("path", "")))
        candidate = candidate.resolve() if candidate.is_absolute() else (base / candidate).resolve()
        paths[role] = candidate
        if not candidate.is_file():
            _error(errors, "DIRECT_INPUT_MISSING", f"$.direct_inputs[{index}].path", role)
            continue
        if file_sha256(candidate) != record.get("sha256"):
            _error(errors, "DIRECT_INPUT_HASH", f"$.direct_inputs[{index}].sha256", role)
            continue
        if role != "runtime_template":
            try:
                values[role] = load_json(candidate)
            except Exception as exc:
                _error(errors, "DIRECT_INPUT_PARSE", f"$.direct_inputs[{index}].path", str(exc))
    required = {
        "runtime_template", "runtime_template_record", "runtime_template_validation",
        "poster_content", "poster_spec", "poster_assets", "resolved_design_tokens",
        "slot_capacity_policy", "candidate_typography_measurement", "slot_capacity_plan",
        "resolved_fragment_assignment", "fitted_fragment_projection", "typography_measurement",
        "flow_layout", "flow_text_layout", "capacity_feasibility", "template_selection",
        "source_template_manifest", "blue_design_contract",
    }
    if set(paths) != required:
        _error(errors, "DIRECT_INPUT_SET", "$.direct_inputs", "Phase 4A v2 direct-input set differs")
    return paths, values


def _descendants(object_id: str, layout_by_id: Mapping[str, Mapping[str, Any]]) -> set[str]:
    result: set[str] = set()
    changed = True
    while changed:
        changed = False
        for child_id, child in layout_by_id.items():
            if child_id not in result and child.get("parent_id") in ({object_id} | result):
                result.add(child_id)
                changed = True
    return result


def _inside(inner: Mapping[str, Any], outer: Mapping[str, Any], epsilon: float = EPSILON) -> bool:
    return (
        float(inner["x"]) >= float(outer["x"]) - epsilon
        and float(inner["y"]) >= float(outer["y"]) - epsilon
        and float(inner["x"]) + float(inner["width"]) <= float(outer["x"]) + float(outer["width"]) + epsilon
        and float(inner["y"]) + float(inner["height"]) <= float(outer["y"]) + float(outer["height"]) + epsilon
    )


def _report(
    manifest: Mapping[str, Any], errors: list[dict[str, Any]], warnings: list[dict[str, Any]],
    checks: Mapping[str, Any], metrics: Mapping[str, Any],
) -> dict[str, Any]:
    report = {
        "artifact_type": "paper2poster.experimental.svg_flow.fragment_hierarchical_render_report",
        "schema_version": REPORT_VERSION,
        "profile": "svg_flow_hierarchical",
        "document_id": manifest.get("document_id"),
        "validator_version": VALIDATOR_VERSION,
        "status": "passed" if not errors else "failed",
        "valid": not errors,
        "checks": dict(checks),
        "metrics": dict(metrics),
        "errors": errors,
        "warnings": warnings,
        "failure_routing": dict(sorted(Counter(item.get("route", "phase4a") for item in errors).items())),
        "phase_boundary": {
            "phase": "4A-v2", "inputs_mutated": False, "poster_repaired": False,
            "preview_generated": False, "visual_critic_invoked": False,
            "revision_or_refinement_invoked": False, "module5_invoked": False,
            "external_api_or_network_invoked": False,
        },
    }
    schema_issues = schema_errors(report, "fragment-hierarchical-flow-render-report.schema.json")
    if schema_issues:
        report["errors"].extend(schema_issues)
        report["status"] = "failed"
        report["valid"] = False
    return report


def validate_fragment_hierarchical_poster(
    *, poster_svg: Path, manifest: Mapping[str, Any], manifest_base_dir: Path,
) -> dict[str, Any]:
    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    checks: dict[str, Any] = {}
    before = len(errors)
    errors.extend(schema_errors(manifest, "fragment-hierarchical-flow-render-manifest.schema.json"))
    _check(checks, errors, "01_manifest_schema_v3", before)
    before = len(errors)
    if manifest.get("schema_version") != "3.0.0" or manifest.get("identity", {}).get("renderer_version") != RENDERER_VERSION:
        _error(errors, "RENDER_IDENTITY", "$.identity", "Manifest/Renderer version differs")
    if manifest.get("render_rules", {}).get("sha256") != RENDER_RULE_HASH:
        _error(errors, "RENDER_RULE_HASH", "$.render_rules.sha256", "Render rules differ")
    _check(checks, errors, "02_identity_and_render_rules", before)
    before = len(errors)
    paths, values = _resolve_inputs(manifest, manifest_base_dir.resolve(), errors)
    _check(checks, errors, "03_direct_input_hash_chain", before, {"count": len(paths)})
    poster_root, poster_raw = _safe_parse(poster_svg, errors)
    runtime_root = None
    if paths.get("runtime_template", Path(".")).is_file():
        runtime_root, _ = _safe_parse(paths["runtime_template"], errors, runtime=True)
    before = len(errors)
    if poster_svg.is_file() and file_sha256(poster_svg) != manifest.get("output", {}).get("poster_svg_sha256"):
        _error(errors, "POSTER_HASH", "$.output.poster_svg_sha256", "Final SVG hash differs")
    _check(checks, errors, "04_svg_hash_and_xml_safety", before)
    input_hashes = {item.get("role"): item.get("sha256") for item in manifest.get("direct_inputs", [])}
    before = len(errors)
    expected_build = "sha256:" + canonical_sha256({
        "renderer_version": RENDERER_VERSION,
        "render_rule_hash": RENDER_RULE_HASH,
        "direct_input_hashes": input_hashes,
    })
    if manifest.get("identity", {}).get("build_id") != expected_build:
        _error(errors, "BUILD_ID", "$.identity.build_id", "Build ID is not deterministic")
    if manifest.get("geometry_truth", {}).get("sha256") != input_hashes.get("flow_layout") or manifest.get("geometry_truth", {}).get("exclusive") is not True:
        _error(errors, "GEOMETRY_TRUTH", "$.geometry_truth", "Flow Layout v4 is not exclusive geometry truth", "phase2")
    if manifest.get("text_truth", {}).get("sha256") != input_hashes.get("flow_text_layout") or manifest.get("text_truth", {}).get("verbatim") is not True:
        _error(errors, "TEXT_TRUTH", "$.text_truth", "Flow Text Layout v4 is not verbatim", "phase2")
    _check(checks, errors, "05_build_geometry_text_truth", before)
    before = len(errors)
    runtime_record = values.get("runtime_template_record", {})
    if paths.get("runtime_template") and runtime_record:
        runtime_check = validate_fragment_runtime_template(
            runtime_svg=paths["runtime_template"], record=runtime_record,
            record_base_dir=paths["runtime_template"].parent,
        )
        if not runtime_check.get("valid"):
            _error(errors, "RUNTIME_REVALIDATION", "$.runtime_provenance", "Fragment Runtime no longer validates", "phase3")
    if values.get("runtime_template_validation", {}).get("valid") is not True:
        _error(errors, "RUNTIME_GATE", "$.runtime_provenance", "Runtime validation is not passed", "phase3")
    if values.get("capacity_feasibility", {}).get("status") != "passed" or values.get("capacity_feasibility", {}).get("runtime_allowed") is not True:
        _error(errors, "PHASE2_GATE", "$.direct_inputs", "Capacity/Typography Gate is not passed", "phase2")
    _check(checks, errors, "06_upstream_gates", before)
    if poster_root is None or runtime_root is None:
        return _report(manifest, errors, warnings, checks, {"poster_sha256": file_sha256(poster_svg) if poster_svg.is_file() else None})
    elements = list(poster_root.iter())
    ids = [item.get("id") for item in elements if item.get("id")]
    before = len(errors)
    if len(ids) != len(set(ids)):
        _error(errors, "DUPLICATE_SVG_ID", "poster_flow.svg", "SVG IDs are not unique")
    for key, expected in (
        ("data-p2p-populated-poster", "true"),
        ("data-p2p-fragment-aware-population", "true"),
        ("data-p2p-renderer-version", RENDERER_VERSION),
        ("data-p2p-render-rule-hash", RENDER_RULE_HASH),
        ("data-p2p-runtime-template-sha256", input_hashes.get("runtime_template")),
        ("data-p2p-flow-layout-sha256", input_hashes.get("flow_layout")),
        ("data-p2p-flow-text-layout-sha256", input_hashes.get("flow_text_layout")),
        ("data-p2p-fragment-assignment-sha256", input_hashes.get("resolved_fragment_assignment")),
        ("data-p2p-render-build-id", expected_build),
    ):
        if poster_root.get(key) != expected:
            _error(errors, "ROOT_PROVENANCE", f"poster_flow.svg@{key}", "Root provenance differs")
    _check(checks, errors, "07_svg_identity_provenance_and_ids", before, {"elements": len(elements), "ids": len(ids)})
    before = len(errors)
    if runtime_skeleton_fingerprint(poster_root) != runtime_skeleton_fingerprint(runtime_root):
        _error(errors, "RUNTIME_SKELETON_MUTATION", "poster_flow.svg", "Runtime-owned skeleton/style/placeholder metadata changed", "phase3")
    _check(checks, errors, "08_runtime_skeleton_preserved", before)

    layout = values.get("flow_layout", {})
    text_layout = values.get("flow_text_layout", {})
    assignment = values.get("resolved_fragment_assignment", {})
    content = values.get("poster_content", {})
    tokens = values.get("resolved_design_tokens", {})
    contract = values.get("blue_design_contract", {})
    plan = values.get("slot_capacity_plan", {})
    layout_by_id = {item["id"]: item for item in layout.get("objects", [])}
    assignment_by_id = {item["fragment_id"]: item for item in assignment.get("fragments", [])}
    runtime_placeholders = {item["object_id"]: item for item in runtime_record.get("hierarchy", {}).get("placeholder_records", [])}
    final_placeholders = [item for item in elements if item.get("data-p2p-placeholder") == "true"]
    final_by_object: dict[str, list[ET.Element]] = defaultdict(list)
    for element in final_placeholders:
        final_by_object[str(element.get("data-p2p-layout-object-id"))].append(element)
    consumption = manifest.get("hierarchy", {}).get("placeholder_consumption", [])
    consumption_by_object = {item.get("object_id"): item for item in consumption}
    before = len(errors)
    if set(final_by_object) != set(runtime_placeholders) or set(consumption_by_object) != set(runtime_placeholders):
        _error(errors, "PLACEHOLDER_COVERAGE", "$.hierarchy.placeholder_consumption", "Runtime/final/manifest placeholder sets differ", "phase3")
    if len(consumption_by_object) != len(consumption):
        _error(errors, "DUPLICATE_PLACEHOLDER_CONSUMPTION", "$.hierarchy.placeholder_consumption", "A placeholder is consumed more than once")
    element_ids = set(ids)
    for object_id, runtime_entry in runtime_placeholders.items():
        if len(final_by_object.get(object_id, [])) != 1:
            _error(errors, "PLACEHOLDER_CARDINALITY", f"poster_flow.svg#{object_id}", "Placeholder missing/duplicated", "phase3")
        consumed = consumption_by_object.get(object_id)
        if consumed is None or consumed.get("consumption_count") != 1:
            _error(errors, "PLACEHOLDER_NOT_CONSUMED", f"$.hierarchy.placeholder_consumption.{object_id}", "Placeholder not consumed exactly once")
        elif any(rendered_id not in element_ids for rendered_id in consumed.get("rendered_element_ids", [])):
            _error(errors, "RENDERED_ELEMENT_MISSING", f"$.hierarchy.placeholder_consumption.{object_id}", "Manifest names a missing SVG element")
    _check(checks, errors, "09_runtime_placeholder_consumption", before, {"count": len(consumption)})

    before = len(errors)
    fragment_records = {item["fragment_id"]: item for item in manifest.get("hierarchy", {}).get("fragment_records", [])}
    if set(fragment_records) != set(assignment_by_id):
        _error(errors, "FRAGMENT_COVERAGE", "$.hierarchy.fragment_records", "Fragment sets differ", "phase2")
    for fragment_id, source in assignment_by_id.items():
        rendered = fragment_records.get(fragment_id, {})
        for key in (
            "parent_macro_section_id", "placement_role", "destination_placement_role",
            "target_slot_id", "target_slot_capacity_role", "route_id", "subsection_ids",
            "route_contract_sha256", "placement_role_derivation_source",
            "primitive_ids", "visual_source_ids", "flow_order",
        ):
            if rendered.get(key) != source.get(key):
                _error(errors, "FRAGMENT_LINEAGE", f"$.hierarchy.fragment_records.{fragment_id}.{key}", "Fragment lineage changed", "phase2")
    _check(checks, errors, "10_fragment_assignment_verbatim", before)
    before = len(errors)
    runtime_fragment_records = {item["fragment_id"]: item for item in runtime_record.get("hierarchy", {}).get("fragment_records", [])}
    if fragment_records != runtime_fragment_records:
        _error(errors, "RUNTIME_FRAGMENT_RECORD_MISMATCH", "$.hierarchy.fragment_records", "Manifest Fragment records differ from Runtime v3", "phase3")
    expected_roles = Counter(item["placement_role"] for item in assignment_by_id.values())
    if manifest.get("hierarchy", {}).get("placement_role_distribution") != dict(sorted(expected_roles.items())):
        _error(errors, "PLACEMENT_ROLE_DISTRIBUTION", "$.hierarchy", "Placement-role distribution differs")
    _check(checks, errors, "11_fragment_roles_and_capacity_roles", before, {"roles": dict(expected_roles)})
    before = len(errors)
    container_by_fragment = {
        item["fragment_id"]: item for item in layout.get("objects", [])
        if item["object_type"] in {"MacroSection", "MacroSectionFragment"} and item.get("fragment_id")
    }
    macro_headers = [item for item in layout.get("objects", []) if item["object_type"] == "MacroHeader" and item.get("visibility") == "visible"]
    header_count_by_macro: Counter[str] = Counter()
    for fragment_id, fragment in assignment_by_id.items():
        container = container_by_fragment.get(fragment_id)
        if container is None:
            _error(errors, "FRAGMENT_CONTAINER", f"flow_layout.json#{fragment_id}", "Fragment container missing", "phase2")
            continue
        descendants = _descendants(container["id"], layout_by_id)
        headers = [item for item in macro_headers if item["id"] in descendants]
        if fragment["route_id"] is None:
            header_count_by_macro[fragment["parent_macro_section_id"]] += len(headers)
            if len(headers) != 1 or container["object_type"] != "MacroSection":
                _error(errors, "HOME_MACRO_HEADER", f"flow_layout.json#{container['id']}", "Home Fragment must own one Macro Header", "phase2")
        elif headers or container["object_type"] != "MacroSectionFragment":
            _error(errors, "SUPPORT_MACRO_HEADER", f"flow_layout.json#{container['id']}", "Support Fragment may not own a Macro Header", "phase2")
    macro_ids = {item["section_id"] for item in content.get("macro_sections", [])}
    if set(header_count_by_macro) != macro_ids or any(value != 1 for value in header_count_by_macro.values()):
        _error(errors, "MACRO_HEADER_UNIQUENESS", "flow_layout.json", "Each Logical Macro must have exactly one Header")
    _check(checks, errors, "12_macro_header_unique_home_only", before, {"count": len(macro_headers)})
    before = len(errors)
    expected_subsections = [sub["subsection_id"] for macro in content.get("macro_sections", []) for sub in macro["subsections"]]
    expected_primitives = [primitive["primitive_id"] for macro in content.get("macro_sections", []) for sub in macro["subsections"] for primitive in sub["primitives"]]
    assigned_subsections = [item for fragment in assignment_by_id.values() for item in fragment["subsection_ids"]]
    assigned_primitives = [item for fragment in assignment_by_id.values() for item in fragment["primitive_ids"]]
    if Counter(expected_subsections) != Counter(assigned_subsections) or any(value != 1 for value in Counter(assigned_subsections).values()):
        _error(errors, "SUBSECTION_COVERAGE", "resolved_fragment_assignment.json", "Subsection coverage/cardinality differs", "phase2")
    if Counter(expected_primitives) != Counter(assigned_primitives) or any(value != 1 for value in Counter(assigned_primitives).values()):
        _error(errors, "PRIMITIVE_COVERAGE", "resolved_fragment_assignment.json", "Primitive coverage/cardinality differs", "phase2")
    _check(checks, errors, "13_subsection_primitive_once", before, {"subsections": len(expected_subsections), "primitives": len(expected_primitives)})
    before = len(errors)
    for fragment in assignment_by_id.values():
        if fragment["placement_role"] != "hero":
            continue
        container = container_by_fragment.get(fragment["fragment_id"])
        descendants = _descendants(container["id"], layout_by_id) if container else set()
        visual_ids = [item["source_id"] for item in layout.get("objects", []) if item["object_type"] == "Visual" and item["id"] in descendants]
        bundle_ids = [item["source_id"] for item in layout.get("objects", []) if item["object_type"] == "FigureBundle" and item["id"] in descendants]
        if fragment["route_id"] is not None or Counter(visual_ids) != Counter(fragment["visual_source_ids"]):
            _error(errors, "HERO_ANCHOR", "resolved_fragment_assignment.json", "Hero membership/anchor moved", "phase2")
        if not all(source_id in fragment["visual_source_ids"] for source_id in bundle_ids):
            _error(errors, "HERO_BUNDLE_SPLIT", "flow_layout.json", "Hero Figure Bundle was split", "phase2")
    _check(checks, errors, "14_hero_bundle_complete", before)

    rendered_groups = [item for item in elements if item.get("data-p2p-render-kind") == "text"]
    groups_by_block = {item.get("data-p2p-text-block-id"): item for item in rendered_groups}
    text_blocks = {item["id"]: item for item in text_layout.get("text_blocks", [])}
    before = len(errors)
    if set(groups_by_block) != set(text_blocks) or len(groups_by_block) != len(rendered_groups):
        _error(errors, "TEXT_BLOCK_COVERAGE", "poster_flow.svg", "Text blocks missing/duplicated")
    manifest_text = {item["text_block_id"]: item for item in manifest.get("rendered_text", [])}
    if set(manifest_text) != set(text_blocks):
        _error(errors, "TEXT_MANIFEST_COVERAGE", "$.rendered_text", "Manifest Text coverage differs")
    for block_id, block in text_blocks.items():
        group = groups_by_block.get(block_id)
        record = manifest_text.get(block_id)
        if group is None or record is None:
            continue
        lines = [item for item in group if _local(item.tag) == "text"]
        if [item.text or "" for item in lines] != block["lines"] or record.get("text") != block["text"] or record.get("lines") != block["lines"]:
            _error(errors, "VISIBLE_TEXT_MISMATCH", f"poster_flow.svg#{group.get('id')}", "Visible text differs from Flow Text Layout", "content")
        if record.get("visible_text_sha256") != canonical_sha256(block["text"]):
            _error(errors, "VISIBLE_TEXT_HASH", f"$.rendered_text.{block_id}", "Visible text hash differs", "content")
    _check(checks, errors, "15_visible_text_exact_and_complete", before, {"blocks": len(text_blocks)})
    before = len(errors)
    internal = set()
    for fragment in assignment_by_id.values():
        internal.update(filter(None, (
            fragment["fragment_id"], fragment["target_slot_id"], fragment.get("route_id"),
            fragment["placement_role"], fragment["target_slot_capacity_role"],
        )))
    visible_lines = [(item.text or "").strip() for item in elements if _local(item.tag) == "text"]
    if any(line in internal for line in visible_lines):
        _error(errors, "INTERNAL_FIELD_VISIBLE", "poster_flow.svg", "Slot/Route/Fragment/role became visible text", "content")
    macro_text_count = Counter(item.get("data-p2p-macro-section-id") for item in rendered_groups if item.get("data-p2p-text-role") == "macro_section_title")
    if set(macro_text_count) != macro_ids or any(value != 1 for value in macro_text_count.values()):
        _error(errors, "VISIBLE_MACRO_HEADER", "poster_flow.svg", "Logical Macro title rendered other than once")
    _check(checks, errors, "16_internal_fields_hidden_and_titles_unique", before)
    before = len(errors)
    role_counts = Counter(block["text_role"] for block in text_blocks.values())
    primitive_types = Counter(primitive["primitive_type"] for macro in content.get("macro_sections", []) for sub in macro["subsections"] for primitive in sub["primitives"])
    if role_counts["caption"] != primitive_types["figure_caption"] or role_counts["annotation"] < primitive_types["figure_annotation"]:
        _error(errors, "CAPTION_ANNOTATION_SEPARATION", "flow_text_layout.json", "Caption/Annotation coverage differs", "content")
    if role_counts["evidence_interpretation"] < primitive_types["evidence_interpretation"]:
        _error(errors, "INTERPRETATION_SEPARATION", "flow_text_layout.json", "Evidence Interpretation is missing or merged", "content")
    _check(checks, errors, "17_caption_annotation_interpretation_separate", before)
    before = len(errors)
    color_roles = {key: value.lower() for key, value in tokens.get("color_roles", {}).items()}
    for block_id, block in text_blocks.items():
        group = groups_by_block.get(block_id)
        if group is None:
            continue
        typography = block["typography"]
        pairs = (
            ("data-p2p-font-size-pt", typography["font_size_pt"]),
            ("data-p2p-font-weight", typography["font_weight"]),
            ("data-p2p-color-role", typography["color_role"]),
            ("data-p2p-resolved-fill", typography["fill"]),
            ("data-p2p-alignment", block["alignment"]),
            ("data-p2p-text-anchor", block["text_anchor"]),
            ("data-p2p-anchor-x", block["anchor_x"]),
        )
        for attribute, expected in pairs:
            if not _same(group.get(attribute), expected):
                _error(errors, "TYPOGRAPHY_MISMATCH", f"poster_flow.svg#{group.get('id')}@{attribute}", "Typography/alignment differs", "phase2")
        if color_roles.get(typography["color_role"]) != str(typography["fill"]).lower():
            _error(errors, "COLOR_ROLE_MISMATCH", f"flow_text_layout.json#{block_id}", "Color role/fill is unresolved", "phase2")
        if float(typography["font_size_pt"]) < float(typography["minimum_font_size_pt"]):
            _error(errors, "MINIMUM_FONT", f"flow_text_layout.json#{block_id}", "Font is below its minimum", "phase2")
        if block.get("overflow"):
            _error(errors, "TEXT_OVERFLOW", f"flow_text_layout.json#{block_id}", "Text block overflows", "phase2")
    _check(checks, errors, "18_typography_color_alignment_minimum", before)
    before = len(errors)
    for block_id, block in text_blocks.items():
        group = groups_by_block.get(block_id)
        if group is None:
            continue
        line_elements = [item for item in group if _local(item.tag) == "text"]
        for element, line_box in zip(line_elements, block["line_boxes"]):
            if not _same(element.get("x"), line_box["anchor_x"]) or not _same(element.get("y"), line_box["baseline_y"]) or element.get("text-anchor") != line_box["text_anchor"]:
                _error(errors, "LINE_BOX_BASELINE", f"poster_flow.svg#{element.get('id')}", "Line x/baseline/anchor differs", "phase2")
    _check(checks, errors, "19_line_boxes_and_baselines_verbatim", before)
    before = len(errors)
    for object_id, runtime_entry in runtime_placeholders.items():
        layout_obj = layout_by_id.get(object_id)
        if layout_obj and runtime_entry.get("bbox") != layout_obj.get("bbox"):
            _error(errors, "PLACEHOLDER_LAYOUT_BBOX", f"runtime_template_record.json#{object_id}", "Runtime bbox differs from Flow Layout", "phase3")
    for group in rendered_groups:
        layout_obj = layout_by_id.get(group.get("data-p2p-layout-object-id"))
        if layout_obj:
            for key in ("x", "y", "width", "height"):
                if not _same(group.get(f"data-p2p-{key}"), layout_obj["bbox"][key]):
                    _error(errors, "RENDERED_TEXT_BBOX", f"poster_flow.svg#{group.get('id')}", f"{key} differs", "phase2")
    _check(checks, errors, "20_flow_layout_bbox_verbatim", before)
    before = len(errors)
    comparison_contract = contract.get("hierarchical_geometry", {}).get("primitive_insets", {})
    cell_contract = comparison_contract.get("comparison_cell", {})
    outer_contract = comparison_contract.get("by_primitive", {}).get("comparison", {})
    by_parent: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for obj in layout.get("objects", []):
        if obj["object_type"] == "ComparisonItem":
            by_parent[obj["parent_id"]].append(obj)
            if obj.get("content_insets") != cell_contract:
                _error(errors, "COMPARISON_CELL_INSET", f"flow_layout.json#{obj['id']}", "Comparison Cell inset differs", "phase2")
    for primitive_id, cells in by_parent.items():
        cells.sort(key=lambda item: item["flow_order"])
        if len(cells) != 2:
            _error(errors, "COMPARISON_CELL_COUNT", f"flow_layout.json#{primitive_id}", "Comparison must have two Cells", "phase2")
            continue
        left, right = cells
        gap = float(right["bbox"]["x"]) - float(left["bbox"]["x"]) - float(left["bbox"]["width"])
        if not _same(left["bbox"]["width"], right["bbox"]["width"]) or not _same(left["bbox"]["height"], right["bbox"]["height"]) or not _same(gap, outer_contract.get("column_gap")):
            _error(errors, "COMPARISON_SYMMETRY", f"flow_layout.json#{primitive_id}", "Comparison width/height/gap is not symmetric", "phase2")
        text_children = [obj for obj in layout.get("objects", []) if obj.get("parent_id") in {left["id"], right["id"]} and obj["object_type"] == "TextRegion"]
        left_text = sorted((obj for obj in text_children if obj["parent_id"] == left["id"]), key=lambda item: item["flow_order"])
        right_text = sorted((obj for obj in text_children if obj["parent_id"] == right["id"]), key=lambda item: item["flow_order"])
        if len(left_text) != len(right_text) or any(not _same(a["bbox"]["y"], b["bbox"]["y"]) for a, b in zip(left_text, right_text)):
            _error(errors, "COMPARISON_TEXT_START", f"flow_layout.json#{primitive_id}", "Comparison label/body y starts differ", "phase2")
    _check(checks, errors, "21_comparison_symmetric_insets", before, {"cells": sum(len(value) for value in by_parent.values())})
    before = len(errors)
    primitive_contract = contract.get("hierarchical_geometry", {}).get("primitive_insets", {})
    primitive_by_id = {
        primitive["primitive_id"]: primitive for macro in content.get("macro_sections", [])
        for sub in macro["subsections"] for primitive in sub["primitives"]
    }
    for obj in layout.get("objects", []):
        if obj["object_type"] not in {"Primitive", "ExampleBox", "Annotation", "Caption"} or "content_insets" not in obj:
            continue
        primitive_id = obj["id"] if obj["object_type"] == "Primitive" else obj.get("parent_id")
        primitive = primitive_by_id.get(primitive_id)
        if primitive:
            expected = primitive_contract.get("by_primitive", {}).get(primitive["primitive_type"], primitive_contract.get("default"))
            if obj["object_type"] == "Primitive" and obj.get("content_insets") != expected:
                _error(errors, "PRIMITIVE_INSET", f"flow_layout.json#{obj['id']}", "Primitive directional inset differs", "phase2")
    _check(checks, errors, "22_primitive_inset_contract", before)
    before = len(errors)
    rendered_shapes = [item for item in elements if item.get("data-p2p-rendered") == "true" and _local(item.tag) in {"rect", "path", "line", "polygon", "polyline"}]
    if rendered_shapes:
        _error(errors, "RENDERER_SURFACE_OR_STROKE", "poster_flow.svg", "Renderer introduced a structural surface/stroke")
    bullet_markers = [item for item in elements if item.get("data-p2p-render-kind") == "bullet-marker"]
    for marker in bullet_markers:
        text_region = layout_by_id.get(marker.get("data-p2p-layout-object-id"))
        primitive = layout_by_id.get(text_region.get("parent_id")) if text_region else None
        if primitive:
            circle_bbox = {
                "x": float(marker.get("cx")) - float(marker.get("r")),
                "y": float(marker.get("cy")) - float(marker.get("r")),
                "width": 2 * float(marker.get("r")),
                "height": 2 * float(marker.get("r")),
            }
            if not _inside(circle_bbox, primitive["bbox"]):
                _error(errors, "PAINTED_BOUND_OVERFLOW", f"poster_flow.svg#{marker.get('id')}", "Bullet painted bounds exceed Primitive", "phase2")
    _check(checks, errors, "23_renderer_painted_bounds_and_no_new_cards", before, {"bullet_markers": len(bullet_markers)})
    before = len(errors)
    source_palette = set(runtime_record.get("source_invariants", {}).get("palette_allowlist", []))
    approved_palette = source_palette | set(color_roles.values())
    for element in elements:
        if element.get("data-p2p-rendered") != "true":
            continue
        for attribute in ("fill", "stroke"):
            value = element.get(attribute)
            if value and value.startswith("#") and value.lower() not in approved_palette:
                _error(errors, "UNKNOWN_RENDER_COLOR", f"poster_flow.svg#{element.get('id')}@{attribute}", value, "phase2")
    _check(checks, errors, "24_design_token_palette", before)

    images = [item for item in elements if _local(item.tag) == "image"]
    asset_manifest = {item["source_id"]: item for item in manifest.get("embedded_assets", [])}
    image_by_source: dict[str, list[ET.Element]] = defaultdict(list)
    for image in images:
        image_by_source[str(image.get("data-p2p-visual-source-id"))].append(image)
    selected = {item["source_id"]: item for item in values.get("poster_assets", {}).get("assets", [])}
    before = len(errors)
    if set(image_by_source) != set(selected) or set(asset_manifest) != set(selected):
        _error(errors, "ASSET_COVERAGE", "poster_flow.svg", "Selected/final/manifest Visual sets differ", "phase2")
    for source_id, entry in selected.items():
        matches = image_by_source.get(source_id, [])
        record = asset_manifest.get(source_id)
        if len(matches) != 1 or record is None:
            continue
        image = matches[0]
        uri = image.get("href", "")
        try:
            payload = base64.b64decode(uri.split(",", 1)[1], validate=True)
        except Exception:
            _error(errors, "ASSET_DATA_URI", f"poster_flow.svg#{image.get('id')}", "PNG data URI is invalid", "phase4a")
            continue
        import hashlib
        payload_hash = hashlib.sha256(payload).hexdigest()
        if payload_hash != entry["asset_sha256"] or payload_hash != record.get("payload_sha256"):
            _error(errors, "ASSET_PAYLOAD_HASH", f"poster_flow.svg#{image.get('id')}", "Embedded payload hash differs", "phase4a")
        candidate = (paths["poster_assets"].parent / entry["asset_path"]).resolve()
        if not candidate.is_file() or file_sha256(candidate) != entry["asset_sha256"]:
            _error(errors, "ASSET_FILE_HASH", f"poster_assets.flow.json#{source_id}", "Registry/file hash differs", "phase2")
        else:
            width, height = png_dimensions(candidate)
            if (width, height) != (record.get("pixel_width"), record.get("pixel_height")):
                _error(errors, "ASSET_DIMENSIONS", f"$.embedded_assets.{source_id}", "Asset dimensions differ")
        visual = layout_by_id.get(record.get("layout_object_id"), {})
        for key in ("x", "y", "width", "height"):
            if not _same(image.get(key), visual.get("bbox", {}).get(key)):
                _error(errors, "VISUAL_BBOX", f"poster_flow.svg#{image.get('id')}", f"Visual {key} differs", "phase2")
        if float(visual.get("bbox", {}).get("height", 0)) + EPSILON < float(visual.get("minimum_readable_height", 0)):
            _error(errors, "VISUAL_READABILITY", f"flow_layout.json#{visual.get('id')}", "Visual is below readable height", "phase2")
    _check(checks, errors, "25_assets_embedded_verified_once", before, {"images": len(images)})
    before = len(errors)
    manifest_warnings = manifest.get("warnings", [])
    plan_warnings = plan.get("warnings", [])
    non_crop = [item for item in manifest_warnings if item.get("code") != "FIGURE_SOURCE_CAPTION_CROP"]
    if non_crop != plan_warnings or manifest.get("capacity", {}).get("warnings") != manifest_warnings:
        _error(errors, "CAPACITY_WARNING_TRANSMISSION", "$.warnings", "Capacity warnings changed or were dropped", "phase2")
    required_warning_codes = {"SLOT_SOFT_MAX_EXCEEDED", "SLOT_GROWTH_ALLOCATED", "SUPPORT_FRAGMENT_ALLOCATED", "FLOW_GROUP_NEAR_CAPACITY"}
    if not required_warning_codes <= {item.get("code") for item in plan_warnings}:
        _error(errors, "CAPACITY_WARNING_TYPES", "slot_capacity_plan.json", "Required Capacity warning type is absent", "phase2")
    warnings.extend(deepcopy(manifest_warnings))
    _check(checks, errors, "26_capacity_and_crop_warnings_verbatim", before, {"warnings": len(manifest_warnings)})
    before = len(errors)
    for flow_group in plan.get("flow_groups", []):
        if float(flow_group["remaining_height"]) < -EPSILON or float(flow_group["safety_reserve"]) <= 0:
            _error(errors, "FLOW_GROUP_RESERVE", f"slot_capacity_plan.json#{flow_group['flow_group_id']}", "Safety reserve/remaining height is invalid", "phase2")
    _check(checks, errors, "27_flow_group_safety_reserve", before)
    before = len(errors)
    phase = manifest.get("phase_boundary", {})
    forbidden = (
        "preview_generated", "side_by_side_generated", "visual_critic_invoked",
        "revision_or_refinement_invoked", "module5_invoked", "external_api_or_network_invoked",
    )
    if any(phase.get(key) is not False for key in forbidden):
        _error(errors, "PHASE_BOUNDARY", "$.phase_boundary", "Phase 4A v2 crossed a forbidden boundary")
    if any(_local(item.tag) == "image" and not item.get("href", "").startswith("data:image/png;base64,") for item in elements):
        _error(errors, "EXTERNAL_IMAGE", "poster_flow.svg", "A final image is not an embedded PNG")
    _check(checks, errors, "28_phase_boundary_and_self_containment", before)
    before = len(errors)
    output_metrics = {
        "svg_element_count": len(elements),
        "svg_element_id_count": len(ids),
        "svg_group_count": sum(_local(item.tag) == "g" for item in elements),
        "svg_text_element_count": sum(_local(item.tag) == "text" for item in elements),
        "svg_image_element_count": len(images),
        "runtime_placeholder_count": len(final_placeholders),
        "populated_placeholder_count": sum(item.get("consumption_mode") == "populated" for item in consumption),
        "structural_placeholder_count": sum(item.get("consumption_mode") == "structural" for item in consumption),
        "text_block_count": len(text_blocks),
        "text_line_count": sum(len(item["lines"]) for item in text_blocks.values()),
        "embedded_image_count": len(images),
        "bullet_marker_count": len(bullet_markers),
        "renderer_added_surface_count": 0,
        "renderer_added_stroke_count": 0,
    }
    for key, expected in output_metrics.items():
        if manifest.get("output", {}).get(key) != expected:
            _error(errors, "OUTPUT_METRIC", f"$.output.{key}", f"Expected {expected}")
    _check(checks, errors, "29_output_metrics", before, output_metrics)
    before = len(errors)
    expected_counts = {
        "logical_macro_sections": runtime_record.get("hierarchy", {}).get("logical_macro_count"),
        "home_fragments": runtime_record.get("hierarchy", {}).get("home_fragment_count"),
        "support_fragments": runtime_record.get("hierarchy", {}).get("support_fragment_count"),
        "macro_headers": runtime_record.get("hierarchy", {}).get("macro_header_count"),
        "subsections": runtime_record.get("hierarchy", {}).get("subsection_count"),
        "primitives": runtime_record.get("hierarchy", {}).get("primitive_count"),
        "text_blocks": len(text_blocks),
        "visuals": runtime_record.get("hierarchy", {}).get("visual_count"),
        "captions": runtime_record.get("hierarchy", {}).get("caption_count"),
        "annotations": runtime_record.get("hierarchy", {}).get("annotation_count"),
        "comparison_cells": sum(item["object_type"] == "ComparisonItem" for item in runtime_placeholders.values()),
        "example_boxes": sum(item["object_type"] == "ExampleBox" for item in runtime_placeholders.values()),
    }
    if manifest.get("hierarchy", {}).get("counts") != expected_counts:
        _error(errors, "HIERARCHY_COUNT", "$.hierarchy.counts", "Hierarchy counts differ from Runtime Record")
    _check(checks, errors, "30_hierarchy_counts_from_runtime", before, expected_counts)
    metrics = {
        "poster_sha256": file_sha256(poster_svg),
        "element_count": len(elements),
        "element_id_count": len(ids),
        "runtime_placeholder_count": len(final_placeholders),
        "text_block_count": len(text_blocks),
        "text_line_count": sum(len(item["lines"]) for item in text_blocks.values()),
        "visual_count": len(images),
        "bullet_marker_count": len(bullet_markers),
        "runtime_skeleton_sha256": runtime_skeleton_fingerprint(poster_root),
        "runtime_source_skeleton_sha256": runtime_skeleton_fingerprint(runtime_root),
    }
    return _report(manifest, errors, warnings, checks, metrics)


__all__ = [
    "REPORT_VERSION", "VALIDATOR_VERSION", "runtime_skeleton_fingerprint",
    "validate_fragment_hierarchical_poster",
]
