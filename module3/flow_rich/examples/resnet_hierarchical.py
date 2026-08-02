"""Grounded ResNet authored responses for the Phase 1 hierarchical fixture.

This is deliberately paper-specific test data.  The builders and validators do
not assume this hierarchy for other papers.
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
    background = _refs(["sec-0001-p0001", "sec-0002-p0020", "fig-0001"], claims=["clm-0001"], evidence=["evd-0001"])
    method = _refs(["sec-0002-p0030", "fig-0002"], claims=["clm-0001"], evidence=["evd-0001"], contributions=["con-0001"])
    results = _refs(["sec-0002-p0032", "fig-0004", "tbl-0003", "sec-0001-p0002"], claims=["clm-0001", "clm-0002", "clm-0003"], evidence=["evd-0001", "evd-0002", "evd-0003"], contributions=["con-0002"])
    discussion = _refs(["sec-0002-p0032", "sec-0001-p0002"], claims=["clm-0002", "clm-0003"], evidence=["evd-0002", "evd-0003"])
    sections = [
        {"section_id": "poster-sec-001", "macro_type": "background", "merged_types": [], "title_intent": "Background", "purpose": "Frame the optimization barrier that motivates residual learning.", "hierarchy_level": 1, "reading_order": 1, "importance": "essential", "narrative_beat_ids": ["problem", "gap"], **background, "subsection_ids": ["poster-subsec-001", "poster-subsec-002"], "visual_requirement": _visual_requirement(["fig-0001"], need="Show that degradation appears in training error, not only test error.", scientific=["problem"], communication=["explain_problem"])},
        {"section_id": "poster-sec-002", "macro_type": "method", "merged_types": [], "title_intent": "Method", "purpose": "Explain the residual parameterization and identity shortcut design.", "hierarchy_level": 1, "reading_order": 2, "importance": "essential", "narrative_beat_ids": ["insight", "solution"], **method, "subsection_ids": ["poster-subsec-003", "poster-subsec-004", "poster-subsec-005", "poster-subsec-006"], "visual_requirement": _visual_requirement(["fig-0002"], need="Explain the residual block topology.", scientific=["key_insight"], communication=["explain_method"])},
        {"section_id": "poster-sec-003", "macro_type": "experiments", "merged_types": ["results"], "title_intent": "Experiments & Results", "purpose": "Connect controlled optimization evidence to benchmarks and transfer.", "hierarchy_level": 1, "reading_order": 3, "importance": "essential", "narrative_beat_ids": ["evidence", "impact"], **results, "subsection_ids": ["poster-subsec-007", "poster-subsec-008", "poster-subsec-009", "poster-subsec-010"], "visual_requirement": _visual_requirement(["fig-0004", "tbl-0003"], need="Show matched optimization curves and the selected ImageNet benchmark.", scientific=["evidence"], communication=["compare_baseline", "show_evidence"])},
        {"section_id": "poster-sec-004", "macro_type": "discussion", "merged_types": [], "title_intent": "Discussion", "purpose": "State the supported scope and the paper-level takeaway without inventing a conclusion.", "hierarchy_level": 1, "reading_order": 4, "importance": "high", "narrative_beat_ids": ["impact"], **discussion, "subsection_ids": ["poster-subsec-011", "poster-subsec-012"], "visual_requirement": _visual_requirement([], need="Interpret existing evidence without adding a decorative visual.", scientific=[], communication=[])},
    ]
    subsection_specs = [
        (1, 1, "paper_overview", "At a Glance", "Summarize challenge, core idea, and evidence as independently grounded bullets.", ["problem", "insight", "evidence"], "bullet_list", background),
        (2, 1, "problem", "The Degradation Problem", "Distinguish optimization degradation from overfitting.", ["problem", "gap"], "short_lede", background),
        (3, 2, "core_contribution", "Residual Formulation", "Introduce residual learning using only the grounded semantic formulation.", ["insight", "solution"], "short_lede", method),
        (4, 2, "why_it_works", "Why It Works", "Explain why the parameterization eases optimization without turning a hypothesis into fact.", ["insight"], "bullet_list", method),
        (5, 2, "design_rationale", "Shortcut Design", "Present the grounded shortcut construction as ordered design steps.", ["solution"], "numbered_steps", method),
        (6, 2, "method_component", "Residual Block", "Tie the method copy to the selected residual-block figure.", ["solution"], "short_lede", method),
        (7, 3, "result", "Optimization", "Compare matched plain and residual optimization behavior.", ["evidence"], "comparison", _refs(["fig-0004", "sec-0002-p0032"], claims=["clm-0001", "clm-0002"], evidence=["evd-0001"], contributions=["con-0002"])),
        (8, 3, "benchmark", "ImageNet Benchmarks", "Present the selected benchmark table as a visual without reconstructing cells.", ["evidence"], "short_lede", _refs(["tbl-0003", "sec-0002-p0032"], claims=["clm-0002"], evidence=["evd-0002"])),
        (9, 3, "evidence_interpretation", "Result Interpretation", "State what the matched comparisons support and under which conditions.", ["evidence"], "evidence_interpretation", _refs(["fig-0004", "tbl-0003", "sec-0002-p0032"], claims=["clm-0001", "clm-0002"], evidence=["evd-0001", "evd-0002"])),
        (10, 3, "practical_implication", "Transferability", "Summarize the downstream transfer evidence.", ["impact"], "bullet_list", _refs(["sec-0001-p0002"], claims=["clm-0003"], evidence=["evd-0003"])),
        (11, 4, "analysis", "Scope & Limitation", "Bound interpretation to evaluated tasks without fabricating an unsupported limitation.", ["evidence", "impact"], "evidence_interpretation", discussion),
        (12, 4, "takeaway", "Takeaway", "Close with the grounded impact of residual learning.", ["impact"], "takeaway", discussion),
    ]
    visual_by_sub = {2: (['fig-0001'], ['problem'], ['explain_problem']), 6: (['fig-0002'], ['key_insight'], ['explain_method']), 7: (['fig-0004'], ['evidence'], ['compare_baseline']), 8: (['tbl-0003'], ['evidence'], ['show_evidence'])}
    subsections = []
    for number, parent, role, title, purpose, beats, kind, refs in subsection_specs:
        selected, scientific, communication = visual_by_sub.get(number, ([], [], []))
        subsections.append({"subsection_id": f"poster-subsec-{number:03d}", "parent_section_id": f"poster-sec-{parent:03d}", "semantic_role": role, "title_intent": title, "purpose": purpose, "hierarchy_level": 2, "emphasis": "essential" if number <= 9 else "high", "narrative_beat_ids": beats, **refs, "primitive_intents": [_intent(number, kind, role, purpose, refs)], "visual_requirements": _visual_requirement(selected, need=purpose, scientific=scientific, communication=communication)})
    mappings = [
        ("problem", 2, [1], [2, 1], ["fig-0001"], background),
        ("gap", 2, [1], [2], ["fig-0001"], background),
        ("insight", 3, [4], [3, 4], ["fig-0002"], method),
        ("solution", 5, [3, 6], [5, 3, 6], ["fig-0002"], method),
        ("evidence", 7, [8, 9, 11], [7, 8, 9, 11], ["fig-0004", "tbl-0003"], results),
        ("impact", 10, [12], [10, 12], [], discussion),
    ]
    narrative_mappings = [{"beat_role": beat, "primary_subsection_id": f"poster-subsec-{primary:03d}", "supporting_subsection_ids": [f"poster-subsec-{v:03d}" for v in supporting], "primitive_intent_ids": [f"primitive-intent-{v:03d}" for v in intents], "visual_source_ids": visuals, **refs} for beat, primary, supporting, intents, visuals, refs in mappings]
    visual_data = [
        ("fig-0001", 1, 2, "problem", "explain_problem", "Show the deeper plain network's higher training error.", 6),
        ("fig-0002", 2, 6, "key_insight", "explain_method", "Explain the residual block and identity shortcut.", 7),
        ("fig-0004", 3, 7, "evidence", "compare_baseline", "Compare matched plain and residual optimization curves.", 9),
        ("tbl-0003", 3, 8, "evidence", "show_evidence", "Show the selected ImageNet validation benchmark.", 15),
    ]
    assignments = []
    for source_id, section, subsection, scientific, communication, reason, index in visual_data:
        refs = next(spec[-1] for spec in subsection_specs if spec[0] == subsection)
        assignments.append({"source_id": source_id, "section_id": f"poster-sec-{section:03d}", "subsection_id": f"poster-subsec-{subsection:03d}", "scientific_role": scientific, "communication_role": communication, "content_intent": next(spec[4] for spec in subsection_specs if spec[0] == subsection), "reason": reason, "primary": True, **refs, "semantic_field_lineage": [f"semantic_representation#/content_elements/{index}"]})
    return {"story_archetype": "problem_solution", "main_message": "Residual parameterization with identity shortcuts makes substantially deeper networks easier to optimize, and controlled results connect that optimization benefit to recognition accuracy and transfer.", "selected_visual_source_ids": ["fig-0001", "fig-0002", "fig-0004", "tbl-0003"], "macro_sections": sections, "subsections": subsections, "narrative_mappings": narrative_mappings, "visual_assignments": assignments}


def _ground(source_ids: list[str], lineage: list[str], *, claims: list[str] | None = None, evidence: list[str] | None = None, contributions: list[str] | None = None) -> dict[str, Any]:
    return {**_refs(source_ids, claims=claims, evidence=evidence, contributions=contributions), "semantic_field_lineage": lineage}


def _primitive(number: int, kind: str, role: str, payload: dict[str, Any], grounding: dict[str, Any], *, mode: str = "primary", intent: int | None = None, emphasis: str = "high") -> dict[str, Any]:
    return {"primitive_id": f"primitive-{number:04d}", "primitive_type": kind, "semantic_role": role, "presentation_type": kind, "emphasis": emphasis, "intent_ids": [f"primitive-intent-{intent or number:03d}"], "coverage_mode": mode, "grounding": grounding, "payload": payload}


def content_response() -> dict[str, Any]:
    g_problem = _ground(["sec-0002-p0020", "fig-0001"], ["semantic_representation#/paper_story/problem/items/0", "semantic_representation#/content_elements/6"], claims=["clm-0001"], evidence=["evd-0001"])
    g_gap = _ground(["sec-0002-p0020", "sec-0002-p0030"], ["semantic_representation#/paper_story/research_gap/items/0"], claims=["clm-0001"])
    g_method = _ground(["sec-0002-p0030", "fig-0002"], ["semantic_representation#/paper_story/key_insight/items/0", "semantic_representation#/content_elements/7"], claims=["clm-0001"], evidence=["evd-0001"], contributions=["con-0001"])
    g_solution = _ground(["sec-0002-p0030", "fig-0002"], ["semantic_representation#/paper_story/solution/items/0", "semantic_representation#/content_elements/7"], claims=["clm-0001"], contributions=["con-0001"])
    g_opt = _ground(["fig-0004", "sec-0002-p0032"], ["semantic_representation#/content_elements/9", "semantic_representation#/evidence_map/evidence/0"], claims=["clm-0001", "clm-0002"], evidence=["evd-0001"], contributions=["con-0002"])
    g_bench = _ground(["tbl-0003", "sec-0002-p0032"], ["semantic_representation#/content_elements/15", "semantic_representation#/evidence_map/evidence/1"], claims=["clm-0002"], evidence=["evd-0002"])
    g_transfer = _ground(["sec-0001-p0002"], ["semantic_representation#/paper_story/impact/items/0", "semantic_representation#/evidence_map/evidence/2"], claims=["clm-0003"], evidence=["evd-0003"])
    def atom(text: str, grounding: dict[str, Any], item_id: str, label: str | None = None) -> dict[str, Any]:
        return {"item_id": item_id, "label": label, "text": text, "grounding": grounding}
    p = 1
    sections: list[dict[str, Any]] = []
    structures = [
        (1, "background", [], "Background", [(1, "paper_overview", "At a Glance", [
            _primitive(1, "bullet_list", "paper_overview", {"items": [
                atom("Challenge: deeper plain networks can suffer higher training error as depth increases.", g_problem, "bullet-item-0001", "Challenge"),
                atom("Core Idea: learn a residual around an identity shortcut, then add the input back.", g_method, "bullet-item-0002", "Core Idea"),
                atom("Evidence: matched comparisons connect residual parameterization to easier optimization and improved accuracy.", g_opt, "bullet-item-0003", "Evidence")
            ]}, _ground(["sec-0002-p0020", "sec-0002-p0030", "fig-0004"], ["semantic_representation#/paper_story/problem/items/0", "semantic_representation#/paper_story/key_insight/items/0", "semantic_representation#/content_elements/9"], claims=["clm-0001", "clm-0002"], evidence=["evd-0001"]), intent=1, emphasis="essential")]),
            (2, "problem", "The Degradation Problem", [
                _primitive(2, "short_lede", "problem", {"text": "Plain networks expose an optimization degradation problem: adding layers raises training error, so the effect is not explained by overfitting alone."}, g_problem, intent=2, emphasis="essential"),
                _primitive(13, "figure", "problem", {"source_id": "fig-0001", "scientific_role": "problem", "communication_role": "explain_problem"}, g_problem, mode="visual_support", intent=2),
                _primitive(14, "figure_caption", "caption", {"visual_source_id": "fig-0001", "text": "CIFAR-10 training and test error for 20-layer and 56-layer plain networks."}, g_problem, mode="caption_support", intent=2),
                _primitive(15, "figure_annotation", "annotation", {"visual_source_id": "fig-0001", "annotations": [{"target_label": "Training error", "text": "The 56-layer plain network finishes with higher training error than the 20-layer network.", "grounding": g_problem}]}, g_problem, mode="annotation_support", intent=2)
            ])]),
        (2, "method", [], "Method", [(3, "core_contribution", "Residual Formulation", [
            _primitive(3, "short_lede", "core_contribution", {"text": "Stacked layers learn a residual around the input; the shortcut restores the input before the final activation."}, g_method, intent=3, emphasis="essential"),
            _primitive(16, "example_box", "core_contribution", {"title": "Identity Case", "setup": {"text": "A near-identity target corresponds to a near-zero residual.", "grounding": g_method}, "observation": {"text": "The parameterization makes the identity-like solution easier to represent.", "grounding": g_gap}}, g_method, mode="summary", intent=3)
        ]), (4, "why_it_works", "Why It Works", [
            _primitive(4, "bullet_list", "why_it_works", {"items": [atom("A near-identity target becomes a near-zero residual for the stacked nonlinear layers.", g_method, "bullet-item-0004"), atom("Identity shortcuts add neither extra parameters nor substantial computational complexity to the block.", g_solution, "bullet-item-0005")]}, g_method, intent=4)
        ]), (5, "design_rationale", "Shortcut Design", [
            _primitive(5, "numbered_steps", "design_rationale", {"steps": [
                {"step_id": "step-0001", "order": 1, "title": "Learn the Residual", "description": "Route the input through stacked nonlinear layers to learn the residual mapping.", "grounding": g_method},
                {"step_id": "step-0002", "order": 2, "title": "Add the Shortcut", "description": "Carry the input through an identity shortcut and combine it by element-wise addition.", "grounding": g_solution}
            ]}, g_solution, intent=5)
        ]), (6, "method_component", "Residual Block", [
            _primitive(6, "short_lede", "method_component", {"text": "The residual block routes the same input through stacked weight layers and an identity shortcut, then combines both paths."}, g_solution, intent=6),
            _primitive(17, "figure", "method_component", {"source_id": "fig-0002", "scientific_role": "key_insight", "communication_role": "explain_method"}, g_method, mode="visual_support", intent=6),
            _primitive(18, "figure_caption", "caption", {"visual_source_id": "fig-0002", "text": "Residual learning building block with a stacked path and identity shortcut."}, g_method, mode="caption_support", intent=6),
            _primitive(19, "figure_annotation", "annotation", {"visual_source_id": "fig-0002", "annotations": [{"target_label": "Shortcut path", "text": "The identity path carries the input directly to element-wise addition.", "grounding": g_solution}]}, g_solution, mode="annotation_support", intent=6)
        ])]),
        (3, "experiments", ["results"], "Experiments & Results", [(7, "result", "Optimization", [
            _primitive(7, "comparison", "result", {"basis": "Matched plain versus residual architectures", "items": [
                {"item_id": "comparison-item-0001", "label": "Plain", "statement": "Increasing depth from 18 to 34 layers worsens the matched plain network.", "grounding": g_opt},
                {"item_id": "comparison-item-0002", "label": "Residual", "statement": "The 34-layer residual network optimizes better and improves over its 18-layer counterpart.", "grounding": g_opt}
            ]}, g_opt, intent=7, emphasis="essential"),
            _primitive(20, "figure", "result", {"source_id": "fig-0004", "scientific_role": "evidence", "communication_role": "compare_baseline"}, g_opt, mode="visual_support", intent=7),
            _primitive(21, "figure_caption", "caption", {"visual_source_id": "fig-0004", "text": "ImageNet training and validation curves for matched 18-layer and 34-layer plain networks and ResNets."}, g_opt, mode="caption_support", intent=7),
            _primitive(22, "figure_annotation", "annotation", {"visual_source_id": "fig-0004", "annotations": [{"target_label": "Right panel", "text": "Depth helps the residual counterpart under the matched training setup.", "grounding": g_opt}]}, g_opt, mode="annotation_support", intent=7)
        ]), (8, "benchmark", "ImageNet Benchmarks", [
            _primitive(8, "short_lede", "benchmark", {"text": "The selected ImageNet validation table reports error rates for prior systems and deeper residual variants."}, g_bench, intent=8),
            _primitive(23, "figure", "benchmark", {"source_id": "tbl-0003", "scientific_role": "evidence", "communication_role": "show_evidence"}, g_bench, mode="visual_support", intent=8),
            _primitive(24, "figure_caption", "caption", {"visual_source_id": "tbl-0003", "text": "ImageNet validation error rates from the paper's Table 3."}, g_bench, mode="caption_support", intent=8)
        ]), (9, "evidence_interpretation", "Result Interpretation", [
            _primitive(9, "evidence_interpretation", "evidence_interpretation", {"statement": "Together, the matched curves and reported benchmarks support easier optimization and accuracy gains from increased residual-network depth.", "support_level": "supports", "conditions": ["Matched plain-versus-residual comparisons", "Reported ImageNet validation settings"]}, _ground(["fig-0004", "tbl-0003"], ["semantic_representation#/evidence_map/evidence/0", "semantic_representation#/evidence_map/evidence/1"], claims=["clm-0001", "clm-0002"], evidence=["evd-0001", "evd-0002"]), intent=9)
        ]), (10, "practical_implication", "Transferability", [
            _primitive(10, "bullet_list", "practical_implication", {"items": [atom("Residual representations improve downstream object detection over the compared VGG-based systems.", g_transfer, "bullet-item-0006"), atom("The paper reports gains across detection, localization, segmentation, and classification tasks.", g_transfer, "bullet-item-0007")]}, g_transfer, intent=10)
        ])]),
        (4, "discussion", [], "Discussion", [(11, "analysis", "Scope & Limitation", [
            _primitive(11, "evidence_interpretation", "analysis", {"statement": "The selected evidence supports optimization and accuracy claims within the paper's reported CIFAR-10, ImageNet, and downstream comparisons.", "support_level": "qualifies", "conditions": ["Only reported experiments are summarized", "No unsupported general limitation is inferred"]}, _ground(["sec-0002-p0032", "sec-0001-p0002"], ["semantic_representation#/paper_story/evidence/items/0", "semantic_representation#/paper_story/impact/items/0"], claims=["clm-0002", "clm-0003"], evidence=["evd-0002", "evd-0003"]), intent=11)
        ]), (12, "takeaway", "Takeaway", [
            _primitive(12, "takeaway", "takeaway", {"text": "Residual learning turns depth into a practical advantage by pairing identity shortcuts with evidence of easier optimization, accuracy gains, and transfer."}, _ground(["sec-0002-p0030", "sec-0001-p0002"], ["semantic_representation#/paper_story/key_insight/items/0", "semantic_representation#/paper_story/impact/items/0"], claims=["clm-0001", "clm-0003"], evidence=["evd-0001", "evd-0003"], contributions=["con-0001"]), intent=12, emphasis="essential")
        ])])
    ]
    narrative = narrative_response()
    narrative_subs = {s["subsection_id"]: s for s in narrative["subsections"]}
    for section_number, macro_type, merged, title, subsection_data in structures:
        ns = narrative["macro_sections"][section_number - 1]
        subsections = []
        for sub_number, role, sub_title, primitives in subsection_data:
            source = narrative_subs[f"poster-subsec-{sub_number:03d}"]
            subsections.append({"subsection_id": f"poster-subsec-{sub_number:03d}", "parent_section_id": f"poster-sec-{section_number:03d}", "semantic_role": role, "display_title": sub_title, "purpose": source["purpose"], "hierarchy_level": 2, "emphasis": source["emphasis"], "source_ids": source["source_ids"], "claim_ids": source["claim_ids"], "evidence_ids": source["evidence_ids"], "contribution_ids": source["contribution_ids"], "visual_requirements": source["visual_requirements"], "primitives": primitives})
        sections.append({"section_id": f"poster-sec-{section_number:03d}", "macro_type": macro_type, "merged_types": merged, "display_title": title, "hierarchy_level": 1, "reading_order": section_number, "purpose": ns["purpose"], "source_ids": ns["source_ids"], "claim_ids": ns["claim_ids"], "evidence_ids": ns["evidence_ids"], "contribution_ids": ns["contribution_ids"], "subsections": subsections})
    return {"language": "en", "macro_sections": sections, "omissions": [
        {"primitive_type": "equation_callout", "reason": "The semantic representation has no independently addressable equation payload; no formula is reconstructed from model knowledge.", "source_ids": []},
        {"primitive_type": "key_number", "reason": "The selected benchmark cells concatenate multiple values, so no exact independently grounded number is promoted.", "source_ids": ["tbl-0003"]},
        {"primitive_type": "compact_table", "reason": "Table 3 cells are concatenated strings rather than independently addressable model/metric cells; the source table visual is retained.", "source_ids": ["tbl-0003"]},
        {"primitive_type": "limitation_callout", "reason": "The selected semantic evidence does not state an explicit paper limitation; scope is qualified without inventing one.", "source_ids": []}
    ]}


__all__ = ["content_response", "narrative_response"]
