#!/usr/bin/env python3
"""Assemble the validated Module 3.2 response into poster_content.json."""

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
    MODULE3_CONTENT_SCHEMA_VERSION,
    Module3Error,
    content_schema,
    file_sha256,
    load_saved_content_response,
    load_validated_narrative,
    load_validated_semantic,
    poster_identity_from_semantic,
    poster_identity_warning_codes,
    utc_now,
    workspace_path,
    write_json_atomic,
)
from module3.validate_content import (  # noqa: E402
    content_coverage,
    validate_content_payload,
    validate_poster_content,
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
    poster_narrative: Path,
    semantic_representation: Path,
    *,
    workspace: Path,
    content_schema_path: Path,
    narrative_schema_path: Path,
    output_path: Path,
    check_source: bool,
    check_assets: bool,
    skill_version: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    semantic_path = semantic_representation.expanduser().resolve()
    narrative_path = poster_narrative.expanduser().resolve()
    resolved_output = output_path.expanduser().resolve()
    if (
        resolved_output.parent != semantic_path.parent
        or resolved_output.parent != narrative_path.parent
    ):
        raise Module3Error(
            "poster_content.json, poster_narrative.json, and "
            "semantic_representation.json must share one directory so input "
            "and asset paths remain safe"
        )

    semantic, semantic_report = load_validated_semantic(
        semantic_path,
        check_source=check_source,
        check_assets=check_assets,
    )
    narrative, _ = load_validated_narrative(
        narrative_path,
        semantic=semantic,
        semantic_path=semantic_path,
        schema_path=narrative_schema_path,
    )
    response = load_saved_content_response(
        workspace,
        schema_path=content_schema_path,
    )
    response_report = validate_content_payload(
        response,
        semantic=semantic,
        narrative=narrative,
        schema_path=content_schema_path,
    )
    if not response_report["valid"]:
        details = "\n".join(
            f"- {error['path']}: {error['message']}"
            for error in response_report["errors"][:20]
        )
        raise Module3Error(
            f"Saved poster content response is invalid:\n{details}"
        )

    poster_identity = poster_identity_from_semantic(semantic)
    warnings = [
        _normalize_warning(value)
        for value in semantic["quality"]["warnings"]
    ]
    warnings.extend(
        _normalize_warning(value) for value in semantic_report["warnings"]
    )
    warnings.extend(
        _normalize_warning(value)
        for value in narrative["quality"]["warnings"]
    )
    warnings.extend(
        _normalize_warning(
            value,
            default_source_ids=value.get("source_ids", []),
        )
        for value in response_report["warnings"]
    )
    identity_warning_messages = {
        "POSTER_IDENTITY_AUTHORS_MISSING": (
            "Immutable semantic metadata contains no authors; AuthorBlock "
            "will be omitted without inventing author names."
        ),
        "POSTER_IDENTITY_AFFILIATIONS_MISSING": (
            "Immutable semantic metadata contains no affiliations; "
            "AffiliationBlock will be omitted without inventing institutions."
        ),
    }
    warnings.extend(
        {
            "code": code,
            "severity": "warning",
            "message": identity_warning_messages[code],
            "source_ids": [],
        }
        for code in poster_identity_warning_codes(poster_identity)
    )
    warnings = _unique_warnings(warnings)

    content = {
        "artifact_type": "paper2poster.poster_content",
        "schema_version": MODULE3_CONTENT_SCHEMA_VERSION,
        "document_id": semantic["document_id"],
        "source": {
            "semantic_representation_path": semantic_path.name,
            "semantic_representation_sha256": file_sha256(semantic_path),
            "semantic_schema_version": semantic["schema_version"],
            "poster_narrative_path": narrative_path.name,
            "poster_narrative_sha256": file_sha256(narrative_path),
            "poster_narrative_schema_version": narrative["schema_version"],
        },
        "provenance": {
            "method": "agent_reasoning",
            "module": "poster_content_generation",
            "skill": "paper2poster",
            "skill_version": skill_version,
            "generated_at": utc_now(),
        },
        "poster_identity": poster_identity,
        **response,
        "quality": {
            "status": "degraded" if warnings else "complete",
            "input_validation": {
                "semantic_valid": True,
                "narrative_valid": True,
                "source_checked": bool(semantic_report["source_checked"]),
                "assets_checked": bool(semantic_report["assets_checked"]),
            },
            "coverage": content_coverage(
                response,
                narrative=narrative,
            ),
            "warnings": warnings,
        },
    }
    report = validate_poster_content(
        content,
        semantic=semantic,
        narrative=narrative,
        semantic_path=semantic_path,
        narrative_path=narrative_path,
        schema=content_schema(content_schema_path),
    )
    return content, report


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Build and validate poster_content.json from a saved "
            "Agent-authored Module 3.2 response. No model API is called."
        )
    )
    parser.add_argument("poster_narrative", type=Path)
    parser.add_argument("semantic_representation", type=Path)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--validation-report", type=Path)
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
    parser.add_argument("--skip-source", action="store_true")
    parser.add_argument("--skip-assets", action="store_true")
    parser.add_argument("--skill-version", default="1.0.0")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_argument_parser().parse_args(argv)
    narrative_path = args.poster_narrative.expanduser().resolve()
    semantic_path = args.semantic_representation.expanduser().resolve()
    output_path = (
        args.output.expanduser().resolve()
        if args.output
        else semantic_path.parent / "poster_content.json"
    )
    report_path = (
        args.validation_report.expanduser().resolve()
        if args.validation_report
        else output_path.parent / "poster_content_validation_report.json"
    )
    try:
        content, report = assemble(
            narrative_path,
            semantic_path,
            workspace=workspace_path(args.workspace),
            content_schema_path=args.content_schema,
            narrative_schema_path=args.narrative_schema,
            output_path=output_path,
            check_source=not args.skip_source,
            check_assets=not args.skip_assets,
            skill_version=args.skill_version,
        )
        write_json_atomic(output_path, content)
        write_json_atomic(report_path, report)
    except (Module3Error, OSError, ValueError) as exc:
        print(f"paper2poster module3 content build: {exc}", file=sys.stderr)
        return 2
    print(str(output_path))
    print(str(report_path))
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
