#!/usr/bin/env python3
"""Prepare and save Agent-authored paper-level semantic analyses.

The script never calls a model.  ``prepare`` renders a prompt for the Agent
running the Skill; ``save`` validates and stores that Agent's JSON response.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module2.common import (  # noqa: E402
    DEFAULT_PAPER_SCHEMA,
    DEFAULT_SEMANTIC_SCHEMA,
    Module2Error,
    equation_records,
    figure_records,
    json_text,
    load_json_object,
    load_saved_stage,
    load_validated_paper,
    prompt_artifact_paths,
    render_prompt,
    require_known_sources,
    require_valid,
    response_path,
    source_index,
    stage_schema,
    table_records,
    visual_response_path,
    workspace_path,
    write_json_atomic,
    write_text_atomic,
)


PAPER_STAGES = ("story", "contributions", "evidence")
TEMPLATES = {
    "story": "paper_story.md",
    "contributions": "contributions.md",
    "evidence": "evidence_mapping.md",
}


def _paper_context(
    paper: dict[str, Any],
    *,
    paper_path: Path,
) -> dict[str, Any]:
    return {
        "document_id": paper["document_id"],
        "metadata": paper["metadata"],
        "input_quality": {
            "fusion": paper["fusion"],
            "metadata_quality": paper["metadata"]["quality"],
        },
        "sections": [
            {
                "id": section["id"],
                "title": section["title"],
                "level": section["level"],
                "parent_id": section["parent_id"],
                "page_start": section["page_start"],
                "page_end": section["page_end"],
                "paragraphs": [
                    {
                        "source_id": paragraph["id"],
                        "text": paragraph["text"],
                        "role": paragraph["role"],
                        "page_start": paragraph["page_start"],
                        "page_end": paragraph["page_end"],
                        "source_quality": paragraph["confidence"],
                    }
                    for paragraph in section["paragraphs"]
                ],
            }
            for section in paper["sections"]
        ],
        "figures": figure_records(paper, paper_dir=paper_path.parent),
        "tables": table_records(paper, paper_dir=paper_path.parent),
        "equations": equation_records(paper),
    }


def _load_visual_responses(
    paper: dict[str, Any],
    *,
    workspace: Path,
    schema_path: Path,
) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {
        "figures": [],
        "tables": [],
    }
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
        result["figures"].append(value)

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
        result["tables"].append(value)
    return result


def _prior_analyses(
    stage: str,
    *,
    paper: dict[str, Any],
    workspace: Path,
    schema_path: Path,
) -> dict[str, Any]:
    if stage == "story":
        return {}
    story = load_saved_stage(
        workspace,
        "story",
        schema_path=schema_path,
    )
    if stage == "contributions":
        return {"story": story}
    contributions = load_saved_stage(
        workspace,
        "contributions",
        schema_path=schema_path,
    )
    visuals = _load_visual_responses(
        paper,
        workspace=workspace,
        schema_path=schema_path,
    )
    return {
        "story": story,
        "contributions": contributions,
        "figure_analyses": visuals["figures"],
        "table_analyses": visuals["tables"],
    }


def prepare(
    representation: Path,
    *,
    stage: str,
    workspace: Path,
    semantic_schema_path: Path,
    paper_schema_path: Path,
    check_assets: bool,
) -> Path:
    paper, _ = load_validated_paper(
        representation,
        schema_path=paper_schema_path,
        check_assets=check_assets,
    )
    context = _paper_context(paper, paper_path=representation)
    priors = _prior_analyses(
        stage,
        paper=paper,
        workspace=workspace,
        schema_path=semantic_schema_path,
    )
    output_schema = stage_schema(
        stage,
        schema_path=semantic_schema_path,
    )
    context_path, prompt_path = prompt_artifact_paths(
        workspace,
        {
            "story": "paper_story",
            "contributions": "contributions",
            "evidence": "evidence_map",
        }[stage],
    )
    write_json_atomic(
        context_path,
        {
            "paper": context,
            "prior_analyses": priors,
        },
    )
    prompt = render_prompt(
        TEMPLATES[stage],
        {
            "OUTPUT_SCHEMA_JSON": json_text(output_schema),
            "CONTEXT_JSON": json_text(context),
            "PRIOR_ANALYSES_JSON": json_text(priors),
        },
    )
    write_text_atomic(prompt_path, prompt)
    return prompt_path


def save(
    representation: Path,
    *,
    stage: str,
    workspace: Path,
    response: Path,
    semantic_schema_path: Path,
    paper_schema_path: Path,
    check_assets: bool,
) -> Path:
    paper, _ = load_validated_paper(
        representation,
        schema_path=paper_schema_path,
        check_assets=check_assets,
    )
    value = load_json_object(response)
    require_valid(
        value,
        stage_schema(stage, schema_path=semantic_schema_path),
        label=f"{stage} response",
    )
    index = source_index(paper, paper_dir=representation.parent)
    require_known_sources(
        value,
        index,
        label=f"{stage} response",
    )
    if stage == "story":
        for item in value["content_analyses"]:
            source_type = index[item["source_id"]]["source_type"]
            if source_type not in {"paragraph", "equation"}:
                raise Module2Error(
                    "Story content_analyses may only contain paragraph or "
                    f"equation sources, got {item['source_id']}"
                )

    target = response_path(workspace, stage)
    write_json_atomic(target, value)
    return target


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Prepare prompts and save Agent-authored paper story, "
            "contribution, and evidence analyses. No model API is called."
        )
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in ("prepare", "save"):
        child = subparsers.add_parser(command)
        child.add_argument(
            "representation",
            type=Path,
            help="Validated paper_representation.json",
        )
        child.add_argument(
            "--stage",
            required=True,
            choices=PAPER_STAGES,
        )
        child.add_argument(
            "--workspace",
            type=Path,
            required=True,
            help="Module 2 intermediate workspace",
        )
        child.add_argument(
            "--semantic-schema",
            type=Path,
            default=DEFAULT_SEMANTIC_SCHEMA,
        )
        child.add_argument(
            "--paper-schema",
            type=Path,
            default=DEFAULT_PAPER_SCHEMA,
        )
        child.add_argument(
            "--skip-input-assets",
            action="store_true",
            help="Skip Module 1 image integrity checks",
        )
        if command == "save":
            child.add_argument(
                "--response",
                type=Path,
                required=True,
                help="Agent-authored JSON response to validate and save",
            )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_argument_parser().parse_args(argv)
    representation = args.representation.expanduser().resolve()
    workspace = workspace_path(args.workspace)
    try:
        if args.command == "prepare":
            output = prepare(
                representation,
                stage=args.stage,
                workspace=workspace,
                semantic_schema_path=args.semantic_schema,
                paper_schema_path=args.paper_schema,
                check_assets=not args.skip_input_assets,
            )
        else:
            output = save(
                representation,
                stage=args.stage,
                workspace=workspace,
                response=args.response,
                semantic_schema_path=args.semantic_schema,
                paper_schema_path=args.paper_schema,
                check_assets=not args.skip_input_assets,
            )
    except (Module2Error, OSError, ValueError) as exc:
        print(f"paper2poster module2: {exc}", file=sys.stderr)
        return 2
    print(str(output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
