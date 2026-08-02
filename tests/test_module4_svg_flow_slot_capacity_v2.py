"""Slot Capacity Policy v2 contracts and the ReAct Phase 2 integration gate."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import re
import unittest

from jsonschema import Draft202012Validator

from module4.experimental.svg_flow_backend.hierarchical_common import canonical_sha256, file_sha256, load_json, schema_errors
from module4.experimental.svg_flow_backend.slot_capacity_v2 import (
    build_resolved_fragment_assignment,
    support_route_contract_issues,
    validate_capacity_plan,
    validate_resolved_fragment_assignment,
)
from module4.experimental.svg_flow_backend.template_parser import parse_template


ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "module4/experimental/svg_flow_backend"
TEMPLATES = BACKEND / "templates"
CENTRAL = TEMPLATES / "central_hero_v2"
OUTPUT = ROOT / "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase2"
COMPACT = ROOT / "evaluation/svg-flow-hierarchical-v1/react/blue-contract-v2-copy-compact"
SOURCE_HASHES = {
    "central_hero_v2": "b2210d428646991700446e29edc85072641024544e4951876ca6e68b96cfc63e",
    "method_heavy_v2": "186ac28b731fd13b70c6a1cac928a91a93c37476a6b83710d5a0d63f91e59b8a",
    "result_heavy_v2": "0d8ba2d39cbd0985295242b60fe9ba7e841929e546b7bd862159a8cafed1d108",
}


class SlotCapacityPolicyV2Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.template = parse_template(CENTRAL / "template.svg", CENTRAL / "template_manifest.json")
        cls.policy = load_json(TEMPLATES / "blue_v2_slot_capacity_policy.json")
        cls.content = load_json(COMPACT / "poster_content.flow.json")
        cls.spec = load_json(COMPACT / "poster_spec.flow.json")
        cls.candidates = load_json(OUTPUT / "candidate_typography_measurement.json")
        cls.plan = load_json(OUTPUT / "slot_capacity_plan.json")
        cls.assignment = load_json(OUTPUT / "resolved_fragment_assignment.json")
        cls.fitted = load_json(OUTPUT / "fitted_fragment_projection.json")
        cls.measurement = load_json(OUTPUT / "flow_typography_measurement.json")
        cls.layout = load_json(OUTPUT / "flow_layout.json")
        cls.text_layout = load_json(OUTPUT / "flow_text_layout.json")
        cls.gate = load_json(OUTPUT / "capacity_typography_feasibility_report.json")

    def test_policy_schema_and_capacity_manifest_versions(self):
        self.assertFalse(schema_errors(self.policy, "slot-capacity-policy.schema.json"))
        manifest = load_json(CENTRAL / "template_manifest.json")
        self.assertEqual(manifest["schema_version"], "3.0.0")
        self.assertEqual(self.policy["schema_version"], "2.0.0")
        self.assertEqual(manifest["slot_capacity_policy"]["policy_version"], "2.1.0")
        self.assertEqual(self.template.slot_capacity_policy["template_family"], "blue_v2")
        self.assertEqual(self.policy["support_routing"]["migration_unit"], "whole_subsection")
        self.assertTrue(self.policy["visual_shrink_policy"]["hero"]["remain_in_home_hero_slot"])
        self.assertFalse(self.policy["visual_shrink_policy"]["hero"]["crop_allowed"])
        routes = manifest["hierarchical_capabilities"]["slot_capacity_v2"]["support_routes"]
        self.assertFalse(support_route_contract_issues(routes))
        self.assertTrue(all("destination_placement_role" in route for route in routes))

    def test_three_blue_source_templates_remain_hash_frozen_under_family_policy(self):
        self.assertEqual(self.policy["template_family"], "blue_v2")
        for template_id, expected in SOURCE_HASHES.items():
            with self.subTest(template_id=template_id):
                self.assertEqual(file_sha256(TEMPLATES / template_id / "template.svg"), expected)

    def test_height_model_order_dynamic_hard_max_and_soft_overflow(self):
        for slot in self.plan["slots"]:
            self.assertLessEqual(slot["min_height"], slot["preferred_height"])
            self.assertLessEqual(slot["preferred_height"], slot["soft_max_height"])
            self.assertEqual(slot["hard_max_mode"], "flow_group_derived")
            self.assertGreaterEqual(slot["allocated_height"], max(slot["min_height"], slot["intrinsic_height"]))
            self.assertLessEqual(slot["allocated_height"], slot["effective_hard_max_height"] + 0.01)
        evidence = next(item for item in self.plan["slots"] if item["slot_id"] == "evidence-interpretation-slot")
        self.assertEqual(evidence["soft_max_height"], 430)
        self.assertGreater(evidence["allocated_height"], evidence["soft_max_height"])
        self.assertTrue(evidence["can_absorb_flow_space"])
        self.assertIn("SLOT_SOFT_MAX_EXCEEDED", {item["code"] for item in self.plan["warnings"]})

    def test_safety_reserve_boundary_is_never_consumed(self):
        for group in self.plan["flow_groups"]:
            self.assertEqual(group["safety_reserve"], 12)
            self.assertEqual(group["usable_height"], group["available_height"] - group["safety_reserve"])
            self.assertLessEqual(group["used_height"], group["usable_height"])
            self.assertGreaterEqual(group["remaining_height"], 0)
        broken = deepcopy(self.plan)
        broken["flow_groups"][0]["used_height"] = broken["flow_groups"][0]["usable_height"] + 0.1
        broken["flow_groups"][0]["remaining_height"] = -0.1
        report = validate_capacity_plan(plan=broken, template=self.template, content=self.content, candidates=self.candidates)
        self.assertIn("FLOW_GROUP_CAPACITY_EXCEEDED", {item["code"] for item in report["errors"]})

    def test_allocator_uses_direct_absorb_before_legal_compact_mode(self):
        variants = {item["slot_id"]: item["variant"] for item in self.plan["slots"]}
        self.assertEqual(variants["overview-slot"], "standard")
        self.assertEqual(variants["limitation-slot"], "standard")
        self.assertEqual(variants["method-hero-slot"], "compact")
        groups = {item["flow_group_id"]: item for item in self.plan["flow_groups"]}
        self.assertEqual(groups["left-flow"]["resolved_gap"], 8)
        self.assertEqual(groups["center-flow"]["resolved_gap"], 4)

    def test_candidate_width_is_remeasured_and_can_add_wrapped_lines(self):
        rows = {item["destination_slot_id"]: item for item in self.candidates["candidates"] if item["subsection_id"] == "poster-subsec-005"}
        self.assertGreater(rows["method-hero-slot"]["available_width"], rows["implication-slot"]["available_width"])
        self.assertLess(rows["method-hero-slot"]["wrapped_line_count"], rows["implication-slot"]["wrapped_line_count"])
        self.assertLess(rows["method-hero-slot"]["standard_intrinsic_height"], rows["implication-slot"]["standard_intrinsic_height"])
        for row in self.candidates["candidates"]:
            self.assertEqual(row["measurement_hash"], canonical_sha256(row["measurement_payload"]))

    def test_deterministic_minimal_route_choice_and_hash(self):
        self.assertEqual(self.plan["allocator"]["candidate_count"], 729)
        self.assertEqual(len(self.plan["selected_candidate"]["moves"]), 2)
        self.assertEqual(self.plan["selected_candidate"]["objective"][:2], [2, 40])
        self.assertEqual(self.plan["allocation_hash"], self.plan["selected_candidate"]["allocation_hash"])
        self.assertEqual(self.plan["allocation_hash"], "ccfded442837c246815ef0ff90ea3006f519ea730c9c973b03fd1050b7aa4bb6")
        legal = self.plan["legal_candidates"]
        self.assertEqual(legal[0]["candidate_id"], self.plan["selected_candidate"]["candidate_id"])

    def test_support_routes_move_only_complete_text_subsections(self):
        moved = {item["subsection_id"]: item for item in self.plan["support_fragments"]}
        self.assertEqual(set(moved), {"poster-subsec-005", "poster-subsec-014"})
        fragment_by_sub = {sub_id: fragment for fragment in self.assignment["fragments"] for sub_id in fragment["subsection_ids"]}
        original = {sub["subsection_id"]: sub for section in self.content["macro_sections"] for sub in section["subsections"]}
        expected_roles = {
            "poster-subsec-005": "supporting",
            "poster-subsec-014": "closing",
        }
        for sub_id, move in moved.items():
            fragment = fragment_by_sub[sub_id]
            self.assertEqual(fragment["placement_role"], expected_roles[sub_id])
            self.assertEqual(fragment["destination_placement_role"], expected_roles[sub_id])
            self.assertEqual(fragment["route_id"], move["route_id"])
            self.assertEqual(fragment["target_slot_capacity_role"], "support")
            self.assertNotEqual(fragment["target_slot_capacity_role"], fragment["placement_role"])
            self.assertEqual(fragment["placement_role_derivation_source"], "manifest_route.destination_placement_role")
            self.assertEqual(fragment["route_contract_sha256"], move["route_contract_sha256"])
            self.assertEqual(fragment["primitive_ids"], [item["primitive_id"] for item in original[sub_id]["primitives"]])
            self.assertFalse(fragment["visual_source_ids"])
            self.assertEqual(fragment["macro_header_mode"], "suppressed_support_fragment")

    def test_supporting_evidence_and_closing_routes_derive_fragment_roles(self):
        manifest_routes = self.template.hierarchical_capabilities["slot_capacity_v2"]["support_routes"]
        self.assertEqual(manifest_routes[0]["destination_placement_role"], "supporting")
        self.assertEqual(manifest_routes[1]["destination_placement_role"], "closing")
        synthetic_capabilities = deepcopy(self.template.hierarchical_capabilities)
        synthetic_routes = synthetic_capabilities["slot_capacity_v2"]["support_routes"]
        synthetic_routes[1]["destination_placement_role"] = "evidence"
        synthetic_template = replace(self.template, hierarchical_capabilities=synthetic_capabilities)
        home = load_json(OUTPUT / "home_slot_assignment.flow.json")
        synthetic = build_resolved_fragment_assignment(
            template=synthetic_template,
            content=self.content,
            home_assignment=home,
            home_assignment_path=OUTPUT / "home_slot_assignment.flow.json",
            candidates=self.candidates,
            candidates_path=OUTPUT / "candidate_typography_measurement.json",
            plan=self.plan,
            output_dir=OUTPUT,
        )
        moved = next(item for item in synthetic["fragments"] if item["route_id"] == "closing-text-to-right-support")
        self.assertEqual(moved["placement_role"], "evidence")
        self.assertEqual(moved["target_slot_capacity_role"], "support")

    def test_missing_and_invalid_destination_roles_fail_without_default(self):
        route = deepcopy(self.template.hierarchical_capabilities["slot_capacity_v2"]["support_routes"][0])
        route.pop("destination_placement_role")
        self.assertIn("ROUTE_DESTINATION_ROLE_MISSING", {item["code"] for item in support_route_contract_issues([route])})
        route["destination_placement_role"] = "home"
        self.assertIn("ROUTE_DESTINATION_ROLE_INVALID", {item["code"] for item in support_route_contract_issues([route])})

    def test_placement_role_and_route_hash_tampering_fail(self):
        home = load_json(OUTPUT / "home_slot_assignment.flow.json")
        broken = deepcopy(self.assignment)
        moved = next(item for item in broken["fragments"] if item["route_id"] == "closing-text-to-right-support")
        moved["placement_role"] = "supporting"
        report = validate_resolved_fragment_assignment(value=broken, template=self.template, content=self.content, home_assignment=home, candidates=self.candidates, capacity_plan=self.plan)
        self.assertIn("FRAGMENT_PLACEMENT_ROLE_MISMATCH", {item["code"] for item in report["errors"]})

        broken = deepcopy(self.assignment)
        moved = next(item for item in broken["fragments"] if item["route_id"] is not None)
        moved["route_contract_sha256"] = "0" * 64
        report = validate_resolved_fragment_assignment(value=broken, template=self.template, content=self.content, home_assignment=home, candidates=self.candidates, capacity_plan=self.plan)
        self.assertIn("ROUTE_CONTRACT_HASH_MISMATCH", {item["code"] for item in report["errors"]})

        broken_plan = deepcopy(self.plan)
        broken_plan["support_route_contract"]["sha256"] = "0" * 64
        report = validate_capacity_plan(plan=broken_plan, template=self.template, content=self.content, candidates=self.candidates)
        self.assertIn("ROUTE_CONTRACT_HASH_MISMATCH", {item["code"] for item in report["errors"]})

        broken = deepcopy(self.assignment)
        moved = next(item for item in broken["fragments"] if item["route_id"] == "method-text-to-right-support")
        moved["placement_role"] = "closing"
        moved["destination_placement_role"] = "closing"
        report = validate_resolved_fragment_assignment(value=broken, template=self.template, content=self.content, home_assignment=home, candidates=self.candidates, capacity_plan=self.plan)
        self.assertIn("CLOSING_ROUTE_REQUIRED", {item["code"] for item in report["errors"]})

    def test_no_route_and_hero_visual_route_are_rejected_by_contract(self):
        candidate_subs = {item["subsection_id"] for item in self.candidates["candidates"] if item["route_id"] is not None}
        self.assertNotIn("poster-subsec-007", candidate_subs)  # Hero Figure bundle.
        self.assertNotIn("poster-subsec-011", candidate_subs)  # Supporting Figure bundle; route forbids visuals.
        self.assertNotIn("poster-subsec-001", candidate_subs)  # No compatible route.
        routes = self.template.hierarchical_capabilities["slot_capacity_v2"]["support_routes"]
        self.assertTrue(all(item["visual_mobility"] == "forbidden" for item in routes))

    def test_subsection_primitive_visual_and_figure_bundle_integrity(self):
        expected_subs = [sub["subsection_id"] for section in self.content["macro_sections"] for sub in section["subsections"]]
        actual_subs = [sub_id for fragment in self.assignment["fragments"] for sub_id in fragment["subsection_ids"]]
        self.assertCountEqual(actual_subs, expected_subs)
        self.assertEqual(len(actual_subs), len(set(actual_subs)))
        expected_primitives = [item["primitive_id"] for section in self.content["macro_sections"] for sub in section["subsections"] for item in sub["primitives"]]
        actual_primitives = [item for fragment in self.assignment["fragments"] for item in fragment["primitive_ids"]]
        self.assertCountEqual(actual_primitives, expected_primitives)
        self.assertEqual(len(actual_primitives), len(set(actual_primitives)))
        expected_visuals = sorted(item["source_id"] for item in self.spec["visual_assignments"])
        actual_visuals = sorted(item for fragment in self.assignment["fragments"] for item in fragment["visual_source_ids"])
        self.assertEqual(actual_visuals, expected_visuals)
        bundle_parents = {item["parent_id"] for item in self.layout["objects"] if item["object_type"] == "FigureBundle"}
        self.assertEqual(bundle_parents, {"poster-subsec-007", "poster-subsec-008", "poster-subsec-011"})
        home = load_json(OUTPUT / "home_slot_assignment.flow.json")
        broken = deepcopy(self.assignment)
        hero = next(item for item in broken["fragments"] if "fig-0001" in item["visual_source_ids"])
        hero["primitive_ids"].pop()
        report = validate_resolved_fragment_assignment(value=broken, template=self.template, content=self.content, home_assignment=home, candidates=self.candidates, capacity_plan=self.plan)
        self.assertTrue({"FIGURE_BUNDLE_SPLIT", "PRIMITIVE_SPLIT_OR_ORDER"} & {item["code"] for item in report["errors"]})

    def test_macro_header_exactly_once_and_support_slot_ids_not_visible(self):
        headers = [item for item in self.layout["objects"] if item["object_type"] == "MacroHeader"]
        self.assertEqual(len(headers), len(self.content["macro_sections"]))
        self.assertEqual(len({item["id"] for item in headers}), len(headers))
        visible_text = {unit["text"] for unit in self.measurement["text_units"]}
        for slot_id in ("implication-slot", "takeaway-slot"):
            self.assertNotIn(slot_id, visible_text)

    def test_final_versions_layout_truth_typography_and_gate(self):
        self.assertEqual(self.measurement["schema_version"], "3.0.0")
        self.assertEqual(self.layout["schema_version"], "4.0.0")
        self.assertEqual(self.text_layout["schema_version"], "4.0.0")
        self.assertTrue(self.layout["quality"]["final_geometry_truth"])
        self.assertEqual(self.layout["status"], "feasible")
        self.assertEqual(self.text_layout["status"], "placed")
        self.assertEqual(self.text_layout["quality"]["overflow_count"], 0)
        self.assertEqual(self.gate["status"], "passed")
        self.assertTrue(self.gate["checks"]["phase_boundary_respected"])
        self.assertEqual(self.candidates["schema_version"], "2.0.0")
        self.assertEqual(self.plan["schema_version"], "2.0.0")
        self.assertEqual(self.assignment["schema_version"], "3.0.0")

    def test_hero_bundle_remains_home_readable_uncropped(self):
        hero_fragment = next(item for item in self.assignment["fragments"] if "fig-0001" in item["visual_source_ids"])
        self.assertEqual(hero_fragment["target_slot_id"], "method-hero-slot")
        self.assertIsNone(hero_fragment["route_id"])
        hero = next(item for item in self.layout["objects"] if item.get("object_type") == "Visual" and item.get("source_id") == "fig-0001")
        self.assertGreaterEqual(hero["bbox"]["height"], hero["minimum_readable_height"])
        self.assertFalse(hero["crop"])
        self.assertEqual(hero["fit"], "contain")

    def test_content_grounding_visual_and_selection_hashes_are_preserved(self):
        integrity = self.assignment["integrity"]
        self.assertEqual(integrity["poster_content_canonical_sha256"], canonical_sha256(self.content))
        expected_primitives = {item["primitive_id"]: canonical_sha256(item) for section in self.content["macro_sections"] for sub in section["subsections"] for item in sub["primitives"]}
        self.assertEqual(integrity["primitive_hashes"], expected_primitives)
        selection = load_json(OUTPUT / "template_selection.flow.json")
        self.assertEqual(selection["selected_template_id"], "central_hero_v2")
        self.assertFalse(selection["migration"]["selection_changed"])
        self.assertEqual(file_sha256(COMPACT / "poster_content.flow.json"), "964b2eb5c496a2e175cad11b20efa8842717a7c3cb67ec235ab21dc2f2a0824c")

    def test_old_major_versions_are_rejected_by_new_artifact_schemas(self):
        cases = [
            ("candidate-typography-measurement.schema.json", self.candidates),
            ("resolved-fragment-assignment.schema.json", self.assignment),
            ("fitted-fragment-projection.schema.json", self.fitted),
            ("slot-capacity-plan.schema.json", self.plan),
        ]
        for schema_name, value in cases:
            with self.subTest(schema=schema_name):
                old = deepcopy(value)
                old["schema_version"] = "0.9.0"
                self.assertTrue(schema_errors(old, schema_name))
        old_candidate = deepcopy(self.candidates)
        old_candidate["schema_version"] = "1.0.0"
        old_candidate.pop("support_route_contract")
        self.assertTrue(schema_errors(old_candidate, "candidate-typography-measurement.schema.json"))
        old_plan = deepcopy(self.plan)
        old_plan["schema_version"] = "1.0.0"
        old_plan.pop("support_route_contract")
        self.assertTrue(schema_errors(old_plan, "slot-capacity-plan.schema.json"))
        old_assignment = deepcopy(self.assignment)
        old_assignment["schema_version"] = "2.0.0"
        for fragment in old_assignment["fragments"]:
            fragment.pop("destination_placement_role")
        self.assertTrue(schema_errors(old_assignment, "resolved-fragment-assignment.schema.json"))

    def test_core_has_no_paper_section_visual_or_text_special_case(self):
        source = (BACKEND / "slot_capacity_v2.py").read_text(encoding="utf-8").lower()
        forbidden = [r"\breact\b", r"poster-sec-", r"poster-subsec-", r"fig-\d", r"tbl-\d", r"reason only", r"act only"]
        for pattern in forbidden:
            with self.subTest(pattern=pattern):
                self.assertIsNone(re.search(pattern, source))
        network_tokens = ("requests", "httpx", "openai", "anthropic", "urlopen", "socket")
        self.assertFalse(any(re.search(rf"\b{token}\b", source) for token in network_tokens))

    def test_phase2_output_has_no_runtime_render_preview_or_module5_artifacts(self):
        forbidden = {
            "runtime_template.svg", "runtime_template_record.json", "poster_flow.svg",
            "flow_render_manifest.json", "flow_render_report.json", "poster_flow_preview.png",
            "poster_flow_preview_highres.png", "revision_plan.json",
        }
        self.assertFalse(forbidden & {item.name for item in OUTPUT.iterdir()})
        self.assertFalse(self.gate["scope"]["runtime_template_compiler_invoked"])
        self.assertFalse(self.gate["scope"]["renderer_invoked"])
        self.assertFalse(self.gate["scope"]["preview_invoked"])
        self.assertFalse(self.gate["scope"]["module5_invoked"])


if __name__ == "__main__":
    unittest.main()
