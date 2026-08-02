"""Fragment-aware Runtime Template Compiler v2 integration and failure gates."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import re
import tempfile
import unittest
import xml.etree.ElementTree as ET

from module4.experimental.svg_flow_backend.fragment_runtime_template_compiler import (
    COMPILER_VERSION,
    RECORD_VERSION,
    compile_fragment_runtime_template,
)
from module4.experimental.svg_flow_backend.fragment_runtime_template_validator import (
    REPORT_VERSION,
    VALIDATOR_VERSION,
    validate_fragment_runtime_template,
)
from module4.experimental.svg_flow_backend.hierarchical_common import (
    file_sha256,
    load_json,
    write_json,
)
from module4.experimental.svg_flow_backend.hierarchical_phase3_capacity_v2 import (
    ALLOWED_OUTPUTS,
)


ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "module4/experimental/svg_flow_backend"
TEMPLATE = BACKEND / "templates/central_hero_v2"
PHASE2 = ROOT / "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase2"
MODULE3 = ROOT / "evaluation/svg-flow-hierarchical-v1/react/blue-contract-v2-copy-compact"
OUTPUT = ROOT / "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase3"
SVG_NS = "http://www.w3.org/2000/svg"


class FragmentRuntimePhase3V2Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.runtime = OUTPUT / "runtime_template.svg"
        cls.record = load_json(OUTPUT / "runtime_template_record.json")
        cls.validation = load_json(OUTPUT / "runtime_template_validation_report.json")
        cls.comparison = load_json(OUTPUT / "runtime_template_comparison_report.json")
        cls.assignment = load_json(PHASE2 / "resolved_fragment_assignment.json")
        cls.layout = load_json(PHASE2 / "flow_layout.json")
        cls.text_layout = load_json(PHASE2 / "flow_text_layout.json")

    @staticmethod
    def _codes(report):
        return {item["code"] for item in report["errors"]}

    def _tamper_svg(self, mutate):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        path = Path(temporary.name) / "runtime_template.svg"
        tree = ET.parse(self.runtime)
        mutate(tree.getroot())
        ET.indent(tree, space="  ")
        tree.write(path, encoding="utf-8", xml_declaration=True)
        record = deepcopy(self.record)
        elements = list(tree.getroot().iter())
        record["output"].update({
            "sha256": file_sha256(path),
            "element_count": len(elements),
            "element_id_count": sum(item.get("id") is not None for item in elements),
            "placeholder_count": sum(item.get("data-p2p-placeholder") == "true" for item in elements),
            "text_element_count": sum(item.tag.rsplit("}", 1)[-1] == "text" for item in elements),
            "image_element_count": sum(item.tag.rsplit("}", 1)[-1] == "image" for item in elements),
            "data_uri_count": path.read_bytes().lower().count(b"data:"),
        })
        return validate_fragment_runtime_template(
            runtime_svg=path, record=record, record_base_dir=OUTPUT,
        )

    def _tamper_input(self, role, mutate):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        record = deepcopy(self.record)
        entry = next(item for item in record["direct_inputs"] if item["role"] == role)
        original = (OUTPUT / entry["path"]).resolve()
        value = load_json(original)
        mutate(value)
        target = Path(temporary.name) / original.name
        write_json(target, value)
        entry.update({
            "path": str(target),
            "sha256": file_sha256(target),
            "schema_version": value.get("schema_version"),
            "artifact_type": value.get("artifact_type"),
            "document_id": value.get("document_id"),
        })
        return validate_fragment_runtime_template(
            runtime_svg=self.runtime, record=record, record_base_dir=OUTPUT,
        )

    def test_outputs_versions_and_phase_boundary(self):
        self.assertEqual({item.name for item in OUTPUT.iterdir() if item.is_file()}, ALLOWED_OUTPUTS)
        self.assertEqual(self.record["schema_version"], RECORD_VERSION)
        self.assertEqual(self.record["identity"]["compiler_version"], COMPILER_VERSION)
        self.assertEqual(self.validation["schema_version"], REPORT_VERSION)
        self.assertEqual(self.validation["validator_version"], VALIDATOR_VERSION)
        self.assertTrue(self.validation["valid"], self.validation)
        self.assertTrue(all(self.validation["checks"].values()))
        self.assertEqual(self.record["output"]["text_element_count"], 0)
        self.assertEqual(self.record["output"]["image_element_count"], 0)
        self.assertEqual(self.record["output"]["data_uri_count"], 0)
        self.assertTrue(all(value is False for key, value in self.record["phase_boundary"].items() if key.endswith("_invoked") or key.endswith("_generated") and key != "runtime_record_generated"))

    def test_fragment_structure_and_role_capacity_independence(self):
        hierarchy = self.record["hierarchy"]
        self.assertEqual((hierarchy["logical_macro_count"], hierarchy["home_fragment_count"], hierarchy["support_fragment_count"]), (4, 4, 2))
        self.assertEqual(hierarchy["macro_header_count"], 4)
        support = [item for item in hierarchy["fragment_records"] if item["route_id"] is not None]
        self.assertEqual({item["placement_role"] for item in support}, {"supporting", "closing"})
        self.assertTrue(all(item["target_slot_capacity_role"] == "support" for item in support))
        self.assertTrue(all(item["placement_role"] == item["destination_placement_role"] for item in support))
        self.assertTrue(all(item["placement_role_derivation_source"] == "manifest_route.destination_placement_role" for item in support))

    def test_macro_header_unique_and_support_has_none(self):
        root = ET.parse(self.runtime).getroot()
        placeholders = [item for item in root.iter() if item.get("data-p2p-placeholder") == "true"]
        headers = [item for item in placeholders if item.get("data-p2p-object-type") == "MacroHeader"]
        self.assertEqual(len(headers), 4)
        support_groups = [item for item in placeholders if item.get("data-p2p-placeholder-type") == "support_fragment"]
        self.assertEqual(len(support_groups), 2)
        for group in support_groups:
            self.assertFalse(any(item.get("data-p2p-placeholder-type") == "macro_header" for item in group.iter()))

    def test_hierarchy_and_visual_coverage(self):
        hierarchy = self.record["hierarchy"]
        self.assertEqual((hierarchy["subsection_count"], hierarchy["primitive_count"]), (14, 20))
        self.assertEqual((hierarchy["visual_count"], hierarchy["caption_count"], hierarchy["annotation_count"]), (3, 3, 2))
        assigned_visuals = [source_id for fragment in self.assignment["fragments"] for source_id in fragment["visual_source_ids"]]
        root = ET.parse(self.runtime).getroot()
        runtime_visuals = [item.get("data-p2p-visual-source-id") for item in root.iter() if item.get("data-p2p-object-type") == "Visual"]
        self.assertCountEqual(runtime_visuals, assigned_visuals)
        self.assertTrue(self.validation["checks"]["35_visual_source_hash"])

    def test_hero_bundle_stays_complete_and_geometry_is_verbatim(self):
        hero = next(item for item in self.assignment["fragments"] if item["placement_role"] == "hero")
        self.assertIsNone(hero["route_id"])
        self.assertTrue(hero["visual_source_ids"])
        container = next(item for item in self.layout["objects"] if item.get("fragment_id") == hero["fragment_id"] and item["object_type"] == "MacroSection")
        record = next(item for item in self.record["hierarchy"]["fragment_records"] if item["fragment_id"] == hero["fragment_id"])
        self.assertEqual(record["bbox"], container["bbox"])
        root = ET.parse(self.runtime).getroot()
        visual_groups = [item for item in root.iter() if item.get("data-p2p-object-type") == "Visual" and item.get("data-p2p-visual-source-id") in hero["visual_source_ids"]]
        self.assertEqual(len(visual_groups), len(hero["visual_source_ids"]))

    def test_typography_placeholders_are_verbatim_and_unpopulated(self):
        root = ET.parse(self.runtime).getroot()
        groups = {item.get("data-p2p-layout-object-id"): item for item in root.iter() if item.get("data-p2p-placeholder") == "true"}
        for block in self.text_layout["text_blocks"]:
            group = groups[block["layout_object_id"]]
            self.assertEqual(group.get("data-p2p-font-size-pt"), str(block["typography"]["font_size_pt"]).rstrip("0").rstrip("."))
            self.assertEqual(group.get("data-p2p-resolved-fill"), block["typography"]["fill"])
            self.assertEqual(group.get("data-p2p-text-anchor"), block["text_anchor"])
            self.assertEqual(group.get("data-p2p-line-count"), str(len(block["lines"])))
        self.assertEqual(sum(item.tag.rsplit("}", 1)[-1] == "text" for item in root.iter()), 0)

    def test_capacity_lineage_and_warnings_are_verbatim(self):
        plan = load_json(PHASE2 / "slot_capacity_plan.json")
        self.assertEqual(self.record["capacity_lineage"]["capacity_allocation_hash"], plan["allocation_hash"])
        self.assertEqual(self.record["warnings"], plan["warnings"])
        warning_codes = {item["code"] for item in self.record["warnings"]}
        self.assertTrue({"SLOT_SOFT_MAX_EXCEEDED", "SLOT_GROWTH_ALLOCATED", "SUPPORT_FRAGMENT_ALLOCATED", "FLOW_GROUP_NEAR_CAPACITY"} <= warning_codes)

    def test_runtime_hash_is_deterministic(self):
        source_hash = file_sha256(TEMPLATE / "template.svg")
        with tempfile.TemporaryDirectory() as left_dir, tempfile.TemporaryDirectory() as right_dir:
            left, _ = compile_fragment_runtime_template(
                source_svg=TEMPLATE / "template.svg", source_manifest=TEMPLATE / "template_manifest.json",
                phase2_dir=PHASE2, module3_dir=MODULE3, output_dir=Path(left_dir),
            )
            right, _ = compile_fragment_runtime_template(
                source_svg=TEMPLATE / "template.svg", source_manifest=TEMPLATE / "template_manifest.json",
                phase2_dir=PHASE2, module3_dir=MODULE3, output_dir=Path(right_dir),
            )
            self.assertEqual(file_sha256(left), file_sha256(right))
            self.assertEqual(file_sha256(left), self.record["output"]["sha256"])
        self.assertEqual(file_sha256(TEMPLATE / "template.svg"), source_hash)

    def test_validator_rejects_bbox_and_text_layout_mismatch(self):
        def bbox(root):
            target = next(item for item in root.iter() if item.get("data-p2p-placeholder") == "true")
            target.set("data-p2p-width", "999")
        self.assertIn("BBOX_MISMATCH", self._codes(self._tamper_svg(bbox)))

        def text(root):
            target = next(item for item in root.iter() if item.get("data-p2p-text-layout-ref"))
            target.set("data-p2p-text-contract-sha256", "0" * 64)
        self.assertIn("TEXT_LAYOUT_MISMATCH", self._codes(self._tamper_svg(text)))

    def test_validator_rejects_content_image_and_internal_value_leakage(self):
        def content(root):
            ET.SubElement(root, f"{{{SVG_NS}}}text").text = "authored content"
        self.assertIn("ACTUAL_CONTENT_LEAKAGE", self._codes(self._tamper_svg(content)))

        def image(root):
            ET.SubElement(root, f"{{{SVG_NS}}}image", {"href": "data:image/png;base64,AAAA"})
        codes = self._codes(self._tamper_svg(image))
        self.assertTrue({"UNSAFE_RESOURCE", "IMAGE_DATA_URI_LEAKAGE"} <= codes)

        internal_value = next(item["target_slot_id"] for item in self.assignment["fragments"] if item["route_id"] is not None)
        def internal(root):
            ET.SubElement(root, f"{{{SVG_NS}}}text").text = internal_value
        codes = self._codes(self._tamper_svg(internal))
        self.assertTrue({"ACTUAL_CONTENT_LEAKAGE", "INTERNAL_ROLE_VISIBLE_LEAKAGE"} <= codes)

    def test_validator_rejects_missing_and_duplicate_membership(self):
        report = self._tamper_input("resolved_fragment_assignment", lambda value: value["fragments"].pop())
        self.assertIn("FRAGMENT_COVERAGE", self._codes(report))

        def duplicate_subsection(value):
            value["fragments"][1]["subsection_ids"].append(value["fragments"][0]["subsection_ids"][0])
        self.assertIn("DUPLICATE_SUBSECTION", self._codes(self._tamper_input("resolved_fragment_assignment", duplicate_subsection)))

        def duplicate_primitive(value):
            value["fragments"][1]["primitive_ids"].append(value["fragments"][0]["primitive_ids"][0])
        self.assertIn("DUPLICATE_PRIMITIVE", self._codes(self._tamper_input("resolved_fragment_assignment", duplicate_primitive)))

    def test_validator_rejects_route_role_hash_and_capacity_tampering(self):
        def invalid_route(value):
            next(item for item in value["fragments"] if item["route_id"] is not None)["route_id"] = "undeclared-route"
        self.assertIn("INVALID_ROUTE", self._codes(self._tamper_input("resolved_fragment_assignment", invalid_route)))

        def role_mismatch(value):
            next(item for item in value["fragments"] if item["route_id"] is not None)["placement_role"] = "home"
        self.assertIn("FRAGMENT_PLACEMENT_ROLE_MISMATCH", self._codes(self._tamper_input("resolved_fragment_assignment", role_mismatch)))

        def route_hash(value):
            next(item for item in value["fragments"] if item["route_id"] is not None)["route_contract_sha256"] = "0" * 64
        self.assertIn("ROUTE_CONTRACT_HASH_MISMATCH", self._codes(self._tamper_input("resolved_fragment_assignment", route_hash)))

        self.assertIn("CAPACITY_PLAN_TAMPER", self._codes(self._tamper_input("slot_capacity_plan", lambda value: value.update(allocation_hash="0" * 64))))

    def test_validator_rejects_missing_destination_measurement_and_visual_hash(self):
        def remove_candidate(value):
            assignment = next(item for item in self.assignment["fragments"] if item["route_id"] is not None)
            value["candidates"] = [item for item in value["candidates"] if not (item.get("subsection_id") == assignment["subsection_ids"][0] and item.get("destination_slot_id") == assignment["target_slot_id"])]
        self.assertIn("DESTINATION_MEASUREMENT_MISSING", self._codes(self._tamper_input("candidate_typography_measurement", remove_candidate)))

        def visual_hash(value):
            value["integrity"]["visual_source_ids_sha256"] = "0" * 64
        self.assertIn("VISUAL_SOURCE_HASH_MISMATCH", self._codes(self._tamper_input("resolved_fragment_assignment", visual_hash)))

    def test_shadow_comparison_preserves_source_invariants_without_aesthetic_claim(self):
        self.assertTrue(all(value is True for key, value in self.comparison["invariants"].items() if isinstance(value, bool)))
        self.assertEqual(self.comparison["quality"]["aesthetic_judgment"], "not_performed")
        self.assertFalse(self.comparison["quality"]["renderer_invoked"])
        self.assertFalse(self.comparison["quality"]["preview_generated"])

    def test_core_has_no_paper_specific_branch_network_or_renderer_import(self):
        core = [
            BACKEND / "fragment_runtime_template_compiler.py",
            BACKEND / "fragment_runtime_template_validator.py",
            BACKEND / "fragment_runtime_template_comparison.py",
        ]
        paper_specific = re.compile(
            r"react|interaction loop|implication-slot|takeaway-slot|"
            r"method-text-to-right-support|closing-text-to-right-support|"
            r"poster-sec-|poster-subsec-|fig-\d|tbl-\d",
            re.IGNORECASE,
        )
        forbidden = (
            "requests.", "httpx.", "urlopen(", "openai.", "anthropic.",
            "hierarchical_renderer", "flow_renderer", "scaffold_renderer",
            "import cairosvg", "from PIL", "from module5", "import module5",
        )
        for path in core:
            source = path.read_text(encoding="utf-8")
            with self.subTest(path=path.name):
                self.assertIsNone(paper_specific.search(source))
                self.assertFalse(any(marker in source for marker in forbidden))


if __name__ == "__main__":
    unittest.main()
