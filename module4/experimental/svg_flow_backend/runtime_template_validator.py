"""Independent validation for hierarchical Runtime Template Compiler outputs."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
import re
from typing import Any, Mapping
import xml.etree.ElementTree as ET

from .hierarchical_common import PROFILE, canonical_sha256, file_sha256, issue, load_json, schema_errors
from .runtime_template_compiler import (
    COMPILER_VERSION,
    DERIVATION_RULE_HASH,
    RUNTIME_OBJECT_TYPES,
    RuntimeTemplateCompilerError,
    STRUCTURAL_TOKEN_IDS,
    source_invariant_record,
)


VALIDATION_VERSION = "1.0.0"
EPSILON = 0.0001
LEGACY_DERIVATION_RULES = {
    "version": "1.0.0",
    "source_copy": "parse and deterministically serialize the validated source SVG",
    "dynamic_slot_geometry": "replace marked Slot bbox only with the matching Flow Layout TemplateSlot bbox",
    "hierarchy": "instantiate one metadata-rich placeholder for every supported visible Flow Layout object",
    "geometry": "copy bbox verbatim from flow_layout.json v2; never calculate or repair",
    "text": "copy typography metadata and references from flow_text_layout.json v2; emit no text nodes",
    "surface": "use source blue palette; only token-declared light-blue primitives receive local surfaces",
    "assets": "emit Visual placeholders without image href or data URI",
    "legacy_patch": "do not call evaluation title-bar resize or author-size patch helpers",
}
LEGACY_DERIVATION_RULE_HASH = canonical_sha256(LEGACY_DERIVATION_RULES)


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _same_number(left: Any, right: Any) -> bool:
    try:
        return abs(float(left) - float(right)) <= EPSILON
    except (TypeError, ValueError):
        return False


def _input_paths(record: Mapping[str, Any], base_dir: Path) -> tuple[dict[str, Path], list[dict[str, Any]]]:
    paths: dict[str, Path] = {}
    errors: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, item in enumerate(record.get("direct_inputs", [])):
        role = item.get("artifact_role")
        if not isinstance(role, str) or role in seen:
            errors.append(issue("DIRECT_INPUT_ROLE", f"$.direct_inputs[{index}]", "Direct input roles must be unique strings"))
            continue
        seen.add(role)
        path = (base_dir / str(item.get("path", ""))).resolve()
        paths[role] = path
        if not path.is_file():
            errors.append(issue("DIRECT_INPUT_MISSING", f"$.direct_inputs[{index}].path", f"Missing direct input: {role}"))
        elif file_sha256(path) != item.get("sha256"):
            errors.append(issue("DIRECT_INPUT_HASH", f"$.direct_inputs[{index}].sha256", f"Direct input hash mismatch: {role}"))
    required = {
        "source_template_svg", "source_template_manifest", "resolved_design_tokens", "typography_measurement",
        "flow_layout", "flow_text_layout", "fitted_content", "poster_content", "poster_assets",
        "template_selection", "slot_assignment", "phase2_feasibility",
    }
    for role in sorted(required - seen):
        errors.append(issue("DIRECT_INPUT_MISSING", "$.direct_inputs", f"Required direct input is absent: {role}"))
    return paths, errors


def _safe_parse(path: Path) -> tuple[ET.Element | None, bytes, list[dict[str, Any]]]:
    errors: list[dict[str, Any]] = []
    try:
        raw = path.read_bytes()
    except OSError as exc:
        return None, b"", [issue("RUNTIME_MISSING", "$.output.runtime_template_path", str(exc))]
    upper = raw.upper()
    if b"<!DOCTYPE" in upper or b"<!ENTITY" in upper:
        errors.append(issue("UNSAFE_XML_DECLARATION", "runtime_template.svg", "DOCTYPE and ENTITY declarations are forbidden"))
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        errors.append(issue("INVALID_XML", "runtime_template.svg", str(exc)))
        return None, raw, errors
    forbidden = {"script", "foreignObject", "iframe", "object", "embed", "use"}
    for element in root.iter():
        local = _local(element.tag)
        if local in forbidden:
            errors.append(issue("UNSAFE_SVG_ELEMENT", f"runtime_template.svg#{element.get('id', local)}", f"Forbidden element: {local}"))
        for name, value in element.attrib.items():
            attr = _local(name).lower()
            if attr.startswith("on"):
                errors.append(issue("UNSAFE_SVG_ATTRIBUTE", f"runtime_template.svg#{element.get('id', local)}", f"Event attribute is forbidden: {name}"))
            if attr in {"href", "src"} and re.match(r"^(?:https?:|data:)", value, re.I):
                errors.append(issue("UNSAFE_SVG_REFERENCE", f"runtime_template.svg#{element.get('id', local)}", "Remote and data URI references are forbidden"))
    return root, raw, errors


def _add(errors: list[dict[str, Any]], condition: bool, code: str, path: str, message: str) -> None:
    if not condition:
        errors.append(issue(code, path, message))


def validate_runtime_template(
    *, runtime_svg: Path, record: Mapping[str, Any], record_base_dir: Path,
) -> dict[str, Any]:
    """Validate a runtime template without importing or invoking the compiler path."""
    errors = schema_errors(record, "runtime-template-record.schema.json")
    warnings: list[dict[str, Any]] = []
    input_paths, input_errors = _input_paths(record, record_base_dir.resolve())
    errors.extend(input_errors)
    root, raw, parse_errors = _safe_parse(runtime_svg.resolve())
    errors.extend(parse_errors)

    declared_compiler_version = record.get("backend", {}).get("compiler_version")
    declared_rule_hash = record.get("derivation", {}).get("derivation_rule_hash")
    _add(errors, declared_compiler_version == COMPILER_VERSION, "COMPILER_VERSION", "$.backend.compiler_version", "Unexpected compiler version")
    _add(errors, declared_rule_hash in {DERIVATION_RULE_HASH, LEGACY_DERIVATION_RULE_HASH}, "DERIVATION_RULE_HASH", "$.derivation.derivation_rule_hash", "Derivation rule hash is neither current nor frozen legacy")
    expected_build = "sha256:" + canonical_sha256({"compiler_version": declared_compiler_version, "derivation_rule_hash": declared_rule_hash, "direct_input_hashes": {item.get("artifact_role"): item.get("sha256") for item in record.get("direct_inputs", [])}})
    _add(errors, record.get("build", {}).get("build_id") == expected_build, "BUILD_ID", "$.build.build_id", "Build ID is not derived from the direct inputs and compiler rule")
    if runtime_svg.is_file():
        _add(errors, file_sha256(runtime_svg) == record.get("output", {}).get("runtime_template_sha256"), "RUNTIME_HASH", "$.output.runtime_template_sha256", "Runtime SVG hash mismatch")

    layout = text_layout = fitted = tokens = None
    try:
        if all(role in input_paths and input_paths[role].is_file() for role in ("flow_layout", "flow_text_layout", "fitted_content", "resolved_design_tokens")):
            layout = load_json(input_paths["flow_layout"]); text_layout = load_json(input_paths["flow_text_layout"])
            fitted = load_json(input_paths["fitted_content"]); tokens = load_json(input_paths["resolved_design_tokens"])
    except Exception as exc:
        errors.append(issue("DIRECT_INPUT_PARSE", "$.direct_inputs", str(exc)))

    metrics: dict[str, Any] = {"runtime_sha256": file_sha256(runtime_svg) if runtime_svg.is_file() else None}
    if root is not None:
        elements = list(root.iter()); ids = [element.get("id") for element in elements if element.get("id")]
        placeholders = [element for element in elements if element.get("data-p2p-placeholder") == "true"]
        placeholder_by_layout: dict[str, list[ET.Element]] = {}
        for element in placeholders:
            placeholder_by_layout.setdefault(str(element.get("data-p2p-layout-object-id")), []).append(element)
        metrics.update({
            "element_count": len(elements), "element_id_count": len(ids), "unique_element_id_count": len(set(ids)),
            "placeholder_count": len(placeholders), "embedded_image_count": sum(_local(item.tag) == "image" for item in elements),
            "text_node_count": sum(_local(item.tag) == "text" for item in elements),
        })
        _add(errors, len(ids) == len(set(ids)), "DUPLICATE_ELEMENT_ID", "runtime_template.svg", "All SVG element IDs must be unique")
        _add(errors, root.get("data-p2p-runtime-template") == "true", "RUNTIME_ROOT", "runtime_template.svg", "Runtime marker is missing")
        _add(errors, root.get("data-p2p-runtime-compiler-version") == declared_compiler_version, "COMPILER_VERSION", "runtime_template.svg", "Runtime compiler marker differs")
        _add(errors, root.get("data-p2p-runtime-build-id") == record.get("build", {}).get("build_id"), "BUILD_ID", "runtime_template.svg", "Runtime build ID differs from record")

        if "source_template_svg" in input_paths and input_paths["source_template_svg"].is_file():
            try:
                invariant = source_invariant_record(input_paths["source_template_svg"])
            except RuntimeTemplateCompilerError as exc:
                invariant = None
                errors.append(issue("SOURCE_TEMPLATE_PARSE", "$.direct_inputs.source_template_svg", str(exc)))
            try:
                runtime_invariant = source_invariant_record(runtime_svg)
            except RuntimeTemplateCompilerError:
                runtime_invariant = None
            expected_invariant = record.get("source_invariants", {})
            if invariant is not None:
                _add(errors, invariant["source_invariant_fingerprint"] == expected_invariant.get("source_invariant_fingerprint"), "SOURCE_INVARIANT_RECORD", "$.source_invariants", "Recorded source invariant fingerprint differs")
                _add(errors, invariant["source_style_fingerprint"] == expected_invariant.get("source_style_fingerprint"), "SOURCE_STYLE_RECORD", "$.source_invariants", "Recorded source style fingerprint differs")
                _add(errors, root.get("width") == invariant["canvas"]["width"] and root.get("height") == invariant["canvas"]["height"] and root.get("viewBox") == invariant["canvas"]["viewBox"], "CANVAS_INVARIANT", "runtime_template.svg", "Canvas dimensions differ from source template")
            if runtime_invariant is not None and invariant is not None:
                _add(errors, runtime_invariant["source_invariant_fingerprint"] == invariant["source_invariant_fingerprint"], "SOURCE_INVARIANT_RUNTIME", "runtime_template.svg", "Source-owned canvas, static elements, Slot topology, or styles changed")
                _add(errors, runtime_invariant["source_style_fingerprint"] == invariant["source_style_fingerprint"], "SOURCE_STYLE_RUNTIME", "runtime_template.svg", "Source-owned style fingerprint changed")
            _add(errors, root.get("data-p2p-runtime-source-svg-sha256") == file_sha256(input_paths["source_template_svg"]), "SOURCE_ROOT_HASH", "runtime_template.svg", "Runtime source SVG marker differs")
            source_ids = {item["element_id"] for item in invariant["slot_topology"]}
            runtime_ids = set(ids)
            _add(errors, source_ids <= runtime_ids, "SOURCE_SLOT_TOPOLOGY", "runtime_template.svg", "A source slot group is missing")
            allow_palette = set(invariant["palette_allowlist"])
            for element in elements:
                for attribute in ("fill", "stroke"):
                    value = element.get(attribute)
                    if value and value.startswith("#") and value.lower() not in allow_palette:
                        errors.append(issue("PALETTE_VIOLATION", f"runtime_template.svg#{element.get('id', _local(element.tag))}", f"Color {value} is outside the source palette"))

        if layout is not None and text_layout is not None and fitted is not None and tokens is not None:
            expected_contract_rule_hash = DERIVATION_RULE_HASH if tokens.get("design_contract_version") == "2.0.0" else LEGACY_DERIVATION_RULE_HASH
            _add(errors, declared_rule_hash == expected_contract_rule_hash, "DERIVATION_RULE_CONTRACT_VERSION", "$.derivation.derivation_rule_hash", "Derivation rule differs from the resolved Design Contract version")
            layout_by_id = {item["id"]: item for item in layout["objects"]}
            _add(errors, root.get("data-p2p-runtime-flow-layout-sha256") == file_sha256(input_paths["flow_layout"]), "LAYOUT_ROOT_HASH", "runtime_template.svg", "Runtime Flow Layout marker differs")
            _add(errors, root.get("data-p2p-runtime-flow-text-layout-sha256") == file_sha256(input_paths["flow_text_layout"]), "TEXT_LAYOUT_ROOT_HASH", "runtime_template.svg", "Runtime Flow Text Layout marker differs")
            expected = {item["id"]: item for item in layout["objects"] if item["object_type"] in RUNTIME_OBJECT_TYPES and item.get("visibility") == "visible"}
            _add(errors, set(placeholder_by_layout) == set(expected), "PLACEHOLDER_COVERAGE", "runtime_template.svg", "Visible supported Flow Layout objects must have exactly one placeholder")
            for object_id, obj in expected.items():
                matches = placeholder_by_layout.get(object_id, [])
                if len(matches) != 1:
                    errors.append(issue("PLACEHOLDER_CARDINALITY", f"flow_layout.json#objects/{object_id}", f"Expected exactly one placeholder, got {len(matches)}")); continue
                group = matches[0]
                _add(errors, group.get("data-p2p-object-type") == obj["object_type"], "OBJECT_TYPE_MISMATCH", f"runtime_template.svg#{group.get('id')}", "Placeholder object type differs")
                _add(errors, group.get("data-p2p-parent-object-id", "") == str(obj.get("parent_id") or ""), "PARENT_MISMATCH", f"runtime_template.svg#{group.get('id')}", "Placeholder parent differs")
                for key in ("x", "y", "width", "height"):
                    _add(errors, _same_number(group.get(f"data-p2p-{key}"), obj["bbox"][key]), "BBOX_MISMATCH", f"runtime_template.svg#{group.get('id')}", f"Placeholder {key} differs from Flow Layout")
            for element in elements:
                if element.get("data-p2p-runtime-generated") == "true" and _local(element.tag) in {"rect", "line", "path", "circle", "ellipse", "polygon", "polyline"}:
                    object_id = element.get("data-p2p-layout-object-id")
                    _add(errors, object_id in layout_by_id, "GENERATED_GEOMETRY_SOURCE", f"runtime_template.svg#{element.get('id')}", "Generated geometry has no valid Flow Layout object")
                    if object_id in layout_by_id and _local(element.tag) == "rect":
                        bbox = layout_by_id[object_id]["bbox"]
                        for key in ("x", "y", "width", "height"):
                            _add(errors, _same_number(element.get(key), bbox[key]), "GENERATED_GEOMETRY_MISMATCH", f"runtime_template.svg#{element.get('id')}", f"Generated rect {key} differs from Flow Layout")
            for slot in (item for item in layout["objects"] if item["object_type"] == "TemplateSlot"):
                boxes = [item for item in elements if item.get("data-p2p-slot-box") == "true" and item.get("data-p2p-layout-object-id") == slot["id"]]
                _add(errors, len(boxes) == 1, "SLOT_BOX_CARDINALITY", f"flow_layout.json#objects/{slot['id']}", "Each TemplateSlot must retain one marked source box")
                if len(boxes) == 1:
                    for key in ("x", "y", "width", "height"):
                        _add(errors, _same_number(boxes[0].get(key), slot["bbox"][key]), "SLOT_GEOMETRY_MISMATCH", f"runtime_template.svg#{boxes[0].get('id')}", f"Slot {key} differs from Flow Layout")

            text_by_object = {item["layout_object_id"]: item for item in text_layout["text_blocks"]}
            text_index_by_object = {item["layout_object_id"]: index for index, item in enumerate(text_layout["text_blocks"])}
            for object_id, block in text_by_object.items():
                matches = placeholder_by_layout.get(object_id, [])
                if len(matches) != 1: continue
                group = matches[0]; typography = block["typography"]
                _add(errors, group.get("data-p2p-design-token-id") == block["text_role"], "TEXT_TOKEN_MISMATCH", f"runtime_template.svg#{group.get('id')}", "Text role token differs")
                runtime_family = typography.get("font_family_css", typography["font_family"])
                _add(errors, group.get("data-p2p-font-family") == runtime_family, "TYPOGRAPHY_MISMATCH", f"runtime_template.svg#{group.get('id')}", "Resolved CSS font family differs")
                _add(errors, _same_number(group.get("data-p2p-font-size-pt"), typography["font_size_pt"]), "TYPOGRAPHY_MISMATCH", f"runtime_template.svg#{group.get('id')}", "Font size differs")
                _add(errors, str(group.get("data-p2p-font-weight")) == str(typography["font_weight"]), "TYPOGRAPHY_MISMATCH", f"runtime_template.svg#{group.get('id')}", "Font weight differs")
                _add(errors, str(group.get("data-p2p-line-count")) == str(len(block["lines"])), "TYPOGRAPHY_MISMATCH", f"runtime_template.svg#{group.get('id')}", "Line count differs")
                _add(errors, group.get("data-p2p-alignment-role") == block["alignment_role"], "ALIGNMENT_MISMATCH", f"runtime_template.svg#{group.get('id')}", "Alignment role differs")
                _add(errors, group.get("data-p2p-alignment") == block["alignment"], "ALIGNMENT_MISMATCH", f"runtime_template.svg#{group.get('id')}", "Resolved alignment differs")
                _add(errors, group.get("data-p2p-text-anchor") == block["text_anchor"], "ALIGNMENT_MISMATCH", f"runtime_template.svg#{group.get('id')}", "Text anchor differs")
                _add(errors, _same_number(group.get("data-p2p-anchor-x"), block["anchor_x"]), "ALIGNMENT_MISMATCH", f"runtime_template.svg#{group.get('id')}", "Anchor x differs")
                if typography.get("design_contract_version") == "2.0.0":
                    for attribute, key in (
                        ("data-p2p-font-family-role", "font_family_role"),
                        ("data-p2p-requested-font-family", "requested_font_family"),
                        ("data-p2p-resolved-font-family", "resolved_font_family"),
                        ("data-p2p-font-fallback-state", "font_fallback_state"),
                        ("data-p2p-color-role", "color_role"),
                        ("data-p2p-resolved-fill", "fill"),
                    ):
                        _add(errors, group.get(attribute) == str(typography.get(key)), "DESIGN_CONTRACT_METADATA_MISMATCH", f"runtime_template.svg#{group.get('id')}", f"{key} differs from Flow Text Layout")
                _add(errors, group.get("data-p2p-text-layout-ref") == f"flow_text_layout.json#/text_blocks/{text_index_by_object[object_id]}", "TEXT_REFERENCE_MISMATCH", f"runtime_template.svg#{group.get('id')}", "Text Layout reference differs")

            token_roles = set(tokens.get("text_roles", {})) if isinstance(tokens.get("text_roles"), dict) else {item["token_id"] for item in tokens.get("text_roles", [])}
            allowed_tokens = token_roles | STRUCTURAL_TOKEN_IDS
            for group in placeholders:
                _add(errors, group.get("data-p2p-design-token-id") in allowed_tokens, "UNKNOWN_DESIGN_TOKEN", f"runtime_template.svg#{group.get('id')}", "Placeholder uses an unknown resolved design token")

            macro_titles: dict[str, str] = {}; subsection_titles: dict[str, str] = {}
            primitive_ids: set[str] = set(); visual_ids: set[str] = set()
            for projection in fitted["slot_projections"]:
                macro = projection["macro_section"]; macro_titles[macro["section_id"]] = macro["display_title"]
                for subsection in macro["subsections"]:
                    subsection_titles[subsection["subsection_id"]] = subsection["display_title"]
                    primitive_ids.update(item["primitive_id"] for item in subsection["primitives"])
            visual_ids.update(item["source_id"] for item in fitted.get("visual_assignments", []))
            for macro_id, title in macro_titles.items():
                matches = placeholder_by_layout.get(macro_id, [])
                _add(errors, len(matches) == 1 and matches[0].get("data-p2p-display-title") == title, "MACRO_METADATA", f"runtime_template.svg#{macro_id}", "Macro title metadata differs")
                children = [item for item in layout["objects"] if item.get("parent_id") == macro_id and item.get("visibility") == "visible"]
                child_counts = Counter(item["object_type"] for item in children)
                _add(errors, child_counts["MacroHeader"] == 1 and child_counts["MacroBody"] == 1, "MACRO_STRUCTURE", f"flow_layout.json#objects/{macro_id}", "Each Macro Section requires one Header and one Body")
            for subsection_id, title in subsection_titles.items():
                matches = placeholder_by_layout.get(subsection_id, [])
                _add(errors, len(matches) == 1 and matches[0].get("data-p2p-display-title") == title, "SUBSECTION_METADATA", f"runtime_template.svg#{subsection_id}", "Subsection title metadata differs")
                headers = [item for item in layout["objects"] if item.get("parent_id") == subsection_id and item["object_type"] == "SubsectionHeader" and item.get("visibility") == "visible"]
                _add(errors, len(headers) == 1, "SUBSECTION_STRUCTURE", f"flow_layout.json#objects/{subsection_id}", "Each Subsection requires one Header")
            for primitive_id in primitive_ids:
                _add(errors, len(placeholder_by_layout.get(primitive_id, [])) == 1, "PRIMITIVE_COVERAGE", f"runtime_template.svg#{primitive_id}", "Primitive placeholder missing or duplicated")
            for visual_id in visual_ids:
                matches = [group for group in placeholders if group.get("data-p2p-object-type") == "Visual" and group.get("data-p2p-source-id") == visual_id]
                _add(errors, len(matches) == 1, "VISUAL_COVERAGE", f"runtime_template.svg#{visual_id}", "Visual source must map to exactly one Visual placeholder")

            records = record.get("hierarchy", {}).get("placeholder_records", [])
            record_by_layout = {item.get("layout_object_id"): item for item in records}
            _add(errors, len(record_by_layout) == len(records) == len(placeholders), "RUNTIME_RECORD_COVERAGE", "$.hierarchy.placeholder_records", "Runtime record must contain one entry per placeholder")
            for object_id, groups in placeholder_by_layout.items():
                if len(groups) != 1 or object_id not in record_by_layout:
                    continue
                entry = record_by_layout[object_id]; group = groups[0]
                _add(errors, entry.get("element_id") == group.get("id"), "RUNTIME_RECORD_MISMATCH", f"$.hierarchy.placeholder_records.{object_id}", "Recorded element ID differs")
                _add(errors, entry.get("design_token_id") == group.get("data-p2p-design-token-id"), "RUNTIME_RECORD_MISMATCH", f"$.hierarchy.placeholder_records.{object_id}", "Recorded design token differs")
                _add(errors, entry.get("bbox") == layout_by_id[object_id]["bbox"] and entry.get("object_type") == layout_by_id[object_id]["object_type"] and entry.get("parent_object_id") == layout_by_id[object_id].get("parent_id"), "RUNTIME_RECORD_MISMATCH", f"$.hierarchy.placeholder_records.{object_id}", "Recorded geometry, type, or parent differs")
            actual_placeholder_counts = dict(sorted(Counter(item.get("data-p2p-placeholder-type") for item in placeholders).items()))
            _add(errors, actual_placeholder_counts == record.get("hierarchy", {}).get("placeholder_counts"), "RUNTIME_RECORD_MISMATCH", "$.hierarchy.placeholder_counts", "Recorded placeholder counts differ")

        output = record.get("output", {})
        for key in ("element_count", "element_id_count", "embedded_image_count", "text_node_count"):
            _add(errors, metrics.get(key) == output.get(key), "OUTPUT_METRIC_MISMATCH", f"$.output.{key}", f"Recorded {key} differs from runtime")
        _add(errors, metrics.get("embedded_image_count") == 0, "EMBEDDED_IMAGE", "runtime_template.svg", "Runtime template may not embed assets")
        _add(errors, metrics.get("text_node_count") == 0, "BODY_TEXT_LEAKAGE", "runtime_template.svg", "Runtime template must contain no rendered text nodes")

    forbidden_terms = (b"runtime_template_adjustments", b"evaluation_patch", b"header_author_max_size_pt")
    for term in forbidden_terms:
        if term in raw:
            errors.append(issue("LEGACY_PATCH_METADATA", "runtime_template.svg", f"Legacy patch metadata is forbidden: {term.decode()}"))
    if re.search(rb'data-p2p-font-size-pt=["\']88(?:\.0+)?["\']', raw):
        errors.append(issue("LEGACY_AUTHOR_SIZE", "runtime_template.svg", "The evaluation-only 88 pt author patch is forbidden"))

    boundary = record.get("phase_boundary", {})
    for key in ("renderer_invoked", "scaffold_generated", "poster_svg_generated", "render_manifest_generated", "render_report_generated", "preview_generated", "external_api_or_network_invoked"):
        _add(errors, boundary.get(key) is False, "PHASE_BOUNDARY", f"$.phase_boundary.{key}", f"Phase 3 boundary flag must be false: {key}")
    warnings.extend(record.get("warnings", []))
    checks = {
        "record_schema_valid": not any(item["code"] == "JSON_SCHEMA" for item in errors),
        "direct_input_hashes_valid": not any(item["code"].startswith("DIRECT_INPUT") for item in errors),
        "runtime_xml_safe": not any(item["code"].startswith("UNSAFE_") or item["code"] == "INVALID_XML" for item in errors),
        "source_template_invariants_preserved": not any(item["code"].startswith("SOURCE_") or item["code"] in {"CANVAS_INVARIANT", "PALETTE_VIOLATION"} for item in errors),
        "flow_layout_geometry_exact": not any("BBOX" in item["code"] or "GEOMETRY" in item["code"] for item in errors),
        "flow_text_layout_exact": not any(item["code"] in {"TEXT_TOKEN_MISMATCH", "TYPOGRAPHY_MISMATCH", "ALIGNMENT_MISMATCH"} for item in errors),
        "hierarchy_complete": not any(item["code"] in {"PLACEHOLDER_COVERAGE", "PLACEHOLDER_CARDINALITY", "MACRO_METADATA", "SUBSECTION_METADATA", "PRIMITIVE_COVERAGE", "VISUAL_COVERAGE"} for item in errors),
        "no_content_or_asset_leakage": not any(item["code"] in {"BODY_TEXT_LEAKAGE", "EMBEDDED_IMAGE"} for item in errors),
        "legacy_patch_absent": not any(item["code"] in {"LEGACY_PATCH_METADATA", "LEGACY_AUTHOR_SIZE"} for item in errors),
        "phase_boundary_respected": not any(item["code"] == "PHASE_BOUNDARY" for item in errors),
    }
    report = {
        "artifact_type": "paper2poster.experimental.svg_flow.runtime_template_validation_report", "schema_version": VALIDATION_VERSION,
        "profile": PROFILE, "document_id": record.get("document_id"), "valid": not errors, "checks": checks,
        "metrics": metrics, "errors": errors, "warnings": warnings,
        "phase_boundary": {"validated_artifact": "runtime_template.svg", "renderer_invoked": False, "poster_outputs_validated": False},
    }
    report_schema_errors = schema_errors(report, "runtime-template-validation-report.schema.json")
    if report_schema_errors:
        report["errors"].extend(report_schema_errors); report["valid"] = False
    return report


__all__ = ["VALIDATION_VERSION", "validate_runtime_template"]
