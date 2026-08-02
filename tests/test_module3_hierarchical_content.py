from __future__ import annotations

import copy
import json
from pathlib import Path
import tempfile
import unittest

from module3.common import file_sha256, load_json_object
from module3.flow_rich import CONTENT_SCHEMA_VERSION as LEGACY_CONTENT_VERSION
from module3.flow_rich import NARRATIVE_SCHEMA_VERSION as LEGACY_NARRATIVE_VERSION
from module3.flow_rich import PROFILE as LEGACY_PROFILE
from module3.flow_rich.examples.resnet_hierarchical import content_response, narrative_response
from module3.flow_rich.hierarchical import OUTPUT_FILENAMES, build_resnet_fixture
from module3.flow_rich.hierarchical_common import (
    ASSETS_SCHEMA_VERSION,
    CONTENT_SCHEMA,
    CONTENT_SCHEMA_VERSION,
    COVERAGE_SCHEMA_VERSION,
    MACRO_TYPES,
    NARRATIVE_SCHEMA,
    NARRATIVE_SCHEMA_VERSION,
    PRIMITIVE_TYPES,
    PROFILE,
    SPEC_SCHEMA_VERSION,
    load_schema,
)
from module3.flow_rich.hierarchical_validation import validate_content_payload, validate_narrative_payload


ROOT = Path(__file__).resolve().parents[1]
SEMANTIC_PATH = ROOT / "evaluation/svg-flow-content-rich/resnet/semantic_representation.eval.json"
OUTPUT_DIR = ROOT / "evaluation/svg-flow-hierarchical-v1/resnet/module3"


class HierarchicalContractsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.semantic = load_json_object(SEMANTIC_PATH)

    def _content_report(self, value=None, semantic=None, narrative=None):
        return validate_content_payload(value or content_response(), semantic=semantic or self.semantic, narrative=narrative or narrative_response())

    def test_schema_versions_and_union(self):
        self.assertEqual((NARRATIVE_SCHEMA_VERSION, CONTENT_SCHEMA_VERSION, SPEC_SCHEMA_VERSION, ASSETS_SCHEMA_VERSION, COVERAGE_SCHEMA_VERSION), ("4.0.0", "5.0.0", "3.0.0", "1.1.0", "2.0.0"))
        self.assertEqual(load_schema(NARRATIVE_SCHEMA)["properties"]["schema_version"]["const"], "4.0.0")
        primitive = load_schema(CONTENT_SCHEMA)["$defs"]["primitive"]
        self.assertEqual(len(primitive["oneOf"]), 14)
        self.assertEqual(len(PRIMITIVE_TYPES), 14)

    def test_macro_taxonomy_count_titles_and_expected_resnet_hierarchy(self):
        value = narrative_response()
        report = validate_narrative_payload(value, semantic=self.semantic)
        self.assertTrue(report["valid"], report)
        self.assertEqual([s["title_intent"] for s in value["macro_sections"]], ["Background", "Method", "Experiments & Results", "Discussion"])
        self.assertTrue(all(s["macro_type"] in MACRO_TYPES for s in value["macro_sections"]))
        self.assertEqual([[sub["title_intent"] for sub in value["subsections"] if sub["parent_section_id"] == section["section_id"]] for section in value["macro_sections"]], [["At a Glance", "The Degradation Problem"], ["Residual Formulation", "Why It Works", "Shortcut Design", "Residual Block"], ["Optimization", "ImageNet Benchmarks", "Result Interpretation", "Transferability"], ["Scope & Limitation", "Takeaway"]])

    def test_rejects_too_few_macros(self):
        value = narrative_response()
        value["macro_sections"] = value["macro_sections"][:3]
        self.assertFalse(validate_narrative_payload(value, semantic=self.semantic)["valid"])

    def test_rejects_prohibited_macro_title(self):
        value = narrative_response()
        value["macro_sections"][0]["title_intent"] = "Why It Works"
        codes = {item["code"] for item in validate_narrative_payload(value, semantic=self.semantic)["errors"]}
        self.assertIn("PROHIBITED_MACRO_TITLE", codes)

    def test_rejects_unsupported_conclusion(self):
        value = narrative_response()
        value["macro_sections"][3]["macro_type"] = "conclusion"
        value["macro_sections"][3]["title_intent"] = "Conclusion"
        codes = {item["code"] for item in validate_narrative_payload(value, semantic=self.semantic)["errors"]}
        self.assertIn("UNSUPPORTED_CONCLUSION", codes)

    def test_subsection_schema_is_required(self):
        value = content_response()
        del value["macro_sections"][0]["subsections"][0]["purpose"]
        self.assertFalse(self._content_report(value)["valid"])

    def test_rejects_unknown_primitive_discriminator(self):
        value = content_response()
        primitive = value["macro_sections"][0]["subsections"][0]["primitives"][0]
        primitive["primitive_type"] = primitive["presentation_type"] = "long_prose"
        self.assertFalse(self._content_report(value)["valid"])

    def test_atomic_grounding_for_bullets_and_steps(self):
        value = content_response()
        bullet = value["macro_sections"][0]["subsections"][0]["primitives"][0]["payload"]["items"][0]
        bullet["grounding"]["semantic_field_lineage"] = []
        codes = {item["code"] for item in self._content_report(value)["errors"]}
        self.assertIn("ATOMIC_GROUNDING_MISSING", codes)

    def test_bullet_count_and_length(self):
        value = content_response()
        items = value["macro_sections"][1]["subsections"][1]["primitives"][0]["payload"]["items"]
        items.pop()
        items[0]["text"] = "Too short."
        codes = {item["code"] for item in self._content_report(value)["errors"]}
        self.assertIn("BULLET_COUNT", codes)
        self.assertIn("BULLET_LENGTH", codes)

    def test_rejects_three_sentence_prose(self):
        value = content_response()
        value["macro_sections"][0]["subsections"][1]["primitives"][0]["payload"]["text"] = "One grounded sentence. A second grounded sentence. A third grounded sentence."
        codes = {item["code"] for item in self._content_report(value)["errors"]}
        self.assertIn("ABSTRACT_STYLE_PROSE", codes)

    def test_at_a_glance_structure(self):
        value = content_response()
        value["macro_sections"][0]["subsections"][0]["primitives"][0]["payload"]["items"][1]["label"] = "Summary"
        codes = {item["code"] for item in self._content_report(value)["errors"]}
        self.assertIn("AT_A_GLANCE_STRUCTURE", codes)

    def test_equation_requires_exact_source(self):
        value = content_response()
        primitive = value["macro_sections"][0]["subsections"][0]["primitives"][0]
        primitive["primitive_type"] = primitive["presentation_type"] = "equation_callout"
        primitive["payload"] = {"equation": "F(x)+x", "interpretation": "An unsupported reconstructed formula.", "symbol_notes": [], "equation_source_lineage": "semantic_representation#/metadata/title"}
        codes = {item["code"] for item in self._content_report(value)["errors"]}
        self.assertIn("UNSUPPORTED_EQUATION", codes)

    def test_key_number_requires_evidence(self):
        value = content_response()
        primitive = value["macro_sections"][0]["subsections"][0]["primitives"][0]
        primitive["primitive_type"] = primitive["presentation_type"] = "key_number"
        primitive["payload"] = {"exact_value": "3.57", "unit": "%", "label": "error", "comparison_context": None, "evidence_id": "evd-9999"}
        primitive["grounding"]["evidence_ids"] = []
        codes = {item["code"] for item in self._content_report(value)["errors"]}
        self.assertIn("UNSUPPORTED_KEY_NUMBER", codes)

    def test_compact_table_cells_must_match(self):
        value = content_response()
        primitive = value["macro_sections"][0]["subsections"][0]["primitives"][0]
        primitive["primitive_type"] = primitive["presentation_type"] = "compact_table"
        primitive["payload"] = {"table_source_id": "tbl-0003", "columns": ["model"], "rows": [{"row_index": 0, "cells": [{"column_index": 0, "value": "invented", "source_cell_pointer": "semantic_representation#/content_elements/15/source_payload/content/0/0"}]}]}
        codes = {item["code"] for item in self._content_report(value)["errors"]}
        self.assertIn("TABLE_CELL_MISMATCH", codes)

    def test_visual_assignment_roles_and_hierarchy(self):
        value = narrative_response()
        value["visual_assignments"][0]["subsection_id"] = "poster-subsec-006"
        codes = {item["code"] for item in validate_narrative_payload(value, semantic=self.semantic)["errors"]}
        self.assertIn("VISUAL_HIERARCHY_MISMATCH", codes)

    def test_qualifier_preservation(self):
        semantic = copy.deepcopy(self.semantic)
        semantic["evidence_map"]["claims"][0]["statement"] = "Residual shortcuts may ease optimization."
        codes = {item["code"] for item in self._content_report(semantic=semantic)["errors"]}
        self.assertIn("QUALIFIER_DROPPED", codes)

    def test_limitation_requires_grounding(self):
        value = content_response()
        primitive = value["macro_sections"][3]["subsections"][0]["primitives"][0]
        primitive["primitive_type"] = primitive["presentation_type"] = "limitation_callout"
        primitive["payload"] = {"statement": "Unsupported limitation.", "scope": "All settings"}
        primitive["grounding"]["source_ids"] = []
        codes = {item["code"] for item in self._content_report(value)["errors"]}
        self.assertIn("UNSUPPORTED_LIMITATION", codes)

    def test_duplicate_primary_intent_rejected(self):
        value = content_response()
        primitive = value["macro_sections"][0]["subsections"][1]["primitives"][1]
        primitive["coverage_mode"] = "primary"
        codes = {item["code"] for item in self._content_report(value)["errors"]}
        self.assertIn("PRIMARY_INTENT_OWNER", codes)

    def test_duplicate_text_rejected(self):
        value = content_response()
        items = value["macro_sections"][0]["subsections"][0]["primitives"][0]["payload"]["items"]
        items[1]["text"] = items[0]["text"]
        codes = {item["code"] for item in self._content_report(value)["errors"]}
        self.assertIn("DUPLICATE_TEXT", codes)

    def test_high_similarity_warned(self):
        value = content_response()
        items = value["macro_sections"][0]["subsections"][0]["primitives"][0]["payload"]["items"]
        items[0]["text"] = "Deeper plain networks can suffer higher training error when network depth increases substantially."
        items[1]["text"] = "Deeper plain networks can suffer higher training error when network depth increases considerably."
        codes = {item["code"] for item in self._content_report(value)["warnings"]}
        self.assertIn("HIGH_TEXT_SIMILARITY", codes)

    def test_legacy_profile_contract_is_unchanged(self):
        self.assertEqual((LEGACY_PROFILE, LEGACY_NARRATIVE_VERSION, LEGACY_CONTENT_VERSION), ("svg_flow_rich", "3.0.0", "4.0.0"))


class ResNetHierarchicalRegressionTest(unittest.TestCase):
    def test_checked_in_artifacts_hash_chain_and_scope(self):
        for name in OUTPUT_FILENAMES:
            self.assertTrue((OUTPUT_DIR / name).is_file(), name)
        narrative = load_json_object(OUTPUT_DIR / "poster_narrative.flow.json")
        content = load_json_object(OUTPUT_DIR / "poster_content.flow.json")
        spec = load_json_object(OUTPUT_DIR / "poster_spec.flow.json")
        assets = load_json_object(OUTPUT_DIR / "poster_assets.flow.json")
        self.assertEqual(narrative["source"]["semantic_representation_sha256"], file_sha256(SEMANTIC_PATH))
        self.assertEqual(content["source"]["poster_narrative_sha256"], file_sha256(OUTPUT_DIR / "poster_narrative.flow.json"))
        self.assertEqual(spec["source"]["poster_content_sha256"], file_sha256(OUTPUT_DIR / "poster_content.flow.json"))
        self.assertEqual(assets["source"]["poster_spec_sha256"], file_sha256(OUTPUT_DIR / "poster_spec.flow.json"))
        self.assertEqual(spec["selected_template_id"], "method_heavy_v2")
        self.assertEqual(spec["selection_policy"], "locked_input_not_executed")
        self.assertEqual([a["source_id"] for a in assets["assets"]], ["fig-0001", "fig-0002", "fig-0004", "tbl-0003"])
        forbidden = {"template_selection.flow.json", "slot_assignment.flow.json", "fitted_poster_content.flow.json", "flow_layout.json", "flow_text_layout.json", "runtime_template", "poster_flow.svg", "poster_flow_preview.png"}
        self.assertFalse(any((OUTPUT_DIR / name).exists() for name in forbidden))

    def test_fresh_build_is_valid_and_non_overwriting(self):
        with tempfile.TemporaryDirectory() as temp:
            result = build_resnet_fixture(SEMANTIC_PATH, output_dir=Path(temp) / "module3", check_assets=False)
            self.assertTrue(result["content_report"]["valid"])
            self.assertEqual(result["content_report"]["counts"]["grounded_atomic_units"], result["content_report"]["counts"]["atomic_units"])
            with self.assertRaises(Exception):
                build_resnet_fixture(SEMANTIC_PATH, output_dir=Path(temp) / "module3", check_assets=False)


if __name__ == "__main__":
    unittest.main()
