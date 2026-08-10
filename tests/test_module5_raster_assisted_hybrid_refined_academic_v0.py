from __future__ import annotations

import base64
import hashlib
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
from module5.experimental.visual_design_exploration_v0.raster_assisted_hybrid_refined_academic_v0 import (  # noqa: E402
    CANVAS_HEIGHT,
    CANVAS_WIDTH,
    MOCKUP_PATH,
    OUTPUT_DIR,
    run,
)


SVG = "{http://www.w3.org/2000/svg}"


class RasterAssistedHybridRefinedAcademicV0Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.report = run(OUTPUT_DIR)
        cls.region_map = load_json_object(OUTPUT_DIR / "mockup_region_map.json")
        cls.typography = load_json_object(OUTPUT_DIR / "mockup_typography_spec.json")
        cls.mapping = load_json_object(OUTPUT_DIR / "content_to_mockup_mapping.json")
        cls.text_layout = load_json_object(OUTPUT_DIR / "mockup_text_layout.json")
        cls.fit_report = load_json_object(OUTPUT_DIR / "content_fit_report.json")
        cls.manifest = load_json_object(OUTPUT_DIR / "hybrid_svg_manifest.json")
        cls.paths = default_react_paths()
        cls.svg_path = OUTPUT_DIR / "poster_refined_academic_hybrid.svg"
        cls.root = ET.parse(cls.svg_path).getroot()

    def test_required_outputs_exist(self) -> None:
        required = {
            "clean_design_plate.png",
            "mockup_region_map.json",
            "mockup_typography_spec.json",
            "content_to_mockup_mapping.json",
            "mockup_text_layout.json",
            "content_fit_report.json",
            "poster_refined_academic_hybrid.svg",
            "hybrid_svg_manifest.json",
            "hybrid_svg_validation_report.json",
            "hybrid_svg_direct_preview.png",
            "original_vs_mockup_vs_hybrid_svg.png",
            "summary.md",
        }
        for filename in required:
            self.assertTrue((OUTPUT_DIR / filename).is_file(), filename)

    def test_clean_plate_matches_canvas_and_is_not_full_mockup(self) -> None:
        with Image.open(OUTPUT_DIR / "clean_design_plate.png") as image:
            self.assertEqual(image.size, (CANVAS_WIDTH, CANVAS_HEIGHT))
        self.assertNotEqual(
            file_sha256(OUTPUT_DIR / "clean_design_plate.png"),
            file_sha256(MOCKUP_PATH),
        )
        provider = load_json_object(OUTPUT_DIR / "clean_plate_provider_result.json")
        self.assertEqual(provider["provider"]["provider_type"], "generative_visual_design_provider")
        self.assertEqual(provider["human_visual_inspection"]["status"], "passed")
        self.assertFalse(provider["human_visual_inspection"]["readable_paper_text_residual_observed"])
        self.assertFalse(provider["human_visual_inspection"]["scientific_figure_or_table_residual_observed"])

    def test_regions_are_mockup_derived_and_complete(self) -> None:
        required_fields = {
            "region_id",
            "semantic_role",
            "normalized_bbox",
            "absolute_target_bbox",
            "parent_region",
            "reading_order",
            "padding",
            "alignment",
            "content_source_type",
            "maximum_text_capacity",
        }
        self.assertGreaterEqual(self.region_map["region_count"], 40)
        ids = {region["region_id"] for region in self.region_map["regions"]}
        for region in self.region_map["regions"]:
            self.assertTrue(required_fields.issubset(region), region["region_id"])
            self.assertEqual(region["bbox_provenance"]["source"], "selected_mockup")
            self.assertFalse(region["bbox_provenance"]["old_flow_layout_coordinates_used"])
            bbox = region["normalized_bbox"]
            self.assertGreaterEqual(bbox["x"], 0)
            self.assertGreaterEqual(bbox["y"], 0)
            self.assertLessEqual(bbox["x"] + bbox["width"], 1.0001)
            self.assertLessEqual(bbox["y"] + bbox["height"], 1.0001)
        for group in self.region_map["required_region_coverage"].values():
            self.assertTrue(set(group).issubset(ids))
        self.assertFalse(self.region_map["source"]["old_flow_layout_used_as_coordinate_truth"])
        self.assertFalse(self.region_map["source"]["ocr_used"])

    def test_all_formal_content_is_mapped_and_fit(self) -> None:
        coverage = self.mapping["coverage"]
        self.assertTrue(coverage["all_formal_objects_mapped"])
        self.assertEqual(coverage["actual_mapping_count"], coverage["expected_mapping_count"])
        self.assertEqual(coverage["macro_section_count"], 4)
        self.assertEqual(coverage["subsection_count"], 14)
        self.assertEqual(coverage["primitive_count"], 20)
        self.assertEqual(coverage["text_block_count"], 56)
        self.assertEqual(coverage["asset_count"], 3)
        self.assertFalse(self.mapping["source_policy"]["mockup_ocr_performed"])
        self.assertTrue(self.fit_report["valid"])
        self.assertEqual(self.fit_report["overflow_count"], 0)
        self.assertTrue(self.fit_report["minimum_font_floor_respected"])
        self.assertTrue(all(not block["overflow"] for block in self.text_layout["text_blocks"]))

    def test_typography_uses_registered_font_and_formal_floors(self) -> None:
        registration = self.typography["font_registration"]
        self.assertTrue(registration["available"])
        self.assertEqual(registration["family"], "Arial Unicode MS")
        for role in self.typography["roles"].values():
            self.assertGreaterEqual(role["font_size_pt"], role["minimum_font_size_pt"])
        self.assertFalse(self.typography["source_policy"]["mockup_ocr_performed"])

    def test_svg_layer_order_and_exact_text(self) -> None:
        layer_ids = [
            child.attrib.get("id")
            for child in list(self.root)
            if child.tag == SVG + "g"
        ]
        self.assertEqual(
            layer_ids,
            [
                "hybrid-clean-design-layer",
                "hybrid-scientific-assets-layer",
                "hybrid-formal-text-layer",
                "hybrid-caption-annotation-layer",
                "hybrid-metadata-layer",
            ],
        )
        source_texts = [
            block["text"]
            for block in load_json_object(self.paths.render_manifest)["rendered_text"]
        ]
        layout_texts = [block["text"] for block in self.text_layout["text_blocks"]]
        self.assertEqual(layout_texts, source_texts)
        groups = {
            node.attrib["data-p2p-text-block-id"]: node
            for node in self.root.iter(SVG + "g")
            if "data-p2p-text-block-id" in node.attrib
        }
        reconstructed = []
        for block in self.text_layout["text_blocks"]:
            lines = [
                node.text or ""
                for node in groups[block["text_block_id"]].iter(SVG + "text")
                if node.attrib.get("data-p2p-content-text") == "true"
            ]
            reconstructed.append(" ".join(lines))
        self.assertEqual(reconstructed, source_texts)

    def test_only_clean_plate_is_full_canvas_and_assets_are_exact(self) -> None:
        image_nodes = list(self.root.iter(SVG + "image"))
        payloads = []
        for node in image_nodes:
            href = node.attrib["href"]
            self.assertTrue(href.startswith("data:image/png;base64,"))
            payload = base64.b64decode(href.split(",", 1)[1], validate=True)
            payloads.append((node, hashlib.sha256(payload).hexdigest()))
        full_canvas = [
            item
            for item in payloads
            if float(item[0].attrib["width"]) == CANVAS_WIDTH
            and float(item[0].attrib["height"]) == CANVAS_HEIGHT
        ]
        self.assertEqual(len(full_canvas), 1)
        self.assertEqual(full_canvas[0][1], file_sha256(OUTPUT_DIR / "clean_design_plate.png"))
        self.assertNotEqual(full_canvas[0][1], file_sha256(MOCKUP_PATH))
        expected_assets = {
            asset["source_id"]: asset["asset_sha256"]
            for asset in load_json_object(self.paths.assets)["assets"]
        }
        actual_assets = {
            node.attrib["data-p2p-source-id"]: digest
            for node, digest in payloads
            if node.attrib.get("data-p2p-scientific-asset") == "true"
        }
        self.assertEqual(actual_assets, expected_assets)

    def test_direct_preview_validation_and_determinism(self) -> None:
        self.assertTrue(self.report["valid"])
        self.assertEqual(self.report["checks"]["direct_svg_preview"]["status"], "passed")
        self.assertEqual(
            self.report["checks"]["direct_svg_preview"]["preview"]["renderer"],
            "cairosvg.svg2png",
        )
        self.assertEqual(self.report["checks"]["deterministic_serialization"]["status"], "passed")
        self.assertFalse(self.report["visual_comparison"]["pillow_scene_replay_used_as_hybrid_preview"])
        with Image.open(OUTPUT_DIR / "hybrid_svg_direct_preview.png") as image:
            self.assertEqual(image.size, (CANVAS_WIDTH, CANVAS_HEIGHT))

    def test_official_poster_flow_is_untouched(self) -> None:
        lock = load_json_object(
            PROJECT_ROOT / "evaluation/svg-flow-visual-design-v0/react/input_bundle_lock.json"
        )
        locked_hash = next(
            item["sha256"] for item in lock["inputs"] if item["role"] == "poster_svg"
        )
        self.assertEqual(file_sha256(self.paths.poster_svg), locked_hash)
        self.assertEqual(
            self.report["checks"]["official_poster_flow_svg_unmodified"]["status"],
            "passed",
        )


if __name__ == "__main__":
    unittest.main()
