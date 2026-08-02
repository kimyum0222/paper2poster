"""Skill-level contracts for the hierarchical blue-v2 template family."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from module4.experimental.svg_flow_backend.hierarchical_common import file_sha256, load_hierarchical_template, load_json, write_json
from module4.experimental.svg_flow_backend.hierarchical_flow_layout import build_hierarchical_flow_layout
from module4.experimental.svg_flow_backend.hierarchical_renderer import _render_text
from module4.experimental.svg_flow_backend.hierarchical_typography import measure_hierarchical_typography, place_hierarchical_text, resolve_design_tokens, validate_typography_measurement
from module4.experimental.svg_flow_backend.template_parser import parse_template


ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "module4/experimental/svg_flow_backend"
TEMPLATES = BACKEND / "templates"
CONTRACT = TEMPLATES / "blue_v2_hierarchical_design_contract.json"
RESNET_MODULE3 = ROOT / "evaluation/svg-flow-hierarchical-v1/resnet/module3"
RESNET_PHASE2 = ROOT / "evaluation/svg-flow-hierarchical-v1/resnet/module4-phase2"
SOURCE_HASHES = {
    "central_hero_v2": "b2210d428646991700446e29edc85072641024544e4951876ca6e68b96cfc63e",
    "method_heavy_v2": "186ac28b731fd13b70c6a1cac928a91a93c37476a6b83710d5a0d63f91e59b8a",
    "result_heavy_v2": "0d8ba2d39cbd0985295242b60fe9ba7e841929e546b7bd862159a8cafed1d108",
}


class BlueFamilyDesignContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.contract = load_json(CONTRACT)
        cls.templates = {
            name: parse_template(TEMPLATES / name / "template.svg", TEMPLATES / name / "template_manifest.json")
            for name in SOURCE_HASHES
        }
        cls.method = load_hierarchical_template(
            TEMPLATES / "method_heavy_v2/template.svg",
            TEMPLATES / "method_heavy_v2/template_manifest.json",
        )

    def test_three_blue_templates_share_one_hash_locked_contract_without_svg_changes(self):
        contract_hash = file_sha256(CONTRACT)
        for name, expected_svg_hash in SOURCE_HASHES.items():
            template = self.templates[name]
            with self.subTest(template=name):
                self.assertEqual(file_sha256(TEMPLATES / name / "template.svg"), expected_svg_hash)
                self.assertEqual(template.blue_family_design_contract["sha256"], contract_hash)
                self.assertEqual(template.blue_family_design_contract["contract_version"], "2.0.0")
                self.assertEqual(template.design_tokens, self.contract["design_tokens"])
                self.assertEqual(template.hierarchical_geometry, self.contract["hierarchical_geometry"])

    def test_central_hero_manifest_declares_capabilities_without_inline_visual_overrides(self):
        manifest = load_json(TEMPLATES / "central_hero_v2/template_manifest.json")
        self.assertEqual(manifest["blue_family_design_contract"]["contract_version"], "2.0.0")
        self.assertNotIn("design_tokens", manifest)
        self.assertNotIn("hierarchical_geometry", manifest)
        self.assertTrue(manifest["hierarchical_capabilities"]["slot_capabilities"])
        self.assertTrue(manifest["flow_groups"])

    def test_subsection_body_and_color_hierarchy_are_template_owned(self):
        tokens = self.contract["design_tokens"]
        roles = tokens["text_roles"]
        colors = tokens["color_roles"]
        self.assertEqual((roles["subsection_title"]["font_size_pt"], roles["subsection_title"]["font_weight_role"]), (34, "bold"))
        self.assertGreater(roles["subsection_title"]["font_size_pt"], roles["body"]["font_size_pt"])
        self.assertGreaterEqual(roles["body"]["font_size_pt"], 26)
        self.assertGreaterEqual(roles["body"]["line_height_ratio"], 1.28)
        self.assertEqual(colors["subsection_accent"], "#244f88")
        self.assertEqual(colors["body_ink"], "#1f2933")
        self.assertNotEqual(colors["body_ink"], colors["subsection_accent"])
        self.assertEqual(tokens["text_color_roles"]["subsection_title"], "subsection_accent")
        for role in ("body", "bullet", "numbered_step", "comparison_body", "example_box_body", "evidence_interpretation", "takeaway"):
            self.assertEqual(tokens["text_color_roles"][role], "body_ink")

    def test_fixed_primitive_insets_cover_every_required_box_role(self):
        insets = self.contract["hierarchical_geometry"]["primitive_insets"]
        self.assertTrue(insets["fixed_in_compact_mode"])
        required = {"comparison", "example_box", "evidence_interpretation", "figure_caption", "figure_annotation", "compact_table", "takeaway", "limitation_callout"}
        self.assertTrue(required <= set(insets["by_primitive"]))
        for name in required:
            value = insets["by_primitive"][name]
            self.assertGreaterEqual(value["padding_left"], 2.5)
            self.assertGreaterEqual(value["padding_right"], 2.5)
            self.assertEqual(value["border_inset_policy"], "inside_painted_border")
        self.assertEqual(insets["comparison_cell"]["padding_left"], insets["comparison_cell"]["padding_right"])
        self.assertEqual(insets["table_cell"]["padding_left"], insets["table_cell"]["padding_right"])
        self.assertEqual(insets["table_adjacent_text"]["padding_left"], insets["table_adjacent_text"]["padding_right"])
        self.assertEqual(insets["by_primitive"]["comparison"]["column_gap"], 4)
        self.assertEqual(
            insets["painted_border_formula"]["text_x"],
            "bbox.x + stroke_width / 2 + padding_left",
        )

    def _measure_single_comparison(self, directory: Path):
        fitted = load_json(RESNET_PHASE2 / "fitted_poster_content.flow.json")
        projection = next(
            item for item in fitted["slot_projections"]
            if any(primitive["primitive_type"] == "comparison" for subsection in item["macro_section"]["subsections"] for primitive in subsection["primitives"])
        )
        subsection = next(
            item for item in projection["macro_section"]["subsections"]
            if any(primitive["primitive_type"] == "comparison" for primitive in item["primitives"])
        )
        comparison = next(item for item in subsection["primitives"] if item["primitive_type"] == "comparison")
        projection = deepcopy(projection)
        projection["macro_section"]["subsections"] = [{**deepcopy(subsection), "primitives": [deepcopy(comparison)]}]
        fitted = {**fitted, "slot_projections": [projection], "visual_assignments": []}
        assets = {"assets": []}
        fitted_path = directory / "fitted.json"; assets_path = directory / "assets.json"; tokens_path = directory / "tokens.json"
        write_json(fitted_path, fitted); write_json(assets_path, assets)
        tokens = resolve_design_tokens(template=self.method, document_id=fitted["document_id"], output_dir=directory)
        write_json(tokens_path, tokens)
        measurement, report = measure_hierarchical_typography(template=self.method, fitted=fitted, fitted_path=fitted_path, tokens=tokens, tokens_path=tokens_path, assets=assets, assets_path=assets_path, output_dir=directory)
        self.assertTrue(report["feasible"], report)
        return fitted, fitted_path, tokens, tokens_path, measurement

    def test_typography_consumes_color_roles_and_validator_rejects_tampering(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            fitted, _, tokens, _, measurement = self._measure_single_comparison(directory)
            self.assertEqual(tokens["schema_version"], "2.0.0")
            self.assertEqual(measurement["schema_version"], "2.0.0")
            subsection = next(item for item in measurement["text_units"] if item["text_role"] == "subsection_title")
            body = next(item for item in measurement["text_units"] if item["text_role"] == "comparison_body")
            self.assertEqual((subsection["font_size_pt"], subsection["font_weight"], subsection["resolved_color"]), (34, 700, "#244f88"))
            self.assertEqual(body["resolved_color"], "#1f2933")
            self.assertEqual(body["font_size_pt"], 25)
            self.assertEqual(body["font_family_role"], "sans_primary")
            self.assertEqual(body["requested_font_family"], "Arial Unicode MS")
            self.assertIn(body["resolved_font_family"], body["font_family_candidates"])
            self.assertIsInstance(body["font_fallback"], bool)
            self.assertTrue(body["font_family_css"])
            tampered = deepcopy(measurement)
            next(item for item in tampered["text_units"] if item["text_role"] == "comparison_body")["resolved_color"] = "#244f88"
            report = validate_typography_measurement(tampered, fitted=fitted, tokens=tokens)
            self.assertFalse(report["valid"])
            self.assertIn("COLOR_CONTRACT_NOT_CONSUMED", {item["code"] for item in report["errors"]})

    def test_comparison_border_and_text_use_equal_safe_insets(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            fitted, fitted_path, tokens, tokens_path, measurement = self._measure_single_comparison(directory)
            measurement_path = directory / "measurement.json"; write_json(measurement_path, measurement)
            layout, report = build_hierarchical_flow_layout(template=self.method, fitted=fitted, fitted_path=fitted_path, measurement=measurement, measurement_path=measurement_path, tokens=tokens, tokens_path=tokens_path, output_dir=directory)
            self.assertTrue(report["feasible"], report)
            self.assertEqual(layout["schema_version"], "3.0.0")
            layout_path = directory / "layout.json"; write_json(layout_path, layout)
            text_layout, text_report = place_hierarchical_text(layout=layout, layout_path=layout_path, measurement=measurement, measurement_path=measurement_path, output_dir=directory)
            self.assertTrue(text_report["feasible"], text_report)
            self.assertEqual(text_layout["schema_version"], "3.0.0")
            objects = {item["id"]: item for item in layout["objects"]}
            subsection = next(item for item in objects.values() if item["object_type"] == "Subsection")
            subsection_header = objects[f"subsection-header-{subsection['id']}"]
            first_primitive = min(
                (item for item in objects.values() if item.get("parent_id") == subsection["id"] and item["object_type"] == "Primitive"),
                key=lambda item: item["flow_order"],
            )
            self.assertAlmostEqual(
                first_primitive["bbox"]["y"] - subsection_header["bbox"]["y"] - subsection_header["bbox"]["height"],
                2.5, places=3,
            )
            subsection_title = next(item for item in objects.values() if item.get("parent_id") == subsection_header["id"])
            self.assertAlmostEqual(subsection_title["bbox"]["x"] - subsection_header["bbox"]["x"], 4.0, places=3)
            self.assertAlmostEqual(subsection_title["bbox"]["y"] - subsection_header["bbox"]["y"], 3.0, places=3)
            items = [item for item in objects.values() if item["object_type"] == "ComparisonItem"]
            self.assertEqual(len(items), 2)
            expected = self.contract["hierarchical_geometry"]["primitive_insets"]["comparison_cell"]
            self.assertEqual(len({item["bbox"]["width"] for item in items}), 1)
            self.assertEqual(len({item["bbox"]["height"] for item in items}), 1)
            for item in items:
                self.assertEqual(item["content_insets"], expected)
                children = [child for child in objects.values() if child.get("parent_id") == item["id"] and child["object_type"] == "TextRegion"]
                for child in children:
                    left = child["bbox"]["x"] - item["bbox"]["x"]
                    right = item["bbox"]["x"] + item["bbox"]["width"] - child["bbox"]["x"] - child["bbox"]["width"]
                    self.assertAlmostEqual(left, expected["stroke_width"] / 2 + expected["padding_left"], places=3)
                    self.assertAlmostEqual(right, expected["stroke_width"] / 2 + expected["padding_right"], places=3)
            role_by_measurement = {unit["measurement_id"]: unit["text_role"] for unit in measurement["text_units"]}
            labels = [child for item in items for child in objects.values() if child.get("parent_id") == item["id"] and role_by_measurement.get(child.get("measurement_id")) == "comparison_label"]
            bodies = [child for item in items for child in objects.values() if child.get("parent_id") == item["id"] and role_by_measurement.get(child.get("measurement_id")) == "comparison_body"]
            self.assertEqual(len({child["bbox"]["y"] for child in labels}), 1)
            self.assertEqual(len({child["bbox"]["y"] for child in bodies}), 1)
            fills = {block["text_role"]: block["typography"]["fill"] for block in text_layout["text_blocks"]}
            self.assertEqual(fills["subsection_title"], "#244f88")
            self.assertEqual(fills["comparison_body"], "#1f2933")
            body_block = next(block for block in text_layout["text_blocks"] if block["text_role"] == "comparison_body")
            placeholder = ET.Element("g", {"data-p2p-flow-order": "1"})
            _, rendered_ids = _render_text(
                placeholder=placeholder,
                block=body_block,
                atom=None,
                lineage={"macro_section_id": "", "subsection_id": "", "primitive_id": body_block["parent_id"], "slot_id": ""},
                primitive_bbox=None,
                color_roles=tokens["color_roles"],
            )
            rendered_lines = [item for item in placeholder.iter() if item.get("id") in rendered_ids and item.tag.rsplit("}", 1)[-1] == "text"]
            self.assertTrue(rendered_lines)
            self.assertEqual({item.get("fill") for item in rendered_lines}, {"#1f2933"})
            self.assertEqual({item.get("font-family") for item in rendered_lines}, {body_block["typography"]["font_family_css"]})

            broken = deepcopy(body_block)
            broken["typography"].pop("fill")
            with self.assertRaisesRegex(Exception, "lacks color metadata"):
                _render_text(
                    placeholder=ET.Element("g", {"data-p2p-flow-order": "1"}), block=broken, atom=None,
                    lineage={"macro_section_id": "", "subsection_id": "", "primitive_id": broken["parent_id"], "slot_id": ""},
                    primitive_bbox=None, color_roles=tokens["color_roles"],
                )

    def test_compact_table_cells_consume_directional_painted_border_insets(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            fitted = load_json(RESNET_PHASE2 / "fitted_poster_content.flow.json")
            projection = deepcopy(fitted["slot_projections"][0])
            subsection = deepcopy(projection["macro_section"]["subsections"][0])
            primitive = deepcopy(subsection["primitives"][0])
            primitive.update({
                "primitive_id": "primitive-contract-table", "primitive_type": "compact_table", "presentation_type": "compact_table",
                "payload": {
                    "table_source_id": "tbl-0001", "columns": ["Model", "Score"],
                    "rows": [
                        {"row_index": 0, "cells": [
                            {"column_index": 0, "value": "A", "source_cell_pointer": "semantic_representation#/content_elements/0/source_payload/content/0/0"},
                            {"column_index": 1, "value": "1.0", "source_cell_pointer": "semantic_representation#/content_elements/0/source_payload/content/0/1"},
                        ]},
                        {"row_index": 1, "cells": [
                            {"column_index": 0, "value": "B", "source_cell_pointer": "semantic_representation#/content_elements/0/source_payload/content/1/0"},
                            {"column_index": 1, "value": "2.0", "source_cell_pointer": "semantic_representation#/content_elements/0/source_payload/content/1/1"},
                        ]},
                    ],
                },
            })
            subsection["primitives"] = [primitive]
            projection["macro_section"]["subsections"] = [subsection]
            fitted = {**fitted, "slot_projections": [projection], "visual_assignments": []}
            fitted_path = directory / "fitted.json"; assets_path = directory / "assets.json"; tokens_path = directory / "tokens.json"
            write_json(fitted_path, fitted); write_json(assets_path, {"assets": []})
            tokens = resolve_design_tokens(template=self.method, document_id=fitted["document_id"], output_dir=directory); write_json(tokens_path, tokens)
            measurement, measurement_report = measure_hierarchical_typography(
                template=self.method, fitted=fitted, fitted_path=fitted_path, tokens=tokens, tokens_path=tokens_path,
                assets={"assets": []}, assets_path=assets_path, output_dir=directory,
            )
            self.assertTrue(measurement_report["feasible"], measurement_report)
            table_measurement = next(item for item in measurement["primitives"] if item["primitive_id"] == primitive["primitive_id"])
            expected_outer = self.contract["hierarchical_geometry"]["primitive_insets"]["by_primitive"]["compact_table"]
            expected_cell = self.contract["hierarchical_geometry"]["primitive_insets"]["table_cell"]
            self.assertEqual(table_measurement["standard_insets"], expected_outer)
            self.assertEqual(table_measurement["table_cell_insets"], expected_cell)
            measurement_path = directory / "measurement.json"; write_json(measurement_path, measurement)
            layout, layout_report = build_hierarchical_flow_layout(
                template=self.method, fitted=fitted, fitted_path=fitted_path, measurement=measurement,
                measurement_path=measurement_path, tokens=tokens, tokens_path=tokens_path, output_dir=directory,
            )
            self.assertTrue(layout_report["feasible"], layout_report)
            objects = {item["id"]: item for item in layout["objects"]}
            cells = [item for item in objects.values() if item["object_type"] == "TableCell"]
            self.assertEqual(len(cells), 6)
            self.assertEqual(len({item["bbox"]["width"] for item in cells}), 1)
            for cell in cells:
                self.assertEqual(cell["content_insets"], expected_cell)
                text_region = next(item for item in objects.values() if item.get("parent_id") == cell["id"])
                left = text_region["bbox"]["x"] - cell["bbox"]["x"]
                right = cell["bbox"]["x"] + cell["bbox"]["width"] - text_region["bbox"]["x"] - text_region["bbox"]["width"]
                self.assertAlmostEqual(left, expected_cell["stroke_width"] / 2 + expected_cell["padding_left"], places=3)
                self.assertAlmostEqual(right, expected_cell["stroke_width"] / 2 + expected_cell["padding_right"], places=3)
            layout_path = directory / "layout.json"; write_json(layout_path, layout)
            text_layout, text_report = place_hierarchical_text(layout=layout, layout_path=layout_path, measurement=measurement, measurement_path=measurement_path, output_dir=directory)
            self.assertTrue(text_report["feasible"], text_report)
            table_blocks = [item for item in text_layout["text_blocks"] if item["parent_id"] == primitive["primitive_id"]]
            self.assertEqual(len(table_blocks), 6)
            self.assertEqual([item["alignment"] for item in table_blocks[:2]], ["center", "center"])
            self.assertEqual([item["alignment"] for item in table_blocks[2:]], ["left", "center", "left", "center"])


if __name__ == "__main__":
    unittest.main()
