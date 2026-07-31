"""Prepare, save, and validate the offline Slot Assignment handoff."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Any, Mapping

from .agent_common import (
    AgentWorkflowError,
    PROMPT_ROOT,
    SCHEMA_ROOT,
    duplicate_values,
    error,
    input_provenance,
    load_json_object,
    load_phase2_inputs,
    recursive_safety_errors,
    render_prompt,
    template_context,
    validation_errors,
    write_json_atomic,
    write_text_atomic,
)
from .models import ParsedTemplate
from .template_parser import parse_template


SLOT_ASSIGNMENT_SCHEMA_PATH = SCHEMA_ROOT / "slot-assignment.schema.json"
SLOT_ASSIGNMENT_SCHEMA_VERSION = "2.1.0"
SLOT_ASSIGNMENT_ARTIFACT_TYPE = (
    "paper2poster.experimental.svg_flow.slot_assignment"
)


def _assignment_context(
    *,
    template: ParsedTemplate,
    narrative: Mapping[str, Any],
    content: Mapping[str, Any],
    assets: Mapping[str, Any],
    provenance: dict[str, Any],
) -> dict[str, Any]:
    return {
        "artifact_type": (
            "paper2poster.experimental.svg_flow.slot_assignment_context"
        ),
        "schema_version": "1.0.0",
        "document_id": narrative["document_id"],
        "template": template_context(template),
        "poster_narrative": {
            "poster_story": narrative["poster_story"],
            "sections": narrative["sections"],
            "visual_story": narrative["visual_story"],
        },
        "poster_content_draft": {
            "language": content["language"],
            "sections": content["sections"],
        },
        "poster_assets": {"assets": assets["assets"]},
        "input_provenance": provenance,
        "policies": {
            "assign_flow_slots_only": True,
            "assign_every_section_exactly_once": True,
            "preserve_every_content_block": True,
            "visual_reuse_allowed": False,
            "exact_geometry_allowed": False,
            "svg_xml_allowed": False,
        },
    }


def prepare_slot_assignment(
    *,
    template_svg: str | Path,
    template_manifest: str | Path,
    poster_narrative: str | Path,
    poster_content_draft: str | Path,
    poster_assets: str | Path,
    workspace: str | Path,
) -> dict[str, str]:
    """Write deterministic context, prompt, and response schema files."""
    template = parse_template(template_svg, template_manifest)
    narrative, content, assets = load_phase2_inputs(
        narrative_path=poster_narrative,
        content_path=poster_content_draft,
        assets_path=poster_assets,
    )
    root = Path(workspace).expanduser().resolve()
    context_path = root / "contexts" / "slot_assignment_context.json"
    prompt_path = root / "prompts" / "slot_assignment.md"
    schema_path = root / "schemas" / "slot-assignment.schema.json"
    response_path = root / "responses" / "slot_assignment.response.json"
    final_path = root / "slot_assignment.json"
    report_path = root / "slot_assignment_validation_report.json"

    schema = load_json_object(SLOT_ASSIGNMENT_SCHEMA_PATH)
    context = _assignment_context(
        template=template,
        narrative=narrative,
        content=content,
        assets=assets,
        provenance=input_provenance(
            narrative_path=poster_narrative,
            content_path=poster_content_draft,
            assets_path=poster_assets,
        ),
    )
    prompt = render_prompt(
        instructions_path=PROMPT_ROOT / "slot_assignment.md",
        context=context,
        response_schema=schema,
    )
    write_json_atomic(context_path, context)
    write_text_atomic(prompt_path, prompt)
    write_json_atomic(schema_path, schema)
    return {
        "context": str(context_path),
        "prompt": str(prompt_path),
        "response_schema": str(schema_path),
        "response": str(response_path),
        "output": str(final_path),
        "validation_report": str(report_path),
    }


def _known_references(
    narrative: Mapping[str, Any],
) -> tuple[set[str], set[str], set[str]]:
    sources: set[str] = set(narrative["poster_story"]["main_message_source_ids"])
    claims: set[str] = set(narrative["poster_story"]["main_message_claim_ids"])
    evidence: set[str] = set(
        narrative["poster_story"]["main_message_evidence_ids"]
    )
    for section in narrative["sections"]:
        sources.update(section["source_ids"])
        claims.update(section["claim_ids"])
        evidence.update(section["evidence_ids"])
    for visual in narrative["visual_story"]:
        sources.add(visual["source_id"])
        claims.update(visual["claim_ids"])
        evidence.update(visual["evidence_ids"])
    return sources, claims, evidence


def validate_slot_assignment(
    value: Any,
    *,
    template: ParsedTemplate,
    narrative: Mapping[str, Any],
    content: Mapping[str, Any],
    assets: Mapping[str, Any],
) -> dict[str, Any]:
    """Validate schema, compatibility, coverage, and grounding references."""
    errors = recursive_safety_errors(value)
    warnings: list[dict[str, Any]] = []
    schema = load_json_object(SLOT_ASSIGNMENT_SCHEMA_PATH)
    errors.extend(validation_errors(value, schema))
    if errors or not isinstance(value, Mapping):
        return {
            "artifact_type": (
                "paper2poster.experimental.svg_flow."
                "slot_assignment_validation_report"
            ),
            "schema_version": "1.0.0",
            "document_id": (
                value.get("document_id")
                if isinstance(value, Mapping)
                else None
            ),
            "valid": False,
            "checks": {
                "schema": False,
                "references": False,
                "compatibility": False,
                "coverage": False,
                "agent_geometry_absent": not any(
                    item["code"] == "FORBIDDEN_GEOMETRY"
                    for item in errors
                ),
                "svg_xml_absent": not any(
                    item["code"] == "FORBIDDEN_SVG_XML"
                    for item in errors
                ),
            },
            "errors": errors,
            "warnings": warnings,
        }

    if value["document_id"] != narrative["document_id"]:
        error(
            errors,
            "DOCUMENT_ID_MISMATCH",
            "$.document_id",
            "assignment must preserve the Module 3 document_id",
        )
    if value["template_id"] != template.template_id:
        error(
            errors,
            "TEMPLATE_ID_MISMATCH",
            "$.template_id",
            f"expected {template.template_id!r}",
        )
    if value["template_version"] != template.template_version:
        error(
            errors,
            "TEMPLATE_VERSION_MISMATCH",
            "$.template_version",
            f"expected {template.template_version!r}",
        )

    flow_slots = {
        slot.id: slot for slot in template.slots if slot.placement == "flow"
    }
    anchored_slots = {
        slot.id for slot in template.slots if slot.placement == "anchored"
    }
    section_by_id = {
        section["id"]: section for section in narrative["sections"]
    }
    content_section_by_id = {
        section["id"]: section for section in content["sections"]
    }
    block_by_id = {
        block["block_id"]: (section["id"], block)
        for section in content["sections"]
        for block in section["content_blocks"]
    }
    visual_by_id = {
        visual["source_id"]: visual for visual in narrative["visual_story"]
    }
    asset_by_id = {
        asset["source_id"]: asset for asset in assets["assets"]
    }
    known_sources, known_claims, known_evidence = _known_references(narrative)

    assignments = value["assignments"]
    slot_ids = [item["slot_id"] for item in assignments]
    section_ids = [item["section_id"] for item in assignments]
    visual_ids = [
        visual_id
        for item in assignments
        for visual_id in item["visual_source_ids"]
    ]
    for duplicate in duplicate_values(slot_ids):
        error(
            errors,
            "DUPLICATE_SLOT_ASSIGNMENT",
            "$.assignments",
            f"slot {duplicate!r} is assigned more than once",
        )
    for duplicate in duplicate_values(section_ids):
        error(
            errors,
            "DUPLICATE_SECTION_ASSIGNMENT",
            "$.assignments",
            f"section {duplicate!r} is assigned more than once",
        )
    for duplicate in duplicate_values(visual_ids):
        error(
            errors,
            "DUPLICATE_VISUAL",
            "$.assignments",
            f"visual {duplicate!r} is reused; reuse is disabled in Phase 2",
        )

    for index, assignment in enumerate(assignments):
        path = f"$.assignments[{index}]"
        slot_id = assignment["slot_id"]
        section_id = assignment["section_id"]
        slot = flow_slots.get(slot_id)
        narrative_section = section_by_id.get(section_id)
        draft_section = content_section_by_id.get(section_id)
        if slot_id in anchored_slots:
            error(
                errors,
                "ANCHORED_SLOT_NOT_ASSIGNABLE",
                f"{path}.slot_id",
                f"anchored slot {slot_id!r} is populated outside this handoff",
            )
        elif slot is None:
            error(
                errors,
                "UNKNOWN_SLOT",
                f"{path}.slot_id",
                f"unknown flow slot {slot_id!r}",
            )
        elif assignment["content_type"] not in slot.allowed_content:
            error(
                errors,
                "CONTENT_TYPE_NOT_ALLOWED",
                f"{path}.content_type",
                f"slot {slot_id!r} does not allow "
                f"{assignment['content_type']!r}",
            )
        if narrative_section is None or draft_section is None:
            error(
                errors,
                "UNKNOWN_SECTION",
                f"{path}.section_id",
                f"unknown Section {section_id!r}",
            )
            continue

        expected_blocks = {
            block["block_id"] for block in draft_section["content_blocks"]
        }
        actual_blocks = set(assignment["content_block_ids"])
        for block_id in actual_blocks:
            owner = block_by_id.get(block_id)
            if owner is None:
                error(
                    errors,
                    "UNKNOWN_CONTENT_BLOCK",
                    f"{path}.content_block_ids",
                    f"unknown Content Block {block_id!r}",
                )
            elif owner[0] != section_id:
                error(
                    errors,
                    "CONTENT_BLOCK_SECTION_MISMATCH",
                    f"{path}.content_block_ids",
                    f"Content Block {block_id!r} belongs to {owner[0]!r}",
                )
        if actual_blocks != expected_blocks:
            error(
                errors,
                "CONTENT_BLOCK_COVERAGE",
                f"{path}.content_block_ids",
                "assignment must preserve every draft block in its Section",
                context={
                    "missing": sorted(expected_blocks - actual_blocks),
                    "extra": sorted(actual_blocks - expected_blocks),
                },
            )

        visuals = assignment["visual_source_ids"]
        if slot is not None and len(visuals) > slot.max_visuals:
            error(
                errors,
                "TOO_MANY_VISUALS",
                f"{path}.visual_source_ids",
                f"slot {slot_id!r} allows at most {slot.max_visuals} "
                "visual(s)",
            )
        for visual_id in visuals:
            visual = visual_by_id.get(visual_id)
            if visual is None or visual_id not in asset_by_id:
                error(
                    errors,
                    "UNKNOWN_VISUAL",
                    f"{path}.visual_source_ids",
                    f"Figure/Table {visual_id!r} is absent from narrative/assets",
                )
            elif section_id not in visual["section_ids"]:
                error(
                    errors,
                    "VISUAL_SECTION_MISMATCH",
                    f"{path}.visual_source_ids",
                    f"visual {visual_id!r} is not assigned to {section_id!r} "
                    "by poster_narrative",
                )
        has_visual = bool(visuals)
        if assignment["content_type"] in {"figure", "figure_text"}:
            if not has_visual:
                error(
                    errors,
                    "VISUAL_REQUIRED",
                    f"{path}.visual_source_ids",
                    "figure content requires one existing Figure/Table",
                )
        elif has_visual:
            error(
                errors,
                "VISUAL_NOT_ALLOWED_FOR_CONTENT_TYPE",
                f"{path}.visual_source_ids",
                f"{assignment['content_type']!r} cannot carry a visual",
            )
        if assignment["content_type"] == "figure":
            textual = [
                block_id
                for block_id in actual_blocks
                if block_by_id.get(block_id, ("", {}))[1].get("type")
                not in {"figure_caption", "figure_annotation"}
            ]
            if textual:
                error(
                    errors,
                    "CONTENT_TYPE_BLOCK_MISMATCH",
                    f"{path}.content_block_ids",
                    "visual-only `figure` cannot carry ordinary text blocks",
                    context={"textual_block_ids": sorted(textual)},
                )
        if (
            assignment["content_type"] == "result_highlight"
            and not any(
                block_by_id.get(block_id, ("", {}))[1].get("type")
                == "result_highlight"
                for block_id in actual_blocks
            )
        ):
            error(
                errors,
                "RESULT_HIGHLIGHT_BLOCK_REQUIRED",
                f"{path}.content_block_ids",
                "result_highlight requires a result_highlight draft block",
            )

        must_be_required = (
            narrative_section["visual_requirement"] == "required"
            or (slot is not None and slot.budget.required)
        )
        if must_be_required and not assignment["required"]:
            error(
                errors,
                "REQUIRED_ASSIGNMENT_FALSE",
                f"{path}.required",
                "required-visual Section or required Slot must be marked required",
            )
        if (
            narrative_section["visual_requirement"] == "required"
            and not has_visual
        ):
            error(
                errors,
                "REQUIRED_VISUAL_MISSING",
                f"{path}.visual_source_ids",
                "poster_narrative requires a Figure/Table for this Section",
            )

        required_sources: set[str] = set()
        required_claims: set[str] = set()
        required_evidence: set[str] = set()
        for block_id in actual_blocks:
            owner = block_by_id.get(block_id)
            if owner is None:
                continue
            block = owner[1]
            required_sources.update(block["source_ids"])
            required_claims.update(block["claim_ids"])
            required_evidence.update(block["evidence_ids"])
        for visual_id in visuals:
            visual = visual_by_id.get(visual_id)
            if visual is not None:
                required_sources.add(visual_id)
                required_claims.update(visual["claim_ids"])
                required_evidence.update(visual["evidence_ids"])
        refs = assignment["source_refs"]
        reference_sets = (
            (
                "source_ids",
                set(refs["source_ids"]),
                known_sources,
                required_sources,
            ),
            (
                "claim_ids",
                set(refs["claim_ids"]),
                known_claims,
                required_claims,
            ),
            (
                "evidence_ids",
                set(refs["evidence_ids"]),
                known_evidence,
                required_evidence,
            ),
        )
        for kind, actual, known, required in reference_sets:
            for unknown in sorted(actual - known):
                error(
                    errors,
                    f"UNKNOWN_{kind[:-4].upper()}_REF",
                    f"{path}.source_refs.{kind}",
                    unknown,
                )
            missing = required - actual
            if missing:
                error(
                    errors,
                    f"MISSING_{kind[:-4].upper()}_GROUNDING",
                    f"{path}.source_refs.{kind}",
                    f"missing required references: {sorted(missing)}",
                )

    expected_sections = set(section_by_id)
    if set(section_ids) != expected_sections:
        error(
            errors,
            "SECTION_COVERAGE",
            "$.assignments",
            "every narrative/content Section must be assigned exactly once",
            context={
                "missing": sorted(expected_sections - set(section_ids)),
                "extra": sorted(set(section_ids) - expected_sections),
            },
        )

    empty_slots = set(value["empty_slot_ids"])
    assigned_slots = set(slot_ids)
    unknown_empty = empty_slots - set(flow_slots)
    if unknown_empty:
        error(
            errors,
            "UNKNOWN_EMPTY_SLOT",
            "$.empty_slot_ids",
            f"unknown flow slots: {sorted(unknown_empty)}",
        )
    overlap = empty_slots & assigned_slots
    if overlap:
        error(
            errors,
            "SLOT_BOTH_ASSIGNED_AND_EMPTY",
            "$.empty_slot_ids",
            f"slots cannot be assigned and empty: {sorted(overlap)}",
        )
    if assigned_slots | empty_slots != set(flow_slots):
        error(
            errors,
            "SLOT_COVERAGE",
            "$.empty_slot_ids",
            "assigned and empty lists must partition all flow Slots",
            context={
                "unaccounted": sorted(
                    set(flow_slots) - assigned_slots - empty_slots
                )
            },
        )
    required_empty = {
        slot_id
        for slot_id in empty_slots
        if flow_slots[slot_id].budget.required
    }
    if required_empty:
        error(
            errors,
            "REQUIRED_SLOT_EMPTY",
            "$.empty_slot_ids",
            f"required Slots cannot be empty: {sorted(required_empty)}",
        )

    hero_matches = [
        assignment
        for assignment in assignments
        if assignment["slot_id"] == value["hero_slot_id"]
        and assignment["display_role"] == "hero"
        and assignment["priority"] == "hero"
    ]
    if len(hero_matches) != 1:
        error(
            errors,
            "HERO_ASSIGNMENT",
            "$.hero_slot_id",
            "hero_slot_id must identify exactly one hero-role, hero-priority "
            "assignment",
        )
    hero_slot = flow_slots.get(value["hero_slot_id"])
    if hero_slot is not None and hero_slot.priority != "hero":
        error(
            errors,
            "HERO_SLOT_INCOMPATIBLE",
            "$.hero_slot_id",
            "the selected Hero must use a template Slot with hero priority",
        )

    codes = {item["code"] for item in errors}
    return {
        "artifact_type": (
            "paper2poster.experimental.svg_flow."
            "slot_assignment_validation_report"
        ),
        "schema_version": "1.0.0",
        "document_id": value["document_id"],
        "valid": not errors,
        "checks": {
            "schema": "JSON_SCHEMA" not in codes,
            "references": not any(
                "REF" in code
                or "GROUNDING" in code
                or code
                in {
                    "UNKNOWN_SLOT",
                    "UNKNOWN_SECTION",
                    "UNKNOWN_CONTENT_BLOCK",
                    "UNKNOWN_VISUAL",
                }
                for code in codes
            ),
            "compatibility": not any(
                code
                in {
                    "CONTENT_TYPE_NOT_ALLOWED",
                    "CONTENT_TYPE_BLOCK_MISMATCH",
                    "VISUAL_NOT_ALLOWED_FOR_CONTENT_TYPE",
                    "VISUAL_REQUIRED",
                    "TOO_MANY_VISUALS",
                    "REQUIRED_VISUAL_MISSING",
                    "HERO_SLOT_INCOMPATIBLE",
                }
                for code in codes
            ),
            "coverage": not any(
                code.endswith("_COVERAGE")
                or code
                in {
                    "DUPLICATE_SLOT_ASSIGNMENT",
                    "DUPLICATE_SECTION_ASSIGNMENT",
                    "REQUIRED_SLOT_EMPTY",
                }
                for code in codes
            ),
            "visuals_unique": "DUPLICATE_VISUAL" not in codes,
            "agent_geometry_absent": "FORBIDDEN_GEOMETRY" not in codes,
            "svg_xml_absent": "FORBIDDEN_SVG_XML" not in codes,
        },
        "counts": {
            "assignment_count": len(assignments),
            "empty_slot_count": len(empty_slots),
            "visual_count": len(visual_ids),
        },
        "errors": errors,
        "warnings": warnings,
    }


def save_slot_assignment(
    *,
    response: str | Path,
    output: str | Path,
    validation_report: str | Path,
    template_svg: str | Path,
    template_manifest: str | Path,
    poster_narrative: str | Path,
    poster_content_draft: str | Path,
    poster_assets: str | Path,
) -> dict[str, Any]:
    """Validate an explicit Agent response before saving the artifact."""
    template = parse_template(template_svg, template_manifest)
    narrative, content, assets = load_phase2_inputs(
        narrative_path=poster_narrative,
        content_path=poster_content_draft,
        assets_path=poster_assets,
    )
    value = load_json_object(response)
    report = validate_slot_assignment(
        value,
        template=template,
        narrative=narrative,
        content=content,
        assets=assets,
    )
    write_json_atomic(validation_report, report)
    if not report["valid"]:
        details = "\n".join(
            f"- {item['path']}: {item['message']}"
            for item in report["errors"][:20]
        )
        raise AgentWorkflowError(f"Invalid Slot Assignment:\n{details}")
    write_json_atomic(output, value)
    return report


def _add_inputs(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--template-svg", required=True)
    parser.add_argument("--template-manifest", required=True)
    parser.add_argument("--poster-narrative", required=True)
    parser.add_argument("--poster-content-draft", required=True)
    parser.add_argument("--poster-assets", required=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Offline prepare/save/validate workflow for experimental "
            "Agent Slot Assignment."
        )
    )
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("prepare")
    _add_inputs(prepare)
    prepare.add_argument("--workspace", required=True)

    save = commands.add_parser("save")
    _add_inputs(save)
    save.add_argument("--response", required=True)
    save.add_argument("--output", required=True)
    save.add_argument("--validation-report", required=True)

    validate = commands.add_parser("validate")
    _add_inputs(validate)
    validate.add_argument("--assignment", required=True)
    validate.add_argument("--validation-report", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "prepare":
            paths = prepare_slot_assignment(
                template_svg=args.template_svg,
                template_manifest=args.template_manifest,
                poster_narrative=args.poster_narrative,
                poster_content_draft=args.poster_content_draft,
                poster_assets=args.poster_assets,
                workspace=args.workspace,
            )
            for key, value in paths.items():
                print(f"{key}: {value}")
            return 0
        template = parse_template(args.template_svg, args.template_manifest)
        narrative, content, assets = load_phase2_inputs(
            narrative_path=args.poster_narrative,
            content_path=args.poster_content_draft,
            assets_path=args.poster_assets,
        )
        if args.command == "validate":
            value = load_json_object(args.assignment)
            report = validate_slot_assignment(
                value,
                template=template,
                narrative=narrative,
                content=content,
                assets=assets,
            )
            write_json_atomic(args.validation_report, report)
            return 0 if report["valid"] else 2
        save_slot_assignment(
            response=args.response,
            output=args.output,
            validation_report=args.validation_report,
            template_svg=args.template_svg,
            template_manifest=args.template_manifest,
            poster_narrative=args.poster_narrative,
            poster_content_draft=args.poster_content_draft,
            poster_assets=args.poster_assets,
        )
        return 0
    except (AgentWorkflowError, OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
