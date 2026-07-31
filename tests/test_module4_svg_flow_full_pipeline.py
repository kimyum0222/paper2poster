"""Tests for the ReAct-only complete experimental SVG Flow pipeline."""

from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from module3.common import file_sha256
from module4.experimental.svg_flow_backend.flow_render_validator import (
    CHECK_NAMES,
    build_flow_render_report,
)
from module4.experimental.svg_flow_backend.flow_renderer import (
    FlowRendererError,
    build_flow_render_outputs,
)
from module4.experimental.svg_flow_backend.flow_typography import (
    build_flow_text_layout,
)
from module4.experimental.svg_flow_backend.react_pilot import (
    run_react_pilot,
)
from module4.experimental.svg_flow_backend.template_parser import (
    parse_template,
)


REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_ROOT = (
    REPO_ROOT / "module4" / "experimental" / "svg_flow_backend"
)
TEMPLATE_DIR = BACKEND_ROOT / "templates" / "react_flow_v1"
TEMPLATE_SVG = TEMPLATE_DIR / "template.svg"
TEMPLATE_MANIFEST = TEMPLATE_DIR / "template_manifest.json"
PHASE2 = BACKEND_ROOT / "examples" / "react_flow_v1" / "phase2"
ASSIGNMENT = PHASE2 / "slot_assignment.json"
FITTED = PHASE2 / "fitted_poster_content.json"
FLOW_LAYOUT = PHASE2 / "reflow" / "round_1" / "flow_layout.json"
REACT_OUTPUT = REPO_ROOT / "evaluation" / "full-pipeline" / "react" / "output"
NARRATIVE = REACT_OUTPUT / "poster_narrative.json"
CONTENT = REACT_OUTPUT / "poster_content.json"
SPEC = REACT_OUTPUT / "poster_spec.json"
ASSETS = REACT_OUTPUT / "poster_assets.json"


class SVGFlowFullPipelineTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.template = parse_template(TEMPLATE_SVG, TEMPLATE_MANIFEST)
        self.text_layout_path = self.root / "flow_text_layout.json"
        self.text_report_path = self.root / "text_report.json"
        self.text_layout, self.text_report = build_flow_text_layout(
            template=self.template,
            assignment_path=ASSIGNMENT,
            flow_layout_path=FLOW_LAYOUT,
            fitted_content_path=FITTED,
            poster_content_path=CONTENT,
            output_path=self.text_layout_path,
            validation_report_path=self.text_report_path,
        )
        self.svg_path = self.root / "poster_flow.svg"
        self.manifest_path = self.root / "flow_render_manifest.json"
        self.svg_path, self.manifest = build_flow_render_outputs(
            template=self.template,
            assignment_path=ASSIGNMENT,
            flow_layout_path=FLOW_LAYOUT,
            fitted_content_path=FITTED,
            flow_text_layout_path=self.text_layout_path,
            poster_assets_path=ASSETS,
            svg_output_path=self.svg_path,
            manifest_output_path=self.manifest_path,
        )

    def _validate(self):
        return build_flow_render_report(
            template=self.template,
            assignment_path=ASSIGNMENT,
            flow_layout_path=FLOW_LAYOUT,
            fitted_content_path=FITTED,
            flow_text_layout_path=self.text_layout_path,
            poster_assets_path=ASSETS,
            poster_content_path=CONTENT,
            manifest_path=self.manifest_path,
            svg_path=self.svg_path,
            output_path=self.root / "flow_render_report.json",
            extra_input_paths={
                "poster_narrative": NARRATIVE,
                "poster_spec": SPEC,
            },
        )

    def test_typography_preserves_fitted_text_lineage_and_font_floor(self) -> None:
        self.assertTrue(self.text_report["valid"], self.text_report)
        fitted = json.loads(FITTED.read_text())
        expected = {
            block["block_id"]: block
            for section in fitted["sections"]
            for block in section["content_blocks"]
        }
        actual = {
            block["content_block_id"]: block
            for block in self.text_layout["text_blocks"]
            if block.get("content_block_id")
        }
        self.assertEqual(set(actual), set(expected))
        for block_id, original in expected.items():
            self.assertEqual(actual[block_id]["text"], original["text"])
            self.assertEqual(actual[block_id]["lineage"], original["lineage"])
            self.assertGreaterEqual(
                actual[block_id]["typography"]["font_size_pt"],
                actual[block_id]["typography"]["minimum_size_pt"],
            )
            self.assertFalse(actual[block_id]["overflow"])

    def test_population_renderer_embeds_hash_verified_visuals(self) -> None:
        root = ET.parse(self.svg_path).getroot()
        images = [
            element
            for element in root.iter()
            if element.tag.rsplit("}", 1)[-1] == "image"
        ]
        self.assertEqual(len(images), 3)
        self.assertEqual(
            {image.get("data-source-id") for image in images},
            {"fig-0001", "tbl-0001", "tbl-0002"},
        )
        self.assertTrue(
            all((image.get("href") or "").startswith("data:image/png;base64,")
                for image in images)
        )
        self.assertEqual(
            root.get("data-p2p-geometry-source"), "flow_layout.json"
        )
        self.assertEqual(
            root.get("data-p2p-typography-source"),
            "flow_text_layout.json",
        )
        self.assertTrue(self.manifest["quality"]["no_content_rewrite"])

    def test_full_validator_passes_all_twenty_one_checks(self) -> None:
        report = self._validate()
        self.assertTrue(report["valid"], report)
        self.assertEqual(set(report["checks"]), set(CHECK_NAMES))
        self.assertEqual(report["summary"]["failed_check_count"], 0)
        self.assertTrue(
            all(
                value["status"] == "passed"
                for value in report["checks"].values()
            )
        )

    def test_exact_content_large_type_and_content_fit_policy(self) -> None:
        original = json.loads(CONTENT.read_text())
        fitted = json.loads(FITTED.read_text())
        original_blocks = {
            block["block_id"]: block
            for section in original["sections"]
            for block in section["content_blocks"]
        }
        fitted_blocks = {
            block["block_id"]: block
            for section in fitted["sections"]
            for block in section["content_blocks"]
        }
        self.assertEqual(len(original_blocks), 8)
        self.assertEqual(set(fitted_blocks), set(original_blocks))
        for block_id, block in fitted_blocks.items():
            self.assertEqual(block["text"], original_blocks[block_id]["text"])
            self.assertFalse(block["lineage"]["compressed"])
        body_sizes = [
            float(block["typography"]["font_size_pt"])
            for block in self.text_layout["text_blocks"]
            if block["content_kind"]
            not in {"poster_title", "authors", "section_title", "figure_caption"}
        ]
        self.assertTrue(body_sizes)
        self.assertGreaterEqual(min(body_sizes), 36.0)
        header = self.text_layout["header"]
        self.assertEqual(header["alignment"], "center")
        self.assertGreaterEqual(header["vertical_fill_ratio"], 0.6)
        title = next(
            block
            for block in self.text_layout["text_blocks"]
            if block["content_kind"] == "poster_title"
        )
        author = next(
            block
            for block in self.text_layout["text_blocks"]
            if block["content_kind"] == "authors"
        )
        self.assertEqual(title["typography"]["font_size_pt"], 96.0)
        self.assertEqual(title["typography"]["font_weight"], 800)
        self.assertGreaterEqual(author["typography"]["font_size_pt"], 48.0)
        section_titles = [
            block
            for block in self.text_layout["text_blocks"]
            if block["content_kind"] == "section_title"
        ]
        self.assertTrue(section_titles)
        self.assertTrue(
            all(
                block["typography"]["font_size_pt"] == 48.0
                and block["typography"]["font_weight"] == 800
                and block["typography"]["alignment"] == "center"
                for block in section_titles
            )
        )
        layout = json.loads(FLOW_LAYOUT.read_text())
        for slot in layout["slots"]:
            if slot["section_id"] is None:
                continue
            self.assertAlmostEqual(
                float(slot["bbox"]["height"]),
                float(slot["measurement"]["required_height"]),
                places=3,
            )

    def test_missing_identity_logo_leaves_brand_anchor_hidden(self) -> None:
        root = ET.parse(self.svg_path).getroot()
        logos = [
            element
            for element in root.iter()
            if element.get("data-p2p-role") == "identity-logo"
        ]
        self.assertEqual(logos, [])
        brand = next(
            element
            for element in root.iter()
            if element.get("data-slot-id") == "brand-footer-slot"
        )
        self.assertEqual(
            brand.get("data-render-status"),
            "empty_optional_anchor",
        )
        self.assertEqual(brand.get("opacity"), "0")

    def test_full_validator_detects_geometry_mutation(self) -> None:
        tree = ET.parse(self.svg_path)
        target = next(
            element
            for element in tree.getroot().iter()
            if element.get("data-p2p-role") == "slot"
            and element.get("data-section-id") == "poster-sec-002"
        )
        target.set(
            "data-bbox-x",
            str(float(target.get("data-bbox-x", "0")) + 1.0),
        )
        tree.write(self.svg_path, encoding="utf-8", xml_declaration=True)
        report = self._validate()
        self.assertFalse(report["valid"])
        self.assertEqual(
            report["checks"]["layout_geometry"]["status"], "failed"
        )
        self.assertEqual(
            report["checks"]["input_artifact_hashes"]["status"], "failed"
        )

    def test_full_validator_detects_unrendered_fitted_content(self) -> None:
        tree = ET.parse(self.svg_path)
        root = tree.getroot()
        target = next(
            element
            for element in root.iter()
            if element.get("data-content-block-id") == "content-0004"
        )
        parent = next(
            element for element in root.iter() if target in list(element)
        )
        parent.remove(target)
        tree.write(self.svg_path, encoding="utf-8", xml_declaration=True)
        report = self._validate()
        self.assertFalse(report["valid"])
        self.assertEqual(
            report["checks"]["fitted_content_coverage"]["status"],
            "failed",
        )

    def test_renderer_rejects_tampered_asset_hash(self) -> None:
        registry = json.loads(ASSETS.read_text())
        registry["assets"][0]["sha256"] = "0" * 64
        registry_path = self.root / "poster_assets.json"
        registry_path.write_text(json.dumps(registry), encoding="utf-8")
        for asset in registry["assets"]:
            destination = self.root / asset["path"]
            destination.parent.mkdir(parents=True, exist_ok=True)
            os.link(REACT_OUTPUT / asset["path"], destination)
        with self.assertRaises(FlowRendererError):
            build_flow_render_outputs(
                template=self.template,
                assignment_path=ASSIGNMENT,
                flow_layout_path=FLOW_LAYOUT,
                fitted_content_path=FITTED,
                flow_text_layout_path=self.text_layout_path,
                poster_assets_path=registry_path,
                svg_output_path=self.root / "tampered.svg",
                manifest_output_path=self.root / "tampered-manifest.json",
            )

    def test_react_pilot_is_complete_and_preserves_baseline(self) -> None:
        baseline_files = {
            path.relative_to(REACT_OUTPUT).as_posix(): file_sha256(path)
            for path in REACT_OUTPUT.rglob("*")
            if path.is_file()
        }
        output = self.root / "evaluation" / "svg-flow-pilot" / "react"
        report = run_react_pilot(
            poster_narrative=NARRATIVE,
            poster_content=CONTENT,
            poster_spec=SPEC,
            poster_assets=ASSETS,
            template_svg=TEMPLATE_SVG,
            template_manifest=TEMPLATE_MANIFEST,
            slot_assignment=ASSIGNMENT,
            fitted_content=FITTED,
            baseline_dir=REACT_OUTPUT,
            output_root=output,
            dpi=24,
        )
        self.assertEqual(report["status"], "passed")
        self.assertTrue(report["validation"]["full_render"])
        self.assertTrue(report["baseline_preserved"])
        self.assertTrue(
            (output / "flow-backend" / "poster_flow.svg").is_file()
        )
        self.assertTrue(
            (output / "comparison" / "side_by_side.png").is_file()
        )
        self.assertTrue(
            (output / "comparison" / "comparison_report.md").is_file()
        )
        after = {
            path.relative_to(REACT_OUTPUT).as_posix(): file_sha256(path)
            for path in REACT_OUTPUT.rglob("*")
            if path.is_file()
        }
        self.assertEqual(after, baseline_files)
        comparison = json.loads(
            (output / "comparison" / "comparison_metrics.json").read_text()
        )
        self.assertTrue(comparison["inputs"]["same_inputs"])
        self.assertFalse(
            comparison["inputs"]["verification_scope"][
                "baseline_narrative_hash_recorded"
            ]
        )
        generated_layout = json.loads(
            (output / "flow-backend" / "flow_layout.json").read_text()
        )
        self.assertEqual(
            generated_layout["inputs"]["poster_spec"]["sha256"],
            file_sha256(SPEC),
        )
        self.assertEqual(
            generated_layout["inputs"]["poster_narrative"]["sha256"],
            file_sha256(NARRATIVE),
        )
        self.assertTrue(comparison["figures"]["same_asset_hashes"])
        self.assertEqual(
            comparison["content"]["compressed_block_count"], 0
        )
        report_text = (
            output / "comparison" / "comparison_report.md"
        ).read_text()
        self.assertNotIn("更美观", report_text)
        self.assertIn("不对审美优劣作程序结论", report_text)


if __name__ == "__main__":
    unittest.main()
