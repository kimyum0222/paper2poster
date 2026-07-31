#!/usr/bin/env python3
"""Offline Flow-rich template selection, assignment, fitting, and reflow.

Python only prepares contexts, validates Agent-authored responses, establishes
the local hash chain, and computes deterministic geometry.  It never calls a
model, browser, vision service, network client, or final SVG renderer.
"""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
import re
from string import Template
import sys
from typing import Any, Iterable, Mapping

from module3.common import (
    DEFAULT_SPEC_SCHEMA,
    Module3Error,
    file_sha256,
    json_text,
    load_json_object,
    load_validated_semantic,
    spec_schema,
    validation_errors,
    write_json_atomic,
    write_text_atomic,
)
from module3.flow_rich.common import (
    CONTENT_ROLES,
    CONTENT_SCHEMA,
    NARRATIVE_SCHEMA,
    ROLE_BUDGETS,
    response_schema,
    schema,
)
from module3.flow_rich.validation import (
    QUALIFIER_RE,
    WORD_RE,
    validate_content_artifact,
    validate_narrative_artifact,
)
from module3.validate_poster_assets import (
    DEFAULT_POSTER_ASSETS_SCHEMA,
    load_poster_asset_inputs,
    validate_poster_assets,
)

from .agent_common import (
    AgentWorkflowError,
    bullet_count,
    normalized_numbers,
    recursive_safety_errors,
    template_context,
    word_count,
)
from .fitting_reflow import build_fitted_runtime
from .flow_engine import build_flow_layout
from .models import ParsedTemplate
from .template_parser import parse_template
from .validators import validate_flow_layout


ROOT = Path(__file__).resolve().parent
SCHEMA_ROOT = ROOT / "schemas"
PROMPT_ROOT = ROOT / "prompts"
TEMPLATE_ROOT = ROOT / "templates"
CATALOG_PATH = TEMPLATE_ROOT / "template_catalog.rich.json"
SELECTION_SCHEMA = SCHEMA_ROOT / "template-selection-rich.schema.json"
ASSIGNMENT_SCHEMA = SCHEMA_ROOT / "slot-assignment-rich.schema.json"
FITTED_SCHEMA = SCHEMA_ROOT / "fitted-poster-content-rich.schema.json"
SELECTION_VERSION = "1.1.0"
ASSIGNMENT_VERSION = "3.0.0"
FITTED_VERSION = "2.0.0"


def _error(errors: list[dict[str, Any]], code: str, path: str, message: str) -> None:
    errors.append({"code": code, "path": path, "message": message})


def fitting_reflow_outcome(
    results: list[tuple[Mapping[str, Any], Mapping[str, Any]]],
) -> tuple[str, str]:
    """Resolve the bounded fitting state without scheduling another round."""
    if not results or len(results) > 2:
        raise AgentWorkflowError("Flow-rich fitting permits exactly one or two evaluated rounds")
    layout, validation = results[-1]
    if validation.get("feasible") and layout.get("status") == "feasible":
        return "feasible", "none"
    if len(results) == 1:
        return "needs_refit", "prepare_content_fitting_round_2"
    return "template_switch_required", "stop_and_select_another_template"


def _ref(path: str | Path, value: Mapping[str, Any], document_id: str) -> dict[str, Any]:
    resolved = Path(path).expanduser().resolve()
    return {
        "path": resolved.name,
        "sha256": file_sha256(resolved),
        "schema_version": str(value.get("schema_version", "unknown")),
        "document_id": document_id,
    }


def _require_ref(record: Mapping[str, Any], path: str | Path, value: Mapping[str, Any], document_id: str) -> None:
    expected = _ref(path, value, document_id)
    if dict(record) != expected:
        raise AgentWorkflowError(
            f"Hash-chain reference mismatch for {Path(path).name}"
        )


def _render_prompt(name: str, context: Mapping[str, Any], output_schema: Mapping[str, Any]) -> str:
    source = (PROMPT_ROOT / name).read_text(encoding="utf-8")
    return Template(source).substitute(
        CONTEXT_JSON=f"```json\n{json_text(context)}```",
        SCHEMA_JSON=f"```json\n{json_text(output_schema)}```",
    )


def _write_prepare(
    workspace: str | Path,
    stem: str,
    *,
    context: Mapping[str, Any],
    prompt_name: str,
    output_schema: Mapping[str, Any],
) -> dict[str, str]:
    root = Path(workspace).expanduser().resolve()
    context_path = root / "contexts" / f"{stem}.json"
    prompt_path = root / "prompts" / f"{stem}.md"
    schema_path = root / "schemas" / f"{stem}.schema.json"
    response_path = root / "responses" / f"{stem}.response.json"
    write_json_atomic(context_path, context)
    write_json_atomic(schema_path, output_schema)
    write_text_atomic(prompt_path, _render_prompt(prompt_name, context, output_schema))
    return {
        "context": str(context_path),
        "prompt": str(prompt_path),
        "response_schema": str(schema_path),
        "response": str(response_path),
    }


def _load_rich_inputs(
    *,
    narrative_path: str | Path,
    content_path: str | Path,
    spec_path: str | Path,
    assets_path: str | Path,
    check_assets: bool = True,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    paths = [Path(value).expanduser().resolve() for value in (narrative_path, content_path, spec_path, assets_path)]
    narrative_file, content_file, spec_file, assets_file = paths
    loaded_spec, loaded_content, loaded_narrative, semantic, linked = load_poster_asset_inputs(
        spec_file,
        spec_schema_path=DEFAULT_SPEC_SCHEMA,
        content_schema_path=CONTENT_SCHEMA,
        narrative_schema_path=NARRATIVE_SCHEMA,
        check_source=True,
        check_assets=check_assets,
    )
    if Path(linked["poster_content"]) != content_file or Path(linked["poster_narrative"]) != narrative_file:
        raise AgentWorkflowError("Flow-rich inputs do not match the spec hash chain")
    narrative = load_json_object(narrative_file)
    content = load_json_object(content_file)
    assets = load_json_object(assets_file)
    semantic_path = content_file.parent / content["source"]["semantic_representation_path"]
    semantic_value, _ = load_validated_semantic(semantic_path, check_source=True, check_assets=False)
    n_report = validate_narrative_artifact(narrative, semantic=semantic_value, semantic_path=semantic_path)
    c_report = validate_content_artifact(
        content,
        semantic=semantic_value,
        narrative=narrative,
        semantic_path=semantic_path,
        narrative_path=narrative_file,
    )
    if not n_report["valid"] or not c_report["valid"]:
        raise AgentWorkflowError("Flow-rich Narrative or Content validation failed")
    if loaded_spec != load_json_object(spec_file) or loaded_content != content or loaded_narrative != narrative:
        raise AgentWorkflowError("Resolved Flow-rich artifacts differ from explicit inputs")
    assets_errors = validation_errors(assets, load_json_object(DEFAULT_POSTER_ASSETS_SCHEMA))
    if assets_errors:
        raise AgentWorkflowError("poster_assets.flow.json schema is invalid")
    if assets["source"]["poster_spec_sha256"] != file_sha256(spec_file):
        raise AgentWorkflowError("poster_assets.flow.json does not hash-link poster_spec.flow.json")
    assets_report = validate_poster_assets(
        assets,
        poster_spec=loaded_spec,
        semantic=semantic,
        base_dir=assets_file.parent,
        poster_spec_path=spec_file,
        semantic_path=Path(linked["semantic_representation"]),
        check_assets=check_assets,
        schema_path=DEFAULT_POSTER_ASSETS_SCHEMA,
    )
    if not assets_report["valid"]:
        raise AgentWorkflowError("poster_assets.flow.json validation failed")
    return narrative, content, loaded_spec, assets


def _catalog() -> dict[str, Any]:
    value = load_json_object(CATALOG_PATH)
    if value.get("schema_version") != SELECTION_VERSION:
        raise AgentWorkflowError("Flow-rich template catalog version mismatch")
    return value


def _available_roles(narrative: Mapping[str, Any]) -> list[str]:
    return sorted(
        item["content_role"]
        for item in narrative["content_capabilities"]
        if item["availability"] != "unavailable"
    )


def prepare_selection(
    *, narrative: str | Path, content: str | Path, spec: str | Path,
    assets: str | Path, workspace: str | Path,
) -> dict[str, str]:
    n, c, s, a = _load_rich_inputs(
        narrative_path=narrative, content_path=content, spec_path=spec, assets_path=assets
    )
    catalog = _catalog()
    context = {
        "document_id": n["document_id"],
        "story_archetype": n["poster_story"]["story_archetype"],
        "content_capabilities": n["content_capabilities"],
        "sections": [
            {
                "section_id": section["id"],
                "narrative_role": next(item["narrative_role"] for item in n["sections"] if item["id"] == section["id"]),
                "content_roles": sorted({block["content_role"] for block in section["content_blocks"]}),
                "word_count": sum(word_count(block["text"]) for block in section["content_blocks"]),
            }
            for section in c["sections"]
        ],
        "visuals": [
            {"source_id": item["source_id"], "role": item["role"], "section_ids": item["section_ids"]}
            for item in n["visual_story"]
        ],
        "abstract_layout_type": s["layout"]["type"],
        "asset_count": len(a["assets"]),
        "catalog": catalog,
        "constraints": {"llama_architecture_causality_forbidden": True, "geometry_forbidden": True},
    }
    return _write_prepare(
        workspace, "template_selection.flow", context=context,
        prompt_name="template_selection_rich.md",
        output_schema=response_schema(SELECTION_SCHEMA, "selectionOutput"),
    )


def _selection_report(
    value: Mapping[str, Any], *, narrative: Mapping[str, Any], content: Mapping[str, Any]
) -> dict[str, Any]:
    errors = recursive_safety_errors(value)
    errors.extend(validation_errors(value, response_schema(SELECTION_SCHEMA, "selectionOutput")))
    catalog = _catalog()
    by_id = {item["template_id"]: item for item in catalog["templates"]}
    selected = by_id.get(value.get("selected_template_id"))
    if selected is None:
        _error(errors, "UNKNOWN_TEMPLATE", "$.selected_template_id", str(value.get("selected_template_id")))
    covered = {
        block["content_role"]
        for section in content["sections"]
        for block in section["content_blocks"]
    }
    matched = set(value.get("matched_content_roles", []))
    if matched != covered:
        _error(errors, "MATCHED_ROLE_COVERAGE", "$.matched_content_roles", f"expected {sorted(covered)}")
    return {"valid": not errors, "errors": errors, "warnings": [], "selected": selected}


def save_selection(
    *, response: str | Path, output: str | Path, validation_report: str | Path,
    narrative: str | Path, content: str | Path, spec: str | Path, assets: str | Path,
) -> dict[str, Any]:
    n, c, s, a = _load_rich_inputs(narrative_path=narrative, content_path=content, spec_path=spec, assets_path=assets)
    value = load_json_object(response)
    report = _selection_report(value, narrative=n, content=c)
    if report["valid"]:
        selected = report.pop("selected")
        catalog = _catalog()
        artifact = {
            "artifact_type": "paper2poster.experimental.svg_flow.template_selection",
            "schema_version": SELECTION_VERSION,
            "document_id": n["document_id"],
            "source": {
                "poster_narrative": _ref(narrative, n, n["document_id"]),
                "poster_content": _ref(content, c, n["document_id"]),
                "poster_spec": _ref(spec, s, n["document_id"]),
                "poster_assets": _ref(assets, a, n["document_id"]),
                "template_catalog": _ref(CATALOG_PATH, catalog, n["document_id"]),
            },
            "selected_template_id": selected["template_id"],
            "selected_template_version": selected["template_version"],
            "template_family": selected["family"],
            "matched_content_roles": value["matched_content_roles"],
            "rationale": value["rationale"],
            "warnings": value["warnings"],
        }
        errors = validation_errors(artifact, schema(SELECTION_SCHEMA))
        if errors:
            report["valid"] = False
            report["errors"].extend(errors)
        else:
            write_json_atomic(output, artifact)
    write_json_atomic(validation_report, {key: val for key, val in report.items() if key != "selected"})
    if not report["valid"]:
        raise AgentWorkflowError("Flow-rich Template Selection is invalid")
    return report


def _load_selection(path: str | Path) -> tuple[dict[str, Any], ParsedTemplate]:
    selection = load_json_object(path)
    errors = validation_errors(selection, schema(SELECTION_SCHEMA))
    if errors:
        raise AgentWorkflowError("template_selection.flow.json is invalid")
    _require_ref(
        selection["source"]["template_catalog"],
        CATALOG_PATH,
        _catalog(),
        selection["document_id"],
    )
    target = TEMPLATE_ROOT / selection["selected_template_id"]
    template = parse_template(target / "template.svg", target / "template_manifest.json")
    if template.template_version != selection["selected_template_version"]:
        raise AgentWorkflowError("selected template version mismatch")
    return selection, template


def _require_selection_inputs(
    selection: Mapping[str, Any], *, narrative_path: str | Path,
    narrative: Mapping[str, Any], content_path: str | Path,
    content: Mapping[str, Any], spec_path: str | Path,
    spec: Mapping[str, Any], assets_path: str | Path,
    assets: Mapping[str, Any],
) -> None:
    for name, path, value in (
        ("poster_narrative", narrative_path, narrative),
        ("poster_content", content_path, content),
        ("poster_spec", spec_path, spec),
        ("poster_assets", assets_path, assets),
    ):
        _require_ref(selection["source"][name], path, value, selection["document_id"])


def _require_assignment_inputs(
    assignment: Mapping[str, Any], *, selection_path: str | Path,
    selection: Mapping[str, Any], narrative_path: str | Path,
    narrative: Mapping[str, Any], content_path: str | Path,
    content: Mapping[str, Any], assets_path: str | Path,
    assets: Mapping[str, Any], template: ParsedTemplate,
) -> None:
    source = assignment["source"]
    for name, path, value in (
        ("template_selection", selection_path, selection),
        ("poster_narrative", narrative_path, narrative),
        ("poster_content", content_path, content),
        ("poster_assets", assets_path, assets),
    ):
        _require_ref(source[name], path, value, assignment["document_id"])
    target = TEMPLATE_ROOT / template.template_id
    _require_ref(source["template_svg"], target / "template.svg", {"schema_version": template.template_version}, assignment["document_id"])
    _require_ref(source["template_manifest"], target / "template_manifest.json", load_json_object(target / "template_manifest.json"), assignment["document_id"])


def prepare_assignment(
    *, selection: str | Path, narrative: str | Path, content: str | Path,
    spec: str | Path, assets: str | Path, workspace: str | Path,
) -> dict[str, str]:
    selected, template = _load_selection(selection)
    n, c, s, a = _load_rich_inputs(narrative_path=narrative, content_path=content, spec_path=spec, assets_path=assets)
    _require_selection_inputs(selected, narrative_path=narrative, narrative=n, content_path=content, content=c, spec_path=spec, spec=s, assets_path=assets, assets=a)
    context = {
        "document_id": n["document_id"],
        "template": template_context(template),
        "selection": selected,
        "content_capabilities": n["content_capabilities"],
        "narrative_sections": n["sections"],
        "content_sections": c["sections"],
        "visual_story": n["visual_story"],
        "assets": a["assets"],
    }
    return _write_prepare(
        workspace, "slot_assignment.flow", context=context,
        prompt_name="slot_assignment_rich.md",
        output_schema=response_schema(ASSIGNMENT_SCHEMA, "assignmentOutput"),
    )


def _assignment_report(
    value: Mapping[str, Any], *, template: ParsedTemplate,
    narrative: Mapping[str, Any], content: Mapping[str, Any], assets: Mapping[str, Any],
) -> dict[str, Any]:
    errors = recursive_safety_errors(value)
    errors.extend(validation_errors(value, response_schema(ASSIGNMENT_SCHEMA, "assignmentOutput")))
    if errors:
        return {"valid": False, "errors": errors, "warnings": []}
    flow_slots = {slot.id: slot for slot in template.slots if slot.placement == "flow"}
    sections = {item["id"]: item for item in content["sections"]}
    narrative_sections = {item["id"]: item for item in narrative["sections"]}
    assets_ids = {item["source_id"] for item in assets["assets"]}
    visual_story = {item["source_id"]: item for item in narrative["visual_story"]}
    slot_ids = [item["slot_id"] for item in value["assignments"]]
    section_ids = [item["section_id"] for item in value["assignments"]]
    visual_ids = [source for item in value["assignments"] for source in item["visual_source_ids"]]
    for name, values in (("slot", slot_ids), ("section", section_ids), ("visual", visual_ids)):
        for item, count in Counter(values).items():
            if count > 1:
                _error(errors, f"DUPLICATE_{name.upper()}", "$.assignments", item)
    if set(section_ids) != set(sections):
        _error(errors, "SECTION_COVERAGE", "$.assignments", f"expected {sorted(sections)}")
    empty = set(value["empty_slot_ids"])
    if set(slot_ids) & empty or set(slot_ids) | empty != set(flow_slots):
        _error(errors, "SLOT_PARTITION", "$.empty_slot_ids", "assigned and empty Slots must partition all flow Slots")
    for slot_id in empty:
        slot_value = flow_slots.get(slot_id)
        if slot_value is None:
            _error(errors, "UNKNOWN_EMPTY_SLOT", "$.empty_slot_ids", slot_id)
        elif slot_value.requirement_policy == "required":
            _error(errors, "REQUIRED_SLOT_EMPTY", "$.empty_slot_ids", slot_id)
        elif not slot_value.collapse_when_empty:
            _error(errors, "EMPTY_SLOT_NOT_COLLAPSIBLE", "$.empty_slot_ids", slot_id)
    for index, item in enumerate(value["assignments"]):
        path = f"$.assignments[{index}]"
        slot_value = flow_slots.get(item["slot_id"])
        section = sections.get(item["section_id"])
        narrative_section = narrative_sections.get(item["section_id"])
        if slot_value is None:
            _error(errors, "UNKNOWN_SLOT", f"{path}.slot_id", item["slot_id"])
            continue
        if section is None or narrative_section is None:
            _error(errors, "UNKNOWN_SECTION", f"{path}.section_id", item["section_id"])
            continue
        expected_blocks = [block["block_id"] for block in section["content_blocks"]]
        expected_roles = sorted({block["content_role"] for block in section["content_blocks"]})
        if set(item["content_block_ids"]) != set(expected_blocks):
            _error(errors, "CONTENT_BLOCK_COVERAGE", f"{path}.content_block_ids", f"expected {expected_blocks}")
        if sorted(item["content_roles"]) != expected_roles:
            _error(errors, "CONTENT_ROLE_COVERAGE", f"{path}.content_roles", f"expected {expected_roles}")
        if not set(expected_roles) <= slot_value.allowed_content_roles:
            _error(errors, "CONTENT_ROLE_NOT_ALLOWED", f"{path}.content_roles", f"Slot allows {sorted(slot_value.allowed_content_roles)}")
        if item["content_type"] not in slot_value.allowed_content:
            _error(errors, "CONTENT_TYPE_NOT_ALLOWED", f"{path}.content_type", item["content_type"])
        visuals = item["visual_source_ids"]
        if len(visuals) > slot_value.max_visuals:
            _error(errors, "TOO_MANY_VISUALS", f"{path}.visual_source_ids", str(slot_value.max_visuals))
        expected_section_visuals = {
            source_id for source_id, visual in visual_story.items()
            if item["section_id"] in visual["section_ids"]
        }
        if set(visuals) != expected_section_visuals:
            _error(errors, "SECTION_VISUAL_COVERAGE", f"{path}.visual_source_ids", f"expected {sorted(expected_section_visuals)}")
        if any(source not in assets_ids for source in visuals):
            _error(errors, "UNKNOWN_VISUAL", f"{path}.visual_source_ids", "visual is absent from poster_assets.flow.json")
        if bool(visuals) != (item["content_type"] in {"figure", "figure_text"}):
            _error(errors, "CONTENT_VISUAL_TYPE_MISMATCH", f"{path}.content_type", item["content_type"])
        if slot_value.requirement_policy == "required" and not item["required"]:
            _error(errors, "REQUIRED_ASSIGNMENT_FALSE", f"{path}.required", item["slot_id"])
        blocks = section["content_blocks"]
        required_refs = {
            "source_ids": {source for block in blocks for source in block["source_ids"]} | set(visuals),
            "claim_ids": {claim for block in blocks for claim in block["claim_ids"]},
            "evidence_ids": {evidence for block in blocks for evidence in block["evidence_ids"]},
            "contribution_ids": {contribution for block in blocks for contribution in block["contribution_ids"]},
        }
        for field, expected in required_refs.items():
            if set(item["source_refs"][field]) != expected:
                _error(errors, "SOURCE_REF_COVERAGE", f"{path}.source_refs.{field}", f"expected {sorted(expected)}")
    if set(visual_ids) != set(visual_story):
        _error(errors, "VISUAL_COVERAGE", "$.assignments", f"expected {sorted(visual_story)}")
    hero = [item for item in value["assignments"] if item["slot_id"] == value["hero_slot_id"] and item["display_role"] == "hero" and item["priority"] == "hero"]
    if len(hero) != 1 or flow_slots.get(value["hero_slot_id"], None) is None or flow_slots[value["hero_slot_id"]].priority != "hero":
        _error(errors, "HERO_ASSIGNMENT", "$.hero_slot_id", "Hero must identify one hero-priority assignment")
    return {"valid": not errors, "errors": errors, "warnings": []}


def save_assignment(
    *, response: str | Path, output: str | Path, validation_report: str | Path,
    selection: str | Path, narrative: str | Path, content: str | Path,
    spec: str | Path, assets: str | Path,
) -> dict[str, Any]:
    selected, template = _load_selection(selection)
    n, c, s, a = _load_rich_inputs(narrative_path=narrative, content_path=content, spec_path=spec, assets_path=assets)
    _require_selection_inputs(selected, narrative_path=narrative, narrative=n, content_path=content, content=c, spec_path=spec, spec=s, assets_path=assets, assets=a)
    value = load_json_object(response)
    report = _assignment_report(value, template=template, narrative=n, content=c, assets=a)
    if report["valid"]:
        target = TEMPLATE_ROOT / selected["selected_template_id"]
        manifest = load_json_object(target / "template_manifest.json")
        artifact = {
            "artifact_type": "paper2poster.experimental.svg_flow.slot_assignment",
            "schema_version": ASSIGNMENT_VERSION,
            "document_id": n["document_id"],
            "source": {
                "template_selection": _ref(selection, selected, n["document_id"]),
                "poster_narrative": _ref(narrative, n, n["document_id"]),
                "poster_content": _ref(content, c, n["document_id"]),
                "poster_assets": _ref(assets, a, n["document_id"]),
                "template_svg": _ref(target / "template.svg", {"schema_version": template.template_version}, n["document_id"]),
                "template_manifest": _ref(target / "template_manifest.json", manifest, n["document_id"]),
            },
            "template_id": template.template_id,
            "template_version": template.template_version,
            **value,
        }
        schema_errors = validation_errors(artifact, schema(ASSIGNMENT_SCHEMA))
        if schema_errors:
            report["valid"] = False
            report["errors"].extend(schema_errors)
        else:
            write_json_atomic(output, artifact)
    write_json_atomic(validation_report, report)
    if not report["valid"]:
        raise AgentWorkflowError("Flow-rich Slot Assignment is invalid")
    return report


def _load_assignment(path: str | Path, template: ParsedTemplate, narrative: Mapping[str, Any], content: Mapping[str, Any], assets: Mapping[str, Any]) -> dict[str, Any]:
    artifact = load_json_object(path)
    errors = validation_errors(artifact, schema(ASSIGNMENT_SCHEMA))
    payload = {key: artifact[key] for key in ("hero_slot_id", "assignments", "empty_slot_ids")}
    report = _assignment_report(payload, template=template, narrative=narrative, content=content, assets=assets)
    if errors or not report["valid"]:
        raise AgentWorkflowError("slot_assignment.flow.json is invalid")
    return artifact


def prepare_fitting(
    *, assignment: str | Path, selection: str | Path, narrative: str | Path,
    content: str | Path, spec: str | Path, assets: str | Path,
    workspace: str | Path, fitting_round: int,
    previous_fitted: str | Path | None = None, previous_reflow_report: str | Path | None = None,
) -> dict[str, str]:
    if fitting_round not in {1, 2}:
        raise AgentWorkflowError("fitting round must be 1 or 2")
    selected, template = _load_selection(selection)
    n, c, s, a = _load_rich_inputs(narrative_path=narrative, content_path=content, spec_path=spec, assets_path=assets)
    _require_selection_inputs(selected, narrative_path=narrative, narrative=n, content_path=content, content=c, spec_path=spec, spec=s, assets_path=assets, assets=a)
    assigned = _load_assignment(assignment, template, n, c, a)
    _require_assignment_inputs(assigned, selection_path=selection, selection=selected, narrative_path=narrative, narrative=n, content_path=content, content=c, assets_path=assets, assets=a, template=template)
    previous = load_json_object(previous_fitted) if previous_fitted else None
    reflow = load_json_object(previous_reflow_report) if previous_reflow_report else None
    if fitting_round == 2 and (previous is None or reflow is None or reflow.get("outcome") != "needs_refit"):
        raise AgentWorkflowError("round 2 requires a needs_refit report and round 1 content")
    if fitting_round == 1 and (previous is not None or reflow is not None):
        raise AgentWorkflowError("round 1 cannot consume prior fitting artifacts")
    context = {
        "document_id": n["document_id"], "fitting_round": fitting_round,
        "maximum_fitting_rounds": 2, "template": template_context(template),
        "assignment": assigned, "content": c["sections"],
        "previous_fitted_content": previous, "previous_reflow_report": reflow,
    }
    return _write_prepare(
        workspace, f"content_fitting.flow.round{fitting_round}", context=context,
        prompt_name="content_fitting_rich.md",
        output_schema=response_schema(FITTED_SCHEMA, "fittingOutput"),
    )


def _fitted_report(
    value: Mapping[str, Any], *, template: ParsedTemplate, content: Mapping[str, Any],
    assignment: Mapping[str, Any], expected_round: int, previous: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    payload = (
        {
            "fitting_round": value["fitting_round"],
            "sections": value["sections"],
        }
        if value.get("artifact_type")
        else value
    )
    errors = recursive_safety_errors(payload)
    errors.extend(validation_errors(payload, response_schema(FITTED_SCHEMA, "fittingOutput")))
    if errors:
        return {"valid": False, "grounding_valid": False, "budget_valid": False, "errors": errors, "warnings": []}
    value = payload
    if value["fitting_round"] != expected_round:
        _error(errors, "FITTING_ROUND", "$.fitting_round", str(expected_round))
    original_sections = {item["id"]: item for item in content["sections"]}
    assignment_by_section = {item["section_id"]: item for item in assignment["assignments"]}
    fitted_sections = {item["id"]: item for item in value["sections"]}
    if set(fitted_sections) != set(original_sections):
        _error(errors, "SECTION_COVERAGE", "$.sections", f"expected {sorted(original_sections)}")
    prior_sections = {item["id"]: item for item in previous.get("sections", [])} if previous else {}
    budget_results = []
    for section_id, original_section in original_sections.items():
        fitted = fitted_sections.get(section_id)
        assigned = assignment_by_section.get(section_id)
        if fitted is None or assigned is None:
            continue
        path = f"$.sections[{section_id}]"
        if fitted["slot_id"] != assigned["slot_id"]:
            _error(errors, "SLOT_MUTATED", f"{path}.slot_id", assigned["slot_id"])
        if fitted["title"] != original_section["title"] or fitted["title_source_ids"] != original_section["title_source_ids"]:
            _error(errors, "TITLE_MUTATED", path, "Section title and title lineage are immutable")
        if fitted["omitted_content_block_ids"]:
            _error(errors, "WHOLE_BLOCK_OMISSION_FORBIDDEN", f"{path}.omitted_content_block_ids", "Flow-rich fitting cannot drop an authored block")
        original_by_id = {block["block_id"]: block for block in original_section["content_blocks"]}
        seen: list[str] = []
        slot = template.slot_by_id[assigned["slot_id"]]
        for block in fitted["content_blocks"]:
            lineage_ids = block["lineage"]["original_content_block_ids"]
            seen.extend(lineage_ids)
            originals = [original_by_id.get(item) for item in lineage_ids]
            if any(item is None for item in originals):
                _error(errors, "UNKNOWN_LINEAGE_BLOCK", path, repr(lineage_ids))
                continue
            typed = [item for item in originals if item is not None]
            roles = {item["content_role"] for item in typed}
            if len(roles) != 1 or block["content_role"] not in roles:
                _error(errors, "CROSS_ROLE_MERGE", path, "blocks from different content roles cannot merge")
            if block["block_id"] not in lineage_ids:
                _error(
                    errors,
                    "BLOCK_ID_OUTSIDE_LINEAGE",
                    f"{path}.block_id",
                    "a fitted Block ID must remain one of its original lineage IDs",
                )
            types = {item["type"] for item in typed}
            coverage_modes = {item["coverage_mode"] for item in typed}
            visual_ids = {item.get("visual_source_id") for item in typed}
            if len(types) != 1 or block["type"] not in types:
                _error(errors, "CROSS_TYPE_MERGE", path, "Blocks with different presentation primitives cannot merge")
            if len(coverage_modes) != 1 or block["coverage_mode"] not in coverage_modes:
                _error(errors, "COVERAGE_MODE_MUTATED", path, "intent ownership cannot change during fitting")
            expected_visual = next(iter(visual_ids)) if len(visual_ids) == 1 else None
            if len(visual_ids) != 1 or block.get("visual_source_id") != expected_visual:
                _error(errors, "VISUAL_LINEAGE_MUTATED", path, "visual_source_id must be preserved exactly")
            expected_refs = {
                field: sorted({ref for item in typed for ref in item[field]})
                for field in ("intent_ids", "source_ids", "claim_ids", "evidence_ids", "contribution_ids", "semantic_field_lineage")
            }
            for field, expected in expected_refs.items():
                if sorted(block[field]) != expected:
                    _error(errors, "LINEAGE_MUTATED", f"{path}.{field}", f"expected {expected}")
            grounding_modes = {item["grounding_mode"] for item in typed}
            if len(grounding_modes) != 1 or block["grounding_mode"] not in grounding_modes:
                _error(errors, "GROUNDING_MODE_MUTATED", path, block["grounding_mode"])
            source_text = " ".join(item["text"] for item in typed)
            new_numbers = normalized_numbers(block["text"]) - normalized_numbers(source_text)
            if new_numbers:
                _error(errors, "UNGROUNDED_NUMBER", f"{path}.text", repr(sorted(new_numbers)))
            unchanged = len(typed) == 1 and block["text"] == typed[0]["text"] and block["block_id"] == typed[0]["block_id"]
            if unchanged == bool(block["lineage"]["compressed"]):
                _error(errors, "COMPRESSION_FLAG", path, "lineage.compressed must match actual text/merge changes")
            if block["grounding_mode"] == "qualified_hypothesis" and not QUALIFIER_RE.search(block["text"]):
                _error(errors, "HYPOTHESIS_QUALIFIER_MISSING", f"{path}.text", "uncertainty qualifier was removed")
            role_budget = ROLE_BUDGETS[block["content_role"]]
            if len(WORD_RE.findall(block["text"])) > role_budget["max_words"]:
                _error(errors, "ROLE_WORD_BUDGET", f"{path}.text", block["content_role"])
        if Counter(seen) != Counter(original_by_id.keys()):
            _error(errors, "CONTENT_LINEAGE_COVERAGE", path, f"expected {sorted(original_by_id)}")
        words = sum(word_count(block["text"]) for block in fitted["content_blocks"])
        bullets = bullet_count(fitted["content_blocks"])
        if words > slot.budget.max_words:
            _error(errors, "SLOT_MAX_WORDS", path, f"{words} > {slot.budget.max_words}")
        if bullets > slot.budget.max_bullets:
            _error(errors, "SLOT_MAX_BULLETS", path, f"{bullets} > {slot.budget.max_bullets}")
        if words < slot.budget.min_words and fitted["budget_status"].get("status") != "insufficient_grounded_content":
            _error(errors, "BELOW_MIN_WITHOUT_REASON", f"{path}.budget_status", f"{words} < {slot.budget.min_words}")
        prior = prior_sections.get(section_id)
        if prior and words > sum(word_count(block["text"]) for block in prior["content_blocks"]):
            _error(errors, "ROUND_TWO_TEXT_GROWTH", path, "round 2 cannot add words")
        budget_results.append({"section_id": section_id, "slot_id": slot.id, "word_count": words, "max_words": slot.budget.max_words, "within_budget": words <= slot.budget.max_words})
    codes = {item["code"] for item in errors}
    grounding_codes = {
        "LINEAGE_MUTATED",
        "UNGROUNDED_NUMBER",
        "GROUNDING_MODE_MUTATED",
        "HYPOTHESIS_QUALIFIER_MISSING",
        "CROSS_ROLE_MERGE",
        "CROSS_TYPE_MERGE",
        "COVERAGE_MODE_MUTATED",
        "VISUAL_LINEAGE_MUTATED",
        "BLOCK_ID_OUTSIDE_LINEAGE",
        "CONTENT_LINEAGE_COVERAGE",
    }
    budget_codes = {"ROLE_WORD_BUDGET", "SLOT_MAX_WORDS", "SLOT_MAX_BULLETS", "BELOW_MIN_WITHOUT_REASON"}
    return {
        "valid": not errors,
        "grounding_valid": not bool(codes & grounding_codes),
        "budget_valid": not bool(codes & budget_codes),
        "slot_budget_results": budget_results,
        "errors": errors,
        "warnings": [],
    }


def save_fitting(
    *, response: str | Path, output: str | Path, validation_report: str | Path,
    assignment: str | Path, selection: str | Path, narrative: str | Path,
    content: str | Path, spec: str | Path, assets: str | Path,
    fitting_round: int, previous_fitted: str | Path | None = None,
) -> dict[str, Any]:
    selected, template = _load_selection(selection)
    n, c, s, a = _load_rich_inputs(narrative_path=narrative, content_path=content, spec_path=spec, assets_path=assets)
    _require_selection_inputs(selected, narrative_path=narrative, narrative=n, content_path=content, content=c, spec_path=spec, spec=s, assets_path=assets, assets=a)
    assigned = _load_assignment(assignment, template, n, c, a)
    _require_assignment_inputs(assigned, selection_path=selection, selection=selected, narrative_path=narrative, narrative=n, content_path=content, content=c, assets_path=assets, assets=a, template=template)
    previous = load_json_object(previous_fitted) if previous_fitted else None
    value = load_json_object(response)
    report = _fitted_report(value, template=template, content=c, assignment=assigned, expected_round=fitting_round, previous=previous)
    if report["valid"]:
        artifact = {
            "artifact_type": "paper2poster.experimental.svg_flow.fitted_poster_content",
            "schema_version": FITTED_VERSION,
            "document_id": n["document_id"],
            "source": {
                "slot_assignment": _ref(assignment, assigned, n["document_id"]),
                "template_selection": _ref(selection, selected, n["document_id"]),
                "poster_content": _ref(content, c, n["document_id"]),
            },
            "template_id": template.template_id,
            "template_version": template.template_version,
            **value,
        }
        schema_errors = validation_errors(artifact, schema(FITTED_SCHEMA))
        if schema_errors:
            report["valid"] = False
            report["errors"].extend(schema_errors)
        else:
            write_json_atomic(output, artifact)
    write_json_atomic(validation_report, report)
    if not report["valid"]:
        raise AgentWorkflowError("Flow-rich fitted content is invalid")
    return report


def run_reflow(
    *, selection: str | Path, assignment: str | Path, fitted_round_1: str | Path,
    narrative: str | Path, content: str | Path, spec: str | Path, assets: str | Path,
    output_dir: str | Path, fitted_round_2: str | Path | None = None,
) -> dict[str, Any]:
    selected, template = _load_selection(selection)
    n, c, s, a = _load_rich_inputs(narrative_path=narrative, content_path=content, spec_path=spec, assets_path=assets)
    assigned = _load_assignment(assignment, template, n, c, a)
    _require_selection_inputs(selected, narrative_path=narrative, narrative=n, content_path=content, content=c, spec_path=spec, spec=s, assets_path=assets, assets=a)
    _require_assignment_inputs(assigned, selection_path=selection, selection=selected, narrative_path=narrative, narrative=n, content_path=content, content=c, assets_path=assets, assets=a, template=template)
    fitted_paths = [Path(fitted_round_1).expanduser().resolve()]
    if fitted_round_2:
        fitted_paths.append(Path(fitted_round_2).expanduser().resolve())
    results = []
    root = Path(output_dir).expanduser().resolve()
    for round_index, fitted_path in enumerate(fitted_paths, start=1):
        fitted = load_json_object(fitted_path)
        _require_ref(fitted["source"]["slot_assignment"], assignment, assigned, n["document_id"])
        _require_ref(fitted["source"]["template_selection"], selection, selected, n["document_id"])
        _require_ref(fitted["source"]["poster_content"], content, c, n["document_id"])
        report = _fitted_report(fitted, template=template, content=c, assignment=assigned, expected_round=round_index, previous=(load_json_object(fitted_paths[0]) if round_index == 2 else None))
        if not report["valid"]:
            raise AgentWorkflowError(f"fitted content round {round_index} is invalid")
        metadata = {
            name: _ref(path, value, n["document_id"])
            for name, path, value in (
                ("poster_narrative", narrative, n), ("poster_content", content, c),
                ("poster_spec", spec, s), ("poster_assets", assets, a),
                ("template_selection", selection, selected), ("slot_assignment", assignment, assigned),
                (f"fitted_content_round_{round_index}", fitted_path, fitted),
            )
        }
        resolved, runtime = build_fitted_runtime(template=template, assignment=assigned, fitted_content=fitted, assets=a, input_metadata=metadata)
        resolved["schema_version"] = "1.1.0"
        layout = build_flow_layout(template, resolved, runtime)
        validation = validate_flow_layout(layout, template)
        round_root = root / f"round_{round_index}"
        write_json_atomic(round_root / "resolved_slot_assignment.json", resolved)
        write_json_atomic(round_root / "flow_layout.json", layout)
        write_json_atomic(round_root / "flow_layout_validation_report.json", validation)
        results.append((layout, validation))
        if validation["feasible"]:
            if round_index == 1 and len(fitted_paths) > 1:
                raise AgentWorkflowError("round 2 is forbidden when round 1 is feasible")
            break
    outcome, next_action = fitting_reflow_outcome(results)
    report = {
        "artifact_type": "paper2poster.experimental.svg_flow.fitting_reflow_report",
        "schema_version": "1.1.0",
        "document_id": n["document_id"],
        "template_id": template.template_id,
        "template_version": template.template_version,
        "maximum_fitting_rounds": 2,
        "rounds_used": len(results),
        "outcome": outcome,
        "next_action": next_action,
        "rounds": [
            {
                "round": index,
                "layout_status": layout["status"],
                "validation_valid": validation["valid"],
                "feasible": validation["feasible"],
                "overflow_by_flow_group": {group["flow_group_id"]: group["overflow"] for group in layout["flow_groups"]},
            }
            for index, (layout, validation) in enumerate(results, start=1)
        ],
    }
    write_json_atomic(root / "fitting_reflow_report.json", report)
    return report


def _common_inputs(parser: argparse.ArgumentParser, *, include_selection: bool = False, include_assignment: bool = False) -> None:
    parser.add_argument("--poster-narrative", required=True)
    parser.add_argument("--poster-content", required=True)
    parser.add_argument("--poster-spec", required=True)
    parser.add_argument("--poster-assets", required=True)
    if include_selection:
        parser.add_argument("--template-selection", required=True)
    if include_assignment:
        parser.add_argument("--slot-assignment", required=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    child = commands.add_parser("selection-prepare"); _common_inputs(child); child.add_argument("--workspace", required=True)
    child = commands.add_parser("selection-save"); _common_inputs(child); child.add_argument("--response", required=True); child.add_argument("--output", required=True); child.add_argument("--validation-report", required=True)
    child = commands.add_parser("assignment-prepare"); _common_inputs(child, include_selection=True); child.add_argument("--workspace", required=True)
    child = commands.add_parser("assignment-save"); _common_inputs(child, include_selection=True); child.add_argument("--response", required=True); child.add_argument("--output", required=True); child.add_argument("--validation-report", required=True)
    child = commands.add_parser("fitting-prepare"); _common_inputs(child, include_selection=True, include_assignment=True); child.add_argument("--workspace", required=True); child.add_argument("--round", type=int, choices=(1, 2), required=True); child.add_argument("--previous-fitted"); child.add_argument("--previous-reflow-report")
    child = commands.add_parser("fitting-save"); _common_inputs(child, include_selection=True, include_assignment=True); child.add_argument("--response", required=True); child.add_argument("--output", required=True); child.add_argument("--validation-report", required=True); child.add_argument("--round", type=int, choices=(1, 2), required=True); child.add_argument("--previous-fitted")
    child = commands.add_parser("reflow"); _common_inputs(child, include_selection=True, include_assignment=True); child.add_argument("--fitted-round-1", required=True); child.add_argument("--fitted-round-2"); child.add_argument("--output-dir", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    common = {"narrative": args.poster_narrative, "content": args.poster_content, "spec": args.poster_spec, "assets": args.poster_assets}
    try:
        if args.command == "selection-prepare": result = prepare_selection(**common, workspace=args.workspace)
        elif args.command == "selection-save": result = save_selection(**common, response=args.response, output=args.output, validation_report=args.validation_report)
        elif args.command == "assignment-prepare": result = prepare_assignment(**common, selection=args.template_selection, workspace=args.workspace)
        elif args.command == "assignment-save": result = save_assignment(**common, selection=args.template_selection, response=args.response, output=args.output, validation_report=args.validation_report)
        elif args.command == "fitting-prepare": result = prepare_fitting(**common, selection=args.template_selection, assignment=args.slot_assignment, workspace=args.workspace, fitting_round=args.round, previous_fitted=args.previous_fitted, previous_reflow_report=args.previous_reflow_report)
        elif args.command == "fitting-save": result = save_fitting(**common, selection=args.template_selection, assignment=args.slot_assignment, response=args.response, output=args.output, validation_report=args.validation_report, fitting_round=args.round, previous_fitted=args.previous_fitted)
        else: result = run_reflow(**common, selection=args.template_selection, assignment=args.slot_assignment, fitted_round_1=args.fitted_round_1, fitted_round_2=args.fitted_round_2, output_dir=args.output_dir)
        print(json_text(result), end="")
        return 0
    except (AgentWorkflowError, Module3Error, OSError, ValueError, KeyError) as exc:
        print(f"paper2poster Flow-rich pipeline: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
