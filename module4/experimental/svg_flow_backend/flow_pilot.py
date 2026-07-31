"""Generic CLI for one validated SVG Flow paper pilot."""

from __future__ import annotations

import argparse
import json
import sys

from .agent_common import AgentWorkflowError
from .react_pilot import ReactPilotError, run_flow_pilot


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Run one offline SVG Flow pilot and compare it with an immutable "
            "formal Module 4 baseline."
        )
    )
    parser.add_argument("--dataset-name", required=True)
    parser.add_argument("--poster-narrative", required=True)
    parser.add_argument("--poster-content", required=True)
    parser.add_argument("--poster-spec", required=True)
    parser.add_argument("--poster-assets", required=True)
    parser.add_argument("--template-svg", required=True)
    parser.add_argument("--template-manifest", required=True)
    parser.add_argument("--template-selection", required=True)
    parser.add_argument("--slot-assignment", required=True)
    parser.add_argument("--fitted-content", required=True)
    parser.add_argument("--baseline-dir", required=True)
    parser.add_argument("--output-root", required=True)
    parser.add_argument("--dpi", type=float, default=150.0)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        report = run_flow_pilot(
            dataset_name=args.dataset_name,
            poster_narrative=args.poster_narrative,
            poster_content=args.poster_content,
            poster_spec=args.poster_spec,
            poster_assets=args.poster_assets,
            template_svg=args.template_svg,
            template_manifest=args.template_manifest,
            template_selection=args.template_selection,
            slot_assignment=args.slot_assignment,
            fitted_content=args.fitted_content,
            baseline_dir=args.baseline_dir,
            output_root=args.output_root,
            dpi=args.dpi,
        )
    except (
        AgentWorkflowError,
        ReactPilotError,
        OSError,
        ValueError,
    ) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = ["build_parser", "main", "run_flow_pilot"]
