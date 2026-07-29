#!/usr/bin/env python3
"""Validate poster_narrative.json and its Module 2 references."""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Iterable, Mapping
from pathlib import Path
import sys
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module3.common import (  # noqa: E402
    DEFAULT_NARRATIVE_SCHEMA,
    Module3Error,
    file_sha256,
    load_json_object,
    load_validated_semantic,
    narrative_response_schema,
    narrative_schema,
    validation_errors,
    write_json_atomic,
)


def _error(
    errors: list[dict[str, str]],
    code: str,
    path: str,
    message: str,
) -> None:
    errors.append({"code": code, "path": path, "message": message})


def _warning(
    warnings: list[dict[str, Any]],
    code: str,
    path: str,
    message: str,
    *,
    source_ids: Iterable[str] = (),
) -> None:
    warnings.append(
        {
            "code": code,
            "path": path,
            "message": message,
            "source_ids": list(source_ids),
        }
    )


def _duplicates(values: Iterable[str]) -> list[str]:
    counts = Counter(values)
    return sorted(value for value, count in counts.items() if count > 1)


def _check_refs(
    values: Iterable[str],
    known: set[str],
    *,
    path: str,
    kind: str,
    errors: list[dict[str, str]],
) -> None:
    for value in sorted(set(values) - known):
        _error(
            errors,
            f"UNKNOWN_{kind.upper()}_REF",
            path,
            value,
        )


def _ratio(values: Iterable[bool]) -> float:
    items = list(values)
    if not items:
        return 1.0
    return round(sum(items) / len(items), 6)


def _payload_from_artifact(
    narrative: Mapping[str, Any],
) -> dict[str, Any]:
    return {
        "poster_story": narrative["poster_story"],
        "sections": narrative["sections"],
        "visual_story": narrative["visual_story"],
    }


def validate_narrative_payload(
    payload: dict[str, Any],
    *,
    semantic: dict[str, Any],
    schema_path: str | Path = DEFAULT_NARRATIVE_SCHEMA,
    validate_schema: bool = True,
) -> dict[str, Any]:
    """Validate an Agent response against Module 3.1 narrative rules."""
    errors = (
        validation_errors(
            payload,
            narrative_response_schema(schema_path),
        )
        if validate_schema
        else []
    )
    warnings: list[dict[str, Any]] = []
    if errors:
        return {
            "valid": False,
            "errors": errors,
            "warnings": warnings,
        }

    content_by_id = {
        value["source_id"]: value
        for value in semantic["content_elements"]
    }
    known_sources = set(content_by_id)
    known_claims = {
        value["claim_id"] for value in semantic["evidence_map"]["claims"]
    }
    known_evidence = {
        value["evidence_id"]
        for value in semantic["evidence_map"]["evidence"]
    }
    known_contributions = {
        value["contribution_id"] for value in semantic["contributions"]
    }

    story = payload["poster_story"]
    beats = story["story_flow"]
    sections = payload["sections"]
    visuals = payload["visual_story"]

    beat_ids = [value["beat_id"] for value in beats]
    section_ids = [value["id"] for value in sections]
    visual_ids = [value["source_id"] for value in visuals]
    for duplicate in _duplicates(beat_ids):
        _error(
            errors,
            "DUPLICATE_BEAT_ID",
            "$.poster_story.story_flow",
            duplicate,
        )
    for duplicate in _duplicates(section_ids):
        _error(
            errors,
            "DUPLICATE_SECTION_ID",
            "$.sections",
            duplicate,
        )
    for duplicate in _duplicates(visual_ids):
        _error(
            errors,
            "DUPLICATE_VISUAL_SOURCE",
            "$.visual_story",
            duplicate,
        )

    known_sections = set(section_ids)
    used_sections: set[str] = set()
    flow_source_ids: set[str] = set()
    flow_claim_ids: set[str] = set()
    flow_evidence_ids: set[str] = set()
    flow_contribution_ids: set[str] = set()
    section_roles: dict[str, set[str]] = {
        section_id: set() for section_id in section_ids
    }

    for index, beat in enumerate(beats):
        base = f"$.poster_story.story_flow[{index}]"
        _check_refs(
            beat["section_ids"],
            known_sections,
            path=f"{base}.section_ids",
            kind="section",
            errors=errors,
        )
        _check_refs(
            beat["source_ids"],
            known_sources,
            path=f"{base}.source_ids",
            kind="source",
            errors=errors,
        )
        _check_refs(
            beat["claim_ids"],
            known_claims,
            path=f"{base}.claim_ids",
            kind="claim",
            errors=errors,
        )
        _check_refs(
            beat["evidence_ids"],
            known_evidence,
            path=f"{base}.evidence_ids",
            kind="evidence",
            errors=errors,
        )
        _check_refs(
            beat["contribution_ids"],
            known_contributions,
            path=f"{base}.contribution_ids",
            kind="contribution",
            errors=errors,
        )
        used_sections.update(beat["section_ids"])
        flow_source_ids.update(beat["source_ids"])
        flow_claim_ids.update(beat["claim_ids"])
        flow_evidence_ids.update(beat["evidence_ids"])
        flow_contribution_ids.update(beat["contribution_ids"])
        for section_id in beat["section_ids"]:
            if section_id in section_roles:
                section_roles[section_id].add(beat["narrative_role"])

    for field, known, selected, kind in (
        (
            "main_message_source_ids",
            known_sources,
            flow_source_ids,
            "source",
        ),
        (
            "main_message_claim_ids",
            known_claims,
            flow_claim_ids,
            "claim",
        ),
        (
            "main_message_evidence_ids",
            known_evidence,
            flow_evidence_ids,
            "evidence",
        ),
        (
            "main_message_contribution_ids",
            known_contributions,
            flow_contribution_ids,
            "contribution",
        ),
    ):
        values = story[field]
        _check_refs(
            values,
            known,
            path=f"$.poster_story.{field}",
            kind=kind,
            errors=errors,
        )
        for value in sorted(set(values) - selected):
            _error(
                errors,
                f"MAIN_MESSAGE_{kind.upper()}_OUTSIDE_FLOW",
                f"$.poster_story.{field}",
                value,
            )

    sections_by_id = {value["id"]: value for value in sections}
    for index, section in enumerate(sections):
        base = f"$.sections[{index}]"
        _check_refs(
            section["source_ids"],
            known_sources,
            path=f"{base}.source_ids",
            kind="source",
            errors=errors,
        )
        _check_refs(
            section["claim_ids"],
            known_claims,
            path=f"{base}.claim_ids",
            kind="claim",
            errors=errors,
        )
        _check_refs(
            section["evidence_ids"],
            known_evidence,
            path=f"{base}.evidence_ids",
            kind="evidence",
            errors=errors,
        )
        _check_refs(
            section["contribution_ids"],
            known_contributions,
            path=f"{base}.contribution_ids",
            kind="contribution",
            errors=errors,
        )
        if section["id"] not in used_sections:
            _error(
                errors,
                "UNUSED_SECTION",
                f"{base}.id",
                section["id"],
            )
        linked_roles = section_roles.get(section["id"], set())
        if (
            linked_roles
            and section["narrative_role"] not in linked_roles
        ):
            _error(
                errors,
                "SECTION_NARRATIVE_ROLE_MISMATCH",
                f"{base}.narrative_role",
                (
                    f"{section['narrative_role']} is not represented by "
                    f"its linked beat roles {sorted(linked_roles)}"
                ),
            )

    if not any(
        section["importance"] == "essential" for section in sections
    ):
        _error(
            errors,
            "ESSENTIAL_SECTION_REQUIRED",
            "$.sections",
            "At least one section must be essential",
        )

    semantic_links = semantic["evidence_map"]["links"]
    evidence_links: dict[str, set[str]] = {}
    for link in semantic_links:
        evidence_links.setdefault(link["evidence_id"], set()).add(
            link["claim_id"]
        )
    for index, beat in enumerate(beats):
        if (
            beat["claim_ids"]
            and beat["evidence_ids"]
            and not any(
                evidence_links.get(evidence_id, set())
                & set(beat["claim_ids"])
                for evidence_id in beat["evidence_ids"]
            )
        ):
            _error(
                errors,
                "BEAT_EVIDENCE_DISCONNECTED",
                f"$.poster_story.story_flow[{index}].evidence_ids",
                "Beat evidence does not connect to its selected claims",
            )

    for index, visual in enumerate(visuals):
        base = f"$.visual_story[{index}]"
        source_id = visual["source_id"]
        _check_refs(
            [source_id],
            known_sources,
            path=f"{base}.source_id",
            kind="source",
            errors=errors,
        )
        _check_refs(
            visual["section_ids"],
            known_sections,
            path=f"{base}.section_ids",
            kind="section",
            errors=errors,
        )
        _check_refs(
            visual["claim_ids"],
            known_claims,
            path=f"{base}.claim_ids",
            kind="claim",
            errors=errors,
        )
        _check_refs(
            visual["evidence_ids"],
            known_evidence,
            path=f"{base}.evidence_ids",
            kind="evidence",
            errors=errors,
        )
        element = content_by_id.get(source_id)
        if element is None:
            continue
        if element["source_type"] not in {"figure", "table"}:
            _error(
                errors,
                "VISUAL_SOURCE_TYPE",
                f"{base}.source_id",
                f"{source_id} is {element['source_type']}, not figure/table",
            )
            continue

        for section_id in visual["section_ids"]:
            section = sections_by_id.get(section_id)
            if (
                section is not None
                and source_id not in section["source_ids"]
            ):
                _error(
                    errors,
                    "VISUAL_NOT_IN_SECTION_SOURCES",
                    f"{base}.section_ids",
                    f"{source_id} is absent from {section_id}.source_ids",
                )

        for value in sorted(
            set(visual["claim_ids"]) - set(element["claim_ids"])
        ):
            _error(
                errors,
                "VISUAL_CLAIM_NOT_GROUNDED",
                f"{base}.claim_ids",
                value,
            )
        for value in sorted(
            set(visual["evidence_ids"]) - set(element["evidence_ids"])
        ):
            _error(
                errors,
                "VISUAL_EVIDENCE_NOT_GROUNDED",
                f"{base}.evidence_ids",
                value,
            )

        if element["source_payload"].get("asset") is None:
            _warning(
                warnings,
                "VISUAL_ASSET_UNAVAILABLE",
                f"{base}.source_id",
                f"{source_id} has no reusable local asset",
                source_ids=[source_id],
            )

    visuals_by_section: dict[str, set[str]] = {
        section_id: set() for section_id in section_ids
    }
    for visual in visuals:
        for section_id in visual["section_ids"]:
            if section_id in visuals_by_section:
                visuals_by_section[section_id].add(visual["source_id"])

    for index, section in enumerate(sections):
        base = f"$.sections[{index}]"
        section_visuals = visuals_by_section[section["id"]]
        requirement = section["visual_requirement"]
        reason = section["no_visual_reason"]
        if requirement == "required" and not section_visuals:
            _error(
                errors,
                "REQUIRED_VISUAL_MISSING",
                f"{base}.visual_requirement",
                section["id"],
            )
        if requirement == "none" and section_visuals:
            _error(
                errors,
                "VISUAL_FOR_NONE_SECTION",
                f"{base}.visual_requirement",
                sorted(section_visuals).__repr__(),
            )
        if section_visuals and reason is not None:
            _error(
                errors,
                "CONTRADICTORY_NO_VISUAL_REASON",
                f"{base}.no_visual_reason",
                "must be null when the section has a selected visual",
            )
        if not section_visuals and not reason:
            _error(
                errors,
                "NO_VISUAL_REASON_REQUIRED",
                f"{base}.no_visual_reason",
                "explain why no available Figure/Table serves this section",
            )

    if not visuals:
        _warning(
            warnings,
            "NO_VISUAL_STORY",
            "$.visual_story",
            "No figure or table was selected for the poster story",
        )

    return {
        "valid": not errors,
        "counts": {
            "story_beats": len(beats),
            "sections": len(sections),
            "visuals": len(visuals),
        },
        "errors": errors,
        "warnings": warnings,
    }


def narrative_coverage(payload: Mapping[str, Any]) -> dict[str, Any]:
    beats = payload["poster_story"]["story_flow"]
    sections = payload["sections"]
    visuals = payload["visual_story"]
    required_sections = [
        section
        for section in sections
        if section["visual_requirement"] == "required"
    ]
    visual_section_ids = {
        section_id
        for visual in visuals
        for section_id in visual["section_ids"]
    }
    return {
        "story_archetype": payload["poster_story"]["story_archetype"],
        "story_beat_count": len(beats),
        "distinct_narrative_role_count": len(
            {value["narrative_role"] for value in beats}
        ),
        "section_count": len(sections),
        "essential_section_count": sum(
            value["importance"] == "essential" for value in sections
        ),
        "visual_count": len(visuals),
        "selected_figure_count": sum(
            value["source_id"].startswith("fig-") for value in visuals
        ),
        "selected_table_count": sum(
            value["source_id"].startswith("tbl-") for value in visuals
        ),
        "required_visual_section_count": len(required_sections),
        "satisfied_required_visual_section_count": sum(
            section["id"] in visual_section_ids
            for section in required_sections
        ),
        "required_visual_satisfaction_ratio": _ratio(
            section["id"] in visual_section_ids
            for section in required_sections
        ),
        "grounded_beat_ratio": _ratio(
            bool(value["source_ids"]) for value in beats
        ),
        "grounded_section_ratio": _ratio(
            bool(value["source_ids"]) for value in sections
        ),
        "grounded_visual_ratio": _ratio(
            bool(value["source_id"]) for value in visuals
        ),
    }


def validate_poster_narrative(
    narrative: dict[str, Any],
    *,
    semantic: dict[str, Any],
    semantic_path: str | Path | None,
    schema: dict[str, Any],
) -> dict[str, Any]:
    """Validate the final artifact, input identity, and semantic references."""
    errors = validation_errors(narrative, schema)
    warnings: list[dict[str, Any]] = []
    if errors:
        return {
            "valid": False,
            "schema_version": narrative.get("schema_version"),
            "document_id": narrative.get("document_id"),
            "input_hash_checked": False,
            "errors": errors,
            "warnings": warnings,
        }

    if narrative["document_id"] != semantic["document_id"]:
        _error(
            errors,
            "DOCUMENT_ID_MISMATCH",
            "$.document_id",
            f"expected {semantic['document_id']}",
        )
    if (
        narrative["source"]["semantic_schema_version"]
        != semantic["schema_version"]
    ):
        _error(
            errors,
            "SEMANTIC_SCHEMA_VERSION_MISMATCH",
            "$.source.semantic_schema_version",
            f"expected {semantic['schema_version']}",
        )

    input_hash_checked = False
    if semantic_path is not None:
        resolved_semantic = Path(semantic_path).expanduser().resolve()
        input_hash_checked = True
        expected_hash = file_sha256(resolved_semantic)
        if (
            narrative["source"]["semantic_representation_sha256"]
            != expected_hash
        ):
            _error(
                errors,
                "SEMANTIC_HASH_MISMATCH",
                "$.source.semantic_representation_sha256",
                f"expected {expected_hash}",
            )
        if (
            narrative["source"]["semantic_representation_path"]
            != resolved_semantic.name
        ):
            _error(
                errors,
                "SEMANTIC_PATH_MISMATCH",
                "$.source.semantic_representation_path",
                f"expected {resolved_semantic.name}",
            )

    payload = _payload_from_artifact(narrative)
    payload_report = validate_narrative_payload(
        payload,
        semantic=semantic,
        validate_schema=False,
    )
    errors.extend(payload_report["errors"])
    warnings.extend(payload_report["warnings"])

    expected_coverage = narrative_coverage(payload)
    if narrative["quality"]["coverage"] != expected_coverage:
        _error(
            errors,
            "COVERAGE_MISMATCH",
            "$.quality.coverage",
            f"expected {expected_coverage}",
        )

    artifact_warning_codes = {
        value["code"] for value in narrative["quality"]["warnings"]
    }
    for warning in payload_report["warnings"]:
        if warning["code"] not in artifact_warning_codes:
            _error(
                errors,
                "MISSING_QUALITY_WARNING",
                "$.quality.warnings",
                warning["code"],
            )

    expected_status = (
        "degraded" if narrative["quality"]["warnings"] else "complete"
    )
    if narrative["quality"]["status"] != expected_status:
        _error(
            errors,
            "QUALITY_STATUS_MISMATCH",
            "$.quality.status",
            f"expected {expected_status}",
        )

    return {
        "valid": not errors,
        "schema_version": narrative["schema_version"],
        "document_id": narrative["document_id"],
        "counts": payload_report.get("counts", {}),
        "input_hash_checked": input_hash_checked,
        "errors": errors,
        "warnings": warnings,
    }


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Validate poster_narrative.json, its semantic input identity, "
            "story flow, references, section coverage, and visual selection."
        )
    )
    parser.add_argument("poster_narrative", type=Path)
    parser.add_argument("--semantic", type=Path)
    parser.add_argument(
        "--schema",
        type=Path,
        default=DEFAULT_NARRATIVE_SCHEMA,
    )
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--skip-source", action="store_true")
    parser.add_argument("--skip-assets", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_argument_parser().parse_args(argv)
    narrative_path = args.poster_narrative.expanduser().resolve()
    report_path = (
        args.output.expanduser().resolve()
        if args.output
        else narrative_path.parent
        / "poster_narrative_validation_report.json"
    )
    try:
        narrative = load_json_object(narrative_path)
        semantic_path = (
            args.semantic.expanduser().resolve()
            if args.semantic
            else narrative_path.parent
            / narrative["source"]["semantic_representation_path"]
        )
        semantic, _ = load_validated_semantic(
            semantic_path,
            check_source=not args.skip_source,
            check_assets=not args.skip_assets,
        )
        report = validate_poster_narrative(
            narrative,
            semantic=semantic,
            semantic_path=semantic_path,
            schema=narrative_schema(args.schema),
        )
        write_json_atomic(report_path, report)
    except (KeyError, Module3Error, OSError, ValueError) as exc:
        print(f"paper2poster narrative validation: {exc}", file=sys.stderr)
        return 2
    print(str(report_path))
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
