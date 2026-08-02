"""ResNet-only Runtime Template Compiler orchestration for Phase 3."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from .hierarchical_common import write_json
from .runtime_template_comparison import build_shadow_comparison
from .runtime_template_compiler import compile_runtime_template
from .runtime_template_validator import validate_runtime_template


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_PHASE2 = REPOSITORY_ROOT / "evaluation/svg-flow-hierarchical-v1/resnet/module4-phase2"
DEFAULT_MODULE3 = REPOSITORY_ROOT / "evaluation/svg-flow-hierarchical-v1/resnet/module3"
DEFAULT_OUTPUT = REPOSITORY_ROOT / "evaluation/svg-flow-hierarchical-v1/resnet/module4-phase3"
DEFAULT_TEMPLATE_ROOT = Path(__file__).resolve().parent / "templates/method_heavy_v2"
DEFAULT_OLD_RUNTIME = REPOSITORY_ROOT / "evaluation/svg-flow-content-rich/resnet/runtime_template/template.svg"
DEFAULT_OLD_RECORD = REPOSITORY_ROOT / "evaluation/svg-flow-content-rich/resnet/runtime_template_record.json"
ALLOWED_OUTPUTS = {
    "runtime_template.svg", "runtime_template_record.json", "runtime_template_validation_report.json",
    "runtime_template_comparison_report.json",
}
FORBIDDEN_OUTPUTS = {
    "scaffold_instance.svg", "poster_flow.svg", "flow_render_manifest.json", "flow_render_report.json",
    "poster_flow_preview.png", "render_manifest.json", "render_report.json",
}


def run_phase3(
    *, phase2_dir: Path, module3_dir: Path, output_dir: Path, template_svg: Path,
    template_manifest: Path, old_runtime_svg: Path, old_runtime_record: Path,
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    preexisting_forbidden = sorted(name for name in FORBIDDEN_OUTPUTS if (output_dir / name).exists())
    if preexisting_forbidden:
        raise RuntimeError(f"Phase 3 output contains forbidden artifacts: {preexisting_forbidden}")
    runtime_path, record = compile_runtime_template(
        source_svg=template_svg, source_manifest=template_manifest, phase2_dir=phase2_dir,
        module3_dir=module3_dir, output_dir=output_dir,
    )
    record_path = output_dir / "runtime_template_record.json"; write_json(record_path, record)
    validation = validate_runtime_template(runtime_svg=runtime_path, record=record, record_base_dir=output_dir)
    write_json(output_dir / "runtime_template_validation_report.json", validation)
    comparison = build_shadow_comparison(
        old_runtime_svg=old_runtime_svg, old_runtime_record=old_runtime_record, new_runtime_svg=runtime_path,
        new_runtime_record=record, output_dir=output_dir,
    )
    write_json(output_dir / "runtime_template_comparison_report.json", comparison)
    actual_files = {item.name for item in output_dir.iterdir() if item.is_file()}
    unexpected = sorted(actual_files - ALLOWED_OUTPUTS)
    result = {
        "status": "passed" if validation["valid"] and not unexpected else "failed", "exit_code": 0 if validation["valid"] and not unexpected else 2,
        "runtime_template": runtime_path, "runtime_template_record": record_path,
        "validation_report": output_dir / "runtime_template_validation_report.json",
        "comparison_report": output_dir / "runtime_template_comparison_report.json", "unexpected_outputs": unexpected,
    }
    return result


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase2-dir", type=Path, default=DEFAULT_PHASE2)
    parser.add_argument("--module3-dir", type=Path, default=DEFAULT_MODULE3)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--template-svg", type=Path, default=DEFAULT_TEMPLATE_ROOT / "template.svg")
    parser.add_argument("--template-manifest", type=Path, default=DEFAULT_TEMPLATE_ROOT / "template_manifest.json")
    parser.add_argument("--old-runtime-svg", type=Path, default=DEFAULT_OLD_RUNTIME)
    parser.add_argument("--old-runtime-record", type=Path, default=DEFAULT_OLD_RECORD)
    return parser


def main() -> int:
    args = _parser().parse_args()
    result = run_phase3(
        phase2_dir=args.phase2_dir.resolve(), module3_dir=args.module3_dir.resolve(), output_dir=args.output_dir.resolve(),
        template_svg=args.template_svg.resolve(), template_manifest=args.template_manifest.resolve(),
        old_runtime_svg=args.old_runtime_svg.resolve(), old_runtime_record=args.old_runtime_record.resolve(),
    )
    print(f"Phase 3 {result['status']}: {args.output_dir.resolve()}")
    return int(result["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = ["run_phase3"]
