"""Runtime Template Compiler and independent validator contracts for Phase 3."""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

from module4.experimental.svg_flow_backend.hierarchical_common import file_sha256, load_json
from module4.experimental.svg_flow_backend.hierarchical_phase3 import ALLOWED_OUTPUTS, run_phase3
from module4.experimental.svg_flow_backend.runtime_template_compiler import (
    COMPILER_VERSION, DERIVATION_RULE_HASH, RuntimeTemplateCompilerError, _build_runtime_svg,
    compile_runtime_template,
)
from module4.experimental.svg_flow_backend.runtime_template_validator import LEGACY_DERIVATION_RULE_HASH, validate_runtime_template


ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "module4/experimental/svg_flow_backend"
TEMPLATE = BACKEND / "templates/method_heavy_v2"
MODULE3 = ROOT / "evaluation/svg-flow-hierarchical-v1/resnet/module3"
PHASE2 = ROOT / "evaluation/svg-flow-hierarchical-v1/resnet/module4-phase2"
OUTPUT = ROOT / "evaluation/svg-flow-hierarchical-v1/resnet/module4-phase3"
OLD_RUNTIME = ROOT / "evaluation/svg-flow-content-rich/resnet/runtime_template/template.svg"
OLD_RECORD = ROOT / "evaluation/svg-flow-content-rich/resnet/runtime_template_record.json"
BASELINE = ROOT / "evaluation/baselines/svg-flow-content-rich-blue-v2-20260731T163904Z/baseline_manifest.json"
SVG_NS = "http://www.w3.org/2000/svg"


class RuntimeTemplatePhase3Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.record = load_json(OUTPUT / "runtime_template_record.json")
        cls.validation = load_json(OUTPUT / "runtime_template_validation_report.json")
        cls.comparison = load_json(OUTPUT / "runtime_template_comparison_report.json")
        cls.layout = load_json(PHASE2 / "flow_layout.json")
        cls.text_layout = load_json(PHASE2 / "flow_text_layout.json")
        cls.fitted = load_json(PHASE2 / "fitted_poster_content.flow.json")
        cls.tokens = load_json(PHASE2 / "resolved_design_tokens.json")

    @staticmethod
    def _codes(report):
        return {item["code"] for item in report["errors"]}

    def _tamper_svg(self, mutate, *, update_record=True):
        temporary = tempfile.TemporaryDirectory(); self.addCleanup(temporary.cleanup)
        path = Path(temporary.name) / "runtime.svg"; path.write_bytes((OUTPUT / "runtime_template.svg").read_bytes())
        tree = ET.parse(path); mutate(tree.getroot()); ET.indent(tree, space="  "); tree.write(path, encoding="utf-8", xml_declaration=True)
        record = deepcopy(self.record)
        if update_record:
            elements = list(tree.getroot().iter())
            record["output"].update({
                "runtime_template_sha256": file_sha256(path), "element_count": len(elements),
                "element_id_count": sum(bool(item.get("id")) for item in elements),
                "embedded_image_count": sum(item.tag.rsplit("}", 1)[-1] == "image" for item in elements),
                "text_node_count": sum(item.tag.rsplit("}", 1)[-1] == "text" for item in elements),
            })
        return validate_runtime_template(runtime_svg=path, record=record, record_base_dir=OUTPUT)

    def test_phase3_outputs_and_versions(self):
        self.assertEqual({item.name for item in OUTPUT.iterdir() if item.is_file()}, ALLOWED_OUTPUTS)
        self.assertEqual(self.record["schema_version"], "2.0.0")
        self.assertEqual(self.record["backend"]["compiler_version"], COMPILER_VERSION)
        self.assertEqual(self.record["template"], {"template_family": "method-heavy", "template_id": "method_heavy_v2", "template_version": "2.0.0"})
        self.assertTrue(self.validation["valid"], self.validation)
        self.assertEqual(self.validation["errors"], [])
        self.assertEqual(self.comparison["comparison_mode"], "shadow_read_only")

    def test_compiler_rejects_pre_upgrade_phase2_hash_chain_without_mutation(self):
        protected = [TEMPLATE / "template.svg", TEMPLATE / "template_manifest.json", *MODULE3.glob("*.json"), *PHASE2.glob("*.json")]
        before = {path: file_sha256(path) for path in protected}
        with tempfile.TemporaryDirectory() as left_tmp, tempfile.TemporaryDirectory() as right_tmp:
            with self.assertRaises(RuntimeTemplateCompilerError):
                compile_runtime_template(source_svg=TEMPLATE / "template.svg", source_manifest=TEMPLATE / "template_manifest.json", phase2_dir=PHASE2, module3_dir=MODULE3, output_dir=Path(left_tmp))
            with self.assertRaises(RuntimeTemplateCompilerError):
                compile_runtime_template(source_svg=TEMPLATE / "template.svg", source_manifest=TEMPLATE / "template_manifest.json", phase2_dir=PHASE2, module3_dir=MODULE3, output_dir=Path(right_tmp))
            self.assertFalse(any(Path(left_tmp).iterdir()))
            self.assertFalse(any(Path(right_tmp).iterdir()))
        self.assertEqual(before, {path: file_sha256(path) for path in protected})

    def test_direct_inputs_rule_hash_and_runtime_hash_are_complete(self):
        roles = {item["artifact_role"]: item for item in self.record["direct_inputs"]}
        expected = {"source_template_svg", "source_template_manifest", "resolved_design_tokens", "typography_measurement", "flow_layout", "flow_text_layout", "fitted_content", "poster_content", "poster_assets", "template_selection", "slot_assignment", "phase2_feasibility"}
        self.assertEqual(set(roles), expected)
        for role, item in roles.items():
            actual = file_sha256((OUTPUT / item["path"]).resolve())
            if role == "source_template_manifest":
                self.assertNotEqual(actual, item["sha256"])
            else:
                self.assertEqual(actual, item["sha256"])
        expected_rule_hash = DERIVATION_RULE_HASH if self.tokens.get("design_contract_version") == "2.0.0" else LEGACY_DERIVATION_RULE_HASH
        self.assertEqual(self.record["derivation"]["derivation_rule_hash"], expected_rule_hash)
        self.assertEqual(file_sha256(OUTPUT / "runtime_template.svg"), self.record["output"]["runtime_template_sha256"])

    def test_hierarchy_placeholders_and_metadata_are_complete(self):
        records = self.record["hierarchy"]["placeholder_records"]
        by_type = {}
        for item in records: by_type.setdefault(item["object_type"], []).append(item)
        self.assertEqual(len(records), 124)
        self.assertEqual({key: len(by_type[key]) for key in ("MacroSection", "Subsection", "Primitive", "Visual", "Caption", "Annotation", "Header")}, {"MacroSection": 4, "Subsection": 12, "Primitive": 24, "Visual": 4, "Caption": 4, "Annotation": 3, "Header": 1})
        self.assertEqual(self.record["hierarchy"]["coverage"], {"macro_sections": 4, "subsections": 12, "primitives": 24, "visuals": 4, "captions": 4, "annotations": 3})
        self.assertTrue(all(item["bbox_reference"].startswith("flow_layout.json#objects/") for item in records))

    def test_header_uses_phase2_typography_and_optional_components_are_absent(self):
        authors = next(item for item in self.text_layout["text_blocks"] if item["text_role"] == "authors")
        self.assertEqual(authors["typography"]["font_size_pt"], 72)
        raw = (OUTPUT / "runtime_template.svg").read_text(encoding="utf-8")
        self.assertIn('data-p2p-font-size-pt="72"', raw)
        self.assertNotIn('data-p2p-font-size-pt="88"', raw)
        root = ET.parse(OUTPUT / "runtime_template.svg").getroot()
        for role in ("poster_title", "authors", "macro_section_title"):
            blocks = [item for item in self.text_layout["text_blocks"] if item["text_role"] == role]
            for block in blocks:
                placeholder = next(item for item in root.iter() if item.get("data-p2p-layout-object-id") == block["layout_object_id"])
                self.assertEqual((placeholder.get("data-p2p-alignment"), placeholder.get("data-p2p-text-anchor")), ("center", "middle"))
                self.assertAlmostEqual(float(placeholder.get("data-p2p-anchor-x")), block["anchor_x"])
        self.assertEqual(self.record["header_components"]["affiliations"], {"state": "absent", "placeholder_ids": []})
        self.assertEqual(self.record["header_components"]["logos"], {"state": "absent", "placeholder_ids": []})

    def test_discussion_title_and_internal_slot_id_are_separate(self):
        root = ET.parse(OUTPUT / "runtime_template.svg").getroot()
        macro = next(item for item in root.iter() if item.get("data-p2p-layout-object-id") == "poster-sec-004")
        self.assertEqual(macro.get("data-p2p-display-title"), "Discussion")
        self.assertEqual(macro.get("data-p2p-slot-id"), "limitation-slot")
        self.assertNotEqual(macro.get("data-p2p-display-title"), macro.get("data-p2p-slot-id"))
        self.assertEqual(sum(item.tag.rsplit("}", 1)[-1] == "text" for item in root.iter()), 0)

    def test_double_line_macro_header_consumes_given_bbox_without_reflow(self):
        layout = deepcopy(self.layout); text_layout = deepcopy(self.text_layout)
        header = next(item for item in layout["objects"] if item["object_type"] == "MacroHeader" and item["parent_id"] == "poster-sec-003")
        header["bbox"]["height"] = 43.25
        title = next(item for item in text_layout["text_blocks"] if item["text_role"] == "macro_section_title" and item["text"].startswith("Experiments"))
        title["lines"] = ["Experiments &", "Results"]
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "runtime.svg"
            _build_runtime_svg(source_svg=TEMPLATE / "template.svg", layout=layout, text_layout=text_layout, fitted=self.fitted, tokens=self.tokens, layout_sha256="a" * 64, text_layout_sha256="b" * 64, build_id="sha256:" + "c" * 64, output_path=path)
            root = ET.parse(path).getroot()
            shape = next(item for item in root.iter() if item.get("data-p2p-layout-object-id") == header["id"] and item.tag.rsplit("}", 1)[-1] == "rect")
            self.assertEqual(float(shape.get("height")), 43.25)

    def test_near_capacity_is_warning_only_and_geometry_is_exact(self):
        warning = next(item for item in self.record["warnings"] if item["code"] == "COLUMN_NEAR_CAPACITY")
        self.assertEqual((warning["used_height"], warning["available_height"], warning["remaining_height"]), (689.568, 690.0, 0.432))
        self.assertEqual(warning["severity"], "warning")
        self.assertTrue(self.validation["valid"])

    def test_validator_rejects_direct_input_tampering(self):
        roles = ("source_template_svg", "source_template_manifest", "flow_layout", "flow_text_layout")
        for role in roles:
            with self.subTest(role=role), tempfile.TemporaryDirectory() as temporary:
                record = deepcopy(self.record); entry = next(item for item in record["direct_inputs"] if item["artifact_role"] == role)
                original = (OUTPUT / entry["path"]).resolve(); tampered = Path(temporary) / original.name
                tampered.write_bytes(original.read_bytes() + b"\n")
                entry["path"] = str(tampered)
                report = validate_runtime_template(runtime_svg=OUTPUT / "runtime_template.svg", record=record, record_base_dir=OUTPUT)
                self.assertIn("DIRECT_INPUT_HASH", self._codes(report))

    def test_validator_rejects_record_and_runtime_hash_tampering(self):
        record = deepcopy(self.record); record["derivation"]["derivation_rule_hash"] = "0" * 64
        report = validate_runtime_template(runtime_svg=OUTPUT / "runtime_template.svg", record=record, record_base_dir=OUTPUT)
        self.assertIn("DERIVATION_RULE_HASH", self._codes(report))
        report = self._tamper_svg(lambda root: root.set("data-test-tamper", "true"), update_record=False)
        self.assertIn("RUNTIME_HASH", self._codes(report))

    def test_validator_rejects_bbox_duplicate_and_missing_hierarchy(self):
        report = self._tamper_svg(lambda root: next(item for item in root.iter() if item.get("data-p2p-placeholder") == "true").set("data-p2p-x", "999"))
        self.assertIn("BBOX_MISMATCH", self._codes(report))
        def duplicate(root):
            items = [item for item in root.iter() if item.get("id")]; items[1].set("id", items[0].get("id"))
        self.assertIn("DUPLICATE_ELEMENT_ID", self._codes(self._tamper_svg(duplicate)))
        for object_type, code in (("MacroHeader", "PLACEHOLDER_COVERAGE"), ("Subsection", "PLACEHOLDER_COVERAGE"), ("Primitive", "PLACEHOLDER_COVERAGE")):
            def remove(root, wanted=object_type):
                target = next(item for item in root.iter() if item.get("data-p2p-object-type") == wanted)
                parent = next(item for item in root.iter() if target in list(item)); parent.remove(target)
            with self.subTest(object_type=object_type):
                self.assertIn(code, self._codes(self._tamper_svg(remove)))

    def test_validator_rejects_token_palette_content_image_and_legacy_patch(self):
        def unknown(root): next(item for item in root.iter() if item.get("data-p2p-placeholder") == "true").set("data-p2p-design-token-id", "unknown-token")
        self.assertIn("UNKNOWN_DESIGN_TOKEN", self._codes(self._tamper_svg(unknown)))
        def palette(root): ET.SubElement(next(item for item in root.iter() if item.get("data-p2p-runtime-role") == "hierarchical-placeholder-root"), f"{{{SVG_NS}}}rect", {"id": "bad-color", "data-p2p-runtime-generated": "true", "data-p2p-layout-object-id": "header-slot", "x": "0", "y": "0", "width": "1189", "height": "132", "fill": "#ff0000"})
        self.assertIn("PALETTE_VIOLATION", self._codes(self._tamper_svg(palette)))
        def content(root): ET.SubElement(next(item for item in root.iter() if item.get("data-p2p-runtime-role") == "hierarchical-placeholder-root"), f"{{{SVG_NS}}}text").text = "unapproved body"
        self.assertIn("BODY_TEXT_LEAKAGE", self._codes(self._tamper_svg(content)))
        def image(root): ET.SubElement(next(item for item in root.iter() if item.get("data-p2p-runtime-role") == "hierarchical-placeholder-root"), f"{{{SVG_NS}}}image", {"href": "data:image/png;base64,AAAA"})
        image_codes = self._codes(self._tamper_svg(image)); self.assertTrue({"EMBEDDED_IMAGE", "UNSAFE_SVG_REFERENCE"} <= image_codes)
        def legacy(root): root.set("data-evaluation_patch", "header_author_max_size_pt")
        self.assertIn("LEGACY_PATCH_METADATA", self._codes(self._tamper_svg(legacy)))

    def test_validator_rejects_runtime_alignment_override(self):
        def alignment(root):
            target = next(item for item in root.iter() if item.get("data-p2p-placeholder-type") == "header_title")
            target.set("data-p2p-text-anchor", "start")
        self.assertIn("ALIGNMENT_MISMATCH", self._codes(self._tamper_svg(alignment)))

        def anchor(root):
            target = next(item for item in root.iter() if item.get("data-p2p-placeholder-type") == "macro_title")
            target.set("data-p2p-anchor-x", target.get("data-p2p-x"))
        self.assertIn("ALIGNMENT_MISMATCH", self._codes(self._tamper_svg(anchor)))

    def test_validator_rejects_invalid_xml(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "bad.svg"; path.write_text("<svg><g></svg>", encoding="utf-8")
            report = validate_runtime_template(runtime_svg=path, record=self.record, record_base_dir=OUTPUT)
            self.assertIn("INVALID_XML", self._codes(report))

    def test_phase3_orchestrator_rejects_stale_phase2_before_renderer(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaises(RuntimeTemplateCompilerError):
                run_phase3(phase2_dir=PHASE2, module3_dir=MODULE3, output_dir=Path(temporary), template_svg=TEMPLATE / "template.svg", template_manifest=TEMPLATE / "template_manifest.json", old_runtime_svg=OLD_RUNTIME, old_runtime_record=OLD_RECORD)
            self.assertFalse(any(Path(temporary).iterdir()))

    def test_baseline_phase_artifacts_source_template_and_current_backend_unchanged(self):
        baseline = load_json(BASELINE)
        self.assertEqual(file_sha256(TEMPLATE / "template.svg"), "186ac28b731fd13b70c6a1cac928a91a93c37476a6b83710d5a0d63f91e59b8a")
        for record in baseline["source_templates"].values():
            self.assertEqual(file_sha256(ROOT / record["template_svg_path"]), record["template_svg_sha256"])
        current = subprocess.run(["git", "diff", "--quiet", "--", "module4", ":(exclude)module4/experimental/svg_flow_backend/**"], cwd=ROOT, check=False)
        self.assertEqual(current.returncode, 0)

    def test_no_external_api_network_or_renderer_imports(self):
        paths = [BACKEND / name for name in ("runtime_template_compiler.py", "runtime_template_validator.py", "runtime_template_comparison.py", "hierarchical_phase3.py")]
        forbidden = ("requests.", "httpx.", "urlopen(", "openai.", "anthropic.", "flow_renderer", "scaffold_renderer", "import cairosvg", "from PIL")
        for path in paths:
            source = path.read_text(encoding="utf-8")
            with self.subTest(path=path.name): self.assertFalse(any(marker in source for marker in forbidden))


if __name__ == "__main__":
    unittest.main()
