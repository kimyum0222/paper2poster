"""Offline prepare/save/validate workflow for SVG Flow template selection."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Any, Mapping

from module3.common import file_sha256, spec_schema

from .agent_common import (
    AgentWorkflowError,
    PROMPT_ROOT,
    SCHEMA_ROOT,
    error,
    load_json_object,
    load_phase2_inputs,
    recursive_safety_errors,
    render_prompt,
    validation_errors,
    write_json_atomic,
    write_text_atomic,
)
from .template_parser import parse_template


PACKAGE_ROOT = Path(__file__).resolve().parent
DEFAULT_CATALOG = PACKAGE_ROOT / "templates" / "template_catalog.json"
DEFAULT_TEMPLATES_ROOT = PACKAGE_ROOT / "templates"
CATALOG_SCHEMA = SCHEMA_ROOT / "template-catalog.schema.json"
SELECTION_SCHEMA = SCHEMA_ROOT / "template-selection.schema.json"
SELECTION_ARTIFACT_TYPE = (
    "paper2poster.experimental.svg_flow.template_selection"
)


def _load_inputs(
    *,
    poster_narrative: str | Path,
    poster_content: str | Path,
    poster_spec: str | Path,
    poster_assets: str | Path,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    narrative, content, assets = load_phase2_inputs(
        narrative_path=poster_narrative,
        content_path=poster_content,
        assets_path=poster_assets,
    )
    spec = load_json_object(poster_spec)
    issues = validation_errors(spec, spec_schema())
    if issues:
        details = "\n".join(
            f"- poster_spec{item['path'][1:]}: {item['message']}"
            for item in issues[:20]
        )
        raise AgentWorkflowError(f"Invalid template-selection input:\n{details}")
    if spec.get("document_id") != narrative["document_id"]:
        raise AgentWorkflowError(
            "poster_spec document_id differs from the other Module 3 inputs"
        )
    return narrative, content, spec, assets


def load_template_catalog(
    *,
    catalog_path: str | Path = DEFAULT_CATALOG,
    templates_root: str | Path = DEFAULT_TEMPLATES_ROOT,
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    """Validate the catalog and every referenced SVG/manifest pair."""
    catalog = load_json_object(catalog_path)
    issues = validation_errors(catalog, load_json_object(CATALOG_SCHEMA))
    if issues:
        details = "\n".join(
            f"- {item['path']}: {item['message']}" for item in issues[:20]
        )
        raise AgentWorkflowError(f"Invalid template catalog:\n{details}")
    entries = catalog["templates"]
    ids = [entry["template_id"] for entry in entries]
    families = [entry["family"] for entry in entries]
    if len(ids) != len(set(ids)):
        raise AgentWorkflowError("template catalog has duplicate template_id")
    if set(families) != {
        "method-heavy",
        "result-heavy",
        "story-flow",
        "central-hero",
    }:
        raise AgentWorkflowError(
            "template catalog must cover all four template families"
        )
    root = Path(templates_root).expanduser().resolve()
    by_id: dict[str, dict[str, Any]] = {}
    for entry in entries:
        directory = root / entry["directory"]
        template = parse_template(
            directory / "template.svg",
            directory / "template_manifest.json",
        )
        if (
            template.template_id != entry["template_id"]
            or template.template_version != entry["template_version"]
        ):
            raise AgentWorkflowError(
                f"catalog metadata differs from template {entry['template_id']}"
            )
        flow_slots = [
            slot for slot in template.slots if slot.placement == "flow"
        ]
        hero_slots = [
            slot.id for slot in flow_slots if slot.priority == "hero"
        ]
        multi_visual_slots = [
            slot.id for slot in flow_slots if slot.max_visuals > 1
        ]
        topology = entry["slot_topology"]
        if (
            topology["columns"] != len(template.columns)
            or topology["flow_slots"] != len(flow_slots)
            or topology["hero_slots"] != hero_slots
            or topology["multi_visual_slots"] != multi_visual_slots
        ):
            raise AgentWorkflowError(
                f"catalog topology differs from template {entry['template_id']}"
            )
        by_id[entry["template_id"]] = entry
    return catalog, by_id


def selection_signals(
    *,
    content: Mapping[str, Any],
    spec: Mapping[str, Any],
) -> dict[str, Any]:
    """Return semantic-only signals; never expose asset pixel geometry."""
    section_ids = [section["id"] for section in content["sections"]]
    visuals = list(spec["visual_elements"])
    visuals_by_section: dict[str, list[dict[str, Any]]] = {
        section_id: [] for section_id in section_ids
    }
    for visual in visuals:
        visuals_by_section.setdefault(visual["section_id"], []).append(visual)
    block_types = [
        block["type"]
        for section in content["sections"]
        for block in section["content_blocks"]
        if block["type"] != "figure_caption"
    ]
    return {
        "layout_type": spec["layout"]["type"],
        "section_count": len(section_ids),
        "visual_count": len(visuals),
        "method_block_count": sum(
            value in {"method_steps", "method_summary"}
            for value in block_types
        ),
        "result_block_count": sum(
            value in {"result_highlight", "comparison", "metric"}
            for value in block_types
        ),
        "text_only_section_count": sum(
            not visuals_by_section.get(section_id)
            for section_id in section_ids
        ),
        "multi_visual_section_count": sum(
            len(values) > 1 for values in visuals_by_section.values()
        ),
        "focal_method_visual_count": sum(
            value["display_role"] == "focal_method" for value in visuals
        ),
        "evidence_visual_count": sum(
            value["display_role"] in {"primary_evidence", "comparison"}
            for value in visuals
        ),
        "section_ids": section_ids,
        "visual_source_ids": [
            value["source_id"] for value in visuals
        ],
    }


def candidate_scores(signals: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Score all families deterministically from validated Module 3 semantics."""
    values: list[dict[str, Any]] = []

    def add(template_id: str, score: int, matched: list[str]) -> None:
        values.append(
            {
                "template_id": template_id,
                "score": score,
                "matched_signals": matched,
            }
        )

    matched = []
    score = 0
    if signals["focal_method_visual_count"]:
        score += 2
        matched.append("focal_method_visual")
    if signals["section_count"] <= 4:
        score += 3
        matched.append("compact_section_set")
    if 2 <= signals["visual_count"] <= 3:
        score += 2
        matched.append("compact_visual_set")
    if signals["layout_type"] == "story_flow":
        score += 2
        matched.append("story_flow_with_central_focal_point")
    if signals["method_block_count"]:
        score += 1
        matched.append("method_copy_present")
    add("react_flow_v1", score, matched)

    matched = []
    score = min(6, 3 * signals["method_block_count"])
    if signals["method_block_count"]:
        matched.append("method_copy_present")
    if signals["layout_type"] == "central_method":
        score += 4
        matched.append("central_method_layout")
    if signals["focal_method_visual_count"]:
        score += 2
        matched.append("focal_method_visual")
    if signals["visual_count"] >= 3:
        score += 1
        matched.append("supporting_visuals_available")
    add("method_heavy_v1", score, matched)

    matched = []
    score = min(6, 3 * signals["result_block_count"])
    if signals["result_block_count"]:
        matched.append("result_or_comparison_copy")
    if signals["evidence_visual_count"]:
        score += min(2, signals["evidence_visual_count"])
        matched.append("evidence_visuals")
    if signals["multi_visual_section_count"]:
        score += 2
        matched.append("multi_visual_section")
    if signals["visual_count"] >= 5:
        score += 2
        matched.append("large_visual_set")
    add("result_heavy_v1", score, matched)

    matched = []
    score = 0
    if signals["section_count"] >= 5:
        score += 5
        matched.append("five_or_more_sections")
    if signals["layout_type"] in {"story_flow", "three_column"}:
        score += 2
        matched.append("sequential_layout")
    if signals["text_only_section_count"] >= 3:
        score += 3
        matched.append("several_text_led_sections")
    add("story_flow_v1", score, matched)
    return values


def recommended_template(scores: list[dict[str, Any]]) -> str:
    """Return the highest-scoring template with stable catalog-order ties."""
    return max(scores, key=lambda value: value["score"])["template_id"]


def _context(
    *,
    narrative: Mapping[str, Any],
    content: Mapping[str, Any],
    spec: Mapping[str, Any],
    catalog: Mapping[str, Any],
    input_hashes: Mapping[str, Any],
) -> dict[str, Any]:
    signals = selection_signals(content=content, spec=spec)
    scores = candidate_scores(signals)
    return {
        "artifact_type": (
            "paper2poster.experimental.svg_flow.template_selection_context"
        ),
        "schema_version": "1.0.0",
        "document_id": content["document_id"],
        "paper_signals": signals,
        "candidate_scores": scores,
        "recommended_template_id": recommended_template(scores),
        "templates": catalog["templates"],
        "poster_story": narrative["poster_story"],
        "sections": [
            {
                "id": section["id"],
                "title": section["title"],
                "content_types": [
                    block["type"] for block in section["content_blocks"]
                ],
            }
            for section in content["sections"]
        ],
        "visuals": [
            {
                "source_id": visual["source_id"],
                "section_id": visual["section_id"],
                "display_role": visual["display_role"],
                "size_level": visual["size_level"],
            }
            for visual in spec["visual_elements"]
        ],
        "input_provenance": dict(input_hashes),
        "policies": {
            "agent_may_select_template_only": True,
            "coordinates_allowed": False,
            "svg_xml_allowed": False,
            "copy_rewriting_allowed": False,
        },
    }


def prepare_template_selection(
    *,
    poster_narrative: str | Path,
    poster_content: str | Path,
    poster_spec: str | Path,
    poster_assets: str | Path,
    workspace: str | Path,
    catalog_path: str | Path = DEFAULT_CATALOG,
    templates_root: str | Path = DEFAULT_TEMPLATES_ROOT,
) -> dict[str, str]:
    """Write local prompt/context/schema files for the Codex Agent."""
    narrative, content, spec, _ = _load_inputs(
        poster_narrative=poster_narrative,
        poster_content=poster_content,
        poster_spec=poster_spec,
        poster_assets=poster_assets,
    )
    catalog, _ = load_template_catalog(
        catalog_path=catalog_path,
        templates_root=templates_root,
    )
    paths = {
        "poster_narrative": Path(poster_narrative),
        "poster_content": Path(poster_content),
        "poster_spec": Path(poster_spec),
        "poster_assets": Path(poster_assets),
        "template_catalog": Path(catalog_path),
    }
    hashes = {
        name: {
            "path": path.name,
            "sha256": file_sha256(path),
        }
        for name, path in paths.items()
    }
    context = _context(
        narrative=narrative,
        content=content,
        spec=spec,
        catalog=catalog,
        input_hashes=hashes,
    )
    schema = load_json_object(SELECTION_SCHEMA)
    root = Path(workspace).expanduser().resolve()
    outputs = {
        "context": root / "contexts" / "template_selection_context.json",
        "prompt": root / "prompts" / "template_selection.md",
        "response_schema": (
            root / "schemas" / "template-selection.schema.json"
        ),
        "response": root / "responses" / "template_selection.response.json",
        "output": root / "template_selection.json",
        "validation_report": (
            root / "template_selection_validation_report.json"
        ),
    }
    prompt = render_prompt(
        instructions_path=PROMPT_ROOT / "template_selection.md",
        context=context,
        response_schema=schema,
    )
    write_json_atomic(outputs["context"], context)
    write_text_atomic(outputs["prompt"], prompt)
    write_json_atomic(outputs["response_schema"], schema)
    return {name: str(path) for name, path in outputs.items()}


def validate_template_selection(
    value: Any,
    *,
    content: Mapping[str, Any],
    spec: Mapping[str, Any],
    catalog_by_id: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    """Validate selection references and deterministic scoring."""
    errors = recursive_safety_errors(value)
    errors.extend(
        validation_errors(value, load_json_object(SELECTION_SCHEMA))
    )
    if errors or not isinstance(value, Mapping):
        return {
            "artifact_type": (
                "paper2poster.experimental.svg_flow."
                "template_selection_validation_report"
            ),
            "schema_version": "1.0.0",
            "document_id": (
                value.get("document_id")
                if isinstance(value, Mapping)
                else None
            ),
            "valid": False,
            "checks": {
                "schema": False,
                "references": False,
                "deterministic_scores": False,
                "catalog_match": False,
                "agent_geometry_absent": not any(
                    item["code"] == "FORBIDDEN_GEOMETRY"
                    for item in errors
                ),
                "svg_xml_absent": not any(
                    item["code"] == "FORBIDDEN_SVG_XML"
                    for item in errors
                ),
            },
            "errors": errors,
            "warnings": [],
        }

    if value["document_id"] != content["document_id"]:
        error(
            errors,
            "DOCUMENT_ID_MISMATCH",
            "$.document_id",
            "selection must preserve the Module 3 document_id",
        )
    entry = catalog_by_id.get(value["selected_template_id"])
    if entry is None:
        error(
            errors,
            "UNKNOWN_TEMPLATE",
            "$.selected_template_id",
            "selected template is absent from the validated catalog",
        )
    else:
        if value["selected_template_version"] != entry["template_version"]:
            error(
                errors,
                "TEMPLATE_VERSION_MISMATCH",
                "$.selected_template_version",
                f"expected {entry['template_version']!r}",
            )
        if value["selected_family"] != entry["family"]:
            error(
                errors,
                "TEMPLATE_FAMILY_MISMATCH",
                "$.selected_family",
                f"expected {entry['family']!r}",
            )
    signals = selection_signals(content=content, spec=spec)
    expected_scores = candidate_scores(signals)
    if value["candidate_scores"] != expected_scores:
        error(
            errors,
            "CANDIDATE_SCORE_MISMATCH",
            "$.candidate_scores",
            "candidate scores must exactly preserve deterministic scoring",
        )
    expected_recommendation = recommended_template(expected_scores)
    if value["recommended_template_id"] != expected_recommendation:
        error(
            errors,
            "RECOMMENDATION_MISMATCH",
            "$.recommended_template_id",
            f"expected {expected_recommendation!r}",
        )
    refs = value["source_refs"]
    if set(refs["section_ids"]) != set(signals["section_ids"]):
        error(
            errors,
            "SECTION_REFERENCE_COVERAGE",
            "$.source_refs.section_ids",
            "template selection must reference every supplied Section",
        )
    if set(refs["visual_source_ids"]) != set(
        signals["visual_source_ids"]
    ):
        error(
            errors,
            "VISUAL_REFERENCE_COVERAGE",
            "$.source_refs.visual_source_ids",
            "template selection must reference every supplied visual",
        )
    codes = {item["code"] for item in errors}
    return {
        "artifact_type": (
            "paper2poster.experimental.svg_flow."
            "template_selection_validation_report"
        ),
        "schema_version": "1.0.0",
        "document_id": value["document_id"],
        "valid": not errors,
        "selected_template_id": value["selected_template_id"],
        "recommended_template_id": expected_recommendation,
        "agent_override": (
            value["selected_template_id"] != expected_recommendation
        ),
        "checks": {
            "schema": "JSON_SCHEMA" not in codes,
            "references": not any(
                code.endswith("_REFERENCE_COVERAGE") for code in codes
            ),
            "deterministic_scores": not any(
                code in {"CANDIDATE_SCORE_MISMATCH", "RECOMMENDATION_MISMATCH"}
                for code in codes
            ),
            "catalog_match": not any(
                code in {
                    "UNKNOWN_TEMPLATE",
                    "TEMPLATE_VERSION_MISMATCH",
                    "TEMPLATE_FAMILY_MISMATCH",
                }
                for code in codes
            ),
            "agent_geometry_absent": "FORBIDDEN_GEOMETRY" not in codes,
            "svg_xml_absent": "FORBIDDEN_SVG_XML" not in codes,
        },
        "errors": errors,
        "warnings": [],
    }


def save_template_selection(
    *,
    response: str | Path,
    output: str | Path,
    validation_report: str | Path,
    poster_narrative: str | Path,
    poster_content: str | Path,
    poster_spec: str | Path,
    poster_assets: str | Path,
    catalog_path: str | Path = DEFAULT_CATALOG,
    templates_root: str | Path = DEFAULT_TEMPLATES_ROOT,
) -> dict[str, Any]:
    """Validate an Agent response, then save it atomically."""
    _, content, spec, _ = _load_inputs(
        poster_narrative=poster_narrative,
        poster_content=poster_content,
        poster_spec=poster_spec,
        poster_assets=poster_assets,
    )
    _, catalog_by_id = load_template_catalog(
        catalog_path=catalog_path,
        templates_root=templates_root,
    )
    value = load_json_object(response)
    report = validate_template_selection(
        value,
        content=content,
        spec=spec,
        catalog_by_id=catalog_by_id,
    )
    write_json_atomic(validation_report, report)
    if not report["valid"]:
        details = "\n".join(
            f"- {item['path']}: {item['message']}"
            for item in report["errors"][:20]
        )
        raise AgentWorkflowError(f"Invalid template selection:\n{details}")
    write_json_atomic(output, value)
    return report


def _add_inputs(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--poster-narrative", required=True)
    parser.add_argument("--poster-content", required=True)
    parser.add_argument("--poster-spec", required=True)
    parser.add_argument("--poster-assets", required=True)
    parser.add_argument("--catalog", default=str(DEFAULT_CATALOG))
    parser.add_argument("--templates-root", default=str(DEFAULT_TEMPLATES_ROOT))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Offline SVG Flow template selection workflow."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("prepare")
    _add_inputs(prepare)
    prepare.add_argument("--workspace", required=True)
    save = commands.add_parser("save")
    _add_inputs(save)
    save.add_argument("--response", required=True)
    save.add_argument("--output", required=True)
    save.add_argument("--validation-report", required=True)
    validate = commands.add_parser("validate")
    _add_inputs(validate)
    validate.add_argument("--selection", required=True)
    validate.add_argument("--validation-report", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        common = {
            "poster_narrative": args.poster_narrative,
            "poster_content": args.poster_content,
            "poster_spec": args.poster_spec,
            "poster_assets": args.poster_assets,
            "catalog_path": args.catalog,
            "templates_root": args.templates_root,
        }
        if args.command == "prepare":
            outputs = prepare_template_selection(
                **common,
                workspace=args.workspace,
            )
            for name, path in outputs.items():
                print(f"{name}: {path}")
            return 0
        if args.command == "save":
            report = save_template_selection(
                **common,
                response=args.response,
                output=args.output,
                validation_report=args.validation_report,
            )
        else:
            _, content, spec, _ = _load_inputs(
                poster_narrative=args.poster_narrative,
                poster_content=args.poster_content,
                poster_spec=args.poster_spec,
                poster_assets=args.poster_assets,
            )
            _, catalog_by_id = load_template_catalog(
                catalog_path=args.catalog,
                templates_root=args.templates_root,
            )
            report = validate_template_selection(
                load_json_object(args.selection),
                content=content,
                spec=spec,
                catalog_by_id=catalog_by_id,
            )
            write_json_atomic(args.validation_report, report)
        print("valid" if report["valid"] else "invalid")
        return 0 if report["valid"] else 1
    except (AgentWorkflowError, OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
