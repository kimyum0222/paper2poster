"""Generic A0 copy-compression contracts and ReAct integration fixture."""

from __future__ import annotations

from copy import deepcopy
import hashlib
from pathlib import Path
import tempfile
import unittest

from module3.common import load_validated_semantic
from module3.flow_rich.copy_compression import (
    _duplicates,
    _set_path,
    build_compact,
    validate_compression,
    visible_copy_units,
)
from module3.flow_rich.hierarchical_common import file_sha256, load_json_object


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "evaluation/svg-flow-hierarchical-v1/react/module3"
PLAN = ROOT / "evaluation/svg-flow-hierarchical-v1/react/react_a0_concise_compression_plan.json"
PROFILE = ROOT / "module3/flow_rich/profiles/a0_concise_copy_profile.json"
COMPACT_OUTPUT = ROOT / "evaluation/svg-flow-hierarchical-v1/react/blue-contract-v2-copy-compact"


def _tree_hash(path: Path) -> str:
    digest = hashlib.sha256()
    for item in sorted((entry for entry in path.rglob("*") if entry.is_file()), key=lambda entry: entry.as_posix()):
        digest.update(item.relative_to(path).as_posix().encode())
        digest.update(b"\0")
        digest.update(item.read_bytes())
    return digest.hexdigest()


class PosterCopyCompressionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temporary = tempfile.TemporaryDirectory()
        cls.output = Path(cls.temporary.name) / "compact"
        build_compact(source_dir=SOURCE, compression_plan=PLAN, output_dir=cls.output, profile_path=PROFILE)
        cls.original = load_json_object(SOURCE / "poster_content.flow.json")
        cls.compact = load_json_object(cls.output / "poster_content.compact.flow.json")
        cls.narrative = load_json_object(SOURCE / "poster_narrative.flow.json")
        cls.plan = load_json_object(PLAN)
        cls.profile = load_json_object(PROFILE)
        semantic_path = (SOURCE / cls.original["source"]["semantic_representation_path"]).resolve()
        cls.semantic, _ = load_validated_semantic(semantic_path, check_source=True, check_assets=False)
        cls.semantic_hash = file_sha256(semantic_path)
        cls.narrative_hash = file_sha256(cls.output / "poster_narrative.flow.json")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temporary.cleanup()

    def _validate(self, compact, plan):
        return validate_compression(
            original=self.original, compact=compact, plan=plan, profile=self.profile,
            semantic=self.semantic, narrative=self.narrative,
            semantic_sha256=self.semantic_hash, narrative_sha256=self.narrative_hash,
        )

    def _replace(self, unit_id: str, text: str, *, assertion: tuple[str, bool] | None = None):
        compact = deepcopy(self.compact)
        unit = next(item for item in visible_copy_units(compact) if item["atomic_unit_id"] == unit_id)
        _set_path(compact, unit, text)
        plan = deepcopy(self.plan)
        record = next((item for item in plan["replacements"] if item["atomic_unit_id"] == unit_id), None)
        if record is None:
            record = {
                "atomic_unit_id": unit_id, "after_text": text,
                "removed_redundancy_categories": ["redundant_modifier"], "compression_status": "compressed",
                "semantic_assertions": {"core_relation_preserved": True, "entity_scope_preserved": True, "comparison_direction_preserved": True, "negation_preserved": True, "qualifier_preserved": True, "no_new_conclusion": True, "no_filler": True, "single_claim_preserved": True},
            }
            plan["replacements"].append(record)
        record["after_text"] = text
        if assertion:
            record["semantic_assertions"][assertion[0]] = assertion[1]
        return compact, plan

    def test_profile_budgets_and_compact_copy_rules(self):
        budgets = self.profile["budgets"]
        required = {"short_lede", "bullet_item", "numbered_step_title", "numbered_step_description", "comparison_label", "comparison_body", "example_box_body", "evidence_interpretation", "figure_caption", "figure_annotation", "takeaway"}
        self.assertTrue(required <= set(budgets))
        units = visible_copy_units(self.compact)
        for unit in units:
            with self.subTest(unit=unit["atomic_unit_id"]):
                self.assertLessEqual(len(unit["text"].split()), budgets[unit["role"]]["hard_max_words"])
        for section in self.compact["macro_sections"]:
            for subsection in section["subsections"]:
                for primitive in subsection["primitives"]:
                    if primitive["primitive_type"] == "bullet_list":
                        self.assertLessEqual(len(primitive["payload"]["items"]), 4)
                        self.assertGreaterEqual(len(primitive["payload"]["items"]), 2)

    def test_compact_build_preserves_hierarchy_visuals_and_selection(self):
        old_spec = load_json_object(SOURCE / "poster_spec.flow.json")
        new_spec = load_json_object(self.output / "poster_spec.compact.flow.json")
        self.assertEqual(old_spec["selected_template_id"], new_spec["selected_template_id"])
        self.assertEqual(old_spec["visual_assignments"], new_spec["visual_assignments"])
        old_shape = [(s["section_id"], [(sub["subsection_id"], [(p["primitive_id"], p["primitive_type"]) for p in sub["primitives"]]) for sub in s["subsections"]]) for s in self.original["macro_sections"]]
        new_shape = [(s["section_id"], [(sub["subsection_id"], [(p["primitive_id"], p["primitive_type"]) for p in sub["primitives"]]) for sub in s["subsections"]]) for s in self.compact["macro_sections"]]
        self.assertEqual(old_shape, new_shape)
        self.assertEqual(file_sha256(self.output / "poster_content.flow.json"), file_sha256(self.output / "poster_content.compact.flow.json"))

    def test_reports_pass_grounding_semantics_and_deduplication(self):
        for name in ("poster_copy_compression_report.json", "poster_copy_grounding_report.json", "poster_copy_deduplication_report.json", "poster_copy_semantic_preservation_report.json"):
            with self.subTest(report=name):
                self.assertTrue(load_json_object(self.output / name)["valid"])
        report = load_json_object(self.output / "poster_copy_compression_report.json")
        self.assertGreaterEqual(report["summary"]["body_reduction_ratio"], 0.15)
        self.assertLessEqual(report["summary"]["body_reduction_ratio"], 0.25)

    def test_unknown_source_and_grounding_rewrite_are_rejected(self):
        compact = deepcopy(self.compact)
        unit = next(item for item in visible_copy_units(compact) if item["role"] == "bullet_item")
        primitive = next(p for s in compact["macro_sections"] for sub in s["subsections"] for p in sub["primitives"] if p["primitive_id"] == unit["primitive_id"])
        primitive["payload"]["items"][0]["grounding"]["source_ids"] = ["unknown-source"]
        result = self._validate(compact, self.plan)
        self.assertFalse(result["grounding"]["valid"])
        self.assertTrue({"GROUNDING_CHANGED", "UNKNOWN_GROUNDING_ID"} & {item["code"] for item in result["errors"]})

    def test_numbers_qualifiers_negation_and_direction_are_rejected_when_changed(self):
        mutations = [
            ("primitive-0018:payload/text", "PaLM-541B prompting results on HotpotQA exact match and FEVER accuracy.", "numbers_preserved"),
            ("primitive-0003:payload/items/1/text", "In a closed loop, feedback updates later reasoning.", "qualifiers_preserved"),
            ("primitive-0013:payload/statement", "ReAct retains reasoning and retrieval failures; interleaving eliminates errors.", "negation_preserved"),
            ("primitive-0009:payload/items/1/statement", "ReAct hybrids match compared single-mode baselines under evaluated tasks and budgets.", "comparison_direction_preserved"),
        ]
        for unit_id, text, failed_check in mutations:
            with self.subTest(check=failed_check):
                compact, plan = self._replace(unit_id, text)
                result = self._validate(compact, plan)
                failures = [item.get("context", {}).get("failed_checks", []) for item in result["errors"] if item["code"] == "SEMANTIC_PRESERVATION_FAILED"]
                self.assertTrue(any(failed_check in values for values in failures), result["errors"])

    def test_unsupported_rewrite_new_conclusion_filler_and_truncation_are_rejected(self):
        cases = [
            ("primitive-0012:payload/items/1/text", "Quantum systems prove universal intelligence.", None, "lexical_lineage_signal"),
            ("primitive-0014:payload/text", next(item["after_text"] for item in self.plan["replacements"] if item["atomic_unit_id"] == "primitive-0014:payload/text"), ("no_new_conclusion", False), "agent_no_new_conclusion"),
            ("primitive-0005:payload/items/1/text", next(item["after_text"] for item in self.plan["replacements"] if item["atomic_unit_id"] == "primitive-0005:payload/items/1/text"), ("no_filler", False), "agent_no_filler"),
            ("primitive-0003:payload/items/0/text", "Prior work largely", None, "not_mechanical_truncation"),
        ]
        for unit_id, text, assertion, failed_check in cases:
            with self.subTest(check=failed_check):
                compact, plan = self._replace(unit_id, text, assertion=assertion)
                result = self._validate(compact, plan)
                failures = [item.get("context", {}).get("failed_checks", []) for item in result["errors"] if item["code"] == "SEMANTIC_PRESERVATION_FAILED"]
                self.assertTrue(any(failed_check in values for values in failures), result["errors"])

    def test_exact_duplicate_and_high_similarity_are_reported(self):
        report = _duplicates([
            {"atomic_unit_id": "a", "text": "one two three four"},
            {"atomic_unit_id": "b", "text": "one two three four"},
            {"atomic_unit_id": "c", "text": "one two three four five"},
        ])
        self.assertEqual(report["exact_duplicate_count"], 1)
        self.assertGreaterEqual(report["high_similarity_count"], 1)

    def test_primary_intent_and_cross_primitive_dedup_contract(self):
        report = load_json_object(self.output / "poster_copy_deduplication_report.json")
        self.assertTrue(report["intent_ownership"]["preserved"])
        self.assertEqual(report["after"]["exact_duplicate_count"], 0)
        categories = {category for item in report["cross_primitive_audit"] for category in item["categories"]}
        self.assertTrue({"summary_detail_overlap", "caption_interpretation_overlap", "result_takeaway_overlap"} <= categories)

    def test_build_does_not_modify_module4_or_use_paper_specific_code(self):
        before = _tree_hash(ROOT / "module4")
        with tempfile.TemporaryDirectory() as temporary:
            build_compact(source_dir=SOURCE, compression_plan=PLAN, output_dir=Path(temporary) / "compact", profile_path=PROFILE)
        self.assertEqual(before, _tree_hash(ROOT / "module4"))
        source = (ROOT / "module3/flow_rich/copy_compression.py").read_text(encoding="utf-8").casefold()
        for forbidden in (
            "reason only",
            "act only",
            "if react",
            "central_hero_v2",
            "requests",
            "httpx",
            "openai",
            "anthropic",
            "urlopen",
        ):
            self.assertNotIn(forbidden, source)

    def test_checked_in_compact_phase2_stops_at_infeasibility_without_render(self):
        gate = load_json_object(COMPACT_OUTPUT / "module4-phase2/phase2_feasibility_report.json")
        layout = load_json_object(COMPACT_OUTPUT / "module4-phase2/flow_layout.json")
        tokens = load_json_object(COMPACT_OUTPUT / "module4-phase2/resolved_design_tokens.json")
        measurement = load_json_object(COMPACT_OUTPUT / "module4-phase2/flow_typography_measurement.json")
        text_layout = load_json_object(COMPACT_OUTPUT / "module4-phase2/flow_text_layout.json")
        selection = load_json_object(COMPACT_OUTPUT / "module4-phase2/template_selection.flow.json")
        self.assertEqual(gate["status"], "failed")
        self.assertEqual(layout["status"], "infeasible")
        self.assertEqual((tokens["schema_version"], measurement["schema_version"], layout["schema_version"], text_layout["schema_version"]), ("2.0.0", "2.0.0", "3.0.0", "3.0.0"))
        self.assertEqual(selection["selected_template_id"], "central_hero_v2")
        self.assertFalse(selection["migration"]["selection_changed"])
        self.assertFalse(selection["migration"]["scoring_executed"])
        self.assertFalse(measurement["quality"]["font_reduction_below_minimum"])
        self.assertFalse(any(COMPACT_OUTPUT.rglob("runtime_template.svg")))
        self.assertFalse(any(COMPACT_OUTPUT.rglob("poster_flow.svg")))
        self.assertFalse(any(COMPACT_OUTPUT.rglob("*.png")))

    def test_frozen_blue_contract_source_svg_and_original_react_artifacts_are_unchanged(self):
        self.assertEqual(file_sha256(ROOT / "module4/experimental/svg_flow_backend/templates/blue_v2_hierarchical_design_contract.json"), "4fa2313bf7f18edb967b29411aa974c1c600c2c3a67cf3fced6f60db568751e4")
        self.assertEqual(file_sha256(ROOT / "module4/experimental/svg_flow_backend/templates/central_hero_v2/template.svg"), "b2210d428646991700446e29edc85072641024544e4951876ca6e68b96cfc63e")
        self.assertEqual(file_sha256(SOURCE / "poster_content.flow.json"), "84daf357d2b656dbe791d8c58315e34f7cb78af636e339a9aae17a152b257524")
        self.assertEqual(file_sha256(SOURCE / "visual_assignment_report.json"), "f9453499f59cdbbfaef2245cc64fa535fec034bc0c809060311a3860fbfb98ca")


if __name__ == "__main__":
    unittest.main()
