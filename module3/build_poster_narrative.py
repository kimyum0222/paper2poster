#!/usr/bin/env python3
"""Assemble the validated Module 3.1 response into poster_narrative.json."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any, Mapping


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module3.common import (  # noqa: E402
    DEFAULT_NARRATIVE_SCHEMA,
    MODULE3_NARRATIVE_SCHEMA_VERSION,
    Module3Error,
    file_sha256,
    load_saved_narrative_response,
    load_validated_semantic,
    narrative_schema,
    utc_now,
    workspace_path,
    write_json_atomic,
)
from module3.validate_narrative import (  # noqa: E402
    narrative_coverage,
    validate_narrative_payload,
    validate_poster_narrative,
)


def _warning_code(value: Any) -> str:
    if isinstance(value, Mapping):
        raw = value.get("code", "INPUT_WARNING")
    else:
        raw = "INPUT_WARNING"
    normalized = "".join(
        character if str(character).isalnum() else "_"
        for character in str(raw).upper()
    ).strip("_")
    if not normalized or not normalized[0].isalpha():
        normalized = f"INPUT_{normalized or 'WARNING'}"
    return normalized


def _normalize_warning(
    value: Any,
    *,
    default_source_ids: list[str] | None = None,
) -> dict[str, Any]:
    if isinstance(value, Mapping):
        message = value.get("message")
        if not isinstance(message, str) or not message:
            message = json.dumps(value, ensure_ascii=False, sort_keys=True)
        raw_sources = value.get("source_ids", default_source_ids or [])
        source_ids = [
            item for item in raw_sources if isinstance(item, str)
        ]
    else:
        message = str(value)
        source_ids = list(default_source_ids or [])
    return {
        "code": _warning_code(value),
        "severity": "warning",
        "message": message,
        "source_ids": source_ids,
    }


def _unique_warnings(values: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    seen: set[tuple[str, str, tuple[str, ...]]] = set()
    for value in values:
        key = (
            value["code"],
            value["message"],
            tuple(value["source_ids"]),
        )
        if key in seen:
            continue
        seen.add(key)
        result.append(value)
    return result


def assemble(
    semantic_representation: Path,
    *,
    workspace: Path,
    narrative_schema_path: Path,
    output_path: Path,
    check_source: bool,
    check_assets: bool,
    skill_version: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    semantic_path = semantic_representation.expanduser().resolve()
    resolved_output = output_path.expanduser().resolve()
    if resolved_output.parent != semantic_path.parent:
        raise Module3Error(
            "poster_narrative.json must be written next to "
            "semantic_representation.json so its relative input and asset "
            "paths remain safe"
        )

    semantic, input_report = load_validated_semantic(
        semantic_path,
        check_source=check_source,
        check_assets=check_assets,
    )
    response = load_saved_narrative_response(
        workspace,
        schema_path=narrative_schema_path,
    )
    response_report = validate_narrative_payload(
        response,
        semantic=semantic,
        schema_path=narrative_schema_path,
    )
    if not response_report["valid"]:
        details = "\n".join(
            f"- {error['path']}: {error['message']}"
            for error in response_report["errors"][:20]
        )
        raise Module3Error(
            f"Saved poster narrative response is invalid:\n{details}"
        )

    warnings = [
        _normalize_warning(value)
        for value in semantic["quality"]["warnings"]
    ]
    warnings.extend(
        _normalize_warning(value) for value in input_report["warnings"]
    )
    warnings.extend(
        _normalize_warning(
            value,
            default_source_ids=value.get("source_ids", []),
        )
        for value in response_report["warnings"]
    )
    warnings = _unique_warnings(warnings)

    narrative = {
        "artifact_type": "paper2poster.poster_narrative",
        "schema_version": MODULE3_NARRATIVE_SCHEMA_VERSION,
        "document_id": semantic["document_id"],
        "source": {
            "semantic_representation_path": semantic_path.name,
            "semantic_representation_sha256": file_sha256(semantic_path),
            "semantic_schema_version": semantic["schema_version"],
        },
        "provenance": {
            "method": "agent_reasoning",
            "module": "poster_narrative_planning",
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
                "source_checked": bool(input_report["source_checked"]),
                "assets_checked": bool(input_report["assets_checked"]),
            },
            "coverage": narrative_coverage(response),
            "warnings": warnings,
        },
    }
    schema = narrative_schema(narrative_schema_path)
    report = validate_poster_narrative(
        narrative,
        semantic=semantic,
        semantic_path=semantic_path,
        schema=schema,
    )
    return narrative, report


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Build and validate poster_narrative.json from a saved "
            "Agent-authored Module 3.1 response. No model API is called."
        )
    )
    parser.add_argument("semantic_representation", type=Path)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--validation-report", type=Path)
    parser.add_argument(
        "--narrative-schema",
        type=Path,
        default=DEFAULT_NARRATIVE_SCHEMA,
    )
    parser.add_argument("--skip-source", action="store_true")
    parser.add_argument("--skip-assets", action="store_true")
    parser.add_argument("--skill-version", default="1.0.0")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_argument_parser().parse_args(argv)
    semantic_path = args.semantic_representation.expanduser().resolve()
    output_path = (
        args.output.expanduser().resolve()
        if args.output
        else semantic_path.parent / "poster_narrative.json"
    )
    report_path = (
        args.validation_report.expanduser().resolve()
        if args.validation_report
        else output_path.parent
        / "poster_narrative_validation_report.json"
    )
    try:
        narrative, report = assemble(
            semantic_path,
            workspace=workspace_path(args.workspace),
            narrative_schema_path=args.narrative_schema,
            output_path=output_path,
            check_source=not args.skip_source,
            check_assets=not args.skip_assets,
            skill_version=args.skill_version,
        )
        write_json_atomic(output_path, narrative)
        write_json_atomic(report_path, report)
    except (Module3Error, OSError, ValueError) as exc:
        print(f"paper2poster module3 narrative build: {exc}", file=sys.stderr)
        return 2
    print(str(output_path))
    print(str(report_path))
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
