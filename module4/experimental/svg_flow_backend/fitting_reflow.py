"""Connect fitted content to deterministic measurement and vertical reflow."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Any, Mapping

from module3.common import file_sha256

from .agent_common import (
    AgentWorkflowError,
    load_json_object,
    load_phase2_inputs,
    write_json_atomic,
)
from .content_fitting import validate_fitted_content
from .flow_engine import build_flow_layout
from .models import ParsedTemplate
from .slot_assignment import validate_slot_assignment
from .template_parser import parse_template
from .validators import validate_flow_layout


MAX_FITTING_ROUNDS = 2


def build_fitted_runtime(
    *,
    template: ParsedTemplate,
    assignment: Mapping[str, Any],
    fitted_content: Mapping[str, Any],
    assets: Mapping[str, Any],
    input_metadata: Mapping[str, Any] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Adapt validated Phase 2 artifacts to the Phase 1 measurement API."""
    fitted_by_section = {
        section["id"]: section for section in fitted_content["sections"]
    }
    asset_by_id = {
        asset["source_id"]: asset for asset in assets["assets"]
    }
    runtime: dict[str, Any] = {}
    resolved_assignments: list[dict[str, Any]] = []
    for item in assignment["assignments"]:
        visual_ids = item["visual_source_ids"]
        section = fitted_by_section[item["section_id"]]
        visual_values: list[dict[str, Any]] = []
        for source_id in visual_ids:
            caption = next(
                (
                    block
                    for block in section["content_blocks"]
                    if block["type"] == "figure_caption"
                    and block.get("visual_source_id") == source_id
                ),
                None,
            )
            asset = asset_by_id[source_id]
            visual_values.append(
                {
                    "source_id": source_id,
                    "caption_block_id": (
                        caption["block_id"] if caption is not None else None
                    ),
                    "display_role": item["display_role"],
                    "size_level": item["priority"],
                    "aspect_ratio": asset["aspect_ratio"],
                    "width_px": asset["width_px"],
                    "height_px": asset["height_px"],
                }
            )
        source_id = visual_ids[0] if visual_ids else None
        visual = visual_values[0] if visual_values else None
        resolved = {
            "slot_id": item["slot_id"],
            "section_id": item["section_id"],
            "content_type": item["content_type"],
            "source_id": source_id,
            "visual_source_ids": list(visual_ids),
            "section_title": section["title"],
            "content_block_ids": [
                block["block_id"] for block in section["content_blocks"]
            ],
            "grounding": {
                "title_source_ids": section["title_source_ids"],
                "content_blocks": [
                    {
                        "block_id": block["block_id"],
                        "source_ids": block["source_ids"],
                        "claim_ids": block["claim_ids"],
                        "evidence_ids": block["evidence_ids"],
                    }
                    for block in section["content_blocks"]
                ],
            },
            "visual": visual,
            "visuals": visual_values,
        }
        resolved_assignments.append(resolved)
        runtime[item["slot_id"]] = {
            "assignment": resolved,
            "section": section,
            "visual": visual,
            "visuals": visual_values,
            "asset": asset_by_id.get(source_id),
            "assets": [asset_by_id[value] for value in visual_ids],
        }

    resolved_output = {
        "artifact_type": (
            "paper2poster.experimental.svg_flow.resolved_slot_assignment"
        ),
        "schema_version": "1.0.0",
        "document_id": assignment["document_id"],
        "template": {
            "template_id": template.template_id,
            "template_version": template.template_version,
            "template_svg_sha256": template.svg_sha256,
            "template_manifest_sha256": template.manifest_sha256,
        },
        "inputs": dict(input_metadata or {}),
        "assignment_source": {
            "mode": "agent_authored_validated",
            "agent_generated": True,
            "schema_version": assignment["schema_version"],
        },
        "slot_assignments": resolved_assignments,
        "unassigned_slot_ids": list(assignment["empty_slot_ids"])
        + [
            slot.id
            for slot in template.slots
            if slot.placement == "anchored"
        ],
    }
    return resolved_output, runtime


def _run_round(
    *,
    template: ParsedTemplate,
    assignment: Mapping[str, Any],
    fitted: Mapping[str, Any],
    assets: Mapping[str, Any],
    input_metadata: Mapping[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    resolved, runtime = build_fitted_runtime(
        template=template,
        assignment=assignment,
        fitted_content=fitted,
        assets=assets,
        input_metadata=input_metadata,
    )
    layout = build_flow_layout(template, resolved, runtime)
    report = validate_flow_layout(layout, template)
    return layout, report


def evaluate_fitting_reflow(
    *,
    template: ParsedTemplate,
    narrative: Mapping[str, Any],
    content: Mapping[str, Any],
    assets: Mapping[str, Any],
    assignment: Mapping[str, Any],
    round_1_content: Mapping[str, Any],
    round_2_content: Mapping[str, Any] | None = None,
    input_metadata: Mapping[str, Any] | None = None,
) -> tuple[dict[str, Any], list[tuple[dict[str, Any], dict[str, Any]]]]:
    """Evaluate one or two rounds, never silently continuing past round 2."""
    assignment_report = validate_slot_assignment(
        assignment,
        template=template,
        narrative=narrative,
        content=content,
        assets=assets,
    )
    if not assignment_report["valid"]:
        raise AgentWorkflowError("Slot Assignment is invalid")
    fitted_1_report = validate_fitted_content(
        round_1_content,
        template=template,
        narrative=narrative,
        content=content,
        assets=assets,
        assignment=assignment,
        expected_round=1,
    )
    if not fitted_1_report["valid"]:
        raise AgentWorkflowError("round 1 fitted content is invalid")

    round_results = [
        _run_round(
            template=template,
            assignment=assignment,
            fitted=round_1_content,
            assets=assets,
            input_metadata=input_metadata or {},
        )
    ]
    first_layout, first_report = round_results[0]
    first_feasible = (
        first_layout["status"] == "feasible" and first_report["feasible"]
    )
    if first_feasible:
        if round_2_content is not None:
            raise AgentWorkflowError(
                "round 2 is forbidden because round 1 is already feasible"
            )
        outcome = "feasible"
        next_action = "none"
    elif round_2_content is None:
        outcome = "needs_refit"
        next_action = "prepare_content_fitting_round_2"
    else:
        fitted_2_report = validate_fitted_content(
            round_2_content,
            template=template,
            narrative=narrative,
            content=content,
            assets=assets,
            assignment=assignment,
            expected_round=2,
            previous_fitted=round_1_content,
        )
        if not fitted_2_report["valid"]:
            raise AgentWorkflowError("round 2 fitted content is invalid")
        round_results.append(
            _run_round(
                template=template,
                assignment=assignment,
                fitted=round_2_content,
                assets=assets,
                input_metadata=input_metadata or {},
            )
        )
        final_layout, final_report = round_results[-1]
        if (
            final_layout["status"] == "feasible"
            and final_report["feasible"]
        ):
            outcome = "feasible"
            next_action = "none"
        else:
            outcome = "feasibility_failure"
            next_action = "stop_and_report_infeasibility"

    round_summaries = []
    for index, (layout, report) in enumerate(round_results, start=1):
        round_summaries.append(
            {
                "round": index,
                "layout_status": layout["status"],
                "layout_validation_valid": report["valid"],
                "feasible": report["feasible"],
                "overflow_by_flow_group": [
                    {
                        "flow_group_id": group["flow_group_id"],
                        "overflow": group["overflow"],
                    }
                    for group in layout["flow_groups"]
                ],
                "issue_codes": sorted(
                    {issue["code"] for issue in layout["issues"]}
                ),
                "font_size_reduction_used": layout["font_policy"][
                    "font_size_reduction_used"
                ],
                "below_minimum_font_size_used": layout["font_policy"][
                    "below_minimum_font_size_used"
                ],
            }
        )
    report = {
        "artifact_type": (
            "paper2poster.experimental.svg_flow.fitting_reflow_report"
        ),
        "schema_version": "1.0.0",
        "document_id": assignment["document_id"],
        "template_id": template.template_id,
        "template_version": template.template_version,
        "maximum_fitting_rounds": MAX_FITTING_ROUNDS,
        "rounds_used": len(round_results),
        "outcome": outcome,
        "next_action": next_action,
        "font_policy": {
            "font_size_reduction_allowed": False,
            "below_minimum_font_size_allowed": False,
        },
        "rounds": round_summaries,
    }
    return report, round_results


def run_fitting_reflow(
    *,
    template_svg: str | Path,
    template_manifest: str | Path,
    poster_narrative: str | Path,
    poster_content_draft: str | Path,
    poster_assets: str | Path,
    slot_assignment: str | Path,
    round_1_content: str | Path,
    output_dir: str | Path,
    round_2_content: str | Path | None = None,
) -> dict[str, Any]:
    template = parse_template(template_svg, template_manifest)
    narrative, content, assets = load_phase2_inputs(
        narrative_path=poster_narrative,
        content_path=poster_content_draft,
        assets_path=poster_assets,
    )
    assignment = load_json_object(slot_assignment)
    fitted_1 = load_json_object(round_1_content)
    fitted_2 = (
        load_json_object(round_2_content)
        if round_2_content is not None
        else None
    )
    metadata = {
        "poster_narrative": {
            "path": Path(poster_narrative).name,
            "sha256": file_sha256(poster_narrative),
        },
        "poster_content_draft": {
            "path": Path(poster_content_draft).name,
            "sha256": file_sha256(poster_content_draft),
        },
        "poster_assets": {
            "path": Path(poster_assets).name,
            "sha256": file_sha256(poster_assets),
        },
        "slot_assignment": {
            "path": Path(slot_assignment).name,
            "sha256": file_sha256(slot_assignment),
        },
    }
    report, round_results = evaluate_fitting_reflow(
        template=template,
        narrative=narrative,
        content=content,
        assets=assets,
        assignment=assignment,
        round_1_content=fitted_1,
        round_2_content=fitted_2,
        input_metadata=metadata,
    )
    root = Path(output_dir).expanduser().resolve()
    for index, (layout, validation) in enumerate(round_results, start=1):
        round_root = root / f"round_{index}"
        write_json_atomic(round_root / "flow_layout.json", layout)
        write_json_atomic(
            round_root / "flow_layout_validation_report.json",
            validation,
        )
    write_json_atomic(root / "fitting_reflow_report.json", report)
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Measure fitted content and run at most two deterministic "
            "vertical reflow rounds."
        )
    )
    parser.add_argument("--template-svg", required=True)
    parser.add_argument("--template-manifest", required=True)
    parser.add_argument("--poster-narrative", required=True)
    parser.add_argument("--poster-content-draft", required=True)
    parser.add_argument("--poster-assets", required=True)
    parser.add_argument("--slot-assignment", required=True)
    parser.add_argument("--round-1-content", required=True)
    parser.add_argument("--round-2-content")
    parser.add_argument("--output-dir", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        report = run_fitting_reflow(
            template_svg=args.template_svg,
            template_manifest=args.template_manifest,
            poster_narrative=args.poster_narrative,
            poster_content_draft=args.poster_content_draft,
            poster_assets=args.poster_assets,
            slot_assignment=args.slot_assignment,
            round_1_content=args.round_1_content,
            round_2_content=args.round_2_content,
            output_dir=args.output_dir,
        )
        return 0 if report["outcome"] == "feasible" else 2
    except (AgentWorkflowError, OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
