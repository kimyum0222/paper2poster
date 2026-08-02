"""Run Fragment-aware Hierarchical SVG population and Full Validation only."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from .fragment_hierarchical_full_validator import validate_fragment_hierarchical_poster
from .fragment_hierarchical_renderer import (
    BACKEND_VERSION,
    MANIFEST_VERSION,
    RENDERER_VERSION,
    FragmentHierarchicalRendererError,
    render_fragment_hierarchical_svg,
)
from .hierarchical_common import write_json


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_MODULE3 = REPOSITORY_ROOT / "evaluation/svg-flow-hierarchical-v1/react/blue-contract-v2-copy-compact"
DEFAULT_PHASE2 = REPOSITORY_ROOT / "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase2"
DEFAULT_PHASE3 = REPOSITORY_ROOT / "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase3"
DEFAULT_OUTPUT = REPOSITORY_ROOT / "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase4a"
ALLOWED_OUTPUTS = {
    "poster_flow.svg", "flow_render_manifest.json", "flow_render_report.json",
    "phase4a_v2_summary.md",
}
FORBIDDEN_OUTPUTS = {
    "poster_flow_preview.png", "poster_flow_preview_highres.png", "preview_manifest.json",
    "side_by_side.png", "visual_critic.json", "revision_plan.json",
    "refinement_report.json", "runtime_template.svg",
}


def _route(message: str) -> str:
    lowered = message.lower()
    if any(marker in lowered for marker in ("runtime", "placeholder", "fragment runtime")):
        return "phase3"
    if any(marker in lowered for marker in ("layout", "line box", "typography", "geometry", "asset", "capacity", "route")):
        return "phase2"
    if any(marker in lowered for marker in ("content", "visible", "atom", "title")):
        return "content"
    return "phase4a"


def _summary(manifest: dict[str, Any], report: dict[str, Any]) -> str:
    counts = manifest.get("hierarchy", {}).get("counts", {})
    output = manifest.get("output", {})
    lines = [
        "# Fragment-aware Hierarchical SVG Flow — Phase 4A v2",
        "",
        f"Status: **{report.get('status', 'failed')}**",
        "",
        "The validated Fragment Runtime v3 was populated directly. Flow Layout v4 and Flow Text Layout v4 remained the exclusive geometry and text truths.",
        "",
        "## Deterministic coverage",
        "",
        f"- Logical Macro Sections: {counts.get('logical_macro_sections', 0)}",
        f"- Home Fragments: {counts.get('home_fragments', 0)}",
        f"- Support Fragments: {counts.get('support_fragments', 0)}",
        f"- Macro Headers: {counts.get('macro_headers', 0)}",
        f"- Subsections: {counts.get('subsections', 0)}",
        f"- Primitives: {counts.get('primitives', 0)}",
        f"- Text blocks: {output.get('text_block_count', 0)}",
        f"- Text lines: {output.get('text_line_count', 0)}",
        f"- Embedded Visuals: {output.get('embedded_image_count', 0)}",
        f"- Runtime placeholders consumed once: {output.get('runtime_placeholder_count', 0)}",
        f"- Full Validator v3 checks: {len(report.get('checks', {}))}",
        f"- Validation errors: {len(report.get('errors', []))}",
        f"- Structured warnings: {len(report.get('warnings', []))}",
        "",
        "No PNG Preview, side-by-side, Visual Critic, revision, refinement, Module 5, external API, or network request was run.",
        "All Phase 2/3, Module 3, Runtime, source-template, and baseline artifacts remained read-only.",
    ]
    if report.get("warnings"):
        lines.extend(["", "## Warnings", ""])
        for warning in report["warnings"]:
            lines.append(f"- `{warning.get('code', 'WARNING')}`")
    if report.get("errors"):
        lines.extend(["", "## Failure routing", ""])
        for key, count in report.get("failure_routing", {}).items():
            lines.append(f"- `{key}`: {count}")
    return "\n".join(lines) + "\n"


def _failed(output_dir: Path, message: str) -> dict[str, Any]:
    route = _route(message)
    manifest = {
        "artifact_type": "paper2poster.experimental.svg_flow.fragment_hierarchical_render_manifest",
        "schema_version": MANIFEST_VERSION,
        "profile": "svg_flow_hierarchical",
        "document_id": None,
        "status": "failed",
        "identity": {"backend_version": BACKEND_VERSION, "renderer_version": RENDERER_VERSION},
        "failure": {"code": "FRAGMENT_PHASE4A_RENDER_FAILED", "message": message, "route": route},
        "phase_boundary": {"phase": "4A-v2", "poster_svg_generated": False, "preview_generated": False, "module5_invoked": False},
    }
    report = {
        "artifact_type": "paper2poster.experimental.svg_flow.fragment_hierarchical_render_report",
        "schema_version": "3.0.0",
        "profile": "svg_flow_hierarchical",
        "document_id": None,
        "validator_version": "3.0.0",
        "status": "failed", "valid": False, "checks": {}, "metrics": {},
        "errors": [{"code": "FRAGMENT_PHASE4A_RENDER_FAILED", "path": "$", "message": message, "severity": "error", "route": route}],
        "warnings": [], "failure_routing": {route: 1},
        "phase_boundary": {"phase": "4A-v2", "preview_generated": False, "module5_invoked": False},
    }
    write_json(output_dir / "flow_render_manifest.json", manifest)
    write_json(output_dir / "flow_render_report.json", report)
    (output_dir / "phase4a_v2_summary.md").write_text(_summary(manifest, report), encoding="utf-8")
    return {"status": "failed", "exit_code": 2, "manifest": manifest, "report": report}


def _assert_empty(output_dir: Path) -> None:
    if output_dir.exists() and any(output_dir.iterdir()):
        raise RuntimeError(f"Refusing to overwrite a non-empty Phase 4A v2 directory: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)


def run_fragment_phase4a(
    *, runtime_dir: Path, phase2_dir: Path, module3_dir: Path, output_dir: Path,
) -> dict[str, Any]:
    _assert_empty(output_dir)
    try:
        poster_path, manifest = render_fragment_hierarchical_svg(
            runtime_dir=runtime_dir, phase2_dir=phase2_dir,
            module3_dir=module3_dir, output_dir=output_dir,
        )
    except (FragmentHierarchicalRendererError, OSError, ValueError, KeyError) as exc:
        return _failed(output_dir, str(exc))
    manifest_path = output_dir / "flow_render_manifest.json"
    write_json(manifest_path, manifest)
    report = validate_fragment_hierarchical_poster(
        poster_svg=poster_path, manifest=manifest, manifest_base_dir=output_dir,
    )
    report_path = output_dir / "flow_render_report.json"
    write_json(report_path, report)
    summary_path = output_dir / "phase4a_v2_summary.md"
    summary_path.write_text(_summary(manifest, report), encoding="utf-8")
    actual = {item.name for item in output_dir.iterdir() if item.is_file()}
    unexpected = sorted(actual - ALLOWED_OUTPUTS)
    forbidden = sorted(actual & FORBIDDEN_OUTPUTS)
    if actual != ALLOWED_OUTPUTS or unexpected or forbidden:
        report["status"] = "failed"
        report["valid"] = False
        report["errors"].append({
            "code": "PHASE4A_OUTPUT_BOUNDARY", "path": str(output_dir),
            "message": f"Output set differs: actual={sorted(actual)}",
            "severity": "error", "route": "phase4a",
        })
        report["failure_routing"]["phase4a"] = report["failure_routing"].get("phase4a", 0) + 1
        write_json(report_path, report)
        summary_path.write_text(_summary(manifest, report), encoding="utf-8")
    return {
        "status": report["status"], "exit_code": 0 if report["valid"] else 2,
        "poster_svg": poster_path, "manifest_path": manifest_path,
        "report_path": report_path, "summary_path": summary_path,
        "manifest": manifest, "report": report,
        "unexpected_outputs": unexpected, "forbidden_outputs": forbidden,
    }


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime-dir", type=Path, default=DEFAULT_PHASE3)
    parser.add_argument("--phase2-dir", type=Path, default=DEFAULT_PHASE2)
    parser.add_argument("--module3-dir", type=Path, default=DEFAULT_MODULE3)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    return parser


def main() -> int:
    args = _parser().parse_args()
    result = run_fragment_phase4a(
        runtime_dir=args.runtime_dir.resolve(), phase2_dir=args.phase2_dir.resolve(),
        module3_dir=args.module3_dir.resolve(), output_dir=args.output_dir.resolve(),
    )
    print(f"Fragment-aware Phase 4A v2 {result['status']}: {args.output_dir.resolve()}")
    return int(result["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = ["ALLOWED_OUTPUTS", "run_fragment_phase4a"]
