"""Grounded ReAct authored responses for the Phase 7A hierarchical fixture.

This module contains paper-specific authored data only.  It does not alter the
generic hierarchy builder, layout engine, compiler, renderer, or validator.
"""

from __future__ import annotations

from typing import Any


def _refs(source_ids: list[str], *, claims: list[str] | None = None, evidence: list[str] | None = None, contributions: list[str] | None = None) -> dict[str, Any]:
    return {"source_ids": source_ids, "claim_ids": claims or [], "evidence_ids": evidence or [], "contribution_ids": contributions or []}


def _visual_requirement(selected: list[str], *, need: str, scientific: list[str], communication: list[str]) -> dict[str, Any]:
    return {"requirement": "required" if selected else "none", "communication_need": need, "allowed_scientific_roles": scientific, "allowed_communication_roles": communication, "preferred_source_ids": selected, "selected_source_ids": selected, "max_visuals": len(selected), "no_visual_reason": None if selected else "No selected visual is semantically necessary for this subsection."}


def _intent(number: int, primitive_type: str, role: str, purpose: str, refs: dict[str, Any]) -> dict[str, Any]:
    return {"intent_id": f"primitive-intent-{number:03d}", "primitive_type": primitive_type, "semantic_role": role, "required": True, "purpose": purpose, "grounding_mode": "claim_evidence_synthesis" if refs["evidence_ids"] else "claim_synthesis", **refs}


def narrative_response() -> dict[str, Any]:
    background = _refs(["sec-0001-p0001", "sec-0002-p0006"], claims=["clm-0001"])
    method = _refs(["sec-0002-p0007", "fig-0001"], claims=["clm-0001"], evidence=["evd-0003"], contributions=["con-0001"])
    results = _refs(["sec-0002-p0008", "sec-0007-p0013", "tbl-0001"], claims=["clm-0002"], evidence=["evd-0001", "evd-0002"], contributions=["con-0002"])
    discussion = _refs(["sec-0010-p0001", "tbl-0002"], claims=["clm-0003"], evidence=["evd-0003"], contributions=["con-0002"])
    sections = [
        {"section_id": "poster-sec-001", "macro_type": "background", "merged_types": [], "title_intent": "Background", "purpose": "Frame the complementary failures of reasoning-only and action-only agents.", "hierarchy_level": 1, "reading_order": 1, "importance": "essential", "narrative_beat_ids": ["problem", "gap"], **background, "subsection_ids": ["poster-subsec-001", "poster-subsec-002", "poster-subsec-003"], "visual_requirement": _visual_requirement([], need="Establish the problem with compact structured copy.", scientific=[], communication=[])},
        {"section_id": "poster-sec-002", "macro_type": "method", "merged_types": [], "title_intent": "Method", "purpose": "Explain the interleaved Thought–Act–Observation loop through the selected trajectory.", "hierarchy_level": 1, "reading_order": 2, "importance": "essential", "narrative_beat_ids": ["insight", "solution"], **method, "subsection_ids": ["poster-subsec-004", "poster-subsec-005", "poster-subsec-006", "poster-subsec-007"], "visual_requirement": _visual_requirement(["fig-0001"], need="Make the ReAct trajectory the central method visual.", scientific=["key_insight"], communication=["illustrate_example"])},
        {"section_id": "poster-sec-003", "macro_type": "experiments", "merged_types": ["results"], "title_intent": "Experiments & Results", "purpose": "Present benchmark comparisons and state only what the evaluated evidence supports.", "hierarchy_level": 1, "reading_order": 3, "importance": "essential", "narrative_beat_ids": ["evidence"], **results, "subsection_ids": ["poster-subsec-008", "poster-subsec-009", "poster-subsec-010"], "visual_requirement": _visual_requirement(["tbl-0001"], need="Show the selected HotpotQA and FEVER benchmark table.", scientific=["evidence"], communication=["show_evidence"])},
        {"section_id": "poster-sec-004", "macro_type": "discussion", "merged_types": [], "title_intent": "Discussion", "purpose": "Keep failure modes, correction potential, scope, and takeaway together without overstating generality.", "hierarchy_level": 1, "reading_order": 4, "importance": "high", "narrative_beat_ids": ["impact"], **discussion, "subsection_ids": ["poster-subsec-011", "poster-subsec-012", "poster-subsec-013", "poster-subsec-014"], "visual_requirement": _visual_requirement(["tbl-0002"], need="Preserve the paper's human-coded failure-mode evidence.", scientific=["evidence"], communication=["show_evidence"])},
    ]
    subsection_specs = [
        (1, 1, "paper_overview", "At a Glance", "Orient readers with separately grounded challenge, core idea, and evidence bullets.", ["problem", "insight", "evidence"], "bullet_list", background),
        (2, 1, "problem", "Why Existing Approaches Fail", "Contrast complementary reasoning-only and action-only failure modes.", ["problem"], "comparison", background),
        (3, 1, "gap", "Core Challenge", "State the missing closed loop between deliberation and environmental feedback.", ["gap"], "bullet_list", background),
        (4, 2, "procedure", "Reason–Act–Observe", "Represent the interaction loop as ordered steps.", ["solution"], "numbered_steps", method),
        (5, 2, "method_component", "Interaction Loop", "Explain how context and environment state evolve across a trajectory.", ["solution"], "bullet_list", method),
        (6, 2, "why_it_works", "Why Interleaving Helps", "Explain the grounded division of labor between thoughts, actions, and observations.", ["insight"], "bullet_list", method),
        (7, 2, "core_contribution", "ReAct Trajectory", "Tie the method to the selected cross-domain trajectory example.", ["insight", "solution"], "example_box", method),
        (8, 3, "benchmark", "Knowledge Tasks", "Show the selected HotpotQA and FEVER prompting comparison.", ["evidence"], "figure", results),
        (9, 3, "result", "Baseline Comparison", "Compare evaluated reasoning-only, action-only, and hybrid prompting outcomes.", ["evidence"], "comparison", results),
        (10, 3, "evidence_interpretation", "What Evidence Shows", "Bound the result claim to the evaluated tasks and sample budgets.", ["evidence"], "evidence_interpretation", results),
        (11, 4, "analysis", "Failure Modes", "Show the selected human-coded reasoning, search, hallucination, and label-error categories.", ["impact"], "figure", discussion),
        (12, 4, "practical_implication", "Human Correction", "Explain why an inspectable trajectory creates a correction interface.", ["impact"], "bullet_list", discussion),
        (13, 4, "limitation", "Scope & Limitations", "Preserve the retained reasoning and retrieval failures and evaluated scope.", ["evidence", "impact"], "limitation_callout", discussion),
        (14, 4, "takeaway", "Takeaway", "Close with the grounded capability and inspectability claim.", ["impact"], "takeaway", discussion),
    ]
    visual_by_sub = {7: (["fig-0001"], ["key_insight"], ["illustrate_example"]), 8: (["tbl-0001"], ["evidence"], ["show_evidence"]), 11: (["tbl-0002"], ["evidence"], ["show_evidence"])}
    subsections = []
    for number, parent, role, title, purpose, beats, kind, refs in subsection_specs:
        selected, scientific, communication = visual_by_sub.get(number, ([], [], []))
        subsections.append({"subsection_id": f"poster-subsec-{number:03d}", "parent_section_id": f"poster-sec-{parent:03d}", "semantic_role": role, "title_intent": title, "purpose": purpose, "hierarchy_level": 2, "emphasis": "essential" if number <= 11 else "high", "narrative_beat_ids": beats, **refs, "primitive_intents": [_intent(number, kind, role, purpose, refs)], "visual_requirements": _visual_requirement(selected, need=purpose, scientific=scientific, communication=communication)})
    mappings = [
        ("problem", 2, [1], [1, 2], [], background),
        ("gap", 3, [2], [3], [], background),
        ("insight", 6, [7], [6, 7], ["fig-0001"], method),
        ("solution", 4, [5, 7], [4, 5, 7], ["fig-0001"], method),
        ("evidence", 8, [9, 10, 13], [8, 9, 10, 13], ["tbl-0001", "tbl-0002"], results),
        ("impact", 12, [11, 14], [11, 12, 14], ["tbl-0002"], discussion),
    ]
    narrative_mappings = [{"beat_role": beat, "primary_subsection_id": f"poster-subsec-{primary:03d}", "supporting_subsection_ids": [f"poster-subsec-{value:03d}" for value in supporting], "primitive_intent_ids": [f"primitive-intent-{value:03d}" for value in intents], "visual_source_ids": visuals, **refs} for beat, primary, supporting, intents, visuals, refs in mappings]
    visual_data = [
        ("fig-0001", 2, 7, "key_insight", "illustrate_example", "Illustrate interleaved Thought, Act, and Observation trajectories across knowledge and interactive tasks.", 7),
        ("tbl-0001", 3, 8, "evidence", "show_evidence", "Show the selected HotpotQA and FEVER prompting comparison.", 12),
        ("tbl-0002", 4, 11, "evidence", "show_evidence", "Show the human-coded success and failure categories without reconstructing table cells.", 13),
    ]
    assignments = []
    for source_id, section, subsection, scientific, communication, reason, element_index in visual_data:
        refs = next(spec[-1] for spec in subsection_specs if spec[0] == subsection)
        assignments.append({"source_id": source_id, "section_id": f"poster-sec-{section:03d}", "subsection_id": f"poster-subsec-{subsection:03d}", "scientific_role": scientific, "communication_role": communication, "content_intent": next(spec[4] for spec in subsection_specs if spec[0] == subsection), "reason": reason, "primary": True, **refs, "semantic_field_lineage": [f"semantic_representation#/content_elements/{element_index}"]})
    return {"story_archetype": "problem_solution", "main_message": "ReAct interleaves reasoning, actions, and observations so language-model agents can plan, gather feedback, and revise a visible trajectory; evaluated results show gains while retaining identifiable reasoning and search failures.", "selected_visual_source_ids": ["fig-0001", "tbl-0001", "tbl-0002"], "macro_sections": sections, "subsections": subsections, "narrative_mappings": narrative_mappings, "visual_assignments": assignments}


def _ground(source_ids: list[str], lineage: list[str], *, claims: list[str] | None = None, evidence: list[str] | None = None, contributions: list[str] | None = None) -> dict[str, Any]:
    return {**_refs(source_ids, claims=claims, evidence=evidence, contributions=contributions), "semantic_field_lineage": lineage}


def _primitive(number: int, kind: str, role: str, payload: dict[str, Any], grounding: dict[str, Any], *, mode: str = "primary", intent: int | None = None, emphasis: str = "high") -> dict[str, Any]:
    return {"primitive_id": f"primitive-{number:04d}", "primitive_type": kind, "semantic_role": role, "presentation_type": kind, "emphasis": emphasis, "intent_ids": [f"primitive-intent-{intent or number:03d}"], "coverage_mode": mode, "grounding": grounding, "payload": payload}


def content_response() -> dict[str, Any]:
    g_problem = _ground(["sec-0002-p0006"], ["semantic_representation#/paper_story/problem/items/0"], claims=["clm-0001"])
    g_gap = _ground(["sec-0001-p0001", "sec-0002-p0006"], ["semantic_representation#/paper_story/research_gap/items/0"], claims=["clm-0001"])
    g_insight = _ground(["sec-0002-p0007", "fig-0001"], ["semantic_representation#/paper_story/key_insight/items/0", "semantic_representation#/content_elements/7"], claims=["clm-0001"], evidence=["evd-0003"], contributions=["con-0001"])
    g_solution = _ground(["sec-0002-p0007", "fig-0001"], ["semantic_representation#/paper_story/solution/items/0", "semantic_representation#/content_elements/7"], claims=["clm-0001"], contributions=["con-0001"])
    g_bench = _ground(["sec-0002-p0008", "tbl-0001"], ["semantic_representation#/paper_story/evidence/items/0", "semantic_representation#/content_elements/12", "semantic_representation#/evidence_map/evidence/0"], claims=["clm-0002"], evidence=["evd-0001"], contributions=["con-0002"])
    g_failure = _ground(["sec-0010-p0001", "tbl-0002"], ["semantic_representation#/paper_story/impact/items/0", "semantic_representation#/content_elements/13", "semantic_representation#/evidence_map/evidence/2"], claims=["clm-0003"], evidence=["evd-0003"], contributions=["con-0002"])
    g_impact = _ground(["sec-0010-p0001"], ["semantic_representation#/paper_story/impact/items/0"], claims=["clm-0003"])

    def atom(text: str, grounding: dict[str, Any], item_id: str, label: str | None = None) -> dict[str, Any]:
        return {"item_id": item_id, "label": label, "text": text, "grounding": grounding}

    structures = [
        (1, "background", [], "Background", [
            (1, "paper_overview", "At a Glance", [
                _primitive(1, "bullet_list", "paper_overview", {"items": [
                    atom("Challenge: isolated reasoning can hallucinate, while action-only agents lack high-level planning and recovery.", g_problem, "bullet-item-0001", "Challenge"),
                    atom("Core Idea: interleave thoughts, actions, and observations within one evolving task trajectory.", g_solution, "bullet-item-0002", "Core Idea"),
                    atom("Evidence: evaluated benchmarks and failure analyses show gains alongside identifiable reasoning and search errors.", g_failure, "bullet-item-0003", "Evidence"),
                ]}, _ground(["sec-0002-p0006", "sec-0002-p0007", "sec-0010-p0001", "tbl-0002"], ["semantic_representation#/paper_story/problem/items/0", "semantic_representation#/paper_story/solution/items/0", "semantic_representation#/paper_story/impact/items/0", "semantic_representation#/content_elements/13"], claims=["clm-0001", "clm-0003"], evidence=["evd-0003"], contributions=["con-0001", "con-0002"]), intent=1, emphasis="essential"),
            ]),
            (2, "problem", "Why Existing Approaches Fail", [
                _primitive(2, "comparison", "problem", {"basis": "Isolated reasoning versus isolated action", "items": [
                    {"item_id": "comparison-item-0001", "label": "Reason Only", "statement": "Ungrounded reasoning traces can hallucinate facts and propagate errors across later steps.", "grounding": g_problem},
                    {"item_id": "comparison-item-0002", "label": "Act Only", "statement": "Action-only trajectories lack abstract planning, working memory, and recovery from unexpected outcomes.", "grounding": g_problem},
                ]}, g_problem, intent=2, emphasis="essential"),
            ]),
            (3, "gap", "Core Challenge", [
                _primitive(3, "bullet_list", "gap", {"items": [
                    atom("Prior work largely studies reasoning traces and action generation as separate capabilities.", g_gap, "bullet-item-0004"),
                    atom("The missing link is a closed loop where feedback can update subsequent reasoning.", g_gap, "bullet-item-0005"),
                ]}, g_gap, intent=3),
            ]),
        ]),
        (2, "method", [], "Method", [
            (4, "procedure", "Reason–Act–Observe", [
                _primitive(4, "numbered_steps", "procedure", {"steps": [
                    {"step_id": "step-0001", "order": 1, "title": "Reason", "description": "Generate a thought that tracks goals, plans the next move, or handles an exception.", "grounding": g_solution},
                    {"step_id": "step-0002", "order": 2, "title": "Act", "description": "Issue a task-specific action that queries a source or changes the environment.", "grounding": g_solution},
                    {"step_id": "step-0003", "order": 3, "title": "Observe", "description": "Append external feedback to context before generating the next thought or action.", "grounding": g_insight},
                ]}, g_solution, intent=4, emphasis="essential"),
            ]),
            (5, "method_component", "Interaction Loop", [
                _primitive(5, "bullet_list", "method_component", {"items": [
                    atom("Thoughts update the language context without directly changing the external environment.", g_insight, "bullet-item-0006"),
                    atom("Actions gather information or alter state; observations return the resulting feedback.", g_solution, "bullet-item-0007"),
                ]}, g_solution, intent=5),
            ]),
            (6, "why_it_works", "Why Interleaving Helps", [
                _primitive(6, "bullet_list", "why_it_works", {"items": [
                    atom("Reasoning guides which external action should be taken and what evidence is needed.", g_insight, "bullet-item-0008"),
                    atom("Observations ground later reasoning and allow the trajectory to revise its plan.", g_insight, "bullet-item-0009"),
                ]}, g_insight, intent=6),
            ]),
            (7, "core_contribution", "ReAct Trajectory", [
                _primitive(7, "example_box", "core_contribution", {"title": "Two Domains, One Loop", "setup": {"text": "The figure contrasts standard, reasoning-only, action-only, and ReAct prompting on HotpotQA and ALFWorld.", "grounding": g_insight}, "observation": {"text": "ReAct alternates thoughts with environment actions and uses each observation to continue the visible trajectory.", "grounding": g_solution}}, g_insight, intent=7, emphasis="essential"),
                _primitive(15, "figure", "core_contribution", {"source_id": "fig-0001", "scientific_role": "key_insight", "communication_role": "illustrate_example"}, g_insight, mode="visual_support", intent=7),
                _primitive(16, "figure_caption", "caption", {"visual_source_id": "fig-0001", "text": "Generated task-solving trajectories for HotpotQA and ALFWorld under four prompting strategies."}, g_insight, mode="caption_support", intent=7),
                _primitive(17, "figure_annotation", "annotation", {"visual_source_id": "fig-0001", "annotations": [{"target_label": "ReAct panels", "text": "Thoughts plan or revise; actions query or manipulate; observations ground the next step.", "grounding": g_insight}]}, g_insight, mode="annotation_support", intent=7),
            ]),
        ]),
        (3, "experiments", ["results"], "Experiments & Results", [
            (8, "benchmark", "Knowledge Tasks", [
                _primitive(8, "figure", "benchmark", {"source_id": "tbl-0001", "scientific_role": "evidence", "communication_role": "show_evidence"}, g_bench, intent=8, emphasis="essential"),
                _primitive(18, "figure_caption", "caption", {"visual_source_id": "tbl-0001", "text": "PaLM-540B prompting results on HotpotQA exact match and FEVER accuracy."}, g_bench, mode="caption_support", intent=8),
            ]),
            (9, "result", "Baseline Comparison", [
                _primitive(9, "comparison", "result", {"basis": "Reported prompting comparisons on evaluated knowledge tasks", "items": [
                    {"item_id": "comparison-item-0003", "label": "Single Mode", "statement": "Reasoning-only and action-only baselines expose complementary weaknesses across the reported comparisons.", "grounding": g_bench},
                    {"item_id": "comparison-item-0004", "label": "Hybrid", "statement": "ReAct hybrids improve over the compared single-mode baselines on the evaluated tasks and budgets.", "grounding": g_bench},
                ]}, g_bench, intent=9),
            ]),
            (10, "evidence_interpretation", "What Evidence Shows", [
                _primitive(10, "evidence_interpretation", "evidence_interpretation", {"statement": "The reported comparisons support interleaving reasoning with action across the evaluated knowledge and interactive tasks; they do not establish universal superiority.", "support_level": "supports", "conditions": ["HotpotQA, FEVER, ALFWorld, and WebShop evaluations", "Reported prompting and sample-budget settings"]}, _ground(["sec-0002-p0008", "sec-0007-p0013", "tbl-0001"], ["semantic_representation#/paper_story/evidence/items/0", "semantic_representation#/evidence_map/claims/1", "semantic_representation#/content_elements/12"], claims=["clm-0002"], evidence=["evd-0001", "evd-0002"], contributions=["con-0002"]), intent=10),
            ]),
        ]),
        (4, "discussion", [], "Discussion", [
            (11, "analysis", "Failure Modes", [
                _primitive(11, "figure", "analysis", {"source_id": "tbl-0002", "scientific_role": "evidence", "communication_role": "show_evidence"}, g_failure, intent=11, emphasis="essential"),
                _primitive(19, "figure_caption", "caption", {"visual_source_id": "tbl-0002", "text": "Human-coded success and failure categories for ReAct and CoT on HotpotQA."}, g_failure, mode="caption_support", intent=11),
                _primitive(20, "figure_annotation", "annotation", {"visual_source_id": "tbl-0002", "annotations": [{"target_label": "Failure rows", "text": "ReAct retains reasoning and search-result errors even when hallucination behavior differs from CoT.", "grounding": g_failure}]}, g_failure, mode="annotation_support", intent=11),
            ]),
            (12, "practical_implication", "Human Correction", [
                _primitive(12, "bullet_list", "practical_implication", {"items": [
                    atom("Visible thoughts, actions, and observations expose where an agent trajectory went wrong.", g_impact, "bullet-item-0010"),
                    atom("That inspectable sequence provides a path for human correction and grounded tool use.", g_impact, "bullet-item-0011"),
                ]}, g_impact, intent=12),
            ]),
            (13, "limitation", "Scope & Limitations", [
                _primitive(13, "limitation_callout", "limitation", {"statement": "ReAct retains identifiable reasoning and retrieval failures; interleaving does not eliminate agent error.", "scope": "Claims are limited to the paper's evaluated tasks, prompting setups, and sample budgets."}, g_failure, intent=13),
            ]),
            (14, "takeaway", "Takeaway", [
                _primitive(14, "takeaway", "takeaway", {"text": "ReAct makes reasoning part of an environment-grounded trajectory, improving evaluated agent performance while keeping failures inspectable."}, _ground(["sec-0002-p0007", "sec-0010-p0001", "tbl-0002"], ["semantic_representation#/paper_story/key_insight/items/0", "semantic_representation#/paper_story/impact/items/0", "semantic_representation#/content_elements/13"], claims=["clm-0001", "clm-0003"], evidence=["evd-0003"], contributions=["con-0001"]), intent=14, emphasis="essential"),
            ]),
        ]),
    ]
    narrative = narrative_response()
    narrative_subs = {item["subsection_id"]: item for item in narrative["subsections"]}
    sections: list[dict[str, Any]] = []
    for section_number, macro_type, merged, title, subsection_data in structures:
        narrative_section = narrative["macro_sections"][section_number - 1]
        subsections = []
        for sub_number, role, sub_title, primitives in subsection_data:
            source = narrative_subs[f"poster-subsec-{sub_number:03d}"]
            subsections.append({"subsection_id": f"poster-subsec-{sub_number:03d}", "parent_section_id": f"poster-sec-{section_number:03d}", "semantic_role": role, "display_title": sub_title, "purpose": source["purpose"], "hierarchy_level": 2, "emphasis": source["emphasis"], "source_ids": source["source_ids"], "claim_ids": source["claim_ids"], "evidence_ids": source["evidence_ids"], "contribution_ids": source["contribution_ids"], "visual_requirements": source["visual_requirements"], "primitives": primitives})
        sections.append({"section_id": f"poster-sec-{section_number:03d}", "macro_type": macro_type, "merged_types": merged, "display_title": title, "hierarchy_level": 1, "reading_order": section_number, "purpose": narrative_section["purpose"], "source_ids": narrative_section["source_ids"], "claim_ids": narrative_section["claim_ids"], "evidence_ids": narrative_section["evidence_ids"], "contribution_ids": narrative_section["contribution_ids"], "subsections": subsections})
    return {"language": "en", "macro_sections": sections, "omissions": [
        {"primitive_type": "equation_callout", "reason": "The semantic representation contains no independently addressable equation payload.", "source_ids": []},
        {"primitive_type": "key_number", "reason": "No isolated key-number callout is required; the selected source tables preserve the reported values and context.", "source_ids": ["tbl-0001", "tbl-0002"]},
        {"primitive_type": "compact_table", "reason": "The selected table cells concatenate multiple values, so the original table images are retained without reconstructing cells.", "source_ids": ["tbl-0001", "tbl-0002"]},
    ]}


__all__ = ["content_response", "narrative_response"]
