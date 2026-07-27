#!/usr/bin/env python3
"""Prepare and save Agent-authored figure semantic analyses."""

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
    figure_records,
    json_text,
    load_json_object,
    load_saved_stage,
    load_validated_paper,
    paragraph_records,
    prompt_artifact_paths,
    render_prompt,
    require_known_sources,
    require_valid,
    source_index,
    stage_schema,
    visual_response_path,
    workspace_path,
    write_json_atomic,
    write_text_atomic,
)


def _nearby_paragraphs(
    paper: dict[str, Any],
    *,
    page: int,
) -> list[dict[str, Any]]:
    return [
        record
        for record in paragraph_records(paper)
        if record["source_payload"]["page_start"] <= page + 1
        and record["source_payload"]["page_end"] >= max(0, page - 1)
    ]


def _prior_analyses(
    workspace: Path,
    *,
    semantic_schema_path: Path,
) -> dict[str, Any]:
    return {
        "story": load_saved_stage(
            workspace,
            "story",
            schema_path=semantic_schema_path,
        ),
        "contributions": load_saved_stage(
            workspace,
            "contributions",
            schema_path=semantic_schema_path,
        ),
    }


def prepare(
    representation: Path,
    *,
    workspace: Path,
    source_id: str | None,
    semantic_schema_path: Path,
    paper_schema_path: Path,
    check_assets: bool,
) -> list[Path]:
    paper, _ = load_validated_paper(
        representation,
        schema_path=paper_schema_path,
        check_assets=check_assets,
    )
    priors = _prior_analyses(
        workspace,
        semantic_schema_path=semantic_schema_path,
    )
    records = figure_records(paper, paper_dir=representation.parent)
    if source_id is not None:
        records = [
            record for record in records if record["source_id"] == source_id
        ]
        if not records:
            raise Module2Error(f"Unknown figure source ID: {source_id}")

    outputs: list[Path] = []
    output_schema = stage_schema(
        "figure",
        schema_path=semantic_schema_path,
    )
    for record in records:
        context = {
            "document_id": paper["document_id"],
            "paper_title": paper["metadata"]["title"],
            "figure": record,
            "nearby_paragraphs": _nearby_paragraphs(
                paper,
                page=record["source_payload"]["page"],
            ),
        }
        context_path, prompt_path = prompt_artifact_paths(
            workspace,
            record["source_id"],
        )
        write_json_atomic(
            context_path,
            {"figure": context, "prior_analyses": priors},
        )
        write_text_atomic(
            prompt_path,
            render_prompt(
                "figure_analysis.md",
                {
                    "SOURCE_ID": record["source_id"],
                    "ASSET_PATH": record["inspection_path"] or "UNAVAILABLE",
                    "OUTPUT_SCHEMA_JSON": json_text(output_schema),
                    "CONTEXT_JSON": json_text(context),
                    "PRIOR_ANALYSES_JSON": json_text(priors),
                },
            ),
        )
        outputs.append(prompt_path)
    return outputs


def save(
    representation: Path,
    *,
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
        stage_schema("figure", schema_path=semantic_schema_path),
        label="figure response",
    )
    source_id = value["source_id"]
    known = {figure["asset_id"] for figure in paper["figures"]}
    if source_id not in known:
        raise Module2Error(f"Unknown figure source ID: {source_id}")
    if value["figure_analysis"]["source_id"] != source_id:
        raise Module2Error(
            "figure_analysis.source_id must match the response source_id"
        )
    suffix = source_id.removeprefix("fig-")
    if value["figure_analysis"]["analysis_id"] != f"fig-analysis-{suffix}":
        raise Module2Error(
            "figure analysis_id must reuse the numeric source suffix"
        )
    index = source_index(paper, paper_dir=representation.parent)
    require_known_sources(value, index, label="figure response")
    target = visual_response_path(workspace, "figures", source_id)
    write_json_atomic(target, value)
    return target


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Prepare prompts and save Agent-authored figure analyses. "
            "No model API is called."
        )
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in ("prepare", "save"):
        child = subparsers.add_parser(command)
        child.add_argument("representation", type=Path)
        child.add_argument("--workspace", type=Path, required=True)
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
        child.add_argument("--skip-input-assets", action="store_true")
        if command == "prepare":
            child.add_argument(
                "--source-id",
                help="Prepare one figure instead of every figure",
            )
        else:
            child.add_argument("--response", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_argument_parser().parse_args(argv)
    representation = args.representation.expanduser().resolve()
    workspace = workspace_path(args.workspace)
    try:
        if args.command == "prepare":
            outputs = prepare(
                representation,
                workspace=workspace,
                source_id=args.source_id,
                semantic_schema_path=args.semantic_schema,
                paper_schema_path=args.paper_schema,
                check_assets=not args.skip_input_assets,
            )
            for output in outputs:
                print(str(output))
        else:
            output = save(
                representation,
                workspace=workspace,
                response=args.response,
                semantic_schema_path=args.semantic_schema,
                paper_schema_path=args.paper_schema,
                check_assets=not args.skip_input_assets,
            )
            print(str(output))
    except (Module2Error, OSError, ValueError) as exc:
        print(f"paper2poster module2 figures: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
