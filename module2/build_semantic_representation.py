#!/usr/bin/env python3
"""Assemble Agent-authored Module 2 stages into the final semantic artifact."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any, Mapping


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module2.common import (  # noqa: E402
    DEFAULT_PAPER_SCHEMA,
    DEFAULT_SEMANTIC_SCHEMA,
    MODULE2_SCHEMA_VERSION,
    Module2Error,
    file_sha256,
    load_json_object,
    load_saved_stage,
    load_validated_paper,
    require_known_sources,
    require_valid,
    semantic_schema,
    source_index,
    source_records,
    stage_schema,
    utc_now,
    visual_response_path,
    workspace_path,
    write_json_atomic,
)
from module2.validate_semantic import (  # noqa: E402
    validate_semantic_representation,
)


def _load_visual_responses(
    paper: dict[str, Any],
    *,
    workspace: Path,
    schema_path: Path,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    figures: list[dict[str, Any]] = []
    tables: list[dict[str, Any]] = []
    for figure in paper["figures"]:
        source_id = figure["asset_id"]
        path = visual_response_path(workspace, "figures", source_id)
        if not path.is_file():
            raise Module2Error(f"Missing saved figure response: {path}")
        value = load_json_object(path)
        require_valid(
            value,
            stage_schema("figure", schema_path=schema_path),
            label=f"figure response {source_id}",
        )
        if value["source_id"] != source_id:
            raise Module2Error(
                f"Figure response path and source ID disagree: {path}"
            )
        figures.append(value)
    for table in paper["tables"]:
        source_id = table["asset_id"]
        path = visual_response_path(workspace, "tables", source_id)
        if not path.is_file():
            raise Module2Error(f"Missing saved table response: {path}")
        value = load_json_object(path)
        require_valid(
            value,
            stage_schema("table", schema_path=schema_path),
            label=f"table response {source_id}",
        )
        if value["source_id"] != source_id:
            raise Module2Error(
                f"Table response path and source ID disagree: {path}"
            )
        tables.append(value)
    return figures, tables


def _input_warning(value: Any) -> dict[str, Any]:
    if isinstance(value, Mapping):
        code = value.get("code")
        if not isinstance(code, str) or not code:
            code = "INPUT_WARNING"
        message = value.get("message")
        if not isinstance(message, str) or not message:
            message = json.dumps(value, ensure_ascii=False, sort_keys=True)
    else:
        code = str(value)
        message = str(value)
    normalized = "".join(
        character if character.isalnum() else "_" for character in code.upper()
    ).strip("_")
    if not normalized or not normalized[0].isalpha():
        normalized = f"INPUT_{normalized or 'WARNING'}"
    return {
        "code": normalized,
        "severity": "warning",
        "message": message,
        "source_ids": [],
    }


def _ratio(values: list[bool]) -> float:
    if not values:
        return 1.0
    return round(sum(values) / len(values), 6)


def _counts(records: list[dict[str, Any]]) -> dict[str, int]:
    result = {
        "paragraph": 0,
        "figure": 0,
        "table": 0,
        "equation": 0,
    }
    for record in records:
        result[record["source_type"]] += 1
    return result


def assemble(
    representation: Path,
    *,
    workspace: Path,
    semantic_schema_path: Path,
    paper_schema_path: Path,
    output_path: Path,
    check_assets: bool,
    skill_version: str,
    taxonomy_version: str,
    importance_policy_version: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    if output_path.parent.resolve() != representation.parent.resolve():
        raise Module2Error(
            "semantic_representation.json must be written next to "
            "paper_representation.json so all source and asset paths remain "
            "safe relative paths"
        )

    paper, input_report = load_validated_paper(
        representation,
        schema_path=paper_schema_path,
        check_assets=check_assets,
    )
    story = load_saved_stage(
        workspace,
        "story",
        schema_path=semantic_schema_path,
    )
    contributions = load_saved_stage(
        workspace,
        "contributions",
        schema_path=semantic_schema_path,
    )
    evidence_output = load_saved_stage(
        workspace,
        "evidence",
        schema_path=semantic_schema_path,
    )
    figure_outputs, table_outputs = _load_visual_responses(
        paper,
        workspace=workspace,
        schema_path=semantic_schema_path,
    )

    sources = source_index(paper, paper_dir=representation.parent)
    for label, value in (
        ("story", story),
        ("contributions", contributions),
        ("evidence", evidence_output),
        ("figure analyses", figure_outputs),
        ("table analyses", table_outputs),
    ):
        require_known_sources(value, sources, label=label)

    analyses: dict[str, dict[str, Any]] = {}

    def add_analysis(source_id: str, analysis: dict[str, Any]) -> None:
        if source_id in analyses:
            raise Module2Error(
                f"Duplicate semantic analysis for source {source_id}"
            )
        analyses[source_id] = analysis

    for value in story["content_analyses"]:
        source_id = value["source_id"]
        if sources[source_id]["source_type"] not in {
            "paragraph",
            "equation",
        }:
            raise Module2Error(
                "Story content analysis may only target paragraph/equation "
                f"sources: {source_id}"
            )
        add_analysis(source_id, value["analysis"])
    for value in figure_outputs:
        add_analysis(value["source_id"], value["analysis"])
    for value in table_outputs:
        add_analysis(value["source_id"], value["analysis"])

    missing_visuals = sorted(
        source_id
        for source_id, record in sources.items()
        if record["source_type"] in {"figure", "table", "equation"}
        and source_id not in analyses
    )
    if missing_visuals:
        raise Module2Error(
            "Missing semantic analysis for visual source(s): "
            + ", ".join(missing_visuals)
        )

    content_elements: list[dict[str, Any]] = []
    for record in source_records(paper, paper_dir=representation.parent):
        source_id = record["source_id"]
        analysis = analyses.get(source_id)
        if analysis is None:
            continue
        content_elements.append(
            {
                "source_id": source_id,
                "source_type": record["source_type"],
                "source_payload": record["source_payload"],
                **analysis,
            }
        )

    evidence_map = evidence_output["evidence_map"]
    story_items = [
        item
        for slot in story["paper_story"].values()
        for item in slot["items"]
    ]
    claims = evidence_map["claims"]
    all_records = source_records(paper, paper_dir=representation.parent)
    input_counts = _counts(all_records)
    represented_counts = _counts(content_elements)

    warnings = [_input_warning(value) for value in input_report["warnings"]]
    if not check_assets:
        warnings.append(
            {
                "code": "ASSET_INTEGRITY_NOT_CHECKED",
                "severity": "warning",
                "message": "Module 1 and semantic assets were not checked",
                "source_ids": [],
            }
        )
    status = "degraded" if warnings else "complete"

    semantic = {
        "artifact_type": "paper2poster.semantic_representation",
        "schema_version": MODULE2_SCHEMA_VERSION,
        "document_id": paper["document_id"],
        "source": {
            "representation_path": representation.name,
            "representation_sha256": file_sha256(representation),
            "representation_schema_version": paper["schema_version"],
            "pdf_file_name": paper["source"]["file_name"],
            "pdf_sha256": paper["source"]["sha256"],
            "page_count": paper["source"]["page_count"],
        },
        "provenance": {
            "method": "agent_reasoning",
            "module": "paper_understanding",
            "skill": "paper2poster",
            "skill_version": skill_version,
            "taxonomy_version": taxonomy_version,
            "importance_policy_version": importance_policy_version,
            "generated_at": utc_now(),
        },
        "metadata": {
            "title": paper["metadata"]["title"],
            "authors": paper["metadata"]["authors"],
            "abstract": paper["metadata"]["abstract"],
            "language": story["metadata_enrichment"]["language"],
            "keywords": story["metadata_enrichment"]["keywords"],
        },
        "paper_story": story["paper_story"],
        "contributions": contributions["contributions"],
        "content_elements": content_elements,
        "figure_analysis": [
            value["figure_analysis"] for value in figure_outputs
        ],
        "evidence_map": evidence_map,
        "quality": {
            "status": status,
            "input_validation": {
                "schema_valid": True,
                "document_identity_valid": True,
                "asset_integrity_valid": bool(check_assets),
            },
            "coverage": {
                "input_counts": input_counts,
                "represented_counts": represented_counts,
                "omitted_paragraph_count": (
                    input_counts["paragraph"]
                    - represented_counts["paragraph"]
                ),
                "figure_analysis_count": len(figure_outputs),
                "grounded_story_item_ratio": _ratio(
                    [bool(value["source_ids"]) for value in story_items]
                ),
                "grounded_contribution_ratio": _ratio(
                    [
                        bool(value["source_ids"])
                        for value in contributions["contributions"]
                    ]
                ),
                "grounded_claim_ratio": _ratio(
                    [bool(value["source_ids"]) for value in claims]
                ),
            },
            "warnings": warnings,
        },
    }
    schema = semantic_schema(semantic_schema_path)
    require_valid(
        semantic,
        schema,
        label="semantic representation draft",
    )
    report = validate_semantic_representation(
        semantic,
        schema=schema,
        base_dir=output_path.parent,
        check_source=True,
        check_assets=check_assets,
    )
    return semantic, report


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Assemble validated Agent-authored stage outputs into "
            "semantic_representation.json. No model API is called."
        )
    )
    parser.add_argument("representation", type=Path)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--validation-report", type=Path)
    parser.add_argument(
        "--semantic-schema",
        type=Path,
        default=DEFAULT_SEMANTIC_SCHEMA,
    )
    parser.add_argument(
        "--paper-schema",
        type=Path,
        default=DEFAULT_PAPER_SCHEMA,
    )
    parser.add_argument("--skip-assets", action="store_true")
    parser.add_argument("--skill-version", default="1.0.0")
    parser.add_argument("--taxonomy-version", default="3.0.0")
    parser.add_argument("--importance-policy-version", default="1.0.0")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_argument_parser().parse_args(argv)
    representation = args.representation.expanduser().resolve()
    output_path = (
        args.output.expanduser().resolve()
        if args.output
        else representation.parent / "semantic_representation.json"
    )
    report_path = (
        args.validation_report.expanduser().resolve()
        if args.validation_report
        else output_path.parent / "semantic_validation_report.json"
    )
    try:
        semantic, report = assemble(
            representation,
            workspace=workspace_path(args.workspace),
            semantic_schema_path=args.semantic_schema,
            paper_schema_path=args.paper_schema,
            output_path=output_path,
            check_assets=not args.skip_assets,
            skill_version=args.skill_version,
            taxonomy_version=args.taxonomy_version,
            importance_policy_version=args.importance_policy_version,
        )
        write_json_atomic(output_path, semantic)
        write_json_atomic(report_path, report)
    except (Module2Error, OSError, ValueError) as exc:
        print(f"paper2poster module2 build: {exc}", file=sys.stderr)
        return 2
    print(str(output_path))
    print(str(report_path))
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
