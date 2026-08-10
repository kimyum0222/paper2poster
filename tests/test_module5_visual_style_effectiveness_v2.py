from __future__ import annotations

import ast
from pathlib import Path
import re
import sys
import unittest

import numpy as np
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module3.common import load_json_object  # noqa: E402
from module5.experimental.visual_design_exploration_v0.common import file_sha256, validate_schema  # noqa: E402
from module5.experimental.visual_design_exploration_v0.visual_style_pipeline_v2 import _gate_status, _stats  # noqa: E402

DELIVERY = PROJECT_ROOT / "evaluation/svg-flow-visual-design-v0/react/conservative-v2"
PACKAGE = PROJECT_ROOT / "module5/experimental/visual_design_exploration_v0"
PHASE2 = PROJECT_ROOT / "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase2"
PHASE4A = PROJECT_ROOT / "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase4a"


class VisualStyleEffectivenessV2Test(unittest.TestCase):
    def test_required_delivery_is_complete(self) -> None:
        required = {
            "neutral_style_base.png", "protected_content_mask_v2.png", "editable_style_mask_v2.png",
            "design_freedom_map.json", "visual_style_request_v2.json", "styled_background_conservative_v2.png",
            "conservative_content_locked_mockup_v2.png", "visual_style_effectiveness_report.json",
            "mockup_composition_manifest.json", "mockup_validation_report.json", "conservative_v2_summary.md",
        }
        self.assertTrue(all((DELIVERY / name).is_file() for name in required))

    def test_effectiveness_gate_passed_with_material_change(self) -> None:
        report = load_json_object(DELIVERY / "visual_style_effectiveness_report.json")
        policy = load_json_object(PACKAGE / "visual_style_effectiveness_policy.json")
        self.assertEqual(report["status"], "generated")
        self.assertTrue(report["gate"]["passed"])
        self.assertTrue(all(report["gate"]["checks"].values()))
        comparison = report["v2_effectiveness"]["comparisons"][0]
        self.assertGreaterEqual(comparison["editable_region"]["changed_pixel_ratio"], policy["thresholds"]["minimum_editable_changed_pixel_ratio"])
        self.assertGreaterEqual(sum(item["passes_region_threshold"] for item in report["v2_effectiveness"]["major_region_stats"]), 4)
        self.assertGreaterEqual(report["v2_effectiveness"]["implemented_design_action_count"], 5)
        self.assertFalse(report["v1_diagnosis"]["provider_passthrough"])

    def test_noop_candidate_is_detectable(self) -> None:
        image = Image.new("RGB", (24, 16), "white")
        stats = _stats(image, image.copy(), np.ones((16, 24), dtype=bool), 1, 8)
        self.assertTrue(stats["byte_identical"])
        self.assertEqual(stats["changed_pixel_ratio"], 0.0)
        self.assertEqual(stats["mean_absolute_difference"], 0.0)
        checks = {key: True for key in (
            "editable_coverage_sufficient", "protected_region_unchanged", "provider_generated_no_content",
            "panel_slot_visual_geometry_unchanged", "actual_content_pixels_exact", "scientific_asset_regions_exact",
            "styled_hash_differs_from_neutral",
        )}
        checks["styled_hash_differs_from_neutral"] = False
        self.assertEqual(_gate_status(checks), "insufficient_visual_change")

    def test_v2_masks_are_complements_and_less_restrictive_than_v1(self) -> None:
        protected = np.asarray(Image.open(DELIVERY / "protected_content_mask_v2.png").convert("L"))
        editable = np.asarray(Image.open(DELIVERY / "editable_style_mask_v2.png").convert("L"))
        self.assertTrue(np.all(protected.astype(np.uint16) + editable.astype(np.uint16) == 255))
        report = load_json_object(DELIVERY / "visual_style_effectiveness_report.json")
        self.assertLess(report["v2_effectiveness"]["mask_coverage"]["protected_ratio"], report["v1_diagnosis"]["mask_coverage"]["protected_ratio"])
        self.assertEqual(report["v2_effectiveness"]["comparisons"][0]["protected_region"]["changed_pixel_ratio"], 0.0)

    def test_neutral_base_is_not_blue_template_or_provider_output(self) -> None:
        neutral = np.asarray(Image.open(DELIVERY / "neutral_style_base.png").convert("RGB"))
        self.assertFalse(np.any(np.all(neutral == np.array([36, 79, 136], dtype=np.uint8), axis=2)))
        self.assertNotEqual(file_sha256(DELIVERY / "neutral_style_base.png"), file_sha256(DELIVERY / "styled_background_conservative_v2.png"))

    def test_exact_content_and_assets_survive_composition(self) -> None:
        validation = load_json_object(DELIVERY / "mockup_validation_report.json")
        self.assertTrue(validation["valid"])
        self.assertTrue(validation["checks"]["actual_content_pixels_exact"])
        self.assertTrue(all(item["exact"] for item in validation["scientific_asset_region_checks"]))
        self.assertFalse(validation["phase_boundary"]["final_svg_modified"])

    def test_v2_artifacts_validate_against_schemas(self) -> None:
        for path, schema in (
            (PACKAGE / "visual_style_effectiveness_policy.json", "visual-style-effectiveness-policy.schema.json"),
            (DELIVERY / "design_freedom_map.json", "design-freedom-map.schema.json"),
            (DELIVERY / "visual_style_request_v2.json", "visual-style-request-v2.schema.json"),
            (DELIVERY / "visual_style_effectiveness_report.json", "visual-style-effectiveness-report.schema.json"),
            (DELIVERY / "mockup_composition_manifest.json", "mockup-composition-manifest-v2.schema.json"),
            (DELIVERY / "mockup_validation_report.json", "mockup-validation-report-v2.schema.json"),
        ):
            validate_schema(load_json_object(path), schema)

    def test_provider_has_no_text_drawing_or_paper_patch(self) -> None:
        provider = PACKAGE / "image_style_provider.py"
        tree = ast.parse(provider.read_text(encoding="utf-8"))
        calls = [node.func.attr for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in {"text", "multiline_text"}]
        self.assertEqual(calls, [])
        source = (PACKAGE / "visual_style_pipeline_v2.py").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"\b(?:fig|tbl)-\d{4}\b", source))
        self.assertNotIn("if paper ==", source)

    def test_module4_inputs_remain_frozen(self) -> None:
        self.assertEqual(file_sha256(PHASE2 / "flow_layout.json"), "f3411c395f2ac2adf439098b6cf6b3305d03502ecd14d924520f22c3c7b0180d")
        self.assertEqual(file_sha256(PHASE2 / "flow_text_layout.json"), "00daf69a135dd01cadf50c82f8fe0da4ed4aaa9a4f01bc588578cf3690018b5f")
        self.assertEqual(file_sha256(PHASE4A / "poster_flow.svg"), "c4daabbbab68808b8a8eb511f43b5a2e7fad4d94de24405cd467b6547505b22d")


if __name__ == "__main__":
    unittest.main()
