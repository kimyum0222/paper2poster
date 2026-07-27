#!/usr/bin/env python3
"""Validate semantic_representation.json and its semantic graph."""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys
from typing import Any, Iterable, Mapping


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module2.common import (  # noqa: E402
    DEFAULT_SEMANTIC_SCHEMA,
    Module2Error,
    file_sha256,
    load_json_object,
    safe_local_path,
    semantic_schema,
    source_index,
    validation_errors,
    write_json_atomic,
)


SCIENTIFIC_ROLE_COMPATIBILITY = {
    "motivation": {"motivation"},
    "problem": {"problem"},
    "research_gap": {"research_gap"},
    "key_insight": {"key_insight"},
    "method": {"method", "solution"},
    "mechanism": {"method", "key_insight", "solution"},
    "analysis": {"evidence", "result", "comparison", "key_insight"},
    "evidence": {"evidence"},
    "result": {"result", "evidence"},
    "comparison": {"comparison", "evidence", "result"},
    "conclusion": {"impact", "result"},
}

EXPERIMENT_ROLE_CONTENT_TYPES = {
    "main_result": {
        "quantitative_result",
        "qualitative_result",
        "comparison",
        "benchmark_description",
    },
    "ablation": {"ablation"},
    "robustness": {"quantitative_result", "comparison", "ablation"},
    "qualitative": {
        "qualitative_result",
        "case_study",
        "benchmark_description",
    },
    "benchmark": {
        "benchmark_description",
        "quantitative_result",
        "comparison",
    },
    "error_analysis": {
        "quantitative_result",
        "qualitative_result",
        "case_study",
    },
    "dataset_statistics": {
        "dataset_description",
        "quantitative_result",
    },
}

COMMUNICATION_ROLE_COMPATIBILITY = {
    "explain_problem": {
        "motivation",
        "problem",
        "research_gap",
        "background",
        "limitation",
    },
    "explain_method": {
        "key_insight",
        "solution",
        "method",
        "contribution",
    },
    "explain_algorithm": {
        "key_insight",
        "solution",
        "method",
    },
    "show_evidence": {
        "evidence",
        "result",
        "comparison",
        "impact",
    },
    "highlight_result": {
        "evidence",
        "result",
        "impact",
        "contribution",
    },
    "compare_baseline": {
        "evidence",
        "result",
        "comparison",
    },
    "illustrate_example": {
        "motivation",
        "problem",
        "key_insight",
        "solution",
        "method",
        "evidence",
        "result",
        "impact",
        "comparison",
        "background",
        "other",
    },
}

FORBIDDEN_PRESENTATION_FIELD_TOKENS = {
    "poster",
    "layout",
    "render",
    "rendered",
    "rendering",
    "font",
    "typography",
    "column",
    "columns",
    "coordinate",
    "coordinates",
    "placement",
    "position",
    "positioning",
    "template",
    "canvas",
    "crop",
    "cropping",
    "redraw",
    "sizing",
}

FORBIDDEN_PRESENTATION_FIELDS = {
    "bbox",
    "x",
    "x0",
    "x1",
    "y",
    "y0",
    "y1",
    "fontsize",
    "font_size",
    "section_size",
    "section_width",
    "section_height",
    "section_dimensions",
    "section_order",
    "section_structure",
    "text_length",
    "copy_length",
    "word_count",
    "word_limit",
    "character_limit",
    "final_text",
    "final_copy",
    "final_structure",
    "preferred_form",
    "poster_candidate",
    "poster_usage",
}


def _error(
    errors: list[dict[str, str]],
    code: str,
    path: str,
    message: str,
) -> None:
    errors.append({"code": code, "path": path, "message": message})


def _warning(
    warnings: list[dict[str, str]],
    code: str,
    path: str,
    message: str,
) -> None:
    warnings.append({"code": code, "path": path, "message": message})


def _duplicates(values: Iterable[str]) -> list[str]:
    counts = Counter(values)
    return sorted(value for value, count in counts.items() if count > 1)


def _validate_references(
    values: Iterable[str],
    known: set[str],
    *,
    path: str,
    kind: str,
    errors: list[dict[str, str]],
) -> None:
    unknown = sorted(set(values) - known)
    for value in unknown:
        _error(
            errors,
            f"UNKNOWN_{kind.upper()}_REF",
            path,
            value,
        )


def _walk(value: Any, path: str = "$") -> Iterable[tuple[str, Any]]:
    yield path, value
    if isinstance(value, Mapping):
        for key, child in value.items():
            yield from _walk(child, f"{path}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from _walk(child, f"{path}[{index}]")


def _normalized_field_name(value: str) -> str:
    characters: list[str] = []
    for index, character in enumerate(value):
        if (
            character.isupper()
            and index > 0
            and value[index - 1].isalnum()
            and not value[index - 1].isupper()
        ):
            characters.append("_")
        characters.append(
            character.lower() if character.isalnum() else "_"
        )
    return "".join(characters).strip("_")


def _presentation_boundary_errors(
    semantic: Mapping[str, Any],
) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    for path, value in _walk(semantic):
        if not isinstance(value, Mapping):
            continue
        for key in value:
            normalized = _normalized_field_name(str(key))
            tokens = set(normalized.split("_"))
            collapsed = normalized.replace("_", "")
            forbidden = (
                normalized in FORBIDDEN_PRESENTATION_FIELDS
                or collapsed in FORBIDDEN_PRESENTATION_FIELDS
                or bool(tokens & FORBIDDEN_PRESENTATION_FIELD_TOKENS)
            )
            if not forbidden:
                continue
            _error(
                errors,
                "MODULE_BOUNDARY_VIOLATION",
                f"{path}.{key}",
                (
                    f"Field {key!r} belongs to Poster Planning/rendering, "
                    "not Module 2 semantic understanding"
                ),
            )
    return errors


def _importance_level(score: float) -> str:
    if score >= 0.80:
        return "essential"
    if score >= 0.65:
        return "high"
    if score >= 0.45:
        return "medium"
    if score >= 0.25:
        return "low"
    return "exclude"


def _ratio(values: Iterable[bool]) -> float:
    items = list(values)
    if not items:
        return 1.0
    return round(sum(items) / len(items), 6)


def _story_items(semantic: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [
        item
        for slot in semantic["paper_story"].values()
        for item in slot["items"]
    ]


def _content_counts(
    content_elements: Iterable[Mapping[str, Any]],
) -> dict[str, int]:
    counts = {
        "paragraph": 0,
        "figure": 0,
        "table": 0,
        "equation": 0,
    }
    for element in content_elements:
        counts[element["source_type"]] += 1
    return counts


def _check_asset(
    asset: Mapping[str, Any] | None,
    *,
    path: str,
    base_dir: Path,
    check_assets: bool,
    errors: list[dict[str, str]],
    warnings: list[dict[str, str]],
) -> bool:
    if asset is None:
        _warning(
            warnings,
            "MISSING_ASSET_REFERENCE",
            path,
            "Visual source has no reusable local asset",
        )
        return False
    local_path = safe_local_path(asset["path"], base_dir=base_dir)
    if local_path is None:
        _error(
            errors,
            "UNSAFE_ASSET_PATH",
            f"{path}.path",
            asset["path"],
        )
        return False
    if not check_assets:
        return False
    if not local_path.is_file():
        _error(
            errors,
            "MISSING_ASSET",
            f"{path}.path",
            asset["path"],
        )
        return False
    valid = True
    if file_sha256(local_path) != asset["sha256"]:
        _error(
            errors,
            "ASSET_HASH_MISMATCH",
            f"{path}.sha256",
            asset["path"],
        )
        valid = False
    try:
        import fitz

        pixmap = fitz.Pixmap(str(local_path))
        dimensions = (pixmap.width, pixmap.height)
    except Exception as exc:
        _error(
            errors,
            "ASSET_IMAGE_INVALID",
            path,
            str(exc),
        )
        return False
    if dimensions != (asset["width_px"], asset["height_px"]):
        _error(
            errors,
            "ASSET_DIMENSION_MISMATCH",
            path,
            f"expected {dimensions}, declared "
            f"{(asset['width_px'], asset['height_px'])}",
        )
        valid = False
    return valid


def validate_semantic_representation(
    semantic: dict[str, Any],
    *,
    schema: dict[str, Any],
    base_dir: str | Path,
    check_source: bool = True,
    check_assets: bool = True,
) -> dict[str, Any]:
    """Return a machine-readable schema and semantic validation report."""
    errors = _presentation_boundary_errors(semantic)
    errors.extend(validation_errors(semantic, schema))
    warnings: list[dict[str, str]] = []
    if errors:
        return {
            "valid": False,
            "schema_version": semantic.get("schema_version"),
            "document_id": semantic.get("document_id"),
            "source_checked": False,
            "assets_checked": False,
            "errors": errors,
            "warnings": warnings,
        }

    base_path = Path(base_dir).expanduser().resolve()
    if semantic["document_id"] != f"sha256:{semantic['source']['pdf_sha256']}":
        _error(
            errors,
            "DOCUMENT_ID_MISMATCH",
            "$.document_id",
            "document_id must be derived from source.pdf_sha256",
        )

    content_elements = semantic["content_elements"]
    source_ids = [element["source_id"] for element in content_elements]
    for duplicate in _duplicates(source_ids):
        _error(
            errors,
            "DUPLICATE_SOURCE_ID",
            "$.content_elements",
            duplicate,
        )
    known_sources = set(source_ids)
    content_by_id = {
        element["source_id"]: element for element in content_elements
    }

    claims = semantic["evidence_map"]["claims"]
    evidence = semantic["evidence_map"]["evidence"]
    links = semantic["evidence_map"]["links"]
    claim_ids = [claim["claim_id"] for claim in claims]
    evidence_ids = [item["evidence_id"] for item in evidence]
    link_ids = [link["link_id"] for link in links]
    for values, code, path in (
        (claim_ids, "DUPLICATE_CLAIM_ID", "$.evidence_map.claims"),
        (
            evidence_ids,
            "DUPLICATE_EVIDENCE_ID",
            "$.evidence_map.evidence",
        ),
        (link_ids, "DUPLICATE_LINK_ID", "$.evidence_map.links"),
    ):
        for duplicate in _duplicates(values):
            _error(errors, code, path, duplicate)
    known_claims = set(claim_ids)
    known_evidence = set(evidence_ids)

    story_items = _story_items(semantic)
    for index, item in enumerate(story_items):
        _validate_references(
            item["source_ids"],
            known_sources,
            path=f"$.paper_story.*.items[{index}].source_ids",
            kind="source",
            errors=errors,
        )
        _validate_references(
            item["claim_ids"],
            known_claims,
            path=f"$.paper_story.*.items[{index}].claim_ids",
            kind="claim",
            errors=errors,
        )

    for index, contribution in enumerate(semantic["contributions"]):
        _validate_references(
            contribution["source_ids"],
            known_sources,
            path=f"$.contributions[{index}].source_ids",
            kind="source",
            errors=errors,
        )
        _validate_references(
            contribution["claim_ids"],
            known_claims,
            path=f"$.contributions[{index}].claim_ids",
            kind="claim",
            errors=errors,
        )

    for index, element in enumerate(content_elements):
        _validate_references(
            element["claim_ids"],
            known_claims,
            path=f"$.content_elements[{index}].claim_ids",
            kind="claim",
            errors=errors,
        )
        _validate_references(
            element["evidence_ids"],
            known_evidence,
            path=f"$.content_elements[{index}].evidence_ids",
            kind="evidence",
            errors=errors,
        )
        if element["source_type"] in {"figure", "table"}:
            element_roles = {
                element["semantic_role"]["primary"],
                *element["semantic_role"]["secondary"],
            }
            communication_role = element["communication_role"]
            compatible_roles = COMMUNICATION_ROLE_COMPATIBILITY[
                communication_role
            ]
            if not element_roles & compatible_roles:
                _error(
                    errors,
                    "COMMUNICATION_ROLE_SEMANTIC_MISMATCH",
                    f"$.content_elements[{index}].communication_role",
                    (
                        f"{element['source_id']}: communication role "
                        f"{communication_role} is incompatible with semantic "
                        f"roles {sorted(element_roles)}"
                    ),
                )

    for index, claim in enumerate(claims):
        _validate_references(
            claim["source_ids"],
            known_sources,
            path=f"$.evidence_map.claims[{index}].source_ids",
            kind="source",
            errors=errors,
        )

    for index, item in enumerate(evidence):
        _validate_references(
            item["source_ids"],
            known_sources,
            path=f"$.evidence_map.evidence[{index}].source_ids",
            kind="source",
            errors=errors,
        )

    links_by_claim: dict[str, list[dict[str, Any]]] = {}
    for index, link in enumerate(links):
        _validate_references(
            [link["claim_id"]],
            known_claims,
            path=f"$.evidence_map.links[{index}].claim_id",
            kind="claim",
            errors=errors,
        )
        _validate_references(
            [link["evidence_id"]],
            known_evidence,
            path=f"$.evidence_map.links[{index}].evidence_id",
            kind="evidence",
            errors=errors,
        )
        links_by_claim.setdefault(link["claim_id"], []).append(link)

    for index, claim in enumerate(claims):
        claim_links = links_by_claim.get(claim["claim_id"], [])
        supporting = [
            link
            for link in claim_links
            if link["relation"] in {"supports", "partially_supports"}
        ]
        if claim["support_status"] == "supported" and not any(
            link["relation"] == "supports" for link in claim_links
        ):
            _error(
                errors,
                "SUPPORTED_CLAIM_WITHOUT_SUPPORT",
                f"$.evidence_map.claims[{index}].support_status",
                claim["claim_id"],
            )
        if (
            claim["support_status"] == "partially_supported"
            and not supporting
        ):
            _error(
                errors,
                "PARTIAL_CLAIM_WITHOUT_SUPPORT",
                f"$.evidence_map.claims[{index}].support_status",
                claim["claim_id"],
            )
        if claim["support_status"] == "unsupported" and supporting:
            _error(
                errors,
                "UNSUPPORTED_CLAIM_HAS_SUPPORT",
                f"$.evidence_map.claims[{index}].support_status",
                claim["claim_id"],
            )

    figure_elements = {
        element["source_id"]: element
        for element in content_elements
        if element["source_type"] == "figure"
    }
    figure_analyses = semantic["figure_analysis"]
    figure_analysis_ids = [
        analysis["source_id"] for analysis in figure_analyses
    ]
    for duplicate in _duplicates(figure_analysis_ids):
        _error(
            errors,
            "DUPLICATE_FIGURE_ANALYSIS",
            "$.figure_analysis",
            duplicate,
        )
    if set(figure_analysis_ids) != set(figure_elements):
        missing = sorted(set(figure_elements) - set(figure_analysis_ids))
        extra = sorted(set(figure_analysis_ids) - set(figure_elements))
        if missing:
            _error(
                errors,
                "MISSING_FIGURE_ANALYSIS",
                "$.figure_analysis",
                ", ".join(missing),
            )
        if extra:
            _error(
                errors,
                "ORPHAN_FIGURE_ANALYSIS",
                "$.figure_analysis",
                ", ".join(extra),
            )

    for index, analysis in enumerate(figure_analyses):
        element = figure_elements.get(analysis["source_id"])
        if element is None:
            continue
        element_roles = {
            element["semantic_role"]["primary"],
            *element["semantic_role"]["secondary"],
        }
        compatible_roles = SCIENTIFIC_ROLE_COMPATIBILITY[
            analysis["scientific_role"]
        ]
        if not element_roles & compatible_roles:
            _error(
                errors,
                "FIGURE_SCIENTIFIC_ROLE_MISMATCH",
                f"$.figure_analysis[{index}].scientific_role",
                (
                    f"{analysis['source_id']}: scientific role "
                    f"{analysis['scientific_role']} is incompatible with "
                    f"content semantic roles {sorted(element_roles)}"
                ),
            )
        experiment_role = analysis["experiment_role"]
        content_type = element["content_type"]
        if (
            experiment_role is not None
            and content_type
            not in EXPERIMENT_ROLE_CONTENT_TYPES[experiment_role]
        ):
            _error(
                errors,
                "EXPERIMENT_ROLE_CONTENT_MISMATCH",
                f"$.figure_analysis[{index}].experiment_role",
                (
                    f"{analysis['source_id']}: experiment role "
                    f"{experiment_role} is incompatible with content type "
                    f"{content_type}"
                ),
            )
        if content_type == "ablation" and experiment_role != "ablation":
            _error(
                errors,
                "ABLATION_EXPERIMENT_ROLE_REQUIRED",
                f"$.figure_analysis[{index}].experiment_role",
                (
                    f"{analysis['source_id']}: ablation content requires "
                    "experiment_role=ablation"
                ),
            )
        if analysis["audience_question"] != element["audience_question"]:
            _error(
                errors,
                "FIGURE_AUDIENCE_QUESTION_MISMATCH",
                f"$.figure_analysis[{index}].audience_question",
                analysis["source_id"],
            )
        if analysis["communication_role"] != element["communication_role"]:
            _error(
                errors,
                "FIGURE_COMMUNICATION_ROLE_MISMATCH",
                f"$.figure_analysis[{index}].communication_role",
                analysis["source_id"],
            )
        if analysis["claim_ids"] != element["claim_ids"]:
            _error(
                errors,
                "FIGURE_CLAIM_LINK_MISMATCH",
                f"$.figure_analysis[{index}].claim_ids",
                analysis["source_id"],
            )
        if analysis["evidence_ids"] != element["evidence_ids"]:
            _error(
                errors,
                "FIGURE_EVIDENCE_LINK_MISMATCH",
                f"$.figure_analysis[{index}].evidence_ids",
                analysis["source_id"],
            )
        _validate_references(
            analysis["claim_ids"],
            known_claims,
            path=f"$.figure_analysis[{index}].claim_ids",
            kind="claim",
            errors=errors,
        )
        _validate_references(
            analysis["evidence_ids"],
            known_evidence,
            path=f"$.figure_analysis[{index}].evidence_ids",
            kind="evidence",
            errors=errors,
        )

    for path, value in _walk(semantic):
        if not isinstance(value, Mapping):
            continue
        if {
            "score",
            "level",
            "rationale",
        }.issubset(value):
            expected = _importance_level(value["score"])
            if value["level"] != expected:
                _error(
                    errors,
                    "IMPORTANCE_LEVEL_MISMATCH",
                    f"{path}.level",
                    f"score {value['score']} requires {expected}",
                )
        if "semantic_role" in value and isinstance(
            value["semantic_role"],
            Mapping,
        ):
            role = value["semantic_role"]
            if role["primary"] in role["secondary"]:
                _error(
                    errors,
                    "DUPLICATE_PRIMARY_ROLE",
                    f"{path}.semantic_role.secondary",
                    role["primary"],
                )
    actual_counts = _content_counts(content_elements)
    coverage = semantic["quality"]["coverage"]
    if coverage["represented_counts"] != actual_counts:
        _error(
            errors,
            "REPRESENTED_COUNT_MISMATCH",
            "$.quality.coverage.represented_counts",
            f"expected {actual_counts}",
        )
    if coverage["figure_analysis_count"] != len(figure_analyses):
        _error(
            errors,
            "FIGURE_ANALYSIS_COUNT_MISMATCH",
            "$.quality.coverage.figure_analysis_count",
            f"expected {len(figure_analyses)}",
        )
    ratios = {
        "grounded_story_item_ratio": _ratio(
            bool(item["source_ids"]) for item in story_items
        ),
        "grounded_contribution_ratio": _ratio(
            bool(item["source_ids"]) for item in semantic["contributions"]
        ),
        "grounded_claim_ratio": _ratio(
            bool(item["source_ids"]) for item in claims
        ),
    }
    for key, expected in ratios.items():
        if abs(coverage[key] - expected) > 0.000001:
            _error(
                errors,
                "GROUNDING_RATIO_MISMATCH",
                f"$.quality.coverage.{key}",
                f"expected {expected}",
            )

    assets_valid = True
    for index, element in enumerate(content_elements):
        if element["source_type"] not in {"figure", "table", "equation"}:
            continue
        valid = _check_asset(
            element["source_payload"]["asset"],
            path=f"$.content_elements[{index}].source_payload.asset",
            base_dir=base_path,
            check_assets=check_assets,
            errors=errors,
            warnings=warnings,
        )
        if element["source_type"] in {"figure", "table"} and not valid:
            assets_valid = False
    if check_assets and (
        semantic["quality"]["input_validation"]["asset_integrity_valid"]
        != assets_valid
    ):
        _error(
            errors,
            "ASSET_QUALITY_FLAG_MISMATCH",
            "$.quality.input_validation.asset_integrity_valid",
            f"expected {assets_valid}",
        )
    if not check_assets:
        _warning(
            warnings,
            "ASSET_INTEGRITY_NOT_CHECKED",
            "$.content_elements",
            "Local visual asset integrity was not checked",
        )

    source_checked = False
    if check_source:
        representation_path = safe_local_path(
            semantic["source"]["representation_path"],
            base_dir=base_path,
        )
        if representation_path is None:
            _error(
                errors,
                "UNSAFE_SOURCE_PATH",
                "$.source.representation_path",
                semantic["source"]["representation_path"],
            )
        elif not representation_path.is_file():
            _error(
                errors,
                "MISSING_SOURCE_REPRESENTATION",
                "$.source.representation_path",
                semantic["source"]["representation_path"],
            )
        else:
            source_checked = True
            if (
                file_sha256(representation_path)
                != semantic["source"]["representation_sha256"]
            ):
                _error(
                    errors,
                    "SOURCE_HASH_MISMATCH",
                    "$.source.representation_sha256",
                    semantic["source"]["representation_path"],
                )
            paper = load_json_object(representation_path)
            if paper.get("document_id") != semantic["document_id"]:
                _error(
                    errors,
                    "SOURCE_DOCUMENT_MISMATCH",
                    "$.source.representation_path",
                    str(paper.get("document_id")),
                )
            expected_source = paper.get("source", {})
            expected_pairs = {
                "representation_schema_version": paper.get("schema_version"),
                "pdf_file_name": expected_source.get("file_name"),
                "pdf_sha256": expected_source.get("sha256"),
                "page_count": expected_source.get("page_count"),
            }
            for key, expected in expected_pairs.items():
                if semantic["source"][key] != expected:
                    _error(
                        errors,
                        "SOURCE_METADATA_MISMATCH",
                        f"$.source.{key}",
                        f"expected {expected!r}",
                    )
            paper_sources = source_index(
                paper,
                paper_dir=representation_path.parent,
            )
            _validate_references(
                source_ids,
                set(paper_sources),
                path="$.content_elements",
                kind="input_source",
                errors=errors,
            )
            for index, element in enumerate(content_elements):
                expected = paper_sources.get(element["source_id"])
                if expected is None:
                    continue
                if element["source_type"] != expected["source_type"]:
                    _error(
                        errors,
                        "SOURCE_TYPE_MISMATCH",
                        f"$.content_elements[{index}].source_type",
                        element["source_id"],
                    )
                if element["source_payload"] != expected["source_payload"]:
                    _error(
                        errors,
                        "SOURCE_PAYLOAD_MISMATCH",
                        f"$.content_elements[{index}].source_payload",
                        element["source_id"],
                    )
            expected_counts = {
                "paragraph": len(
                    [
                        value
                        for value in paper_sources.values()
                        if value["source_type"] == "paragraph"
                    ]
                ),
                "figure": len(paper["figures"]),
                "table": len(paper["tables"]),
                "equation": len(
                    [
                        value
                        for value in paper_sources.values()
                        if value["source_type"] == "equation"
                    ]
                ),
            }
            if coverage["input_counts"] != expected_counts:
                _error(
                    errors,
                    "INPUT_COUNT_MISMATCH",
                    "$.quality.coverage.input_counts",
                    f"expected {expected_counts}",
                )
            expected_omitted = (
                expected_counts["paragraph"] - actual_counts["paragraph"]
            )
            if coverage["omitted_paragraph_count"] != expected_omitted:
                _error(
                    errors,
                    "OMITTED_PARAGRAPH_COUNT_MISMATCH",
                    "$.quality.coverage.omitted_paragraph_count",
                    f"expected {expected_omitted}",
                )
    else:
        _warning(
            warnings,
            "SOURCE_REPRESENTATION_NOT_CHECKED",
            "$.source.representation_path",
            "Source representation identity and payloads were not checked",
        )

    return {
        "valid": not errors,
        "schema_version": semantic["schema_version"],
        "document_id": semantic["document_id"],
        "counts": {
            "content_elements": len(content_elements),
            "claims": len(claims),
            "evidence": len(evidence),
            "links": len(links),
            "figure_analysis": len(figure_analyses),
        },
        "source_checked": source_checked,
        "assets_checked": check_assets,
        "errors": errors,
        "warnings": warnings,
    }


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Validate semantic JSON Schema, source identity, cross-references, "
            "claim-evidence links, Module 2 responsibility boundaries, "
            "importance policy, and local assets."
        )
    )
    parser.add_argument("semantic_representation", type=Path)
    parser.add_argument(
        "--schema",
        type=Path,
        default=DEFAULT_SEMANTIC_SCHEMA,
    )
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--skip-source", action="store_true")
    parser.add_argument("--skip-assets", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_argument_parser().parse_args(argv)
    semantic_path = args.semantic_representation.expanduser().resolve()
    report_path = (
        args.output.expanduser().resolve()
        if args.output
        else semantic_path.parent / "semantic_validation_report.json"
    )
    try:
        semantic = load_json_object(semantic_path)
        report = validate_semantic_representation(
            semantic,
            schema=semantic_schema(args.schema),
            base_dir=semantic_path.parent,
            check_source=not args.skip_source,
            check_assets=not args.skip_assets,
        )
        write_json_atomic(report_path, report)
    except (Module2Error, OSError, ValueError) as exc:
        print(f"paper2poster semantic validation: {exc}", file=sys.stderr)
        return 2
    print(str(report_path))
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
