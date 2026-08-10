from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import unittest

from jsonschema import Draft202012Validator
from PIL import Image, ImageChops


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module3.common import load_json_object  # noqa: E402
from module5.experimental.visual_design_exploration_v0.common import (  # noqa: E402
    VisualDesignV0Error,
    file_sha256,
    schema_path,
)
from module5.experimental.visual_design_exploration_v0.compose_content_locked_mockups import compose  # noqa: E402
from module5.experimental.visual_design_exploration_v0.prepare_content_locked_mockup import (  # noqa: E402
    OUTPUT_DIR,
    _bbox_pixels,
    prepare,
)


PHASE2 = PROJECT_ROOT / "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase2"
PHASE3 = PROJECT_ROOT / "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase3"
PHASE4A = PROJECT_ROOT / "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase4a"
PHASE4B = PROJECT_ROOT / "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase4b"
V0_ROOT = OUTPUT_DIR.parent
GENERATED_NAMES = [
    *(f"styled_background_{level}.png" for level in ("conservative", "editorial", "exploratory")),
    *(f"{level}_content_locked_mockup.png" for level in ("conservative", "editorial", "exploratory")),
    "mockup_composition_manifest.json", "mockup_validation_report.json",
]


class ContentLockedMockupV0Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._cleanup_composition_files()
        prepare(OUTPUT_DIR)
        cls.manifest_path = OUTPUT_DIR / "content_overlay_manifest.json"
        cls.manifest = load_json_object(cls.manifest_path)
        cls.protected = load_json_object(V0_ROOT / "protected_regions.json")

    @classmethod
    def tearDownClass(cls) -> None:
        cls._cleanup_composition_files()
        prepare(OUTPUT_DIR)

    @staticmethod
    def _cleanup_composition_files() -> None:
        for name in GENERATED_NAMES:
            path = OUTPUT_DIR / name
            if path.exists():
                path.unlink()

    def layer_path(self, role: str) -> Path:
        record = next(item for item in self.manifest["layers"] if item["role"] == role)
        return PROJECT_ROOT / record["path"]

    def test_schemas_are_valid_and_closed(self) -> None:
        for filename in (
            "content-overlay-manifest.schema.json",
            "mockup-composition-manifest.schema.json",
            "mockup-validation-report.schema.json",
        ):
            schema = load_json_object(schema_path(filename))
            Draft202012Validator.check_schema(schema)
            self.assertFalse(schema["additionalProperties"])

    def test_prompt_only_status_and_prior_scaffold_classification(self) -> None:
        self.assertEqual(self.manifest["mockup_generation_status"], "prompt_package_only")
        self.assertEqual(
            self.manifest["prior_mockup_assessment"]["classification"],
            "styled_scaffold_not_content_locked",
        )
        self.assertFalse(self.manifest["prior_mockup_assessment"]["content_locked"])
        self.assertFalse(self.manifest["generation_boundary"]["image_generation_invoked_by_python"])
        self.assertFalse(self.manifest["generation_boundary"]["styled_backgrounds_present"])

    def test_all_layers_match_high_resolution_canvas(self) -> None:
        expected = (7022, 4967)
        for layer in self.manifest["layers"]:
            with Image.open(PROJECT_ROOT / layer["path"]) as image:
                self.assertEqual(image.size, expected, layer["role"])
                self.assertEqual(file_sha256(PROJECT_ROOT / layer["path"]), layer["sha256"])

    def test_reference_is_byte_identical_to_validated_preview(self) -> None:
        self.assertEqual(
            file_sha256(self.layer_path("content_locked_reference")),
            file_sha256(PHASE4B / "poster_flow_preview_highres.png"),
        )

    def test_style_base_has_no_visible_text_or_scientific_images(self) -> None:
        report = load_json_object(OUTPUT_DIR / "content_overlay_validation_report.json")
        self.assertTrue(report["checks"]["style_base_has_no_text"])
        self.assertTrue(report["checks"]["style_base_has_no_images"])
        self.assertEqual(report["style_extraction"]["remaining_text_elements"], 0)
        self.assertEqual(report["style_extraction"]["remaining_image_elements"], 0)
        self.assertEqual(report["style_extraction"]["removed_rendered_content_groups"], 59)

    def test_overlay_alpha_equals_protected_mask_and_pixels_are_exact(self) -> None:
        overlay = Image.open(self.layer_path("exact_content_overlay")).convert("RGBA")
        mask = Image.open(self.layer_path("protected_content_mask")).convert("L")
        reference = Image.open(self.layer_path("content_locked_reference")).convert("RGB")
        self.assertEqual(overlay.getchannel("A").tobytes(), mask.tobytes())
        difference = ImageChops.difference(overlay.convert("RGB"), reference)
        selected = Image.new("RGB", overlay.size, (0, 0, 0))
        selected.paste(difference, (0, 0), mask)
        self.assertIsNone(selected.getbbox())

    def test_masks_are_exact_complements_and_all_regions_are_protected(self) -> None:
        protected_mask = Image.open(self.layer_path("protected_content_mask")).convert("L")
        editable_mask = Image.open(self.layer_path("editable_style_mask")).convert("L")
        self.assertIsNone(ImageChops.add(protected_mask, editable_mask, scale=1.0, offset=-255).getbbox())
        canvas = self.manifest["canvas"]
        for region in self.protected["text_regions"] + self.protected["scientific_assets"]:
            box = _bbox_pixels(
                region["bbox"], canvas_width=canvas["geometry_width"],
                canvas_height=canvas["geometry_height"], width_px=canvas["width_px"],
                height_px=canvas["height_px"],
            )
            self.assertEqual(protected_mask.crop(box).getextrema(), (255, 255))

    def test_visual_region_hashes_are_exact(self) -> None:
        self.assertEqual(
            {item["source_id"] for item in self.manifest["visual_region_hashes"]},
            {"fig-0001", "tbl-0001", "tbl-0002"},
        )
        for item in self.manifest["visual_region_hashes"]:
            self.assertTrue(item["region_pixels_exact"])
            self.assertEqual(item["reference_region_sha256"], item["overlay_region_sha256"])

    def test_prompt_package_has_three_background_only_requests(self) -> None:
        for level in ("conservative", "editorial", "exploratory"):
            prompt = (OUTPUT_DIR / f"{level}_mockup_prompt.md").read_text(encoding="utf-8")
            self.assertIn(f"styled_background_{level}.png", prompt)
            self.assertIn("Modify only white mask pixels", prompt)
            self.assertIn("not a final poster", prompt)

    def test_composition_rejects_missing_styled_backgrounds(self) -> None:
        self._cleanup_composition_files()
        with self.assertRaisesRegex(VisualDesignV0Error, "prompt_package_only"):
            compose(OUTPUT_DIR)

    def test_deterministic_composition_preserves_every_protected_pixel(self) -> None:
        self._cleanup_composition_files()
        for level in ("conservative", "editorial", "exploratory"):
            shutil.copyfile(self.layer_path("style_base"), OUTPUT_DIR / f"styled_background_{level}.png")
        manifest, report = compose(OUTPUT_DIR)
        self.assertEqual(len(manifest["compositions"]), 3)
        self.assertTrue(report["valid"])
        reference = Image.open(self.layer_path("content_locked_reference")).convert("RGB")
        protected_mask = Image.open(self.layer_path("protected_content_mask")).convert("L")
        for level in ("conservative", "editorial", "exploratory"):
            final = Image.open(OUTPUT_DIR / f"{level}_content_locked_mockup.png").convert("RGB")
            difference = ImageChops.difference(final, reference)
            protected_difference = Image.new("RGB", final.size, (0, 0, 0))
            protected_difference.paste(difference, (0, 0), protected_mask)
            self.assertIsNone(protected_difference.getbbox())
        self._cleanup_composition_files()

    def test_no_external_model_network_or_browser_clients(self) -> None:
        package = PROJECT_ROOT / "module5/experimental/visual_design_exploration_v0"
        pattern = re.compile(
            r"^\s*(?:from|import)\s+(?:requests|httpx|openai|anthropic|selenium|playwright)\b",
            re.MULTILINE,
        )
        for path in package.glob("*.py"):
            self.assertIsNone(pattern.search(path.read_text(encoding="utf-8")), path)

    def test_module1_to_4_inputs_remain_hash_locked(self) -> None:
        expected = {
            PHASE2 / "flow_layout.json": "f3411c395f2ac2adf439098b6cf6b3305d03502ecd14d924520f22c3c7b0180d",
            PHASE2 / "flow_text_layout.json": "00daf69a135dd01cadf50c82f8fe0da4ed4aaa9a4f01bc588578cf3690018b5f",
            PHASE3 / "runtime_template.svg": "f8c11ac0550b8c7e6aba3f0094e5c982bdfcf6f2bc7bc5c0497837dd90f855de",
            PHASE4A / "poster_flow.svg": "c4daabbbab68808b8a8eb511f43b5a2e7fad4d94de24405cd467b6547505b22d",
        }
        self.assertEqual({path: file_sha256(path) for path in expected}, expected)


if __name__ == "__main__":
    unittest.main()
