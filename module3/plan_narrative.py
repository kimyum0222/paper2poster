#!/usr/bin/env python3
"""Prepare and save Agent-authored Poster Narrative Planning responses.

The script never calls a model. ``prepare`` renders a local prompt for the
Agent running the Skill; ``save`` validates and stores the Agent's JSON.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module2.common import safe_local_path  # noqa: E402
from module3.common import (  # noqa: E402
    DEFAULT_NARRATIVE_SCHEMA,
    Module3Error,
    json_text,
    load_json_object,
    load_validated_semantic,
    narrative_prompt_paths,
    narrative_response_path,
    narrative_response_schema,
    render_prompt,
    workspace_path,
    write_json_atomic,
    write_text_atomic,
)
from module3.validate_narrative import (  # noqa: E402
    validate_narrative_payload,
)


def _visual_candidate(
    element: dict[str, Any],
    *,
    semantic_dir: Path,
    figure_analysis: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    payload = element["source_payload"]
    asset = payload.get("asset")
    local_asset_path = None
    if isinstance(asset, dict):
        resolved = safe_local_path(asset["path"], base_dir=semantic_dir)
        if resolved is not None:
            local_asset_path = str(resolved)
    return {
        "source_id": element["source_id"],
        "source_type": element["source_type"],
        "source_payload": payload,
        "local_asset_path": local_asset_path,
        "semantic_role": element["semantic_role"],
        "content_type": element["content_type"],
        "semantic_description": element["semantic_description"],
        "key_message": element["key_message"],
        "importance": element["importance"],
        "audience_question": element["audience_question"],
        "communication_role": element["communication_role"],
        "claim_ids": element["claim_ids"],
        "evidence_ids": element["evidence_ids"],
        "confidence": element["confidence"],
        "figure_analysis": figure_analysis.get(element["source_id"]),
    }


def _semantic_context(
    semantic: dict[str, Any],
    *,
    semantic_dir: Path,
) -> dict[str, Any]:
    figure_analysis = {
        value["source_id"]: value for value in semantic["figure_analysis"]
    }
    content_context = [
        {
            "source_id": element["source_id"],
            "source_type": element["source_type"],
            "source_payload": element["source_payload"],
            "semantic_role": element["semantic_role"],
            "content_type": element["content_type"],
            "semantic_description": element["semantic_description"],
            "key_message": element["key_message"],
            "importance": element["importance"],
            "claim_ids": element["claim_ids"],
            "evidence_ids": element["evidence_ids"],
            "confidence": element["confidence"],
        }
        for element in semantic["content_elements"]
        if element["source_type"] not in {"figure", "table"}
    ]
    visual_candidates = [
        _visual_candidate(
            element,
            semantic_dir=semantic_dir,
            figure_analysis=figure_analysis,
        )
        for element in semantic["content_elements"]
        if element["source_type"] in {"figure", "table"}
    ]
    return {
        "document_id": semantic["document_id"],
        "metadata": semantic["metadata"],
        "paper_story": semantic["paper_story"],
        "contributions": semantic["contributions"],
        "evidence_map": semantic["evidence_map"],
        "content_elements": content_context,
        "visual_candidates": visual_candidates,
        "input_quality": semantic["quality"],
    }


def prepare(
    semantic_representation: Path,
    *,
    workspace: Path,
    narrative_schema_path: Path = DEFAULT_NARRATIVE_SCHEMA,
    check_source: bool = True,
    check_assets: bool = True,
) -> Path:
    semantic_path = semantic_representation.expanduser().resolve()
    semantic, _ = load_validated_semantic(
        semantic_path,
        check_source=check_source,
        check_assets=check_assets,
    )
    context = _semantic_context(
        semantic,
        semantic_dir=semantic_path.parent,
    )
    context_path, prompt_path = narrative_prompt_paths(workspace)
    write_json_atomic(context_path, context)
    prompt = render_prompt(
        "narrative_planning.md",
        {
            "OUTPUT_SCHEMA_JSON": json_text(
                narrative_response_schema(narrative_schema_path)
            ),
            "SEMANTIC_CONTEXT_JSON": json_text(context),
        },
    )
    write_text_atomic(prompt_path, prompt)
    return prompt_path


def save(
    semantic_representation: Path,
    *,
    workspace: Path,
    response: Path,
    narrative_schema_path: Path = DEFAULT_NARRATIVE_SCHEMA,
    check_source: bool = True,
    check_assets: bool = True,
) -> Path:
    semantic_path = semantic_representation.expanduser().resolve()
    semantic, _ = load_validated_semantic(
        semantic_path,
        check_source=check_source,
        check_assets=check_assets,
    )
    value = load_json_object(response)
    report = validate_narrative_payload(
        value,
        semantic=semantic,
        schema_path=narrative_schema_path,
    )
    if not report["valid"]:
        details = "\n".join(
            f"- {error['path']}: {error['message']}"
            for error in report["errors"][:20]
        )
        if len(report["errors"]) > 20:
            details += (
                f"\n- ... {len(report['errors']) - 20} more error(s)"
            )
        raise Module3Error(
            f"Invalid poster narrative response:\n{details}"
        )
    target = narrative_response_path(workspace)
    write_json_atomic(target, value)
    return target


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Prepare and save Agent-authored Poster Narrative Planning JSON. "
            "No model API is called."
        )
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in ("prepare", "save"):
        child = subparsers.add_parser(command)
        child.add_argument(
            "semantic_representation",
            type=Path,
            help="Validated semantic_representation.json",
        )
        child.add_argument("--workspace", type=Path, required=True)
        child.add_argument(
            "--narrative-schema",
            type=Path,
            default=DEFAULT_NARRATIVE_SCHEMA,
        )
        child.add_argument("--skip-source", action="store_true")
        child.add_argument("--skip-assets", action="store_true")
        if command == "save":
            child.add_argument("--response", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_argument_parser().parse_args(argv)
    try:
        if args.command == "prepare":
            result = prepare(
                args.semantic_representation,
                workspace=workspace_path(args.workspace),
                narrative_schema_path=args.narrative_schema,
                check_source=not args.skip_source,
                check_assets=not args.skip_assets,
            )
        else:
            result = save(
                args.semantic_representation,
                workspace=workspace_path(args.workspace),
                response=args.response,
                narrative_schema_path=args.narrative_schema,
                check_source=not args.skip_source,
                check_assets=not args.skip_assets,
            )
    except (Module3Error, OSError, ValueError) as exc:
        print(f"paper2poster module3 narrative: {exc}", file=sys.stderr)
        return 2
    print(str(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
