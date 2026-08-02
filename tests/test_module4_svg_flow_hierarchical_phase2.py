"""Contracts and ResNet regression tests for hierarchical SVG Flow Phase 2."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from module4.experimental.svg_flow_backend.hierarchical_assignment import validate_hierarchical_assignment, validate_lossless_projection
from module4.experimental.svg_flow_backend.hierarchical_common import HierarchicalPhase2Error, file_sha256, load_hierarchical_template, load_json, load_phase1_inputs, write_json
from module4.experimental.svg_flow_backend.hierarchical_flow_layout import build_hierarchical_flow_layout, validate_hierarchical_flow_layout
from module4.experimental.svg_flow_backend.hierarchical_phase2 import run_phase2
from module4.experimental.svg_flow_backend.hierarchical_typography import measure_hierarchical_typography, place_hierarchical_text, validate_text_layout, validate_typography_measurement


ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "module4/experimental/svg_flow_backend"
TEMPLATE = BACKEND / "templates/method_heavy_v2"
MODULE3 = ROOT / "evaluation/svg-flow-hierarchical-v1/resnet/module3"
OUTPUT = ROOT / "evaluation/svg-flow-hierarchical-v1/resnet/module4-phase2"
BASELINE_MANIFEST = ROOT / "evaluation/baselines/svg-flow-content-rich-blue-v2-20260731T163904Z/baseline_manifest.json"
PREVIOUS_SELECTION = ROOT / "evaluation/svg-flow-content-rich/resnet/template_selection.flow.json"


class HierarchicalSVGFlowPhase2Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.paths, cls.module3 = load_phase1_inputs(MODULE3)
        cls.template = load_hierarchical_template(TEMPLATE / "template.svg", TEMPLATE / "template_manifest.json")
        cls.selection = load_json(OUTPUT / "template_selection.flow.json")
        cls.assignment = load_json(OUTPUT / "slot_assignment.flow.json")
        cls.fitted = load_json(OUTPUT / "fitted_poster_content.flow.json")
        cls.tokens = load_json(OUTPUT / "resolved_design_tokens.json")
        cls.measurement = load_json(OUTPUT / "flow_typography_measurement.json")
        cls.layout = load_json(OUTPUT / "flow_layout.json")
        cls.text_layout = load_json(OUTPUT / "flow_text_layout.json")

    @staticmethod
    def _codes(report):
        return {item["code"] for item in report["errors"]}

    def _assignment_report(self, value, *, template=None):
        return validate_hierarchical_assignment(value, template=template or self.template, content=self.module3["poster_content"], spec=self.module3["poster_spec"])

    def _layout_report(self, value):
        return validate_hierarchical_flow_layout(value, template=self.template, fitted=self.fitted, measurement=self.measurement)

    def test_resnet_phase2_artifact_chain_and_versions(self):
        expected = {
            "template_selection.flow.json": "2.0.0",
            "slot_assignment.flow.json": "4.0.0",
            "fitted_poster_content.flow.json": "3.0.0",
            "resolved_design_tokens.json": "1.0.0",
            "flow_typography_measurement.json": "1.0.0",
            "flow_layout.json": "2.0.0",
            "flow_text_layout.json": "2.0.0",
        }
        for name, version in expected.items():
            with self.subTest(name=name):
                self.assertEqual(load_json(OUTPUT / name)["schema_version"], version)
        gate = load_json(OUTPUT / "phase2_feasibility_report.json")
        self.assertEqual(gate["status"], "passed", gate)
        self.assertTrue(gate["checks"]["hash_chain_valid"])

    def test_template_selection_is_pinned_without_rescoring(self):
        self.assertEqual(self.selection["selected_template_id"], "method_heavy_v2")
        self.assertFalse(self.selection["migration"]["selection_changed"])
        self.assertFalse(self.selection["migration"]["scoring_executed"])
        self.assertFalse(self.selection["migration"]["selection_rationale_generated"])

    def test_four_macro_assignments_come_from_manifest_slots(self):
        mapping = {item["macro_section_id"]: item["target_slot_id"] for item in self.assignment["assignments"]}
        self.assertEqual(mapping, {"poster-sec-001": "overview-slot", "poster-sec-002": "method-hero-slot", "poster-sec-003": "evidence-interpretation-slot", "poster-sec-004": "limitation-slot"})
        declared = {item["slot_id"] for item in self.template.hierarchical_capabilities["slot_capabilities"]}
        self.assertTrue(set(mapping.values()) <= declared)
        self.assertTrue(self._assignment_report(self.assignment)["valid"])

    def test_assignment_rejects_unknowns_detachment_duplicates_and_capacity(self):
        mutations = []
        value = deepcopy(self.assignment); value["assignments"][0]["macro_section_id"] = "poster-sec-999"; mutations.append((value, "UNKNOWN_MACRO_SECTION"))
        value = deepcopy(self.assignment); value["assignments"][0]["target_slot_id"] = "missing-slot"; mutations.append((value, "UNKNOWN_SLOT"))
        value = deepcopy(self.assignment); value["assignments"][0]["subsection_ids"][0] = "poster-subsec-003"; mutations.append((value, "SUBSECTION_PARENT_OR_COVERAGE"))
        value = deepcopy(self.assignment); value["assignments"][1]["primitive_ids"].append(value["assignments"][0]["primitive_ids"][0]); mutations.append((value, "DUPLICATE_PRIMITIVE_ASSIGNMENT"))
        value = deepcopy(self.assignment); value["assignments"][1]["visual_source_ids"].append("fig-0001"); mutations.append((value, "DUPLICATE_VISUAL_ASSIGNMENT"))
        value = deepcopy(self.assignment); value["assignments"][0]["visual_source_ids"] = ["fig-0002"]; mutations.append((value, "VISUAL_ASSIGNMENT_CHANGED"))
        value = deepcopy(self.assignment); value["assignments"][0]["bbox"] = {"x": 0, "y": 0, "width": 1, "height": 1}; mutations.append((value, "FORBIDDEN_ASSIGNMENT_GEOMETRY"))
        for value, expected_code in mutations:
            with self.subTest(code=expected_code):
                self.assertIn(expected_code, self._codes(self._assignment_report(value)))
        semantic_mismatch = deepcopy(self.assignment); semantic_mismatch["assignments"][0]["visual_source_ids"] = ["fig-0002"]
        self.assertIn("VISUAL_SEMANTIC_INCOMPATIBLE", self._codes(self._assignment_report(semantic_mismatch)))
        capabilities = deepcopy(self.template.hierarchical_capabilities)
        next(item for item in capabilities["slot_capabilities"] if item["slot_id"] == "method-hero-slot")["max_subsections_per_slot"] = 1
        constrained = replace(self.template, hierarchical_capabilities=capabilities)
        self.assertIn("SLOT_SUBSECTION_CAPACITY", self._codes(self._assignment_report(self.assignment, template=constrained)))

    def test_fitted_projection_is_exact_and_rejects_any_copy_change(self):
        report = validate_lossless_projection(self.fitted, assignment=self.assignment, content=self.module3["poster_content"], spec=self.module3["poster_spec"])
        self.assertTrue(report["valid"], report)
        self.assertEqual([item["macro_section"] for item in self.fitted["slot_projections"]], self.module3["poster_content"]["macro_sections"])
        for mutation in ("type", "grounding", "qualifier", "long_prose", "new_content"):
            value = deepcopy(self.fitted)
            primitive = value["slot_projections"][0]["macro_section"]["subsections"][0]["primitives"][0]
            if mutation == "type": primitive["primitive_type"] = "short_lede"
            elif mutation == "grounding": primitive["grounding"]["source_ids"] = []
            elif mutation == "qualifier": value["slot_projections"][2]["macro_section"]["subsections"][2]["primitives"][0]["payload"]["support_level"] = "proves"
            elif mutation == "long_prose": primitive["payload"] = {"text": "One sentence. Two sentences. Three sentences."}
            else: value["slot_projections"][0]["macro_section"]["subsections"][0]["primitives"].append(deepcopy(primitive))
            with self.subTest(mutation=mutation):
                self.assertFalse(validate_lossless_projection(value, assignment=self.assignment, content=self.module3["poster_content"], spec=self.module3["poster_spec"])["valid"])

    def test_phase1_hash_tampering_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary)
            for path in self.paths.values():
                (target / path.name).write_bytes(path.read_bytes())
            content_path = target / "poster_content.flow.json"
            content = load_json(content_path); content["poster_identity"]["display_title"] += " tampered"; write_json(content_path, content)
            with self.assertRaises(HierarchicalPhase2Error):
                load_phase1_inputs(target)

    def test_design_tokens_are_resolved_without_font_reduction(self):
        required = {"poster_title", "authors", "macro_section_title", "subsection_title", "inline_label", "short_lede", "body", "bullet", "numbered_step", "comparison_label", "comparison_body", "example_box", "evidence_interpretation", "caption", "annotation", "takeaway"}
        self.assertEqual(set(self.tokens["text_roles"]), required)
        for role in self.tokens["text_roles"].values():
            self.assertFalse(role["compact_variant"]["font_reduction"])
            self.assertEqual(role["compact_variant"]["font_size_pt"], role["font_size_pt"])
        alignment = self.tokens["alignment_roles"]
        self.assertEqual((alignment["poster_title"]["alignment"], alignment["poster_title"]["text_anchor"]), ("center", "middle"))
        self.assertEqual((alignment["authors"]["alignment"], alignment["authors"]["text_anchor"]), ("center", "middle"))
        self.assertEqual((alignment["macro_section_title"]["alignment"], alignment["macro_section_title"]["text_anchor"], alignment["macro_section_title"]["alignment_source"]), ("center", "middle", "template_manifest"))
        self.assertEqual((alignment["subsection_title"]["alignment"], alignment["subsection_title"]["text_anchor"]), ("left", "start"))
        self.assertEqual((alignment["caption"]["alignment"], alignment["equation"]["alignment"], alignment["comparison_label"]["alignment"]), ("center", "center", "center"))
        self.assertEqual((alignment["equation_interpretation"]["alignment"], alignment["comparison_body"]["alignment"], alignment["table_label_column"]["alignment"]), ("left", "left", "left"))

    def test_typography_measures_header_hierarchy_and_all_resnet_primitives(self):
        report = validate_typography_measurement(self.measurement, fitted=self.fitted, tokens=self.tokens)
        self.assertTrue(report["feasible"], report)
        self.assertEqual(self.measurement["header"]["resolved_title_size_pt"], 96)
        self.assertEqual(self.measurement["header"]["resolved_author_size_pt"], 72)
        self.assertFalse(self.measurement["header"]["adaptive_strategy"]["paper_specific_branch"])
        self.assertEqual(len(self.measurement["macro_sections"]), 4)
        self.assertEqual(len(self.measurement["subsections"]), 12)
        self.assertEqual(len(self.measurement["primitives"]), 24)
        kinds = {item["primitive_type"] for item in self.measurement["primitives"]}
        self.assertTrue({"bullet_list", "numbered_steps", "comparison", "example_box", "evidence_interpretation", "figure_caption", "figure_annotation", "takeaway"} <= kinds)
        self.assertTrue(all("bbox" not in unit and "x" not in unit and "y" not in unit for unit in self.measurement["text_units"]))
        self.assertTrue(all(unit["font_size_pt"] >= unit["minimum_font_size_pt"] for unit in self.measurement["text_units"]))

    def test_typography_supports_double_macro_title_and_reports_infeasibility(self):
        with tempfile.TemporaryDirectory() as temporary:
            temp = Path(temporary)
            legacy_template = replace(self.template, hierarchical_geometry=deepcopy(self.tokens["geometry_variants"]["standard"]))
            fitted = deepcopy(self.fitted)
            fitted["slot_projections"][3]["macro_section"]["display_title"] = "Experiments, Benchmarks & Results"
            fitted_path = temp / "fitted.json"; tokens_path = temp / "tokens.json"
            write_json(fitted_path, fitted); write_json(tokens_path, self.tokens)
            measured, report = measure_hierarchical_typography(template=legacy_template, fitted=fitted, fitted_path=fitted_path, tokens=self.tokens, tokens_path=tokens_path, assets=self.module3["poster_assets"], assets_path=self.paths["poster_assets"], output_dir=temp)
            macro = next(item for item in measured["macro_sections"] if item["macro_section_id"] == "poster-sec-004")
            self.assertEqual(macro["line_count"], 2)
            self.assertTrue(report["feasible"], report)
            measurement_path = temp / "measurement.json"; write_json(measurement_path, measured)
            layout, layout_report = build_hierarchical_flow_layout(template=legacy_template, fitted=fitted, fitted_path=fitted_path, measurement=measured, measurement_path=measurement_path, tokens=self.tokens, tokens_path=tokens_path, output_dir=temp)
            self.assertFalse(layout_report["feasible"])
            self.assertIn("FLOW_GROUP_OVERFLOW", self._codes(layout_report))
            self.assertEqual(macro["line_count"], 2)
            fitted["slot_projections"][3]["macro_section"]["display_title"] = "X" * 2000
            write_json(fitted_path, fitted)
            measured, report = measure_hierarchical_typography(template=legacy_template, fitted=fitted, fitted_path=fitted_path, tokens=self.tokens, tokens_path=tokens_path, assets=self.module3["poster_assets"], assets_path=self.paths["poster_assets"], output_dir=temp)
            self.assertFalse(report["feasible"])
            self.assertTrue({"MACRO_HEADER_LINES", "MEASUREMENT_GLYPH_OVERFLOW"} & self._codes(report))

    def test_flow_layout_is_the_complete_geometry_truth(self):
        report = self._layout_report(self.layout)
        self.assertTrue(report["feasible"], report)
        required_types = {"Canvas", "Header", "Column", "TemplateSlot", "MacroSection", "MacroHeader", "MacroBody", "Subsection", "SubsectionHeader", "Primitive", "Visual", "Caption", "Annotation", "ComparisonItem", "ExampleBox", "FigureBundle", "TextRegion"}
        self.assertTrue(required_types <= {item["object_type"] for item in self.layout["objects"]})
        self.assertTrue(all({"id", "parent_id", "object_type", "bbox", "flow_order", "visibility", "geometry_source", "input_hash_references"} <= set(item) for item in self.layout["objects"]))
        self.assertEqual(self.layout["quality"]["collapsed_primitive_count"], 0)

    def test_vertical_reflow_gap_compression_and_bounds(self):
        right = next(item for item in self.layout["flow_groups"] if item["flow_group_id"] == "right-flow")
        self.assertEqual(right["resolved_gap"], 4)
        self.assertLessEqual(right["used_height"], right["available_height"])
        self.assertEqual(self.layout["quality"]["compact_slot_count"], 1)
        objects = {item["id"]: item for item in self.layout["objects"]}
        for subsection in self.fitted["slot_projections"][1]["macro_section"]["subsections"]:
            children = [objects[item["primitive_id"]] for item in subsection["primitives"]]
            self.assertEqual(children, sorted(children, key=lambda item: item["bbox"]["y"]))

    def test_figure_bundles_aspect_and_minimum_readability(self):
        objects = {item["id"]: item for item in self.layout["objects"]}
        bundles = [item for item in self.layout["objects"] if item["object_type"] == "FigureBundle"]
        self.assertEqual(len(bundles), 4)
        for bundle in bundles:
            members = [objects[item] for item in bundle["member_primitive_ids"]]
            self.assertEqual(members[0]["primitive_type"], "figure")
            self.assertIn("figure_caption", {item["primitive_type"] for item in members})
        for visual in [item for item in self.layout["objects"] if item["object_type"] == "Visual"]:
            self.assertGreaterEqual(visual["bbox"]["height"], visual["minimum_readable_height"])
            self.assertFalse(visual["crop"])
        tampered = deepcopy(self.layout)
        visual = next(item for item in tampered["objects"] if item["object_type"] == "Visual")
        visual["bbox"]["height"] = visual["minimum_readable_height"] - 1
        self.assertIn("FIGURE_MIN_READABLE_HEIGHT", self._codes(self._layout_report(tampered)))

    def test_layout_rejects_overlap_bounds_header_tamper_and_infeasible_height(self):
        tampered = deepcopy(self.layout)
        subsection = next(item for item in tampered["objects"] if item["object_type"] == "Subsection" and item["id"] == "poster-subsec-001")
        children = [item for item in tampered["objects"] if item["parent_id"] == subsection["id"] and item["object_type"] in {"SubsectionHeader", "Primitive"}]
        children[1]["bbox"]["y"] = children[0]["bbox"]["y"]
        self.assertIn("SIBLING_OVERLAP", self._codes(self._layout_report(tampered)))
        tampered = deepcopy(self.layout); next(item for item in tampered["objects"] if item["object_type"] == "MacroHeader")["bbox"]["height"] += 1
        self.assertIn("MACRO_HEADER_HEIGHT", self._codes(self._layout_report(tampered)))
        with tempfile.TemporaryDirectory() as temporary:
            temp = Path(temporary); measurement = deepcopy(self.measurement)
            record = next(item for item in measurement["primitives"] if item["primitive_type"] == "figure")
            record["standard_intrinsic_height"] += 1000; record["compact_intrinsic_height"] += 1000
            fitted_path = temp / "fitted.json"; measurement_path = temp / "measurement.json"; tokens_path = temp / "tokens.json"
            write_json(fitted_path, self.fitted); write_json(measurement_path, measurement); write_json(tokens_path, self.tokens)
            layout, report = build_hierarchical_flow_layout(template=self.template, fitted=self.fitted, fitted_path=fitted_path, measurement=measurement, measurement_path=measurement_path, tokens=self.tokens, tokens_path=tokens_path, output_dir=temp)
            self.assertEqual(layout["status"], "infeasible")
            self.assertIn("FLOW_GROUP_OVERFLOW", self._codes(report))

    def test_text_layout_preserves_measurement_baselines_and_final_bboxes(self):
        report = validate_text_layout(self.text_layout, layout=self.layout, measurement=self.measurement)
        self.assertTrue(report["feasible"], report)
        self.assertEqual(len(self.text_layout["text_blocks"]), len(self.measurement["text_units"]))
        objects = {item["id"]: item for item in self.layout["objects"]}
        for block in self.text_layout["text_blocks"]:
            self.assertEqual(block["bbox"], objects[block["layout_object_id"]]["bbox"])
            self.assertTrue(all("baseline_y" in line and "bbox" in line for line in block["line_boxes"]))
            self.assertFalse(block["overflow"])
        centered = [item for item in self.text_layout["text_blocks"] if item["text_role"] in {"poster_title", "authors", "macro_section_title"}]
        self.assertEqual(len(centered), 6)
        for block in centered:
            self.assertEqual((block["alignment"], block["text_anchor"]), ("center", "middle"))
            self.assertAlmostEqual(block["anchor_x"], block["container_bbox"]["x"] + block["container_bbox"]["width"] / 2)
            self.assertTrue(all(line["anchor_x"] == block["anchor_x"] and line["text_anchor"] == "middle" for line in block["line_boxes"]))
        for block in [item for item in self.text_layout["text_blocks"] if item["text_role"] in {"subsection_title", "bullet", "annotation"}]:
            self.assertEqual((block["alignment"], block["text_anchor"]), ("left", "start"))
            self.assertAlmostEqual(block["anchor_x"], block["container_bbox"]["x"] + block["padding_left"])
        self.assertTrue(all((item["alignment"], item["text_anchor"]) == ("center", "middle") for item in self.text_layout["text_blocks"] if item["text_role"] == "caption"))
        labels = [item for item in self.text_layout["text_blocks"] if item["text_role"] == "comparison_label"]
        bodies = [item for item in self.text_layout["text_blocks"] if item["text_role"] == "comparison_body"]
        self.assertTrue(all((item["alignment"], item["text_anchor"]) == ("center", "middle") for item in labels))
        self.assertTrue(all((item["alignment"], item["text_anchor"]) == ("left", "start") for item in bodies))

    def test_text_layout_rejects_tampered_measurement_and_overflow(self):
        measurement = deepcopy(self.measurement); measurement["text_units"][0]["wrapped_lines"][0] += " changed"
        self.assertIn("MEASUREMENT_PLACEMENT_CHANGED", self._codes(validate_text_layout(self.text_layout, layout=self.layout, measurement=measurement)))
        with tempfile.TemporaryDirectory() as temporary:
            temp = Path(temporary); layout = deepcopy(self.layout)
            geometry = next(item for item in layout["objects"] if item.get("measurement_id") == self.measurement["text_units"][0]["measurement_id"])
            geometry["bbox"]["height"] = 0.1
            layout_path = temp / "layout.json"; measurement_path = temp / "measurement.json"
            write_json(layout_path, layout); write_json(measurement_path, self.measurement)
            placed, report = place_hierarchical_text(layout=layout, layout_path=layout_path, measurement=self.measurement, measurement_path=measurement_path, output_dir=temp)
            self.assertEqual(placed["status"], "infeasible")
            self.assertIn("TEXT_PLACEMENT_OVERFLOW", self._codes(report))

    def test_text_layout_rejects_alignment_contract_tampering(self):
        mutations = []
        title = next(index for index, item in enumerate(self.text_layout["text_blocks"]) if item["text_role"] == "poster_title")
        authors = next(index for index, item in enumerate(self.text_layout["text_blocks"]) if item["text_role"] == "authors")
        macro = next(index for index, item in enumerate(self.text_layout["text_blocks"]) if item["text_role"] == "macro_section_title")
        subsection = next(index for index, item in enumerate(self.text_layout["text_blocks"]) if item["text_role"] == "subsection_title")
        value = deepcopy(self.text_layout); value["text_blocks"][title]["alignment"] = "left"; value["text_blocks"][title]["text_anchor"] = "start"; mutations.append((value, "TITLE_ALIGNMENT"))
        value = deepcopy(self.text_layout); value["text_blocks"][authors]["anchor_x"] = value["text_blocks"][authors]["container_bbox"]["x"]; mutations.append((value, "TEXT_ANCHOR_GEOMETRY"))
        value = deepcopy(self.text_layout); value["text_blocks"][macro]["anchor_x"] += 1; mutations.append((value, "TEXT_ANCHOR_GEOMETRY"))
        value = deepcopy(self.text_layout); value["text_blocks"][subsection]["alignment"] = "center"; value["text_blocks"][subsection]["text_anchor"] = "middle"; mutations.append((value, "SUBSECTION_ALIGNMENT"))
        value = deepcopy(self.text_layout); value["text_blocks"][macro]["line_boxes"][0]["anchor_x"] += 1; mutations.append((value, "TEXT_LINE_ALIGNMENT"))
        for value, code in mutations:
            with self.subTest(code=code):
                self.assertIn(code, self._codes(validate_text_layout(value, layout=self.layout, measurement=self.measurement)))

        measurement = deepcopy(self.measurement)
        macro_unit = next(item for item in measurement["text_units"] if item["text_role"] == "macro_section_title")
        macro_unit["alignment_source"] = "component_default"
        self.assertIn("ALIGNMENT_CONTRACT_NOT_CONSUMED", self._codes(validate_typography_measurement(measurement, fitted=self.fitted, tokens=self.tokens)))
        self.assertIn("MANIFEST_ALIGNMENT_NOT_CONSUMED", self._codes(validate_typography_measurement(measurement, fitted=self.fitted, tokens=self.tokens)))

    def test_component_specific_equation_alignment_is_placed(self):
        with tempfile.TemporaryDirectory() as temporary:
            temp = Path(temporary)
            equation = deepcopy(next(item for item in self.measurement["text_units"] if item["text_role"] == "body"))
            interpretation = deepcopy(equation)
            equation.update({"measurement_id": "measure-equation", "parent_id": "primitive-equation", "alignment_role": "equation", "resolved_alignment": "center", "text_anchor": "middle", "padding_policy": "layout_text_region", "padding_left": 0.0, "padding_right": 0.0, "alignment_source": "resolved_design_token"})
            interpretation.update({"measurement_id": "measure-equation-interpretation", "parent_id": "primitive-equation", "alignment_role": "equation_interpretation", "resolved_alignment": "left", "text_anchor": "start", "padding_policy": "layout_text_region_already_inset", "padding_left": 0.0, "padding_right": 0.0, "alignment_source": "resolved_design_token"})
            measurement = {"text_units": [equation, interpretation]}
            region_width = max(equation["intrinsic_width"], interpretation["intrinsic_width"]) + 2.0
            layout = {"document_id": self.layout["document_id"], "status": "feasible", "objects": [
                {"id": "text-region-measure-equation", "measurement_id": "measure-equation", "bbox": {"x": 10.0, "y": 20.0, "width": region_width, "height": equation["intrinsic_height"]}},
                {"id": "text-region-measure-equation-interpretation", "measurement_id": "measure-equation-interpretation", "bbox": {"x": 10.0, "y": 40.0, "width": region_width, "height": interpretation["intrinsic_height"]}},
            ]}
            layout_path = temp / "layout.json"; measurement_path = temp / "measurement.json"
            write_json(layout_path, layout); write_json(measurement_path, measurement)
            placed, report = place_hierarchical_text(layout=layout, layout_path=layout_path, measurement=measurement, measurement_path=measurement_path, output_dir=temp)
            self.assertTrue(report["feasible"], report)
            equation_block, interpretation_block = placed["text_blocks"]
            self.assertEqual((equation_block["alignment"], equation_block["text_anchor"]), ("center", "middle"))
            self.assertAlmostEqual(equation_block["anchor_x"], 10.0 + region_width / 2.0, places=3)
            self.assertEqual((interpretation_block["alignment"], interpretation_block["text_anchor"], interpretation_block["anchor_x"]), ("left", "start", 10.0))

    def test_family_contract_upgrade_routes_dense_resnet_to_structured_infeasibility(self):
        phase1_hashes = {name: file_sha256(path) for name, path in self.paths.items()}
        with tempfile.TemporaryDirectory() as temporary:
            report = run_phase2(module3_dir=MODULE3, output_dir=Path(temporary), template_svg=TEMPLATE / "template.svg", template_manifest=TEMPLATE / "template_manifest.json", previous_selection=PREVIOUS_SELECTION, baseline_manifest=BASELINE_MANIFEST)
            self.assertEqual(report["status"], "failed", report)
            self.assertTrue(report["checks"]["hash_chain_valid"], report)
            layout = load_json(Path(temporary) / "flow_layout.json")
            self.assertEqual(layout["status"], "infeasible")
            self.assertTrue({"SLOT_MAX_HEIGHT_OVERFLOW", "FLOW_GROUP_OVERFLOW"} <= {item["code"] for item in layout["issues"]})
            layout_validation = load_json(Path(temporary) / "flow_layout_validation_report.json")
            self.assertTrue(layout_validation["checks"]["primitive_insets"], layout_validation)
            self.assertFalse(load_json(Path(temporary) / "flow_typography_measurement.json")["quality"]["font_reduction_below_minimum"])
            self.assertFalse(any(Path(temporary).glob("*.svg")))
            self.assertFalse(any(Path(temporary).glob("*.png")))
        self.assertEqual(phase1_hashes, {name: file_sha256(path) for name, path in self.paths.items()})

    def test_baseline_source_svgs_and_phase_boundary_are_unchanged(self):
        baseline = load_json(BASELINE_MANIFEST)
        for paper, record in baseline["source_templates"].items():
            with self.subTest(paper=paper):
                self.assertEqual(file_sha256(ROOT / record["template_svg_path"]), record["template_svg_sha256"])
        # Hierarchical capabilities are a permitted manifest-only extension. The
        # frozen baseline records remain immutable; source SVG bytes remain the
        # visual-template contract.
        for template_id in ("central_hero_v2", "method_heavy_v2"):
            parsed = load_hierarchical_template(
                BACKEND / "templates" / template_id / "template.svg",
                BACKEND / "templates" / template_id / "template_manifest.json",
            )
            self.assertTrue(parsed.hierarchical_capabilities["slot_capabilities"])
            self.assertTrue(parsed.hierarchical_geometry)
            self.assertTrue(parsed.design_tokens)
        forbidden = {"runtime_template.svg", "runtime_template_record.json", "scaffold_instance.svg", "poster_flow.svg", "flow_render_manifest.json", "flow_render_report.json", "poster_flow_preview.png"}
        self.assertFalse(forbidden & {path.name for path in OUTPUT.rglob("*") if path.is_file()})

    def test_current_backend_and_external_api_boundaries(self):
        current_diff = subprocess.run(["git", "diff", "--quiet", "--", "module4", ":(exclude)module4/experimental/svg_flow_backend/**"], cwd=ROOT, check=False)
        self.assertEqual(current_diff.returncode, 0)
        phase2_sources = [BACKEND / name for name in ("hierarchical_common.py", "hierarchical_assignment.py", "hierarchical_typography.py", "hierarchical_flow_layout.py", "hierarchical_phase2.py")]
        forbidden_calls = ("requests.", "httpx.", "urlopen(", "openai.", "anthropic.")
        for path in phase2_sources:
            source = path.read_text(encoding="utf-8")
            with self.subTest(path=path.name):
                self.assertFalse(any(marker in source for marker in forbidden_calls))


if __name__ == "__main__":
    unittest.main()
