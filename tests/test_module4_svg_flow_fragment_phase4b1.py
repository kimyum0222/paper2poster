from __future__ import annotations

import hashlib
import json
from pathlib import Path
import unittest

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
PHASE4A = ROOT / "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase4a"
PHASE4B = ROOT / "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase4b"
BASELINE = ROOT / "evaluation/baselines/react-visual-design-baseline-v0"

SVG_SHA256 = "c4daabbbab68808b8a8eb511f43b5a2e7fad4d94de24405cd467b6547505b22d"
NORMAL_SHA256 = "09bfd1c71edf5b291934f05291b550cb212ba4c631d9cb513f7d9bcd76b6fb5c"
HIGHRES_SHA256 = "b5fd41768508d7d085d8452c7e72793269599e872359f4ec1395d55a9d8d71d0"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class FragmentPhase4B1Test(unittest.TestCase):
    def test_phase4a_v3_is_the_only_poster_input_bundle(self) -> None:
        report = _json(PHASE4A / "flow_render_report.json")
        manifest = _json(PHASE4A / "flow_render_manifest.json")
        self.assertEqual((report["status"], report["valid"]), ("passed", True))
        self.assertEqual((report["schema_version"], report["validator_version"]), ("3.0.0", "3.0.0"))
        self.assertTrue(all(item["status"] == "passed" for item in report["checks"].values()))
        self.assertEqual(manifest["output"]["poster_svg_sha256"], SVG_SHA256)
        self.assertEqual(_sha(PHASE4A / "poster_flow.svg"), SVG_SHA256)

    def test_preview_bundle_dimensions_hashes_and_determinism(self) -> None:
        expected = {
            "poster_flow_preview.png", "poster_flow_preview_highres.png", "preview_manifest.json",
            "preview_environment_report.json", "preview_validation_report.json",
        }
        self.assertEqual({path.name for path in PHASE4B.iterdir() if path.is_file()}, expected)
        with Image.open(PHASE4B / "poster_flow_preview.png") as image:
            self.assertEqual((image.format, image.size), ("PNG", (4494, 3179)))
        with Image.open(PHASE4B / "poster_flow_preview_highres.png") as image:
            self.assertEqual((image.format, image.size), ("PNG", (7022, 4967)))
        self.assertEqual(_sha(PHASE4B / "poster_flow_preview.png"), NORMAL_SHA256)
        self.assertEqual(_sha(PHASE4B / "poster_flow_preview_highres.png"), HIGHRES_SHA256)
        manifest = _json(PHASE4B / "preview_manifest.json")
        self.assertTrue(manifest["determinism"]["same_environment_byte_deterministic"])
        self.assertEqual(manifest["determinism"]["normal_repeat_sha256"], NORMAL_SHA256)
        self.assertEqual(manifest["determinism"]["highres_repeat_sha256"], HIGHRES_SHA256)
        self.assertEqual(manifest["determinism"]["cross_environment_byte_determinism"], "not_asserted")

    def test_preview_validation_and_warnings_are_verbatim(self) -> None:
        phase4a_report = _json(PHASE4A / "flow_render_report.json")
        manifest = _json(PHASE4B / "preview_manifest.json")
        validation = _json(PHASE4B / "preview_validation_report.json")
        self.assertEqual((validation["status"], validation["valid"], validation["errors"]), ("passed", True, []))
        self.assertTrue(all(validation["checks"].values()))
        self.assertEqual(manifest["warnings"], phase4a_report["warnings"])
        self.assertEqual(validation["warnings"], phase4a_report["warnings"])
        self.assertEqual(validation["source_svg_sha256"], SVG_SHA256)

    def test_environment_records_loaded_cairo_and_font_resolution(self) -> None:
        environment = _json(PHASE4B / "preview_environment_report.json")
        self.assertEqual(environment["status"], "available")
        self.assertEqual(environment["architecture"], "arm64")
        self.assertEqual(environment["cairo_version"], "1.18.4")
        self.assertTrue(any(path.endswith("libcairo.2.dylib") for path in environment["loaded_cairo_libraries"]))
        fonts = environment["font_environment"]
        self.assertEqual(fonts["font_family_role"], "sans_primary")
        self.assertEqual(fonts["resolved_primary"], "Arial Unicode MS")
        self.assertFalse(fonts["primary_fallback_used"])
        self.assertEqual(fonts["fontconfig_warnings"], [])

    def test_visual_design_baseline_v0_is_hash_locked(self) -> None:
        expected = {
            "poster_flow.svg", "poster_flow_preview.png", "poster_flow_preview_highres.png",
            "baseline_manifest.json",
        }
        self.assertEqual({path.name for path in BASELINE.iterdir() if path.is_file()}, expected)
        baseline = _json(BASELINE / "baseline_manifest.json")
        self.assertEqual((baseline["baseline_id"], baseline["status"]), ("react-visual-design-baseline-v0", "frozen"))
        self.assertTrue(baseline["verification"]["all_source_hashes_recorded"])
        self.assertTrue(baseline["verification"]["all_frozen_files_match_sources"])
        expected_hashes = {
            "poster_flow.svg": SVG_SHA256,
            "poster_flow_preview.png": NORMAL_SHA256,
            "poster_flow_preview_highres.png": HIGHRES_SHA256,
        }
        self.assertEqual({item["role"]: item["sha256"] for item in baseline["frozen_files"]}, expected_hashes)
        for name, expected_hash in expected_hashes.items():
            self.assertEqual(_sha(BASELINE / name), expected_hash)

    def test_phase_boundary_and_integration_code_have_no_fallback(self) -> None:
        validation = _json(PHASE4B / "preview_validation_report.json")
        baseline = _json(BASELINE / "baseline_manifest.json")
        self.assertEqual(
            validation["phase_boundary"],
            {"phase4b2_started": False, "visual_critic_invoked": False, "module5_invoked": False, "source_artifacts_modified": False},
        )
        self.assertEqual(
            baseline["phase_boundary"],
            {"visual_critic_invoked": False, "mockup_generated": False, "module5_invoked": False},
        )
        source = (ROOT / "module4/experimental/svg_flow_backend/hierarchical_phase4b1.py").read_text(encoding="utf-8").lower()
        forbidden = ("chromium", "playwright", "selenium", "requests.", "httpx.", "urlopen(", "import module5", "from module5")
        self.assertFalse(any(item in source for item in forbidden))


if __name__ == "__main__":
    unittest.main()
