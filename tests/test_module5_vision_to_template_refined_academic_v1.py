from __future__ import annotations

import base64
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

from PIL import Image


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module3.common import load_json_object  # noqa: E402
from module5.experimental.visual_design_exploration_v0.common import (  # noqa: E402
    default_react_paths,
    file_sha256,
)
from module5.experimental.visual_design_exploration_v0.vision_to_template_refined_academic_v1 import (  # noqa: E402
    MOCKUP_PATH,
    OUTPUT_DIR,
    TEMPLATE_DIR,
    _image_records,
    _read_svg,
    run,
)


SVG = "{http://www.w3.org/2000/svg}"


class VisionToTemplateRefinedAcademicV1Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.report = run(OUTPUT_DIR)
        cls.geometry = load_json_object(OUTPUT_DIR / "template_geometry_spec.json")
        cls.mapping = load_json_object(OUTPUT_DIR / "content_to_refined_template_mapping.json")
        cls.capacity = load_json_object(OUTPUT_DIR / "slot_capacity_plan.json")
        cls.assignment = load_json_object(OUTPUT_DIR / "resolved_fragment_assignment.json")
        cls.layout = load_json_object(OUTPUT_DIR / "flow_layout.json")
        cls.text_layout = load_json_object(OUTPUT_DIR / "flow_text_layout.json")
        cls.fidelity = load_json_object(OUTPUT_DIR / "mockup_fidelity_report.json")
        cls.paths = default_react_paths()

    def test_required_template_family_and_output_files_exist(self) -> None:
        template_files = {
            "template.svg",
            "template_manifest.json",
            "design_contract.json",
            "primitive_style_policy.json",
            "icon_registry.json",
            "template_validation_report.json",
        }
        for filename in template_files:
            self.assertTrue((TEMPLATE_DIR / filename).is_file(), filename)

        output_files = template_files | {
            "template_geometry_spec.json",
            "content_to_refined_template_mapping.json",
            "slot_capacity_plan.json",
            "resolved_fragment_assignment.json",
            "flow_layout.json",
            "flow_text_layout.json",
            "runtime_template.svg",
            "poster_refined_academic_v1.svg",
            "full_validation_report.json",
            "direct_svg_preview.png",
            "original_vs_mockup_vs_new_svg.png",
            "mockup_fidelity_report.json",
            "summary.md",
        }
        for filename in output_files:
            self.assertTrue((OUTPUT_DIR / filename).is_file(), filename)

    def test_geometry_contract_has_required_regions_and_new_column_ratios(self) -> None:
        required_fields = {
            "object_id",
            "semantic_role",
            "parent",
            "normalized_bbox",
            "padding",
            "surface_role",
            "reading_order",
            "capacity_role",
            "permitted_content_types",
            "typography_role",
        }
        for region in self.geometry["regions"]:
            self.assertTrue(required_fields.issubset(region), region["object_id"])
            bbox = region["normalized_bbox"]
            self.assertGreaterEqual(bbox["x"], 0)
            self.assertGreaterEqual(bbox["y"], 0)
            self.assertLessEqual(bbox["x"] + bbox["width"], 1.0001)
            self.assertLessEqual(bbox["y"] + bbox["height"], 1.0001)

        ids = {region["object_id"] for region in self.geometry["regions"]}
        for required_group in self.geometry["required_region_coverage"].values():
            self.assertTrue(set(required_group).issubset(ids))

        ratios = self.geometry["column_system"]["width_ratios"]
        self.assertGreater(ratios["center"], ratios["left"])
        self.assertGreater(ratios["center"], ratios["right"])
        header = next(region for region in self.geometry["regions"] if region["object_id"] == "header")
        self.assertNotEqual(header["canonical_bbox"]["height"], 132)
        self.assertFalse(self.geometry["column_system"]["old_flow_layout_used_as_final_geometry"])

    def test_content_mapping_covers_every_formal_object_without_mockup_ocr(self) -> None:
        content = load_json_object(self.paths.content)
        old_text = load_json_object(self.paths.text_layout)
        assets = load_json_object(self.paths.assets)
        expected_ids = {"poster_identity.title", "poster_identity.authors"}
        for section in content["macro_sections"]:
            expected_ids.add(section["section_id"])
            for subsection in section["subsections"]:
                expected_ids.add(subsection["subsection_id"])
                for primitive in subsection["primitives"]:
                    expected_ids.add(primitive["primitive_id"])
        expected_ids.update(block["id"] for block in old_text["text_blocks"])
        expected_ids.update(asset["source_id"] for asset in assets["assets"])

        actual_ids = {record["formal_object_id"] for record in self.mapping["objects"]}
        self.assertEqual(actual_ids, expected_ids)
        self.assertTrue(self.mapping["coverage"]["all_formal_objects_mapped"])
        self.assertFalse(self.mapping["source_policy"]["mockup_ocr_performed"])
        self.assertFalse(self.mapping["source_policy"]["mockup_used_for_text_or_numbers"])
        self.assertTrue(self.mapping["parent_macro_lineage_preserved"])

    def test_reflow_pipeline_reports_all_required_stages(self) -> None:
        expected = [
            "Candidate Typography Measurement",
            "Slot Capacity Planning",
            "Fragment Assignment",
            "Fitted Projection",
            "Final Typography Measurement",
            "Flow Layout",
            "Flow Text Layout",
            "Feasibility Gate",
        ]
        self.assertEqual(
            [stage["stage_name"] for stage in self.capacity["pipeline_stages"]],
            expected,
        )
        self.assertTrue(all(stage["status"] == "passed" for stage in self.capacity["pipeline_stages"]))
        self.assertFalse(self.capacity["source"]["old_flow_layout_used_as_final_geometry"])
        self.assertFalse(self.capacity["source"]["old_flow_text_layout_used_as_final_geometry"])
        self.assertEqual(self.capacity["capacity_checks"]["overflow_count"], 0)

    def test_final_svg_uses_exact_official_text_and_assets(self) -> None:
        source_text = load_json_object(self.paths.text_layout)
        expected_lines = [
            line
            for block in source_text["text_blocks"]
            for line in block["lines"]
        ]
        root = _read_svg(OUTPUT_DIR / "poster_refined_academic_v1.svg")
        content_lines = [
            node.text or ""
            for node in root.iter(SVG + "text")
            if node.attrib.get("data-p2p-content-text") == "true"
        ]
        self.assertEqual(content_lines, expected_lines)

        decorative = [
            node.text or ""
            for node in root.iter(SVG + "text")
            if node.attrib.get("data-p2p-decorative-text") == "section-number"
        ]
        self.assertEqual(decorative, ["01", "02", "03", "04"])

        expected_assets = {
            asset["source_id"]: asset["asset_sha256"]
            for asset in load_json_object(self.paths.assets)["assets"]
        }
        actual_assets = {
            record["source_id"]: record["sha256"]
            for record in _image_records(root)
            if record["source_id"]
        }
        self.assertEqual(actual_assets, expected_assets)
        self.assertNotIn(file_sha256(MOCKUP_PATH), actual_assets.values())

    def test_mockup_is_not_embedded_as_full_poster_or_content_source(self) -> None:
        root = _read_svg(OUTPUT_DIR / "poster_refined_academic_v1.svg")
        final_text = (OUTPUT_DIR / "poster_refined_academic_v1.svg").read_text(encoding="utf-8")
        self.assertNotIn(file_sha256(MOCKUP_PATH), final_text)
        for record in _image_records(root):
            self.assertFalse(record["bbox"]["width"] > 1000 and record["bbox"]["height"] > 700)
            self.assertTrue(record["href_starts_with_data"])

        for node in root.iter(SVG + "image"):
            href = node.attrib.get("href", "")
            payload = base64.b64decode(href.split(",", 1)[1])
            self.assertNotEqual(file_sha256(MOCKUP_PATH), __import__("hashlib").sha256(payload).hexdigest())

    def test_new_layout_differs_from_old_flow_and_old_template_is_untouched(self) -> None:
        old_layout = load_json_object(self.paths.layout)
        old_visual = next(obj for obj in old_layout["objects"] if obj["id"] == "visual-primitive-0015")
        new_visual = next(obj for obj in self.layout["objects"] if obj["id"] == "visual-primitive-0015")
        self.assertNotEqual(new_visual["bbox"], old_visual["bbox"])
        self.assertFalse(self.layout["source"]["old_flow_layout_used_as_final_geometry"])
        self.assertFalse(self.layout["geometry_policy"]["module4_flow_layout_v4_reused_as_final"])

        lock = load_json_object(PROJECT_ROOT / "evaluation/svg-flow-visual-design-v0/react/input_bundle_lock.json")
        locked_template_hash = lock["locked_identity"]["source_template_sha256"]
        current_template_hash = file_sha256(PROJECT_ROOT / "module4/experimental/svg_flow_backend/templates/central_hero_v2/template.svg")
        self.assertEqual(current_template_hash, locked_template_hash)
        self.assertEqual(self.report["checks"]["poster_flow_svg_unmodified"]["status"], "passed")

    def test_direct_preview_gate_and_visual_comparison_are_real_svg_outputs(self) -> None:
        self.assertEqual(self.report["status"], "passed")
        self.assertEqual(self.report["checks"]["direct_svg_preview"]["status"], "passed")
        self.assertFalse(
            self.report["visual_comparison"]["old_exact_content_overlay_replay_used_as_new_svg_representation"]
        )
        with Image.open(OUTPUT_DIR / "direct_svg_preview.png") as preview:
            self.assertGreater(preview.width, 1000)
            self.assertGreater(preview.height, 700)
        with Image.open(OUTPUT_DIR / "original_vs_mockup_vs_new_svg.png") as comparison:
            self.assertGreater(comparison.width, preview.width)

    def test_template_svg_is_standalone_refined_academic_v1(self) -> None:
        root = ET.parse(TEMPLATE_DIR / "template.svg").getroot()
        self.assertEqual(root.attrib["data-p2p-template-id"], "refined_academic_v1")
        template_report = load_json_object(TEMPLATE_DIR / "template_validation_report.json")
        self.assertEqual(template_report["status"], "passed")
        final_svg = (OUTPUT_DIR / "poster_refined_academic_v1.svg").read_text(encoding="utf-8")
        self.assertNotIn("central_hero_v2", final_svg)
        self.assertNotIn("exact_content_overlay", final_svg)
        self.assertNotIn("pillow_scene_replay", final_svg)


if __name__ == "__main__":
    unittest.main()
