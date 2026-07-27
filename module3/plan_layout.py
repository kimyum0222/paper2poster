#!/usr/bin/env python3
"""Prepare and save Agent-authored Poster Layout Planning responses.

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

from module3.common import (  # noqa: E402
    DEFAULT_CONTENT_SCHEMA,
    DEFAULT_NARRATIVE_SCHEMA,
    DEFAULT_SPEC_SCHEMA,
    Module3Error,
    json_text,
    load_json_object,
    render_prompt,
    spec_prompt_paths,
    spec_response_path,
    spec_response_schema,
    workspace_path,
    write_json_atomic,
    write_text_atomic,
)
from module3.validate_spec import (  # noqa: E402
    load_layout_inputs,
    validate_spec_payload,
)


def _layout_context(
    content: dict[str, Any],
    narrative: dict[str, Any],
) -> dict[str, Any]:
    return {
        "document_id": content["document_id"],
        "poster_story": narrative["poster_story"],
        "narrative_sections": narrative["sections"],
        "visual_story": narrative["visual_story"],
        "content_sections": content["sections"],
        "content_summary": [
            {
                "section_id": section["id"],
                "content_block_count": len(section["content_blocks"]),
                "content_block_types": [
                    block["type"] for block in section["content_blocks"]
                ],
                "character_count": len(section["title"])
                + sum(
                    len(block["text"])
                    for block in section["content_blocks"]
                ),
            }
            for section in content["sections"]
        ],
        "input_quality": {
            "content": content["quality"],
            "narrative": narrative["quality"],
        },
    }


def prepare(
    poster_content: Path,
    *,
    workspace: Path,
    spec_schema_path: Path = DEFAULT_SPEC_SCHEMA,
    content_schema_path: Path = DEFAULT_CONTENT_SCHEMA,
    narrative_schema_path: Path = DEFAULT_NARRATIVE_SCHEMA,
) -> Path:
    content, narrative, _ = load_layout_inputs(
        poster_content,
        content_schema_path=content_schema_path,
        narrative_schema_path=narrative_schema_path,
    )
    context = _layout_context(content, narrative)
    context_path, prompt_path = spec_prompt_paths(workspace)
    write_json_atomic(context_path, context)
    prompt = render_prompt(
        "layout_planning.md",
        {
            "OUTPUT_SCHEMA_JSON": json_text(
                spec_response_schema(spec_schema_path)
            ),
            "LAYOUT_CONTEXT_JSON": json_text(context),
        },
    )
    write_text_atomic(prompt_path, prompt)
    return prompt_path


def save(
    poster_content: Path,
    *,
    workspace: Path,
    response: Path,
    spec_schema_path: Path = DEFAULT_SPEC_SCHEMA,
    content_schema_path: Path = DEFAULT_CONTENT_SCHEMA,
    narrative_schema_path: Path = DEFAULT_NARRATIVE_SCHEMA,
) -> Path:
    content, narrative, _ = load_layout_inputs(
        poster_content,
        content_schema_path=content_schema_path,
        narrative_schema_path=narrative_schema_path,
    )
    value = load_json_object(response)
    report = validate_spec_payload(
        value,
        content=content,
        narrative=narrative,
        schema_path=spec_schema_path,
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
        raise Module3Error(f"Invalid poster layout response:\n{details}")
    target = spec_response_path(workspace)
    write_json_atomic(target, value)
    return target


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Prepare and save Agent-authored Poster Layout Planning JSON. "
            "No model API is called."
        )
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in ("prepare", "save"):
        child = subparsers.add_parser(command)
        child.add_argument(
            "poster_content",
            type=Path,
            help="Validated poster_content.json",
        )
        child.add_argument("--workspace", type=Path, required=True)
        child.add_argument(
            "--spec-schema",
            type=Path,
            default=DEFAULT_SPEC_SCHEMA,
        )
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
        if command == "save":
            child.add_argument("--response", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_argument_parser().parse_args(argv)
    try:
        common = {
            "workspace": workspace_path(args.workspace),
            "spec_schema_path": args.spec_schema,
            "content_schema_path": args.content_schema,
            "narrative_schema_path": args.narrative_schema,
        }
        if args.command == "prepare":
            result = prepare(
                args.poster_content,
                **common,
            )
        else:
            result = save(
                args.poster_content,
                response=args.response,
                **common,
            )
    except (Module3Error, OSError, ValueError) as exc:
        print(f"paper2poster module3 layout: {exc}", file=sys.stderr)
        return 2
    print(str(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
