"""Fragment-aware Hierarchical SVG Population and Full Validator v3 gates."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import base64
import re
import tempfile
import unittest
import xml.etree.ElementTree as ET

from module4.experimental.svg_flow_backend.fragment_hierarchical_full_validator import (
    validate_fragment_hierarchical_poster,
)
from module4.experimental.svg_flow_backend.fragment_hierarchical_renderer import (
    RENDERER_VERSION,
    render_fragment_hierarchical_svg,
)
from module4.experimental.svg_flow_backend.hierarchical_common import file_sha256, load_json, write_json
from module4.experimental.svg_flow_backend.hierarchical_phase4a_capacity_v2 import ALLOWED_OUTPUTS


ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "module4/experimental/svg_flow_backend"
MODULE3 = ROOT / "evaluation/svg-flow-hierarchical-v1/react/blue-contract-v2-copy-compact"
PHASE2 = ROOT / "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase2"
PHASE3 = ROOT / "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase3"
OUTPUT = ROOT / "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase4a"
SVG_NS = "http://www.w3.org/2000/svg"


class FragmentPhase4AV2Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.poster = OUTPUT / "poster_flow.svg"
        cls.manifest = load_json(OUTPUT / "flow_render_manifest.json")
        cls.report = load_json(OUTPUT / "flow_render_report.json")
        cls.layout = load_json(PHASE2 / "flow_layout.json")
        cls.text_layout = load_json(PHASE2 / "flow_text_layout.json")
        cls.assignment = load_json(PHASE2 / "resolved_fragment_assignment.json")
        cls.content = load_json(MODULE3 / "poster_content.flow.json")

    @staticmethod
    def _codes(report):
        return {item["code"] for item in report["errors"]}

    def _tamper_svg(self, mutate):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        path = Path(temporary.name) / "poster.svg"
        tree = ET.parse(self.poster)
        mutate(tree.getroot())
        ET.indent(tree, space="  ")
        tree.write(path, encoding="utf-8", xml_declaration=True)
        manifest = deepcopy(self.manifest)
        elements = list(tree.getroot().iter())
        consumption = manifest["hierarchy"]["placeholder_consumption"]
        manifest["output"].update({
            "poster_svg_sha256": file_sha256(path),
            "svg_element_count": len(elements),
            "svg_element_id_count": sum(item.get("id") is not None for item in elements),
            "svg_group_count": sum(item.tag.rsplit("}", 1)[-1] == "g" for item in elements),
            "svg_text_element_count": sum(item.tag.rsplit("}", 1)[-1] == "text" for item in elements),
            "svg_image_element_count": sum(item.tag.rsplit("}", 1)[-1] == "image" for item in elements),
            "runtime_placeholder_count": sum(item.get("data-p2p-placeholder") == "true" for item in elements),
            "populated_placeholder_count": sum(item["consumption_mode"] == "populated" for item in consumption),
            "structural_placeholder_count": sum(item["consumption_mode"] == "structural" for item in consumption),
            "embedded_image_count": sum(item.tag.rsplit("}", 1)[-1] == "image" for item in elements),
            "bullet_marker_count": sum(item.get("data-p2p-render-kind") == "bullet-marker" for item in elements),
        })
        return validate_fragment_hierarchical_poster(
            poster_svg=path, manifest=manifest, manifest_base_dir=OUTPUT,
        )

    def _tamper_manifest(self, mutate):
        manifest = deepcopy(self.manifest)
        mutate(manifest)
        return validate_fragment_hierarchical_poster(
            poster_svg=self.poster, manifest=manifest, manifest_base_dir=OUTPUT,
        )

    def _tamper_input(self, role, mutate):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        manifest = deepcopy(self.manifest)
        entry = next(item for item in manifest["direct_inputs"] if item["role"] == role)
        original = (OUTPUT / entry["path"]).resolve()
        value = load_json(original)
        mutate(value)
        target = Path(temporary.name) / original.name
        write_json(target, value)
        entry.update({"path": str(target), "sha256": file_sha256(target)})
        if role == "flow_layout":
            manifest["geometry_truth"]["sha256"] = entry["sha256"]
        if role == "flow_text_layout":
            manifest["text_truth"]["sha256"] = entry["sha256"]
        return validate_fragment_hierarchical_poster(
            poster_svg=self.poster, manifest=manifest, manifest_base_dir=OUTPUT,
        )

    def test_outputs_versions_full_validation_and_no_preview(self):
        self.assertEqual({item.name for item in OUTPUT.iterdir() if item.is_file()}, ALLOWED_OUTPUTS)
        self.assertEqual(self.manifest["schema_version"], "3.0.0")
        self.assertEqual(self.manifest["identity"]["renderer_version"], RENDERER_VERSION)
        self.assertEqual(self.report["schema_version"], "3.0.0")
        self.assertTrue(self.report["valid"], self.report)
        self.assertEqual(len(self.report["checks"]), 30)
        self.assertTrue(all(item["status"] == "passed" for item in self.report["checks"].values()))
        self.assertFalse(any(path.suffix.lower() == ".png" for path in OUTPUT.iterdir()))

    def test_fragment_counts_roles_and_macro_headers(self):
        counts = self.manifest["hierarchy"]["counts"]
        self.assertEqual((counts["logical_macro_sections"], counts["home_fragments"], counts["support_fragments"]), (4, 4, 2))
        self.assertEqual((counts["macro_headers"], counts["subsections"], counts["primitives"]), (4, 14, 20))
        self.assertEqual(self.manifest["hierarchy"]["placement_role_distribution"], {"closing": 1, "evidence": 1, "hero": 1, "home": 2, "supporting": 1})
        root = ET.parse(self.poster).getroot()
        macro_groups = [item for item in root.iter() if item.get("data-p2p-render-kind") == "text" and item.get("data-p2p-text-role") == "macro_section_title"]
        self.assertEqual(len(macro_groups), 4)
        self.assertEqual({item.get("data-p2p-macro-section-id") for item in macro_groups}, {item["section_id"] for item in self.content["macro_sections"]})

    def test_supporting_and_closing_are_metadata_not_visible_titles(self):
        support = [item for item in self.manifest["hierarchy"]["fragment_records"] if item["route_id"] is not None]
        self.assertEqual({item["placement_role"] for item in support}, {"supporting", "closing"})
        self.assertTrue(all(item["target_slot_capacity_role"] == "support" for item in support))
        root = ET.parse(self.poster).getroot()
        visible = {(item.text or "").strip() for item in root.iter() if item.tag.rsplit("}", 1)[-1] == "text"}
        internal = {value for item in support for value in (item["fragment_id"], item["target_slot_id"], item["route_id"], item["placement_role"], item["target_slot_capacity_role"])}
        self.assertTrue(visible.isdisjoint(internal))
        for fragment in support:
            groups = [item for item in root.iter() if item.get("data-p2p-render-kind") == "text" and item.get("data-p2p-fragment-id") == fragment["fragment_id"]]
            self.assertFalse(any(item.get("data-p2p-text-role") == "macro_section_title" for item in groups))

    def test_text_color_typography_and_alignment_contract(self):
        root = ET.parse(self.poster).getroot()
        groups = {item.get("data-p2p-text-block-id"): item for item in root.iter() if item.get("data-p2p-render-kind") == "text"}
        for block in self.text_layout["text_blocks"]:
            group = groups[block["id"]]
            typography = block["typography"]
            self.assertEqual(group.get("data-p2p-color-role"), typography["color_role"])
            self.assertEqual(group.get("data-p2p-resolved-fill"), typography["fill"])
            self.assertEqual(float(group.get("data-p2p-font-size-pt")), typography["font_size_pt"])
            self.assertEqual(int(group.get("data-p2p-font-weight")), typography["font_weight"])
            self.assertEqual((group.get("data-p2p-alignment"), group.get("data-p2p-text-anchor")), (block["alignment"], block["text_anchor"]))
            if block["text_role"] in {"body", "bullet", "evidence_interpretation", "comparison_body", "numbered_step"}:
                self.assertEqual(typography["fill"], "#1f2933")
            if block["text_role"] == "subsection_title":
                self.assertEqual((typography["font_size_pt"], typography["font_weight"], typography["fill"]), (34.0, 700, "#244f88"))

    def test_comparison_geometry_is_symmetric_and_verbatim(self):
        cells = [item for item in self.layout["objects"] if item["object_type"] == "ComparisonItem"]
        grouped = {}
        for cell in cells:
            grouped.setdefault(cell["parent_id"], []).append(cell)
            self.assertEqual((cell["content_insets"]["padding_left"], cell["content_insets"]["padding_right"]), (3.5, 3.5))
        for pair in grouped.values():
            pair.sort(key=lambda item: item["flow_order"])
            left, right = pair
            self.assertEqual((left["bbox"]["width"], left["bbox"]["height"]), (right["bbox"]["width"], right["bbox"]["height"]))
            self.assertAlmostEqual(right["bbox"]["x"] - left["bbox"]["x"] - left["bbox"]["width"], 4.0)

    def test_primitive_types_bullets_steps_example_interpretation_limitation_takeaway(self):
        expected = {"bullet_list", "numbered_steps", "comparison", "example_box", "figure", "figure_caption", "figure_annotation", "evidence_interpretation", "limitation_callout", "takeaway"}
        counts = self.manifest["hierarchy"]["primitive_type_counts"]
        self.assertEqual(set(counts), expected)
        self.assertEqual(self.manifest["output"]["bullet_marker_count"], 11)
        roles = {item["text_role"] for item in self.manifest["rendered_text"]}
        self.assertTrue({"numbered_step", "example_box_body", "evidence_interpretation", "takeaway"} <= roles)

    def test_visual_embedding_caption_annotation_and_hero_bundle(self):
        self.assertEqual((self.manifest["hierarchy"]["counts"]["visuals"], self.manifest["hierarchy"]["counts"]["captions"], self.manifest["hierarchy"]["counts"]["annotations"]), (3, 3, 2))
        root = ET.parse(self.poster).getroot()
        images = [item for item in root.iter() if item.tag.rsplit("}", 1)[-1] == "image"]
        self.assertEqual(len(images), 3)
        for image in images:
            self.assertTrue(image.get("href", "").startswith("data:image/png;base64,"))
            payload = base64.b64decode(image.get("href").split(",", 1)[1], validate=True)
            source_id = image.get("data-p2p-visual-source-id")
            record = next(item for item in self.manifest["embedded_assets"] if item["source_id"] == source_id)
            import hashlib
            self.assertEqual(hashlib.sha256(payload).hexdigest(), record["payload_sha256"])
        hero = next(item for item in self.assignment["fragments"] if item["placement_role"] == "hero")
        self.assertIsNone(hero["route_id"])
        self.assertEqual([item["source_id"] for item in self.manifest["embedded_assets"] if item["placement_role"] == "hero"], hero["visual_source_ids"])

    def test_runtime_placeholder_consumption_and_skeleton(self):
        consumption = self.manifest["hierarchy"]["placeholder_consumption"]
        self.assertEqual(len(consumption), 132)
        self.assertTrue(all(item["consumption_count"] == 1 for item in consumption))
        self.assertEqual(self.manifest["output"]["populated_placeholder_count"] + self.manifest["output"]["structural_placeholder_count"], 132)
        self.assertEqual(self.report["metrics"]["runtime_skeleton_sha256"], self.report["metrics"]["runtime_source_skeleton_sha256"])

    def test_capacity_warnings_are_verbatim(self):
        plan = load_json(PHASE2 / "slot_capacity_plan.json")
        self.assertEqual(self.manifest["warnings"], plan["warnings"])
        self.assertEqual(self.report["warnings"], plan["warnings"])
        self.assertTrue({"SLOT_SOFT_MAX_EXCEEDED", "SLOT_GROWTH_ALLOCATED", "SUPPORT_FRAGMENT_ALLOCATED", "FLOW_GROUP_NEAR_CAPACITY"} <= {item["code"] for item in plan["warnings"]})

    def test_deterministic_svg_hash(self):
        with tempfile.TemporaryDirectory() as left_dir, tempfile.TemporaryDirectory() as right_dir:
            left, _ = render_fragment_hierarchical_svg(runtime_dir=PHASE3, phase2_dir=PHASE2, module3_dir=MODULE3, output_dir=Path(left_dir))
            right, _ = render_fragment_hierarchical_svg(runtime_dir=PHASE3, phase2_dir=PHASE2, module3_dir=MODULE3, output_dir=Path(right_dir))
            self.assertEqual(file_sha256(left), file_sha256(right))
            self.assertEqual(file_sha256(left), self.manifest["output"]["poster_svg_sha256"])

    def test_validator_rejects_missing_and_duplicate_placeholder(self):
        def missing(root):
            target = next(item for item in root.iter() if item.get("data-p2p-placeholder") == "true")
            parent = next(item for item in root.iter() if target in list(item))
            parent.remove(target)
        self.assertIn("PLACEHOLDER_COVERAGE", self._codes(self._tamper_svg(missing)))

        def duplicate(root):
            target = next(item for item in root.iter() if item.get("data-p2p-placeholder") == "true")
            root.append(deepcopy(target))
        codes = self._codes(self._tamper_svg(duplicate))
        self.assertTrue({"DUPLICATE_SVG_ID", "PLACEHOLDER_CARDINALITY"} <= codes)

    def test_validator_rejects_role_and_route_hash_tampering(self):
        def role(manifest):
            next(item for item in manifest["hierarchy"]["fragment_records"] if item["route_id"] is not None)["placement_role"] = "home"
        self.assertIn("FRAGMENT_LINEAGE", self._codes(self._tamper_manifest(role)))

        def route_hash(manifest):
            next(item for item in manifest["hierarchy"]["fragment_records"] if item["route_id"] is not None)["route_contract_sha256"] = "0" * 64
        self.assertIn("FRAGMENT_LINEAGE", self._codes(self._tamper_manifest(route_hash)))

    def test_validator_rejects_layout_text_color_and_padding_tampering(self):
        def layout(value):
            next(item for item in value["objects"] if item["object_type"] == "ComparisonItem")["content_insets"]["padding_left"] = 1.0
        self.assertIn("COMPARISON_CELL_INSET", self._codes(self._tamper_input("flow_layout", layout)))

        def text_layout(value):
            value["text_blocks"][0]["line_boxes"][0]["baseline_y"] += 1
        self.assertIn("LINE_BOX_BASELINE", self._codes(self._tamper_input("flow_text_layout", text_layout)))

        def color(root):
            target = next(item for item in root.iter() if item.get("data-p2p-render-kind") == "text-line")
            target.set("fill", "#ff00ff")
        self.assertIn("UNKNOWN_RENDER_COLOR", self._codes(self._tamper_svg(color)))

    def test_validator_rejects_asset_payload_script_and_external_url(self):
        def payload(root):
            image = next(item for item in root.iter() if item.tag.rsplit("}", 1)[-1] == "image")
            image.set("href", "data:image/png;base64," + base64.b64encode(b"bad-png").decode("ascii"))
        self.assertIn("ASSET_PAYLOAD_HASH", self._codes(self._tamper_svg(payload)))

        def script(root):
            ET.SubElement(root, f"{{{SVG_NS}}}script").text = "alert(1)"
        self.assertIn("UNSAFE_SVG_ELEMENT", self._codes(self._tamper_svg(script)))

        def external(root):
            image = next(item for item in root.iter() if item.tag.rsplit("}", 1)[-1] == "image")
            image.set("href", "https://example.invalid/image.png")
        self.assertIn("EXTERNAL_RESOURCE", self._codes(self._tamper_svg(external)))

    def test_source_templates_unchanged_and_core_has_no_special_case_or_network(self):
        hashes = {
            "central_hero_v2": "b2210d428646991700446e29edc85072641024544e4951876ca6e68b96cfc63e",
            "method_heavy_v2": "186ac28b731fd13b70c6a1cac928a91a93c37476a6b83710d5a0d63f91e59b8a",
            "result_heavy_v2": "0d8ba2d39cbd0985295242b60fe9ba7e841929e546b7bd862159a8cafed1d108",
        }
        for template_id, expected in hashes.items():
            self.assertEqual(file_sha256(BACKEND / f"templates/{template_id}/template.svg"), expected)
        core = [BACKEND / "fragment_hierarchical_renderer.py", BACKEND / "fragment_hierarchical_full_validator.py"]
        specific = re.compile(r"react|reason only|act only|implication-slot|takeaway-slot|method-text-to-right-support|closing-text-to-right-support|poster-sec-|poster-subsec-|fig-\d|tbl-\d", re.I)
        forbidden = ("requests.", "httpx.", "urlopen(", "openai.", "anthropic.", "import cairosvg", "from PIL", "import module5", "from module5")
        for path in core:
            source = path.read_text(encoding="utf-8")
            with self.subTest(path=path.name):
                self.assertIsNone(specific.search(source))
                self.assertFalse(any(marker in source for marker in forbidden))


if __name__ == "__main__":
    unittest.main()
