"""Phase 4A hierarchical SVG population and Full Validator v2 contracts."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

from module4.experimental.svg_flow_backend.hierarchical_common import file_sha256, load_json, schema_errors
from module4.experimental.svg_flow_backend.hierarchical_full_validator import validate_hierarchical_poster
from module4.experimental.svg_flow_backend.hierarchical_phase4a import ALLOWED_OUTPUTS, run_phase4a
from module4.experimental.svg_flow_backend.hierarchical_renderer import HierarchicalRendererError, crop_warning_records, primitive_atoms, render_hierarchical_svg


ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "module4/experimental/svg_flow_backend"
MODULE3 = ROOT / "evaluation/svg-flow-hierarchical-v1/resnet/module3"
PHASE2 = ROOT / "evaluation/svg-flow-hierarchical-v1/resnet/module4-phase2"
PHASE3 = ROOT / "evaluation/svg-flow-hierarchical-v1/resnet/module4-phase3"
OUTPUT = ROOT / "evaluation/svg-flow-hierarchical-v1/resnet/module4-phase4a"
TEMPLATE = BACKEND / "templates/method_heavy_v2"
BASELINE = ROOT / "evaluation/baselines/svg-flow-content-rich-blue-v2-20260731T163904Z/baseline_manifest.json"


class HierarchicalPhase4ATest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest = load_json(OUTPUT / "flow_render_manifest.json")
        cls.report = load_json(OUTPUT / "flow_render_report.json")
        cls.layout = load_json(PHASE2 / "flow_layout.json")
        cls.text_layout = load_json(PHASE2 / "flow_text_layout.json")

    @staticmethod
    def _codes(report): return {item["code"] for item in report["errors"]}

    def _tamper_svg(self, mutate):
        temporary = tempfile.TemporaryDirectory(); self.addCleanup(temporary.cleanup)
        path = Path(temporary.name) / "poster.svg"; tree = ET.parse(OUTPUT / "poster_flow.svg")
        mutate(tree.getroot()); ET.indent(tree, space="  "); tree.write(path, encoding="utf-8", xml_declaration=True)
        manifest = deepcopy(self.manifest); manifest["output"]["poster_svg_sha256"] = file_sha256(path)
        return validate_hierarchical_poster(poster_svg=path, manifest=manifest, manifest_base_dir=OUTPUT)

    def test_only_four_phase4a_outputs_and_both_v2_schemas_pass(self):
        self.assertEqual({item.name for item in OUTPUT.iterdir() if item.is_file()}, ALLOWED_OUTPUTS)
        self.assertEqual(self.manifest["schema_version"], "2.0.0")
        self.assertEqual(self.report["schema_version"], "2.0.0")
        self.assertEqual(schema_errors(self.manifest, "hierarchical-flow-render-manifest.schema.json"), [])
        self.assertEqual(schema_errors(self.report, "hierarchical-flow-render-report.schema.json"), [])
        self.assertTrue(self.report["valid"], self.report)

    def test_hierarchy_placeholder_text_asset_and_warning_counts(self):
        self.assertEqual(self.manifest["hierarchy"]["counts"], {"macro_sections": 4, "subsections": 12, "primitives": 24, "visuals": 4, "captions": 4, "annotations": 3})
        self.assertEqual(len(self.manifest["hierarchy"]["placeholder_consumption"]), 124)
        self.assertTrue(all(item["consumption_count"] == 1 for item in self.manifest["hierarchy"]["placeholder_consumption"]))
        self.assertEqual((len(self.manifest["rendered_text"]), len(self.manifest["embedded_assets"])), (52, 4))
        self.assertEqual(self.report["metrics"]["bullet_marker_count"], 7)
        self.assertEqual(self.report["metrics"]["crop_warning_count"], 0)
        self.assertIn("COLUMN_NEAR_CAPACITY", {item["code"] for item in self.report["warnings"]})

    def test_runtime_skeleton_and_source_visual_contract_are_unchanged(self):
        self.assertEqual(self.report["metrics"]["runtime_skeleton_sha256"], self.report["metrics"]["runtime_source_skeleton_sha256"])
        self.assertEqual(self.manifest["output"]["renderer_added_surface_count"], 0)
        self.assertEqual(self.manifest["output"]["renderer_added_stroke_count"], 0)
        self.assertEqual(self.manifest["template"]["template_id"], "method_heavy_v2")
        self.assertEqual(file_sha256(TEMPLATE / "template.svg"), "186ac28b731fd13b70c6a1cac928a91a93c37476a6b83710d5a0d63f91e59b8a")
        self.assertEqual(self.manifest["runtime_provenance"]["runtime_template_sha256"], file_sha256(PHASE3 / "runtime_template.svg"))

    def test_typography_lines_baselines_and_grounding_are_exact(self):
        records = {item["text_block_id"]: item for item in self.manifest["rendered_text"]}
        for block in self.text_layout["text_blocks"]:
            record = records[block["id"]]
            self.assertEqual(record["lines"], block["lines"])
            self.assertEqual(record["line_boxes"], block["line_boxes"])
            self.assertEqual(record["font_size_pt"], block["typography"]["font_size_pt"])
        roles = {item["text_role"]: item["font_size_pt"] for item in records.values() if item["text_role"] in {"poster_title", "authors"}}
        self.assertEqual(roles, {"poster_title": 96.0, "authors": 72.0})
        self.assertEqual({item["text"] for item in records.values() if item["text_role"] == "macro_section_title"}, {"Background", "Method", "Experiments & Results", "Discussion"})
        self.assertEqual(self.manifest["header_components"]["affiliations"]["state"], "absent")
        self.assertEqual(self.manifest["header_components"]["logos"]["state"], "absent")
        self.assertNotIn("limitation-slot", {line for item in records.values() for line in item["lines"]})
        bullets = [item for item in records.values() if item["text_role"] == "bullet"]
        self.assertTrue(all(item["content_atom_id"] and item["grounding"]["source_ids"] for item in bullets))
        centered = [item for item in records.values() if item["text_role"] in {"poster_title", "authors", "macro_section_title"}]
        self.assertEqual(len(centered), 6)
        self.assertTrue(all((item["alignment"], item["text_anchor"], item["alignment_policy"]) == ("center", "middle", "flow_text_layout_verbatim") for item in centered))
        left = [item for item in records.values() if item["text_role"] == "subsection_title"]
        self.assertTrue(all((item["alignment"], item["text_anchor"]) == ("left", "start") for item in left))
        root = ET.parse(OUTPUT / "poster_flow.svg").getroot()
        lines = {item.get("id"): item for item in root.iter() if item.tag.rsplit("}", 1)[-1] == "text"}
        for block in self.text_layout["text_blocks"]:
            for index, box in enumerate(block["line_boxes"], 1):
                line = lines[f"render-{block['id']}-line-{index}"]
                self.assertAlmostEqual(float(line.get("x")), box["anchor_x"])
                self.assertEqual(line.get("text-anchor"), box["text_anchor"])

    def test_assets_are_png_hash_verified_embedded_and_semantically_assigned(self):
        root = ET.parse(OUTPUT / "poster_flow.svg").getroot()
        images = [item for item in root.iter() if item.tag.rsplit("}", 1)[-1] == "image"]
        self.assertEqual(len(images), 4)
        self.assertTrue(all(item.get("href", "").startswith("data:image/png;base64,") for item in images))
        for item in self.manifest["embedded_assets"]:
            self.assertEqual(item["detected_media_type"], "image/png")
            self.assertEqual(item["asset_sha256"], item["embedded_payload_sha256"])
            self.assertFalse(item["crop"])

    def test_renderer_rejects_stale_pre_upgrade_runtime_without_mutation(self):
        protected = [*MODULE3.glob("*.json"), *PHASE2.glob("*.json"), *PHASE3.glob("*"), TEMPLATE / "template.svg", TEMPLATE / "template_manifest.json"]
        before = {path: file_sha256(path) for path in protected if path.is_file()}
        with tempfile.TemporaryDirectory() as left, tempfile.TemporaryDirectory() as right:
            with self.assertRaises(HierarchicalRendererError):
                render_hierarchical_svg(runtime_dir=PHASE3, phase2_dir=PHASE2, module3_dir=MODULE3, output_dir=Path(left))
            with self.assertRaises(HierarchicalRendererError):
                render_hierarchical_svg(runtime_dir=PHASE3, phase2_dir=PHASE2, module3_dir=MODULE3, output_dir=Path(right))
            self.assertFalse(any(Path(left).iterdir()))
            self.assertFalse(any(Path(right).iterdir()))
        self.assertEqual(before, {path: file_sha256(path) for path in protected if path.is_file()})

    def test_validator_rejects_text_geometry_asset_and_new_card_tampering(self):
        def text(root): next(item for item in root.iter() if item.get("data-p2p-render-kind") == "text-line").text = "rewritten"
        self.assertIn("TEXT_CONTENT", self._codes(self._tamper_svg(text)))
        def geometry(root): next(item for item in root.iter() if item.get("data-p2p-render-kind") == "text-line").set("x", "999")
        self.assertIn("TEXT_GEOMETRY", self._codes(self._tamper_svg(geometry)))
        def alignment(root): next(item for item in root.iter() if item.get("data-p2p-render-kind") == "text-line").set("text-anchor", "start")
        self.assertIn("TEXT_ALIGNMENT", self._codes(self._tamper_svg(alignment)))
        def asset(root): next(item for item in root.iter() if item.get("data-p2p-render-kind") == "asset-image").set("href", "data:image/png;base64,AAAA")
        self.assertIn("ASSET_PAYLOAD_HASH", self._codes(self._tamper_svg(asset)))
        def card(root):
            group = next(item for item in root.iter() if item.get("data-p2p-render-kind") == "text")
            ET.SubElement(group, "{http://www.w3.org/2000/svg}rect", {"id": "bad-card", "data-p2p-rendered": "true", "x": "0", "y": "0", "width": "5", "height": "5", "fill": "#ffffff"})
        self.assertIn("UNDECLARED_RENDERED_SURFACE", self._codes(self._tamper_svg(card)))

    def test_validator_rejects_placeholder_palette_grounding_and_hash_tampering(self):
        def placeholder(root):
            target = next(item for item in root.iter() if item.get("data-p2p-object-type") == "Primitive")
            parent = next(item for item in root.iter() if target in list(item)); parent.remove(target)
        codes = self._codes(self._tamper_svg(placeholder)); self.assertTrue({"RUNTIME_SKELETON_MUTATION", "PLACEHOLDER_COVERAGE"} <= codes)
        def palette(root): next(item for item in root.iter() if item.get("data-p2p-render-kind") == "text-line").set("fill", "#ff0000")
        self.assertIn("PALETTE_VIOLATION", self._codes(self._tamper_svg(palette)))
        manifest = deepcopy(self.manifest); record = next(item for item in manifest["rendered_text"] if item["content_atom_id"]); record["grounding"]["source_ids"] = []
        report = validate_hierarchical_poster(poster_svg=OUTPUT / "poster_flow.svg", manifest=manifest, manifest_base_dir=OUTPUT)
        self.assertIn("TEXT_ATOM_GROUNDING", self._codes(report))
        manifest = deepcopy(self.manifest); manifest["rendered_text"][0]["design_token_id"] = "unknown-token"
        report = validate_hierarchical_poster(poster_svg=OUTPUT / "poster_flow.svg", manifest=manifest, manifest_base_dir=OUTPUT)
        self.assertIn("UNKNOWN_DESIGN_TOKEN", self._codes(report))
        manifest = deepcopy(self.manifest); manifest["runtime_provenance"]["runtime_template_sha256"] = "0" * 64
        report = validate_hierarchical_poster(poster_svg=OUTPUT / "poster_flow.svg", manifest=manifest, manifest_base_dir=OUTPUT)
        self.assertIn("RUNTIME_PROVENANCE_HASH", self._codes(report))
        manifest = deepcopy(self.manifest); manifest["embedded_assets"][0]["resolved_path"] = "../../../../../../etc/passwd"
        report = validate_hierarchical_poster(poster_svg=OUTPUT / "poster_flow.svg", manifest=manifest, manifest_base_dir=OUTPUT)
        self.assertIn("ASSET_RESOLVED_PATH", self._codes(report))
        manifest = deepcopy(self.manifest); manifest["direct_inputs"][0]["sha256"] = "0" * 64
        report = validate_hierarchical_poster(poster_svg=OUTPUT / "poster_flow.svg", manifest=manifest, manifest_base_dir=OUTPUT)
        self.assertIn("DIRECT_INPUT_HASH", self._codes(report))

    def test_validator_rejects_duplicates_script_external_url_and_painted_stroke(self):
        def duplicate_placeholder(root):
            parent = next(item for item in root.iter() if item.get("data-p2p-runtime-role") == "hierarchical-placeholder-root")
            target = next(item for item in root.iter() if item.get("data-p2p-placeholder") == "true")
            clone = deepcopy(target); clone.set("id", "duplicate-placeholder"); parent.append(clone)
        self.assertIn("DUPLICATE_PLACEHOLDER", self._codes(self._tamper_svg(duplicate_placeholder)))
        def duplicate_render(root):
            parent = next(item for item in root.iter() if item.get("data-p2p-runtime-role") == "hierarchical-placeholder-root")
            target = next(item for item in root.iter() if item.get("data-p2p-render-kind") == "text")
            clone = deepcopy(target); clone.set("id", "duplicate-render");
            for index, child in enumerate(clone.iter()):
                if child is not clone and child.get("id"): child.set("id", f"duplicate-render-child-{index}")
            parent.append(clone)
        self.assertIn("DUPLICATE_RENDERED_OBJECT", self._codes(self._tamper_svg(duplicate_render)))
        def script(root): ET.SubElement(root, "{http://www.w3.org/2000/svg}script", {"id": "bad-script"}).text = "alert(1)"
        self.assertIn("UNSAFE_SVG_ELEMENT", self._codes(self._tamper_svg(script)))
        def external(root): next(item for item in root.iter() if item.get("data-p2p-render-kind") == "asset-image").set("href", "https://example.invalid/asset.png")
        self.assertIn("UNSAFE_SVG_REFERENCE", self._codes(self._tamper_svg(external)))
        def stroke(root):
            group = next(item for item in root.iter() if item.get("data-p2p-render-kind") == "text")
            ET.SubElement(group, "{http://www.w3.org/2000/svg}rect", {"id": "bad-stroke", "data-p2p-rendered": "true", "x": "-1", "y": "-1", "width": "2", "height": "2", "fill": "none", "stroke": "#244f88", "stroke-width": "2"})
        self.assertIn("PAINTED_BOUNDS", self._codes(self._tamper_svg(stroke)))

    def test_unknown_primitive_and_missing_rendered_line_fail_contracts(self):
        with self.assertRaises(HierarchicalRendererError):
            primitive_atoms({"primitive_id": "bad", "primitive_type": "unknown", "grounding": {}, "payload": {}})
        def missing_line(root):
            group = next(item for item in root.iter() if item.get("data-p2p-render-kind") == "text" and len([child for child in item if child.tag.rsplit("}", 1)[-1] == "text"]) > 0)
            line = next(child for child in group if child.tag.rsplit("}", 1)[-1] == "text"); group.remove(line)
        codes = self._codes(self._tamper_svg(missing_line)); self.assertTrue({"TEXT_LINE_COUNT", "UNAPPROVED_VISIBLE_TEXT"} <= codes)

    def test_crop_source_caption_warning_policy_has_synthetic_coverage(self):
        self.assertEqual(crop_warning_records([{"source_id": "fig-a", "crop": False}]), [])
        warnings = crop_warning_records([{"source_id": "fig-a", "crop": True}])
        self.assertEqual(warnings[0]["code"], "FIGURE_SOURCE_CAPTION_CROP")

    def test_failed_render_writes_reports_without_partial_svg(self):
        with tempfile.TemporaryDirectory() as temporary:
            result = run_phase4a(runtime_dir=PHASE3, phase2_dir=PHASE2, module3_dir=Path(temporary) / "missing", output_dir=Path(temporary) / "out")
            self.assertEqual(result["status"], "failed")
            self.assertFalse((Path(temporary) / "out/poster_flow.svg").exists())
            self.assertTrue((Path(temporary) / "out/flow_render_manifest.json").is_file())
            self.assertTrue((Path(temporary) / "out/flow_render_report.json").is_file())

    def test_no_preview_phase4b_network_or_current_backend_changes(self):
        self.assertFalse(any(OUTPUT.glob("*.png")))
        self.assertFalse(self.manifest["phase_boundary"]["phase4b_invoked"])
        paths = [BACKEND / name for name in ("hierarchical_renderer.py", "hierarchical_full_validator.py", "hierarchical_phase4a.py")]
        forbidden = ("requests.", "httpx.", "urlopen(", "openai.", "anthropic.", "cairosvg", "refinement_loop(")
        for path in paths: self.assertFalse(any(marker in path.read_text(encoding="utf-8") for marker in forbidden), path)
        baseline = load_json(BASELINE)
        for record in baseline["source_templates"].values(): self.assertEqual(file_sha256(ROOT / record["template_svg_path"]), record["template_svg_sha256"])
        current = subprocess.run(["git", "diff", "--quiet", "--", "module4", ":(exclude)module4/experimental/svg_flow_backend/**"], cwd=ROOT, check=False)
        self.assertEqual(current.returncode, 0)


if __name__ == "__main__": unittest.main()
