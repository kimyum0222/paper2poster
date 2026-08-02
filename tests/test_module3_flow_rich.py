"""Regression coverage for the additive Module 3 Flow-rich profile."""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import re
import tempfile
import unittest

from module3.common import file_sha256, load_json_object
from module3.flow_rich.common import CONTENT_ROLES, ROLE_BUDGETS
from module3.flow_rich.validation import (
    validate_content_artifact,
    validate_content_payload,
    validate_narrative_artifact,
    validate_narrative_payload,
)
from module3.flow_rich.content import prepare as prepare_rich_content
from module3.flow_rich.content import save as save_rich_content
from module3.flow_rich.layout import prepare as prepare_rich_layout
from module3.flow_rich.layout import save as save_rich_layout
from module3.flow_rich.narrative import prepare as prepare_rich_narrative
from module3.flow_rich.narrative import save as save_rich_narrative
from module4.experimental.svg_flow_backend.agent_common import AgentWorkflowError
from module4.experimental.svg_flow_backend.rich_pipeline import (
    _assignment_report,
    _fitted_report,
    fitting_reflow_outcome,
    prepare_assignment,
    prepare_fitting,
    prepare_selection,
)
from module4.experimental.svg_flow_backend.template_parser import parse_template
from module4.experimental.svg_flow_backend.validators import validate_flow_layout


ROOT = Path(__file__).resolve().parents[1]
EVALUATION = ROOT / "evaluation" / "full-pipeline"
RICH_EVALUATION = ROOT / "evaluation" / "flow-rich-profile"
BACKEND = ROOT / "module4" / "experimental" / "svg_flow_backend"
TEMPLATES = BACKEND / "templates"
PAPERS = ("react", "resnet", "llama")


def codes(report: dict) -> set[str]:
    return {item["code"] for item in report.get("errors", [])}


class Module3FlowRichTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.values: dict[str, dict] = {}
        for paper in PAPERS:
            output = EVALUATION / paper / "output"
            profile = RICH_EVALUATION / paper
            semantic = load_json_object(output / "semantic_representation.eval.json")
            narrative = load_json_object(output / "poster_narrative.flow.json")
            content = load_json_object(output / "poster_content.flow.json")
            cls.values[paper] = {
                "output": output,
                "profile": profile,
                "semantic": semantic,
                "narrative": narrative,
                "content": content,
                "narrative_response": load_json_object(
                    profile / "agent_responses" / "poster_narrative.flow.response.json"
                ),
                "content_response": load_json_object(
                    profile / "agent_responses" / "poster_content.flow.response.json"
                ),
                "selection": load_json_object(
                    profile / "artifacts" / "template_selection.flow.json"
                ),
                "assignment": load_json_object(
                    profile / "artifacts" / "slot_assignment.flow.json"
                ),
                "assignment_response": load_json_object(
                    profile / "agent_responses" / "slot_assignment.flow.response.json"
                ),
                "fitted": load_json_object(
                    profile / "artifacts" / "fitted_poster_content.flow.json"
                ),
                "fitted_response": load_json_object(
                    profile / "agent_responses" / "fitted_poster_content.flow.response.json"
                ),
                "layout": load_json_object(
                    profile / "reflow" / "round_1" / "flow_layout.json"
                ),
            }

    def test_real_rich_artifacts_validate_and_use_isolated_versions(self) -> None:
        for paper, value in self.values.items():
            with self.subTest(paper=paper):
                output = value["output"]
                narrative_report = validate_narrative_artifact(
                    value["narrative"],
                    semantic=value["semantic"],
                    semantic_path=output / "semantic_representation.eval.json",
                )
                self.assertTrue(narrative_report["valid"], narrative_report)
                content_report = validate_content_artifact(
                    value["content"],
                    semantic=value["semantic"],
                    narrative=value["narrative"],
                    semantic_path=output / "semantic_representation.eval.json",
                    narrative_path=output / "poster_narrative.flow.json",
                )
                self.assertTrue(content_report["valid"], content_report)
                self.assertEqual(value["narrative"]["schema_version"], "3.0.0")
                self.assertEqual(value["content"]["schema_version"], "4.0.0")
                self.assertEqual(value["narrative"]["profile"], "svg_flow_rich")
                self.assertEqual(value["content"]["profile"], "svg_flow_rich")

    def test_all_eight_capabilities_and_budget_contracts_are_present(self) -> None:
        self.assertEqual(set(ROLE_BUDGETS), set(CONTENT_ROLES))
        for paper, value in self.values.items():
            with self.subTest(paper=paper):
                capabilities = value["narrative"]["content_capabilities"]
                self.assertEqual(
                    {item["content_role"] for item in capabilities},
                    set(CONTENT_ROLES),
                )
                self.assertEqual(len(capabilities), 8)
                for item in capabilities:
                    self.assertIn(item["availability"], {"ready", "partial", "unavailable"})
                for section in value["content"]["sections"]:
                    for block in section["content_blocks"]:
                        self.assertEqual(block["budget"], ROLE_BUDGETS[block["content_role"]])

    def test_prepare_save_boundaries_emit_local_contexts_and_validated_responses(self) -> None:
        base = self.values["react"]
        output = base["output"]
        profile = base["profile"]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            module3_workspace = root / "module3"
            narrative_prompt = prepare_rich_narrative(
                output / "semantic_representation.eval.json",
                workspace=module3_workspace,
            )
            self.assertTrue(narrative_prompt.is_file())
            saved_narrative = save_rich_narrative(
                output / "semantic_representation.eval.json",
                workspace=module3_workspace,
                response=profile / "agent_responses" / "poster_narrative.flow.response.json",
            )
            self.assertTrue(saved_narrative.is_file())
            content_prompt = prepare_rich_content(
                output / "poster_narrative.flow.json",
                output / "semantic_representation.eval.json",
                workspace=module3_workspace,
            )
            self.assertTrue(content_prompt.is_file())
            saved_content = save_rich_content(
                output / "poster_narrative.flow.json",
                output / "semantic_representation.eval.json",
                workspace=module3_workspace,
                response=profile / "agent_responses" / "poster_content.flow.response.json",
            )
            self.assertTrue(saved_content.is_file())
            layout_prompt = prepare_rich_layout(
                output / "poster_content.flow.json", workspace=module3_workspace
            )
            self.assertTrue(layout_prompt.is_file())
            saved_layout = save_rich_layout(
                output / "poster_content.flow.json",
                workspace=module3_workspace,
                response=profile / "agent_responses" / "poster_spec.flow.response.json",
            )
            self.assertTrue(saved_layout.is_file())

            flow_workspace = root / "flow"
            common = {
                "narrative": output / "poster_narrative.flow.json",
                "content": output / "poster_content.flow.json",
                "spec": output / "poster_spec.flow.json",
                "assets": output / "poster_assets.flow.json",
            }
            selection_paths = prepare_selection(**common, workspace=flow_workspace)
            self.assertTrue(all(Path(path).is_file() for path in selection_paths.values() if not path.endswith("response.json")))
            assignment_paths = prepare_assignment(
                **common,
                selection=profile / "artifacts" / "template_selection.flow.json",
                workspace=flow_workspace,
            )
            self.assertTrue(all(Path(path).is_file() for path in assignment_paths.values() if not path.endswith("response.json")))
            # The Phase 7A hierarchy extension changes only the central-v2
            # manifest hash. Adapt this temporary boundary fixture to the
            # currently parsed manifest without rewriting the frozen legacy
            # Flow-rich artifact.
            assignment = deepcopy(base["assignment"])
            manifest = TEMPLATES / "central_hero_v2" / "template_manifest.json"
            assignment["source"]["template_manifest"].update({
                "sha256": file_sha256(manifest),
                "schema_version": load_json_object(manifest)["schema_version"],
            })
            current_assignment = root / "slot_assignment.current-manifest.flow.json"
            current_assignment.write_text(json.dumps(assignment, indent=2) + "\n", encoding="utf-8")
            fitting_paths = prepare_fitting(
                **common,
                selection=profile / "artifacts" / "template_selection.flow.json",
                assignment=current_assignment,
                workspace=flow_workspace,
                fitting_round=1,
            )
            self.assertTrue(all(Path(path).is_file() for path in fitting_paths.values() if not path.endswith("response.json")))

    def test_ready_partial_and_unavailable_capability_states(self) -> None:
        resnet = self.values["resnet"]["narrative"]
        state = {item["content_role"]: item["availability"] for item in resnet["content_capabilities"]}
        self.assertEqual(state["core_contribution"], "ready")
        self.assertEqual(state["why_it_works"], "partial")

        payload = deepcopy(self.values["llama"]["narrative_response"])
        capability = next(item for item in payload["content_capabilities"] if item["content_role"] == "why_it_works")
        capability["availability"] = "unavailable"
        capability["reason"] = "No evidence-linked causal mechanism is available."
        for section in payload["sections"]:
            section["content_intents"] = [
                item for item in section["content_intents"] if item["content_role"] != "why_it_works"
            ]
        report = validate_narrative_payload(payload, semantic=self.values["llama"]["semantic"])
        self.assertTrue(report["valid"], report)

    def test_content_intents_have_grounding_and_one_primary_owner(self) -> None:
        for paper, value in self.values.items():
            with self.subTest(paper=paper):
                intents = [
                    intent
                    for section in value["narrative"]["sections"]
                    for intent in section["content_intents"]
                ]
                self.assertTrue(all(intent["source_ids"] for intent in intents))
                report = load_json_object(
                    value["output"] / "poster_content.flow.validation_report.json"
                )
                self.assertTrue(report["valid"], report)
                owners = report["primary_owners"]
                required = {item["intent_id"] for item in intents if item["required"]}
                self.assertTrue(required <= set(owners))

    def test_duplicate_primary_intent_claim_bundle_and_text_are_rejected(self) -> None:
        base = self.values["react"]
        for mutation, expected in (
            ("intent", "DUPLICATE_PRIMARY_INTENT"),
            ("bundle", "DUPLICATE_PRIMARY_CLAIM_EVIDENCE"),
            ("text", "DUPLICATE_BLOCK_TEXT"),
        ):
            payload = deepcopy(base["content_response"])
            first = payload["sections"][1]["content_blocks"][0]
            second = payload["sections"][1]["content_blocks"][1]
            if mutation == "intent":
                second["intent_ids"] = list(first["intent_ids"])
                second["content_role"] = first["content_role"]
                second["coverage_mode"] = "primary"
            elif mutation == "bundle":
                second["claim_ids"] = list(first["claim_ids"])
                second["evidence_ids"] = list(first["evidence_ids"])
                second["coverage_mode"] = "primary"
            else:
                second["text"] = first["text"]
            report = validate_content_payload(
                payload,
                semantic=base["semantic"],
                narrative=base["narrative"],
            )
            with self.subTest(mutation=mutation):
                self.assertIn(expected, codes(report), report)

    def test_high_similarity_is_warning_not_sole_rejection(self) -> None:
        base = self.values["react"]
        payload = deepcopy(base["content_response"])
        captions = [
            block
            for section in payload["sections"]
            for block in section["content_blocks"]
            if block["type"] == "figure_caption"
        ]
        captions[1]["text"] = captions[0]["text"] + " in comparison."
        report = validate_content_payload(
            payload, semantic=base["semantic"], narrative=base["narrative"]
        )
        self.assertIn(
            "HIGH_TEXT_SIMILARITY",
            {item["code"] for item in report["warnings"]},
            report,
        )

    def test_overview_facets_and_separate_problem_statement_rule(self) -> None:
        base = self.values["react"]
        payload = deepcopy(base["content_response"])
        overview = payload["sections"][0]["content_blocks"][0]
        overview["semantic_field_lineage"] = [
            item for item in overview["semantic_field_lineage"] if "/paper_story/problem" not in item
        ]
        report = validate_content_payload(
            payload, semantic=base["semantic"], narrative=base["narrative"]
        )
        self.assertIn("OVERVIEW_FACET_MISSING", codes(report), report)

        payload = deepcopy(base["content_response"])
        payload["sections"][1]["content_blocks"][0]["type"] = "problem_statement"
        report = validate_content_payload(
            payload, semantic=base["semantic"], narrative=base["narrative"]
        )
        self.assertIn("OVERVIEW_PROBLEM_DUPLICATION", codes(report), report)

    def test_qualified_hypothesis_cannot_be_promoted_to_fact(self) -> None:
        base = self.values["resnet"]
        payload = deepcopy(base["content_response"])
        block = next(
            block
            for section in payload["sections"]
            for block in section["content_blocks"]
            if block["content_role"] == "why_it_works"
        )
        block["text"] = "The residual formulation is easier to optimize in every deep architecture and universally explains successful training."
        report = validate_content_payload(
            payload, semantic=base["semantic"], narrative=base["narrative"]
        )
        self.assertIn("HYPOTHESIS_QUALIFIER_MISSING", codes(report), report)

    def test_llama_architecture_causality_is_rejected_but_negation_is_allowed(self) -> None:
        base = self.values["llama"]
        valid_report = validate_content_payload(
            base["content_response"], semantic=base["semantic"], narrative=base["narrative"]
        )
        self.assertNotIn("UNSUPPORTED_MECHANISM_CAUSALITY", codes(valid_report))
        payload = deepcopy(base["content_response"])
        block = next(
            block
            for section in payload["sections"]
            for block in section["content_blocks"]
            if block["content_role"] == "why_it_works"
        )
        block["text"] = block["text"].replace(
            "it does not establish that RMSNorm, RoPE, SwiGLU, or another architectural choice caused",
            "RMSNorm, RoPE, and SwiGLU caused",
        )
        report = validate_content_payload(
            payload, semantic=base["semantic"], narrative=base["narrative"]
        )
        self.assertIn("UNSUPPORTED_MECHANISM_CAUSALITY", codes(report), report)

    def test_limitation_direct_source_and_unavailable_omission(self) -> None:
        base = self.values["resnet"]
        payload = deepcopy(base["content_response"])
        limitation = next(
            block
            for section in payload["sections"]
            for block in section["content_blocks"]
            if block["content_role"] == "limitation"
        )
        limitation["claim_ids"] = []
        limitation["evidence_ids"] = []
        limitation["grounding_mode"] = "claim_synthesis"
        report = validate_content_payload(
            payload, semantic=base["semantic"], narrative=base["narrative"]
        )
        self.assertIn("DIRECT_LIMITATION_MODE_REQUIRED", codes(report), report)

        llama = self.values["llama"]
        narrative = deepcopy(llama["narrative"])
        capability = next(item for item in narrative["content_capabilities"] if item["content_role"] == "limitation")
        capability["availability"] = "unavailable"
        capability["reason"] = "No grounded limitation is available for this profile."
        for section in narrative["sections"]:
            section["content_intents"] = [
                item for item in section["content_intents"] if item["content_role"] != "limitation"
            ]
        payload = deepcopy(llama["content_response"])
        for section in payload["sections"]:
            section["content_blocks"] = [
                item for item in section["content_blocks"] if item["content_role"] != "limitation"
            ]
        payload["omissions"] = [{
            "content_role": "limitation",
            "reason": "No grounded limitation is available for this profile.",
            "source_ids": list(capability["source_ids"]),
        }]
        report = validate_content_payload(
            payload, semantic=llama["semantic"], narrative=narrative
        )
        self.assertTrue(report["valid"], report)

    def test_evidence_interpretation_requires_a_linked_claim_and_evidence(self) -> None:
        base = self.values["react"]
        payload = deepcopy(base["content_response"])
        block = next(
            block
            for section in payload["sections"]
            for block in section["content_blocks"]
            if block["content_role"] == "evidence_interpretation" and block["coverage_mode"] == "primary"
        )
        block["evidence_ids"] = []
        report = validate_content_payload(
            payload, semantic=base["semantic"], narrative=base["narrative"]
        )
        self.assertIn("EVIDENCE_INTERPRETATION_LINK_REQUIRED", codes(report), report)

    def test_unknown_grounding_references_and_new_number_are_rejected(self) -> None:
        base = self.values["react"]
        unknowns = {
            "source_ids": "sec-9999-p9999",
            "claim_ids": "clm-9999",
            "evidence_ids": "evd-9999",
            "contribution_ids": "ctr-9999",
        }
        for field, unknown in unknowns.items():
            payload = deepcopy(base["content_response"])
            payload["sections"][0]["content_blocks"][0][field].append(unknown)
            report = validate_content_payload(
                payload, semantic=base["semantic"], narrative=base["narrative"]
            )
            with self.subTest(field=field):
                self.assertIn(f"UNKNOWN_{field.removesuffix('_ids').upper()}_REF", codes(report), report)
        payload = deepcopy(base["content_response"])
        payload["sections"][0]["content_blocks"][0]["text"] += " This introduces 987654321 new cases."
        report = validate_content_payload(
            payload, semantic=base["semantic"], narrative=base["narrative"]
        )
        self.assertIn("UNGROUNDED_NUMERIC_TOKEN", codes(report), report)

    def test_v2_templates_define_role_aware_collapsible_slots(self) -> None:
        for template_id in (
            "central_hero_v2", "method_heavy_v2", "result_heavy_v2", "story_flow_v2"
        ):
            with self.subTest(template=template_id):
                directory = TEMPLATES / template_id
                template = parse_template(directory / "template.svg", directory / "template_manifest.json")
                self.assertEqual(template.template_version, "2.0.0")
                expected_manifest_version = "3.0.0" if template_id == "central_hero_v2" else "1.5.0"
                self.assertEqual(template.manifest_schema_version, expected_manifest_version)
                self.assertEqual((template.canvas.width, template.canvas.height), (1189.0, 841.0))
                self.assertIn("overview-slot", template.slot_by_id)
                optional = [slot for slot in template.slots if slot.requirement_policy != "required" and slot.placement == "flow"]
                self.assertTrue(optional)
                self.assertTrue(all(slot.collapse_when_empty and slot.empty_height == 0 for slot in optional))
                self.assertTrue(all(slot.allowed_content_roles for slot in template.slots))

    def test_role_slot_incompatibility_is_rejected(self) -> None:
        base = self.values["llama"]
        payload = deepcopy(base["assignment_response"])
        method = next(item for item in payload["assignments"] if item["slot_id"] == "method-slot")
        method["slot_id"] = "implication-slot"
        payload["empty_slot_ids"].remove("implication-slot")
        payload["empty_slot_ids"].append("method-slot")
        directory = TEMPLATES / "result_heavy_v2"
        template = parse_template(directory / "template.svg", directory / "template_manifest.json")
        report = _assignment_report(
            payload,
            template=template,
            narrative=base["narrative"],
            content=base["content"],
            assets=load_json_object(base["output"] / "poster_assets.flow.json"),
        )
        self.assertIn("CONTENT_ROLE_NOT_ALLOWED", codes(report), report)

    def test_fitting_preserves_lineage_and_rejects_new_numbers(self) -> None:
        base = self.values["resnet"]
        directory = TEMPLATES / "method_heavy_v2"
        template = parse_template(directory / "template.svg", directory / "template_manifest.json")
        report = _fitted_report(
            base["fitted_response"],
            template=template,
            content=base["content"],
            assignment=base["assignment"],
            expected_round=1,
        )
        self.assertTrue(report["valid"], report)
        payload = deepcopy(base["fitted_response"])
        block = payload["sections"][0]["content_blocks"][0]
        block["text"] += " 987654321"
        block["lineage"]["compressed"] = True
        block["lineage"]["compression_summary"] = "Changed copy."
        report = _fitted_report(
            payload,
            template=template,
            content=base["content"],
            assignment=base["assignment"],
            expected_round=1,
        )
        self.assertIn("UNGROUNDED_NUMBER", codes(report), report)

    def test_two_round_state_machine_stops_with_template_switch(self) -> None:
        infeasible = ({"status": "infeasible"}, {"feasible": False})
        self.assertEqual(
            fitting_reflow_outcome([infeasible]),
            ("needs_refit", "prepare_content_fitting_round_2"),
        )
        self.assertEqual(
            fitting_reflow_outcome([infeasible, infeasible]),
            ("template_switch_required", "stop_and_select_another_template"),
        )
        with self.assertRaises(AgentWorkflowError):
            fitting_reflow_outcome([infeasible, infeasible, infeasible])

    def test_real_layouts_are_feasible_reflowed_and_collapse_empty_slots(self) -> None:
        for paper, value in self.values.items():
            with self.subTest(paper=paper):
                template_id = value["selection"]["selected_template_id"]
                directory = TEMPLATES / template_id
                template = parse_template(directory / "template.svg", directory / "template_manifest.json")
                report = validate_flow_layout(value["layout"], template)
                self.assertTrue(report["valid"] and report["feasible"], report)
                self.assertEqual(value["layout"]["status"], "feasible")
                self.assertTrue(all(group["overflow"] == 0 for group in value["layout"]["flow_groups"]))
                by_id = {slot["slot_id"]: slot for slot in value["layout"]["slots"]}
                for slot_id in value["assignment"]["empty_slot_ids"]:
                    self.assertEqual(by_id[slot_id]["bbox"]["height"], 0)

        llama = self.values["llama"]["layout"]
        by_id = {slot["slot_id"]: slot for slot in llama["slots"]}
        overview = by_id["overview-slot"]
        method = by_id["method-slot"]
        self.assertAlmostEqual(
            method["bbox"]["y"],
            overview["bbox"]["y"] + overview["bbox"]["height"] + 8,
            places=3,
        )
        self.assertNotEqual(method["bbox"]["y"], method["initial_bbox"]["y"])

    def test_llama_visuals_are_redistributed_to_center_result_hero(self) -> None:
        assignment = self.values["llama"]["assignment"]
        by_slot = {item["slot_id"]: item for item in assignment["assignments"]}
        self.assertEqual(by_slot["overview-slot"]["visual_source_ids"], [])
        self.assertEqual(by_slot["method-slot"]["visual_source_ids"], [])
        self.assertEqual(by_slot["result-hero-slot"]["visual_source_ids"], ["fig-0002", "tbl-0003"])
        self.assertEqual(by_slot["takeaway-slot"]["visual_source_ids"], [])

    def test_complete_hash_chain_points_to_current_flow_artifacts(self) -> None:
        for paper, value in self.values.items():
            with self.subTest(paper=paper):
                output = value["output"]
                profile = value["profile"]
                paths = {
                    "poster_narrative": output / "poster_narrative.flow.json",
                    "poster_content": output / "poster_content.flow.json",
                    "poster_spec": output / "poster_spec.flow.json",
                    "poster_assets": output / "poster_assets.flow.json",
                    "template_selection": profile / "artifacts" / "template_selection.flow.json",
                    "slot_assignment": profile / "artifacts" / "slot_assignment.flow.json",
                    "fitted_content_round_1": profile / "artifacts" / "fitted_poster_content.flow.json",
                }
                for name, record in value["layout"]["inputs"].items():
                    self.assertEqual(record["sha256"], file_sha256(paths[name]))
                    self.assertEqual(record["path"], paths[name].name)
                    self.assertEqual(record["document_id"], value["semantic"]["document_id"])
                self.assertEqual(
                    value["content"]["source"]["poster_narrative_sha256"],
                    file_sha256(paths["poster_narrative"]),
                )
                assets = load_json_object(paths["poster_assets"])
                self.assertEqual(
                    assets["source"]["poster_spec_sha256"],
                    file_sha256(paths["poster_spec"]),
                )

    def test_current_backend_artifacts_match_frozen_baseline_hashes(self) -> None:
        snapshot = load_json_object(RICH_EVALUATION / "current_backend_baseline_hashes.json")
        for paper, records in snapshot["papers"].items():
            for filename, expected in records.items():
                with self.subTest(paper=paper, artifact=filename):
                    path = EVALUATION / paper / "output" / filename
                    self.assertEqual(file_sha256(path), expected)
                    value = load_json_object(path)
                    self.assertNotIn("profile", value)

    def test_new_profile_has_no_render_output_or_external_client_imports(self) -> None:
        for paper in PAPERS:
            profile = RICH_EVALUATION / paper
            names = {path.name for path in profile.rglob("*") if path.is_file()}
            self.assertFalse(any(name.endswith((".svg", ".png")) for name in names))
        source_roots = (ROOT / "module3" / "flow_rich", BACKEND / "rich_pipeline.py")
        forbidden = re.compile(
            r"^\s*(?:from|import)\s+(?:openai|requests|httpx|urllib|selenium|playwright)\b",
            re.MULTILINE,
        )
        for root in source_roots:
            paths = root.rglob("*.py") if root.is_dir() else [root]
            for path in paths:
                self.assertIsNone(forbidden.search(path.read_text(encoding="utf-8")), path)


if __name__ == "__main__":
    unittest.main()
