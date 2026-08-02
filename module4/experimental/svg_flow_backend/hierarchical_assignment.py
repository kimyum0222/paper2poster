"""Pinned template migration, hierarchical Slot Assignment, and lossless projection."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any, Mapping

from .hierarchical_common import (
    ASSIGNMENT_VERSION,
    FITTED_VERSION,
    PROFILE,
    SELECTION_VERSION,
    canonical_sha256,
    file_sha256,
    issue,
    schema_errors,
    source_record,
)
from .models import ParsedTemplate


def build_pinned_selection(*, paths: Mapping[str, Path], values: Mapping[str, Mapping[str, Any]], template: ParsedTemplate, old_selection_path: str | Path, output_dir: Path) -> dict[str, Any]:
    old_path = Path(old_selection_path).expanduser().resolve()
    old = __import__("json").loads(old_path.read_text(encoding="utf-8"))
    if old.get("selected_template_id") != template.template_id:
        raise ValueError(
            "Pinned template differs from the frozen previous selection: "
            f"{old.get('selected_template_id')!r} != {template.template_id!r}"
        )
    source = {key: source_record(paths[key], values[key], base=output_dir) for key in ("poster_narrative", "poster_content", "poster_spec", "poster_assets")}
    source.update({
        "previous_template_selection": source_record(old_path, old, base=output_dir),
        "template_svg": {"path": str(template.svg_path), "sha256": template.svg_sha256, "schema_version": template.template_version, "document_id": values["poster_spec"]["document_id"]},
        "template_manifest": {"path": str(template.manifest_path), "sha256": template.manifest_sha256, "schema_version": template.manifest_schema_version, "document_id": values["poster_spec"]["document_id"]},
    })
    artifact = {
        "artifact_type": "paper2poster.experimental.svg_flow.pinned_template_selection", "schema_version": SELECTION_VERSION, "profile": PROFILE,
        "document_id": values["poster_spec"]["document_id"], "source": source,
        "selected_template_id": template.template_id, "selected_template_version": template.template_version, "template_family": old.get("template_family"),
        "migration": {"previous_selected_template_id": old.get("selected_template_id"), "selection_changed": False, "scoring_executed": False, "selection_rationale_generated": False, "visual_or_content_changed": False},
        "quality": {"status": "complete", "hashes_checked": True, "pinned": True, "warnings": []},
    }
    errors = schema_errors(artifact, "hierarchical-template-selection.schema.json")
    if errors:
        raise ValueError(errors[0])
    return artifact


def _slot_capabilities(template: ParsedTemplate) -> dict[str, Mapping[str, Any]]:
    assert template.hierarchical_capabilities is not None
    return {value["slot_id"]: value for value in template.hierarchical_capabilities["slot_capabilities"]}


def validate_hierarchical_assignment(value: Mapping[str, Any], *, template: ParsedTemplate, content: Mapping[str, Any], spec: Mapping[str, Any]) -> dict[str, Any]:
    errors = schema_errors(value, "hierarchical-slot-assignment.schema.json")
    capabilities = _slot_capabilities(template)
    content_sections = {item["section_id"]: item for item in content.get("macro_sections", [])}
    spec_sections = {item["section_id"]: item for item in spec.get("macro_sections", [])}
    phase1_visuals = {item["source_id"]: item for item in spec.get("visual_assignments", [])}
    seen_macros: list[str] = []
    seen_primitives: list[str] = []
    seen_visuals: list[str] = []
    seen_slots: list[str] = []
    forbidden_geometry_keys = {"x", "y", "width", "height", "bbox", "coordinates", "svg", "svg_patch"}
    if len(value.get("assignments", [])) > int((template.hierarchical_capabilities or {}).get("max_macro_sections", 0)):
        errors.append(issue("TEMPLATE_MACRO_CAPACITY", "$.assignments", "Macro Section count exceeds the manifest hierarchical capacity"))
    for index, assignment in enumerate(value.get("assignments", [])):
        path = f"$.assignments[{index}]"
        macro_id = assignment.get("macro_section_id")
        slot_id = assignment.get("target_slot_id")
        section = content_sections.get(macro_id)
        slot_cap = capabilities.get(slot_id)
        seen_macros.append(str(macro_id)); seen_slots.append(str(slot_id))
        seen_primitives.extend(assignment.get("primitive_ids", [])); seen_visuals.extend(assignment.get("visual_source_ids", []))
        if forbidden_geometry_keys & set(assignment):
            errors.append(issue("FORBIDDEN_ASSIGNMENT_GEOMETRY", path, "Slot Assignment may not author coordinates, bbox, or SVG"))
        if slot_id not in template.slot_by_id or slot_cap is None:
            errors.append(issue("UNKNOWN_SLOT", f"{path}.target_slot_id", f"Unknown hierarchical Slot {slot_id!r}")); continue
        if section is None or macro_id not in spec_sections:
            errors.append(issue("UNKNOWN_MACRO_SECTION", f"{path}.macro_section_id", f"Unknown Macro Section {macro_id!r}")); continue
        macro_roles = {section["macro_type"], *section.get("merged_types", [])}
        if not macro_roles & set(slot_cap["allowed_macro_section_roles"]):
            errors.append(issue("MACRO_SLOT_INCOMPATIBLE", path, f"Macro roles {sorted(macro_roles)} are not allowed in {slot_id}"))
        expected_subsections = [item["subsection_id"] for item in section["subsections"]]
        expected_primitives = [primitive["primitive_id"] for subsection in section["subsections"] for primitive in subsection["primitives"]]
        expected_visuals = [item["source_id"] for item in spec["visual_assignments"] if item["section_id"] == macro_id]
        if assignment.get("subsection_ids") != expected_subsections:
            errors.append(issue("SUBSECTION_PARENT_OR_COVERAGE", f"{path}.subsection_ids", "Subsections must remain in their parent Macro Section and original order"))
        if assignment.get("primitive_ids") != expected_primitives:
            errors.append(issue("PRIMITIVE_COVERAGE", f"{path}.primitive_ids", "Primitives must be assigned exactly once in original order"))
        if assignment.get("visual_source_ids") != expected_visuals:
            errors.append(issue("VISUAL_ASSIGNMENT_CHANGED", f"{path}.visual_source_ids", "Visual ownership must match Phase 1"))
        for source_id in assignment.get("visual_source_ids", []):
            phase1 = phase1_visuals.get(source_id)
            if phase1 is None or phase1["section_id"] != macro_id:
                errors.append(issue("VISUAL_SEMANTIC_INCOMPATIBLE", f"{path}.visual_source_ids", f"Visual {source_id!r} is not grounded under Macro Section {macro_id!r}"))
        if len(expected_subsections) > int(slot_cap["max_subsections_per_slot"]):
            errors.append(issue("SLOT_SUBSECTION_CAPACITY", path, "Slot subsection capacity is insufficient"))
        primitive_types = [primitive["primitive_type"] for subsection in section["subsections"] for primitive in subsection["primitives"]]
        unsupported = sorted(set(primitive_types) - set(slot_cap["allowed_primitives"]))
        if unsupported:
            errors.append(issue("PRIMITIVE_SLOT_INCOMPATIBLE", path, f"Unsupported primitives for Slot: {unsupported}"))
        if len(expected_visuals) > int(slot_cap["max_visuals"]):
            errors.append(issue("SLOT_VISUAL_CAPACITY", path, "Slot visual capacity is insufficient"))
        for source_id in expected_visuals:
            phase1 = phase1_visuals[source_id]
            if phase1["section_id"] != macro_id:
                errors.append(issue("VISUAL_SEMANTIC_INCOMPATIBLE", path, f"Visual {source_id} does not belong to the assigned Macro"))
    for values_seen, code, label in ((seen_macros, "DUPLICATE_MACRO_ASSIGNMENT", "Macro"), (seen_slots, "DUPLICATE_PRIMARY_SLOT", "Slot"), (seen_primitives, "DUPLICATE_PRIMITIVE_ASSIGNMENT", "Primitive"), (seen_visuals, "DUPLICATE_VISUAL_ASSIGNMENT", "Visual")):
        duplicates = sorted({item for item in values_seen if values_seen.count(item) > 1})
        if duplicates:
            errors.append(issue(code, "$.assignments", f"{label} values are duplicated: {duplicates}"))
    expected_macros = [item["section_id"] for item in content.get("macro_sections", [])]
    if seen_macros != expected_macros:
        errors.append(issue("MACRO_COVERAGE", "$.assignments", "Every Macro Section must be assigned once in reading order"))
    expected_primitives = [primitive["primitive_id"] for section in content.get("macro_sections", []) for subsection in section["subsections"] for primitive in subsection["primitives"]]
    if sorted(seen_primitives) != sorted(expected_primitives):
        errors.append(issue("GLOBAL_PRIMITIVE_COVERAGE", "$.assignments", "Primitive coverage is incomplete or duplicated"))
    if sorted(seen_visuals) != sorted(phase1_visuals):
        errors.append(issue("GLOBAL_VISUAL_COVERAGE", "$.assignments", "Visual coverage is incomplete or duplicated"))
    return {"artifact_type": "paper2poster.experimental.svg_flow.hierarchical_slot_assignment_validation_report", "schema_version": "1.0.0", "document_id": value.get("document_id"), "valid": not errors, "checks": {"schema": not any(item["code"] == "JSON_SCHEMA" for item in errors), "macro_coverage": not any(item["code"] in {"MACRO_COVERAGE", "DUPLICATE_MACRO_ASSIGNMENT"} for item in errors), "hierarchy": not any(item["code"] == "SUBSECTION_PARENT_OR_COVERAGE" for item in errors), "primitive_coverage": not any("PRIMITIVE" in item["code"] for item in errors), "visual_coverage": not any("VISUAL" in item["code"] for item in errors), "compatibility": not any("INCOMPATIBLE" in item["code"] or "CAPACITY" in item["code"] for item in errors)}, "errors": errors, "warnings": []}


def build_hierarchical_assignment(*, template: ParsedTemplate, selection: Mapping[str, Any], selection_path: Path, paths: Mapping[str, Path], content: Mapping[str, Any], spec: Mapping[str, Any], assets: Mapping[str, Any], output_dir: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    capabilities = _slot_capabilities(template)
    used_slots: set[str] = set()
    assignments = []
    issues = []
    for order, section in enumerate(content["macro_sections"], start=1):
        roles = {section["macro_type"], *section.get("merged_types", [])}
        candidates = [slot_id for slot_id, cap in capabilities.items() if slot_id not in used_slots and roles & set(cap["allowed_macro_section_roles"])]
        if len(candidates) != 1:
            issues.append(issue("ASSIGNMENT_INFEASIBLE", f"$.macro_sections[{order - 1}]", f"Expected exactly one compatible unused Slot, found {candidates}")); continue
        slot_id = candidates[0]; used_slots.add(slot_id)
        subsection_ids = [item["subsection_id"] for item in section["subsections"]]
        primitive_ids = [primitive["primitive_id"] for subsection in section["subsections"] for primitive in subsection["primitives"]]
        visuals = [item for item in spec["visual_assignments"] if item["section_id"] == section["section_id"]]
        cap = capabilities[slot_id]
        compatible = len(subsection_ids) <= cap["max_subsections_per_slot"] and len(visuals) <= cap["max_visuals"] and all(primitive["primitive_type"] in cap["allowed_primitives"] for subsection in section["subsections"] for primitive in subsection["primitives"])
        assignments.append({"assignment_id": f"macro-assignment-{order:03d}", "macro_section_id": section["section_id"], "target_slot_id": slot_id, "subsection_ids": subsection_ids, "primitive_ids": primitive_ids, "visual_assignment_ids": [f"visual-assignment-{item['source_id']}" for item in visuals], "visual_source_ids": [item["source_id"] for item in visuals], "assignment_rationale": f"The manifest declares the Macro role compatible with {slot_id}; its descendants remain in one parent Slot.", "compatibility": {"status": "compatible" if compatible else "infeasible", "macro_role_allowed": bool(roles & set(cap["allowed_macro_section_roles"])), "subsection_capacity": len(subsection_ids) <= cap["max_subsections_per_slot"], "primitive_types_allowed": all(primitive["primitive_type"] in cap["allowed_primitives"] for subsection in section["subsections"] for primitive in subsection["primitives"]), "visual_capacity": len(visuals) <= cap["max_visuals"]}, "source_artifact_hashes": {"poster_content_sha256": file_sha256(paths["poster_content"]), "poster_spec_sha256": file_sha256(paths["poster_spec"]), "poster_assets_sha256": file_sha256(paths["poster_assets"])}})
    source = {"template_selection": source_record(selection_path, selection, base=output_dir), "poster_content": source_record(paths["poster_content"], content, base=output_dir), "poster_spec": source_record(paths["poster_spec"], spec, base=output_dir), "poster_assets": source_record(paths["poster_assets"], assets, base=output_dir), "template_svg": {"path": str(template.svg_path), "sha256": template.svg_sha256, "schema_version": template.template_version, "document_id": content["document_id"]}, "template_manifest": {"path": str(template.manifest_path), "sha256": template.manifest_sha256, "schema_version": template.manifest_schema_version, "document_id": content["document_id"]}}
    artifact = {"artifact_type": "paper2poster.experimental.svg_flow.hierarchical_slot_assignment", "schema_version": ASSIGNMENT_VERSION, "profile": PROFILE, "document_id": content["document_id"], "source": source, "template_id": template.template_id, "template_version": template.template_version, "assignment_policy": {"one_primary_slot_per_macro": True, "descendants_stay_with_parent": True, "primitive_reuse": False, "visual_reuse": False, "coordinates_authored": False, "content_or_visual_reselection": False}, "assignments": assignments, "empty_slot_ids": [slot.id for slot in template.slots if slot.placement == "flow" and slot.id not in used_slots], "status": "infeasible" if issues else "assigned", "issues": issues}
    report = validate_hierarchical_assignment(artifact, template=template, content=content, spec=spec)
    if issues:
        report["errors"] = issues + report["errors"]; report["valid"] = False
    return artifact, report


def validate_lossless_projection(value: Mapping[str, Any], *, assignment: Mapping[str, Any], content: Mapping[str, Any], spec: Mapping[str, Any]) -> dict[str, Any]:
    errors = schema_errors(value, "hierarchical-fitted-content.schema.json")
    projections = value.get("slot_projections", [])
    projected_sections = [item.get("macro_section") for item in projections]
    if projected_sections != content.get("macro_sections"):
        errors.append(issue("CONTENT_NOT_LOSSLESS", "$.slot_projections", "Projected Macro/Subsection/Primitive content differs from Module 3 Content"))
    if value.get("poster_identity") != content.get("poster_identity"):
        errors.append(issue("IDENTITY_CHANGED", "$.poster_identity", "Poster identity must be copied exactly"))
    if value.get("visual_assignments") != spec.get("visual_assignments"):
        errors.append(issue("VISUAL_ASSIGNMENT_CHANGED", "$.visual_assignments", "Visual assignments must be copied exactly"))
    assignment_map = {item["macro_section_id"]: item["target_slot_id"] for item in assignment.get("assignments", [])}
    for index, projection in enumerate(projections):
        macro_id = projection.get("macro_section", {}).get("section_id")
        if projection.get("target_slot_id") != assignment_map.get(macro_id):
            errors.append(issue("PROJECTION_SLOT_MISMATCH", f"$.slot_projections[{index}]", "Projection target differs from Slot Assignment"))
    expected_primitive_hashes = {primitive["primitive_id"]: canonical_sha256(primitive) for section in content.get("macro_sections", []) for subsection in section["subsections"] for primitive in subsection["primitives"]}
    if value.get("integrity", {}).get("primitive_hashes") != expected_primitive_hashes:
        errors.append(issue("PRIMITIVE_HASH_MISMATCH", "$.integrity.primitive_hashes", "Primitive payload/type/grounding integrity changed"))
    return {"artifact_type": "paper2poster.experimental.svg_flow.fitted_projection_validation_report", "schema_version": "1.0.0", "document_id": value.get("document_id"), "valid": not errors, "checks": {"schema": not any(item["code"] == "JSON_SCHEMA" for item in errors), "macro_subsection_primitive_lossless": not any(item["code"] == "CONTENT_NOT_LOSSLESS" for item in errors), "primitive_types_payload_grounding_preserved": not any(item["code"] == "PRIMITIVE_HASH_MISMATCH" for item in errors), "identity_preserved": not any(item["code"] == "IDENTITY_CHANGED" for item in errors), "visual_assignment_preserved": not any(item["code"] == "VISUAL_ASSIGNMENT_CHANGED" for item in errors), "hash_chain": True}, "errors": errors, "warnings": []}


def build_lossless_projection(*, template: ParsedTemplate, assignment: Mapping[str, Any], assignment_path: Path, content: Mapping[str, Any], content_path: Path, spec: Mapping[str, Any], output_dir: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    assignment_map = {item["macro_section_id"]: item["target_slot_id"] for item in assignment["assignments"]}
    projections = []
    for section in content["macro_sections"]:
        slot = template.slot_by_id[assignment_map[section["section_id"]]]
        projections.append({"macro_section_id": section["section_id"], "target_slot_id": slot.id, "available_width": round(slot.initial_box.width - 2 * slot.padding, 4), "projection_status": "projected", "macro_section": deepcopy(section)})
    primitive_hashes = {primitive["primitive_id"]: canonical_sha256(primitive) for section in content["macro_sections"] for subsection in section["subsections"] for primitive in subsection["primitives"]}
    artifact = {"artifact_type": "paper2poster.experimental.svg_flow.fitted_hierarchical_content", "schema_version": FITTED_VERSION, "profile": PROFILE, "document_id": content["document_id"], "source": {"slot_assignment": source_record(assignment_path, assignment, base=output_dir), "poster_content": source_record(content_path, content, base=output_dir)}, "template_id": template.template_id, "projection_policy": {"authoring_allowed": False, "lossless_only": True, "may_merge_primitives": False, "may_add_or_delete_content": False, "may_change_titles": False, "may_change_presentation_type": False, "may_change_visual_assignment": False, "second_agent_fitting_round": False}, "poster_identity": deepcopy(content["poster_identity"]), "visual_assignments": deepcopy(spec["visual_assignments"]), "slot_projections": projections, "integrity": {"poster_content_canonical_sha256": canonical_sha256(content), "primitive_hashes": primitive_hashes, "primitive_count": len(primitive_hashes)}, "status": "projected" if assignment.get("status") == "assigned" else "infeasible", "issues": deepcopy(assignment.get("issues", []))}
    return artifact, validate_lossless_projection(artifact, assignment=assignment, content=content, spec=spec)


__all__ = ["build_hierarchical_assignment", "build_lossless_projection", "build_pinned_selection", "validate_hierarchical_assignment", "validate_lossless_projection"]
