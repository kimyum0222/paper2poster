"""Prepare, save, and validate template-aware fitted poster content."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Any, Mapping

from .agent_common import (
    AgentWorkflowError,
    PROMPT_ROOT,
    SCHEMA_ROOT,
    bullet_count,
    duplicate_values,
    error,
    input_provenance,
    load_json_object,
    load_phase2_inputs,
    normalized_numbers,
    recursive_safety_errors,
    render_prompt,
    template_context,
    validation_errors,
    warning,
    word_count,
    write_json_atomic,
    write_text_atomic,
)
from .content_estimator import _text_extent
from .models import ParsedTemplate
from .slot_assignment import validate_slot_assignment
from .template_parser import parse_template


FITTED_CONTENT_SCHEMA_PATH = (
    SCHEMA_ROOT / "fitted-poster-content.schema.json"
)
FITTED_CONTENT_SCHEMA_VERSION = "1.0.0"
FITTED_CONTENT_ARTIFACT_TYPE = (
    "paper2poster.experimental.svg_flow.fitted_poster_content"
)


def _fitting_context(
    *,
    template: ParsedTemplate,
    narrative: Mapping[str, Any],
    content: Mapping[str, Any],
    assets: Mapping[str, Any],
    assignment: Mapping[str, Any],
    fitting_round: int,
    provenance: dict[str, Any],
    previous_fitted: Mapping[str, Any] | None,
    previous_reflow_report: Mapping[str, Any] | None,
) -> dict[str, Any]:
    return {
        "artifact_type": (
            "paper2poster.experimental.svg_flow.content_fitting_context"
        ),
        "schema_version": "1.0.0",
        "document_id": narrative["document_id"],
        "fitting_round": fitting_round,
        "maximum_fitting_rounds": 2,
        "template": template_context(template),
        "slot_assignment": assignment,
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
        "previous_fitted_content": previous_fitted,
        "previous_reflow_report": previous_reflow_report,
        "input_provenance": provenance,
        "policies": {
            "target_words_is_advisory": True,
            "minimum_requires_grounded_content_or_reason": True,
            "maximum_words_lines_bullets_are_hard": True,
            "preserve_claim_evidence_and_source_lineage": True,
            "new_numbers_allowed": False,
            "font_size_reduction_allowed": False,
            "exact_geometry_allowed": False,
            "svg_xml_allowed": False,
        },
    }


def prepare_content_fitting(
    *,
    template_svg: str | Path,
    template_manifest: str | Path,
    poster_narrative: str | Path,
    poster_content_draft: str | Path,
    poster_assets: str | Path,
    slot_assignment: str | Path,
    workspace: str | Path,
    fitting_round: int,
    previous_fitted_content: str | Path | None = None,
    previous_reflow_report: str | Path | None = None,
) -> dict[str, str]:
    """Write one explicit round's context, prompt, and response schema."""
    if fitting_round not in {1, 2}:
        raise AgentWorkflowError("fitting_round must be 1 or 2")
    if fitting_round == 1 and (
        previous_fitted_content is not None
        or previous_reflow_report is not None
    ):
        raise AgentWorkflowError(
            "round 1 cannot consume previous fitted/reflow artifacts"
        )
    if fitting_round == 2 and (
        previous_fitted_content is None
        or previous_reflow_report is None
    ):
        raise AgentWorkflowError(
            "round 2 requires previous fitted content and reflow report"
        )

    template = parse_template(template_svg, template_manifest)
    narrative, content, assets = load_phase2_inputs(
        narrative_path=poster_narrative,
        content_path=poster_content_draft,
        assets_path=poster_assets,
    )
    assignment = load_json_object(slot_assignment)
    assignment_report = validate_slot_assignment(
        assignment,
        template=template,
        narrative=narrative,
        content=content,
        assets=assets,
    )
    if not assignment_report["valid"]:
        raise AgentWorkflowError(
            "Slot Assignment is invalid; Content Fitting was not prepared"
        )

    previous_fitted = (
        load_json_object(previous_fitted_content)
        if previous_fitted_content is not None
        else None
    )
    previous_reflow = (
        load_json_object(previous_reflow_report)
        if previous_reflow_report is not None
        else None
    )
    if previous_fitted is not None:
        previous_report = validate_fitted_content(
            previous_fitted,
            template=template,
            narrative=narrative,
            content=content,
            assets=assets,
            assignment=assignment,
            expected_round=1,
        )
        if not previous_report["valid"]:
            raise AgentWorkflowError(
                "previous fitted content is invalid; round 2 was not prepared"
            )
    if (
        previous_reflow is not None
        and previous_reflow.get("outcome") != "needs_refit"
    ):
        raise AgentWorkflowError(
            "round 2 is only allowed after a `needs_refit` reflow outcome"
        )

    root = Path(workspace).expanduser().resolve()
    stem = f"content_fitting_round_{fitting_round}"
    context_path = root / "contexts" / f"{stem}_context.json"
    prompt_path = root / "prompts" / f"{stem}.md"
    schema_path = root / "schemas" / "fitted-poster-content.schema.json"
    response_path = root / "responses" / f"{stem}.response.json"
    output_path = root / (
        "fitted_poster_content.json"
        if fitting_round == 1
        else "fitted_poster_content.round2.json"
    )
    report_path = root / (
        "fitted_content_validation_report.json"
        if fitting_round == 1
        else "fitted_content_validation_report.round2.json"
    )
    schema = load_json_object(FITTED_CONTENT_SCHEMA_PATH)
    context = _fitting_context(
        template=template,
        narrative=narrative,
        content=content,
        assets=assets,
        assignment=assignment,
        fitting_round=fitting_round,
        provenance={
            **input_provenance(
                narrative_path=poster_narrative,
                content_path=poster_content_draft,
                assets_path=poster_assets,
            ),
            "slot_assignment": {
                "path": Path(slot_assignment).name,
            },
        },
        previous_fitted=previous_fitted,
        previous_reflow_report=previous_reflow,
    )
    prompt = render_prompt(
        instructions_path=PROMPT_ROOT / "content_fitting.md",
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
        "output": str(output_path),
        "validation_report": str(report_path),
    }


def _budget_measurement(
    section: Mapping[str, Any],
    *,
    slot: Any,
    unit: str,
    typography_policy: Any = None,
) -> dict[str, Any]:
    body_blocks = [
        block
        for block in section["content_blocks"]
        if block["type"] != "figure_caption"
    ]
    inner_width = max(0.01, slot.initial_box.width - 2 * slot.padding)
    measurements = [
        _text_extent(
            block["text"],
            block["type"],
            width=inner_width,
            unit=unit,
            typography_policy=typography_policy,
        )
        for block in body_blocks
    ]
    words = sum(word_count(block["text"]) for block in body_blocks)
    lines = sum(item["line_count"] for item in measurements)
    bullets = bullet_count(body_blocks)
    return {
        "word_count": words,
        "line_count": lines,
        "bullet_count": bullets,
        "budget": slot.budget.as_dict(),
        "within_max_words": words <= slot.budget.max_words,
        "within_max_lines": lines <= slot.budget.max_lines,
        "within_max_bullets": bullets <= slot.budget.max_bullets,
        "meets_min_words": words >= slot.budget.min_words,
        "target_words_reached": words >= slot.budget.target_words,
    }


def validate_fitted_content(
    value: Any,
    *,
    template: ParsedTemplate,
    narrative: Mapping[str, Any],
    content: Mapping[str, Any],
    assets: Mapping[str, Any],
    assignment: Mapping[str, Any],
    expected_round: int | None = None,
    previous_fitted: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate budgets, immutable text identity, lineage, and grounding."""
    errors = recursive_safety_errors(value)
    warnings: list[dict[str, Any]] = []
    errors.extend(
        validation_errors(
            value,
            load_json_object(FITTED_CONTENT_SCHEMA_PATH),
        )
    )
    if errors or not isinstance(value, Mapping):
        return {
            "artifact_type": (
                "paper2poster.experimental.svg_flow."
                "fitted_content_validation_report"
            ),
            "schema_version": "1.0.0",
            "document_id": (
                value.get("document_id")
                if isinstance(value, Mapping)
                else None
            ),
            "valid": False,
            "grounding_valid": False,
            "budget_valid": False,
            "errors": errors,
            "warnings": warnings,
            "slot_budget_results": [],
        }

    if value["document_id"] != narrative["document_id"]:
        error(
            errors,
            "DOCUMENT_ID_MISMATCH",
            "$.document_id",
            "fitted content must preserve the Module 3 document_id",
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
    if expected_round is not None and value["fitting_round"] != expected_round:
        error(
            errors,
            "FITTING_ROUND_MISMATCH",
            "$.fitting_round",
            f"expected fitting round {expected_round}",
        )

    assignment_by_section = {
        item["section_id"]: item for item in assignment["assignments"]
    }
    draft_section_by_id = {
        section["id"]: section for section in content["sections"]
    }
    fitted_section_ids = [
        section["id"] for section in value["sections"]
    ]
    for duplicate in duplicate_values(fitted_section_ids):
        error(
            errors,
            "DUPLICATE_FITTED_SECTION",
            "$.sections",
            f"Section {duplicate!r} is fitted more than once",
        )
    if set(fitted_section_ids) != set(assignment_by_section):
        error(
            errors,
            "FITTED_SECTION_COVERAGE",
            "$.sections",
            "fitted Sections must exactly match assigned Sections",
            context={
                "missing": sorted(
                    set(assignment_by_section) - set(fitted_section_ids)
                ),
                "extra": sorted(
                    set(fitted_section_ids) - set(assignment_by_section)
                ),
            },
        )

    all_asset_ids = {asset["source_id"] for asset in assets["assets"]}
    known_source_ids = {
        source_id
        for draft_section in content["sections"]
        for source_id in draft_section["title_source_ids"]
    }
    known_claim_ids: set[str] = set()
    known_evidence_ids: set[str] = set()
    for draft_section in content["sections"]:
        for original_block in draft_section["content_blocks"]:
            known_source_ids.update(original_block["source_ids"])
            known_claim_ids.update(original_block["claim_ids"])
            known_evidence_ids.update(original_block["evidence_ids"])
    prior_by_section = (
        {
            section["id"]: section
            for section in previous_fitted.get("sections", [])
        }
        if previous_fitted is not None
        else {}
    )
    slot_budget_results: list[dict[str, Any]] = []
    for section_index, fitted_section in enumerate(value["sections"]):
        section_path = f"$.sections[{section_index}]"
        section_id = fitted_section["id"]
        assigned = assignment_by_section.get(section_id)
        draft = draft_section_by_id.get(section_id)
        if assigned is None or draft is None:
            error(
                errors,
                "UNKNOWN_FITTED_SECTION",
                f"{section_path}.id",
                f"unknown assigned Section {section_id!r}",
            )
            continue
        slot = template.slot_by_id.get(assigned["slot_id"])
        if slot is None:
            error(
                errors,
                "UNKNOWN_SLOT",
                f"{section_path}.slot_id",
                f"unknown assigned Slot {assigned['slot_id']!r}",
            )
            continue
        if fitted_section["slot_id"] != assigned["slot_id"]:
            error(
                errors,
                "SLOT_ID_MUTATED",
                f"{section_path}.slot_id",
                f"expected assigned Slot {assigned['slot_id']!r}",
            )
        if fitted_section["title"] != draft["title"]:
            error(
                errors,
                "SECTION_TITLE_MUTATED",
                f"{section_path}.title",
                "Section title must be copied exactly from poster_content",
            )
        if fitted_section["title_source_ids"] != draft["title_source_ids"]:
            error(
                errors,
                "TITLE_GROUNDING_MUTATED",
                f"{section_path}.title_source_ids",
                "title source IDs must be copied exactly",
            )

        original_by_id = {
            block["block_id"]: block for block in draft["content_blocks"]
        }
        assigned_block_ids = set(assigned["content_block_ids"])
        seen_lineage: list[str] = []
        fitted_block_ids: list[str] = []
        original_sources: set[str] = set()
        original_claims: set[str] = set()
        original_evidence: set[str] = set()
        fitted_sources: set[str] = set()
        fitted_claims: set[str] = set()
        fitted_evidence: set[str] = set()

        for block_index, block in enumerate(fitted_section["content_blocks"]):
            block_path = f"{section_path}.content_blocks[{block_index}]"
            fitted_block_ids.append(block["block_id"])
            lineage_ids = block["lineage"]["original_content_block_ids"]
            seen_lineage.extend(lineage_ids)
            originals: list[Mapping[str, Any]] = []
            for original_id in lineage_ids:
                original = original_by_id.get(original_id)
                if original is None or original_id not in assigned_block_ids:
                    error(
                        errors,
                        "UNKNOWN_LINEAGE_BLOCK",
                        f"{block_path}.lineage.original_content_block_ids",
                        f"{original_id!r} is not an assigned draft block",
                    )
                else:
                    originals.append(original)
            if block["block_id"] not in lineage_ids:
                error(
                    errors,
                    "FITTED_BLOCK_ID_NOT_IN_LINEAGE",
                    f"{block_path}.block_id",
                    "fitted block_id must be one of its original lineage IDs",
                )
            allowed_types = {original["type"] for original in originals}
            if originals and block["type"] not in allowed_types:
                error(
                    errors,
                    "CONTENT_BLOCK_TYPE_MUTATED",
                    f"{block_path}.type",
                    "fitted block type must come from its original lineage",
                )

            for original in originals:
                original_sources.update(original["source_ids"])
                original_claims.update(original["claim_ids"])
                original_evidence.update(original["evidence_ids"])
            fitted_sources.update(block["source_ids"])
            fitted_claims.update(block["claim_ids"])
            fitted_evidence.update(block["evidence_ids"])
            for unknown in sorted(set(block["source_ids"]) - known_source_ids):
                error(
                    errors,
                    "UNKNOWN_SOURCE_REF",
                    f"{block_path}.source_ids",
                    unknown,
                )
            for unknown in sorted(set(block["claim_ids"]) - known_claim_ids):
                error(
                    errors,
                    "UNKNOWN_CLAIM_REF",
                    f"{block_path}.claim_ids",
                    unknown,
                )
            for unknown in sorted(
                set(block["evidence_ids"]) - known_evidence_ids
            ):
                error(
                    errors,
                    "UNKNOWN_EVIDENCE_REF",
                    f"{block_path}.evidence_ids",
                    unknown,
                )
            expected_sources = {
                source
                for original in originals
                for source in original["source_ids"]
            }
            expected_claims = {
                claim
                for original in originals
                for claim in original["claim_ids"]
            }
            expected_evidence = {
                evidence_id
                for original in originals
                for evidence_id in original["evidence_ids"]
            }
            reference_checks = (
                ("SOURCE", set(block["source_ids"]), expected_sources),
                ("CLAIM", set(block["claim_ids"]), expected_claims),
                ("EVIDENCE", set(block["evidence_ids"]), expected_evidence),
            )
            for kind, actual, expected in reference_checks:
                if actual != expected:
                    error(
                        errors,
                        f"{kind}_LINEAGE_MUTATED",
                        f"{block_path}.{kind.lower()}_ids",
                        "fitted grounding references must equal the union "
                        "of original lineage references",
                        context={
                            "missing": sorted(expected - actual),
                            "added": sorted(actual - expected),
                        },
                    )

            source_text = "\n".join(
                original["text"] for original in originals
            )
            new_numbers = normalized_numbers(block["text"]) - (
                normalized_numbers(source_text)
            )
            if new_numbers:
                error(
                    errors,
                    "UNGROUNDED_NUMBER",
                    f"{block_path}.text",
                    f"new numeric tokens are forbidden: {sorted(new_numbers)}",
                )
            visual_id = block.get("visual_source_id")
            original_visual_ids = {
                original.get("visual_source_id")
                for original in originals
                if original.get("visual_source_id")
            }
            if visual_id is not None:
                if (
                    visual_id not in original_visual_ids
                    or visual_id not in assigned["visual_source_ids"]
                    or visual_id not in all_asset_ids
                ):
                    error(
                        errors,
                        "VISUAL_LINEAGE_MUTATED",
                        f"{block_path}.visual_source_id",
                        f"visual {visual_id!r} is not grounded in assignment "
                        "and original block lineage",
                    )
            elif original_visual_ids:
                error(
                    errors,
                    "VISUAL_LINEAGE_MISSING",
                    f"{block_path}.visual_source_id",
                    "visual-linked block must preserve visual_source_id",
                )

            unchanged = (
                len(originals) == 1
                and block["text"] == originals[0]["text"]
                and block["type"] == originals[0]["type"]
            )
            compressed = block["lineage"]["compressed"]
            if (
                template.content_policy.require_exact_module3_text
                and not unchanged
            ):
                error(
                    errors,
                    "TEMPLATE_EXACT_TEXT_REQUIRED",
                    f"{block_path}.text",
                    "this template requires one-to-one, verbatim Module 3 "
                    "content blocks",
                )
            if (
                not template.content_policy.allow_compression
                and compressed
            ):
                error(
                    errors,
                    "TEMPLATE_COMPRESSION_FORBIDDEN",
                    f"{block_path}.lineage.compressed",
                    "this template does not allow content compression",
                )
            if unchanged and compressed:
                error(
                    errors,
                    "FALSE_COMPRESSION_FLAG",
                    f"{block_path}.lineage.compressed",
                    "unchanged text must not be marked compressed",
                )
            if not unchanged and not compressed:
                error(
                    errors,
                    "MISSING_COMPRESSION_FLAG",
                    f"{block_path}.lineage.compressed",
                    "changed or merged text must be marked compressed",
                )
            if (
                compressed
                and not block["lineage"]["compression_summary"].strip()
            ):
                error(
                    errors,
                    "COMPRESSION_SUMMARY_REQUIRED",
                    f"{block_path}.lineage.compression_summary",
                    "compressed content requires a summary",
                )

        for duplicate in duplicate_values(fitted_block_ids):
            error(
                errors,
                "DUPLICATE_FITTED_BLOCK_ID",
                f"{section_path}.content_blocks",
                f"fitted block_id {duplicate!r} is duplicated",
            )
        for duplicate in duplicate_values(seen_lineage):
            error(
                errors,
                "DUPLICATE_LINEAGE_BLOCK",
                f"{section_path}.content_blocks",
                f"original block {duplicate!r} is represented more than once",
            )

        omitted = set(fitted_section["omitted_content_block_ids"])
        represented = set(seen_lineage)
        if template.content_policy.require_exact_module3_text and omitted:
            error(
                errors,
                "TEMPLATE_EXACT_TEXT_REQUIRED",
                f"{section_path}.omitted_content_block_ids",
                "exact-content templates cannot omit assigned Module 3 "
                "content blocks",
            )
        if represented & omitted:
            error(
                errors,
                "BLOCK_REPRESENTED_AND_OMITTED",
                f"{section_path}.omitted_content_block_ids",
                f"blocks cannot be both represented and omitted: "
                f"{sorted(represented & omitted)}",
            )
        if represented | omitted != assigned_block_ids:
            error(
                errors,
                "CONTENT_LINEAGE_COVERAGE",
                section_path,
                "every assigned draft block must be represented or explicitly "
                "omitted",
                context={
                    "missing": sorted(
                        assigned_block_ids - represented - omitted
                    ),
                    "extra": sorted(
                        (represented | omitted) - assigned_block_ids
                    ),
                },
            )
        for omitted_id in omitted:
            original = original_by_id.get(omitted_id)
            if original is None:
                continue
            if original["type"] == "figure_caption":
                error(
                    errors,
                    "FIGURE_CAPTION_OMITTED",
                    f"{section_path}.omitted_content_block_ids",
                    "selected Figure/Table caption cannot be omitted",
                )
            original_sources.update(original["source_ids"])
            original_claims.update(original["claim_ids"])
            original_evidence.update(original["evidence_ids"])

        if fitted_sources != original_sources:
            error(
                errors,
                "SECTION_SOURCE_LINEAGE_MUTATED",
                section_path,
                "Section-level source lineage must be preserved exactly",
                context={
                    "missing": sorted(original_sources - fitted_sources),
                    "added": sorted(fitted_sources - original_sources),
                },
            )
        if fitted_claims != original_claims:
            error(
                errors,
                "CLAIM_MEANING_NOT_PRESERVED",
                section_path,
                "Section claim IDs must be preserved exactly during fitting",
                context={
                    "missing": sorted(original_claims - fitted_claims),
                    "added": sorted(fitted_claims - original_claims),
                },
            )
        if fitted_evidence != original_evidence:
            error(
                errors,
                "EVIDENCE_LINEAGE_MUTATED",
                section_path,
                "Section evidence IDs must be preserved exactly",
                context={
                    "missing": sorted(original_evidence - fitted_evidence),
                    "added": sorted(fitted_evidence - original_evidence),
                },
            )

        measurement = _budget_measurement(
            fitted_section,
            slot=slot,
            unit=template.unit,
            typography_policy=template.typography_policy,
        )
        slot_budget_results.append(
            {
                "slot_id": slot.id,
                "section_id": section_id,
                **measurement,
            }
        )
        if not measurement["within_max_words"]:
            error(
                errors,
                "TEXT_WORD_BUDGET_EXCEEDED",
                section_path,
                f"{measurement['word_count']} words exceed "
                f"{slot.budget.max_words}",
            )
        if not measurement["within_max_lines"]:
            error(
                errors,
                "TEXT_LINE_BUDGET_EXCEEDED",
                section_path,
                f"{measurement['line_count']} lines exceed "
                f"{slot.budget.max_lines}",
            )
        if not measurement["within_max_bullets"]:
            error(
                errors,
                "TEXT_BULLET_BUDGET_EXCEEDED",
                section_path,
                f"{measurement['bullet_count']} bullets exceed "
                f"{slot.budget.max_bullets}",
            )
        budget_status = fitted_section["budget_status"]
        if not measurement["meets_min_words"]:
            if budget_status["status"] != "insufficient_grounded_content":
                error(
                    errors,
                    "BELOW_MIN_WITHOUT_REASON",
                    f"{section_path}.budget_status",
                    "below-minimum grounded copy requires "
                    "`insufficient_grounded_content` and a reason",
                )
            else:
                warning(
                    warnings,
                    "INSUFFICIENT_GROUNDED_CONTENT",
                    section_path,
                    budget_status["reason"],
                )
        elif budget_status["status"] != "within_range":
            error(
                errors,
                "INCORRECT_BUDGET_STATUS",
                f"{section_path}.budget_status",
                "content at or above min_words must use `within_range`",
            )
        if (
            measurement["meets_min_words"]
            and not measurement["target_words_reached"]
        ):
            warning(
                warnings,
                "BELOW_ADVISORY_TARGET",
                section_path,
                "grounded content is within range but below target_words; "
                "no filler was added",
            )

        prior = prior_by_section.get(section_id)
        if prior is not None:
            prior_words = _budget_measurement(
                prior,
                slot=slot,
                unit=template.unit,
                typography_policy=template.typography_policy,
            )["word_count"]
            if measurement["word_count"] > prior_words:
                error(
                    errors,
                    "ROUND_TWO_TEXT_GROWTH",
                    section_path,
                    "round 2 may preserve or compress text, not add words",
                    context={
                        "round_1_words": prior_words,
                        "round_2_words": measurement["word_count"],
                    },
                )

    codes = {item["code"] for item in errors}
    budget_codes = {
        "TEXT_WORD_BUDGET_EXCEEDED",
        "TEXT_LINE_BUDGET_EXCEEDED",
        "TEXT_BULLET_BUDGET_EXCEEDED",
        "BELOW_MIN_WITHOUT_REASON",
        "INCORRECT_BUDGET_STATUS",
    }
    grounding_markers = (
        "LINEAGE",
        "GROUNDING",
        "UNGROUNDED",
        "CLAIM_MEANING",
        "EXACT_TEXT",
        "COMPRESSION_FORBIDDEN",
        "TITLE_",
        "SECTION_TITLE",
        "VISUAL_",
    )
    return {
        "artifact_type": (
            "paper2poster.experimental.svg_flow."
            "fitted_content_validation_report"
        ),
        "schema_version": "1.0.0",
        "document_id": value["document_id"],
        "fitting_round": value["fitting_round"],
        "valid": not errors,
        "grounding_valid": not any(
            any(marker in code for marker in grounding_markers)
            for code in codes
        ),
        "budget_valid": not bool(codes & budget_codes),
        "checks": {
            "schema": "JSON_SCHEMA" not in codes,
            "lineage_complete": not any(
                code
                in {
                    "CONTENT_LINEAGE_COVERAGE",
                    "DUPLICATE_LINEAGE_BLOCK",
                    "UNKNOWN_LINEAGE_BLOCK",
                }
                for code in codes
            ),
            "claims_preserved": "CLAIM_MEANING_NOT_PRESERVED" not in codes,
            "evidence_preserved": "EVIDENCE_LINEAGE_MUTATED" not in codes,
            "sources_preserved": "SECTION_SOURCE_LINEAGE_MUTATED" not in codes,
            "new_numbers_absent": "UNGROUNDED_NUMBER" not in codes,
            "agent_geometry_absent": "FORBIDDEN_GEOMETRY" not in codes,
            "svg_xml_absent": "FORBIDDEN_SVG_XML" not in codes,
        },
        "slot_budget_results": slot_budget_results,
        "errors": errors,
        "warnings": warnings,
    }


def save_fitted_content(
    *,
    response: str | Path,
    output: str | Path,
    validation_report: str | Path,
    template_svg: str | Path,
    template_manifest: str | Path,
    poster_narrative: str | Path,
    poster_content_draft: str | Path,
    poster_assets: str | Path,
    slot_assignment: str | Path,
    fitting_round: int,
    previous_fitted_content: str | Path | None = None,
) -> dict[str, Any]:
    """Validate one explicit Agent response before saving it."""
    template = parse_template(template_svg, template_manifest)
    narrative, content, assets = load_phase2_inputs(
        narrative_path=poster_narrative,
        content_path=poster_content_draft,
        assets_path=poster_assets,
    )
    assignment = load_json_object(slot_assignment)
    assignment_report = validate_slot_assignment(
        assignment,
        template=template,
        narrative=narrative,
        content=content,
        assets=assets,
    )
    if not assignment_report["valid"]:
        raise AgentWorkflowError("Slot Assignment is invalid")
    previous = (
        load_json_object(previous_fitted_content)
        if previous_fitted_content is not None
        else None
    )
    value = load_json_object(response)
    report = validate_fitted_content(
        value,
        template=template,
        narrative=narrative,
        content=content,
        assets=assets,
        assignment=assignment,
        expected_round=fitting_round,
        previous_fitted=previous,
    )
    write_json_atomic(validation_report, report)
    if not report["valid"]:
        details = "\n".join(
            f"- {item['path']}: {item['message']}"
            for item in report["errors"][:20]
        )
        raise AgentWorkflowError(f"Invalid fitted content:\n{details}")
    write_json_atomic(output, value)
    return report


def _add_inputs(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--template-svg", required=True)
    parser.add_argument("--template-manifest", required=True)
    parser.add_argument("--poster-narrative", required=True)
    parser.add_argument("--poster-content-draft", required=True)
    parser.add_argument("--poster-assets", required=True)
    parser.add_argument("--slot-assignment", required=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Offline prepare/save/validate workflow for template-aware "
            "content fitting."
        )
    )
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("prepare")
    _add_inputs(prepare)
    prepare.add_argument("--workspace", required=True)
    prepare.add_argument("--round", type=int, choices=(1, 2), required=True)
    prepare.add_argument("--previous-fitted-content")
    prepare.add_argument("--previous-reflow-report")

    save = commands.add_parser("save")
    _add_inputs(save)
    save.add_argument("--response", required=True)
    save.add_argument("--output", required=True)
    save.add_argument("--validation-report", required=True)
    save.add_argument("--round", type=int, choices=(1, 2), required=True)
    save.add_argument("--previous-fitted-content")

    validate = commands.add_parser("validate")
    _add_inputs(validate)
    validate.add_argument("--fitted-content", required=True)
    validate.add_argument("--validation-report", required=True)
    validate.add_argument("--round", type=int, choices=(1, 2))
    validate.add_argument("--previous-fitted-content")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "prepare":
            paths = prepare_content_fitting(
                template_svg=args.template_svg,
                template_manifest=args.template_manifest,
                poster_narrative=args.poster_narrative,
                poster_content_draft=args.poster_content_draft,
                poster_assets=args.poster_assets,
                slot_assignment=args.slot_assignment,
                workspace=args.workspace,
                fitting_round=args.round,
                previous_fitted_content=args.previous_fitted_content,
                previous_reflow_report=args.previous_reflow_report,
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
        assignment = load_json_object(args.slot_assignment)
        previous = (
            load_json_object(args.previous_fitted_content)
            if args.previous_fitted_content
            else None
        )
        if args.command == "validate":
            value = load_json_object(args.fitted_content)
            report = validate_fitted_content(
                value,
                template=template,
                narrative=narrative,
                content=content,
                assets=assets,
                assignment=assignment,
                expected_round=args.round,
                previous_fitted=previous,
            )
            write_json_atomic(args.validation_report, report)
            return 0 if report["valid"] else 2
        save_fitted_content(
            response=args.response,
            output=args.output,
            validation_report=args.validation_report,
            template_svg=args.template_svg,
            template_manifest=args.template_manifest,
            poster_narrative=args.poster_narrative,
            poster_content_draft=args.poster_content_draft,
            poster_assets=args.poster_assets,
            slot_assignment=args.slot_assignment,
            fitting_round=args.round,
            previous_fitted_content=args.previous_fitted_content,
        )
        return 0
    except (AgentWorkflowError, OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
