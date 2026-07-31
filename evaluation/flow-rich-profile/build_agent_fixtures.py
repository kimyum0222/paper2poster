#!/usr/bin/env python3
"""Export the checked-in Codex-authored three-paper Flow-rich responses.

This evaluation-only file contains fixed editorial decisions.  It performs no
semantic inference and is never imported by Module 3 or Module 4.
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module3.common import load_json_object, write_json_atomic


ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / "full-pipeline"
ROLES = [
    "paper_overview", "core_contribution", "why_it_works",
    "design_rationale", "evidence_interpretation",
    "practical_implication", "limitation", "takeaway",
]


def refs(sources: list[str], claims: list[str] | None = None, evidence: list[str] | None = None, contributions: list[str] | None = None) -> dict[str, list[str]]:
    return {
        "source_ids": sources,
        "claim_ids": claims or [],
        "evidence_ids": evidence or [],
        "contribution_ids": contributions or [],
    }


def intent(intent_id: str, role: str, grounding: str, value: dict[str, list[str]], *, required: bool = True) -> dict[str, Any]:
    return {
        "intent_id": intent_id, "content_role": role, "required": required,
        "coverage_mode": "primary", **value, "grounding_mode": grounding,
    }


def section(section_id: str, role: str, purpose: str, question: str, value: dict[str, list[str]], intents: list[dict[str, Any]], *, visual: bool = False, composition: str = "text_only", importance: str = "high") -> dict[str, Any]:
    return {
        "id": section_id, "purpose": purpose, "narrative_role": role,
        "key_question": question,
        "visual_requirement": "required" if visual else "none",
        "preferred_composition": composition,
        "importance": importance,
        "no_visual_reason": None if visual else "No selected Figure/Table has a distinct grounded role in this Section.",
        **value, "content_intents": intents,
    }


def beat(index: int, value: dict[str, Any]) -> dict[str, Any]:
    return {
        "beat_id": f"beat-{index:03d}",
        "narrative_role": value["narrative_role"],
        "purpose": value["purpose"], "key_question": value["key_question"],
        "narrative_intent": value["purpose"], "section_ids": [value["id"]],
        **refs(value["source_ids"], value["claim_ids"], value["evidence_ids"], value["contribution_ids"]),
    }


def capability(role: str, availability: str, grounding: str, value: dict[str, list[str]], reason: str) -> dict[str, Any]:
    return {
        "content_role": role, "availability": availability,
        "grounding_mode": grounding, **value, "reason": reason,
    }


def status(ok: bool = True, reason: str | None = None) -> dict[str, Any]:
    return {
        "status": "within_range" if ok else "insufficient_grounded_content",
        "reason": None if ok else (reason or "The grounded visual caption is intentionally shorter than the role-level prose target."),
    }


def block(block_id: str, primitive: str, text: str, role: str, intent_id: str, grounding: str, value: dict[str, list[str]], lineage: list[str], *, coverage: str = "primary", visual: str | None = None, enough: bool = True) -> dict[str, Any]:
    result = {
        "block_id": block_id, "type": primitive, "text": text,
        "content_role": role, "intent_ids": [intent_id],
        "coverage_mode": coverage, "grounding_mode": grounding,
        **value, "budget_status": status(enough),
        "semantic_field_lineage": lineage,
    }
    if visual:
        result["visual_source_id"] = visual
    return result


def content_section(section_id: str, title: str, title_sources: list[str], blocks: list[dict[str, Any]]) -> dict[str, Any]:
    return {"id": section_id, "title": title, "title_source_ids": title_sources, "content_blocks": blocks}


def visual(source_id: str, role: str, section_id: str, reason: str, claims: list[str], evidence: list[str], importance: str = "essential") -> dict[str, Any]:
    return {"source_id": source_id, "role": role, "reason": reason, "section_ids": [section_id], "importance": importance, "claim_ids": claims, "evidence_ids": evidence}


def response_react() -> tuple[dict[str, Any], dict[str, Any]]:
    overview = refs(["sec-0002-p0006", "sec-0002-p0007", "sec-0002-p0008", "sec-0010-p0001"], ["clm-0001", "clm-0002", "clm-0003"], ["evd-0001", "evd-0003"], ["con-0001", "con-0002"])
    method = refs(["sec-0002-p0007", "fig-0001"], ["clm-0001"], ["evd-0003"], ["con-0001"])
    results = refs(["sec-0002-p0008", "tbl-0001"], ["clm-0002"], ["evd-0001"], ["con-0002"])
    closing = refs(["sec-0010-p0001", "sec-0002-p0006", "sec-0002-p0008", "tbl-0002"], ["clm-0002", "clm-0003"], ["evd-0001", "evd-0003"], ["con-0002"])
    sections = [
        section("poster-sec-001", "overview", "Orient the reader to the problem, approach, and grounded outcome.", "What did ReAct change and what did the evaluations establish?", overview, [intent("intent-001", "paper_overview", "claim_evidence_synthesis", overview)], importance="essential"),
        section("poster-sec-002", "mechanism", "Explain the contribution, grounded loop, and interleaving choice.", "How does the reasoning-action-observation loop work?", method, [
            intent("intent-002", "core_contribution", "claim_synthesis", refs(method["source_ids"], ["clm-0001"], [], ["con-0001"])),
            intent("intent-003", "why_it_works", "claim_evidence_synthesis", refs(method["source_ids"], ["clm-0001"], ["evd-0003"], ["con-0001"])),
            intent("intent-004", "design_rationale", "claim_evidence_synthesis", refs(method["source_ids"], [], ["evd-0003"], ["con-0001"])),
        ], visual=True, composition="visual_lead", importance="essential"),
        section("poster-sec-003", "evidence_interpretation", "Interpret the cross-task evidence without overstating it.", "What do the reported comparisons support?", results, [intent("intent-005", "evidence_interpretation", "claim_evidence_synthesis", results)], visual=True, composition="highlight_with_evidence", importance="essential"),
        section("poster-sec-004", "takeaway", "Close with the practical implication, bounded limitation, and takeaway.", "What should a reader retain, and what remains limited?", closing, [
            intent("intent-006", "practical_implication", "claim_synthesis", refs(closing["source_ids"], ["clm-0003"], [], closing["contribution_ids"])),
            intent("intent-007", "limitation", "claim_evidence_synthesis", refs(closing["source_ids"], ["clm-0003"], ["evd-0003"], closing["contribution_ids"])),
            intent("intent-008", "takeaway", "claim_synthesis", refs(closing["source_ids"], ["clm-0002"], [], closing["contribution_ids"])),
        ], visual=True, composition="text_visual_split"),
    ]
    narrative = {
        "poster_story": {
            "story_archetype": "system_pipeline",
            "main_message": "ReAct interleaves reasoning with actions and observations so external feedback can ground the evolving trajectory.",
            "main_message_source_ids": overview["source_ids"],
            "main_message_claim_ids": ["clm-0001", "clm-0002"],
            "main_message_evidence_ids": ["evd-0001", "evd-0003"],
            "main_message_contribution_ids": ["con-0001", "con-0002"],
            "story_flow": [beat(i, value) for i, value in enumerate(sections, 1)],
        },
        "sections": sections,
        "visual_story": [
            visual("fig-0001", "illustrate_pipeline", "poster-sec-002", "The trajectory makes the closed loop directly inspectable.", ["clm-0001"], ["evd-0003"]),
            visual("tbl-0001", "show_evidence", "poster-sec-003", "The table grounds cross-task baseline comparisons.", ["clm-0002"], ["evd-0001"]),
            visual("tbl-0002", "compare_results", "poster-sec-004", "The failure-mode table preserves the method's known limitations.", ["clm-0003"], ["evd-0003"], "high"),
        ],
        "content_capabilities": [
            capability("paper_overview", "ready", "claim_evidence_synthesis", overview, "Problem, approach, and evaluated impact are all present."),
            capability("core_contribution", "ready", "claim_synthesis", method, "The interleaved prompting contribution is explicit."),
            capability("why_it_works", "ready", "claim_evidence_synthesis", method, "The closed-loop grounding explanation is linked to trajectory evidence."),
            capability("design_rationale", "ready", "claim_evidence_synthesis", method, "Interleaving is supported as a unified trajectory design choice."),
            capability("evidence_interpretation", "ready", "claim_evidence_synthesis", results, "Cross-task comparisons have linked claim and evidence records."),
            capability("practical_implication", "ready", "claim_synthesis", closing, "Inspectable trajectories support correction and tool-use implications."),
            capability("limitation", "ready", "claim_evidence_synthesis", closing, "The source records reasoning, retrieval, and demonstration limitations."),
            capability("takeaway", "ready", "claim_evidence_synthesis", closing, "The central result can be summarized without claiming failures are eliminated."),
        ],
    }
    content = {
        "language": "en",
        "sections": [
            content_section("poster-sec-001", "ReAct at a Glance", ["sec-0002-p0006", "sec-0002-p0007"], [
                block("content-0001", "section_lede", "Reason-only traces can drift without environmental grounding, while action-only trajectories can lack high-level planning and recovery. ReAct addresses both weaknesses by interleaving reasoning, actions, and observations in one trajectory. Across the evaluated question-answering, fact-verification, and interactive tasks, the reported comparisons support complementary gains while retaining visible reasoning and search failure modes.", "paper_overview", "intent-001", "claim_evidence_synthesis", overview, ["semantic_representation#/paper_story/problem/items/0", "semantic_representation#/paper_story/solution/items/0", "semantic_representation#/paper_story/evidence/items/0", "semantic_representation#/paper_story/impact/items/0"]),
            ]),
            content_section("poster-sec-002", "Reason, Act, Observe", ["sec-0002-p0007"], [
                block("content-0002", "bullet_list", "ReAct contributes a prompting pattern that places language thoughts, task actions, and environment observations inside a single evolving trajectory. Thoughts update the working context; actions change or query the environment; observations return evidence for what the model should consider next.", "core_contribution", "intent-002", "claim_synthesis", refs(method["source_ids"], ["clm-0001"], [], ["con-0001"]), ["semantic_representation#/contributions/0", "semantic_representation#/evidence_map/claims/0"]),
                block("content-0003", "section_lede", "The loop works by allowing each reasoning step to guide an external action and each observation to constrain later reasoning. The linked trajectory evidence supports this grounding relationship, but it does not show that hallucination, reasoning errors, or search failures disappear.", "why_it_works", "intent-003", "claim_evidence_synthesis", refs(method["source_ids"], ["clm-0001"], ["evd-0003"], ["con-0001"]), ["semantic_representation#/paper_story/key_insight/items/0", "semantic_representation#/evidence_map/evidence/2"]),
                block("content-0004", "method_steps", "Interleaving keeps planning and interaction in the same context rather than running reasoning once before acting. This design lets observations revise the trajectory and keeps the sequence inspectable for later diagnosis or human correction.", "design_rationale", "intent-004", "claim_evidence_synthesis", refs(method["source_ids"], [], ["evd-0003"], ["con-0001"]), ["semantic_representation#/paper_story/solution/items/0", "semantic_representation#/evidence_map/evidence/2"]),
                block("content-0005", "figure_caption", "The example trajectory alternates thoughts, environment-facing actions, and observations, exposing how feedback enters subsequent reasoning.", "core_contribution", "intent-002", "claim_synthesis", refs(["fig-0001", "sec-0002-p0007"], ["clm-0001"], [], ["con-0001"]), ["semantic_representation#/content_elements/7", "semantic_representation#/evidence_map/claims/0"], coverage="caption_support", visual="fig-0001", enough=False),
            ]),
            content_section("poster-sec-003", "What the Evidence Supports", ["sec-0002-p0008"], [
                block("content-0006", "result_highlight", "Across the evaluated tasks, ReAct and its hybrid variants improve on action-only or reasoning-only baselines under the reported settings. The breadth of these comparisons supports the claimed synergy between deliberation and interaction, rather than proving that one prompting strategy dominates every task or budget.", "evidence_interpretation", "intent-005", "claim_evidence_synthesis", results, ["semantic_representation#/evidence_map/claims/1", "semantic_representation#/evidence_map/evidence/0", "semantic_representation#/evidence_map/links/1"]),
                block("content-0007", "figure_caption", "Reported task results compare ReAct with reasoning-only and action-only prompting baselines.", "evidence_interpretation", "intent-005", "claim_evidence_synthesis", refs(["tbl-0001", "sec-0002-p0008"], ["clm-0002"], ["evd-0001"], ["con-0002"]), ["semantic_representation#/content_elements/12", "semantic_representation#/evidence_map/evidence/0"], coverage="caption_support", visual="tbl-0001", enough=False),
            ]),
            content_section("poster-sec-004", "Use the Loop, Keep the Limits", ["sec-0010-p0001", "sec-0002-p0006"], [
                block("content-0008", "bullet_list", "Because thoughts, actions, and observations remain visible in one trajectory, a user can inspect where an agent changed course and can intervene with corrective context. This makes ReAct a practical pattern for grounded tool use and human-in-the-loop correction.", "practical_implication", "intent-006", "claim_synthesis", refs(closing["source_ids"], ["clm-0003"], [], ["con-0002"]), ["semantic_representation#/paper_story/impact/items/0", "semantic_representation#/evidence_map/claims/2"]),
                block("content-0009", "bullet_list", "ReAct still depends on useful demonstrations and sufficient context, and its traces retain identifiable reasoning and retrieval failures. The evidence supports improved grounding and inspectability, not the elimination of hallucination or failure.", "limitation", "intent-007", "claim_evidence_synthesis", refs(closing["source_ids"], ["clm-0003"], ["evd-0003"], ["con-0002"]), ["semantic_representation#/evidence_map/claims/2", "semantic_representation#/evidence_map/evidence/2"]),
                block("content-0010", "takeaway", "Interleave reasoning with environment feedback when a task requires both planning and action, while preserving the trajectory's remaining failure modes for inspection.", "takeaway", "intent-008", "claim_synthesis", refs(closing["source_ids"], ["clm-0002"], [], ["con-0002"]), ["semantic_representation#/paper_story/key_insight/items/0", "semantic_representation#/evidence_map/claims/1"], enough=False),
                block("content-0011", "figure_caption", "The coded failure modes show that grounded interaction improves diagnosis without removing reasoning or search errors.", "limitation", "intent-007", "claim_evidence_synthesis", refs(["tbl-0002", "sec-0002-p0006"], ["clm-0003"], ["evd-0003"], ["con-0002"]), ["semantic_representation#/content_elements/13", "semantic_representation#/evidence_map/evidence/2"], coverage="caption_support", visual="tbl-0002", enough=False),
            ]),
        ],
        "omissions": [],
    }
    return narrative, content


def response_resnet() -> tuple[dict[str, Any], dict[str, Any]]:
    overview = refs(["sec-0001-p0001", "sec-0002-p0020", "sec-0002-p0030", "sec-0002-p0032"], ["clm-0001", "clm-0002"], ["evd-0001", "evd-0002"], ["con-0001", "con-0002"])
    method = refs(["sec-0002-p0030", "fig-0002"], ["clm-0001"], ["evd-0001"], ["con-0001"])
    results = refs(["sec-0002-p0032", "fig-0004", "tbl-0003"], ["clm-0001", "clm-0002"], ["evd-0001", "evd-0002"], ["con-0002"])
    closing = refs(["sec-0001-p0002", "sec-0011-p0052", "fig-0001"], ["clm-0001", "clm-0003"], ["evd-0001", "evd-0003"], ["con-0002"])
    sections = [
        section("poster-sec-001", "overview", "Summarize degradation, residual learning, and the supported result.", "Why does residual learning matter?", overview, [intent("intent-001", "paper_overview", "claim_evidence_synthesis", overview)], importance="essential"),
        section("poster-sec-002", "mechanism", "Explain residual parameterization and its qualified optimization hypothesis.", "Why can an identity shortcut make deeper models easier to optimize?", method, [
            intent("intent-002", "core_contribution", "claim_synthesis", refs(method["source_ids"], ["clm-0001"], [], ["con-0001"])),
            intent("intent-003", "why_it_works", "qualified_hypothesis", method),
            intent("intent-004", "design_rationale", "direct_source", refs(method["source_ids"], [], [], ["con-0001"])),
        ], visual=True, composition="visual_lead", importance="essential"),
        section("poster-sec-003", "evidence_interpretation", "Interpret controlled optimization and recognition evidence.", "What do the matched curves and benchmark table establish?", results, [intent("intent-005", "evidence_interpretation", "claim_evidence_synthesis", results)], visual=True, composition="result_grid", importance="essential"),
        section("poster-sec-004", "takeaway", "State transfer implications and preserve the narrow very-deep observation.", "Where does the result transfer, and what should not be generalized?", closing, [
            intent("intent-006", "practical_implication", "claim_evidence_synthesis", refs(closing["source_ids"], ["clm-0003"], ["evd-0003"], closing["contribution_ids"])),
            intent("intent-007", "limitation", "direct_source", refs(closing["source_ids"], [], [], closing["contribution_ids"])),
            intent("intent-008", "takeaway", "claim_synthesis", refs(closing["source_ids"], ["clm-0003"], [], closing["contribution_ids"])),
        ], visual=True, composition="text_visual_split"),
    ]
    narrative = {
        "poster_story": {"story_archetype": "method_first", "main_message": "Residual parameterization learns changes around an identity path, making substantially deeper networks easier to optimize than matched plain networks.", "main_message_source_ids": overview["source_ids"], "main_message_claim_ids": ["clm-0001", "clm-0002"], "main_message_evidence_ids": ["evd-0001", "evd-0002"], "main_message_contribution_ids": ["con-0001", "con-0002"], "story_flow": [beat(i, value) for i, value in enumerate(sections, 1)]},
        "sections": sections,
        "visual_story": [
            visual("fig-0002", "explain_method", "poster-sec-002", "The residual block exposes the learned residual and identity shortcut.", ["clm-0001"], ["evd-0001"]),
            visual("fig-0004", "compare_results", "poster-sec-003", "Matched-depth curves compare plain and residual optimization.", ["clm-0001"], ["evd-0001"]),
            visual("tbl-0003", "highlight_result", "poster-sec-003", "The table grounds the reported recognition results.", ["clm-0002"], ["evd-0002"]),
            visual("fig-0001", "establish_problem", "poster-sec-004", "The degradation curves delimit the optimization problem addressed by residual learning.", ["clm-0001"], ["evd-0001"], "high"),
        ],
        "content_capabilities": [
            capability("paper_overview", "ready", "claim_evidence_synthesis", overview, "Problem, method, and findings are explicit."),
            capability("core_contribution", "ready", "claim_synthesis", method, "Residual parameterization and identity shortcuts are explicit."),
            capability("why_it_works", "partial", "qualified_hypothesis", method, "The near-zero residual explanation is a qualified optimization hypothesis."),
            capability("design_rationale", "ready", "claim_synthesis", method, "Identity shortcuts and bottleneck efficiency are grounded design choices."),
            capability("evidence_interpretation", "ready", "claim_evidence_synthesis", results, "Matched curves and benchmark evidence have explicit links."),
            capability("practical_implication", "ready", "claim_evidence_synthesis", closing, "Transfer evidence supports use as a recognition backbone."),
            capability("limitation", "partial", "direct_source", closing, "Only a narrow very-deep experiment supports the scoped observation."),
            capability("takeaway", "ready", "claim_evidence_synthesis", closing, "The optimization contribution can be summarized without a universal depth claim."),
        ],
    }
    content = {
        "language": "en", "omissions": [], "sections": [
            content_section("poster-sec-001", "Residual Learning at a Glance", ["sec-0002-p0020", "sec-0002-p0030"], [
                block("content-0001", "section_lede", "Simply stacking more layers can increase training error even when overfitting is not the explanation. Residual learning reframes each stack as a learned change around an identity path. Controlled plain-versus-residual comparisons show that this parameterization eases optimization, while deeper residual models improve recognition under the paper's evaluated architectures and datasets.", "paper_overview", "intent-001", "claim_evidence_synthesis", refs(overview["source_ids"], ["clm-0001", "clm-0002"], ["evd-0001"], ["con-0001", "con-0002"]), ["semantic_representation#/paper_story/problem/items/0", "semantic_representation#/paper_story/solution/items/0", "semantic_representation#/paper_story/evidence/items/0"]),
            ]),
            content_section("poster-sec-002", "Learn the Residual", ["sec-0002-p0030"], [
                block("content-0002", "bullet_list", "A residual block learns a change to the input and adds the unchanged input through an identity shortcut. This parameterization supplies a simple building block for substantially deeper networks without adding parameters or substantial computation to identity shortcuts.", "core_contribution", "intent-002", "claim_synthesis", refs(method["source_ids"], ["clm-0001"], [], ["con-0001"]), ["semantic_representation#/contributions/0", "semantic_representation#/paper_story/solution/items/0"]),
                block("content-0003", "section_lede", "If the desired mapping is close to identity, the authors hypothesize that driving a residual toward zero may be easier than fitting the full mapping directly. The matched optimization evidence is consistent with this explanation, but it does not establish a universal causal mechanism for every deep architecture.", "why_it_works", "intent-003", "qualified_hypothesis", method, ["semantic_representation#/paper_story/key_insight/items/0", "semantic_representation#/evidence_map/evidence/0"]),
                block("content-0004", "method_steps", "The identity shortcut preserves a direct signal path while the stacked layers focus on the residual. For deeper bottleneck designs, projection shortcuts are used only when dimensions change, keeping the central residual formulation practical at scale.", "design_rationale", "intent-004", "direct_source", refs(method["source_ids"], [], [], ["con-0001"]), ["semantic_representation#/paper_story/solution/items/0", "semantic_representation#/contributions/0"]),
                block("content-0005", "figure_caption", "The residual block learns a change while the identity path carries the input forward.", "core_contribution", "intent-002", "claim_synthesis", refs(["fig-0002", "sec-0002-p0030"], ["clm-0001"], [], ["con-0001"]), ["semantic_representation#/content_elements/7", "semantic_representation#/evidence_map/claims/0"], coverage="caption_support", visual="fig-0002", enough=False),
            ]),
            content_section("poster-sec-003", "Evidence: Optimization and Accuracy", ["sec-0002-p0032"], [
                block("content-0006", "result_highlight", "Matched training curves show the deeper plain model degrading while its residual counterpart optimizes effectively. Recognition tables then show gains from increased residual depth. Together, these results connect the parameterization to easier optimization and improved accuracy in the evaluated ImageNet and CIFAR settings, rather than proving that depth alone always helps.", "evidence_interpretation", "intent-005", "claim_evidence_synthesis", results, ["semantic_representation#/evidence_map/claims/0", "semantic_representation#/evidence_map/claims/1", "semantic_representation#/evidence_map/evidence/0", "semantic_representation#/evidence_map/evidence/1"]),
                block("content-0007", "figure_caption", "Matched curves show residual networks reversing the degradation pattern seen in deeper plain networks.", "evidence_interpretation", "intent-005", "claim_evidence_synthesis", refs(["fig-0004", "sec-0002-p0032"], ["clm-0001"], ["evd-0001"], ["con-0002"]), ["semantic_representation#/content_elements/9", "semantic_representation#/evidence_map/evidence/0"], coverage="caption_support", visual="fig-0004", enough=False),
                block("content-0008", "figure_caption", "Reported recognition errors compare deeper residual variants with prior systems and shallower counterparts.", "evidence_interpretation", "intent-005", "claim_evidence_synthesis", refs(["tbl-0003", "sec-0002-p0032"], ["clm-0002"], ["evd-0002"], ["con-0002"]), ["semantic_representation#/content_elements/14", "semantic_representation#/evidence_map/evidence/1"], coverage="caption_support", visual="tbl-0003", enough=False),
            ]),
            content_section("poster-sec-004", "Transfer, Scope, Takeaway", ["sec-0001-p0002", "sec-0011-p0052"], [
                block("content-0009", "bullet_list", "Residual representations transfer beyond classification: the reported detection and localization comparisons support their use as reusable visual backbones. The practical implication is a trainable deep representation family, not merely a single classifier architecture.", "practical_implication", "intent-006", "claim_evidence_synthesis", refs(closing["source_ids"], ["clm-0003"], ["evd-0003"], ["con-0002"]), ["semantic_representation#/paper_story/impact/items/0", "semantic_representation#/evidence_map/evidence/2"]),
                block("content-0010", "bullet_list", "The very-deep experiment is a narrow observation within the reported setting. It shows that the residual formulation can converge at extreme depth there; it should not be generalized into a universal depth limit or a guarantee for unrelated architectures.", "limitation", "intent-007", "direct_source", refs(closing["source_ids"], [], [], ["con-0002"]), ["semantic_representation#/contributions/1"], enough=True),
                block("content-0011", "takeaway", "Residual representations can serve as reusable visual backbones, but their value should be judged through matched optimization and downstream task evidence rather than depth alone.", "takeaway", "intent-008", "claim_synthesis", refs(closing["source_ids"], ["clm-0003"], [], ["con-0002"]), ["semantic_representation#/paper_story/impact/items/0", "semantic_representation#/evidence_map/claims/2"], enough=False),
                block("content-0012", "figure_caption", "The plain-network curves expose the degradation problem that residual parameterization is designed to address.", "limitation", "intent-007", "direct_source", refs(["fig-0001", "sec-0011-p0052"], [], [], ["con-0002"]), ["semantic_representation#/content_elements/6", "semantic_representation#/contributions/1"], coverage="caption_support", visual="fig-0001", enough=False),
            ]),
        ],
    }
    return narrative, content


def response_llama() -> tuple[dict[str, Any], dict[str, Any]]:
    overview = refs(["sec-0001-p0001", "sec-0002-p0002", "sec-0002-p0006", "sec-0002-p0007", "sec-0025-p0001"], ["clm-0001", "clm-0002", "clm-0003"], ["evd-0001", "evd-0002", "evd-0003"], ["con-0001", "con-0002"])
    method = refs(["sec-0002-p0002", "sec-0002-p0006", "sec-0002-p0007"], ["clm-0001", "clm-0003"], ["evd-0002", "evd-0003"], ["con-0001", "con-0002"])
    results = refs(["fig-0002", "tbl-0003", "sec-0002-p0006", "sec-0025-p0001"], ["clm-0001", "clm-0002"], ["evd-0001", "evd-0003"], ["con-0002"])
    closing = refs(["sec-0002-p0007", "sec-0025-p0001"], ["clm-0002", "clm-0003"], ["evd-0001", "evd-0002"], ["con-0001"])
    sections = [
        section("poster-sec-001", "overview", "Summarize the inference-budget problem, approach, and main comparison.", "What trade-off does LLaMA target?", overview, [intent("intent-001", "paper_overview", "claim_evidence_synthesis", overview)], importance="essential"),
        section("poster-sec-002", "design_rationale", "Explain the model-family contribution and bounded empirical rationale.", "Why train smaller models longer on documented public data?", method, [
            intent("intent-002", "core_contribution", "claim_synthesis", refs(method["source_ids"], ["clm-0001", "clm-0003"], [], ["con-0001"])),
            intent("intent-003", "why_it_works", "claim_evidence_synthesis", refs(method["source_ids"], ["clm-0001"], ["evd-0003"], ["con-0002"])),
            intent("intent-004", "design_rationale", "claim_evidence_synthesis", refs(method["source_ids"], ["clm-0003"], ["evd-0002"], ["con-0001"])),
        ], importance="essential"),
        section("poster-sec-003", "evidence_interpretation", "Interpret training curves and benchmark comparisons.", "What do the reported curves and tables support?", results, [intent("intent-005", "evidence_interpretation", "claim_evidence_synthesis", results)], visual=True, composition="comparison_pair", importance="essential"),
        section("poster-sec-004", "takeaway", "State research accessibility, bounded risks, and the central takeaway.", "What changes for researchers, and what remains limited?", closing, [
            intent("intent-006", "practical_implication", "claim_synthesis", refs(closing["source_ids"], ["clm-0003"], [], ["con-0001"])),
            intent("intent-007", "limitation", "direct_source", refs(closing["source_ids"], [], [], ["con-0001"])),
            intent("intent-008", "takeaway", "claim_evidence_synthesis", refs(closing["source_ids"], ["clm-0002"], ["evd-0001"], ["con-0001"])),
        ]),
    ]
    narrative = {
        "poster_story": {"story_archetype": "benchmark_evidence", "main_message": "For a target inference budget, smaller language models trained longer can offer a stronger performance-efficiency trade-off using documented public data.", "main_message_source_ids": overview["source_ids"], "main_message_claim_ids": ["clm-0001", "clm-0002", "clm-0003"], "main_message_evidence_ids": ["evd-0001", "evd-0002", "evd-0003"], "main_message_contribution_ids": ["con-0001", "con-0002"], "story_flow": [beat(i, value) for i, value in enumerate(sections, 1)]},
        "sections": sections,
        "visual_story": [
            visual("fig-0002", "highlight_result", "poster-sec-003", "The curve shows downstream performance continuing to improve late in training.", ["clm-0001"], ["evd-0003"]),
            visual("tbl-0003", "compare_results", "poster-sec-003", "The table provides a direct reported benchmark comparison.", ["clm-0002"], ["evd-0001"]),
        ],
        "content_capabilities": [
            capability("paper_overview", "ready", "claim_evidence_synthesis", overview, "Problem, approach, comparison, and impact are explicit."),
            capability("core_contribution", "ready", "claim_synthesis", method, "The released model family and training objective are explicit."),
            capability("why_it_works", "partial", "claim_evidence_synthesis", method, "Longer-training curves support an empirical explanation only."),
            capability("design_rationale", "ready", "claim_evidence_synthesis", method, "Inference budget and documented public data ground the high-level rationale."),
            capability("evidence_interpretation", "ready", "claim_evidence_synthesis", results, "Curves and benchmark tables have explicit claim-evidence links."),
            capability("practical_implication", "ready", "claim_synthesis", closing, "Release and public-data training support a research-access implication."),
            capability("limitation", "partial", "direct_source", closing, "The source discusses toxicity and bias risks, but not a complete deployment analysis."),
            capability("takeaway", "ready", "claim_evidence_synthesis", closing, "The reported efficiency comparison can be summarized without architecture causality."),
        ],
    }
    content = {
        "language": "en", "omissions": [], "sections": [
            content_section("poster-sec-001", "LLaMA at a Glance", ["sec-0002-p0002", "sec-0002-p0007"], [
                block("content-0001", "section_lede", "Training-compute-optimal scale is not always the best choice when inference cost matters, and inaccessible corpora limit reproducibility. LLaMA develops a family of smaller models trained longer on documented public data. Reported training curves and broad benchmarks support competitive performance across model sizes, including comparisons with substantially larger systems, while keeping the inference-budget trade-off central.", "paper_overview", "intent-001", "claim_evidence_synthesis", overview, ["semantic_representation#/paper_story/problem/items/0", "semantic_representation#/paper_story/solution/items/0", "semantic_representation#/paper_story/evidence/items/0", "semantic_representation#/paper_story/impact/items/0"]),
            ]),
            content_section("poster-sec-002", "Train Longer for Inference Budgets", ["sec-0002-p0002", "sec-0002-p0006"], [
                block("content-0002", "bullet_list", "The contribution is a released family of foundation language models sized for different inference budgets and trained on documented public sources. The work pairs the model family with an empirical scaling analysis of how additional training changes the performance-efficiency trade-off.", "core_contribution", "intent-002", "claim_synthesis", refs(method["source_ids"], ["clm-0001", "clm-0003"], [], ["con-0001"]), ["semantic_representation#/contributions/0", "semantic_representation#/evidence_map/claims/0", "semantic_representation#/evidence_map/claims/2"]),
                block("content-0003", "section_lede", "Training curves show that downstream quality continues improving late in pre-training, including for smaller models. This evidence supports longer training as an empirical explanation for the reported inference trade-off; it does not establish that RMSNorm, RoPE, SwiGLU, or another architectural choice caused the benchmark outcomes.", "why_it_works", "intent-003", "claim_evidence_synthesis", refs(method["source_ids"], ["clm-0001"], ["evd-0003"], ["con-0002"]), ["semantic_representation#/paper_story/key_insight/items/0", "semantic_representation#/evidence_map/evidence/2"]),
                block("content-0004", "method_steps", "The high-level design objective is to spend more of the training budget on tokens while keeping several model sizes available for inference constraints. Building the corpus from documented public sources also makes the training basis more inspectable and reproducible than an inaccessible proprietary mixture.", "design_rationale", "intent-004", "claim_evidence_synthesis", refs(method["source_ids"], ["clm-0003"], ["evd-0002"], ["con-0001"]), ["semantic_representation#/paper_story/research_gap/items/0", "semantic_representation#/evidence_map/evidence/1"]),
            ]),
            content_section("poster-sec-003", "Read the Curves and Comparisons", ["fig-0002", "tbl-0003"], [
                block("content-0005", "comparison", "The training curve supports continued gains from additional tokens at fixed model size, while the benchmark table supports the paper's reported size-efficiency comparisons. Together they justify evaluating models at an inference budget, but they do not turn every architecture or dataset choice into a causal explanation of performance.", "evidence_interpretation", "intent-005", "claim_evidence_synthesis", results, ["semantic_representation#/evidence_map/claims/0", "semantic_representation#/evidence_map/claims/1", "semantic_representation#/evidence_map/evidence/0", "semantic_representation#/evidence_map/evidence/2"]),
                block("content-0006", "figure_caption", "Downstream performance continues improving as training proceeds, supporting the longer-training observation.", "evidence_interpretation", "intent-005", "claim_evidence_synthesis", refs(["fig-0002", "sec-0002-p0006"], ["clm-0001"], ["evd-0003"], ["con-0002"]), ["semantic_representation#/content_elements/6", "semantic_representation#/evidence_map/evidence/2"], coverage="caption_support", visual="fig-0002", enough=False),
                block("content-0007", "figure_caption", "Reported zero-shot common-sense results compare the model family with named baselines.", "evidence_interpretation", "intent-005", "claim_evidence_synthesis", refs(["tbl-0003", "sec-0025-p0001"], ["clm-0002"], ["evd-0001"], ["con-0002"]), ["semantic_representation#/content_elements/9", "semantic_representation#/evidence_map/evidence/0"], coverage="caption_support", visual="tbl-0003", enough=False),
            ]),
            content_section("poster-sec-004", "Access with Explicit Limits", ["sec-0002-p0007", "sec-0025-p0001"], [
                block("content-0008", "bullet_list", "A released family trained on documented public data lowers the barrier to studying competitive foundation models across several inference budgets. Researchers can inspect the training mixture and choose a model size appropriate to available resources.", "practical_implication", "intent-006", "claim_synthesis", refs(closing["source_ids"], ["clm-0003"], [], ["con-0001"]), ["semantic_representation#/paper_story/impact/items/0", "semantic_representation#/evidence_map/claims/2"]),
                block("content-0009", "bullet_list", "The paper reports toxicity and bias risks and does not provide a complete deployment or social-impact evaluation. Public training data and research release do not by themselves establish safe behavior, fairness, or suitability for downstream deployment.", "limitation", "intent-007", "direct_source", refs(closing["source_ids"], [], [], ["con-0001"]), ["semantic_representation#/paper_story/impact/items/0"], enough=True),
                block("content-0010", "takeaway", "Evaluate language-model scale against inference cost and grounded benchmark evidence; longer training can make a smaller, openly documented model family competitive without implying architecture-level causality.", "takeaway", "intent-008", "claim_evidence_synthesis", refs(closing["source_ids"], ["clm-0002"], ["evd-0001"], ["con-0001"]), ["semantic_representation#/paper_story/key_insight/items/0", "semantic_representation#/evidence_map/evidence/0"], enough=False),
            ]),
        ],
    }
    return narrative, content


RESPONSES = {"react": response_react, "resnet": response_resnet, "llama": response_llama}
TEMPLATES = {"react": "central_hero_v2", "resnet": "method_heavy_v2", "llama": "result_heavy_v2"}


def spec_response(paper: str, content: dict[str, Any]) -> dict[str, Any]:
    block_ids = {section["id"]: [block["block_id"] for block in section["content_blocks"]] for section in content["sections"]}
    if paper == "react":
        layout_type, positions = "story_flow", ["flow_start", "flow_middle", "flow_middle", "flow_end"]
    elif paper == "resnet":
        layout_type, positions = "central_method", ["left_support", "center_focus", "bottom_evidence", "right_support"]
    else:
        layout_type, positions = "three_column", ["column_1", "column_1", "column_2", "column_3"]
    visual_map = {
        "react": [("fig-0001", 1, "content-0005", "focal_method", "hero"), ("tbl-0001", 2, "content-0007", "primary_evidence", "large"), ("tbl-0002", 3, "content-0011", "comparison", "medium")],
        "resnet": [("fig-0002", 1, "content-0005", "focal_method", "hero"), ("fig-0004", 2, "content-0007", "comparison", "large"), ("tbl-0003", 2, "content-0008", "primary_evidence", "large"), ("fig-0001", 3, "content-0012", "context", "medium")],
        "llama": [("fig-0002", 2, "content-0006", "primary_evidence", "hero"), ("tbl-0003", 2, "content-0007", "comparison", "large")],
    }[paper]
    visuals_by_section: dict[int, list[tuple[str, str]]] = {}
    for source_id, section_index, caption, _, _ in visual_map:
        visuals_by_section.setdefault(section_index, []).append((source_id, caption))
    sections = []
    orders: dict[str, int] = {}
    for index, content_section_value in enumerate(content["sections"]):
        position = positions[index]
        orders[position] = orders.get(position, 0) + 1
        visual_values = visuals_by_section.get(index, [])
        order = list(block_ids[content_section_value["id"]])
        for source_id, caption in visual_values:
            order.insert(order.index(caption), source_id)
        composition = "text_only"
        relation = "stacked"
        share = "none"
        if len(visual_values) == 1:
            composition, relation, share = "text_visual_split", "side_by_side", "balanced"
        elif len(visual_values) > 1:
            composition, relation, share = "result_grid", "grid", "dominant"
        if paper == "llama" and index == 2:
            composition = "comparison_pair"
        sections.append({
            "id": content_section_value["id"], "position": position,
            "priority": "primary" if index in {1, 2} else "secondary",
            "space_weight": 3 if index in {1, 2} else 2,
            "order_in_position": orders[position], "keep_together": True,
            "composition": composition, "visual_text_relation": relation,
            "target_visual_share": share, "density_target": "high" if index in {1, 2} else "medium",
            "allow_span": 1, "content_order": order,
        })
    visual_elements = []
    per_section: dict[int, int] = {}
    for source_id, section_index, caption, role, size in visual_map:
        per_section[section_index] = per_section.get(section_index, 0) + 1
        visual_elements.append({"source_id": source_id, "section_id": content["sections"][section_index]["id"], "caption_block_id": caption, "display_role": role, "size_level": size, "caption_position": "below", "order_in_section": per_section[section_index]})
    return {
        "layout": {"type": layout_type, "rationale": "The abstract Module 3 layout preserves the rich narrative order before experimental SVG Flow template selection.", "reading_order": [item["id"] for item in content["sections"]], "sections": sections},
        "visual_elements": visual_elements,
        "rendering_hints": {"orientation": "landscape", "reading_direction": "left_to_right", "density": "balanced", "section_gap_level": "small", "content_overflow_policy": "fail"},
    }


def selection_response(paper: str) -> dict[str, Any]:
    reasons = {
        "react": "The central-hero topology gives the grounded interaction trajectory the focal method position while keeping overview and evidence in independent reading columns.",
        "resnet": "The method-heavy topology prioritizes the residual block and preserves separate capacity for controlled results and scoped closing analysis.",
        "llama": "The result-heavy topology moves both selected evidence visuals into the center result region and keeps the overview out of the former left-column Hero position.",
    }
    return {"selected_template_id": TEMPLATES[paper], "matched_content_roles": ROLES, "rationale": reasons[paper], "warnings": []}


def assignment_response(paper: str, narrative: dict[str, Any], content: dict[str, Any]) -> dict[str, Any]:
    slots = {
        "react": ["overview-slot", "method-hero-slot", "evidence-interpretation-slot", "limitation-slot"],
        "resnet": ["overview-slot", "method-hero-slot", "evidence-interpretation-slot", "limitation-slot"],
        "llama": ["overview-slot", "method-slot", "result-hero-slot", "takeaway-slot"],
    }[paper]
    all_slots = {
        "react": ["overview-slot", "limitation-slot", "method-hero-slot", "analysis-slot", "evidence-interpretation-slot", "implication-slot", "takeaway-slot"],
        "resnet": ["overview-slot", "problem-slot", "limitation-slot", "method-hero-slot", "analysis-slot", "evidence-interpretation-slot", "implication-slot", "takeaway-slot"],
        "llama": ["overview-slot", "method-slot", "result-hero-slot", "evidence-interpretation-slot", "comparison-slot", "limitation-slot", "implication-slot", "takeaway-slot"],
    }[paper]
    visuals = {item["section_ids"][0]: [] for item in narrative["visual_story"]}
    for item in narrative["visual_story"]:
        visuals.setdefault(item["section_ids"][0], []).append(item["source_id"])
    assignments = []
    for index, (section_value, slot_id) in enumerate(zip(content["sections"], slots)):
        blocks = section_value["content_blocks"]
        visual_ids = visuals.get(section_value["id"], [])
        roles = sorted({item["content_role"] for item in blocks})
        source_refs = {
            "source_ids": sorted({source for item in blocks for source in item["source_ids"]} | set(visual_ids)),
            "claim_ids": sorted({claim for item in blocks for claim in item["claim_ids"]}),
            "evidence_ids": sorted({evidence for item in blocks for evidence in item["evidence_ids"]}),
            "contribution_ids": sorted({contribution for item in blocks for contribution in item["contribution_ids"]}),
        }
        is_hero = slot_id in {"method-hero-slot", "result-hero-slot"}
        assignments.append({
            "slot_id": slot_id, "section_id": section_value["id"],
            "content_type": "figure_text" if visual_ids else "text",
            "content_block_ids": [item["block_id"] for item in blocks],
            "content_roles": roles, "visual_source_ids": visual_ids,
            "display_role": "hero" if is_hero else ("primary" if visual_ids else "text_only"),
            "priority": "hero" if is_hero else ("primary" if index in {0, 2} else "secondary"),
            "required": slot_id in {"overview-slot", "method-hero-slot", "result-hero-slot"},
            "rationale": "The Slot accepts the Section's content roles and preserves its complete grounded block and visual set.",
            "source_refs": source_refs,
        })
    return {"hero_slot_id": next(item["slot_id"] for item in assignments if item["display_role"] == "hero"), "assignments": assignments, "empty_slot_ids": sorted(set(all_slots) - set(slots))}


def fitted_response(content: dict[str, Any], assignment: dict[str, Any]) -> dict[str, Any]:
    slot_by_section = {item["section_id"]: item["slot_id"] for item in assignment["assignments"]}
    sections = []
    for section_value in content["sections"]:
        blocks = []
        for original in section_value["content_blocks"]:
            blocks.append({
                **original,
                "lineage": {"original_content_block_ids": [original["block_id"]], "compressed": False, "compression_summary": "", "removed_low_priority_content": []},
            })
        sections.append({"id": section_value["id"], "slot_id": slot_by_section[section_value["id"]], "title": section_value["title"], "title_source_ids": section_value["title_source_ids"], "content_blocks": blocks, "omitted_content_block_ids": [], "budget_status": {"status": "within_range", "reason": None}})
    return {"fitting_round": 1, "sections": sections}


def main() -> int:
    for paper, factory in RESPONSES.items():
        narrative, content = factory()
        target = ROOT / paper / "agent_responses"
        write_json_atomic(target / "poster_narrative.flow.response.json", narrative)
        write_json_atomic(target / "poster_content.flow.response.json", content)
        write_json_atomic(target / "poster_spec.flow.response.json", spec_response(paper, content))
        write_json_atomic(target / "template_selection.flow.response.json", selection_response(paper))
        assignment = assignment_response(paper, narrative, content)
        write_json_atomic(target / "slot_assignment.flow.response.json", assignment)
        built_content_path = (
            ROOT.parent
            / "full-pipeline"
            / paper
            / "output"
            / "poster_content.flow.json"
        )
        fitted_source = load_json_object(built_content_path) if built_content_path.is_file() else content
        write_json_atomic(target / "fitted_poster_content.flow.response.json", fitted_response(fitted_source, assignment))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
