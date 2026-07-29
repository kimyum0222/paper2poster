#!/usr/bin/env python3
"""Assemble the validated Module 3.3 response into poster_spec.json."""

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
    DEFAULT_CONTENT_SCHEMA,
    DEFAULT_NARRATIVE_SCHEMA,
    DEFAULT_SPEC_SCHEMA,
    MODULE3_SPEC_SCHEMA_VERSION,
    Module3Error,
    file_sha256,
    load_saved_spec_response,
    spec_schema,
    utc_now,
    workspace_path,
    write_json_atomic,
)
from module3.build_poster_assets import build_poster_assets  # noqa: E402
from module3.validate_poster_assets import (  # noqa: E402
    DEFAULT_POSTER_ASSETS_SCHEMA,
)
from module3.validate_spec import (  # noqa: E402
    load_layout_inputs,
    spec_coverage,
    validate_poster_spec,
    validate_spec_payload,
)


def _warning_code(value: Any) -> str:
    if isinstance(value, Mapping):
        raw = value.get("code", "INPUT_WARNING")
    else:
        raw = "INPUT_WARNING"
    normalized = "".join(
        character if character.isalnum() else "_"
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
            item
            for item in raw_sources
            if isinstance(item, str)
            and (
                item.startswith("fig-")
                or item.startswith("tbl-")
            )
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
    poster_content: Path,
    *,
    workspace: Path,
    spec_schema_path: Path,
    content_schema_path: Path,
    narrative_schema_path: Path,
    output_path: Path,
    skill_version: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    content_path = poster_content.expanduser().resolve()
    resolved_output = output_path.expanduser().resolve()
    if resolved_output.parent != content_path.parent:
        raise Module3Error(
            "poster_spec.json and poster_content.json must share one "
            "directory so relative artifact paths remain safe"
        )

    content, narrative, input_report = load_layout_inputs(
        content_path,
        content_schema_path=content_schema_path,
        narrative_schema_path=narrative_schema_path,
    )
    narrative_path = Path(input_report["poster_narrative_path"])
    response = load_saved_spec_response(
        workspace,
        schema_path=spec_schema_path,
    )
    response_report = validate_spec_payload(
        response,
        content=content,
        narrative=narrative,
        schema_path=spec_schema_path,
    )
    if not response_report["valid"]:
        details = "\n".join(
            f"- {error['path']}: {error['message']}"
            for error in response_report["errors"][:20]
        )
        raise Module3Error(
            f"Saved poster layout response is invalid:\n{details}"
        )

    warnings = [
        _normalize_warning(value)
        for value in narrative["quality"]["warnings"]
    ]
    warnings.extend(
        _normalize_warning(value)
        for value in content["quality"]["warnings"]
    )
    warnings.extend(
        _normalize_warning(
            value,
            default_source_ids=value.get("source_ids", []),
        )
        for value in response_report["warnings"]
    )
    warnings = _unique_warnings(warnings)

    spec = {
        "artifact_type": "paper2poster.poster_spec",
        "schema_version": MODULE3_SPEC_SCHEMA_VERSION,
        "document_id": content["document_id"],
        "source": {
            "poster_content_path": content_path.name,
            "poster_content_sha256": file_sha256(content_path),
            "poster_content_schema_version": content["schema_version"],
            "poster_narrative_path": narrative_path.name,
            "poster_narrative_sha256": file_sha256(narrative_path),
            "poster_narrative_schema_version": narrative["schema_version"],
        },
        "provenance": {
            "method": "agent_reasoning",
            "module": "poster_layout_planning",
            "skill": "paper2poster",
            "skill_version": skill_version,
            "generated_at": utc_now(),
        },
        **response,
        "quality": {
            "status": "degraded" if warnings else "complete",
            "input_validation": {
                "content_valid": True,
                "narrative_valid": True,
                "input_hashes_checked": True,
            },
            "coverage": spec_coverage(
                response,
                content=content,
                narrative=narrative,
            ),
            "warnings": warnings,
        },
    }
    report = validate_poster_spec(
        spec,
        content=content,
        narrative=narrative,
        content_path=content_path,
        narrative_path=narrative_path,
        schema=spec_schema(spec_schema_path),
    )
    return spec, report


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Build and validate poster_spec.json from a saved Agent-authored "
            "Module 3.3 response. No model API is called."
        )
    )
    parser.add_argument("poster_content", type=Path)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--validation-report", type=Path)
    parser.add_argument(
        "--spec-schema",
        type=Path,
        default=DEFAULT_SPEC_SCHEMA,
    )
    parser.add_argument(
        "--content-schema",
        type=Path,
        default=DEFAULT_CONTENT_SCHEMA,
    )
    parser.add_argument(
        "--narrative-schema",
        type=Path,
        default=DEFAULT_NARRATIVE_SCHEMA,
    )
    parser.add_argument("--poster-assets-output", type=Path)
    parser.add_argument(
        "--poster-assets-validation-report",
        type=Path,
    )
    parser.add_argument(
        "--poster-assets-schema",
        type=Path,
        default=DEFAULT_POSTER_ASSETS_SCHEMA,
    )
    parser.add_argument(
        "--skip-asset-source",
        action="store_true",
        help=(
            "Do not revalidate the semantic artifact's Module 1 source "
            "while building poster_assets.json"
        ),
    )
    parser.add_argument(
        "--skip-asset-files",
        action="store_true",
        help=(
            "Copy selected asset metadata without rechecking local files, "
            "hashes, and decoded dimensions"
        ),
    )
    parser.add_argument(
        "--skip-poster-assets",
        action="store_true",
        help=(
            "Do not build the deterministic poster_assets.json companion "
            "artifact"
        ),
    )
    parser.add_argument("--skill-version", default="1.0.0")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_argument_parser().parse_args(argv)
    content_path = args.poster_content.expanduser().resolve()
    output_path = (
        args.output.expanduser().resolve()
        if args.output
        else content_path.parent / "poster_spec.json"
    )
    report_path = (
        args.validation_report.expanduser().resolve()
        if args.validation_report
        else output_path.parent / "poster_spec_validation_report.json"
    )
    poster_assets_path = (
        args.poster_assets_output.expanduser().resolve()
        if args.poster_assets_output
        else output_path.parent / "poster_assets.json"
    )
    poster_assets_report_path = (
        args.poster_assets_validation_report.expanduser().resolve()
        if args.poster_assets_validation_report
        else output_path.parent / "poster_assets_validation_report.json"
    )
    try:
        spec, report = assemble(
            content_path,
            workspace=workspace_path(args.workspace),
            spec_schema_path=args.spec_schema,
            content_schema_path=args.content_schema,
            narrative_schema_path=args.narrative_schema,
            output_path=output_path,
            skill_version=args.skill_version,
        )
        write_json_atomic(output_path, spec)
        write_json_atomic(report_path, report)
        assets_report = {"valid": True}
        if not args.skip_poster_assets:
            _, assets_report = build_poster_assets(
                output_path,
                output_path=poster_assets_path,
                validation_report_path=poster_assets_report_path,
                assets_schema_path=args.poster_assets_schema,
                spec_schema_path=args.spec_schema,
                content_schema_path=args.content_schema,
                narrative_schema_path=args.narrative_schema,
                check_source=not args.skip_asset_source,
                check_assets=not args.skip_asset_files,
                skill_version=args.skill_version,
            )
    except (Module3Error, OSError, ValueError) as exc:
        print(f"paper2poster module3 spec build: {exc}", file=sys.stderr)
        return 2
    print(str(output_path))
    print(str(report_path))
    if not args.skip_poster_assets:
        print(str(poster_assets_path))
        print(str(poster_assets_report_path))
    return 0 if report["valid"] and assets_report["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
