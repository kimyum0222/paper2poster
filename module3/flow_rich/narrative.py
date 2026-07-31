#!/usr/bin/env python3
"""Prepare, save, build, and validate Flow-rich Narrative artifacts."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Any, Mapping

from module3.common import load_validated_semantic, utc_now
from module3.plan_narrative import _semantic_context

from .common import (
    NARRATIVE_SCHEMA,
    NARRATIVE_SCHEMA_VERSION,
    PROFILE,
    Module3Error,
    file_sha256,
    json_text,
    load_json_object,
    load_saved_response,
    prompt_paths,
    render_prompt,
    response_schema,
    workspace_path,
    write_json_atomic,
    write_text_atomic,
)
from .validation import (
    legacy_narrative_coverage,
    validate_narrative_artifact,
    validate_narrative_payload,
)


STEM = "poster_narrative.flow"


def _quality_warning(value: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "code": str(value["code"]),
        "severity": "warning",
        "message": str(value["message"]),
        "source_ids": list(value.get("source_ids", [])),
    }


def prepare(
    semantic_representation: str | Path,
    *,
    workspace: str | Path,
    check_source: bool = True,
    check_assets: bool = True,
) -> Path:
    semantic_path = Path(semantic_representation).expanduser().resolve()
    semantic, _ = load_validated_semantic(
        semantic_path,
        check_source=check_source,
        check_assets=check_assets,
    )
    context = _semantic_context(semantic, semantic_dir=semantic_path.parent)
    context_path, prompt_path, _ = prompt_paths(workspace, STEM)
    write_json_atomic(context_path, context)
    write_text_atomic(
        prompt_path,
        render_prompt(
            "narrative_planning.md",
            {
                "OUTPUT_SCHEMA_JSON": json_text(
                    response_schema(NARRATIVE_SCHEMA, "narrativePlanningOutput")
                ),
                "SEMANTIC_CONTEXT_JSON": json_text(context),
            },
        ),
    )
    return prompt_path


def save(
    semantic_representation: str | Path,
    *,
    workspace: str | Path,
    response: str | Path,
    check_source: bool = True,
    check_assets: bool = True,
) -> Path:
    semantic_path = Path(semantic_representation).expanduser().resolve()
    semantic, _ = load_validated_semantic(
        semantic_path,
        check_source=check_source,
        check_assets=check_assets,
    )
    value = load_json_object(response)
    report = validate_narrative_payload(value, semantic=semantic)
    if not report["valid"]:
        details = "\n".join(
            f"- {item['path']}: {item['message']}"
            for item in report["errors"][:20]
        )
        raise Module3Error(f"Invalid Flow-rich Narrative response:\n{details}")
    target = prompt_paths(workspace, STEM)[2]
    write_json_atomic(target, value)
    return target


def build(
    semantic_representation: str | Path,
    *,
    workspace: str | Path,
    output: str | Path | None = None,
    validation_report: str | Path | None = None,
    check_source: bool = True,
    check_assets: bool = True,
    skill_version: str = "1.0.0",
) -> tuple[Path, Path, dict[str, Any]]:
    semantic_path = Path(semantic_representation).expanduser().resolve()
    output_path = (
        Path(output).expanduser().resolve()
        if output is not None
        else semantic_path.with_name("poster_narrative.flow.json")
    )
    if output_path.parent != semantic_path.parent:
        raise Module3Error(
            "poster_narrative.flow.json must be written next to the semantic input"
        )
    report_path = (
        Path(validation_report).expanduser().resolve()
        if validation_report is not None
        else output_path.with_name("poster_narrative.flow.validation_report.json")
    )
    semantic, semantic_report = load_validated_semantic(
        semantic_path,
        check_source=check_source,
        check_assets=check_assets,
    )
    response = load_saved_response(
        workspace,
        STEM,
        schema_path=NARRATIVE_SCHEMA,
        definition="narrativePlanningOutput",
    )
    response_report = validate_narrative_payload(response, semantic=semantic)
    if not response_report["valid"]:
        raise Module3Error("Saved Flow-rich Narrative response is invalid")
    warnings = [_quality_warning(item) for item in response_report["warnings"]]
    legacy_payload = {
        "poster_story": response["poster_story"],
        "sections": [
            {key: value for key, value in section.items() if key != "content_intents"}
            for section in response["sections"]
        ],
        "visual_story": response["visual_story"],
    }
    artifact = {
        "artifact_type": "paper2poster.poster_narrative",
        "schema_version": NARRATIVE_SCHEMA_VERSION,
        "profile": PROFILE,
        "document_id": semantic["document_id"],
        "source": {
            "semantic_representation_path": semantic_path.name,
            "semantic_representation_sha256": file_sha256(semantic_path),
            "semantic_schema_version": semantic["schema_version"],
            "document_id": semantic["document_id"],
        },
        "provenance": {
            "method": "agent_reasoning",
            "module": "poster_narrative_flow_rich",
            "skill": "paper2poster",
            "skill_version": skill_version,
            "generated_at": utc_now(),
        },
        **response,
        "quality": {
            "status": "degraded" if warnings else "complete",
            "input_validation": {
                "semantic_schema_valid": True,
                "semantic_graph_valid": True,
                "source_checked": bool(semantic_report["source_checked"]),
                "assets_checked": bool(semantic_report["assets_checked"]),
                "rich_profile_valid": True,
            },
            "coverage": legacy_narrative_coverage(legacy_payload),
            "warnings": warnings,
        },
    }
    report = validate_narrative_artifact(
        artifact, semantic=semantic, semantic_path=semantic_path
    )
    write_json_atomic(output_path, artifact)
    write_json_atomic(report_path, report)
    return output_path, report_path, report


def validate(
    narrative_path: str | Path,
    *,
    semantic_path: str | Path | None = None,
    output: str | Path | None = None,
    check_source: bool = True,
    check_assets: bool = True,
) -> tuple[Path, dict[str, Any]]:
    path = Path(narrative_path).expanduser().resolve()
    artifact = load_json_object(path)
    semantic = (
        Path(semantic_path).expanduser().resolve()
        if semantic_path is not None
        else path.parent / artifact["source"]["semantic_representation_path"]
    )
    semantic_value, _ = load_validated_semantic(
        semantic, check_source=check_source, check_assets=check_assets
    )
    report = validate_narrative_artifact(
        artifact, semantic=semantic_value, semantic_path=semantic
    )
    report_path = (
        Path(output).expanduser().resolve()
        if output is not None
        else path.with_name("poster_narrative.flow.validation_report.json")
    )
    write_json_atomic(report_path, report)
    return report_path, report


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "save", "build"):
        child = commands.add_parser(name)
        child.add_argument("semantic_representation", type=Path)
        child.add_argument("--workspace", type=Path, required=True)
        child.add_argument("--skip-source", action="store_true")
        child.add_argument("--skip-assets", action="store_true")
        if name == "save":
            child.add_argument("--response", type=Path, required=True)
        if name == "build":
            child.add_argument("-o", "--output", type=Path)
            child.add_argument("--validation-report", type=Path)
            child.add_argument("--skill-version", default="1.0.0")
    child = commands.add_parser("validate")
    child.add_argument("poster_narrative", type=Path)
    child.add_argument("--semantic", type=Path)
    child.add_argument("-o", "--output", type=Path)
    child.add_argument("--skip-source", action="store_true")
    child.add_argument("--skip-assets", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "prepare":
            result = prepare(
                args.semantic_representation,
                workspace=args.workspace,
                check_source=not args.skip_source,
                check_assets=not args.skip_assets,
            )
            print(result)
            return 0
        if args.command == "save":
            result = save(
                args.semantic_representation,
                workspace=args.workspace,
                response=args.response,
                check_source=not args.skip_source,
                check_assets=not args.skip_assets,
            )
            print(result)
            return 0
        if args.command == "build":
            output, report_path, report = build(
                args.semantic_representation,
                workspace=args.workspace,
                output=args.output,
                validation_report=args.validation_report,
                check_source=not args.skip_source,
                check_assets=not args.skip_assets,
                skill_version=args.skill_version,
            )
            print(output)
            print(report_path)
            return 0 if report["valid"] else 1
        report_path, report = validate(
            args.poster_narrative,
            semantic_path=args.semantic,
            output=args.output,
            check_source=not args.skip_source,
            check_assets=not args.skip_assets,
        )
        print(report_path)
        return 0 if report["valid"] else 1
    except (KeyError, Module3Error, OSError, ValueError) as exc:
        print(f"paper2poster flow-rich narrative: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
