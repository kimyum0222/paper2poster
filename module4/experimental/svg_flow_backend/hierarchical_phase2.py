"""Manifest-driven orchestration for hierarchical SVG Flow Phase 2."""

from __future__ import annotations

import argparse
import importlib
import importlib.util
from pathlib import Path
from typing import Any, Mapping

from .hierarchical_assignment import build_hierarchical_assignment, build_lossless_projection, build_pinned_selection
from .hierarchical_common import PROFILE, file_sha256, load_hierarchical_template, load_json, load_phase1_inputs, relative_path, source_record, write_json
from .hierarchical_flow_layout import build_hierarchical_flow_layout
from .hierarchical_typography import measure_hierarchical_typography, place_hierarchical_text, resolve_design_tokens


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_MODULE3 = REPOSITORY_ROOT / "evaluation/svg-flow-hierarchical-v1/resnet/module3"
DEFAULT_OUTPUT = REPOSITORY_ROOT / "evaluation/svg-flow-hierarchical-v1/resnet/module4-phase2"
DEFAULT_TEMPLATE_ROOT = Path(__file__).resolve().parent / "templates/method_heavy_v2"
DEFAULT_OLD_SELECTION = REPOSITORY_ROOT / "evaluation/svg-flow-content-rich/resnet/template_selection.flow.json"
DEFAULT_BASELINE_MANIFEST = REPOSITORY_ROOT / "evaluation/baselines/svg-flow-content-rich-blue-v2-20260731T163904Z/baseline_manifest.json"


def _import_status(module_name: str) -> dict[str, Any]:
    found = importlib.util.find_spec(module_name) is not None
    if not found:
        return {"package_found": False, "importable": False, "error": "module_not_found"}
    try:
        importlib.import_module(module_name)
    except Exception as exc:  # Environment audit only; the Preview backend is not invoked.
        detail = str(exc).splitlines()[0] if str(exc) else "import_failed"
        return {"package_found": True, "importable": False, "error": f"{type(exc).__name__}: {detail}"}
    return {"package_found": True, "importable": True, "error": None}


def _source_hash_issues(artifact: Mapping[str, Any], output_dir: Path) -> list[dict[str, str]]:
    issues = []
    for name, record in artifact.get("source", {}).items():
        if not isinstance(record, Mapping) or "path" not in record or "sha256" not in record:
            continue
        path = Path(str(record["path"]))
        if not path.is_absolute(): path = (output_dir / path).resolve()
        if not path.is_file():
            issues.append({"source": name, "path": str(path), "problem": "missing"})
        elif file_sha256(path) != record["sha256"]:
            issues.append({"source": name, "path": str(path), "problem": "sha256_mismatch"})
    return issues


def _baseline_checks(baseline_manifest_path: Path) -> dict[str, Any]:
    baseline = load_json(baseline_manifest_path)
    source_templates = baseline["source_templates"]
    checks = {}
    for paper in ("react", "resnet", "llama"):
        record = source_templates[paper]
        path = REPOSITORY_ROOT / record["template_svg_path"]
        actual = file_sha256(path)
        checks[paper] = {"template_id": record["template_id"], "path": relative_path(path, REPOSITORY_ROOT), "expected_sha256": record["template_svg_sha256"], "actual_sha256": actual, "unchanged": actual == record["template_svg_sha256"]}
    return {"baseline_manifest_path": relative_path(baseline_manifest_path, REPOSITORY_ROOT), "baseline_manifest_sha256": file_sha256(baseline_manifest_path), "source_svg_checks": checks, "all_source_svgs_unchanged": all(item["unchanged"] for item in checks.values())}


def _feasibility_report(
    *,
    output_dir: Path,
    document_id: str,
    artifacts: Mapping[str, tuple[Path, Mapping[str, Any]]],
    reports: Mapping[str, Mapping[str, Any]],
    baseline_manifest_path: Path,
    paper_slug: str,
    template_id: str,
) -> dict[str, Any]:
    hash_issues = {name: _source_hash_issues(value, output_dir) for name, (_, value) in artifacts.items()}
    hash_chain_valid = not any(hash_issues.values())
    baseline = _baseline_checks(baseline_manifest_path)
    forbidden_names = ["runtime_template.svg", "runtime_template_record.json", "scaffold_instance.svg", "poster_flow.svg", "flow_render_manifest.json", "flow_render_report.json", "poster_flow_preview.png"]
    forbidden_present = [name for name in forbidden_names if (output_dir / name).exists()]
    report_validity = {name: bool(value.get("valid", False)) for name, value in reports.items()}
    report_feasibility = {name: bool(value.get("feasible", value.get("valid", False))) for name, value in reports.items()}
    all_gates = hash_chain_valid and baseline["all_source_svgs_unchanged"] and not forbidden_present and all(report_validity.values()) and all(report_feasibility.values())
    return {
        "artifact_type": "paper2poster.experimental.svg_flow.phase2_feasibility_report",
        "schema_version": "1.0.0",
        "profile": PROFILE,
        "document_id": document_id,
        "scope": {"paper": paper_slug, "phase": 2, "template_id": template_id, "terminal_artifact": "flow_text_layout.json", "runtime_template_compiler_invoked": False, "renderer_invoked": False, "preview_invoked": False, "external_api_or_network_invoked": False},
        "artifact_chain": {name: {"path": relative_path(path, output_dir), "sha256": file_sha256(path), "schema_version": value.get("schema_version"), "artifact_type": value.get("artifact_type")} for name, (path, value) in artifacts.items()},
        "checks": {
            "document_id_consistent": len({value.get("document_id") for _, value in artifacts.values()}) == 1,
            "hash_chain_valid": hash_chain_valid,
            "hash_chain_issues": hash_issues,
            "selected_template_fixed": artifacts["template_selection"][1].get("selected_template_id") == template_id and not artifacts["template_selection"][1]["migration"]["selection_changed"],
            "validation_reports_valid": report_validity,
            "validation_reports_feasible": report_feasibility,
            "baseline": baseline,
            "forbidden_outputs_absent": not forbidden_present,
            "forbidden_outputs_present": forbidden_present,
            "phase_boundary_respected": not forbidden_present,
        },
        "environment": {"cairosvg": _import_status("cairosvg"), "pillow": _import_status("PIL"), "png_or_cairo_tests_required_for_exit": False},
        "status": "passed" if all_gates else "failed",
        "exit_code": 0 if all_gates else 2,
        "errors": [] if all_gates else [{"code": "PHASE2_GATE_FAILED", "message": "One or more immutable-input, assignment, typography, layout, or placement gates failed.", "severity": "error"}],
    }


def run_phase2(
    *,
    module3_dir: Path,
    output_dir: Path,
    template_svg: Path,
    template_manifest: Path,
    previous_selection: Path,
    baseline_manifest: Path,
    paper_slug: str = "resnet",
) -> dict[str, Any]:
    paths, values = load_phase1_inputs(module3_dir)
    locked_template_id = str(values["poster_spec"]["selected_template_id"])
    template = load_hierarchical_template(
        template_svg, template_manifest, expected_template_id=locked_template_id
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    selection_path = output_dir / "template_selection.flow.json"
    selection = build_pinned_selection(paths=paths, values=values, template=template, old_selection_path=previous_selection, output_dir=output_dir)
    write_json(selection_path, selection)

    assignment_path = output_dir / "slot_assignment.flow.json"
    assignment, assignment_report = build_hierarchical_assignment(template=template, selection=selection, selection_path=selection_path, paths=paths, content=values["poster_content"], spec=values["poster_spec"], assets=values["poster_assets"], output_dir=output_dir)
    write_json(assignment_path, assignment)
    write_json(output_dir / "slot_assignment_validation_report.json", assignment_report)

    fitted_path = output_dir / "fitted_poster_content.flow.json"
    fitted, fitted_report = build_lossless_projection(template=template, assignment=assignment, assignment_path=assignment_path, content=values["poster_content"], content_path=paths["poster_content"], spec=values["poster_spec"], output_dir=output_dir)
    write_json(fitted_path, fitted)
    write_json(output_dir / "fitted_projection_validation_report.json", fitted_report)

    tokens_path = output_dir / "resolved_design_tokens.json"
    tokens = resolve_design_tokens(template=template, document_id=fitted["document_id"], output_dir=output_dir)
    write_json(tokens_path, tokens)

    measurement_path = output_dir / "flow_typography_measurement.json"
    measurement, measurement_report = measure_hierarchical_typography(template=template, fitted=fitted, fitted_path=fitted_path, tokens=tokens, tokens_path=tokens_path, assets=values["poster_assets"], assets_path=paths["poster_assets"], output_dir=output_dir)
    write_json(measurement_path, measurement)
    write_json(output_dir / "typography_measurement_validation_report.json", measurement_report)

    layout_path = output_dir / "flow_layout.json"
    layout, layout_report = build_hierarchical_flow_layout(template=template, fitted=fitted, fitted_path=fitted_path, measurement=measurement, measurement_path=measurement_path, tokens=tokens, tokens_path=tokens_path, output_dir=output_dir)
    write_json(layout_path, layout)
    write_json(output_dir / "flow_layout_validation_report.json", layout_report)

    text_layout_path = output_dir / "flow_text_layout.json"
    text_layout, text_layout_report = place_hierarchical_text(layout=layout, layout_path=layout_path, measurement=measurement, measurement_path=measurement_path, output_dir=output_dir)
    write_json(text_layout_path, text_layout)
    write_json(output_dir / "flow_text_layout_validation_report.json", text_layout_report)

    artifacts = {
        "template_selection": (selection_path, selection),
        "slot_assignment": (assignment_path, assignment),
        "fitted_content": (fitted_path, fitted),
        "resolved_design_tokens": (tokens_path, tokens),
        "typography_measurement": (measurement_path, measurement),
        "flow_layout": (layout_path, layout),
        "flow_text_layout": (text_layout_path, text_layout),
    }
    reports = {"slot_assignment": assignment_report, "fitted_projection": fitted_report, "typography_measurement": measurement_report, "flow_layout": layout_report, "flow_text_layout": text_layout_report}
    feasibility = _feasibility_report(
        output_dir=output_dir,
        document_id=fitted["document_id"],
        artifacts=artifacts,
        reports=reports,
        baseline_manifest_path=baseline_manifest,
        paper_slug=paper_slug,
        template_id=template.template_id,
    )
    write_json(output_dir / "phase2_feasibility_report.json", feasibility)
    return feasibility


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module3-dir", type=Path, default=DEFAULT_MODULE3)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--template-svg", type=Path, default=DEFAULT_TEMPLATE_ROOT / "template.svg")
    parser.add_argument("--template-manifest", type=Path, default=DEFAULT_TEMPLATE_ROOT / "template_manifest.json")
    parser.add_argument("--previous-selection", type=Path, default=DEFAULT_OLD_SELECTION)
    parser.add_argument("--baseline-manifest", type=Path, default=DEFAULT_BASELINE_MANIFEST)
    parser.add_argument("--paper", default="resnet")
    return parser


def main() -> int:
    args = _parser().parse_args()
    report = run_phase2(module3_dir=args.module3_dir.resolve(), output_dir=args.output_dir.resolve(), template_svg=args.template_svg.resolve(), template_manifest=args.template_manifest.resolve(), previous_selection=args.previous_selection.resolve(), baseline_manifest=args.baseline_manifest.resolve(), paper_slug=args.paper)
    print(f"Phase 2 {report['status']}: {args.output_dir.resolve()}")
    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = ["run_phase2"]
