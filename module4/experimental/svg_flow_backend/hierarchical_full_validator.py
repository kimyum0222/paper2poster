"""Independent Full SVG Validator v2 for hierarchical Phase 4A output."""

from __future__ import annotations

import base64
from collections import Counter
from copy import deepcopy
from pathlib import Path
import re
from typing import Any, Mapping
import xml.etree.ElementTree as ET

from .hierarchical_common import canonical_sha256, file_sha256, issue, load_json, png_dimensions, schema_errors
from .runtime_template_validator import validate_runtime_template


SVG_NS = "http://www.w3.org/2000/svg"
VALIDATOR_VERSION = "2.0.0"
REPORT_VERSION = "2.0.0"
EXPECTED_RENDERER_VERSION = "1.0.0"
EXPECTED_RULES = {
    "version": "2.0.0",
    "runtime": "copy the passed Phase 3 runtime SVG and append content only inside its existing placeholders",
    "geometry": "copy every bbox, line x, and baseline verbatim from Flow Layout v2 and Flow Text Layout v2",
    "text": "render only approved immutable Text Layout lines; do not wrap, align, resize, or rewrite",
    "assets": "embed only registry-selected hash-verified PNG bytes into the matching Visual bbox",
    "surfaces": "do not add cards, borders, macro bars, subsection rules, or other structural surfaces",
    "markers": "add one brand_blue circle marker for each bullet TextRegion inside its parent Primitive bbox",
    "palette": "consume resolved Design Contract color roles; never infer a visible text color",
    "fonts": "consume requested/resolved/fallback font metadata and the resolved CSS family list verbatim",
}
EXPECTED_RULE_HASH = canonical_sha256(EXPECTED_RULES)
LEGACY_RULES = {
    "version": "1.0.0",
    "runtime": "copy the passed Phase 3 runtime SVG and append content only inside its existing placeholders",
    "geometry": "copy every bbox, line x, and baseline verbatim from Flow Layout v2 and Flow Text Layout v2",
    "text": "render only approved immutable Text Layout lines; do not wrap, align, resize, or rewrite",
    "assets": "embed only registry-selected hash-verified PNG bytes into the matching Visual bbox",
    "surfaces": "do not add cards, borders, macro bars, subsection rules, or other structural surfaces",
    "markers": "add one blue circle marker for each bullet TextRegion inside its parent Primitive bbox",
    "palette": "use only the source/runtime blue-v2 palette",
}
LEGACY_RULE_HASH = canonical_sha256(LEGACY_RULES)
PT_TO_MM = 25.4 / 72.0
EPSILON = 0.001
PALETTE = {"#244f88", "#eef3f9", "#ffffff", "#1f2933", "#364152"}


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _same(left: Any, right: Any, epsilon: float = EPSILON) -> bool:
    try: return abs(float(left) - float(right)) <= epsilon
    except (TypeError, ValueError): return False


def _error(errors: list[dict[str, Any]], code: str, path: str, message: str, *, route: str = "phase4a") -> None:
    value = issue(code, path, message); value["route"] = route; errors.append(value)


def _check(checks: dict[str, Any], errors: list[dict[str, Any]], name: str, before: int, details: Mapping[str, Any] | None = None) -> None:
    checks[name] = {"status": "passed" if len(errors) == before else "failed", "error_count": len(errors) - before, "details": dict(details or {})}


def _safe_parse(path: Path, errors: list[dict[str, Any]], *, runtime: bool = False) -> tuple[ET.Element | None, bytes]:
    try: raw = path.read_bytes()
    except OSError as exc:
        _error(errors, "SVG_MISSING", str(path), str(exc)); return None, b""
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        _error(errors, "UNSAFE_XML_DECLARATION", str(path), "DOCTYPE and ENTITY are forbidden")
    try: root = ET.fromstring(raw)
    except ET.ParseError as exc:
        _error(errors, "INVALID_XML", str(path), str(exc)); return None, raw
    forbidden = {"script", "foreignObject", "iframe", "object", "embed", "use"}
    for element in root.iter():
        local = _local(element.tag)
        if local in forbidden: _error(errors, "UNSAFE_SVG_ELEMENT", f"{path.name}#{element.get('id', local)}", f"Forbidden element: {local}")
        for name, value in element.attrib.items():
            attr = _local(name).lower()
            if attr.startswith("on"): _error(errors, "UNSAFE_SVG_ATTRIBUTE", f"{path.name}#{element.get('id', local)}", f"Event attribute is forbidden: {name}")
            if attr in {"href", "src"}:
                if value.startswith(("http:", "https:", "file:")):
                    _error(errors, "UNSAFE_SVG_REFERENCE", f"{path.name}#{element.get('id', local)}", "Remote/file references are forbidden")
                if value.startswith("data:") and (runtime or not value.startswith("data:image/png;base64,")):
                    _error(errors, "UNSAFE_SVG_REFERENCE", f"{path.name}#{element.get('id', local)}", "Only embedded PNG data URIs are allowed in the final poster")
    return root, raw


def _structural_payload(element: ET.Element, *, root: bool = False) -> Any:
    if element.get("data-p2p-rendered") == "true": return None
    ignored_root = {
        "data-p2p-populated-poster", "data-p2p-renderer-version", "data-p2p-render-rule-hash",
        "data-p2p-runtime-template-sha256", "data-p2p-flow-layout-sha256",
        "data-p2p-flow-text-layout-sha256", "data-p2p-render-build-id",
    }
    attrs = {key: value for key, value in sorted(element.attrib.items()) if not (root and key in ignored_root)}
    children = []
    for child in list(element):
        payload = _structural_payload(child)
        if payload is not None: children.append(payload)
    return {"tag": _local(element.tag), "attributes": attrs, "text": (element.text or "").strip(), "children": children}


def runtime_skeleton_fingerprint(root: ET.Element) -> str:
    return canonical_sha256(_structural_payload(root, root=True))


def _indexes(fitted: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    macros = {}; subs = {}; primitives = {}
    for projection in fitted["slot_projections"]:
        macro = projection["macro_section"]; macros[macro["section_id"]] = macro
        for sub in macro["subsections"]:
            subs[sub["subsection_id"]] = sub
            for primitive in sub["primitives"]: primitives[primitive["primitive_id"]] = primitive
    return {"macros": macros, "subsections": subs, "primitives": primitives}


def _grounding(value: Mapping[str, Any]) -> dict[str, Any]:
    source = value.get("grounding", value)
    return {key: list(source.get(key, [])) for key in ("source_ids", "claim_ids", "evidence_ids", "contribution_ids", "semantic_field_lineage")}


def _atoms(primitive: Mapping[str, Any]) -> list[dict[str, Any]]:
    primitive_id = primitive["primitive_id"]; kind = primitive["primitive_type"]; payload = primitive["payload"]
    default = _grounding(primitive); result = []
    def add(atom_id, atom_kind, text, ground=None): result.append({"atom_id": atom_id, "atom_kind": atom_kind, "text": text, "grounding": _grounding(ground) if ground else default})
    if kind in {"short_lede", "takeaway"}: add(f"{primitive_id}:text", kind, payload["text"])
    elif kind == "bullet_list":
        for item in payload["items"]: add(item["item_id"], "bullet_item", item["text"], item)
    elif kind == "numbered_steps":
        for step in payload["steps"]: add(step["step_id"], "numbered_step", f"{step['order']}. {step['title']} — {step['description']}", step)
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
    elif kind == "figure_caption": add(f"{primitive_id}:caption", "caption", payload["text"])
    elif kind == "figure_annotation":
        for index, annotation in enumerate(payload["annotations"], 1): add(f"{primitive_id}:annotation:{index}", "annotation", f"{annotation['target_label']}: {annotation['text']}", annotation)
    elif kind == "evidence_interpretation":
        add(f"{primitive_id}:statement", "evidence_interpretation", payload["statement"])
        for index, condition in enumerate(payload["conditions"], 1): add(f"{primitive_id}:condition:{index}", "evidence_condition", condition)
    elif kind == "limitation_callout":
        add(f"{primitive_id}:statement", "limitation_statement", payload["statement"])
        add(f"{primitive_id}:scope", "limitation_scope", payload["scope"])
    elif kind != "figure": raise ValueError(f"Unsupported primitive: {kind}")
    return result


def _resolve_inputs(manifest: Mapping[str, Any], base: Path, errors: list[dict[str, Any]]) -> dict[str, Path]:
    paths = {}; seen = set()
    for index, record in enumerate(manifest.get("direct_inputs", [])):
        role = record.get("artifact_role")
        if not role or role in seen:
            _error(errors, "DIRECT_INPUT_CARDINALITY", f"$.direct_inputs[{index}]", f"Duplicate/missing direct-input role: {role}", route="phase4a"); continue
        seen.add(role); candidate = (base / record.get("path", "")).resolve(); paths[role] = candidate
        if not candidate.is_file(): _error(errors, "DIRECT_INPUT_MISSING", f"$.direct_inputs[{index}].path", f"Missing direct input: {role}", route="phase4a")
        elif file_sha256(candidate) != record.get("sha256"): _error(errors, "DIRECT_INPUT_HASH", f"$.direct_inputs[{index}].sha256", f"Direct input hash mismatch: {role}", route="phase4a")
    required = {"runtime_template", "runtime_template_record", "runtime_template_validation", "fitted_content", "resolved_design_tokens", "flow_layout", "flow_text_layout", "slot_assignment", "template_selection", "phase2_feasibility", "poster_content", "poster_assets"}
    for role in sorted(required - seen): _error(errors, "DIRECT_INPUT_MISSING", "$.direct_inputs", f"Required direct input absent: {role}", route="phase4a")
    return paths


def _bbox_inside(inner: Mapping[str, Any], outer: Mapping[str, Any], epsilon: float = EPSILON) -> bool:
    return (
        float(inner["x"]) >= float(outer["x"]) - epsilon and float(inner["y"]) >= float(outer["y"]) - epsilon
        and float(inner["x"]) + float(inner["width"]) <= float(outer["x"]) + float(outer["width"]) + epsilon
        and float(inner["y"]) + float(inner["height"]) <= float(outer["y"]) + float(outer["height"]) + epsilon
    )


def _bboxes_overlap(left: Mapping[str, Any], right: Mapping[str, Any], epsilon: float = EPSILON) -> bool:
    return not (
        float(left["x"]) + float(left["width"]) <= float(right["x"]) + epsilon
        or float(right["x"]) + float(right["width"]) <= float(left["x"]) + epsilon
        or float(left["y"]) + float(left["height"]) <= float(right["y"]) + epsilon
        or float(right["y"]) + float(right["height"]) <= float(left["y"]) + epsilon
    )


def validate_hierarchical_poster(
    *, poster_svg: Path, manifest: Mapping[str, Any], manifest_base_dir: Path,
) -> dict[str, Any]:
    errors: list[dict[str, Any]] = []; warnings: list[dict[str, Any]] = []; checks: dict[str, Any] = {}
    before = len(errors); errors.extend(schema_errors(manifest, "hierarchical-flow-render-manifest.schema.json")); _check(checks, errors, "manifest_schema", before)
    before = len(errors)
    if manifest.get("schema_version") != "2.0.0": _error(errors, "MANIFEST_VERSION", "$.schema_version", "Expected Render Manifest v2")
    if manifest.get("backend", {}).get("renderer_version") != EXPECTED_RENDERER_VERSION: _error(errors, "RENDERER_VERSION", "$.backend.renderer_version", "Unexpected renderer version")
    manifest_rule_hash = manifest.get("build", {}).get("render_rule_hash")
    if manifest_rule_hash not in {EXPECTED_RULE_HASH, LEGACY_RULE_HASH}: _error(errors, "RENDER_RULE_HASH", "$.build.render_rule_hash", "Render rule hash is neither current nor frozen legacy")
    _check(checks, errors, "manifest_identity_and_rule", before)
    before = len(errors); input_paths = _resolve_inputs(manifest, manifest_base_dir.resolve(), errors); _check(checks, errors, "direct_input_hash_chain", before, {"input_count": len(input_paths)})
    before = len(errors)
    input_hashes = {item.get("artifact_role"): item.get("sha256") for item in manifest.get("direct_inputs", [])}
    expected_build = "sha256:" + canonical_sha256({"renderer_version": EXPECTED_RENDERER_VERSION, "render_rule_hash": manifest_rule_hash, "direct_input_hashes": input_hashes})
    if manifest.get("build", {}).get("build_id") != expected_build: _error(errors, "BUILD_ID", "$.build.build_id", "Build ID is not derived from renderer rule and all direct input hashes")
    if manifest.get("geometry_truth", {}).get("sha256") != input_hashes.get("flow_layout") or manifest.get("geometry_truth", {}).get("exclusive_final_geometry_truth") is not True: _error(errors, "GEOMETRY_TRUTH", "$.geometry_truth", "Flow Layout v2 must remain the exclusive final geometry truth")
    if manifest.get("text_truth", {}).get("sha256") != input_hashes.get("flow_text_layout") or manifest.get("text_truth", {}).get("line_boxes_and_baselines_verbatim") is not True: _error(errors, "TEXT_TRUTH", "$.text_truth", "Flow Text Layout v2 must remain verbatim")
    provenance = manifest.get("runtime_provenance", {})
    if provenance.get("runtime_template_sha256") != input_hashes.get("runtime_template") or provenance.get("runtime_template_record_sha256") != input_hashes.get("runtime_template_record") or provenance.get("runtime_validation_sha256") != input_hashes.get("runtime_template_validation"): _error(errors, "RUNTIME_PROVENANCE_HASH", "$.runtime_provenance", "Runtime provenance hashes differ from direct inputs")
    _check(checks, errors, "build_geometry_text_runtime_provenance", before)
    root, raw = _safe_parse(poster_svg.resolve(), errors); runtime_root = None
    if "runtime_template" in input_paths and input_paths["runtime_template"].is_file(): runtime_root, _ = _safe_parse(input_paths["runtime_template"], errors, runtime=True)
    before = len(errors)
    if poster_svg.is_file() and file_sha256(poster_svg) != manifest.get("output", {}).get("poster_svg_sha256"): _error(errors, "POSTER_HASH", "$.output.poster_svg_sha256", "Poster SVG hash differs")
    _check(checks, errors, "poster_hash_and_xml_safety", before)

    values: dict[str, dict[str, Any]] = {}
    for role, path in input_paths.items():
        if role == "runtime_template" or not path.is_file(): continue
        try: values[role] = load_json(path)
        except Exception as exc: _error(errors, "DIRECT_INPUT_PARSE", f"$.direct_inputs.{role}", str(exc), route="phase4a")
    before = len(errors)
    if {"runtime_template_record", "runtime_template"} <= set(input_paths) and "runtime_template_record" in values:
        runtime_validation = validate_runtime_template(runtime_svg=input_paths["runtime_template"], record=values["runtime_template_record"], record_base_dir=input_paths["runtime_template"].parent)
        if not runtime_validation.get("valid"): _error(errors, "RUNTIME_REVALIDATION", "$.runtime_provenance", "Phase 3 runtime no longer independently validates", route="phase3")
    if values.get("runtime_template_validation", {}).get("valid") is not True: _error(errors, "RUNTIME_GATE", "$.runtime_provenance.runtime_validation_passed", "Recorded Phase 3 validation is not passed", route="phase3")
    if values.get("phase2_feasibility", {}).get("status") != "passed": _error(errors, "PHASE2_GATE", "$.direct_inputs.phase2_feasibility", "Phase 2 gate is not passed", route="phase2")
    _check(checks, errors, "upstream_phase_gates", before)

    if root is None or runtime_root is None:
        return _report(manifest, errors, warnings, checks, metrics={"poster_sha256": file_sha256(poster_svg) if poster_svg.is_file() else None})
    elements = list(root.iter()); runtime_elements = list(runtime_root.iter()); ids = [item.get("id") for item in elements if item.get("id")]
    before = len(errors)
    if len(ids) != len(set(ids)): _error(errors, "DUPLICATE_ELEMENT_ID", "poster_flow.svg", "SVG element IDs must be unique")
    if not root.tag.startswith(f"{{{SVG_NS}}}"): _error(errors, "SVG_NAMESPACE", "poster_flow.svg", "SVG namespace differs")
    if root.get("width") != "1189mm" or root.get("height") != "841mm" or root.get("viewBox") != "0 0 1189 841": _error(errors, "CANVAS_VIEWBOX", "poster_flow.svg", "A0 canvas/viewBox differs from the runtime template")
    if root.get("data-p2p-populated-poster") != "true": _error(errors, "POSTER_ROOT", "poster_flow.svg", "Populated-poster marker missing")
    for key, expected in (("data-p2p-renderer-version", EXPECTED_RENDERER_VERSION), ("data-p2p-render-rule-hash", manifest_rule_hash)):
        if root.get(key) != expected: _error(errors, "ROOT_PROVENANCE", f"poster_flow.svg@{key}", "Root provenance marker differs")
    for key, role in (("data-p2p-runtime-template-sha256", "runtime_template"), ("data-p2p-flow-layout-sha256", "flow_layout"), ("data-p2p-flow-text-layout-sha256", "flow_text_layout")):
        if root.get(key) != input_hashes.get(role): _error(errors, "ROOT_PROVENANCE_HASH", f"poster_flow.svg@{key}", f"Root {role} hash marker differs")
    if root.get("data-p2p-render-build-id") != expected_build: _error(errors, "ROOT_BUILD_ID", "poster_flow.svg@data-p2p-render-build-id", "Root build ID differs")
    _check(checks, errors, "svg_identity_and_ids", before, {"element_count": len(elements), "element_id_count": len(ids)})
    before = len(errors)
    if runtime_skeleton_fingerprint(root) != runtime_skeleton_fingerprint(runtime_root): _error(errors, "RUNTIME_SKELETON_MUTATION", "poster_flow.svg", "Runtime-owned structure, geometry, style, or placeholder metadata changed", route="phase4a")
    _check(checks, errors, "runtime_skeleton_preservation", before)

    layout = values.get("flow_layout", {}); text_layout = values.get("flow_text_layout", {}); fitted = values.get("fitted_content", {})
    tokens = values.get("resolved_design_tokens", {}); registry_value = values.get("poster_assets", {})
    before = len(errors)
    expected_contract_rule_hash = EXPECTED_RULE_HASH if tokens.get("design_contract_version") == "2.0.0" else LEGACY_RULE_HASH
    if manifest_rule_hash != expected_contract_rule_hash:
        _error(errors, "RENDER_RULE_CONTRACT_VERSION", "$.build.render_rule_hash", "Render rule version differs from the resolved Design Contract version")
    _check(checks, errors, "render_rule_matches_design_contract", before, {"design_contract_version": tokens.get("design_contract_version"), "render_rule_hash": manifest_rule_hash})
    layout_by_id = {item["id"]: item for item in layout.get("objects", [])}; text_by_id = {item["id"]: item for item in text_layout.get("text_blocks", [])}
    indexes = _indexes(fitted) if fitted else {"macros": {}, "subsections": {}, "primitives": {}}
    placeholder_elements = [item for item in elements if item.get("data-p2p-placeholder") == "true"]
    placeholder_layout_counts = Counter(item.get("data-p2p-layout-object-id") for item in placeholder_elements)
    placeholder_by_layout = {item.get("data-p2p-layout-object-id"): item for item in placeholder_elements}
    runtime_records = values.get("runtime_template_record", {}).get("hierarchy", {}).get("placeholder_records", [])
    consumption = manifest.get("hierarchy", {}).get("placeholder_consumption", [])
    before = len(errors)
    consumption_by_layout = {}
    for entry in consumption:
        object_id = entry.get("layout_object_id")
        if object_id in consumption_by_layout: _error(errors, "PLACEHOLDER_CONSUMPTION_DUPLICATE", "$.hierarchy.placeholder_consumption", f"Duplicate consumption: {object_id}")
        consumption_by_layout[object_id] = entry
        if entry.get("consumption_count") != 1: _error(errors, "PLACEHOLDER_CONSUMPTION_COUNT", f"$.hierarchy.placeholder_consumption.{object_id}", "Each placeholder must be consumed exactly once")
    expected_ids = {item["layout_object_id"] for item in runtime_records}
    if set(consumption_by_layout) != expected_ids or set(placeholder_by_layout) != expected_ids: _error(errors, "PLACEHOLDER_COVERAGE", "$.hierarchy.placeholder_consumption", "Runtime, poster, and manifest placeholder sets differ")
    if any(count != 1 for count in placeholder_layout_counts.values()): _error(errors, "DUPLICATE_PLACEHOLDER", "poster_flow.svg", "Each layout object must have exactly one runtime placeholder")
    runtime_by_layout = {item["layout_object_id"]: item for item in runtime_records}
    for object_id, expected in runtime_by_layout.items():
        entry = consumption_by_layout.get(object_id); group = placeholder_by_layout.get(object_id)
        if entry is None or group is None: continue
        if entry.get("placeholder_element_id") != expected.get("element_id") or entry.get("object_type") != expected.get("object_type") or entry.get("parent_object_id") != expected.get("parent_object_id") or entry.get("bbox") != expected.get("bbox") or entry.get("design_token_id") != expected.get("design_token_id"): _error(errors, "PLACEHOLDER_CONSUMPTION_METADATA", f"$.hierarchy.placeholder_consumption.{object_id}", "Consumption metadata differs from the runtime record")
        for key in ("x", "y", "width", "height"):
            if not _same(group.get(f"data-p2p-{key}"), expected["bbox"][key]): _error(errors, "PLACEHOLDER_GEOMETRY", f"poster_flow.svg#{group.get('id')}", f"Placeholder {key} differs from runtime/Flow Layout")
    _check(checks, errors, "placeholder_coverage_and_single_consumption", before, {"placeholder_count": len(expected_ids)})
    before = len(errors)
    expected_counts = {"macro_sections": len(indexes["macros"]), "subsections": len(indexes["subsections"]), "primitives": len(indexes["primitives"]), "visuals": sum(item.get("object_type") == "Visual" for item in layout.get("objects", [])), "captions": sum(item["primitive_type"] == "figure_caption" for item in indexes["primitives"].values()), "annotations": sum(len(item["payload"]["annotations"]) for item in indexes["primitives"].values() if item["primitive_type"] == "figure_annotation")}
    if manifest.get("hierarchy", {}).get("counts") != expected_counts: _error(errors, "HIERARCHY_COUNTS", "$.hierarchy.counts", "Macro/Subsection/Primitive/Visual/Caption/Annotation counts differ")
    primitive_counts = dict(sorted(Counter(item["primitive_type"] for item in indexes["primitives"].values()).items()))
    if manifest.get("hierarchy", {}).get("primitive_type_counts") != primitive_counts: _error(errors, "PRIMITIVE_COUNTS", "$.hierarchy.primitive_type_counts", "Primitive type counts differ")
    object_counts = Counter(item.get("object_type") for item in runtime_records)
    expected_comparison_items = sum(len(item["payload"]["items"]) for item in indexes["primitives"].values() if item["primitive_type"] == "comparison")
    expected_example_boxes = sum(item["primitive_type"] == "example_box" for item in indexes["primitives"].values())
    if object_counts.get("ComparisonItem", 0) != expected_comparison_items or object_counts.get("ExampleBox", 0) != expected_example_boxes: _error(errors, "HIERARCHY_SPECIAL_OBJECT_COUNTS", "$.hierarchy.placeholder_consumption", "Comparison Item or Example Box objects differ from fitted Primitive payloads")
    expected_table_cells = sum((1 + len(item["payload"]["rows"])) * len(item["payload"]["columns"]) for item in indexes["primitives"].values() if item["primitive_type"] == "compact_table")
    if object_counts.get("TableCell", 0) != expected_table_cells: _error(errors, "HIERARCHY_TABLE_CELL_COUNT", "$.hierarchy.placeholder_consumption", "Table Cell objects differ from structured Compact Table payloads")
    _check(checks, errors, "hierarchy_and_primitive_counts", before, expected_counts)

    rendered = [item for item in elements if item.get("data-p2p-rendered") == "true"]
    rendered_groups = [item for item in rendered if _local(item.tag) == "g"]
    group_by_text = {item.get("data-p2p-text-block-id"): item for item in rendered_groups if item.get("data-p2p-render-kind") == "text"}
    rendered_text_counts = Counter(item.get("data-p2p-text-block-id") for item in rendered_groups if item.get("data-p2p-render-kind") == "text")
    text_manifest = {item.get("text_block_id"): item for item in manifest.get("rendered_text", [])}
    before = len(errors)
    if set(group_by_text) != set(text_by_id) or set(text_manifest) != set(text_by_id): _error(errors, "TEXT_BLOCK_COVERAGE", "$.rendered_text", "Each Text Layout block must render exactly once")
    if any(count != 1 for count in rendered_text_counts.values()): _error(errors, "DUPLICATE_RENDERED_OBJECT", "poster_flow.svg", "Each Text Layout block must render exactly once")
    expected_atom_by_text = {}
    grouped_blocks = {}
    for block in text_layout.get("text_blocks", []):
        if block["parent_id"] in indexes["primitives"]: grouped_blocks.setdefault(block["parent_id"], []).append(block)
    for primitive_id, blocks in grouped_blocks.items():
        atoms = _atoms(indexes["primitives"][primitive_id])
        if len(atoms) != len(blocks): _error(errors, "PRIMITIVE_PAYLOAD_CARDINALITY", f"fitted_content#{primitive_id}", "Primitive atoms and Text Layout blocks differ", route="phase1")
        for block, atom in zip(blocks, atoms): expected_atom_by_text[block["id"]] = atom
    _check(checks, errors, "primitive_payload_cardinality", before)
    before = len(errors)
    for text_id, block in text_by_id.items():
        group = group_by_text.get(text_id); record = text_manifest.get(text_id)
        if group is None or record is None: continue
        atom = expected_atom_by_text.get(text_id)
        if atom:
            if record.get("content_atom_id") != atom["atom_id"] or record.get("content_atom_kind") != atom["atom_kind"] or record.get("grounding") != atom["grounding"]: _error(errors, "TEXT_ATOM_GROUNDING", f"$.rendered_text.{text_id}", "Content atom identity or grounding differs", route="phase1")
            if block["text"] != atom["text"]: _error(errors, "UPSTREAM_TEXT_REWRITE", f"flow_text_layout#{text_id}", "Text Layout differs from fitted content atom", route="phase2")
        if record.get("text") != block["text"] or record.get("lines") != block["lines"] or record.get("line_boxes") != block["line_boxes"] or record.get("bbox") != block["bbox"]: _error(errors, "TEXT_MANIFEST_MISMATCH", f"$.rendered_text.{text_id}", "Manifest text/line geometry differs")
        if record.get("alignment_role") != block.get("alignment_role") or record.get("alignment") != block.get("alignment") or record.get("text_anchor") != block.get("text_anchor") or not _same(record.get("anchor_x"), block.get("anchor_x")): _error(errors, "TEXT_MANIFEST_ALIGNMENT", f"$.rendered_text.{text_id}", "Manifest alignment differs from Flow Text Layout")
        typography = block.get("typography", {})
        contract_v2 = typography.get("design_contract_version") == "2.0.0"
        if contract_v2 and (not typography.get("color_role") or not typography.get("fill")):
            _error(errors, "TEXT_COLOR_CONTRACT_INCOMPLETE", f"flow_text_layout#{text_id}", "Design Contract 2.0 text lacks color_role or resolved fill", route="phase2")
        expected_fill = str(typography.get("fill", "#ffffff" if block.get("text_role") in {"poster_title", "authors", "macro_section_title"} else "#244f88")).lower()
        if str(record.get("fill", "")).lower() != expected_fill: _error(errors, "TEXT_MANIFEST_COLOR", f"$.rendered_text.{text_id}", "Manifest color differs from the Flow Text Layout color role")
        expected_family = typography.get("font_family_css", typography.get("font_family")) if contract_v2 else typography.get("font_family")
        if contract_v2:
            expected_metadata = {
                "design_contract_version": "2.0.0", "color_role": typography.get("color_role"), "font_family_role": typography.get("font_family_role"),
                "requested_font_family": typography.get("requested_font_family"), "font_family_candidates": typography.get("font_family_candidates"),
                "resolved_font_family": typography.get("resolved_font_family"), "font_fallback": typography.get("font_fallback"),
                "font_fallback_state": typography.get("font_fallback_state"), "font_resolution_method": typography.get("font_resolution_method"),
                "font_family_css": typography.get("font_family_css"),
            }
            if any(record.get(key) != value for key, value in expected_metadata.items()):
                _error(errors, "TEXT_MANIFEST_DESIGN_CONTRACT", f"$.rendered_text.{text_id}", "Manifest font/color metadata differs from Flow Text Layout")
            svg_metadata = {
                "data-p2p-color-role": typography.get("color_role"), "data-p2p-resolved-fill": typography.get("fill"),
                "data-p2p-font-family-role": typography.get("font_family_role"),
                "data-p2p-requested-font-family": typography.get("requested_font_family"),
                "data-p2p-resolved-font-family": typography.get("resolved_font_family"),
                "data-p2p-font-fallback-state": typography.get("font_fallback_state"),
            }
            if any(group.get(key) != str(value) for key, value in svg_metadata.items()):
                _error(errors, "SVG_DESIGN_CONTRACT_METADATA", f"poster_flow.svg#{group.get('id')}", "Rendered group font/color metadata differs from Flow Text Layout")
        if record.get("text_sha256") != canonical_sha256(block["text"]): _error(errors, "TEXT_HASH", f"$.rendered_text.{text_id}.text_sha256", "Text hash differs")
        lines = [item for item in list(group) if _local(item.tag) == "text"]
        if len(lines) != len(block["line_boxes"]): _error(errors, "TEXT_LINE_COUNT", f"poster_flow.svg#{group.get('id')}", "Rendered line count differs"); continue
        for line, expected_line, box in zip(lines, block["lines"], block["line_boxes"]):
            if (line.text or "") != expected_line: _error(errors, "TEXT_CONTENT", f"poster_flow.svg#{line.get('id')}", "Rendered line text differs")
            if not _same(line.get("x"), box["anchor_x"]) or not _same(line.get("y"), box["baseline_y"]): _error(errors, "TEXT_GEOMETRY", f"poster_flow.svg#{line.get('id')}", "Line anchor x/baseline differs from Text Layout", route="phase4a")
            typography = block["typography"]
            if line.get("font-family") != expected_family or not _same(line.get("font-size"), float(typography["font_size_pt"]) * PT_TO_MM) or str(line.get("font-weight")) != str(typography["font_weight"]): _error(errors, "TEXT_TYPOGRAPHY", f"poster_flow.svg#{line.get('id')}", "Rendered typography differs", route="phase4a")
            if str(line.get("fill", "")).lower() != expected_fill: _error(errors, "TEXT_COLOR", f"poster_flow.svg#{line.get('id')}", "Rendered text fill differs from the approved color role", route="phase4a")
            if line.get("text-anchor") != box.get("text_anchor") or line.get("text-anchor") != block.get("text_anchor"): _error(errors, "TEXT_ALIGNMENT", f"poster_flow.svg#{line.get('id')}", "Renderer text-anchor differs from Flow Text Layout")
            if float(typography["font_size_pt"]) < float(typography["minimum_font_size_pt"]): _error(errors, "MINIMUM_FONT", f"flow_text_layout#{text_id}", "Upstream text falls below its minimum font", route="phase2")
        if block.get("overflow") is not False: _error(errors, "TEXT_OVERFLOW", f"flow_text_layout#{text_id}", "Upstream text overflow must be false", route="phase2")
        container = block.get("container_bbox", {})
        if container != block.get("bbox"): _error(errors, "TEXT_CONTAINER_BBOX", f"flow_text_layout#{text_id}", "Alignment container must equal the final Flow Layout Text Region bbox", route="phase2")
        if block.get("alignment") == "center":
            expected_anchor = float(container.get("x", 0)) + float(container.get("width", 0)) / 2.0
            if not _same(block.get("anchor_x"), expected_anchor): _error(errors, "TEXT_ANCHOR_GEOMETRY", f"flow_text_layout#{text_id}", "Centered anchor_x differs from the container center", route="phase2")
            if any(not _same(box.get("anchor_x"), expected_anchor) for box in block.get("line_boxes", [])): _error(errors, "TEXT_ANCHOR_GEOMETRY", f"flow_text_layout#{text_id}", "Every centered line must share the container center", route="phase2")
        elif block.get("alignment") == "left":
            expected_anchor = float(container.get("x", 0)) + float(block.get("padding_left", 0))
            if not _same(block.get("anchor_x"), expected_anchor): _error(errors, "TEXT_ANCHOR_GEOMETRY", f"flow_text_layout#{text_id}", "Left anchor_x differs from the approved Text Region inset", route="phase2")
        if block.get("text_role") in {"poster_title", "authors", "macro_section_title"} and (block.get("alignment"), block.get("text_anchor")) != ("center", "middle"): _error(errors, "TITLE_ALIGNMENT", f"flow_text_layout#{text_id}", "Title, Authors, and Macro Section titles must be center/middle", route="phase2")
        if block.get("text_role") == "subsection_title" and (block.get("alignment"), block.get("text_anchor")) != ("left", "start"): _error(errors, "SUBSECTION_ALIGNMENT", f"flow_text_layout#{text_id}", "Subsection titles must remain left/start", route="phase2")
    actual_text_elements = [item for item in elements if _local(item.tag) == "text"]
    if len(actual_text_elements) != sum(len(item["line_boxes"]) for item in text_by_id.values()): _error(errors, "UNAPPROVED_VISIBLE_TEXT", "poster_flow.svg", "Poster contains unapproved or missing visible text")
    _check(checks, errors, "text_content_grounding_geometry_typography", before, {"text_block_count": len(text_by_id)})
    before = len(errors)
    title_sizes = {item["text_role"]: item["typography"]["font_size_pt"] for item in text_layout.get("text_blocks", []) if item["text_role"] in {"poster_title", "authors"}}
    for role in ("poster_title", "authors"):
        token = tokens.get("text_roles", {}).get(role, {})
        actual = float(title_sizes.get(role, -1))
        if not float(token.get("minimum_font_size_pt", 0)) <= actual <= float(token.get("font_size_pt", -1)):
            _error(errors, "HEADER_TYPOGRAPHY", "flow_text_layout.json", "Title/authors sizes must remain within resolved blue-v2 typography bounds", route="phase2")
    if any(item.get("data-p2p-font-size-pt") == "88" for item in elements): _error(errors, "LEGACY_AUTHOR_PATCH", "poster_flow.svg", "Legacy 88 pt author patch is forbidden")
    visible_lines = [item.text or "" for item in elements if _local(item.tag) == "text"]
    if any(text in {"overview-slot", "problem-slot", "limitation-slot", "method-hero-slot", "analysis-slot", "evidence-interpretation-slot", "implication-slot", "takeaway-slot"} for text in visible_lines): _error(errors, "SLOT_ID_LEAKAGE", "poster_flow.svg", "Internal Slot ID leaked into visible copy")
    header_components = manifest.get("header_components", {})
    if header_components.get("affiliations", {}).get("state") != "absent" or header_components.get("logos", {}).get("state") != "absent": _error(errors, "OPTIONAL_HEADER_STATE", "$.header_components", "Affiliations and logos must remain absent")
    _check(checks, errors, "header_typography_and_no_legacy_patch", before, title_sizes)

    before = len(errors)
    token_roles = set(tokens.get("text_roles", {}))
    allowed_palette = PALETTE | {str(value).lower() for value in tokens.get("color_roles", {}).values()}
    for record in manifest.get("rendered_text", []):
        if record.get("design_token_id") not in token_roles: _error(errors, "UNKNOWN_DESIGN_TOKEN", f"$.rendered_text.{record.get('text_block_id')}", "Unknown text design token")
    for element in elements:
        for attr in ("fill", "stroke"):
            color = element.get(attr)
            if color and color.startswith("#") and color.lower() not in allowed_palette: _error(errors, "PALETTE_VIOLATION", f"poster_flow.svg#{element.get('id', _local(element.tag))}", f"Color outside blue-v2 palette: {color}")
    if tokens.get("design_contract_version") == "2.0.0":
        role_fills = {role: str(value).lower() for role, value in tokens.get("color_roles", {}).items()}
        for block in text_layout.get("text_blocks", []):
            typography = block.get("typography", {})
            fill = str(typography.get("fill", "")).lower()
            role = block.get("text_role")
            expected_color_role = tokens.get("text_color_roles", {}).get(role)
            if not expected_color_role or typography.get("color_role") != expected_color_role or fill != role_fills.get(expected_color_role):
                _error(errors, "VISIBLE_TEXT_COLOR_CONTRACT", f"flow_text_layout#{block.get('id')}", "Every visible text block must carry its role-owned color_role and resolved fill", route="phase2")
            token = tokens.get("text_roles", {}).get(role, {})
            expected_font = {
                "font_family_role": token.get("font_family_role"), "requested_font_family": token.get("requested_font_family"),
                "font_family_candidates": token.get("font_family_candidates"), "resolved_font_family": token.get("resolved_font_family"),
                "font_family_css": token.get("font_family_css"), "font_fallback": token.get("font_fallback"),
                "font_fallback_state": token.get("font_fallback_state"), "font_resolution_method": token.get("font_resolution_method"),
            }
            if any(typography.get(key) != expected for key, expected in expected_font.items()):
                _error(errors, "VISIBLE_TEXT_FONT_CONTRACT", f"flow_text_layout#{block.get('id')}", "Visible text font resolution differs from its resolved Design Token", route="phase2")
            if role == "subsection_title" and fill != role_fills.get("subsection_accent"):
                _error(errors, "SUBSECTION_COLOR_ROLE", f"flow_text_layout#{block.get('id')}", "Subsection Header must use the blue subsection accent", route="phase2")
            if role in {"short_lede", "body", "bullet", "numbered_step", "comparison_body", "example_box_body", "evidence_interpretation", "takeaway"} and fill != role_fills.get("body_ink"):
                _error(errors, "BODY_COLOR_ROLE", f"flow_text_layout#{block.get('id')}", "Body text must use the near-black body ink role", route="phase2")
    _check(checks, errors, "design_tokens_color_roles_and_palette", before)
    before = len(errors)
    added_shapes = [item for item in rendered if _local(item.tag) in {"rect", "path", "line", "circle", "ellipse", "polygon", "polyline"}]
    if any(_local(item.tag) != "circle" or item.get("data-p2p-render-kind") != "bullet-marker" for item in added_shapes): _error(errors, "UNDECLARED_RENDERED_SURFACE", "poster_flow.svg", "Renderer may add only declared bullet circles, not cards/borders/surfaces")
    bullet_count = sum(item["text_role"] == "bullet" for item in text_layout.get("text_blocks", []))
    if len(added_shapes) != bullet_count: _error(errors, "BULLET_MARKER_COUNT", "poster_flow.svg", "Each bullet TextRegion requires exactly one marker")
    _check(checks, errors, "no_new_cards_and_bullet_markers", before, {"bullet_marker_count": len(added_shapes), "renderer_added_surface_count": 0})

    image_elements = [item for item in elements if _local(item.tag) == "image"]
    assets_manifest = {item.get("source_id"): item for item in manifest.get("embedded_assets", [])}
    registry = {item["source_id"]: item for item in registry_value.get("assets", [])}
    visuals = {item["source_id"]: item for item in layout.get("objects", []) if item.get("object_type") == "Visual" and item.get("visibility") == "visible"}
    assignments = {item["source_id"]: item for item in fitted.get("visual_assignments", [])}
    before = len(errors)
    if len(image_elements) != len(registry) or set(assets_manifest) != set(registry) or set(visuals) != set(registry) or set(assignments) != set(registry): _error(errors, "ASSET_COVERAGE", "$.embedded_assets", "Every assigned registry asset must be embedded exactly once")
    image_by_source = {item.get("data-p2p-source-id"): item for item in image_elements}
    for source_id, entry in registry.items():
        image = image_by_source.get(source_id); record = assets_manifest.get(source_id); visual = visuals.get(source_id); assignment = assignments.get(source_id)
        if None in (image, record, visual, assignment): continue
        asset_path = (input_paths["poster_assets"].parent / entry["asset_path"]).resolve()
        try: asset_path.relative_to(input_paths["poster_assets"].parents[3])
        except ValueError: _error(errors, "UNSAFE_ASSET_PATH", f"poster_assets#{source_id}", "Asset path escapes the evaluation root", route="phase1"); continue
        if not asset_path.is_file(): _error(errors, "ASSET_MISSING", f"poster_assets#{source_id}", "Registry asset missing", route="phase1"); continue
        raw_asset = asset_path.read_bytes(); width_px, height_px = png_dimensions(asset_path)
        if file_sha256(asset_path) != entry["asset_sha256"]: _error(errors, "ASSET_SOURCE_HASH", f"poster_assets#{source_id}", "Registry source hash differs", route="phase1")
        href = image.get("href", "")
        try: embedded = base64.b64decode(href.split(",", 1)[1], validate=True)
        except Exception: embedded = b""; _error(errors, "ASSET_DATA_URI", f"poster_flow.svg#{image.get('id')}", "Invalid PNG data URI")
        if embedded != raw_asset: _error(errors, "ASSET_PAYLOAD_HASH", f"poster_flow.svg#{image.get('id')}", "Embedded bytes differ from registry asset")
        if record.get("asset_sha256") != entry["asset_sha256"] or record.get("embedded_payload_sha256") != entry["asset_sha256"]: _error(errors, "ASSET_MANIFEST_HASH", f"$.embedded_assets.{source_id}", "Asset/payload hash record differs")
        if record.get("pixel_width") != width_px or record.get("pixel_height") != height_px: _error(errors, "ASSET_DIMENSIONS", f"$.embedded_assets.{source_id}", "PNG dimensions differ")
        if record.get("detected_media_type") != "image/png" or record.get("embedded_status") != "embedded": _error(errors, "ASSET_MEDIA_STATUS", f"$.embedded_assets.{source_id}", "Asset media type or embedded status differs")
        if record.get("registry_path") != entry["asset_path"] or (manifest_base_dir / record.get("resolved_path", "")).resolve() != asset_path: _error(errors, "ASSET_RESOLVED_PATH", f"$.embedded_assets.{source_id}", "Recorded asset path does not resolve to the registry asset")
        if abs(float(record.get("source_aspect_ratio", 0)) - width_px / height_px) > 1e-6: _error(errors, "ASSET_ASPECT_RATIO", f"$.embedded_assets.{source_id}", "Recorded source aspect ratio differs")
        if record.get("final_viewport_bbox") != visual["bbox"] or record.get("final_fitted_bbox") != visual["bbox"] or record.get("bbox") != visual["bbox"]: _error(errors, "ASSET_MANIFEST_GEOMETRY", f"$.embedded_assets.{source_id}", "Recorded viewport/fitted bbox differs from Flow Layout")
        for key in ("x", "y", "width", "height"):
            if not _same(image.get(key), visual["bbox"][key]): _error(errors, "ASSET_GEOMETRY", f"poster_flow.svg#{image.get('id')}", f"Image {key} differs from Flow Layout")
        if record.get("section_id") != assignment["section_id"] or record.get("subsection_id") != assignment["subsection_id"] or record.get("scientific_role") != assignment["scientific_role"] or record.get("communication_role") != assignment["communication_role"]: _error(errors, "VISUAL_SEMANTIC_ASSIGNMENT", f"$.embedded_assets.{source_id}", "Visual semantic assignment differs", route="phase1")
    _check(checks, errors, "asset_hash_media_dimensions_geometry_semantics", before, {"embedded_image_count": len(image_elements)})

    before = len(errors)
    captions_by_visual: Counter[str] = Counter()
    annotations_by_visual: Counter[str] = Counter()
    for primitive in indexes["primitives"].values():
        kind = primitive["primitive_type"]
        if kind == "figure_caption":
            if "visual_source_id" not in primitive["payload"]: _error(errors, "CAPTION_PAYLOAD", f"fitted_content#{primitive['primitive_id']}", "Caption lacks visual source", route="phase1")
            else: captions_by_visual[primitive["payload"]["visual_source_id"]] += 1
        if kind == "figure_annotation":
            if "visual_source_id" not in primitive["payload"] or not primitive["payload"].get("annotations"): _error(errors, "ANNOTATION_PAYLOAD", f"fitted_content#{primitive['primitive_id']}", "Annotation payload incomplete", route="phase1")
            else: annotations_by_visual[primitive["payload"]["visual_source_id"]] += len(primitive["payload"]["annotations"])
        if kind == "evidence_interpretation" and (not primitive["payload"].get("statement") or not primitive["payload"].get("support_level")): _error(errors, "INTERPRETATION_PAYLOAD", f"fitted_content#{primitive['primitive_id']}", "Evidence interpretation payload incomplete", route="phase1")
    role_parent_types = Counter(indexes["primitives"][block["parent_id"]]["primitive_type"] for block in text_layout.get("text_blocks", []) if block["text_role"] in {"caption", "annotation", "evidence_interpretation"})
    for block in text_layout.get("text_blocks", []):
        parent = indexes["primitives"].get(block["parent_id"])
        if not parent: continue
        parent_type = parent["primitive_type"]
        allowed = {
            "caption": {"figure_caption"},
            "annotation": {"figure_annotation"},
            "evidence_interpretation": {"evidence_interpretation", "limitation_callout"},
        }.get(block["text_role"])
        if allowed is not None and parent_type not in allowed:
            _error(errors, "SEMANTIC_ROLE_SEPARATION", f"flow_text_layout.json#{block['id']}", "Caption/Annotation/Interpretation roles are conflated", route="phase2")
    if captions_by_visual != Counter({source_id: 1 for source_id in visuals}): _error(errors, "CAPTION_VISUAL_CARDINALITY", "fitted_content", "Every Visual must have exactly one semantically linked Caption", route="phase1")
    if set(annotations_by_visual) - set(visuals): _error(errors, "ANNOTATION_VISUAL_REFERENCE", "fitted_content", "Annotation references an unselected Visual", route="phase1")
    _check(checks, errors, "caption_annotation_interpretation_separation", before, {**dict(role_parent_types), "caption_visual_cardinality": dict(captions_by_visual), "annotation_visual_cardinality": dict(annotations_by_visual)})

    before = len(errors)
    canvas = {"x": 0.0, "y": 0.0, "width": 1189.0, "height": 841.0}
    for obj in layout.get("objects", []):
        if obj.get("visibility") != "visible": continue
        if not _bbox_inside(obj["bbox"], canvas): _error(errors, "LAYOUT_CANVAS_BOUNDS", f"flow_layout.json#{obj['id']}", "Visible Layout bbox leaves the A0 canvas", route="phase2")
        parent = layout_by_id.get(obj.get("parent_id"))
        if parent and not _bbox_inside(obj["bbox"], parent["bbox"]): _error(errors, "LAYOUT_PARENT_BOUNDS", f"flow_layout.json#{obj['id']}", "Child bbox leaves its parent bbox", route="phase2")
    for object_type in ("Subsection", "Primitive", "ComparisonItem", "TableCell"):
        grouped: dict[str, list[Mapping[str, Any]]] = {}
        for obj in layout.get("objects", []):
            if obj.get("object_type") == object_type and obj.get("visibility") == "visible": grouped.setdefault(str(obj.get("parent_id")), []).append(obj)
        for parent_id, siblings in grouped.items():
            ordered = sorted(siblings, key=lambda item: (float(item["bbox"]["y"]), float(item["bbox"]["x"]), int(item.get("flow_order", 0))))
            for index, left in enumerate(ordered):
                for right in ordered[index + 1:]:
                    if _bboxes_overlap(left["bbox"], right["bbox"]):
                        _error(errors, "SIBLING_OVERLAP", f"flow_layout.json#{parent_id}", f"{left['id']} overlaps {right['id']}", route="phase2")
    header = layout_by_id.get("header")
    if not header or header["bbox"] != {"x": 0.0, "y": 0.0, "width": 1189.0, "height": 132.0}: _error(errors, "HEADER_BOUNDS", "flow_layout.json#header", "Header bbox differs", route="phase2")
    for bundle in (item for item in layout.get("objects", []) if item.get("object_type") == "FigureBundle"):
        members = set(bundle.get("member_primitive_ids", []))
        if not members or not members <= set(indexes["primitives"]): _error(errors, "FIGURE_BUNDLE_MEMBERS", f"flow_layout.json#{bundle['id']}", "Figure bundle members differ from fitted primitives", route="phase2")
        for member_id in members:
            if not _bbox_inside(layout_by_id[member_id]["bbox"], bundle["bbox"]): _error(errors, "FIGURE_BUNDLE_GEOMETRY", f"flow_layout.json#{bundle['id']}", f"Member {member_id} leaves bundle bbox", route="phase2")
    _check(checks, errors, "layout_canvas_parent_sibling_header_bundle_geometry", before)

    before = len(errors)
    painted_strokes = 0; source_stroke_overflows: list[dict[str, Any]] = []
    for element in elements:
        stroke = element.get("stroke"); width = float(element.get("stroke-width", "0") or 0)
        if not stroke or stroke == "none" or width <= 0: continue
        painted_strokes += 1
        if _local(element.tag) == "rect":
            painted = {"x": float(element.get("x", 0)) - width / 2, "y": float(element.get("y", 0)) - width / 2, "width": float(element.get("width", 0)) + width, "height": float(element.get("height", 0)) + width}
            if not _bbox_inside(painted, canvas):
                if element.get("data-p2p-rendered") == "true":
                    _error(errors, "PAINTED_BOUNDS", f"poster_flow.svg#{element.get('id')}", "Renderer-owned stroked rect paints outside the A0 canvas")
                else:
                    source_stroke_overflows.append({"element_id": element.get("id"), "column_id": element.get("data-p2p-column-id"), "painted_bbox": painted})
    for marker in added_shapes:
        object_id = marker.get("data-p2p-layout-object-id"); text_obj = layout_by_id.get(object_id); primitive_obj = layout_by_id.get(text_obj.get("parent_id")) if text_obj else None
        if primitive_obj:
            r = float(marker.get("r", 0)); painted = {"x": float(marker.get("cx")) - r, "y": float(marker.get("cy")) - r, "width": 2*r, "height": 2*r}
            if not _bbox_inside(painted, primitive_obj["bbox"]): _error(errors, "BULLET_PAINTED_BOUNDS", f"poster_flow.svg#{marker.get('id')}", "Bullet marker paints outside its Primitive bbox")
    if source_stroke_overflows:
        warnings.append({"code": "SOURCE_OWNED_STROKE_PAINTED_BOUNDS", "severity": "warning", "message": "Immutable blue-v2 column strokes extend 0.75 unit past the A0 bottom edge; Phase 4A preserved the validated runtime skeleton and added no strokes.", "elements": source_stroke_overflows})
    _check(checks, errors, "painted_bounds_and_existing_strokes", before, {"stroke_element_count": painted_strokes, "immutable_source_stroke_overflow_count": len(source_stroke_overflows), "renderer_added_stroke_count": 0})
    before = len(errors)
    crop_warnings = [item for item in manifest.get("warnings", []) if item.get("code") == "FIGURE_SOURCE_CAPTION_CROP"]
    expected_crops = [item for item in visuals.values() if item.get("crop")]
    if len(crop_warnings) != len(expected_crops): _error(errors, "CROP_WARNING_POLICY", "$.warnings", "Crop warning count must equal upstream crop=true visuals")
    for warning in manifest.get("warnings", []):
        if warning.get("severity") == "warning": warnings.append(deepcopy(warning))
    _check(checks, errors, "crop_warning_policy", before, {"crop_warning_count": len(crop_warnings)})
    before = len(errors)
    if manifest.get("phase_boundary", {}).get("preview_generated") or manifest.get("phase_boundary", {}).get("phase4b_invoked") or manifest.get("phase_boundary", {}).get("module5_invoked") or manifest.get("phase_boundary", {}).get("external_api_or_network_invoked"): _error(errors, "PHASE_BOUNDARY", "$.phase_boundary", "Phase 4A crossed a forbidden boundary")
    if any(_local(item.tag) == "image" and not item.get("href", "").startswith("data:image/png;base64,") for item in elements): _error(errors, "EXTERNAL_ASSET_REFERENCE", "poster_flow.svg", "All poster images must be embedded PNGs")
    _check(checks, errors, "phase_boundary_and_self_containment", before)
    before = len(errors)
    expected_output_metrics = {
        "svg_element_count": len(elements), "svg_element_id_count": len(ids),
        "svg_group_count": sum(_local(item.tag) == "g" for item in elements),
        "svg_text_element_count": sum(_local(item.tag) == "text" for item in elements),
        "svg_image_element_count": len(image_elements), "placeholder_count": len(placeholder_elements),
        "populated_placeholder_count": sum(item.get("consumption_mode") == "populated" for item in consumption),
        "structural_placeholder_count": sum(item.get("consumption_mode") == "structural" for item in consumption),
        "text_block_count": len(text_by_id), "text_line_count": sum(len(item["line_boxes"]) for item in text_by_id.values()),
        "embedded_image_count": len(image_elements), "bullet_marker_count": len(added_shapes),
        "renderer_added_surface_count": 0, "renderer_added_stroke_count": 0,
    }
    for key, expected in expected_output_metrics.items():
        if manifest.get("output", {}).get(key) != expected: _error(errors, "OUTPUT_METRIC", f"$.output.{key}", f"Recorded output metric differs: expected {expected}")
    _check(checks, errors, "output_element_text_image_group_counts", before, expected_output_metrics)
    metrics = {
        "poster_sha256": file_sha256(poster_svg), "element_count": len(elements), "element_id_count": len(ids),
        "placeholder_count": len(placeholder_elements), "rendered_group_count": len(rendered_groups),
        "text_block_count": len(group_by_text), "text_line_count": sum(_local(item.tag) == "text" for item in elements),
        "embedded_image_count": len(image_elements), "bullet_marker_count": len(added_shapes),
        "macro_section_count": len(indexes["macros"]), "subsection_count": len(indexes["subsections"]),
        "primitive_count": len(indexes["primitives"]), "runtime_skeleton_sha256": runtime_skeleton_fingerprint(root),
        "runtime_source_skeleton_sha256": runtime_skeleton_fingerprint(runtime_root),
        "crop_warning_count": len([item for item in warnings if item.get("code") == "FIGURE_SOURCE_CAPTION_CROP"]),
    }
    return _report(manifest, errors, warnings, checks, metrics=metrics)


def _report(manifest: Mapping[str, Any], errors: list[dict[str, Any]], warnings: list[dict[str, Any]], checks: Mapping[str, Any], *, metrics: Mapping[str, Any]) -> dict[str, Any]:
    routing = dict(sorted(Counter(item.get("route", "phase4a") for item in errors).items()))
    return {
        "artifact_type": "paper2poster.experimental.svg_flow.hierarchical_render_report",
        "schema_version": REPORT_VERSION, "profile": "svg_flow_hierarchical", "document_id": manifest.get("document_id"),
        "validator_version": VALIDATOR_VERSION, "status": "passed" if not errors else "failed", "valid": not errors,
        "checks": dict(checks), "metrics": dict(metrics), "errors": errors, "warnings": warnings,
        "failure_routing": routing,
        "phase_boundary": {"phase": "4A", "inputs_mutated": False, "poster_repaired": False, "preview_generated": False, "phase4b_invoked": False, "module5_invoked": False, "external_api_or_network_invoked": False},
    }


__all__ = ["REPORT_VERSION", "VALIDATOR_VERSION", "runtime_skeleton_fingerprint", "validate_hierarchical_poster"]
