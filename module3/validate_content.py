#!/usr/bin/env python3
"""Validate poster_content.json and all upstream grounding references."""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Iterable, Mapping
from pathlib import Path
import re
import sys
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module2.common import safe_local_path  # noqa: E402
from module3.common import (  # noqa: E402
    DEFAULT_CONTENT_SCHEMA,
    DEFAULT_NARRATIVE_SCHEMA,
    Module3Error,
    content_response_schema,
    content_schema,
    file_sha256,
    load_json_object,
    load_validated_narrative,
    load_validated_semantic,
    poster_identity_from_semantic,
    poster_identity_warning_codes,
    validation_errors,
    write_json_atomic,
)


NUMBER_PATTERN = re.compile(
    r"(?<![A-Za-z0-9_])"
    r"[-+]?(?:\d+(?:[.,]\d+)*|\.\d+)"
    r"(?:[eE][-+]?\d+)?(?:\s?(?:%|×|x))?"
    r"(?![A-Za-z0-9_])"
)

CONTENT_BLOCK_TYPES = (
    "section_lede",
    "problem_statement",
    "bullet_list",
    "method_steps",
    "equation_callout",
    "key_number",
    "comparison",
    "result_highlight",
    "figure_annotation",
    "figure_caption",
    "takeaway",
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


def _normalized_numbers(value: str) -> set[str]:
    return {
        match.group(0).replace(",", "").replace(" ", "").lower()
        for match in NUMBER_PATTERN.finditer(value)
    }


def _source_grounding_text(element: Mapping[str, Any]) -> str:
    payload = element["source_payload"]
    source_type = element["source_type"]
    values = [
        element["semantic_description"],
        element["key_message"],
    ]
    if source_type == "paragraph":
        values.append(payload["text"])
        values.append(payload["section_title"])
    elif source_type == "figure":
        values.extend(
            [
                payload["label"],
                payload["caption"],
                payload["context"],
            ]
        )
    elif source_type == "table":
        values.extend([payload["label"], payload["caption"]])
        values.extend(
            cell
            for row in payload["content"]
            for cell in row
        )
    elif source_type == "equation":
        values.extend(
            [payload["label"], payload["latex"], payload["plain_text"]]
        )
    audience_question = element.get("audience_question")
    if isinstance(audience_question, str):
        values.append(audience_question)
    return "\n".join(str(value) for value in values)


def _claim_grounding_text(claim: Mapping[str, Any]) -> str:
    return claim["statement"]


def _evidence_grounding_text(evidence: Mapping[str, Any]) -> str:
    values = [evidence["description"], evidence["key_result"]]
    for observation in evidence["observations"]:
        values.extend(
            [
                observation["metric"],
                observation["value_text"],
                observation["comparator"],
                observation["condition"],
                observation["direction"],
            ]
        )
    return "\n".join(str(value) for value in values)


def _ungrounded_numbers(
    text: str,
    *,
    source_ids: Iterable[str],
    claim_ids: Iterable[str],
    evidence_ids: Iterable[str],
    content_by_id: Mapping[str, Mapping[str, Any]],
    claims_by_id: Mapping[str, Mapping[str, Any]],
    evidence_by_id: Mapping[str, Mapping[str, Any]],
) -> set[str]:
    visible = _normalized_numbers(text)
    if not visible:
        return set()
    grounding_values: list[str] = []
    inferred_claim_ids = set(claim_ids)
    inferred_evidence_ids = set(evidence_ids)
    for source_id in source_ids:
        element = content_by_id.get(source_id)
        if element is None:
            continue
        grounding_values.append(_source_grounding_text(element))
        inferred_claim_ids.update(element["claim_ids"])
        inferred_evidence_ids.update(element["evidence_ids"])
    for claim_id in inferred_claim_ids:
        claim = claims_by_id.get(claim_id)
        if claim is not None:
            grounding_values.append(_claim_grounding_text(claim))
    for evidence_id in inferred_evidence_ids:
        evidence = evidence_by_id.get(evidence_id)
        if evidence is not None:
            grounding_values.append(_evidence_grounding_text(evidence))
    grounded = _normalized_numbers("\n".join(grounding_values))
    return visible - grounded


def _payload_from_artifact(content: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "language": content["language"],
        "sections": content["sections"],
    }


def validate_content_payload(
    payload: dict[str, Any],
    *,
    semantic: dict[str, Any],
    narrative: dict[str, Any],
    schema_path: str | Path = DEFAULT_CONTENT_SCHEMA,
    validate_schema: bool = True,
) -> dict[str, Any]:
    """Validate Agent-authored copy and its semantic traceability."""
    errors = (
        validation_errors(
            payload,
            content_response_schema(schema_path),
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
    claims_by_id = {
        value["claim_id"]: value
        for value in semantic["evidence_map"]["claims"]
    }
    evidence_by_id = {
        value["evidence_id"]: value
        for value in semantic["evidence_map"]["evidence"]
    }
    known_sources = set(content_by_id)
    known_claims = set(claims_by_id)
    known_evidence = set(evidence_by_id)

    if payload["language"] != semantic["metadata"]["language"]:
        _error(
            errors,
            "LANGUAGE_MISMATCH",
            "$.language",
            f"expected {semantic['metadata']['language']}",
        )

    narrative_sections = narrative["sections"]
    expected_section_ids = [value["id"] for value in narrative_sections]
    sections = payload["sections"]
    actual_section_ids = [value["id"] for value in sections]
    if actual_section_ids != expected_section_ids:
        _error(
            errors,
            "SECTION_SEQUENCE_MISMATCH",
            "$.sections",
            f"expected {expected_section_ids}",
        )

    for duplicate in _duplicates(actual_section_ids):
        _error(
            errors,
            "DUPLICATE_SECTION_ID",
            "$.sections",
            duplicate,
        )

    narrative_by_section = {
        value["id"]: value for value in narrative_sections
    }
    selected_visuals = {
        value["source_id"]: value for value in narrative["visual_story"]
    }
    block_ids = [
        block["block_id"]
        for section in sections
        for block in section["content_blocks"]
    ]
    for duplicate in _duplicates(block_ids):
        _error(
            errors,
            "DUPLICATE_CONTENT_BLOCK_ID",
            "$.sections[*].content_blocks",
            duplicate,
        )

    captioned_visuals: list[str] = []
    annotated_visuals: list[str] = []
    for section_index, section in enumerate(sections):
        section_path = f"$.sections[{section_index}]"
        narrative_section = narrative_by_section.get(section["id"])
        if narrative_section is None:
            continue
        allowed_sources = set(narrative_section["source_ids"])
        allowed_claims = set(narrative_section["claim_ids"])
        allowed_evidence = set(narrative_section["evidence_ids"])

        _check_refs(
            section["title_source_ids"],
            known_sources,
            path=f"{section_path}.title_source_ids",
            kind="source",
            errors=errors,
        )
        for source_id in sorted(
            set(section["title_source_ids"]) - allowed_sources
        ):
            _error(
                errors,
                "TITLE_SOURCE_OUTSIDE_NARRATIVE_SECTION",
                f"{section_path}.title_source_ids",
                source_id,
            )
        for token in sorted(
            _ungrounded_numbers(
                section["title"],
                source_ids=section["title_source_ids"],
                claim_ids=narrative_section["claim_ids"],
                evidence_ids=narrative_section["evidence_ids"],
                content_by_id=content_by_id,
                claims_by_id=claims_by_id,
                evidence_by_id=evidence_by_id,
            )
        ):
            _error(
                errors,
                "UNGROUNDED_NUMERIC_TOKEN",
                f"{section_path}.title",
                token,
            )

        for block_index, block in enumerate(section["content_blocks"]):
            block_path = f"{section_path}.content_blocks[{block_index}]"
            _check_refs(
                block["source_ids"],
                known_sources,
                path=f"{block_path}.source_ids",
                kind="source",
                errors=errors,
            )
            _check_refs(
                block["claim_ids"],
                known_claims,
                path=f"{block_path}.claim_ids",
                kind="claim",
                errors=errors,
            )
            _check_refs(
                block["evidence_ids"],
                known_evidence,
                path=f"{block_path}.evidence_ids",
                kind="evidence",
                errors=errors,
            )
            for source_id in sorted(
                set(block["source_ids"]) - allowed_sources
            ):
                _error(
                    errors,
                    "BLOCK_SOURCE_OUTSIDE_NARRATIVE_SECTION",
                    f"{block_path}.source_ids",
                    source_id,
                )
            for claim_id in sorted(
                set(block["claim_ids"]) - allowed_claims
            ):
                _error(
                    errors,
                    "BLOCK_CLAIM_OUTSIDE_NARRATIVE_SECTION",
                    f"{block_path}.claim_ids",
                    claim_id,
                )
            for evidence_id in sorted(
                set(block["evidence_ids"]) - allowed_evidence
            ):
                _error(
                    errors,
                    "BLOCK_EVIDENCE_OUTSIDE_NARRATIVE_SECTION",
                    f"{block_path}.evidence_ids",
                    evidence_id,
                )

            source_claims = {
                claim_id
                for source_id in block["source_ids"]
                for claim_id in content_by_id.get(
                    source_id,
                    {},
                ).get("claim_ids", [])
            }
            source_evidence = {
                evidence_id
                for source_id in block["source_ids"]
                for evidence_id in content_by_id.get(
                    source_id,
                    {},
                ).get("evidence_ids", [])
            }
            for claim_id in sorted(
                set(block["claim_ids"]) - source_claims
            ):
                _error(
                    errors,
                    "BLOCK_CLAIM_NOT_GROUNDED_BY_SOURCE",
                    f"{block_path}.claim_ids",
                    claim_id,
                )
            for evidence_id in sorted(
                set(block["evidence_ids"]) - source_evidence
            ):
                _error(
                    errors,
                    "BLOCK_EVIDENCE_NOT_GROUNDED_BY_SOURCE",
                    f"{block_path}.evidence_ids",
                    evidence_id,
                )

            for token in sorted(
                _ungrounded_numbers(
                    block["text"],
                    source_ids=block["source_ids"],
                    claim_ids=block["claim_ids"],
                    evidence_ids=block["evidence_ids"],
                    content_by_id=content_by_id,
                    claims_by_id=claims_by_id,
                    evidence_by_id=evidence_by_id,
                )
            ):
                _error(
                    errors,
                    "UNGROUNDED_NUMERIC_TOKEN",
                    f"{block_path}.text",
                    token,
                )

            if block["type"] not in {
                "figure_caption",
                "figure_annotation",
            }:
                continue
            visual_id = block["visual_source_id"]
            if block["type"] == "figure_caption":
                captioned_visuals.append(visual_id)
            else:
                annotated_visuals.append(visual_id)
            visual = selected_visuals.get(visual_id)
            if visual is None:
                _error(
                    errors,
                    "VISUAL_BLOCK_FOR_UNSELECTED_VISUAL",
                    f"{block_path}.visual_source_id",
                    visual_id,
                )
                continue
            if visual_id not in block["source_ids"]:
                _error(
                    errors,
                    "VISUAL_BLOCK_MISSING_VISUAL_SOURCE",
                    f"{block_path}.source_ids",
                    visual_id,
                )
            if section["id"] not in visual["section_ids"]:
                _error(
                    errors,
                    "VISUAL_BLOCK_SECTION_MISMATCH",
                    f"{block_path}.visual_source_id",
                    (
                        f"{visual_id} is not selected for "
                        f"{section['id']}"
                    ),
                )
            element = content_by_id.get(visual_id)
            if (
                element is not None
                and element["source_type"] not in {"figure", "table"}
            ):
                _error(
                    errors,
                    "CAPTION_SOURCE_TYPE",
                    f"{block_path}.visual_source_id",
                    element["source_type"],
                )

    for duplicate in _duplicates(captioned_visuals):
        _error(
            errors,
            "DUPLICATE_VISUAL_CAPTION",
            "$.sections[*].content_blocks",
            duplicate,
        )
    for visual_id in sorted(
        set(selected_visuals) - set(captioned_visuals)
    ):
        _error(
            errors,
            "MISSING_VISUAL_CAPTION",
            "$.sections[*].content_blocks",
            visual_id,
        )

    visuals_by_section: dict[str, set[str]] = {
        section["id"]: set() for section in narrative_sections
    }
    for visual in narrative["visual_story"]:
        for section_id in visual["section_ids"]:
            if section_id in visuals_by_section:
                visuals_by_section[section_id].add(visual["source_id"])

    for section_index, section in enumerate(sections):
        narrative_section = narrative_by_section.get(section["id"])
        if narrative_section is None:
            continue
        section_path = f"$.sections[{section_index}]"
        blocks = section["content_blocks"]
        complementary_types = {block["type"] for block in blocks}
        if (
            narrative_section["importance"] in {"essential", "high"}
            and (
                len(blocks) < 2
                or len(complementary_types) < 2
            )
        ):
            _warning(
                warnings,
                "SPARSE_HIGH_IMPORTANCE_SECTION",
                f"{section_path}.content_blocks",
                (
                    f"{section['id']} should use multiple complementary "
                    "grounded block types when sources support them"
                ),
                source_ids=narrative_section["source_ids"],
            )
        if (
            narrative_section["visual_requirement"] == "required"
            and not visuals_by_section[section["id"]]
        ):
            _error(
                errors,
                "REQUIRED_VISUAL_CONTENT_MISSING",
                section_path,
                section["id"],
            )

    if sections and all(
        len(section["content_blocks"]) <= 1 for section in sections
    ):
        _warning(
            warnings,
            "UNIFORMLY_SPARSE_SECTIONS",
            "$.sections",
            (
                "Every section contains only one content block; preserve "
                "grounding but add complementary blocks where supported"
            ),
        )

    return {
        "valid": not errors,
        "counts": {
            "sections": len(sections),
            "content_blocks": len(block_ids),
            "selected_visuals": len(selected_visuals),
            "captioned_visuals": len(set(captioned_visuals)),
            "annotated_visuals": len(set(annotated_visuals)),
        },
        "errors": errors,
        "warnings": warnings,
    }


def content_coverage(
    payload: Mapping[str, Any],
    *,
    narrative: Mapping[str, Any],
) -> dict[str, Any]:
    sections = payload["sections"]
    blocks = [
        block
        for section in sections
        for block in section["content_blocks"]
    ]
    captions = [
        block["visual_source_id"]
        for block in blocks
        if block["type"] == "figure_caption"
    ]
    annotations = [
        block["visual_source_id"]
        for block in blocks
        if block["type"] == "figure_annotation"
    ]
    narrative_by_section = {
        section["id"]: section for section in narrative["sections"]
    }
    essential_high_sections = [
        section
        for section in sections
        if narrative_by_section[section["id"]]["importance"]
        in {"essential", "high"}
    ]
    return {
        "section_count": len(sections),
        "content_block_count": len(blocks),
        "block_type_counts": {
            block_type: sum(
                block["type"] == block_type for block in blocks
            )
            for block_type in CONTENT_BLOCK_TYPES
        },
        "selected_visual_count": len(narrative["visual_story"]),
        "figure_caption_count": len(captions),
        "figure_annotation_count": len(annotations),
        "captioned_visual_count": len(set(captions)),
        "essential_high_section_count": len(essential_high_sections),
        "enriched_essential_high_section_count": sum(
            len(section["content_blocks"]) >= 2
            and len(
                {
                    block["type"]
                    for block in section["content_blocks"]
                }
            )
            >= 2
            for section in essential_high_sections
        ),
        "uniformly_sparse_section_count": sum(
            len(section["content_blocks"]) <= 1
            for section in sections
        ),
        "grounded_title_ratio": _ratio(
            bool(section["title_source_ids"]) for section in sections
        ),
        "grounded_block_ratio": _ratio(
            bool(block["source_ids"]) for block in blocks
        ),
    }


def validate_poster_content(
    content: dict[str, Any],
    *,
    semantic: dict[str, Any],
    narrative: dict[str, Any],
    semantic_path: str | Path | None,
    narrative_path: str | Path | None,
    schema: dict[str, Any],
) -> dict[str, Any]:
    """Validate the final content artifact and both input identities."""
    errors = validation_errors(content, schema)
    warnings: list[dict[str, Any]] = []
    if errors:
        return {
            "valid": False,
            "schema_version": content.get("schema_version"),
            "document_id": content.get("document_id"),
            "input_hashes_checked": False,
            "errors": errors,
            "warnings": warnings,
        }

    for label, value in (
        ("semantic", semantic),
        ("narrative", narrative),
    ):
        if content["document_id"] != value["document_id"]:
            _error(
                errors,
                "DOCUMENT_ID_MISMATCH",
                "$.document_id",
                f"{label}: expected {value['document_id']}",
            )

    identity = content["poster_identity"]
    expected_identity = poster_identity_from_semantic(semantic)
    for field in (
        "source_title",
        "authors",
        "affiliations",
        "source_refs",
    ):
        if identity[field] != expected_identity[field]:
            _error(
                errors,
                f"POSTER_IDENTITY_{field.upper()}_MISMATCH",
                f"$.poster_identity.{field}",
                "must exactly match immutable semantic metadata",
            )
    if identity["display_title"] != identity["source_title"]:
        _error(
            errors,
            "POSTER_IDENTITY_DISPLAY_TITLE_MISMATCH",
            "$.poster_identity.display_title",
            "default display_title must exactly equal source_title",
        )

    source = content["source"]
    if source["semantic_schema_version"] != semantic["schema_version"]:
        _error(
            errors,
            "SEMANTIC_SCHEMA_VERSION_MISMATCH",
            "$.source.semantic_schema_version",
            f"expected {semantic['schema_version']}",
        )
    if (
        source["poster_narrative_schema_version"]
        != narrative["schema_version"]
    ):
        _error(
            errors,
            "NARRATIVE_SCHEMA_VERSION_MISMATCH",
            "$.source.poster_narrative_schema_version",
            f"expected {narrative['schema_version']}",
        )

    checked_input_count = 0
    for path, path_field, hash_field, label in (
        (
            semantic_path,
            "semantic_representation_path",
            "semantic_representation_sha256",
            "SEMANTIC",
        ),
        (
            narrative_path,
            "poster_narrative_path",
            "poster_narrative_sha256",
            "NARRATIVE",
        ),
    ):
        if path is None:
            continue
        checked_input_count += 1
        resolved = Path(path).expanduser().resolve()
        expected_hash = file_sha256(resolved)
        if source[hash_field] != expected_hash:
            _error(
                errors,
                f"{label}_HASH_MISMATCH",
                f"$.source.{hash_field}",
                f"expected {expected_hash}",
            )
        if source[path_field] != resolved.name:
            _error(
                errors,
                f"{label}_PATH_MISMATCH",
                f"$.source.{path_field}",
                f"expected {resolved.name}",
            )

    payload = _payload_from_artifact(content)
    payload_report = validate_content_payload(
        payload,
        semantic=semantic,
        narrative=narrative,
        validate_schema=False,
    )
    errors.extend(payload_report["errors"])
    warnings.extend(payload_report["warnings"])

    expected_coverage = content_coverage(
        payload,
        narrative=narrative,
    )
    if content["quality"]["coverage"] != expected_coverage:
        _error(
            errors,
            "COVERAGE_MISMATCH",
            "$.quality.coverage",
            f"expected {expected_coverage}",
        )

    artifact_warning_codes = {
        value["code"] for value in content["quality"]["warnings"]
    }
    for code in poster_identity_warning_codes(expected_identity):
        _warning(
            warnings,
            code,
            "$.poster_identity",
            "poster identity metadata is incomplete; no values were invented",
        )
        if code not in artifact_warning_codes:
            _error(
                errors,
                "MISSING_QUALITY_WARNING",
                "$.quality.warnings",
                code,
            )
    for warning in payload_report["warnings"]:
        if warning["code"] not in artifact_warning_codes:
            _error(
                errors,
                "MISSING_QUALITY_WARNING",
                "$.quality.warnings",
                warning["code"],
            )

    expected_status = (
        "degraded" if content["quality"]["warnings"] else "complete"
    )
    if content["quality"]["status"] != expected_status:
        _error(
            errors,
            "QUALITY_STATUS_MISMATCH",
            "$.quality.status",
            f"expected {expected_status}",
        )

    return {
        "valid": not errors,
        "schema_version": content["schema_version"],
        "document_id": content["document_id"],
        "counts": payload_report.get("counts", {}),
        "input_hashes_checked": checked_input_count == 2,
        "errors": errors,
        "warnings": warnings,
    }


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Validate poster_content.json, both upstream identities, section "
            "coverage, visual captions, and semantic source grounding."
        )
    )
    parser.add_argument("poster_content", type=Path)
    parser.add_argument("--narrative", type=Path)
    parser.add_argument("--semantic", type=Path)
    parser.add_argument(
        "--schema",
        type=Path,
        default=DEFAULT_CONTENT_SCHEMA,
    )
    parser.add_argument(
        "--narrative-schema",
        type=Path,
        default=DEFAULT_NARRATIVE_SCHEMA,
    )
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--skip-source", action="store_true")
    parser.add_argument("--skip-assets", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_argument_parser().parse_args(argv)
    content_path = args.poster_content.expanduser().resolve()
    report_path = (
        args.output.expanduser().resolve()
        if args.output
        else content_path.parent / "poster_content_validation_report.json"
    )
    try:
        content = load_json_object(content_path)
        schema = content_schema(args.schema)
        structural_errors = validation_errors(content, schema)
        if structural_errors:
            report = {
                "valid": False,
                "schema_version": content.get("schema_version"),
                "document_id": content.get("document_id"),
                "input_hashes_checked": False,
                "errors": structural_errors,
                "warnings": [],
            }
            write_json_atomic(report_path, report)
            print(str(report_path))
            return 1
        semantic_path = (
            args.semantic.expanduser().resolve()
            if args.semantic
            else safe_local_path(
                content["source"]["semantic_representation_path"],
                base_dir=content_path.parent,
            )
        )
        narrative_path = (
            args.narrative.expanduser().resolve()
            if args.narrative
            else safe_local_path(
                content["source"]["poster_narrative_path"],
                base_dir=content_path.parent,
            )
        )
        if semantic_path is None or narrative_path is None:
            raise Module3Error("Unsafe upstream artifact path")
        semantic, _ = load_validated_semantic(
            semantic_path,
            check_source=not args.skip_source,
            check_assets=not args.skip_assets,
        )
        narrative, _ = load_validated_narrative(
            narrative_path,
            semantic=semantic,
            semantic_path=semantic_path,
            schema_path=args.narrative_schema,
        )
        report = validate_poster_content(
            content,
            semantic=semantic,
            narrative=narrative,
            semantic_path=semantic_path,
            narrative_path=narrative_path,
            schema=schema,
        )
        write_json_atomic(report_path, report)
    except (KeyError, Module3Error, OSError, ValueError) as exc:
        print(f"paper2poster content validation: {exc}", file=sys.stderr)
        return 2
    print(str(report_path))
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
