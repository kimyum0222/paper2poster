"""Manifest-driven Hierarchical SVG Population + Full Validation orchestration."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from .hierarchical_common import write_json
from .hierarchical_full_validator import validate_hierarchical_poster
from .hierarchical_renderer import HierarchicalRendererError, render_hierarchical_svg


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_MODULE3 = REPOSITORY_ROOT / "evaluation/svg-flow-hierarchical-v1/resnet/module3"
DEFAULT_PHASE2 = REPOSITORY_ROOT / "evaluation/svg-flow-hierarchical-v1/resnet/module4-phase2"
DEFAULT_PHASE3 = REPOSITORY_ROOT / "evaluation/svg-flow-hierarchical-v1/resnet/module4-phase3"
DEFAULT_OUTPUT = REPOSITORY_ROOT / "evaluation/svg-flow-hierarchical-v1/resnet/module4-phase4a"
ALLOWED_OUTPUTS = {"poster_flow.svg", "flow_render_manifest.json", "flow_render_report.json", "phase4a_summary.md"}
FORBIDDEN_OUTPUTS = {
    "scaffold_instance.svg", "poster_flow_preview.png", "flow_preview_manifest.json",
    "visual_critic.json", "revision_plan.json", "refinement_report.json", "runtime_template.svg",
}


def _summary(manifest: dict[str, Any], report: dict[str, Any]) -> str:
    counts = manifest.get("hierarchy", {}).get("counts", {})
    output = manifest.get("output", {})
    warnings = report.get("warnings", [])
    lines = [
        f"# Hierarchical SVG Flow Phase 4A — {manifest.get('phase_boundary', {}).get('paper', 'unknown')}",
        "",
        f"Status: **{report.get('status', 'failed')}**",
        "",
        f"Phase 4A populated the exact validated Phase 3 `{manifest.get('template', {}).get('template_id', 'unknown')}` runtime skeleton. "
        "`flow_layout.json` v2 remained the sole final geometry truth and `flow_text_layout.json` v2 supplied every line and baseline.",
        "",
        "## Output contract",
        "",
        f"- Macro Sections: {counts.get('macro_sections', 0)}",
        f"- Subsections: {counts.get('subsections', 0)}",
        f"- Structured Primitives: {counts.get('primitives', 0)}",
        f"- Text blocks: {output.get('text_block_count', 0)}",
        f"- Embedded, hash-verified assets: {output.get('embedded_image_count', 0)}",
        f"- Runtime placeholders consumed once: {output.get('placeholder_count', 0)}",
        f"- Full Validator v2 checks: {len(report.get('checks', {}))}",
        f"- Validation errors: {len(report.get('errors', []))}",
        f"- Structured warnings: {len(warnings)}",
        "",
        "No scaffold, PNG preview, Phase 4B, Visual Critic, revision, refinement loop, Module 5, network request, or external model call was run.",
        "The Phase 3 runtime artifact and all Phase 1/2/3 inputs were read-only.",
    ]
    if warnings:
        lines.extend(["", "## Warnings", ""])
        for warning in warnings:
            lines.append(f"- `{warning.get('code', 'WARNING')}`: {warning.get('message', warning.get('remaining_height', 'recorded upstream warning'))}")
    if report.get("errors"):
        lines.extend(["", "## Failure routing", ""])
        for route, count in report.get("failure_routing", {}).items(): lines.append(f"- `{route}`: {count}")
    return "\n".join(lines) + "\n"


def _failed_artifacts(output_dir: Path, message: str) -> dict[str, Any]:
    lowered = message.lower()
    route = "phase3" if any(marker in lowered for marker in ("runtime", "placeholder")) else "phase2" if any(marker in lowered for marker in ("layout", "line box", "text", "asset", "aspect ratio", "geometry")) else "phase4a"
    manifest = {
        "artifact_type": "paper2poster.experimental.svg_flow.hierarchical_render_manifest",
        "schema_version": "2.0.0", "profile": "svg_flow_hierarchical", "document_id": None,
        "status": "failed", "failure": {"code": "PHASE4A_RENDER_FAILED", "message": message, "route": route},
        "phase_boundary": {"phase": "4A", "poster_svg_generated": False, "preview_generated": False, "phase4b_invoked": False, "module5_invoked": False, "external_api_or_network_invoked": False},
    }
    report = {
        "artifact_type": "paper2poster.experimental.svg_flow.hierarchical_render_report",
        "schema_version": "2.0.0", "profile": "svg_flow_hierarchical", "document_id": None,
        "validator_version": "2.0.0", "status": "failed", "valid": False, "checks": {}, "metrics": {},
        "errors": [{"code": "PHASE4A_RENDER_FAILED", "path": "$", "message": message, "severity": "error", "route": route}],
        "warnings": [], "failure_routing": {route: 1},
        "phase_boundary": {"phase": "4A", "inputs_mutated": False, "poster_repaired": False, "preview_generated": False, "phase4b_invoked": False, "module5_invoked": False, "external_api_or_network_invoked": False},
    }
    write_json(output_dir / "flow_render_manifest.json", manifest)
    write_json(output_dir / "flow_render_report.json", report)
    (output_dir / "phase4a_summary.md").write_text(_summary(manifest, report), encoding="utf-8")
    return {"status": "failed", "exit_code": 2, "manifest": manifest, "report": report}


def run_phase4a(*, runtime_dir: Path, phase2_dir: Path, module3_dir: Path, output_dir: Path, paper_slug: str = "resnet") -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    forbidden = sorted(name for name in FORBIDDEN_OUTPUTS if (output_dir / name).exists())
    if forbidden: raise RuntimeError(f"Phase 4A output contains forbidden artifacts: {forbidden}")
    try:
        poster_path, manifest = render_hierarchical_svg(runtime_dir=runtime_dir, phase2_dir=phase2_dir, module3_dir=module3_dir, output_dir=output_dir, paper_slug=paper_slug)
    except (HierarchicalRendererError, OSError, ValueError, KeyError) as exc:
        return _failed_artifacts(output_dir, str(exc))
    write_json(output_dir / "flow_render_manifest.json", manifest)
    report = validate_hierarchical_poster(poster_svg=poster_path, manifest=manifest, manifest_base_dir=output_dir)
    write_json(output_dir / "flow_render_report.json", report)
    (output_dir / "phase4a_summary.md").write_text(_summary(manifest, report), encoding="utf-8")
    actual = {item.name for item in output_dir.iterdir() if item.is_file()}
    unexpected = sorted(actual - ALLOWED_OUTPUTS)
    if unexpected:
        report["valid"] = False; report["status"] = "failed"
        report["errors"].append({"code": "UNEXPECTED_OUTPUT", "path": str(output_dir), "message": f"Unexpected Phase 4A outputs: {unexpected}", "severity": "error", "route": "phase4a"})
        report["failure_routing"]["phase4a"] = report["failure_routing"].get("phase4a", 0) + 1
        write_json(output_dir / "flow_render_report.json", report)
        (output_dir / "phase4a_summary.md").write_text(_summary(manifest, report), encoding="utf-8")
    return {
        "status": report["status"], "exit_code": 0 if report["valid"] else 2,
        "poster_svg": poster_path, "manifest_path": output_dir / "flow_render_manifest.json",
        "report_path": output_dir / "flow_render_report.json", "summary_path": output_dir / "phase4a_summary.md",
        "manifest": manifest, "report": report, "unexpected_outputs": unexpected,
    }


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime-dir", type=Path, default=DEFAULT_PHASE3)
    parser.add_argument("--phase2-dir", type=Path, default=DEFAULT_PHASE2)
    parser.add_argument("--module3-dir", type=Path, default=DEFAULT_MODULE3)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--paper", default="resnet")
    return parser


def main() -> int:
    args = _parser().parse_args()
    result = run_phase4a(runtime_dir=args.runtime_dir.resolve(), phase2_dir=args.phase2_dir.resolve(), module3_dir=args.module3_dir.resolve(), output_dir=args.output_dir.resolve(), paper_slug=args.paper)
    print(f"Phase 4A {result['status']}: {args.output_dir.resolve()}")
    return int(result["exit_code"])


if __name__ == "__main__": raise SystemExit(main())


__all__ = ["ALLOWED_OUTPUTS", "run_phase4a"]
