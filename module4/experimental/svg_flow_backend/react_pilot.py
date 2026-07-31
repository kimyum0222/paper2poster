"""Run complete offline SVG Flow pilots without touching formal baselines."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sys
from typing import Any, Mapping

from module3.common import (
    file_sha256,
    load_json_object,
    spec_schema,
    validation_errors,
    write_json_atomic,
)
from module4.svg_preview_renderer import render_svg_preview

from .agent_common import AgentWorkflowError, load_phase2_inputs
from .comparison import build_comparison_bundle
from .content_fitting import validate_fitted_content
from .fitting_reflow import build_fitted_runtime, evaluate_fitting_reflow
from .flow_render_validator import build_flow_render_report
from .flow_renderer import build_flow_render_outputs
from .flow_typography import build_flow_text_layout
from .scaffold_renderer import render_scaffold
from .slot_assignment import validate_slot_assignment
from .template_selection import (
    load_template_catalog,
    validate_template_selection,
)
from .template_parser import parse_template
from .validators import (
    validate_parsed_template,
    validate_scaffold,
)


PILOT_VERSION = "1.1.0"


class ReactPilotError(RuntimeError):
    """Backward-compatible error for immutable SVG Flow pilot failures."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _snapshot(directory: Path) -> dict[str, str]:
    return {
        path.relative_to(directory).as_posix(): file_sha256(path)
        for path in sorted(directory.rglob("*"))
        if path.is_file()
    }


def _copy(source: Path, destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)
    return destination


def _require_valid(
    label: str,
    report: Mapping[str, Any],
) -> None:
    if not report.get("valid"):
        errors = report.get("errors", [])
        details = "; ".join(
            f"{item.get('path', '$')}: {item.get('message', item)}"
            for item in errors[:10]
        )
        raise ReactPilotError(f"{label} validation failed: {details}")


def run_flow_pilot(
    *,
    dataset_name: str,
    poster_narrative: str | Path,
    poster_content: str | Path,
    poster_spec: str | Path,
    poster_assets: str | Path,
    template_svg: str | Path,
    template_manifest: str | Path,
    slot_assignment: str | Path,
    fitted_content: str | Path,
    baseline_dir: str | Path,
    output_root: str | Path,
    dpi: float = 150.0,
    template_selection: str | Path | None = None,
) -> dict[str, Any]:
    """Build one named pilot; never write into its baseline directory."""
    normalized_dataset = dataset_name.strip()
    if not normalized_dataset:
        raise ReactPilotError("dataset_name must not be empty")
    dataset_slug = normalized_dataset.lower().replace(" ", "-")
    if not all(
        character.isalnum() or character == "-"
        for character in dataset_slug
    ):
        raise ReactPilotError(
            "dataset_name may contain only letters, digits, spaces, or hyphens"
        )
    source_paths = {
        name: Path(value).expanduser().resolve()
        for name, value in {
            "poster_narrative": poster_narrative,
            "poster_content": poster_content,
            "poster_spec": poster_spec,
            "poster_assets": poster_assets,
            "template_svg": template_svg,
            "template_manifest": template_manifest,
            "slot_assignment": slot_assignment,
            "fitted_content": fitted_content,
        }.items()
    }
    if template_selection is not None:
        source_paths["template_selection"] = (
            Path(template_selection).expanduser().resolve()
        )
    baseline = Path(baseline_dir).expanduser().resolve()
    output = Path(output_root).expanduser().resolve()
    try:
        output.relative_to(baseline)
    except ValueError:
        pass
    else:
        raise ReactPilotError(
            "output_root must not be inside the current baseline"
        )
    if output == baseline:
        raise ReactPilotError("output_root must differ from baseline_dir")
    required_baseline = (
        "layout.json",
        "text_layout.json",
        "poster.svg",
        "preview.png",
        "render_manifest.json",
        "render_report.json",
    )
    missing = [
        name for name in required_baseline if not (baseline / name).is_file()
    ]
    if missing:
        raise ReactPilotError(
            f"baseline directory is incomplete: {missing}"
        )
    baseline_before = _snapshot(baseline)

    template = parse_template(
        source_paths["template_svg"],
        source_paths["template_manifest"],
    )
    narrative, content, assets = load_phase2_inputs(
        narrative_path=source_paths["poster_narrative"],
        content_path=source_paths["poster_content"],
        assets_path=source_paths["poster_assets"],
    )
    spec = load_json_object(source_paths["poster_spec"])
    spec_errors = validation_errors(spec, spec_schema())
    if spec_errors:
        raise ReactPilotError(
            "poster_spec validation failed: "
            + "; ".join(
                f"{item['path']}: {item['message']}"
                for item in spec_errors[:10]
            )
        )
    document_ids = {
        narrative["document_id"],
        content["document_id"],
        spec["document_id"],
        assets["document_id"],
    }
    if len(document_ids) != 1:
        raise ReactPilotError("Module 3 input document IDs differ")

    assignment = load_json_object(source_paths["slot_assignment"])
    fitted = load_json_object(source_paths["fitted_content"])
    template_selection_report: dict[str, Any] | None = None
    if "template_selection" in source_paths:
        _, catalog_by_id = load_template_catalog()
        selection = load_json_object(source_paths["template_selection"])
        template_selection_report = validate_template_selection(
            selection,
            content=content,
            spec=spec,
            catalog_by_id=catalog_by_id,
        )
        _require_valid(
            "template_selection",
            template_selection_report,
        )
        if (
            selection["selected_template_id"] != template.template_id
            or selection["selected_template_version"]
            != template.template_version
        ):
            raise ReactPilotError(
                "validated template selection differs from supplied template"
            )
    assignment_report = validate_slot_assignment(
        assignment,
        template=template,
        narrative=narrative,
        content=content,
        assets=assets,
    )
    _require_valid("slot_assignment", assignment_report)
    fitted_report = validate_fitted_content(
        fitted,
        template=template,
        narrative=narrative,
        content=content,
        assets=assets,
        assignment=assignment,
        expected_round=int(fitted["fitting_round"]),
    )
    _require_valid("fitted_poster_content", fitted_report)

    flow_dir = output / "flow-backend"
    baseline_output_dir = output / "baseline"
    comparison_dir = output / "comparison"
    flow_dir.mkdir(parents=True, exist_ok=True)
    baseline_output_dir.mkdir(parents=True, exist_ok=True)
    comparison_dir.mkdir(parents=True, exist_ok=True)
    assignment_copy = _copy(
        source_paths["slot_assignment"],
        flow_dir / "slot_assignment.json",
    )
    fitted_copy = _copy(
        source_paths["fitted_content"],
        flow_dir / "fitted_poster_content.json",
    )
    if "template_selection" in source_paths:
        _copy(
            source_paths["template_selection"],
            flow_dir / "template_selection.json",
        )
        assert template_selection_report is not None
        write_json_atomic(
            flow_dir / "template_selection_validation_report.json",
            template_selection_report,
        )
    write_json_atomic(flow_dir / "parsed_template.json", template.as_dict())
    write_json_atomic(
        flow_dir / "parsed_template_validation_report.json",
        validate_parsed_template(template.as_dict()),
    )
    write_json_atomic(
        flow_dir / "slot_assignment_validation_report.json",
        assignment_report,
    )
    write_json_atomic(
        flow_dir / "fitted_content_validation_report.json",
        fitted_report,
    )

    input_metadata = {
        name: {
            "path": path.name,
            "sha256": file_sha256(path),
        }
        for name, path in source_paths.items()
    }
    fitting_report, rounds = evaluate_fitting_reflow(
        template=template,
        narrative=narrative,
        content=content,
        assets=assets,
        assignment=assignment,
        round_1_content=fitted,
        input_metadata=input_metadata,
    )
    write_json_atomic(
        flow_dir / "fitting_reflow_report.json",
        fitting_report,
    )
    if fitting_report["outcome"] != "feasible":
        for index, (layout, layout_report) in enumerate(rounds, start=1):
            write_json_atomic(
                flow_dir / f"flow_layout_round_{index}.json",
                layout,
            )
            write_json_atomic(
                flow_dir
                / f"flow_layout_round_{index}_validation_report.json",
                layout_report,
            )
        raise ReactPilotError(
            "template-aware fitting did not produce a feasible Flow Layout"
        )
    flow_layout, layout_report = rounds[-1]
    _require_valid("flow_layout", layout_report)
    flow_layout_path = flow_dir / "flow_layout.json"
    layout_report_path = flow_dir / "flow_layout_validation_report.json"
    write_json_atomic(flow_layout_path, flow_layout)
    write_json_atomic(layout_report_path, layout_report)
    resolved, _runtime = build_fitted_runtime(
        template=template,
        assignment=assignment,
        fitted_content=fitted,
        assets=assets,
        input_metadata=input_metadata,
    )
    write_json_atomic(flow_dir / "resolved_slot_assignment.json", resolved)

    scaffold_path = render_scaffold(
        template,
        flow_layout,
        flow_dir / "scaffold_instance.svg",
        mode="debug",
    )
    scaffold_report = validate_scaffold(scaffold_path, flow_layout)
    write_json_atomic(
        flow_dir / "scaffold_validation_report.json",
        scaffold_report,
    )
    _require_valid("scaffold_instance.svg", scaffold_report)

    text_layout_path = flow_dir / "flow_text_layout.json"
    text_report_path = (
        flow_dir / "flow_text_layout_validation_report.json"
    )
    _text_layout, text_report = build_flow_text_layout(
        template=template,
        assignment_path=assignment_copy,
        flow_layout_path=flow_layout_path,
        fitted_content_path=fitted_copy,
        poster_content_path=source_paths["poster_content"],
        output_path=text_layout_path,
        validation_report_path=text_report_path,
    )
    _require_valid("flow_text_layout", text_report)

    svg_path = flow_dir / "poster_flow.svg"
    manifest_path = flow_dir / "flow_render_manifest.json"
    build_flow_render_outputs(
        template=template,
        assignment_path=assignment_copy,
        flow_layout_path=flow_layout_path,
        fitted_content_path=fitted_copy,
        flow_text_layout_path=text_layout_path,
        poster_assets_path=source_paths["poster_assets"],
        svg_output_path=svg_path,
        manifest_output_path=manifest_path,
    )
    render_report_path = flow_dir / "flow_render_report.json"
    render_report = build_flow_render_report(
        template=template,
        assignment_path=assignment_copy,
        flow_layout_path=flow_layout_path,
        fitted_content_path=fitted_copy,
        flow_text_layout_path=text_layout_path,
        poster_assets_path=source_paths["poster_assets"],
        poster_content_path=source_paths["poster_content"],
        manifest_path=manifest_path,
        svg_path=svg_path,
        output_path=render_report_path,
        extra_input_paths={
            "poster_narrative": source_paths["poster_narrative"],
            "poster_spec": source_paths["poster_spec"],
            **(
                {
                    "template_selection": (
                        source_paths["template_selection"]
                    )
                }
                if "template_selection" in source_paths
                else {}
            ),
        },
    )
    if not render_report["valid"]:
        raise ReactPilotError(
            "full flow render validation failed; preview generation stopped"
        )

    preview_path = flow_dir / "poster_flow_preview.png"
    render_svg_preview(
        svg_path,
        output_path=preview_path,
        manifest_path=flow_dir / "flow_preview_manifest.json",
        dpi=dpi,
    )
    flow_preview = _copy(preview_path, flow_dir / "flow_preview.png")

    _copy(baseline / "poster.svg", baseline_output_dir / "baseline_poster.svg")
    _copy(
        baseline / "render_manifest.json",
        baseline_output_dir / "baseline_render_manifest.json",
    )
    _copy(
        baseline / "render_report.json",
        baseline_output_dir / "baseline_render_report.json",
    )
    _copy(
        baseline / "layout.json",
        baseline_output_dir / "baseline_layout.json",
    )
    comparison = build_comparison_bundle(
        dataset_name=normalized_dataset,
        baseline_preview_source=baseline / "preview.png",
        baseline_output_dir=baseline_output_dir,
        flow_preview_source=flow_preview,
        comparison_output_dir=comparison_dir,
        metric_arguments={
            "poster_narrative_path": source_paths["poster_narrative"],
            "poster_content_path": source_paths["poster_content"],
            "poster_spec_path": source_paths["poster_spec"],
            "poster_assets_path": source_paths["poster_assets"],
            "fitted_content_path": fitted_copy,
            "assignment_path": assignment_copy,
            "baseline_layout_path": baseline / "layout.json",
            "baseline_manifest_path": baseline / "render_manifest.json",
            "baseline_report_path": baseline / "render_report.json",
            "flow_layout_path": flow_layout_path,
            "flow_text_layout_path": text_layout_path,
            "flow_manifest_path": manifest_path,
            "flow_report_path": render_report_path,
        },
    )

    baseline_after = _snapshot(baseline)
    if baseline_after != baseline_before:
        raise ReactPilotError(
            "current ReAct baseline changed during pilot execution"
        )
    result = {
        "artifact_type": (
            "paper2poster.experimental.svg_flow.flow_pilot_report"
        ),
        "schema_version": PILOT_VERSION,
        "document_id": narrative["document_id"],
        "generated_at": _utc_now(),
        "status": "passed",
        "scope": {
            "dataset": normalized_dataset,
            "formal_module4_replaced": False,
            "resnet_processed": dataset_slug == "resnet",
            "llama_processed": dataset_slug == "llama",
            "module5_refinement_used": False,
            "external_network_or_api_used": False,
        },
        "validation": {
            "template_selection": (
                template_selection_report["valid"]
                if template_selection_report is not None
                else None
            ),
            "slot_assignment": assignment_report["valid"],
            "fitted_content": fitted_report["valid"],
            "flow_layout": layout_report["valid"],
            "typography": text_report["valid"],
            "scaffold": scaffold_report["valid"],
            "full_render": render_report["valid"],
            "full_render_failed_checks": render_report["summary"][
                "failed_check_count"
            ],
        },
        "baseline_preserved": True,
        "outputs": {
            "flow_poster": str(svg_path),
            "flow_preview": str(flow_preview),
            "poster_flow_preview": str(preview_path),
            "side_by_side": str(comparison["side_by_side"]),
            "comparison_report": str(comparison["comparison_report"]),
        },
        "artifact_hashes": {
            "poster_flow.svg": file_sha256(svg_path),
            "flow_render_manifest.json": file_sha256(manifest_path),
            "flow_render_report.json": file_sha256(render_report_path),
            "poster_flow_preview.png": file_sha256(preview_path),
            "side_by_side.png": file_sha256(
                comparison["side_by_side"]
            ),
        },
        "comparison_summary": {
            "inputs_same": comparison["metrics"]["inputs"][
                "same_inputs"
            ],
            "figures_same": comparison["metrics"]["figures"][
                "same_asset_hashes"
            ],
            "compressed_block_count": comparison["metrics"]["content"][
                "compressed_block_count"
            ],
            "baseline": comparison["metrics"]["baseline"],
            "flow": comparison["metrics"]["flow"],
        },
    }
    write_json_atomic(
        output / f"{dataset_slug}_flow_pilot_report.json",
        result,
    )
    return result


def run_react_pilot(**kwargs: Any) -> dict[str, Any]:
    """Backward-compatible ReAct-only wrapper used by existing callers."""
    return run_flow_pilot(dataset_name="ReAct", **kwargs)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Run the complete offline ReAct-only SVG Flow pilot without "
            "replacing formal Module 4."
        )
    )
    parser.add_argument("--poster-narrative", required=True)
    parser.add_argument("--poster-content", required=True)
    parser.add_argument("--poster-spec", required=True)
    parser.add_argument("--poster-assets", required=True)
    parser.add_argument("--template-svg", required=True)
    parser.add_argument("--template-manifest", required=True)
    parser.add_argument("--slot-assignment", required=True)
    parser.add_argument("--fitted-content", required=True)
    parser.add_argument("--baseline-dir", required=True)
    parser.add_argument("--output-root", required=True)
    parser.add_argument("--dpi", type=float, default=150.0)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        report = run_react_pilot(
            poster_narrative=args.poster_narrative,
            poster_content=args.poster_content,
            poster_spec=args.poster_spec,
            poster_assets=args.poster_assets,
            template_svg=args.template_svg,
            template_manifest=args.template_manifest,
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


__all__ = [
    "ReactPilotError",
    "build_parser",
    "run_flow_pilot",
    "run_react_pilot",
]
