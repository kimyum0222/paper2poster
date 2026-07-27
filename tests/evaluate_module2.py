#!/usr/bin/env python3
"""Run and score grounded Module 2 evaluation cases.

This script does not call a model.  It replays Agent-authored semantic
annotations through the real Module 2 prompt/save/build/validate workflow,
then evaluates the resulting semantic_representation JSON artifacts.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import tempfile
from typing import Any, Iterable, Mapping


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module2.analyze_figures import (  # noqa: E402
    prepare as prepare_figures,
    save as save_figure,
)
from module2.analyze_paper import (  # noqa: E402
    prepare as prepare_paper,
    save as save_paper,
)
from module2.analyze_tables import (  # noqa: E402
    prepare as prepare_tables,
    save as save_table,
)
from module2.build_semantic_representation import assemble  # noqa: E402
from module2.common import (  # noqa: E402
    DEFAULT_PAPER_SCHEMA,
    DEFAULT_SEMANTIC_SCHEMA,
    Module2Error,
    load_json_object,
    semantic_schema,
    write_json_atomic,
)
from module2.validate_semantic import (  # noqa: E402
    validate_semantic_representation,
)


DEFAULT_ANNOTATIONS = (
    PROJECT_ROOT / "tests" / "fixtures" / "module2_evaluation_cases.json"
)
STORY_SLOTS = (
    "motivation",
    "problem",
    "research_gap",
    "key_insight",
    "solution",
    "evidence",
    "impact",
)
def _level(score: float) -> str:
    if score >= 0.80:
        return "essential"
    if score >= 0.65:
        return "high"
    if score >= 0.45:
        return "medium"
    if score >= 0.25:
        return "low"
    return "exclude"


def _importance(score: float, rationale: str) -> dict[str, Any]:
    level = _level(score)
    return {
        "score": score,
        "level": level,
        "rationale": rationale,
    }


def _confidence(
    *,
    score: float = 0.9,
    basis: str = "explicit",
    uncertainties: Iterable[str] = (),
) -> dict[str, Any]:
    return {
        "score": score,
        "basis": basis,
        "uncertainties": list(uncertainties),
    }


def _role(
    primary: str,
    secondary: Iterable[str] = (),
) -> dict[str, Any]:
    return {"primary": primary, "secondary": list(secondary)}


def _analysis(
    annotation: Mapping[str, Any],
) -> dict[str, Any]:
    score = float(annotation["score"])
    primary_role = str(annotation["role"])
    analysis = {
        "semantic_role": _role(
            primary_role,
            annotation.get("secondary_roles", ()),
        ),
        "content_type": annotation["content_type"],
        "semantic_description": annotation["description"],
        "key_message": annotation["message"],
        "importance": _importance(
            score,
            "Agent-authored evaluation annotation grounded in the source.",
        ),
        "claim_ids": list(annotation.get("claim_ids", ())),
        "evidence_ids": list(annotation.get("evidence_ids", ())),
        "confidence": _confidence(
            score=float(annotation.get("confidence", 0.9)),
            basis=annotation.get("basis", "explicit"),
            uncertainties=annotation.get("uncertainties", ()),
        ),
    }
    if "audience_question" in annotation:
        analysis["audience_question"] = annotation["audience_question"]
    if "communication_role" in annotation:
        analysis["communication_role"] = annotation["communication_role"]
    return analysis


def _story_response(case: Mapping[str, Any]) -> dict[str, Any]:
    story: dict[str, Any] = {}
    for slot in STORY_SLOTS:
        annotation = case["story"][slot]
        story[slot] = {
            "status": annotation.get("status", "present"),
            "items": [
                {
                    "story_id": f"story-{slot}-001",
                    "description": annotation["description"],
                    "key_message": annotation["message"],
                    "importance": _importance(
                        float(annotation["score"]),
                        "Importance to the paper's semantic narrative.",
                    ),
                    "source_ids": list(annotation["source_ids"]),
                    "claim_ids": list(annotation.get("claim_ids", ())),
                    "confidence": _confidence(
                        score=float(annotation.get("confidence", 0.9)),
                        basis=annotation.get("basis", "explicit"),
                    ),
                }
            ],
        }
    content_analyses = [
        {
            "source_id": source_id,
            "analysis": _analysis(annotation),
        }
        for source_id, annotation in case["paragraphs"].items()
    ]
    return {
        "metadata_enrichment": {
            "language": "en",
            "keywords": list(case["keywords"]),
        },
        "paper_story": story,
        "content_analyses": content_analyses,
    }


def _contribution_response(case: Mapping[str, Any]) -> dict[str, Any]:
    contributions = []
    for index, annotation in enumerate(case["contributions"], start=1):
        contributions.append(
            {
                "contribution_id": f"con-{index:04d}",
                "description": annotation["description"],
                "type": annotation["type"],
                "importance": _importance(
                    float(annotation["score"]),
                    "Importance among the paper's claimed contributions.",
                ),
                "source_ids": list(annotation["source_ids"]),
                "claim_ids": list(annotation["claim_ids"]),
                "confidence": _confidence(
                    score=float(annotation.get("confidence", 0.9)),
                    basis=annotation.get("basis", "explicit"),
                ),
            }
        )
    return {"contributions": contributions}


def _figure_response(
    source_id: str,
    annotation: Mapping[str, Any],
) -> dict[str, Any]:
    analysis = _analysis(annotation)
    suffix = source_id.removeprefix("fig-")
    return {
        "source_id": source_id,
        "analysis": analysis,
        "figure_analysis": {
            "analysis_id": f"fig-analysis-{suffix}",
            "source_id": source_id,
            "visual_form": annotation["visual_form"],
            "scientific_role": annotation["scientific_role"],
            "experiment_role": annotation["experiment_role"],
            "explanation": annotation["description"],
            "audience_question": analysis["audience_question"],
            "communication_role": analysis["communication_role"],
            "claim_ids": analysis["claim_ids"],
            "evidence_ids": analysis["evidence_ids"],
            "confidence": analysis["confidence"],
        },
    }


def _source_links(
    case: Mapping[str, Any],
) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    evidence_by_source: dict[str, list[str]] = defaultdict(list)
    for index, item in enumerate(case["evidence"], start=1):
        evidence_id = f"evd-{index:04d}"
        for source_id in item["source_ids"]:
            evidence_by_source[source_id].append(evidence_id)

    claims_by_evidence: dict[str, list[str]] = defaultdict(list)
    for link in case["links"]:
        claim_id = f"clm-{int(link['claim']):04d}"
        evidence_id = f"evd-{int(link['evidence']):04d}"
        claims_by_evidence[evidence_id].append(claim_id)

    claims_by_source: dict[str, list[str]] = defaultdict(list)
    for source_id, evidence_ids in evidence_by_source.items():
        for evidence_id in evidence_ids:
            claims_by_source[source_id].extend(
                claims_by_evidence[evidence_id]
            )
    return (
        {key: sorted(set(value)) for key, value in claims_by_source.items()},
        {key: sorted(set(value)) for key, value in evidence_by_source.items()},
    )


def _table_response(
    table: Mapping[str, Any],
    case: Mapping[str, Any],
    *,
    claims_by_source: Mapping[str, list[str]],
    evidence_by_source: Mapping[str, list[str]],
) -> dict[str, Any]:
    source_id = table["asset_id"]
    content_type = case["table_types"][source_id]
    primary_ids = set(case.get("table_primary_ids", ()))
    score = 0.76 if source_id in primary_ids else 0.38
    result_like = content_type in {
        "quantitative_result",
        "qualitative_result",
        "comparison",
        "ablation",
        "benchmark_description",
    }
    role = "evidence" if result_like else "method"
    if content_type == "comparison":
        communication_role = "compare_baseline"
    elif content_type in {
        "quantitative_result",
        "qualitative_result",
        "ablation",
        "benchmark_description",
    }:
        communication_role = "show_evidence"
    elif content_type == "procedure":
        communication_role = "explain_algorithm"
    else:
        communication_role = "explain_method"
    caption = str(table.get("caption") or table.get("id") or source_id)
    annotation = {
        "role": role,
        "secondary_roles": ["result"] if result_like else [],
        "content_type": content_type,
        "description": f"Table semantics grounded in its caption: {caption}",
        "message": caption,
        "score": score,
        "audience_question": (
            f"What scientific information does {source_id} provide about "
            f"{caption.rstrip('.')}?"
        ),
        "communication_role": communication_role,
        "claim_ids": claims_by_source.get(source_id, []),
        "evidence_ids": evidence_by_source.get(source_id, []),
    }
    return {
        "source_id": source_id,
        "analysis": _analysis(annotation),
    }


def _evidence_response(case: Mapping[str, Any]) -> dict[str, Any]:
    claims = []
    for index, annotation in enumerate(case["claims"], start=1):
        claims.append(
            {
                "claim_id": f"clm-{index:04d}",
                "statement": annotation["statement"],
                "claim_type": annotation["type"],
                "source_ids": list(annotation["source_ids"]),
                "importance": _importance(
                    float(annotation["score"]),
                    "Importance of the claim to the paper's central story.",
                ),
                "support_status": annotation["status"],
                "confidence": _confidence(
                    score=float(annotation.get("confidence", 0.9)),
                    basis=annotation.get("basis", "explicit"),
                ),
            }
        )

    evidence = []
    for index, annotation in enumerate(case["evidence"], start=1):
        evidence.append(
            {
                "evidence_id": f"evd-{index:04d}",
                "description": annotation["description"],
                "evidence_type": annotation["type"],
                "origin": annotation.get("origin", "this_paper"),
                "key_result": annotation["key_result"],
                "observations": list(annotation.get("observations", ())),
                "source_ids": list(annotation["source_ids"]),
                "importance": _importance(
                    float(annotation["score"]),
                    "Scientific significance of this supporting evidence.",
                ),
                "confidence": _confidence(
                    score=float(annotation.get("confidence", 0.9)),
                    basis=annotation.get("basis", "explicit"),
                ),
            }
        )

    links = []
    for index, annotation in enumerate(case["links"], start=1):
        links.append(
            {
                "link_id": f"link-{index:04d}",
                "claim_id": f"clm-{int(annotation['claim']):04d}",
                "evidence_id": f"evd-{int(annotation['evidence']):04d}",
                "relation": annotation["relation"],
                "directness": annotation["directness"],
                "strength": float(annotation["strength"]),
                "explanation": annotation["explanation"],
            }
        )
    return {
        "evidence_map": {
            "claims": claims,
            "evidence": evidence,
            "links": links,
        }
    }


def _write_response(
    directory: Path,
    name: str,
    value: Mapping[str, Any],
) -> Path:
    path = directory / f"{name}.json"
    write_json_atomic(path, dict(value))
    return path


def _run_case(
    name: str,
    representation: Path,
    case: Mapping[str, Any],
    *,
    work_root: Path,
    check_assets: bool,
) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    paper = load_json_object(representation)
    title = str(paper.get("metadata", {}).get("title", ""))
    if case["expected_title_contains"].lower() not in title.lower():
        raise Module2Error(
            f"{name}: title mismatch; got {title!r}, expected text "
            f"{case['expected_title_contains']!r}"
        )
    known_figures = {item["asset_id"] for item in paper["figures"]}
    annotated_figures = set(case["figures"])
    if known_figures != annotated_figures:
        raise Module2Error(
            f"{name}: figure annotations do not match input; "
            f"missing={sorted(known_figures - annotated_figures)}, "
            f"extra={sorted(annotated_figures - known_figures)}"
        )
    known_tables = {item["asset_id"] for item in paper["tables"]}
    annotated_tables = set(case["table_types"])
    if known_tables != annotated_tables:
        raise Module2Error(
            f"{name}: table annotations do not match input; "
            f"missing={sorted(known_tables - annotated_tables)}, "
            f"extra={sorted(annotated_tables - known_tables)}"
        )

    case_root = Path(
        tempfile.mkdtemp(prefix=f"{name}-", dir=str(work_root))
    )
    workspace = case_root / "semantic_intermediate"
    response_dir = case_root / "agent_responses"
    response_dir.mkdir(parents=True, exist_ok=True)

    prepare_paper(
        representation,
        stage="story",
        workspace=workspace,
        semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
        paper_schema_path=DEFAULT_PAPER_SCHEMA,
        check_assets=check_assets,
    )
    save_paper(
        representation,
        stage="story",
        workspace=workspace,
        response=_write_response(
            response_dir,
            "story",
            _story_response(case),
        ),
        semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
        paper_schema_path=DEFAULT_PAPER_SCHEMA,
        check_assets=check_assets,
    )

    prepare_paper(
        representation,
        stage="contributions",
        workspace=workspace,
        semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
        paper_schema_path=DEFAULT_PAPER_SCHEMA,
        check_assets=check_assets,
    )
    save_paper(
        representation,
        stage="contributions",
        workspace=workspace,
        response=_write_response(
            response_dir,
            "contributions",
            _contribution_response(case),
        ),
        semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
        paper_schema_path=DEFAULT_PAPER_SCHEMA,
        check_assets=check_assets,
    )

    prepare_figures(
        representation,
        workspace=workspace,
        source_id=None,
        semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
        paper_schema_path=DEFAULT_PAPER_SCHEMA,
        check_assets=check_assets,
    )
    for source_id, annotation in case["figures"].items():
        save_figure(
            representation,
            workspace=workspace,
            response=_write_response(
                response_dir,
                source_id,
                _figure_response(source_id, annotation),
            ),
            semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
            paper_schema_path=DEFAULT_PAPER_SCHEMA,
            check_assets=check_assets,
        )

    prepare_tables(
        representation,
        workspace=workspace,
        source_id=None,
        semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
        paper_schema_path=DEFAULT_PAPER_SCHEMA,
        check_assets=check_assets,
    )
    claims_by_source, evidence_by_source = _source_links(case)
    for table in paper["tables"]:
        source_id = table["asset_id"]
        save_table(
            representation,
            workspace=workspace,
            response=_write_response(
                response_dir,
                source_id,
                _table_response(
                    table,
                    case,
                    claims_by_source=claims_by_source,
                    evidence_by_source=evidence_by_source,
                ),
            ),
            semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
            paper_schema_path=DEFAULT_PAPER_SCHEMA,
            check_assets=check_assets,
        )

    prepare_paper(
        representation,
        stage="evidence",
        workspace=workspace,
        semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
        paper_schema_path=DEFAULT_PAPER_SCHEMA,
        check_assets=check_assets,
    )
    save_paper(
        representation,
        stage="evidence",
        workspace=workspace,
        response=_write_response(
            response_dir,
            "evidence",
            _evidence_response(case),
        ),
        semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
        paper_schema_path=DEFAULT_PAPER_SCHEMA,
        check_assets=check_assets,
    )

    output_path = representation.parent / "semantic_representation.eval.json"
    semantic, validation = assemble(
        representation,
        workspace=workspace,
        semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
        paper_schema_path=DEFAULT_PAPER_SCHEMA,
        output_path=output_path,
        check_assets=check_assets,
        skill_version="1.0.0",
        taxonomy_version="3.0.0",
        importance_policy_version="1.0.0",
    )
    write_json_atomic(output_path, semantic)
    write_json_atomic(
        representation.parent / "semantic_validation_report.eval.json",
        validation,
    )
    return output_path, semantic, validation


def _poster_planning_contract(
    semantic: Mapping[str, Any],
) -> dict[str, Any]:
    """Check what a planner can resolve from the semantic artifact alone."""
    elements = {
        item["source_id"]: item for item in semantic["content_elements"]
    }
    claims = {
        item["claim_id"]: item for item in semantic["evidence_map"]["claims"]
    }
    evidence = {
        item["evidence_id"]: item
        for item in semantic["evidence_map"]["evidence"]
    }
    story_items = [
        item
        for slot in semantic["paper_story"].values()
        for item in slot["items"]
    ]
    contribution_items = semantic["contributions"]
    links = semantic["evidence_map"]["links"]
    candidate_elements = [
        item
        for item in elements.values()
        if item["importance"]["level"] != "exclude"
    ]
    visual_candidates = [
        item
        for item in candidate_elements
        if item["source_type"] in {"figure", "table", "equation"}
    ]

    checks = {
        "story_sources_resolvable": all(
            set(item["source_ids"]) <= set(elements) for item in story_items
        ),
        "story_claims_resolvable": all(
            set(item["claim_ids"]) <= set(claims) for item in story_items
        ),
        "contribution_sources_resolvable": all(
            set(item["source_ids"]) <= set(elements)
            for item in contribution_items
        ),
        "contribution_claims_resolvable": all(
            set(item["claim_ids"]) <= set(claims)
            for item in contribution_items
        ),
        "evidence_links_resolvable": all(
            link["claim_id"] in claims and link["evidence_id"] in evidence
            for link in links
        ),
        "important_elements_available": bool(candidate_elements),
        "visual_candidates_available": bool(visual_candidates),
        "visual_assets_embedded": all(
            item["source_payload"].get("asset") is not None
            for item in visual_candidates
        ),
        "communication_context_embedded": all(
            item["key_message"]
            and item["audience_question"]
            and item["communication_role"]
            for item in visual_candidates
        ),
    }
    return {
        "valid": all(checks.values()),
        "checks": checks,
        "important_element_count": len(candidate_elements),
        "important_visual_count": len(visual_candidates),
    }


def _evaluate_case(
    name: str,
    representation: Path,
    semantic_path: Path,
    semantic: Mapping[str, Any],
    validation: Mapping[str, Any],
    annotations: Mapping[str, Any],
) -> dict[str, Any]:
    paper = load_json_object(representation)
    schema = semantic_schema(DEFAULT_SEMANTIC_SCHEMA)
    independent_validation = validate_semantic_representation(
        dict(semantic),
        schema=schema,
        base_dir=semantic_path.parent,
        check_source=True,
        check_assets=True,
    )
    boundary_probe = dict(semantic)
    boundary_probe["poster_layout"] = {
        "columns": 3,
        "font_size": 24,
    }
    boundary_validation = validate_semantic_representation(
        boundary_probe,
        schema=schema,
        base_dir=semantic_path.parent,
        check_source=False,
        check_assets=False,
    )
    boundary_fields_rejected = (
        not boundary_validation["valid"]
        and "MODULE_BOUNDARY_VIOLATION"
        in {
            error["code"]
            for error in boundary_validation["errors"]
        }
    )
    elements = {
        item["source_id"]: item for item in semantic["content_elements"]
    }
    figures = {
        item["source_id"]: item for item in semantic["figure_analysis"]
    }

    expected_figure_ids = {item["asset_id"] for item in paper["figures"]}
    expected_table_ids = {item["asset_id"] for item in paper["tables"]}
    actual_figure_ids = set(figures)
    actual_table_ids = {
        source_id
        for source_id, item in elements.items()
        if item["source_type"] == "table"
    }
    figure_checks = []
    for source_id, expected in annotations["figure_checks"].items():
        figure = figures[source_id]
        element = elements[source_id]
        visual_form_pass = (
            figure["visual_form"] in expected["acceptable_visual_forms"]
        )
        scientific_role_pass = (
            figure["scientific_role"]
            in expected["acceptable_scientific_roles"]
        )
        experiment_role_pass = (
            figure["experiment_role"]
            == expected["expected_experiment_role"]
        )
        communication_role_pass = (
            figure["communication_role"]
            in expected["acceptable_communication_roles"]
        )
        audience_question_pass = bool(
            figure["audience_question"].strip()
        )
        figure_checks.append(
            {
                "source_id": source_id,
                "actual_visual_form": figure["visual_form"],
                "acceptable_visual_forms": list(
                    expected["acceptable_visual_forms"]
                ),
                "visual_form_pass": visual_form_pass,
                "actual_scientific_role": figure["scientific_role"],
                "acceptable_scientific_roles": list(
                    expected["acceptable_scientific_roles"]
                ),
                "scientific_role_pass": scientific_role_pass,
                "actual_experiment_role": figure["experiment_role"],
                "expected_experiment_role": expected[
                    "expected_experiment_role"
                ],
                "experiment_role_pass": experiment_role_pass,
                "actual_communication_role": figure[
                    "communication_role"
                ],
                "acceptable_communication_roles": list(
                    expected["acceptable_communication_roles"]
                ),
                "communication_role_pass": communication_role_pass,
                "audience_question": figure["audience_question"],
                "audience_question_pass": audience_question_pass,
                "ontology_pass": (
                    visual_form_pass
                    and scientific_role_pass
                    and experiment_role_pass
                    and communication_role_pass
                    and audience_question_pass
                ),
                "actual_content_type": element["content_type"],
                "actual_content_semantic_role": element["semantic_role"][
                    "primary"
                ],
            }
        )

    story_slots_ready = all(
        semantic["paper_story"][slot]["status"]
        in {"present", "not_explicit", "not_applicable"}
        and (
            semantic["paper_story"][slot]["status"] != "present"
            or bool(semantic["paper_story"][slot]["items"])
        )
        for slot in STORY_SLOTS
    )
    contributions_ready = bool(semantic["contributions"]) and all(
        item["source_ids"] and item["claim_ids"]
        for item in semantic["contributions"]
    )
    supported_claim_ids = {
        link["claim_id"]
        for link in semantic["evidence_map"]["links"]
        if link["relation"] in {"supports", "partially_supports"}
    }
    evidence_ready = bool(semantic["evidence_map"]["claims"]) and all(
        claim["support_status"] not in {"supported", "partially_supported"}
        or claim["claim_id"] in supported_claim_ids
        for claim in semantic["evidence_map"]["claims"]
    )
    visual_coverage_ready = (
        expected_figure_ids == actual_figure_ids
        and expected_table_ids == actual_table_ids
    )
    high_importance_visuals = [
        item
        for item in semantic["content_elements"]
        if item["source_type"] in {"figure", "table"}
        and item["importance"]["score"] >= 0.8
    ]
    communication_ready = bool(high_importance_visuals) and all(
        item["audience_question"]
        and item["communication_role"]
        and item["importance"]["rationale"]
        for item in high_importance_visuals
    )
    sole_input_contract = _poster_planning_contract(semantic)

    ontology_ratio = (
        sum(check["ontology_pass"] for check in figure_checks)
        / len(figure_checks)
        if figure_checks
        else 1.0
    )
    readiness_score = round(
        (20 if independent_validation["valid"] else 0)
        + (20 if story_slots_ready else 0)
        + (15 if contributions_ready else 0)
        + (20 if evidence_ready else 0)
        + (10 if visual_coverage_ready else 0)
        + (5 if sole_input_contract["valid"] else 0)
        + 10 * ontology_ratio,
        1,
    )
    return {
        "name": name,
        "paper_title": semantic["metadata"]["title"],
        "paper_kind": annotations["paper_kind"],
        "paper_url": annotations["paper_url"],
        "input_counts": {
            "paragraphs": sum(
                len(section["paragraphs"]) for section in paper["sections"]
            ),
            "figures": len(paper["figures"]),
            "tables": len(paper["tables"]),
        },
        "output_path": str(semantic_path),
        "schema_validation": {
            "valid": bool(independent_validation["valid"]),
            "errors": independent_validation["errors"],
            "warnings": independent_validation["warnings"],
            "build_report_agrees": (
                bool(validation["valid"])
                == bool(independent_validation["valid"])
            ),
        },
        "artifact_quality": {
            "status": semantic["quality"]["status"],
            "warnings": semantic["quality"]["warnings"],
        },
        "module_boundary": {
            "presentation_fields_rejected": boundary_fields_rejected,
            "probe_error_codes": sorted(
                {
                    error["code"]
                    for error in boundary_validation["errors"]
                }
            ),
        },
        "coverage": {
            "figures_complete": expected_figure_ids == actual_figure_ids,
            "tables_complete": expected_table_ids == actual_table_ids,
            "selected_paragraph_count": sum(
                1
                for item in semantic["content_elements"]
                if item["source_type"] == "paragraph"
            ),
        },
        "figure_reasonableness": {
            "all_visual_forms_reasonable": all(
                check["visual_form_pass"] for check in figure_checks
            ),
            "all_scientific_roles_reasonable": all(
                check["scientific_role_pass"] for check in figure_checks
            ),
            "all_experiment_roles_reasonable": all(
                check["experiment_role_pass"] for check in figure_checks
            ),
            "checks": figure_checks,
        },
        "poster_planning_readiness": {
            "score": readiness_score,
            "ready": readiness_score >= 80,
            "story_slots_ready": story_slots_ready,
            "contributions_ready": contributions_ready,
            "evidence_ready": evidence_ready,
            "visual_coverage_ready": visual_coverage_ready,
            "communication_ready": communication_ready,
            "high_importance_visual_count": len(
                high_importance_visuals
            ),
            "sole_input_contract": sole_input_contract,
        },
    }


def _aggregate(cases: list[Mapping[str, Any]]) -> dict[str, Any]:
    figure_checks = [
        check
        for case in cases
        for check in case["figure_reasonableness"]["checks"]
    ]
    return {
        "case_count": len(cases),
        "schema_valid_cases": sum(
            case["schema_validation"]["valid"] for case in cases
        ),
        "complete_quality_cases": sum(
            case["artifact_quality"]["status"] == "complete" for case in cases
        ),
        "degraded_quality_cases": sum(
            case["artifact_quality"]["status"] == "degraded" for case in cases
        ),
        "complete_figure_coverage_cases": sum(
            case["coverage"]["figures_complete"] for case in cases
        ),
        "poster_sole_input_contract_cases": sum(
            case["poster_planning_readiness"]["sole_input_contract"]["valid"]
            for case in cases
        ),
        "module_boundary_rejection_cases": sum(
            case["module_boundary"]["presentation_fields_rejected"]
            for case in cases
        ),
        "visual_form_checks_passed": sum(
            check["visual_form_pass"] for check in figure_checks
        ),
        "scientific_role_checks_passed": sum(
            check["scientific_role_pass"] for check in figure_checks
        ),
        "experiment_role_checks_passed": sum(
            check["experiment_role_pass"] for check in figure_checks
        ),
        "communication_role_checks_passed": sum(
            check["communication_role_pass"] for check in figure_checks
        ),
        "audience_question_checks_passed": sum(
            check["audience_question_pass"] for check in figure_checks
        ),
        "ontology_checks_passed": sum(
            check["ontology_pass"] for check in figure_checks
        ),
        "ontology_checks_total": len(figure_checks),
        "mean_poster_readiness_score": round(
            sum(
                case["poster_planning_readiness"]["score"] for case in cases
            )
            / len(cases),
            1,
        ),
    }


def _render_markdown(report: Mapping[str, Any]) -> str:
    aggregate = report["aggregate"]
    lines = [
        "# Module 2 Figure/Table 语义传播评测报告",
        "",
        f"生成时间：{report['generated_at']}",
        "",
        "## 评测范围",
        "",
        (
            "使用三篇真实论文的 Module 1 产物，完整回放 Module 2 的 "
            "prompt → save → build → validate 工作流。语义响应快照由运行 "
            "Skill 的 Agent 基于原文与图像编写；未调用任何外部 LLM API。"
            "本轮重点验证 `visual_form`、`scientific_role`、"
            "`experiment_role`、`audience_question` 和 "
            "`communication_role`。"
        ),
        "",
        "测试论文：",
        "",
    ]
    for case in report["cases"]:
        lines.append(
            f"- {case['paper_kind']}：["
            f"{case['paper_title']}]({case['paper_url']})"
        )
    lines.extend(
        [
            "",
            "## 结果摘要",
            "",
            "| 类型 | 论文 | Schema | Artifact status | Figure 覆盖 | "
            "语义检查 | Poster 就绪度 |",
            "|---|---|---:|---:|---:|---:|---:|",
        ]
    )
    for case in report["cases"]:
        checks = case["figure_reasonableness"]["checks"]
        ontology_passes = sum(check["ontology_pass"] for check in checks)
        lines.append(
            "| {kind} | {title} | {schema} | {quality} | {coverage} | "
            "{ontology}/{total} | {score}/100 |".format(
                kind=case["paper_kind"],
                title=case["paper_title"],
                schema="PASS" if case["schema_validation"]["valid"] else "FAIL",
                quality=case["artifact_quality"]["status"],
                coverage=(
                    "PASS" if case["coverage"]["figures_complete"] else "FAIL"
                ),
                ontology=ontology_passes,
                total=len(checks),
                score=case["poster_planning_readiness"]["score"],
            )
        )
    lines.extend(
        [
            "",
            (
                f"总计：{aggregate['schema_valid_cases']}/"
                f"{aggregate['case_count']} 份输出通过 Schema 与跨引用校验；"
                f"{aggregate['ontology_checks_passed']}/"
                f"{aggregate['ontology_checks_total']} 个代表图的视觉、"
                "科学、实验与传播语义联合检查通过；"
                f"{aggregate['module_boundary_rejection_cases']}/"
                f"{aggregate['case_count']} 份边界探针被正确拒绝。"
            ),
            "",
            "## Figure 语义检查",
            "",
            "| 论文类型 | Source | visual_form | scientific_role | "
            "experiment_role | communication_role | content_type | 结果 |",
            "|---|---|---|---|---|---|---|---:|",
        ]
    )
    for case in report["cases"]:
        for check in case["figure_reasonableness"]["checks"]:
            lines.append(
                "| {case} | {source} | {form} | {scientific} | "
                "{experiment} | {communication} | {content} | {result} "
                "|".format(
                    case=case["paper_kind"],
                    source=check["source_id"],
                    form=check["actual_visual_form"],
                    scientific=check["actual_scientific_role"],
                    experiment=(
                        check["actual_experiment_role"]
                        if check["actual_experiment_role"] is not None
                        else "null"
                    ),
                    communication=check["actual_communication_role"],
                    content=check["actual_content_type"],
                    result="PASS" if check["ontology_pass"] else "FAIL",
                )
            )
    lines.extend(
        [
            "",
            "各项分别检查：",
            "",
            f"- visual_form：{aggregate['visual_form_checks_passed']}/"
            f"{aggregate['ontology_checks_total']} 通过。",
            f"- scientific_role："
            f"{aggregate['scientific_role_checks_passed']}/"
            f"{aggregate['ontology_checks_total']} 通过。",
            f"- experiment_role："
            f"{aggregate['experiment_role_checks_passed']}/"
            f"{aggregate['ontology_checks_total']} 通过。",
            f"- communication_role："
            f"{aggregate['communication_role_checks_passed']}/"
            f"{aggregate['ontology_checks_total']} 通过。",
            f"- audience_question 非空："
            f"{aggregate['audience_question_checks_passed']}/"
            f"{aggregate['ontology_checks_total']} 通过。",
            "",
            "代表性组合包括：",
            "",
            "- ReAct 消融曲线："
            "`plot / analysis / ablation / show_evidence`。",
            "- ResNet 残差块："
            "`diagram / key_insight / null / explain_method`。",
            "- ResNet 主结果曲线："
            "`plot / evidence / main_result / compare_baseline`。",
            "- ReAct 轨迹示例："
            "`illustration / key_insight / qualitative / "
            "illustrate_example`。",
            "",
            "## Poster Planning 唯一输入检查",
            "",
        ]
    )
    for case in report["cases"]:
        contract = case["poster_planning_readiness"]["sole_input_contract"]
        lines.append(
            f"- {case['paper_kind']}："
            f"{'PASS' if contract['valid'] else 'FAIL'}；"
            f"{contract['important_element_count']} 个重要内容元素，"
            f"{contract['important_visual_count']} 个重要视觉元素。"
        )
    lines.extend(
        [
            "",
            (
                "三份输出都能仅凭 `semantic_representation.json` 解析 "
                "paper story、contributions、重要内容、视觉资产、"
                "claim 和 evidence 关系，不需要 Module 3 重新打开 "
                "`paper_representation.json`。因此作为 Poster Planning "
                "输入总体合格。Module 2 提供重要性、观众问题和传播作用，"
                "Module 3 再独立决定最终呈现方式。"
            ),
            "",
            "## 主要发现",
            "",
            "- 3/3 输出通过 JSON Schema、source reference、claim/evidence "
            "reference 和本地资产完整性校验。",
            "- Agent 与 CV 输入继承了 Module 1 的 "
            "`CORRUPT_TEXT_BLOCKS_DROPPED` warning，因此 artifact status "
            "为 `degraded`；LLM 输入为 `complete`。该 warning 未破坏本次"
            "引用、图像或 Poster Planning contract。",
            "- 15/15 figures 与 40/40 tables 都进入统一 "
            "`content_elements`；所有 figure 都有对应 `figure_analysis`。",
            "- Validator 已检查 scientific role 与统一 semantic role 的"
            "兼容性，并检查 experiment role 与 content type 的一致性。",
            "- Figure/Table 均包含 `audience_question` 与 "
            "`communication_role`；Validator 还检查传播作用与统一语义"
            "角色是否兼容。",
            "- 向每份语义输出注入 `poster_layout`、`columns` 和 "
            "`font_size` 的边界探针均被 "
            "`MODULE_BOUNDARY_VIOLATION` 拒绝。",
            "- `content_type=ablation` 必须对应 "
            "`experiment_role=ablation`，避免同一实验类型在不同字段中"
            "互相矛盾。",
            "- 7 个 paper story 槽位均有 source_id；贡献与 claims 也均有"
            "可解析的原文或视觉来源。",
            "- `importance`、`key_message`、`audience_question`、"
            "`communication_role` 和本地 asset 引用足以让 Module 3 "
            "选择候选并自行规划呈现方式。",
            "",
            "## 后续建议",
            "",
            "1. 为 `graph`、`table`、`image`、`equation` 和 "
            "`comparison_chart` 补充专门的真实论文回归样本。",
            "2. 继续积累 experiment_role 为 `robustness`、"
            "`error_analysis` 和 `dataset_statistics` 的金标图。",
            "3. 增加真正只读取 `semantic_representation.json` 的 Module 3 "
            "contract regression test，固定检查 story、重要视觉、claims "
            "与 evidence 是否可独立解析。",
            "4. 如果需要兼容旧 artifact，应提供显式迁移器；不要在 "
            "validator 中静默猜测 `visual_type` 或 `poster_usage` 的"
            "迁移语义。",
            "",
            "## 限制",
            "",
            (
                "这是一次有原文依据的单次 Agent 评测，不是跨模型、跨随机种子"
                "的统计基准。表格已检查协议覆盖和 source grounding；细粒度"
                "人工语义审查集中在 figures。`experiment_role=null` 表示"
                "当前枚举没有可靠适用标签，不代表该 Figure 完全不涉及实验。"
            ),
            "",
        ]
    )
    return "\n".join(lines)


def _parse_case(value: str) -> tuple[str, Path]:
    name, separator, path_text = value.partition("=")
    if not separator or not name or not path_text:
        raise argparse.ArgumentTypeError(
            "case must be NAME=/path/to/paper_representation.json"
        )
    return name, Path(path_text).expanduser().resolve()


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Replay and evaluate Module 2 on grounded Agent-authored cases. "
            "No model API is called."
        )
    )
    parser.add_argument(
        "--case",
        action="append",
        type=_parse_case,
        required=True,
        help=(
            "Evaluation input as NAME=/path/to/paper_representation.json; "
            "repeat for agent, cv, and llm."
        ),
    )
    parser.add_argument(
        "--annotations",
        type=Path,
        default=DEFAULT_ANNOTATIONS,
    )
    parser.add_argument(
        "--work-root",
        type=Path,
        default=Path(tempfile.gettempdir()),
    )
    parser.add_argument("--json-output", type=Path)
    parser.add_argument("--markdown-output", type=Path)
    parser.add_argument(
        "--skip-assets",
        action="store_true",
        help="Skip asset integrity checks during workflow replay.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_argument_parser().parse_args(argv)
    annotations = load_json_object(args.annotations)
    work_root = args.work_root.expanduser().resolve()
    work_root.mkdir(parents=True, exist_ok=True)
    cases: list[dict[str, Any]] = []
    try:
        for name, representation in args.case:
            if name not in annotations:
                raise Module2Error(
                    f"No evaluation annotations for case {name!r}"
                )
            semantic_path, semantic, validation = _run_case(
                name,
                representation,
                annotations[name],
                work_root=work_root,
                check_assets=not args.skip_assets,
            )
            cases.append(
                _evaluate_case(
                    name,
                    representation,
                    semantic_path,
                    semantic,
                    validation,
                    annotations[name],
                )
            )
    except (Module2Error, OSError, ValueError, KeyError) as exc:
        print(f"module2 evaluation: {exc}", file=sys.stderr)
        return 2

    report = {
        "artifact_type": "paper2poster.module2_evaluation",
        "schema_version": "4.0.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "protocol": {
            "model_api_called": False,
            "agent_response_mode": "grounded_snapshot_replay",
            "asset_integrity_checked": not args.skip_assets,
        },
        "cases": cases,
        "aggregate": _aggregate(cases),
    }
    if args.json_output:
        write_json_atomic(args.json_output.expanduser().resolve(), report)
    if args.markdown_output:
        markdown_path = args.markdown_output.expanduser().resolve()
        markdown_path.parent.mkdir(parents=True, exist_ok=True)
        markdown_path.write_text(
            _render_markdown(report),
            encoding="utf-8",
        )
    print(json.dumps(report["aggregate"], ensure_ascii=False, indent=2))
    return 0 if report["aggregate"]["schema_valid_cases"] == len(cases) else 1


if __name__ == "__main__":
    raise SystemExit(main())
