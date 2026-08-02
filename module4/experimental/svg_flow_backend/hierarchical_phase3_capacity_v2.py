"""Run ReAct Slot Capacity v2 through Fragment-aware Runtime Phase 3 only."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from .fragment_runtime_template_comparison import build_fragment_runtime_comparison
from .fragment_runtime_template_compiler import compile_fragment_runtime_template
from .fragment_runtime_template_validator import validate_fragment_runtime_template
from .hierarchical_common import write_json


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_PHASE2 = REPOSITORY_ROOT / "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase2"
DEFAULT_MODULE3 = REPOSITORY_ROOT / "evaluation/svg-flow-hierarchical-v1/react/blue-contract-v2-copy-compact"
DEFAULT_OUTPUT = REPOSITORY_ROOT / "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase3"
DEFAULT_TEMPLATE = Path(__file__).resolve().parent / "templates/central_hero_v2"
DEFAULT_OLD_RUNTIME = REPOSITORY_ROOT / "evaluation/svg-flow-hierarchical-v1/react/module4-phase3/runtime_template.svg"
DEFAULT_OLD_RECORD = REPOSITORY_ROOT / "evaluation/svg-flow-hierarchical-v1/react/module4-phase3/runtime_template_record.json"
ALLOWED_OUTPUTS = {
    "runtime_template.svg", "runtime_template_record.json",
    "runtime_template_validation_report.json", "runtime_template_comparison_report.json",
}
FORBIDDEN_OUTPUTS = {
    "poster_flow.svg", "flow_render_manifest.json", "flow_render_report.json",
    "render_manifest.json", "render_report.json", "poster_flow_preview.png",
    "poster_flow_preview_highres.png", "side_by_side.png", "revision_plan.json",
}


def _assert_empty(output_dir: Path) -> None:
    if output_dir.exists() and any(output_dir.iterdir()):
        raise RuntimeError(f"Refusing to overwrite an existing Phase 3 directory: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)


def run_fragment_phase3(
    *, phase2_dir: Path, module3_dir: Path, output_dir: Path,
    template_svg: Path, template_manifest: Path,
    old_runtime_svg: Path, old_runtime_record: Path,
) -> dict[str, Any]:
    _assert_empty(output_dir)
    runtime_path, record = compile_fragment_runtime_template(
        source_svg=template_svg, source_manifest=template_manifest,
        phase2_dir=phase2_dir, module3_dir=module3_dir, output_dir=output_dir,
    )
    record_path = output_dir / "runtime_template_record.json"; write_json(record_path, record)
    validation = validate_fragment_runtime_template(
        runtime_svg=runtime_path, record=record, record_base_dir=output_dir,
    )
    validation_path = output_dir / "runtime_template_validation_report.json"; write_json(validation_path, validation)
    if not validation["valid"]:
        return {
            "status": "failed", "exit_code": 2, "runtime_template": runtime_path,
            "runtime_template_record": record_path, "validation_report": validation_path,
            "comparison_report": None, "unexpected_outputs": [],
        }
    comparison = build_fragment_runtime_comparison(
        old_runtime_svg=old_runtime_svg, old_runtime_record=old_runtime_record,
        new_runtime_svg=runtime_path, new_runtime_record=record, output_dir=output_dir,
    )
    comparison_path = output_dir / "runtime_template_comparison_report.json"; write_json(comparison_path, comparison)
    actual = {item.name for item in output_dir.iterdir() if item.is_file()}
    unexpected = sorted(actual - ALLOWED_OUTPUTS)
    forbidden = sorted(actual & FORBIDDEN_OUTPUTS)
    passed = not unexpected and not forbidden and actual == ALLOWED_OUTPUTS
    return {
        "status": "passed" if passed else "failed", "exit_code": 0 if passed else 2,
        "runtime_template": runtime_path, "runtime_template_record": record_path,
        "validation_report": validation_path, "comparison_report": comparison_path,
        "unexpected_outputs": unexpected, "forbidden_outputs": forbidden,
    }


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase2-dir", type=Path, default=DEFAULT_PHASE2)
    parser.add_argument("--module3-dir", type=Path, default=DEFAULT_MODULE3)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--template-svg", type=Path, default=DEFAULT_TEMPLATE / "template.svg")
    parser.add_argument("--template-manifest", type=Path, default=DEFAULT_TEMPLATE / "template_manifest.json")
    parser.add_argument("--old-runtime-svg", type=Path, default=DEFAULT_OLD_RUNTIME)
    parser.add_argument("--old-runtime-record", type=Path, default=DEFAULT_OLD_RECORD)
    return parser


def main() -> int:
    args = _parser().parse_args()
    result = run_fragment_phase3(
        phase2_dir=args.phase2_dir.resolve(), module3_dir=args.module3_dir.resolve(),
        output_dir=args.output_dir.resolve(), template_svg=args.template_svg.resolve(),
        template_manifest=args.template_manifest.resolve(), old_runtime_svg=args.old_runtime_svg.resolve(),
        old_runtime_record=args.old_runtime_record.resolve(),
    )
    print(f"Fragment-aware Runtime Phase 3 {result['status']}: {args.output_dir.resolve()}")
    return int(result["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = ["run_fragment_phase3"]
