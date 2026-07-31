#!/usr/bin/env python3
"""Prepare, save, build, and validate Flow-rich Content artifacts."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Any, Mapping

from module3.common import (
    load_validated_semantic,
    poster_identity_from_semantic,
    poster_identity_warning_codes,
    utc_now,
)
from module3.generate_content import _content_context

from .common import (
    CONTENT_SCHEMA,
    CONTENT_SCHEMA_VERSION,
    COVERAGE_SCHEMA,
    NARRATIVE_SCHEMA,
    PROFILE,
    ROLE_BUDGETS,
    Module3Error,
    add_role_budgets,
    file_sha256,
    json_text,
    load_json_object,
    load_saved_response,
    prompt_paths,
    render_prompt,
    response_schema,
    schema,
    validation_errors,
    write_json_atomic,
    write_text_atomic,
)
from .coverage import build_coverage_report
from .validation import (
    legacy_content_coverage,
    validate_content_artifact,
    validate_content_payload,
    validate_narrative_artifact,
)


STEM = "poster_content.flow"


def _warning(value: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "code": str(value["code"]),
        "severity": "warning",
        "message": str(value["message"]),
        "source_ids": list(value.get("source_ids", [])),
    }


def _load_inputs(
    narrative_path: Path,
    semantic_path: Path,
    *,
    check_source: bool,
    check_assets: bool,
) -> tuple[dict[str, Any], dict[str, Any]]:
    semantic, _ = load_validated_semantic(
        semantic_path,
        check_source=check_source,
        check_assets=check_assets,
    )
    narrative = load_json_object(narrative_path)
    report = validate_narrative_artifact(
        narrative, semantic=semantic, semantic_path=semantic_path
    )
    if not report["valid"]:
        raise Module3Error("Input Flow-rich Narrative is invalid")
    return semantic, narrative


def prepare(
    poster_narrative: str | Path,
    semantic_representation: str | Path,
    *,
    workspace: str | Path,
    check_source: bool = True,
    check_assets: bool = True,
) -> Path:
    narrative_path = Path(poster_narrative).expanduser().resolve()
    semantic_path = Path(semantic_representation).expanduser().resolve()
    semantic, narrative = _load_inputs(
        narrative_path,
        semantic_path,
        check_source=check_source,
        check_assets=check_assets,
    )
    context = _content_context(
        semantic, narrative, semantic_dir=semantic_path.parent
    )
    context["poster_narrative"]["content_capabilities"] = narrative[
        "content_capabilities"
    ]
    context_path, prompt_path, _ = prompt_paths(workspace, STEM)
    write_json_atomic(context_path, context)
    write_text_atomic(
        prompt_path,
        render_prompt(
            "content_generation.md",
            {
                "OUTPUT_SCHEMA_JSON": json_text(
                    response_schema(CONTENT_SCHEMA, "contentGenerationOutput")
                ),
                "ROLE_BUDGETS_JSON": json_text(ROLE_BUDGETS),
                "CONTENT_CONTEXT_JSON": json_text(context),
            },
        ),
    )
    return prompt_path


def save(
    poster_narrative: str | Path,
    semantic_representation: str | Path,
    *,
    workspace: str | Path,
    response: str | Path,
    check_source: bool = True,
    check_assets: bool = True,
) -> Path:
    narrative_path = Path(poster_narrative).expanduser().resolve()
    semantic_path = Path(semantic_representation).expanduser().resolve()
    semantic, narrative = _load_inputs(
        narrative_path,
        semantic_path,
        check_source=check_source,
        check_assets=check_assets,
    )
    value = load_json_object(response)
    report = validate_content_payload(
        value, semantic=semantic, narrative=narrative
    )
    if not report["valid"]:
        details = "\n".join(
            f"- {item['path']}: {item['message']}"
            for item in report["errors"][:30]
        )
        raise Module3Error(f"Invalid Flow-rich Content response:\n{details}")
    target = prompt_paths(workspace, STEM)[2]
    write_json_atomic(target, value)
    return target


def build(
    poster_narrative: str | Path,
    semantic_representation: str | Path,
    *,
    workspace: str | Path,
    output: str | Path | None = None,
    validation_report: str | Path | None = None,
    coverage_report: str | Path | None = None,
    check_source: bool = True,
    check_assets: bool = True,
    skill_version: str = "1.0.0",
) -> tuple[Path, Path, Path, dict[str, Any]]:
    narrative_path = Path(poster_narrative).expanduser().resolve()
    semantic_path = Path(semantic_representation).expanduser().resolve()
    output_path = (
        Path(output).expanduser().resolve()
        if output is not None
        else semantic_path.with_name("poster_content.flow.json")
    )
    if output_path.parent != semantic_path.parent or output_path.parent != narrative_path.parent:
        raise Module3Error("Flow-rich Narrative, Content, and semantic input must share one directory")
    report_path = (
        Path(validation_report).expanduser().resolve()
        if validation_report is not None
        else output_path.with_name("poster_content.flow.validation_report.json")
    )
    coverage_path = (
        Path(coverage_report).expanduser().resolve()
        if coverage_report is not None
        else output_path.with_name("poster_content.flow.coverage_report.json")
    )
    semantic, narrative = _load_inputs(
        narrative_path,
        semantic_path,
        check_source=check_source,
        check_assets=check_assets,
    )
    response = load_saved_response(
        workspace,
        STEM,
        schema_path=CONTENT_SCHEMA,
        definition="contentGenerationOutput",
    )
    response_report = validate_content_payload(
        response, semantic=semantic, narrative=narrative
    )
    if not response_report["valid"]:
        raise Module3Error("Saved Flow-rich Content response is invalid")
    payload = add_role_budgets(response)
    warnings = [_warning(item) for item in response_report["warnings"]]
    for code in poster_identity_warning_codes(poster_identity_from_semantic(semantic)):
        if code not in {item["code"] for item in warnings}:
            warnings.append(
                {
                    "code": code,
                    "severity": "warning",
                    "message": "Poster identity metadata is incomplete; no value was invented",
                    "source_ids": [],
                }
            )
    legacy_payload = {
        "language": payload["language"],
        "sections": payload["sections"],
    }
    artifact = {
        "artifact_type": "paper2poster.poster_content",
        "schema_version": CONTENT_SCHEMA_VERSION,
        "profile": PROFILE,
        "document_id": semantic["document_id"],
        "source": {
            "semantic_representation_path": semantic_path.name,
            "semantic_representation_sha256": file_sha256(semantic_path),
            "semantic_schema_version": semantic["schema_version"],
            "poster_narrative_path": narrative_path.name,
            "poster_narrative_sha256": file_sha256(narrative_path),
            "poster_narrative_schema_version": narrative["schema_version"],
            "document_id": semantic["document_id"],
        },
        "provenance": {
            "method": "agent_reasoning",
            "module": "poster_content_flow_rich",
            "skill": "paper2poster",
            "skill_version": skill_version,
            "generated_at": utc_now(),
        },
        "poster_identity": poster_identity_from_semantic(semantic),
        **payload,
        "quality": {
            "status": "degraded" if warnings else "complete",
            "input_validation": {
                "semantic_valid": True,
                "narrative_valid": True,
                "input_hashes_checked": True,
                "rich_profile_valid": True,
            },
            "coverage": legacy_content_coverage(
                legacy_payload, narrative=narrative
            ),
            "warnings": warnings,
        },
    }
    report = validate_content_artifact(
        artifact,
        semantic=semantic,
        narrative=narrative,
        semantic_path=semantic_path,
        narrative_path=narrative_path,
    )
    write_json_atomic(output_path, artifact)
    write_json_atomic(report_path, report)
    coverage = build_coverage_report(
        artifact,
        narrative,
        content_path=output_path,
        validation_report=report,
    )
    coverage_errors = validation_errors(coverage, schema(COVERAGE_SCHEMA))
    if coverage_errors:
        raise Module3Error(f"Generated rich coverage report is invalid: {coverage_errors[0]}")
    write_json_atomic(coverage_path, coverage)
    return output_path, report_path, coverage_path, report


def validate(
    content_path: str | Path,
    *,
    semantic_path: str | Path | None = None,
    narrative_path: str | Path | None = None,
    output: str | Path | None = None,
    check_source: bool = True,
    check_assets: bool = True,
) -> tuple[Path, dict[str, Any]]:
    path = Path(content_path).expanduser().resolve()
    content = load_json_object(path)
    semantic = (
        Path(semantic_path).expanduser().resolve()
        if semantic_path is not None
        else path.parent / content["source"]["semantic_representation_path"]
    )
    narrative = (
        Path(narrative_path).expanduser().resolve()
        if narrative_path is not None
        else path.parent / content["source"]["poster_narrative_path"]
    )
    semantic_value, narrative_value = _load_inputs(
        narrative,
        semantic,
        check_source=check_source,
        check_assets=check_assets,
    )
    report = validate_content_artifact(
        content,
        semantic=semantic_value,
        narrative=narrative_value,
        semantic_path=semantic,
        narrative_path=narrative,
    )
    report_path = (
        Path(output).expanduser().resolve()
        if output is not None
        else path.with_name("poster_content.flow.validation_report.json")
    )
    write_json_atomic(report_path, report)
    return report_path, report


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "save", "build"):
        child = commands.add_parser(name)
        child.add_argument("poster_narrative", type=Path)
        child.add_argument("semantic_representation", type=Path)
        child.add_argument("--workspace", type=Path, required=True)
        child.add_argument("--skip-source", action="store_true")
        child.add_argument("--skip-assets", action="store_true")
        if name == "save":
            child.add_argument("--response", type=Path, required=True)
        if name == "build":
            child.add_argument("-o", "--output", type=Path)
            child.add_argument("--validation-report", type=Path)
            child.add_argument("--coverage-report", type=Path)
            child.add_argument("--skill-version", default="1.0.0")
    child = commands.add_parser("validate")
    child.add_argument("poster_content", type=Path)
    child.add_argument("--semantic", type=Path)
    child.add_argument("--narrative", type=Path)
    child.add_argument("-o", "--output", type=Path)
    child.add_argument("--skip-source", action="store_true")
    child.add_argument("--skip-assets", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "prepare":
            result = prepare(args.poster_narrative, args.semantic_representation, workspace=args.workspace, check_source=not args.skip_source, check_assets=not args.skip_assets)
            print(result)
            return 0
        if args.command == "save":
            result = save(args.poster_narrative, args.semantic_representation, workspace=args.workspace, response=args.response, check_source=not args.skip_source, check_assets=not args.skip_assets)
            print(result)
            return 0
        if args.command == "build":
            content, report_path, coverage_path, report = build(args.poster_narrative, args.semantic_representation, workspace=args.workspace, output=args.output, validation_report=args.validation_report, coverage_report=args.coverage_report, check_source=not args.skip_source, check_assets=not args.skip_assets, skill_version=args.skill_version)
            print(content)
            print(report_path)
            print(coverage_path)
            return 0 if report["valid"] else 1
        report_path, report = validate(args.poster_content, semantic_path=args.semantic, narrative_path=args.narrative, output=args.output, check_source=not args.skip_source, check_assets=not args.skip_assets)
        print(report_path)
        return 0 if report["valid"] else 1
    except (KeyError, Module3Error, OSError, ValueError) as exc:
        print(f"paper2poster flow-rich content: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
