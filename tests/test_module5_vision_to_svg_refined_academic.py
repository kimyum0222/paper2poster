from __future__ import annotations

import base64
import hashlib
from pathlib import Path
import re
import sys
import unittest
from xml.etree import ElementTree as ET

from jsonschema import Draft202012Validator


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module3.common import load_json_object  # noqa: E402
from module5.experimental.visual_design_exploration_v0.common import (  # noqa: E402
    VisualDesignV0Error,
    default_react_paths,
    file_sha256,
    schema_path,
)
from module5.experimental.visual_design_exploration_v0.vision_to_svg_refined_academic import (  # noqa: E402
    MOCKUP_PATH,
    OUTPUT_DIR,
    _hash_bytes,
    _image_records,
    _read_svg,
    _svg_text,
    compile_style_layer,
    compose_final_svg,
    run,
    validate_raster_decorations,
    validate_scene_spec,
)


SVG = "{http://www.w3.org/2000/svg}"


class VisionToSvgRefinedAcademicTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        run(OUTPUT_DIR)
        cls.registration = load_json_object(OUTPUT_DIR / "mockup_registration.json")
        cls.scene = load_json_object(OUTPUT_DIR / "mockup_scene_spec.json")
        cls.inventory = load_json_object(OUTPUT_DIR / "mockup_component_inventory.json")
        cls.raster = load_json_object(OUTPUT_DIR / "raster_decorations.json")
        cls.deferred = load_json_object(OUTPUT_DIR / "deferred_layout_changes.json")
        cls.unsupported = load_json_object(OUTPUT_DIR / "unsupported_mockup_features.json")
        cls.manifest = load_json_object(OUTPUT_DIR / "vision_to_svg_manifest.json")
        cls.report = load_json_object(OUTPUT_DIR / "vision_to_svg_validation_report.json")
        cls.protected = load_json_object(PROJECT_ROOT / "evaluation/svg-flow-visual-design-v0/react/protected_regions.json")

    def test_mockup_registration_uses_uniform_canvas_transform(self) -> None:
        self.assertTrue(self.registration["aspect_compatibility"]["compatible"])
        self.assertEqual(self.registration["aspect_compatibility"]["policy"], "uniform_cover_center_crop")
        self.assertFalse(self.registration["aspect_compatibility"]["freeform_warp"])
        self.assertEqual(self.registration["scale_x"], self.registration["scale_y"])
        self.assertEqual(self.registration["canonical_svg_canvas"]["width"], 1189.0)
        self.assertEqual(self.registration["canonical_svg_canvas"]["height"], 841.0)
        self.assertGreaterEqual(len(self.registration["major_region_alignment"]), 6)

    def test_scene_spec_schema_is_closed_and_valid(self) -> None:
        schema = load_json_object(schema_path("vision-to-svg-scene-spec.schema.json"))
        Draft202012Validator.check_schema(schema)
        self.assertFalse(schema["additionalProperties"])
        validate_scene_spec(self.scene)
        self.assertEqual(self.scene["reconstruction_mode"], "style_with_locked_content_geometry")
        self.assertGreaterEqual(len(self.scene["components"]), 30)

    def test_vector_gradient_pattern_and_icon_compile(self) -> None:
        root = compile_style_layer(self.scene)
        ids = {node.attrib.get("id") for node in root.iter() if node.attrib.get("id")}
        self.assertIn("vts-header-gradient", ids)
        self.assertIn("vts-dot-pattern", ids)
        self.assertTrue(any(component["component_type"] == "registered_vector_icon" for component in self.scene["components"]))
        self.assertEqual(len(list(root.iter(SVG + "text"))), 0)
        self.assertEqual(len(list(root.iter(SVG + "image"))), 0)

    def test_raster_decoration_safety_rejects_text_and_protected_overlap(self) -> None:
        validate_raster_decorations(self.raster["assets"], self.protected)
        with self.assertRaisesRegex(VisualDesignV0Error, "contains text"):
            validate_raster_decorations([
                {
                    "component_id": "bad-text-crop",
                    "contains_text": True,
                    "target_bbox": {"x": 0, "y": 0, "width": 1, "height": 1},
                }
            ], self.protected)
        protected_bbox = self.protected["text_regions"][0]["bbox"]
        with self.assertRaisesRegex(VisualDesignV0Error, "overlaps protected"):
            validate_raster_decorations([
                {
                    "component_id": "bad-overlap-crop",
                    "contains_text": False,
                    "target_bbox": protected_bbox,
                }
            ], self.protected)

    def test_final_svg_reinserts_exact_text_and_assets(self) -> None:
        source = _read_svg(default_react_paths().poster_svg)
        final = _read_svg(OUTPUT_DIR / "poster_refined_academic.svg")
        source_text = [node.text or "" for node in source.iter(SVG + "text")]
        final_text = [node.text or "" for node in final.iter(SVG + "text")]
        self.assertEqual(final_text, source_text)

        assets = load_json_object(default_react_paths().assets)
        expected = {asset["source_id"]: asset["asset_sha256"] for asset in assets["assets"]}
        actual = {record["source_id"]: record["sha256"] for record in _image_records(final)}
        self.assertEqual(actual, expected)
        mockup_hash = file_sha256(MOCKUP_PATH)
        self.assertNotIn(mockup_hash, actual.values())

    def test_deferred_and_unsupported_features_are_explicit(self) -> None:
        self.assertGreaterEqual(len(self.deferred["changes"]), 5)
        self.assertGreaterEqual(len(self.unsupported["features"]), 4)
        serialized = (OUTPUT_DIR / "poster_refined_academic.svg").read_text(encoding="utf-8")
        self.assertNotIn(file_sha256(MOCKUP_PATH), serialized)
        self.assertIn("full_poster_png_background", {item["feature_id"] for item in self.unsupported["features"]})

    def test_deterministic_svg_hashes(self) -> None:
        style_again = _svg_text(compile_style_layer(self.scene)).encode("utf-8")
        final_again = _svg_text(
            compose_final_svg(
                source_svg=default_react_paths().poster_svg,
                scene_spec=self.scene,
            )
        ).encode("utf-8")
        self.assertEqual(_hash_bytes(style_again), file_sha256(OUTPUT_DIR / "refined_academic_style_layer.svg"))
        self.assertEqual(_hash_bytes(final_again), file_sha256(OUTPUT_DIR / "poster_refined_academic.svg"))
        self.assertEqual(self.report["checks"]["deterministic_final_svg_hash"]["status"], "passed")

    def test_svg_safety_validation_passed(self) -> None:
        self.assertTrue(self.report["valid"])
        self.assertEqual(self.report["status"], "passed")
        for check in (
            "svg_safety",
            "no_script_foreignobject_external_url",
            "stable_ids",
            "no_full_poster_png_embedding",
            "no_style_element_covering_protected_content",
        ):
            self.assertEqual(self.report["checks"][check]["status"], "passed", check)

    def test_no_external_network_api_or_paper_title_branch(self) -> None:
        module_path = PROJECT_ROOT / "module5/experimental/visual_design_exploration_v0/vision_to_svg_refined_academic.py"
        text = module_path.read_text(encoding="utf-8")
        network_pattern = re.compile(
            r"^\s*(?:from|import)\s+(?:requests|httpx|openai|anthropic|selenium|playwright)\b",
            re.MULTILINE,
        )
        self.assertIsNone(network_pattern.search(text))
        self.assertNotIn("SYNERGIZING REASONING AND ACTING", text)
        self.assertNotRegex(text, r"if\s+.*ReAct")


if __name__ == "__main__":
    unittest.main()
