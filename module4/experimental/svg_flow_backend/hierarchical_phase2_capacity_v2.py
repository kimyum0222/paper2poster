"""Run ReAct compact content through the Slot Capacity v2 Phase 2 gate only."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Mapping

from .hierarchical_assignment import build_hierarchical_assignment, build_lossless_projection, build_pinned_selection
from .hierarchical_common import (
    PROFILE,
    canonical_sha256,
    file_sha256,
    load_hierarchical_template,
    load_json,
    load_phase1_inputs,
    relative_path,
    source_record,
    write_json,
)
from .hierarchical_typography import measure_hierarchical_typography, place_hierarchical_text, resolve_design_tokens
from .slot_capacity_v2 import (
    allocate_slot_capacity,
    build_candidate_typography_measurement,
    build_final_typography_measurement,
    build_fitted_fragment_projection,
    build_fragment_flow_layout,
    validate_resolved_fragment_assignment,
)


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_MODULE3 = REPOSITORY_ROOT / "evaluation/svg-flow-hierarchical-v1/react/blue-contract-v2-copy-compact"
DEFAULT_OUTPUT = REPOSITORY_ROOT / "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase2"
DEFAULT_TEMPLATE_ROOT = Path(__file__).resolve().parent / "templates/central_hero_v2"
DEFAULT_PREVIOUS_SELECTION = DEFAULT_MODULE3 / "module4-phase2/template_selection.flow.json"
DEFAULT_BASELINE = REPOSITORY_ROOT / "evaluation/baselines/svg-flow-content-rich-blue-v2-20260731T163904Z/baseline_manifest.json"


FROZEN_INPUT_HASHES = {
    "poster_content": "964b2eb5c496a2e175cad11b20efa8842717a7c3cb67ec235ab21dc2f2a0824c",
    "poster_spec": "30c75835f43f7131e3e8bf4b89de2a032ccab08ddf1a652e69fbc156f8c71241",
    "poster_assets": "1f0a0fff7d7a41cbe31aaaed1bf0833eec161171e4491d42cdb03768dd3a3711",
}
FROZEN_SOURCE_SVG_HASHES = {
    "central_hero_v2": "b2210d428646991700446e29edc85072641024544e4951876ca6e68b96cfc63e",
    "method_heavy_v2": "186ac28b731fd13b70c6a1cac928a91a93c37476a6b83710d5a0d63f91e59b8a",
    "result_heavy_v2": "0d8ba2d39cbd0985295242b60fe9ba7e841929e546b7bd862159a8cafed1d108",
}
FROZEN_BLUE_CONTRACT_HASH = "4fa2313bf7f18edb967b29411aa974c1c600c2c3a67cf3fced6f60db568751e4"


def _assert_empty_output(output_dir: Path) -> None:
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ValueError(f"Refusing to overwrite an existing Phase 2 directory: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)


def _immutable_checks(paths: Mapping[str, Path], template_root: Path) -> dict[str, Any]:
    input_checks = {
        key: {
            "path": relative_path(paths[key], REPOSITORY_ROOT),
            "expected_sha256": expected,
            "actual_sha256": file_sha256(paths[key]),
            "unchanged": file_sha256(paths[key]) == expected,
        }
        for key, expected in FROZEN_INPUT_HASHES.items()
    }
    template_catalog = template_root.parent
    svg_checks = {}
    for template_id, expected in FROZEN_SOURCE_SVG_HASHES.items():
        path = template_catalog / template_id / "template.svg"
        actual = file_sha256(path)
        svg_checks[template_id] = {"path": relative_path(path, REPOSITORY_ROOT), "expected_sha256": expected, "actual_sha256": actual, "unchanged": actual == expected}
    contract_path = template_catalog / "blue_v2_hierarchical_design_contract.json"
    actual_contract = file_sha256(contract_path)
    return {
        "compact_inputs": input_checks,
        "all_compact_inputs_unchanged": all(item["unchanged"] for item in input_checks.values()),
        "source_templates": svg_checks,
        "all_source_templates_unchanged": all(item["unchanged"] for item in svg_checks.values()),
        "blue_design_contract": {"path": relative_path(contract_path, REPOSITORY_ROOT), "expected_sha256": FROZEN_BLUE_CONTRACT_HASH, "actual_sha256": actual_contract, "unchanged": actual_contract == FROZEN_BLUE_CONTRACT_HASH},
    }


def _artifact_record(path: Path, value: Mapping[str, Any], output_dir: Path) -> dict[str, Any]:
    return {"path": relative_path(path, output_dir), "sha256": file_sha256(path), "artifact_type": value.get("artifact_type"), "schema_version": value.get("schema_version")}


def _build_gate(
    *,
    output_dir: Path,
    document_id: str,
    immutable: Mapping[str, Any],
    artifacts: Mapping[str, tuple[Path, Mapping[str, Any]]],
    reports: Mapping[str, Mapping[str, Any]],
    template_id: str,
) -> dict[str, Any]:
    forbidden = [
        "runtime_template.svg", "runtime_template_record.json", "poster_flow.svg",
        "flow_render_manifest.json", "flow_render_report.json", "poster_flow_preview.png",
        "poster_flow_preview_highres.png", "revision_plan.json",
    ]
    forbidden_present = [name for name in forbidden if (output_dir / name).exists()]
    validations = {key: bool(value.get("valid", False)) for key, value in reports.items()}
    feasibility = {key: bool(value.get("feasible", value.get("valid", False))) for key, value in reports.items()}
    hash_chain = {}
    for name, (_, value) in artifacts.items():
        source_ok = True
        source_issues = []
        for source_name, record in value.get("source", {}).items():
            if not isinstance(record, Mapping) or "path" not in record or "sha256" not in record:
                continue
            path = Path(str(record["path"]))
            if not path.is_absolute():
                path = (output_dir / path).resolve()
            if not path.is_file() or file_sha256(path) != record["sha256"]:
                source_ok = False
                source_issues.append(source_name)
        hash_chain[name] = {"valid": source_ok, "issues": source_issues}
    all_passed = (
        immutable["all_compact_inputs_unchanged"]
        and immutable["all_source_templates_unchanged"]
        and immutable["blue_design_contract"]["unchanged"]
        and all(validations.values())
        and all(feasibility.values())
        and all(item["valid"] for item in hash_chain.values())
        and not forbidden_present
    )
    return {
        "artifact_type": "paper2poster.experimental.svg_flow.capacity_typography_feasibility_report",
        "schema_version": "1.0.0",
        "profile": PROFILE,
        "document_id": document_id,
        "scope": {
            "paper": "react",
            "phase": 2,
            "template_id": template_id,
            "terminal_artifact": "flow_text_layout.json",
            "runtime_template_compiler_invoked": False,
            "renderer_invoked": False,
            "preview_invoked": False,
            "module5_invoked": False,
            "external_api_or_network_invoked": False,
        },
        "artifact_chain": {name: _artifact_record(path, value, output_dir) for name, (path, value) in artifacts.items()},
        "checks": {
            "immutable_inputs": immutable,
            "template_selection_pinned": artifacts["template_selection"][1]["selected_template_id"] == "central_hero_v2" and not artifacts["template_selection"][1]["migration"]["selection_changed"],
            "validation_reports_valid": validations,
            "validation_reports_feasible": feasibility,
            "hash_chain": hash_chain,
            "flow_layout_final_geometry_truth": artifacts["flow_layout"][1]["quality"]["final_geometry_truth"],
            "forbidden_outputs_absent": not forbidden_present,
            "forbidden_outputs_present": forbidden_present,
            "phase_boundary_respected": not forbidden_present,
        },
        "status": "passed" if all_passed else "failed",
        "runtime_allowed": bool(all_passed),
        "exit_code": 0 if all_passed else 2,
        "errors": [] if all_passed else [{"code": "CAPACITY_TYPOGRAPHY_FEASIBILITY_FAILED", "severity": "error", "message": "At least one immutable-input, capacity, typography, layout, or placement gate failed."}],
    }


def run_capacity_phase2(
    *,
    module3_dir: Path,
    output_dir: Path,
    template_svg: Path,
    template_manifest: Path,
    previous_selection: Path,
) -> dict[str, Any]:
    paths, values = load_phase1_inputs(module3_dir)
    template = load_hierarchical_template(template_svg, template_manifest, expected_template_id="central_hero_v2")
    if template.slot_capacity_policy is None or template.slot_capacity_policy.get("policy_id") != "blue_v2_slot_capacity_v2":
        raise ValueError("central_hero_v2 does not resolve Slot Capacity Policy v2")
    immutable = _immutable_checks(paths, template_manifest.parent)
    if not immutable["all_compact_inputs_unchanged"] or not immutable["all_source_templates_unchanged"] or not immutable["blue_design_contract"]["unchanged"]:
        raise ValueError(f"Immutable input verification failed: {immutable}")
    _assert_empty_output(output_dir)

    selection_path = output_dir / "template_selection.flow.json"
    selection = build_pinned_selection(paths=paths, values=values, template=template, old_selection_path=previous_selection, output_dir=output_dir)
    write_json(selection_path, selection)

    home_assignment_path = output_dir / "home_slot_assignment.flow.json"
    home_assignment, home_report = build_hierarchical_assignment(template=template, selection=selection, selection_path=selection_path, paths=paths, content=values["poster_content"], spec=values["poster_spec"], assets=values["poster_assets"], output_dir=output_dir)
    write_json(home_assignment_path, home_assignment)
    write_json(output_dir / "home_slot_assignment_validation_report.json", home_report)

    home_fitted_path = output_dir / "home_fitted_poster_content.flow.json"
    home_fitted, home_fitted_report = build_lossless_projection(template=template, assignment=home_assignment, assignment_path=home_assignment_path, content=values["poster_content"], content_path=paths["poster_content"], spec=values["poster_spec"], output_dir=output_dir)
    write_json(home_fitted_path, home_fitted)
    write_json(output_dir / "home_fitted_projection_validation_report.json", home_fitted_report)

    tokens_path = output_dir / "resolved_design_tokens.json"
    tokens = resolve_design_tokens(template=template, document_id=values["poster_content"]["document_id"], output_dir=output_dir)
    write_json(tokens_path, tokens)

    home_measurement, home_measurement_report = measure_hierarchical_typography(template=template, fitted=home_fitted, fitted_path=home_fitted_path, tokens=tokens, tokens_path=tokens_path, assets=values["poster_assets"], assets_path=paths["poster_assets"], output_dir=output_dir)
    write_json(output_dir / "home_typography_measurement_validation_report.json", home_measurement_report)

    candidate_path = output_dir / "candidate_typography_measurement.json"
    candidates, candidate_report = build_candidate_typography_measurement(template=template, content=values["poster_content"], content_path=paths["poster_content"], spec=values["poster_spec"], assets=values["poster_assets"], assets_path=paths["poster_assets"], home_assignment=home_assignment, home_assignment_path=home_assignment_path, tokens=tokens, tokens_path=tokens_path, output_dir=output_dir)
    write_json(candidate_path, candidates)
    write_json(output_dir / "candidate_typography_measurement_validation_report.json", candidate_report)

    policy_source_path = (template_manifest.parent / template.slot_capacity_policy["source"]["path"]).resolve()
    policy = load_json(policy_source_path)
    policy_path = output_dir / "slot_capacity_policy.json"
    write_json(policy_path, policy)
    plan_path = output_dir / "slot_capacity_plan.json"
    plan, capacity_report, fragment_assignment = allocate_slot_capacity(template=template, content=values["poster_content"], home_assignment=home_assignment, home_assignment_path=home_assignment_path, candidates=candidates, candidates_path=candidate_path, policy=policy, policy_path=policy_path, output_dir=output_dir)
    write_json(plan_path, plan)
    write_json(output_dir / "slot_capacity_validation_report.json", capacity_report)
    assignment_path = output_dir / "resolved_fragment_assignment.json"
    write_json(assignment_path, fragment_assignment)
    fragment_assignment_report = validate_resolved_fragment_assignment(value=fragment_assignment, template=template, content=values["poster_content"], home_assignment=home_assignment, candidates=candidates, capacity_plan=plan)
    write_json(output_dir / "resolved_fragment_assignment_validation_report.json", fragment_assignment_report)

    fragment_path = output_dir / "fitted_fragment_projection.json"
    fitted, fitted_report = build_fitted_fragment_projection(template=template, content=values["poster_content"], content_path=paths["poster_content"], spec=values["poster_spec"], assignment=fragment_assignment, assignment_path=assignment_path, output_dir=output_dir)
    write_json(fragment_path, fitted)
    write_json(output_dir / "fitted_fragment_projection_validation_report.json", fitted_report)

    reports: dict[str, Mapping[str, Any]] = {
        "home_assignment": home_report,
        "home_fitted_projection": home_fitted_report,
        "home_typography": home_measurement_report,
        "candidate_typography": candidate_report,
        "slot_capacity": capacity_report,
        "resolved_fragment_assignment": fragment_assignment_report,
        "fitted_fragment_projection": fitted_report,
    }
    artifacts: dict[str, tuple[Path, Mapping[str, Any]]] = {
        "template_selection": (selection_path, selection),
        "home_slot_assignment": (home_assignment_path, home_assignment),
        "home_fitted_content": (home_fitted_path, home_fitted),
        "resolved_design_tokens": (tokens_path, tokens),
        "candidate_typography_measurement": (candidate_path, candidates),
        "slot_capacity_policy": (policy_path, policy),
        "slot_capacity_plan": (plan_path, plan),
        "resolved_fragment_assignment": (assignment_path, fragment_assignment),
        "fitted_fragment_projection": (fragment_path, fitted),
    }
    if plan["status"] == "allocated" and all(bool(item.get("valid", False)) for item in reports.values()):
        measurement_path = output_dir / "flow_typography_measurement.json"
        measurement, measurement_report = build_final_typography_measurement(fitted=fitted, fitted_path=fragment_path, candidates=candidates, candidates_path=candidate_path, home_measurement=home_measurement, tokens=tokens, tokens_path=tokens_path, assets=values["poster_assets"], assets_path=paths["poster_assets"], output_dir=output_dir)
        write_json(measurement_path, measurement)
        write_json(output_dir / "typography_measurement_validation_report.json", measurement_report)
        reports["typography_measurement"] = measurement_report
        artifacts["typography_measurement"] = (measurement_path, measurement)

        layout_path = output_dir / "flow_layout.json"
        layout, layout_report = build_fragment_flow_layout(template=template, fitted=fitted, fitted_path=fragment_path, measurement=measurement, measurement_path=measurement_path, tokens=tokens, tokens_path=tokens_path, capacity_plan=plan, capacity_plan_path=plan_path, output_dir=output_dir)
        write_json(layout_path, layout)
        write_json(output_dir / "flow_layout_validation_report.json", layout_report)
        reports["flow_layout"] = layout_report
        artifacts["flow_layout"] = (layout_path, layout)

        text_layout_path = output_dir / "flow_text_layout.json"
        text_layout, text_report = place_hierarchical_text(layout=layout, layout_path=layout_path, measurement=measurement, measurement_path=measurement_path, output_dir=output_dir, schema_version="4.0.0")
        write_json(text_layout_path, text_layout)
        write_json(output_dir / "flow_text_layout_validation_report.json", text_report)
        reports["flow_text_layout"] = text_report
        artifacts["flow_text_layout"] = (text_layout_path, text_layout)

    gate = _build_gate(output_dir=output_dir, document_id=values["poster_content"]["document_id"], immutable=immutable, artifacts=artifacts, reports=reports, template_id=template.template_id)
    write_json(output_dir / "capacity_typography_feasibility_report.json", gate)
    summary = {
        "artifact_type": "paper2poster.experimental.svg_flow.capacity_phase2_summary",
        "schema_version": "1.0.0",
        "profile": PROFILE,
        "document_id": values["poster_content"]["document_id"],
        "status": gate["status"],
        "output_directory": relative_path(output_dir, REPOSITORY_ROOT),
        "capacity_allocation_hash": plan["allocation_hash"],
        "support_fragments": plan["support_fragments"],
        "flow_groups": plan["flow_groups"],
        "warnings": plan["warnings"],
        "failures": plan["failures"],
        "immutable_hashes": immutable,
        "phase_boundary": gate["scope"],
    }
    write_json(output_dir / "phase2_capacity_summary.json", summary)
    return gate


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module3-dir", type=Path, default=DEFAULT_MODULE3)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--template-svg", type=Path, default=DEFAULT_TEMPLATE_ROOT / "template.svg")
    parser.add_argument("--template-manifest", type=Path, default=DEFAULT_TEMPLATE_ROOT / "template_manifest.json")
    parser.add_argument("--previous-selection", type=Path, default=DEFAULT_PREVIOUS_SELECTION)
    return parser


def main() -> int:
    args = _parser().parse_args()
    report = run_capacity_phase2(module3_dir=args.module3_dir.resolve(), output_dir=args.output_dir.resolve(), template_svg=args.template_svg.resolve(), template_manifest=args.template_manifest.resolve(), previous_selection=args.previous_selection.resolve())
    print(f"Capacity/Typography Phase 2 {report['status']}: {args.output_dir.resolve()}")
    return int(report["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = ["run_capacity_phase2"]
