#!/usr/bin/env python3
"""Prepare and save Agent-authored Poster Content Generation responses.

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
    DEFAULT_CONTENT_SCHEMA,
    DEFAULT_NARRATIVE_SCHEMA,
    Module3Error,
    content_prompt_paths,
    content_response_path,
    content_response_schema,
    json_text,
    load_json_object,
    load_validated_narrative,
    load_validated_semantic,
    render_prompt,
    workspace_path,
    write_json_atomic,
    write_text_atomic,
)
from module3.validate_content import validate_content_payload  # noqa: E402


def _source_context(
    element: dict[str, Any],
    *,
    semantic_dir: Path,
) -> dict[str, Any]:
    result = dict(element)
    asset = element["source_payload"].get("asset")
    local_asset_path = None
    if isinstance(asset, dict):
        resolved = safe_local_path(asset["path"], base_dir=semantic_dir)
        if resolved is not None:
            local_asset_path = str(resolved)
    result["local_asset_path"] = local_asset_path
    return result


def _content_context(
    semantic: dict[str, Any],
    narrative: dict[str, Any],
    *,
    semantic_dir: Path,
) -> dict[str, Any]:
    selected_sources = {
        source_id
        for section in narrative["sections"]
        for source_id in section["source_ids"]
    }
    selected_claims = {
        claim_id
        for section in narrative["sections"]
        for claim_id in section["claim_ids"]
    }
    selected_evidence = {
        evidence_id
        for section in narrative["sections"]
        for evidence_id in section["evidence_ids"]
    }
    selected_contributions = {
        contribution_id
        for section in narrative["sections"]
        for contribution_id in section["contribution_ids"]
    }
    return {
        "document_id": semantic["document_id"],
        "metadata": semantic["metadata"],
        "poster_narrative": {
            "poster_story": narrative["poster_story"],
            "sections": narrative["sections"],
            "visual_story": narrative["visual_story"],
        },
        "selected_semantic_sources": [
            _source_context(element, semantic_dir=semantic_dir)
            for element in semantic["content_elements"]
            if element["source_id"] in selected_sources
        ],
        "selected_claims": [
            value
            for value in semantic["evidence_map"]["claims"]
            if value["claim_id"] in selected_claims
        ],
        "selected_evidence": [
            value
            for value in semantic["evidence_map"]["evidence"]
            if value["evidence_id"] in selected_evidence
        ],
        "selected_evidence_links": [
            value
            for value in semantic["evidence_map"]["links"]
            if value["claim_id"] in selected_claims
            and value["evidence_id"] in selected_evidence
        ],
        "selected_contributions": [
            value
            for value in semantic["contributions"]
            if value["contribution_id"] in selected_contributions
        ],
        "input_quality": {
            "semantic": semantic["quality"],
            "narrative": narrative["quality"],
        },
    }


def prepare(
    poster_narrative: Path,
    semantic_representation: Path,
    *,
    workspace: Path,
    content_schema_path: Path = DEFAULT_CONTENT_SCHEMA,
    narrative_schema_path: Path = DEFAULT_NARRATIVE_SCHEMA,
    check_source: bool = True,
    check_assets: bool = True,
) -> Path:
    semantic_path = semantic_representation.expanduser().resolve()
    narrative_path = poster_narrative.expanduser().resolve()
    semantic, _ = load_validated_semantic(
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
    context = _content_context(
        semantic,
        narrative,
        semantic_dir=semantic_path.parent,
    )
    context_path, prompt_path = content_prompt_paths(workspace)
    write_json_atomic(context_path, context)
    prompt = render_prompt(
        "content_generation.md",
        {
            "OUTPUT_SCHEMA_JSON": json_text(
                content_response_schema(content_schema_path)
            ),
            "CONTENT_CONTEXT_JSON": json_text(context),
        },
    )
    write_text_atomic(prompt_path, prompt)
    return prompt_path


def save(
    poster_narrative: Path,
    semantic_representation: Path,
    *,
    workspace: Path,
    response: Path,
    content_schema_path: Path = DEFAULT_CONTENT_SCHEMA,
    narrative_schema_path: Path = DEFAULT_NARRATIVE_SCHEMA,
    check_source: bool = True,
    check_assets: bool = True,
) -> Path:
    semantic_path = semantic_representation.expanduser().resolve()
    narrative_path = poster_narrative.expanduser().resolve()
    semantic, _ = load_validated_semantic(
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
    value = load_json_object(response)
    report = validate_content_payload(
        value,
        semantic=semantic,
        narrative=narrative,
        schema_path=content_schema_path,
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
        raise Module3Error(f"Invalid poster content response:\n{details}")
    target = content_response_path(workspace)
    write_json_atomic(target, value)
    return target


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Prepare and save Agent-authored Poster Content Generation JSON. "
            "No model API is called."
        )
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in ("prepare", "save"):
        child = subparsers.add_parser(command)
        child.add_argument(
            "poster_narrative",
            type=Path,
            help="Validated poster_narrative.json",
        )
        child.add_argument(
            "semantic_representation",
            type=Path,
            help="Validated semantic_representation.json",
        )
        child.add_argument("--workspace", type=Path, required=True)
        child.add_argument(
            "--content-schema",
            type=Path,
            default=DEFAULT_CONTENT_SCHEMA,
        )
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
        common = {
            "workspace": workspace_path(args.workspace),
            "content_schema_path": args.content_schema,
            "narrative_schema_path": args.narrative_schema,
            "check_source": not args.skip_source,
            "check_assets": not args.skip_assets,
        }
        if args.command == "prepare":
            result = prepare(
                args.poster_narrative,
                args.semantic_representation,
                **common,
            )
        else:
            result = save(
                args.poster_narrative,
                args.semantic_representation,
                response=args.response,
                **common,
            )
    except (Module3Error, OSError, ValueError) as exc:
        print(f"paper2poster module3 content: {exc}", file=sys.stderr)
        return 2
    print(str(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
