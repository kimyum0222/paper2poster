#!/usr/bin/env python3
"""Replay grounded Module 3 responses for the full-pipeline evaluation."""

from __future__ import annotations

import copy
from pathlib import Path
import sys
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module3.build_poster_content import (  # noqa: E402
    assemble as assemble_content,
)
from module3.build_poster_assets import build_poster_assets  # noqa: E402
from module3.build_poster_narrative import (  # noqa: E402
    assemble as assemble_narrative,
)
from module3.build_poster_spec import assemble as assemble_spec  # noqa: E402
from module3.common import (  # noqa: E402
    DEFAULT_CONTENT_SCHEMA,
    DEFAULT_NARRATIVE_SCHEMA,
    DEFAULT_SPEC_SCHEMA,
    load_json_object,
    write_json_atomic,
)
from module3.generate_content import (  # noqa: E402
    prepare as prepare_content,
    save as save_content,
)
from module3.plan_layout import (  # noqa: E402
    prepare as prepare_layout,
    save as save_layout,
)
from module3.plan_narrative import (  # noqa: E402
    prepare as prepare_narrative,
    save as save_narrative,
)


RUN_ROOT = PROJECT_ROOT / "evaluation" / "full-pipeline"

CASES: dict[str, dict[str, Any]] = {
    "react": {
        "layout_type": "story_flow",
        "story_archetype": "system_pipeline",
        "flow": ["solution", "insight", "evidence", "problem"],
        "main_message": (
            "ReAct closes the loop between planning and the environment by "
            "interleaving reasoning, actions, and observations."
        ),
        "stages": {
            "problem": {
                "sources": ["sec-0002-p0006", "tbl-0002"],
                "claims": ["clm-0001"],
                "evidence": ["evd-0003"],
                "contributions": [],
                "title": "Complementary Failure Modes",
                "copy": (
                    "Reason-only and action-only agents fail in complementary "
                    "ways."
                ),
            },
            "gap": {
                "sources": ["sec-0001-p0001", "sec-0002-p0006"],
                "claims": ["clm-0001"],
                "evidence": ["evd-0001"],
                "contributions": [],
                "title": "The Missing Feedback Loop",
                "copy": (
                    "Agents need a closed loop that connects deliberation to "
                    "environmental feedback."
                ),
            },
            "insight": {
                "sources": ["sec-0002-p0007"],
                "claims": ["clm-0001"],
                "evidence": ["evd-0003"],
                "contributions": ["con-0001"],
                "title": "Interleave, Do Not Isolate",
                "copy": (
                    "Thought, action, and observation become one grounded "
                    "trajectory."
                ),
            },
            "solution": {
                "sources": ["sec-0002-p0007", "fig-0001"],
                "claims": ["clm-0001"],
                "evidence": ["evd-0003"],
                "contributions": ["con-0001"],
                "title": "ReAct in One Trajectory",
                "copy": (
                    "Reasoning guides each action while observations ground "
                    "the next reasoning step."
                ),
            },
            "evidence": {
                "sources": ["sec-0002-p0008", "tbl-0001"],
                "claims": ["clm-0002"],
                "evidence": ["evd-0001"],
                "contributions": ["con-0002"],
                "title": "Evidence Across Tasks",
                "copy": (
                    "Reported evaluations show benefits over reasoning-only "
                    "and action-only baselines."
                ),
            },
        },
        "visuals": [
            {
                "source_id": "fig-0001",
                "stage": "solution",
                "role": "illustrate_pipeline",
                "reason": (
                    "The trajectory makes the reasoning-action-observation "
                    "loop directly inspectable."
                ),
                "claims": ["clm-0001"],
                "evidence": ["evd-0003"],
                "display_role": "focal_method",
                "size_level": "hero",
                "caption": (
                    "A ReAct trajectory alternates reasoning, action, and "
                    "environment feedback."
                ),
            },
            {
                "source_id": "tbl-0001",
                "stage": "evidence",
                "role": "show_evidence",
                "reason": "The table grounds cross-task baseline comparisons.",
                "claims": ["clm-0002"],
                "evidence": ["evd-0001"],
                "display_role": "primary_evidence",
                "size_level": "large",
                "caption": (
                    "Reported HotpotQA and Fever results compare ReAct with "
                    "reasoning-only and action-only prompting."
                ),
            },
            {
                "source_id": "tbl-0002",
                "stage": "problem",
                "role": "compare_results",
                "reason": (
                    "The failure-mode comparison makes complementary agent "
                    "weaknesses concrete."
                ),
                "claims": ["clm-0001"],
                "evidence": ["evd-0003"],
                "display_role": "comparison",
                "size_level": "medium",
                "caption": (
                    "Failure analysis contrasts where ReAct and "
                    "chain-of-thought trajectories break down."
                ),
            },
        ],
    },
    "resnet": {
        "layout_type": "central_method",
        "story_archetype": "method_first",
        "flow": ["solution", "problem", "insight", "evidence"],
        "section_gap_level": "small",
        "main_message": (
            "Residual learning makes very deep networks easier to optimize by "
            "learning changes around an identity path."
        ),
        "stages": {
            "problem": {
                "sources": ["sec-0002-p0020", "fig-0001"],
                "claims": ["clm-0001"],
                "evidence": ["evd-0001"],
                "contributions": [],
                "title": "Depth Creates Degradation",
                "copy": (
                    "Simply stacking layers can make optimization harder even "
                    "when overfitting is not the cause."
                ),
            },
            "gap": {
                "sources": ["sec-0002-p0020", "sec-0002-p0030"],
                "claims": ["clm-0001"],
                "evidence": ["evd-0001"],
                "contributions": [],
                "title": "A Better Parameterization",
                "copy": (
                    "A deeper model needs a formulation that preserves an "
                    "easy identity solution."
                ),
            },
            "insight": {
                "sources": ["sec-0002-p0030"],
                "claims": ["clm-0001"],
                "evidence": ["evd-0001"],
                "contributions": ["con-0001"],
                "title": "Learn the Residual",
                "copy": (
                    "Learning a change around identity is easier than learning "
                    "the full mapping from scratch."
                ),
            },
            "solution": {
                "sources": ["sec-0002-p0030", "fig-0002"],
                "claims": ["clm-0001"],
                "evidence": ["evd-0001"],
                "contributions": ["con-0001"],
                "title": "Identity Shortcuts",
                "copy": (
                    "The block learns a residual and adds the unchanged input "
                    "through a shortcut."
                ),
            },
            "evidence": {
                "sources": [
                    "sec-0002-p0032",
                    "fig-0004",
                    "tbl-0003"
                ],
                "claims": ["clm-0001", "clm-0002"],
                "evidence": ["evd-0001", "evd-0002"],
                "contributions": ["con-0002"],
                "title": "Depth Becomes an Advantage",
                "copy": (
                    "Controlled comparisons show deeper residual networks "
                    "optimize effectively and improve recognition."
                ),
            },
        },
        "visuals": [
            {
                "source_id": "fig-0002",
                "stage": "solution",
                "role": "explain_method",
                "reason": (
                    "The residual block directly exposes the learned residual "
                    "and identity shortcut."
                ),
                "claims": ["clm-0001"],
                "evidence": ["evd-0001"],
                "display_role": "focal_method",
                "size_level": "hero",
                "caption": (
                    "The residual block learns a change while the identity "
                    "path carries the input forward."
                ),
            },
            {
                "source_id": "fig-0001",
                "stage": "problem",
                "role": "establish_problem",
                "reason": "The curves expose optimization degradation.",
                "claims": ["clm-0001"],
                "evidence": ["evd-0001"],
                "display_role": "context",
                "size_level": "medium",
                "caption": (
                    "The deeper plain network has higher training error, "
                    "revealing degradation rather than overfitting."
                ),
            },
            {
                "source_id": "fig-0004",
                "stage": "evidence",
                "role": "compare_results",
                "reason": (
                    "Matched-depth curves compare plain and residual "
                    "optimization behavior."
                ),
                "claims": ["clm-0001"],
                "evidence": ["evd-0001"],
                "display_role": "comparison",
                "size_level": "large",
                "caption": (
                    "Residual networks reverse the degradation pattern in a "
                    "matched plain-versus-residual comparison."
                ),
            },
            {
                "source_id": "tbl-0003",
                "stage": "evidence",
                "role": "highlight_result",
                "reason": "The table grounds the reported ImageNet results.",
                "claims": ["clm-0002"],
                "evidence": ["evd-0002"],
                "display_role": "primary_evidence",
                "size_level": "large",
                "caption": (
                    "ImageNet error rates summarize the reported gains across "
                    "deeper residual models."
                ),
            },
        ],
    },
    "llama": {
        "layout_type": "three_column",
        "story_archetype": "benchmark_evidence",
        "flow": ["evidence", "problem", "solution", "insight", "gap"],
        "main_message": (
            "Smaller language models trained longer can deliver a stronger "
            "performance-efficiency trade-off at inference time."
        ),
        "stages": {
            "problem": {
                "sources": ["sec-0002-p0002"],
                "claims": ["clm-0001"],
                "evidence": ["evd-0003"],
                "contributions": [],
                "title": "Scale Is Not the Goal",
                "copy": (
                    "The practically useful model depends on inference budget, "
                    "not training compute alone."
                ),
            },
            "gap": {
                "sources": ["sec-0002-p0007"],
                "claims": ["clm-0003"],
                "evidence": ["evd-0002"],
                "contributions": [],
                "title": "Accessible Models Were Missing",
                "copy": (
                    "Competitive foundation models should not depend on "
                    "inaccessible proprietary training corpora."
                ),
            },
            "insight": {
                "sources": ["sec-0002-p0002", "sec-0002-p0006"],
                "claims": ["clm-0001"],
                "evidence": ["evd-0003"],
                "contributions": ["con-0002"],
                "title": "Spend Tokens, Save Parameters",
                "copy": (
                    "Training a smaller model longer can improve its "
                    "deployment trade-off."
                ),
            },
            "solution": {
                "sources": ["sec-0002-p0006", "sec-0002-p0007"],
                "claims": ["clm-0001", "clm-0003"],
                "evidence": ["evd-0002", "evd-0003"],
                "contributions": ["con-0001"],
                "title": "A Family for Inference Budgets",
                "copy": (
                    "LLaMA combines longer training with documented public "
                    "data across a family of model sizes."
                ),
            },
            "evidence": {
                "sources": [
                    "fig-0002",
                    "tbl-0003",
                    "sec-0002-p0006"
                ],
                "claims": ["clm-0001", "clm-0002"],
                "evidence": ["evd-0001", "evd-0003"],
                "contributions": ["con-0002"],
                "title": "Quality Keeps Improving",
                "copy": (
                    "Downstream quality continues improving late in training, "
                    "supporting longer training at fixed model size."
                ),
            },
        },
        "visuals": [
            {
                "source_id": "fig-0002",
                "stage": "evidence",
                "role": "highlight_result",
                "reason": (
                    "The curve shows that downstream performance keeps "
                    "improving late in pre-training."
                ),
                "claims": ["clm-0001"],
                "evidence": ["evd-0003"],
                "display_role": "primary_evidence",
                "size_level": "hero",
                "caption": (
                    "Downstream performance keeps improving as training "
                    "continues."
                ),
            },
            {
                "source_id": "tbl-0003",
                "stage": "evidence",
                "role": "compare_results",
                "reason": (
                    "The benchmark table provides a direct zero-shot "
                    "comparison."
                ),
                "claims": ["clm-0002"],
                "evidence": ["evd-0001"],
                "display_role": "comparison",
                "size_level": "large",
                "caption": (
                    "Zero-shot common-sense results compare the model family "
                    "with reported baselines."
                ),
            },
        ],
    },
}

STAGE_PURPOSES = {
    "problem": "Establish the concrete problem the paper addresses.",
    "gap": "Explain why existing approaches leave the problem unresolved.",
    "insight": "Introduce the conceptual shift behind the contribution.",
    "solution": "Explain how the proposed method realizes the insight.",
    "evidence": "Show the source-grounded evidence for the central claim.",
}
STAGE_QUESTIONS = {
    "problem": "What prevents the existing approach from succeeding?",
    "gap": "What capability or formulation is missing?",
    "insight": "What new idea changes the framing?",
    "solution": "How does the proposed method implement that idea?",
    "evidence": "What evidence supports the paper's main claim?",
}


def narrative_role(case: dict[str, Any], stage: str) -> str:
    if stage == "solution":
        return (
            "pipeline"
            if case["story_archetype"] == "system_pipeline"
            else "method"
        )
    if stage == "insight":
        return "concept"
    if stage == "evidence":
        return (
            "comparison"
            if case["story_archetype"] == "benchmark_evidence"
            else "evidence"
        )
    return stage


def visuals_for_stage(
    case: dict[str, Any],
    stage: str,
) -> list[dict[str, Any]]:
    return [
        visual for visual in case["visuals"] if visual["stage"] == stage
    ]


def preferred_composition(
    role: str,
    visual_count: int,
) -> str:
    if visual_count == 0:
        return "text_only"
    if visual_count > 1:
        return "comparison_pair" if role == "comparison" else "result_grid"
    if role in {"method", "pipeline", "system"}:
        return "visual_lead"
    if role in {"comparison", "evidence", "result"}:
        return "highlight_with_evidence"
    return "text_visual_split"


def narrative_response(case: dict[str, Any]) -> dict[str, Any]:
    sections: list[dict[str, Any]] = []
    story_flow: list[dict[str, Any]] = []
    for index, stage in enumerate(case["flow"], start=1):
        section_id = f"poster-sec-{index:03d}"
        stage_data = case["stages"][stage]
        stage_visuals = visuals_for_stage(case, stage)
        role = narrative_role(case, stage)
        importance = (
            "essential"
            if stage in {"solution", "evidence"}
            else "high"
            if stage_visuals
            else "medium"
        )
        common = {
            "source_ids": stage_data["sources"],
            "claim_ids": stage_data["claims"],
            "evidence_ids": stage_data["evidence"],
            "contribution_ids": stage_data["contributions"],
        }
        story_flow.append(
            {
                "beat_id": f"beat-{index:03d}",
                "narrative_role": role,
                "purpose": STAGE_PURPOSES[stage],
                "key_question": STAGE_QUESTIONS[stage],
                "narrative_intent": STAGE_PURPOSES[stage],
                "section_ids": [section_id],
                **copy.deepcopy(common),
            }
        )
        sections.append(
            {
                "id": section_id,
                "purpose": STAGE_PURPOSES[stage],
                "narrative_role": role,
                "key_question": STAGE_QUESTIONS[stage],
                "visual_requirement": (
                    "required" if stage_visuals else "none"
                ),
                "preferred_composition": preferred_composition(
                    role,
                    len(stage_visuals),
                ),
                "importance": importance,
                "no_visual_reason": (
                    None
                    if stage_visuals
                    else (
                        "No available Figure/Table has a distinct grounded "
                        f"role for this {role} section."
                    )
                ),
                **copy.deepcopy(common),
            }
        )

    all_sources = [
        source
        for stage in case["flow"]
        for source in case["stages"][stage]["sources"]
    ]
    all_claims = [
        claim
        for stage in case["flow"]
        for claim in case["stages"][stage]["claims"]
    ]
    all_evidence = [
        evidence
        for stage in case["flow"]
        for evidence in case["stages"][stage]["evidence"]
    ]
    all_contributions = [
        contribution
        for stage in case["flow"]
        for contribution in case["stages"][stage]["contributions"]
    ]
    return {
        "poster_story": {
            "story_archetype": case["story_archetype"],
            "main_message": case["main_message"],
            "main_message_source_ids": list(dict.fromkeys(all_sources))[:4],
            "main_message_claim_ids": list(dict.fromkeys(all_claims))[:2],
            "main_message_evidence_ids": list(dict.fromkeys(all_evidence))[:2],
            "main_message_contribution_ids": list(
                dict.fromkeys(all_contributions)
            )[:2],
            "story_flow": story_flow,
        },
        "sections": sections,
        "visual_story": [
            {
                "source_id": visual["source_id"],
                "role": visual["role"],
                "reason": visual["reason"],
                "section_ids": [
                    (
                        f"poster-sec-"
                        f"{case['flow'].index(visual['stage']) + 1:03d}"
                    )
                ],
                "importance": (
                    "essential"
                    if visual["size_level"] in {"hero", "large"}
                    else "high"
                ),
                "claim_ids": visual["claims"],
                "evidence_ids": visual["evidence"],
            }
            for visual in case["visuals"]
        ],
    }


def primary_block_type(role: str) -> str:
    return {
        "problem": "problem_statement",
        "method": "method_steps",
        "pipeline": "method_steps",
        "comparison": "comparison",
        "evidence": "result_highlight",
        "result": "result_highlight",
        "takeaway": "takeaway",
    }.get(role, "section_lede")


def content_response(case: dict[str, Any]) -> dict[str, Any]:
    sections: list[dict[str, Any]] = []
    block_number = 1
    for index, stage in enumerate(case["flow"], start=1):
        stage_data = case["stages"][stage]
        role = narrative_role(case, stage)
        block_type = primary_block_type(role)
        evidence_required = block_type in {
            "comparison",
            "result_highlight",
            "key_number",
        }
        blocks: list[dict[str, Any]] = [
            {
                "block_id": f"content-{block_number:04d}",
                "type": block_type,
                "text": stage_data["copy"],
                "source_ids": stage_data["sources"],
                "claim_ids": (
                    stage_data["claims"] if evidence_required else []
                ),
                "evidence_ids": (
                    stage_data["evidence"] if evidence_required else []
                ),
            }
        ]
        block_number += 1
        for visual in visuals_for_stage(case, stage):
            blocks.append(
                {
                    "block_id": f"content-{block_number:04d}",
                    "type": "figure_caption",
                    "text": visual["caption"],
                    "source_ids": [visual["source_id"]],
                    "claim_ids": visual["claims"],
                    "evidence_ids": visual["evidence"],
                    "visual_source_id": visual["source_id"],
                }
            )
            block_number += 1
            if visual["role"] in {
                "illustrate_pipeline",
                "explain_method",
            }:
                blocks.append(
                    {
                        "block_id": f"content-{block_number:04d}",
                        "type": "figure_annotation",
                        "text": visual["reason"],
                        "source_ids": [visual["source_id"]],
                        "claim_ids": visual["claims"],
                        "evidence_ids": visual["evidence"],
                        "visual_source_id": visual["source_id"],
                    }
                )
                block_number += 1
        sections.append(
            {
                "id": f"poster-sec-{index:03d}",
                "title": stage_data["title"],
                "title_source_ids": [stage_data["sources"][0]],
                "content_blocks": blocks,
            }
        )
    return {"language": "en", "sections": sections}


def spec_response(case: dict[str, Any]) -> dict[str, Any]:
    layout_type = case["layout_type"]
    section_count = len(case["flow"])
    if layout_type == "story_flow":
        if section_count == 4:
            positions = (
                ("flow_start", 1),
                ("flow_middle", 1),
                ("flow_middle", 2),
                ("flow_end", 1),
            )
        else:
            positions = tuple(
                (
                    "flow_start"
                    if index == 0
                    else "flow_end"
                    if index == section_count - 1
                    else "flow_middle",
                    (
                        1
                        if index in {0, section_count - 1}
                        else index
                    ),
                )
                for index in range(section_count)
            )
    elif layout_type == "central_method":
        positions = (
            ("center_focus", 1),
            ("left_support", 1),
            ("right_support", 1),
            ("bottom_evidence", 1),
        )
    else:
        positions = (
            ("column_1", 1),
            ("column_1", 2),
            ("column_2", 1),
            ("column_2", 2),
            ("column_3", 1),
        )

    section_allocations: list[dict[str, Any]] = []
    narrative = narrative_response(case)
    content = content_response(case)
    narrative_sections = {
        section["id"]: section for section in narrative["sections"]
    }
    content_sections = {
        section["id"]: section for section in content["sections"]
    }
    for index, (position, order) in enumerate(positions, start=1):
        section_id = f"poster-sec-{index:03d}"
        narrative_section = narrative_sections[section_id]
        section_visuals = visuals_for_stage(
            case,
            case["flow"][index - 1],
        )
        importance = narrative_section["importance"]
        content_order: list[str] = []
        for block in content_sections[section_id]["content_blocks"]:
            if block["type"] == "figure_caption":
                content_order.append(block["visual_source_id"])
            content_order.append(block["block_id"])
        section_allocations.append(
            {
                "id": section_id,
                "position": position,
                "priority": (
                    "primary"
                    if importance == "essential"
                    else "secondary"
                    if importance == "high"
                    else "supporting"
                ),
                "space_weight": (
                    3
                    if importance == "essential"
                    else 2
                    if importance == "high"
                    else 1
                ),
                "order_in_position": order,
                "keep_together": True,
                "composition": narrative_section[
                    "preferred_composition"
                ],
                "visual_text_relation": (
                    "grid"
                    if len(section_visuals) > 1
                    else "side_by_side"
                    if section_visuals
                    else "stacked"
                ),
                "target_visual_share": (
                    "dominant"
                    if any(
                        visual["size_level"] == "hero"
                        for visual in section_visuals
                    )
                    else "balanced"
                    if section_visuals
                    else "none"
                ),
                "density_target": (
                    "high"
                    if len(
                        content_sections[section_id]["content_blocks"]
                    )
                    >= 3
                    else "medium"
                    if len(
                        content_sections[section_id]["content_blocks"]
                    )
                    == 2
                    else "low"
                ),
                "allow_span": (
                    2
                    if layout_type == "three_column"
                    and importance in {"essential", "high"}
                    else 1
                ),
                "content_order": content_order,
            }
        )

    captions = {
        block["visual_source_id"]: block["block_id"]
        for section in content["sections"]
        for block in section["content_blocks"]
        if block["type"] == "figure_caption"
    }
    visual_orders: dict[str, int] = {}
    visual_elements = []
    for visual in case["visuals"]:
        section_index = case["flow"].index(visual["stage"]) + 1
        section_id = f"poster-sec-{section_index:03d}"
        visual_orders[section_id] = visual_orders.get(section_id, 0) + 1
        visual_elements.append(
            {
                "source_id": visual["source_id"],
                "section_id": section_id,
                "caption_block_id": captions[visual["source_id"]],
                "display_role": visual["display_role"],
                "size_level": visual["size_level"],
                "caption_position": "below",
                "order_in_section": visual_orders[section_id],
            }
        )

    return {
        "layout": {
            "type": layout_type,
            "rationale": (
                f"The {layout_type} developer template matches the paper's "
                "planned narrative emphasis."
            ),
            "reading_order": [
                f"poster-sec-{index:03d}"
                for index in range(1, section_count + 1)
            ],
            "sections": section_allocations,
        },
        "visual_elements": visual_elements,
        "rendering_hints": {
            "orientation": "landscape",
            "reading_direction": "left_to_right",
            "density": "balanced",
            "section_gap_level": case.get(
                "section_gap_level",
                "medium",
            ),
            "content_overflow_policy": "fail",
        },
    }


def require_valid(label: str, report: dict[str, Any]) -> None:
    if not report["valid"]:
        raise RuntimeError(f"{label} failed: {report['errors']}")


def run_case(name: str, case: dict[str, Any]) -> dict[str, Any]:
    output_root = RUN_ROOT / name / "output"
    semantic_path = output_root / "semantic_representation.eval.json"
    workspace = output_root / "poster_intermediate"
    response_root = output_root / "agent_responses"
    response_root.mkdir(parents=True, exist_ok=True)

    prepare_narrative(semantic_path, workspace=workspace)
    narrative_response_path = (
        response_root / "agent-poster-narrative.json"
    )
    write_json_atomic(narrative_response_path, narrative_response(case))
    save_narrative(
        semantic_path,
        workspace=workspace,
        response=narrative_response_path,
    )
    narrative_path = output_root / "poster_narrative.json"
    narrative, narrative_report = assemble_narrative(
        semantic_path,
        workspace=workspace,
        narrative_schema_path=DEFAULT_NARRATIVE_SCHEMA,
        output_path=narrative_path,
        check_source=True,
        check_assets=True,
        skill_version="1.0.0",
    )
    require_valid(f"{name} narrative", narrative_report)
    write_json_atomic(narrative_path, narrative)
    write_json_atomic(
        output_root / "poster_narrative_validation_report.json",
        narrative_report,
    )

    prepare_content(
        narrative_path,
        semantic_path,
        workspace=workspace,
    )
    content_response_path = response_root / "agent-poster-content.json"
    write_json_atomic(content_response_path, content_response(case))
    save_content(
        narrative_path,
        semantic_path,
        workspace=workspace,
        response=content_response_path,
    )
    content_path = output_root / "poster_content.json"
    content, content_report = assemble_content(
        narrative_path,
        semantic_path,
        workspace=workspace,
        content_schema_path=DEFAULT_CONTENT_SCHEMA,
        narrative_schema_path=DEFAULT_NARRATIVE_SCHEMA,
        output_path=content_path,
        check_source=True,
        check_assets=True,
        skill_version="1.0.0",
    )
    require_valid(f"{name} content", content_report)
    write_json_atomic(content_path, content)
    write_json_atomic(
        output_root / "poster_content_validation_report.json",
        content_report,
    )

    prepare_layout(content_path, workspace=workspace)
    spec_response_path = response_root / "agent-poster-spec.json"
    write_json_atomic(spec_response_path, spec_response(case))
    save_layout(
        content_path,
        workspace=workspace,
        response=spec_response_path,
    )
    spec_path = output_root / "poster_spec.json"
    spec, spec_report = assemble_spec(
        content_path,
        workspace=workspace,
        spec_schema_path=DEFAULT_SPEC_SCHEMA,
        content_schema_path=DEFAULT_CONTENT_SCHEMA,
        narrative_schema_path=DEFAULT_NARRATIVE_SCHEMA,
        output_path=spec_path,
        skill_version="1.0.0",
    )
    require_valid(f"{name} spec", spec_report)
    write_json_atomic(spec_path, spec)
    write_json_atomic(
        output_root / "poster_spec_validation_report.json",
        spec_report,
    )
    assets, assets_report = build_poster_assets(
        spec_path,
        output_path=output_root / "poster_assets.json",
        validation_report_path=(
            output_root / "poster_assets_validation_report.json"
        ),
        check_source=True,
        check_assets=True,
        skill_version="1.0.0",
    )
    require_valid(f"{name} poster assets", assets_report)
    return {
        "case": name,
        "layout_type": case["layout_type"],
        "narrative_valid": narrative_report["valid"],
        "content_valid": content_report["valid"],
        "spec_valid": spec_report["valid"],
        "poster_assets_valid": assets_report["valid"],
        "registered_asset_count": len(assets["assets"]),
        "story_archetype": case["story_archetype"],
        "selected_visuals": [
            visual["source_id"] for visual in case["visuals"]
        ],
    }


def main() -> int:
    summaries = [run_case(name, case) for name, case in CASES.items()]
    write_json_atomic(RUN_ROOT / "module3-run-summary.json", summaries)
    for summary in summaries:
        print(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
