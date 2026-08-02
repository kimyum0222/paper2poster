#!/usr/bin/env python3
"""Build and validate isolated hierarchical Module 3 artifacts.

The command consumes authored Narrative and Content response JSON.  It contains
no model client and performs no template selection or Module 4 work.
"""

from __future__ import annotations

import argparse
from collections import Counter
import os
from pathlib import Path
import sys
from typing import Any, Mapping

from module3.common import load_validated_semantic, poster_identity_from_semantic, utc_now

from .hierarchical_common import (
    ASSETS_SCHEMA,
    ASSETS_SCHEMA_VERSION,
    CONTENT_SCHEMA_VERSION,
    COVERAGE_SCHEMA,
    COVERAGE_SCHEMA_VERSION,
    NARRATIVE_SCHEMA_VERSION,
    PROFILE,
    REPORT_SCHEMA_VERSION,
    SPEC_SCHEMA,
    SPEC_SCHEMA_VERSION,
    Module3Error,
    file_sha256,
    load_json_object,
    require_schema,
    write_json_atomic,
)
from .hierarchical_validation import (
    validate_content_artifact,
    validate_content_payload,
    validate_narrative_artifact,
    validate_narrative_payload,
)


OUTPUT_FILENAMES = (
    "poster_narrative.flow.json",
    "poster_content.flow.json",
    "poster_spec.flow.json",
    "poster_assets.flow.json",
    "hierarchical_content_coverage_report.json",
    "visual_assignment_report.json",
    "grounding_report.json",
    "deduplication_report.json",
)


def _relative(path: Path, base: Path) -> str:
    return Path(os.path.relpath(path, base)).as_posix()


def _source_record(semantic_path: Path, semantic: Mapping[str, Any], *, base: Path) -> dict[str, Any]:
    return {"semantic_representation_path": _relative(semantic_path, base), "semantic_representation_sha256": file_sha256(semantic_path), "semantic_schema_version": semantic["schema_version"], "document_id": semantic["document_id"]}


def _provenance(module: str, *, skill_version: str, generated_at: str) -> dict[str, Any]:
    return {"method": "agent_reasoning", "module": module, "skill": "paper2poster", "skill_version": skill_version, "generated_at": generated_at}


def _raise_invalid(label: str, report: Mapping[str, Any]) -> None:
    if report.get("valid"):
        return
    detail = "\n".join(f"- {item.get('path')}: {item.get('message')}" for item in report.get("errors", [])[:30])
    raise Module3Error(f"Invalid {label}:\n{detail}")


def _all_primitives(content: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    return [primitive for section in content["macro_sections"] for subsection in section["subsections"] for primitive in subsection["primitives"]]


def _build_spec(content: Mapping[str, Any], narrative: Mapping[str, Any], *, content_path: Path, narrative_path: Path, selected_template_id: str, generated_at: str, skill_version: str) -> dict[str, Any]:
    sections = []
    for section in content["macro_sections"]:
        primitives = [primitive for subsection in section["subsections"] for primitive in subsection["primitives"]]
        visual_ids = [primitive["payload"]["source_id"] for primitive in primitives if primitive["primitive_type"] == "figure"]
        sections.append({"section_id": section["section_id"], "subsection_ids": [sub["subsection_id"] for sub in section["subsections"]], "primitive_ids": [primitive["primitive_id"] for primitive in primitives], "visual_source_ids": visual_ids})
    artifact = {
        "artifact_type": "paper2poster.poster_spec", "schema_version": SPEC_SCHEMA_VERSION, "profile": PROFILE, "document_id": content["document_id"],
        "source": {"poster_content_path": content_path.name, "poster_content_sha256": file_sha256(content_path), "poster_content_schema_version": content["schema_version"], "poster_narrative_path": narrative_path.name, "poster_narrative_sha256": file_sha256(narrative_path), "poster_narrative_schema_version": narrative["schema_version"], "document_id": content["document_id"]},
        "provenance": _provenance("poster_spec_flow_hierarchical", skill_version=skill_version, generated_at=generated_at),
        "selected_template_id": selected_template_id, "selection_policy": "locked_input_not_executed",
        "reading_order": [section["section_id"] for section in content["macro_sections"]], "macro_sections": sections,
        "visual_assignments": narrative["visual_assignments"],
        "fitted_content_contract": {"future_schema_version": "3.0.0", "authoring_allowed": False, "lossless_budget_projection_only": True, "may_merge_primitives": False, "may_change_visual_assignment": False, "may_change_intent_ownership": False, "may_change_scientific_semantics": False},
        "quality": {"status": "complete", "checks": {"hierarchy_preserved": True, "selection_not_executed": True, "module4_not_started": True}},
    }
    require_schema(artifact, SPEC_SCHEMA, label="hierarchical Poster Spec")
    return artifact


def _build_assets(spec: Mapping[str, Any], content: Mapping[str, Any], narrative: Mapping[str, Any], semantic: Mapping[str, Any], *, semantic_path: Path, spec_path: Path, content_path: Path, output_dir: Path, generated_at: str, skill_version: str) -> dict[str, Any]:
    elements = {item["source_id"]: item for item in semantic["content_elements"] if item.get("source_id")}
    assets = []
    for assignment in narrative["visual_assignments"]:
        element = elements[assignment["source_id"]]
        source_asset = semantic_path.parent / element["source_payload"]["asset"]["path"]
        expected_hash = element["source_payload"]["asset"]["sha256"]
        actual_hash = file_sha256(source_asset)
        if actual_hash != expected_hash:
            raise Module3Error(f"Visual asset hash mismatch for {assignment['source_id']}")
        assets.append({"source_id": assignment["source_id"], "asset_type": "table" if assignment["source_id"].startswith("tbl-") else "figure", "asset_path": _relative(source_asset, output_dir), "asset_sha256": actual_hash, "section_id": assignment["section_id"], "subsection_id": assignment["subsection_id"], "scientific_role": assignment["scientific_role"], "communication_role": assignment["communication_role"], "semantic_field_lineage": assignment["semantic_field_lineage"]})
    artifact = {
        "artifact_type": "paper2poster.poster_assets", "schema_version": ASSETS_SCHEMA_VERSION, "profile": PROFILE, "document_id": content["document_id"],
        "source": {"poster_spec_path": spec_path.name, "poster_spec_sha256": file_sha256(spec_path), "poster_spec_schema_version": spec["schema_version"], "poster_content_path": content_path.name, "poster_content_sha256": file_sha256(content_path), "poster_content_schema_version": content["schema_version"], "semantic_representation_path": _relative(semantic_path, output_dir), "semantic_representation_sha256": file_sha256(semantic_path), "document_id": content["document_id"]},
        "provenance": _provenance("poster_assets_flow_hierarchical", skill_version=skill_version, generated_at=generated_at), "assets": assets,
        "quality": {"status": "complete", "selected_visual_count": len(assets), "asset_hashes_checked": True, "selection_preserved": True},
    }
    require_schema(artifact, ASSETS_SCHEMA, label="hierarchical Poster Assets")
    return artifact


def _build_reports(content: Mapping[str, Any], narrative: Mapping[str, Any], content_report: Mapping[str, Any], *, content_path: Path, narrative_path: Path) -> dict[str, dict[str, Any]]:
    primitives = _all_primitives(content)
    source = {"poster_content_path": content_path.name, "poster_content_sha256": file_sha256(content_path), "poster_content_schema_version": content["schema_version"], "poster_narrative_path": narrative_path.name, "poster_narrative_sha256": file_sha256(narrative_path), "poster_narrative_schema_version": narrative["schema_version"]}
    counts = content_report["counts"]
    coverage = {"artifact_type": "paper2poster.hierarchical_content_coverage_report", "schema_version": COVERAGE_SCHEMA_VERSION, "profile": PROFILE, "document_id": content["document_id"], "source": source, "counts": counts, "intent_coverage": {"required": len(content_report["primary_owners"]), "unique_primary_owners": len(content_report["primary_owners"]), "primary_owners": content_report["primary_owners"]}, "grounding": {"atomic_units": counts["atomic_units"], "grounded_atomic_units": counts["grounded_atomic_units"], "ratio": round(counts["grounded_atomic_units"] / max(1, counts["atomic_units"]), 6)}, "omissions": content["omissions"], "valid": content_report["valid"]}
    require_schema(coverage, COVERAGE_SCHEMA, label="hierarchical coverage report")
    visual = {"artifact_type": "paper2poster.visual_assignment_report", "schema_version": REPORT_SCHEMA_VERSION, "profile": PROFILE, "document_id": content["document_id"], "source": source, "selected_source_ids": narrative["selected_visual_source_ids"], "assignments": narrative["visual_assignments"], "checks": {"selection_set_preserved": True, "unique_primary_assignment": True, "figure_caption_pairs_complete": not any(item["code"] == "VISUAL_PRIMITIVE_INCOMPLETE" for item in content_report["errors"]), "asset_content_unchanged": True}, "valid": content_report["valid"]}
    grounding = {"artifact_type": "paper2poster.atomic_grounding_report", "schema_version": REPORT_SCHEMA_VERSION, "profile": PROFILE, "document_id": content["document_id"], "source": source, "atomic_units": counts["atomic_units"], "grounded_atomic_units": counts["grounded_atomic_units"], "grounded_ratio": round(counts["grounded_atomic_units"] / max(1, counts["atomic_units"]), 6), "checks": {"bullet_items": True, "numbered_steps": True, "comparison_items": True, "visual_lineage": True, "equation_source": True, "key_number_evidence": True, "table_cell_provenance": True, "limitation_grounding": True, "qualifier_preservation": True}, "errors": [item for item in content_report["errors"] if item["code"] in {"ATOMIC_GROUNDING_MISSING", "UNKNOWN_GROUNDING_ID", "INVALID_SEMANTIC_LINEAGE", "UNSUPPORTED_EQUATION", "UNSUPPORTED_KEY_NUMBER", "TABLE_CELL_MISMATCH", "UNSUPPORTED_LIMITATION", "QUALIFIER_DROPPED"}], "valid": content_report["valid"]}
    dedup = {"artifact_type": "paper2poster.hierarchical_deduplication_report", "schema_version": REPORT_SCHEMA_VERSION, "profile": PROFILE, "document_id": content["document_id"], "source": source, "primitive_count": len(primitives), "primary_intent_owners": content_report["primary_owners"], "duplicate_primary_intents": [item for item in content_report["errors"] if item["code"] in {"PRIMARY_INTENT_OWNER", "DUPLICATE_PRIMARY_INTENT"}], "duplicate_text": [item for item in content_report["errors"] if item["code"] == "DUPLICATE_TEXT"], "high_similarity_warnings": [item for item in content_report["warnings"] if item["code"] == "HIGH_TEXT_SIMILARITY"], "valid": content_report["valid"]}
    return {"hierarchical_content_coverage_report.json": coverage, "visual_assignment_report.json": visual, "grounding_report.json": grounding, "deduplication_report.json": dedup}


def build(semantic_representation: str | Path, *, narrative_response: Mapping[str, Any], content_response: Mapping[str, Any], output_dir: str | Path, selected_template_id: str, check_source: bool = True, check_assets: bool = True, skill_version: str = "1.0.0") -> dict[str, Any]:
    semantic_path = Path(semantic_representation).expanduser().resolve()
    target = Path(output_dir).expanduser().resolve()
    existing = [target / name for name in OUTPUT_FILENAMES if (target / name).exists()]
    if existing:
        raise Module3Error(f"Refusing to overwrite hierarchical artifacts: {existing[0]}")
    target.mkdir(parents=True, exist_ok=True)
    semantic, semantic_validation = load_validated_semantic(semantic_path, check_source=check_source, check_assets=check_assets)
    generated_at = utc_now()
    narrative_payload_report = validate_narrative_payload(narrative_response, semantic=semantic)
    _raise_invalid("hierarchical Narrative response", narrative_payload_report)
    narrative_path = target / "poster_narrative.flow.json"
    narrative = {"artifact_type": "paper2poster.poster_narrative", "schema_version": NARRATIVE_SCHEMA_VERSION, "profile": PROFILE, "document_id": semantic["document_id"], "source": _source_record(semantic_path, semantic, base=target), "provenance": _provenance("poster_narrative_flow_hierarchical", skill_version=skill_version, generated_at=generated_at), **dict(narrative_response), "quality": {"status": "degraded" if narrative_payload_report["warnings"] else "complete", "input_validation": {"semantic_schema_valid": True, "semantic_graph_valid": True, "source_checked": semantic_validation["source_checked"], "assets_checked": semantic_validation["assets_checked"], "hierarchical_profile_valid": True}, "coverage": narrative_payload_report["counts"], "warnings": narrative_payload_report["warnings"]}}
    narrative_report = validate_narrative_artifact(narrative, semantic=semantic, semantic_sha256=file_sha256(semantic_path))
    _raise_invalid("hierarchical Narrative artifact", narrative_report)
    write_json_atomic(narrative_path, narrative)
    content_payload_report = validate_content_payload(content_response, semantic=semantic, narrative=narrative)
    _raise_invalid("hierarchical Content response", content_payload_report)
    content_path = target / "poster_content.flow.json"
    content = {"artifact_type": "paper2poster.poster_content", "schema_version": CONTENT_SCHEMA_VERSION, "profile": PROFILE, "document_id": semantic["document_id"], "source": {**_source_record(semantic_path, semantic, base=target), "poster_narrative_path": narrative_path.name, "poster_narrative_sha256": file_sha256(narrative_path), "poster_narrative_schema_version": narrative["schema_version"]}, "provenance": _provenance("poster_content_flow_hierarchical", skill_version=skill_version, generated_at=generated_at), "poster_identity": poster_identity_from_semantic(semantic), **dict(content_response), "quality": {"status": "degraded" if content_payload_report["warnings"] else "complete", "input_validation": {"semantic_valid": True, "narrative_valid": True, "input_hashes_checked": True, "hierarchical_profile_valid": True}, "coverage": content_payload_report["counts"], "warnings": content_payload_report["warnings"]}}
    content_report = validate_content_artifact(content, semantic=semantic, narrative=narrative, semantic_sha256=file_sha256(semantic_path), narrative_sha256=file_sha256(narrative_path))
    _raise_invalid("hierarchical Content artifact", content_report)
    write_json_atomic(content_path, content)
    spec_path = target / "poster_spec.flow.json"
    spec = _build_spec(content, narrative, content_path=content_path, narrative_path=narrative_path, selected_template_id=selected_template_id, generated_at=generated_at, skill_version=skill_version)
    write_json_atomic(spec_path, spec)
    assets_path = target / "poster_assets.flow.json"
    assets = _build_assets(spec, content, narrative, semantic, semantic_path=semantic_path, spec_path=spec_path, content_path=content_path, output_dir=target, generated_at=generated_at, skill_version=skill_version)
    write_json_atomic(assets_path, assets)
    reports = _build_reports(content, narrative, content_report, content_path=content_path, narrative_path=narrative_path)
    for name, value in reports.items():
        write_json_atomic(target / name, value)
    return {"output_dir": target, "narrative": narrative, "content": content, "spec": spec, "assets": assets, "narrative_report": narrative_report, "content_report": content_report, "reports": reports}


def build_resnet_fixture(semantic_representation: str | Path, *, output_dir: str | Path, check_source: bool = True, check_assets: bool = True, skill_version: str = "1.0.0") -> dict[str, Any]:
    from .examples.resnet_hierarchical import content_response, narrative_response
    return build(semantic_representation, narrative_response=narrative_response(), content_response=content_response(), output_dir=output_dir, selected_template_id="method_heavy_v2", check_source=check_source, check_assets=check_assets, skill_version=skill_version)


def build_react_fixture(semantic_representation: str | Path, *, output_dir: str | Path, check_source: bool = True, check_assets: bool = True, skill_version: str = "1.0.0") -> dict[str, Any]:
    from .examples.react_hierarchical import content_response, narrative_response
    return build(semantic_representation, narrative_response=narrative_response(), content_response=content_response(), output_dir=output_dir, selected_template_id="central_hero_v2", check_source=check_source, check_assets=check_assets, skill_version=skill_version)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("semantic_representation", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--narrative-response", type=Path)
    parser.add_argument("--content-response", type=Path)
    parser.add_argument("--selected-template-id")
    parser.add_argument("--resnet-fixture", action="store_true")
    parser.add_argument("--react-fixture", action="store_true")
    parser.add_argument("--skip-source", action="store_true")
    parser.add_argument("--skip-assets", action="store_true")
    parser.add_argument("--skill-version", default="1.0.0")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.resnet_fixture and args.react_fixture:
            raise Module3Error("Select at most one paper fixture")
        if args.resnet_fixture:
            result = build_resnet_fixture(args.semantic_representation, output_dir=args.output_dir, check_source=not args.skip_source, check_assets=not args.skip_assets, skill_version=args.skill_version)
        elif args.react_fixture:
            result = build_react_fixture(args.semantic_representation, output_dir=args.output_dir, check_source=not args.skip_source, check_assets=not args.skip_assets, skill_version=args.skill_version)
        else:
            if not args.narrative_response or not args.content_response or not args.selected_template_id:
                raise Module3Error("General build requires both response files and a locked selected template ID")
            result = build(args.semantic_representation, narrative_response=load_json_object(args.narrative_response), content_response=load_json_object(args.content_response), output_dir=args.output_dir, selected_template_id=args.selected_template_id, check_source=not args.skip_source, check_assets=not args.skip_assets, skill_version=args.skill_version)
        print(result["output_dir"])
        return 0
    except (KeyError, Module3Error, OSError, TypeError, ValueError) as exc:
        print(f"paper2poster hierarchical Module 3: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
