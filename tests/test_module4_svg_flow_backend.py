"""Tests for the isolated Module 4 SVG flow experiment."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

from module4.experimental.svg_flow_backend.content_estimator import (
    estimate_slot_content,
    load_and_resolve_assignment,
)
from module4.experimental.svg_flow_backend.flow_engine import build_flow_layout
from module4.experimental.svg_flow_backend.models import (
    Box,
    TemplateProtocolError,
)
from module4.experimental.svg_flow_backend.scaffold_renderer import (
    render_scaffold,
)
from module4.experimental.svg_flow_backend.template_parser import (
    parse_template,
)
from module4.experimental.svg_flow_backend.validators import (
    validate_flow_layout,
    validate_parsed_template,
    validate_scaffold,
)


REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_ROOT = (
    REPO_ROOT / "module4" / "experimental" / "svg_flow_backend"
)
TEMPLATE_DIR = BACKEND_ROOT / "templates" / "react_flow_v1"
TEMPLATE_SVG = TEMPLATE_DIR / "template.svg"
TEMPLATE_MANIFEST = TEMPLATE_DIR / "template_manifest.json"
ASSIGNMENT = BACKEND_ROOT / "fixtures" / "react_slot_assignment.json"


class SVGFlowBackendTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.template = parse_template(TEMPLATE_SVG, TEMPLATE_MANIFEST)
        cls.resolved, cls.runtime = load_and_resolve_assignment(
            cls.template, ASSIGNMENT
        )

    def _mutated_files(
        self,
        *,
        svg_mutator=None,
        manifest_mutator=None,
    ) -> tuple[tempfile.TemporaryDirectory[str], Path, Path]:
        temporary = tempfile.TemporaryDirectory()
        root = Path(temporary.name)
        svg_text = TEMPLATE_SVG.read_text(encoding="utf-8")
        manifest = json.loads(TEMPLATE_MANIFEST.read_text(encoding="utf-8"))
        if svg_mutator:
            svg_text = svg_mutator(svg_text)
        if manifest_mutator:
            manifest_mutator(manifest)
        svg_path = root / "template.svg"
        manifest_path = root / "template_manifest.json"
        svg_path.write_text(svg_text, encoding="utf-8")
        manifest_path.write_text(
            json.dumps(manifest), encoding="utf-8"
        )
        return temporary, svg_path, manifest_path

    def _no_growth_template(self):
        slots = []
        for slot in self.template.slots:
            height_policy = replace(
                slot.height_policy,
                grow_weight=0,
            )
            if slot.id == "method-slot":
                slot = replace(
                    slot,
                    initial_box=Box(
                        slot.initial_box.x,
                        slot.initial_box.y,
                        slot.initial_box.width,
                        100,
                    ),
                    height_policy=replace(
                        height_policy,
                        min_height=70,
                        max_height=500,
                    ),
                )
            slots.append(replace(slot, height_policy=height_policy))
        groups = tuple(
            replace(group, max_gap=group.gap)
            for group in self.template.flow_groups
        )
        return replace(
            self.template,
            slots=tuple(slots),
            flow_groups=groups,
        )

    @staticmethod
    def _slot(layout, slot_id):
        return next(
            value for value in layout["slots"] if value["slot_id"] == slot_id
        )

    def test_valid_svg_template_and_parsed_schema(self) -> None:
        self.assertEqual(self.template.template_id, "react_flow_v1")
        self.assertEqual(len(self.template.columns), 3)
        self.assertEqual(len(self.template.slots), 9)
        self.assertEqual(self.template.canvas.width, 1189.0)
        self.assertEqual(self.template.canvas.height, 841.0)
        self.assertEqual(self.template.unit, "mm")
        self.assertEqual(
            self.template.typography_policy.header_title_font_weight,
            800,
        )
        self.assertEqual(
            self.template.typography_policy.section_title_font_weight,
            800,
        )
        report = validate_parsed_template(self.template.as_dict())
        self.assertTrue(report["valid"], report)
        self.assertEqual(
            self.template.surface_policy.content_slot_fill, "#ffffff"
        )

    def test_explicit_canvas_unit_must_match_manifest(self) -> None:
        temporary, svg, manifest = self._mutated_files(
            svg_mutator=lambda text: text.replace(
                'width="1189mm"',
                'width="1189px"',
                1,
            )
        )
        self.addCleanup(temporary.cleanup)
        with self.assertRaises(TemplateProtocolError) as caught:
            parse_template(svg, manifest)
        self.assertIn(
            "SVG_CANVAS_UNIT_MISMATCH",
            {issue.code for issue in caught.exception.issues},
        )

    def test_title_font_weight_must_be_valid(self) -> None:
        def mutate(value):
            value["typography"]["section_title_font_weight"] = 750

        temporary, svg, manifest = self._mutated_files(
            manifest_mutator=mutate
        )
        self.addCleanup(temporary.cleanup)
        with self.assertRaises(TemplateProtocolError) as caught:
            parse_template(svg, manifest)
        self.assertIn(
            "JSON_SCHEMA",
            {issue.code for issue in caught.exception.issues},
        )

    def test_every_flow_slot_surface_is_opaque_white(self) -> None:
        root = ET.parse(TEMPLATE_SVG).getroot()
        for group in root.iter():
            if (
                group.get("data-p2p-slot") != "true"
                or group.get("data-p2p-placement") != "flow"
            ):
                continue
            boxes = [
                child
                for child in group.iter()
                if child.get("data-p2p-slot-box") == "true"
            ]
            self.assertEqual(len(boxes), 1)
            self.assertEqual(boxes[0].get("fill"), "#ffffff")
            self.assertEqual(boxes[0].get("fill-opacity", "1"), "1")
            self.assertEqual(boxes[0].get("opacity", "1"), "1")

    def test_nonwhite_flow_slot_surface_is_rejected(self) -> None:
        temporary, svg, manifest = self._mutated_files(
            svg_mutator=lambda text: text.replace(
                'fill="#ffffff" stroke="#2f568f" stroke-width="2.2"\n'
                '          data-p2p-slot-box="true"',
                'fill="#eef4ff" stroke="#2f568f" stroke-width="2.2"\n'
                '          data-p2p-slot-box="true"',
                1,
            )
        )
        self.addCleanup(temporary.cleanup)
        with self.assertRaises(TemplateProtocolError) as caught:
            parse_template(svg, manifest)
        self.assertIn(
            "CONTENT_SURFACE_NOT_WHITE",
            {issue.code for issue in caught.exception.issues},
        )

    def test_missing_slot_id_is_rejected(self) -> None:
        temporary, svg, manifest = self._mutated_files(
            svg_mutator=lambda text: text.replace(
                'data-p2p-slot-id="context-slot"', "", 1
            )
        )
        self.addCleanup(temporary.cleanup)
        with self.assertRaises(TemplateProtocolError) as caught:
            parse_template(svg, manifest)
        self.assertIn("MISSING_SLOT_ID", {i.code for i in caught.exception.issues})

    def test_duplicate_slot_id_is_rejected(self) -> None:
        temporary, svg, manifest = self._mutated_files(
            svg_mutator=lambda text: text.replace(
                'data-p2p-slot-id="failure-slot"',
                'data-p2p-slot-id="context-slot"',
                1,
            )
        )
        self.addCleanup(temporary.cleanup)
        with self.assertRaises(TemplateProtocolError) as caught:
            parse_template(svg, manifest)
        self.assertIn(
            "DUPLICATE_SLOT_ID", {i.code for i in caught.exception.issues}
        )

    def test_illegal_column_is_rejected(self) -> None:
        def mutate(value):
            value["slots"][1]["column_id"] = "missing-column"

        temporary, svg, manifest = self._mutated_files(
            manifest_mutator=mutate
        )
        self.addCleanup(temporary.cleanup)
        with self.assertRaises(TemplateProtocolError) as caught:
            parse_template(svg, manifest)
        self.assertIn("INVALID_COLUMN", {i.code for i in caught.exception.issues})

    def test_flow_order_conflict_is_rejected(self) -> None:
        def mutate(value):
            value["flow_groups"][0]["slot_ids"].reverse()

        temporary, svg, manifest = self._mutated_files(
            manifest_mutator=mutate
        )
        self.addCleanup(temporary.cleanup)
        with self.assertRaises(TemplateProtocolError) as caught:
            parse_template(svg, manifest)
        self.assertIn(
            "FLOW_ORDER_CONFLICT", {i.code for i in caught.exception.issues}
        )

    def test_min_height_greater_than_max_is_rejected(self) -> None:
        def mutate(value):
            value["slots"][1]["height"]["min_height"] = 260

        temporary, svg, manifest = self._mutated_files(
            manifest_mutator=mutate
        )
        self.addCleanup(temporary.cleanup)
        with self.assertRaises(TemplateProtocolError) as caught:
            parse_template(svg, manifest)
        self.assertIn("HEIGHT_RANGE", {i.code for i in caught.exception.issues})

    def test_illegal_allowed_content_is_rejected(self) -> None:
        def mutate(value):
            value["slots"][1]["allowed_content"] = ["video"]

        temporary, svg, manifest = self._mutated_files(
            manifest_mutator=mutate
        )
        self.addCleanup(temporary.cleanup)
        with self.assertRaises(TemplateProtocolError) as caught:
            parse_template(svg, manifest)
        self.assertIn("JSON_SCHEMA", {i.code for i in caught.exception.issues})

    def test_normal_figure_uses_source_aspect_ratio(self) -> None:
        slot = self.template.slot_by_id["method-slot"]
        measurement, issues = estimate_slot_content(
            slot, self.runtime["method-slot"], unit=self.template.unit
        )
        self.assertFalse([issue for issue in issues if issue.severity == "error"])
        figure = measurement["figure"]
        self.assertAlmostEqual(
            figure["natural_height"],
            figure["available_width"] / figure["source_aspect_ratio"],
            places=3,
        )
        self.assertFalse(figure["crop"])

    def test_ultrawide_figure_reports_minimum_readability(self) -> None:
        runtime = deepcopy(self.runtime["failure-slot"])
        runtime["asset"]["aspect_ratio"] = 20.0
        slot = self.template.slot_by_id["failure-slot"]
        measurement, issues = estimate_slot_content(
            slot, runtime, unit=self.template.unit
        )
        self.assertLess(
            measurement["figure"]["fitted_height"],
            slot.figure_policy.min_readable_height,
        )
        self.assertIn(
            "FIGURE_BELOW_MIN_READABLE", {issue.code for issue in issues}
        )
        self.assertFalse(measurement["figure"]["crop"])

    def test_ultratall_figure_is_contained_without_crop(self) -> None:
        runtime = deepcopy(self.runtime["failure-slot"])
        runtime["asset"]["aspect_ratio"] = 0.2
        slot = self.template.slot_by_id["failure-slot"]
        measurement, _ = estimate_slot_content(
            slot, runtime, unit=self.template.unit
        )
        figure = measurement["figure"]
        self.assertEqual(figure["fitted_height"], slot.figure_policy.max_height)
        self.assertAlmostEqual(
            figure["fitted_width"],
            slot.figure_policy.max_height * 0.2,
            places=3,
        )
        self.assertTrue(figure["limited_by_max_height"])
        self.assertFalse(figure["crop"])

    def test_shorter_image_moves_following_slot_up(self) -> None:
        template = self._no_growth_template()
        normal = build_flow_layout(template, self.resolved, deepcopy(self.runtime))
        wide_runtime = deepcopy(self.runtime)
        wide_runtime["method-slot"]["asset"]["aspect_ratio"] = 3.0
        wide = build_flow_layout(template, self.resolved, wide_runtime)
        self.assertLess(
            self._slot(wide, "mechanism-slot")["bbox"]["y"],
            self._slot(normal, "mechanism-slot")["bbox"]["y"],
        )

    def test_taller_image_moves_following_slot_down(self) -> None:
        template = self._no_growth_template()
        wide_runtime = deepcopy(self.runtime)
        wide_runtime["method-slot"]["asset"]["aspect_ratio"] = 3.0
        wide = build_flow_layout(template, self.resolved, wide_runtime)
        tall_runtime = deepcopy(self.runtime)
        tall_runtime["method-slot"]["asset"]["aspect_ratio"] = 1.0
        tall = build_flow_layout(template, self.resolved, tall_runtime)
        self.assertGreater(
            self._slot(tall, "mechanism-slot")["bbox"]["y"],
            self._slot(wide, "mechanism-slot")["bbox"]["y"],
        )

    def test_multiple_slots_reflow_contiguously(self) -> None:
        layout = build_flow_layout(
            self.template, self.resolved, deepcopy(self.runtime)
        )
        group = next(
            value
            for value in layout["flow_groups"]
            if value["flow_group_id"] == "right-flow"
        )
        values = [self._slot(layout, slot_id) for slot_id in group["slot_ids"]]
        for previous, current in zip(values, values[1:]):
            self.assertAlmostEqual(
                current["bbox"]["y"],
                previous["bbox"]["y"]
                + previous["bbox"]["height"]
                + group["gap"]["actual"],
                places=3,
            )

    def test_anchored_element_does_not_move(self) -> None:
        layout = build_flow_layout(
            self.template, self.resolved, deepcopy(self.runtime)
        )
        header = self._slot(layout, "header-slot")
        self.assertEqual(header["bbox"], header["initial_bbox"])
        self.assertFalse(header["moved"])

    def test_flow_element_moves(self) -> None:
        layout = build_flow_layout(
            self.template, self.resolved, deepcopy(self.runtime)
        )
        failure = self._slot(layout, "failure-slot")
        self.assertNotEqual(
            failure["bbox"]["y"], failure["initial_bbox"]["y"]
        )
        self.assertTrue(failure["moved"])

    def test_column_overflow_is_structured_infeasibility(self) -> None:
        groups = tuple(
            replace(group, box=replace(group.box, height=120))
            if group.id == "center-flow"
            else group
            for group in self.template.flow_groups
        )
        template = replace(self.template, flow_groups=groups)
        layout = build_flow_layout(
            template, self.resolved, deepcopy(self.runtime)
        )
        self.assertEqual(layout["status"], "infeasible")
        self.assertIn(
            "FLOW_GROUP_INFEASIBLE",
            {issue["code"] for issue in layout["issues"]},
        )
        issue = next(
            issue
            for issue in layout["issues"]
            if issue["code"] == "FLOW_GROUP_INFEASIBLE"
        )
        self.assertEqual(
            issue["context"]["repair_order"],
            [
                "compress_gaps",
                "compress_slots_to_content_floor",
                "reclaim_low_grow_priority",
                "shrink_supporting_figures",
            ],
        )

    def test_supporting_figure_shrinks_only_to_readability_floor(self) -> None:
        slots = []
        for slot in self.template.slots:
            if slot.id == "failure-slot":
                slot = replace(
                    slot,
                    height_policy=replace(
                        slot.height_policy,
                        min_height=50,
                    ),
                )
            slots.append(slot)
        groups = tuple(
            replace(group, box=replace(group.box, height=215))
            if group.id == "left-flow"
            else group
            for group in self.template.flow_groups
        )
        template = replace(
            self.template,
            slots=tuple(slots),
            flow_groups=groups,
        )
        layout = build_flow_layout(
            template, self.resolved, deepcopy(self.runtime)
        )
        left = next(
            group
            for group in layout["flow_groups"]
            if group["flow_group_id"] == "left-flow"
        )
        shrink = next(
            event
            for event in left["repair_log"]
            if event["phase"] == "shrink_supporting_figures"
        )
        self.assertGreater(shrink["recovered"], 0)
        failure = self._slot(layout, "failure-slot")
        figure = failure["measurement"]["figure"]
        self.assertGreaterEqual(
            figure["fitted_height"], figure["min_readable_height"]
        )
        self.assertFalse(figure["crop"])

    def test_remaining_space_is_distributed(self) -> None:
        expandable_groups = tuple(
            replace(group, gap=12, min_gap=8, max_gap=20)
            if group.id == "left-flow"
            else group
            for group in self.template.flow_groups
        )
        template = replace(
            self.template,
            flow_groups=expandable_groups,
        )
        layout = build_flow_layout(
            template, self.resolved, deepcopy(self.runtime)
        )
        left = next(
            value
            for value in layout["flow_groups"]
            if value["flow_group_id"] == "left-flow"
        )
        phases = {event["phase"] for event in left["repair_log"]}
        self.assertNotIn("distribute_remaining_to_slots", phases)
        self.assertIn("distribute_remaining_to_gaps", phases)
        self.assertGreater(left["remaining_space"], 0)
        self.assertEqual(left["overflow"], 0)

    def test_columns_reflow_independently(self) -> None:
        template = self._no_growth_template()
        first = build_flow_layout(
            template, self.resolved, deepcopy(self.runtime)
        )
        changed_runtime = deepcopy(self.runtime)
        changed_runtime["method-slot"]["asset"]["aspect_ratio"] = 3.0
        second = build_flow_layout(
            template, self.resolved, changed_runtime
        )
        for slot_id in ("context-slot", "failure-slot"):
            self.assertEqual(
                self._slot(first, slot_id)["bbox"],
                self._slot(second, slot_id)["bbox"],
            )

    def test_slot_out_of_bounds_is_rejected(self) -> None:
        layout = build_flow_layout(
            self.template, self.resolved, deepcopy(self.runtime)
        )
        changed = deepcopy(layout)
        self._slot(changed, "context-slot")["bbox"]["x"] = -50
        report = validate_flow_layout(changed, self.template)
        self.assertFalse(report["valid"])
        self.assertIn(
            "SLOT_OUT_OF_CANVAS",
            {error["code"] for error in report["errors"]},
        )

    def test_debug_and_clean_scaffold_are_valid_svg(self) -> None:
        layout = build_flow_layout(
            self.template, self.resolved, deepcopy(self.runtime)
        )
        with tempfile.TemporaryDirectory() as temporary:
            for mode in ("debug", "clean"):
                path = Path(temporary) / f"scaffold-{mode}.svg"
                render_scaffold(
                    self.template, layout, path, mode=mode
                )
                ET.parse(path)
                report = validate_scaffold(path, layout)
                self.assertTrue(report["valid"], report)
                text = path.read_text(encoding="utf-8")
                if mode == "debug":
                    self.assertIn("bbox:", text)
                    self.assertIn("poster-sec-001", text)
                else:
                    self.assertNotIn("bbox:", text)
                self.assertNotIn("<image", text)

    def test_react_fixed_fixture_integration_cli(self) -> None:
        expected = {
            "parsed_template.json",
            "resolved_slot_assignment.json",
            "flow_layout.json",
            "flow_layout_validation_report.json",
            "scaffold_instance.svg",
            "scaffold_validation_report.json",
        }
        with tempfile.TemporaryDirectory() as temporary:
            command = [
                sys.executable,
                "-m",
                "module4.experimental.svg_flow_backend.cli",
                "build",
                "--template-svg",
                str(TEMPLATE_SVG),
                "--template-manifest",
                str(TEMPLATE_MANIFEST),
                "--assignment",
                str(ASSIGNMENT),
                "--output-dir",
                temporary,
                "--scaffold-mode",
                "debug",
            ]
            completed = subprocess.run(
                command,
                cwd=REPO_ROOT,
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(
                {path.name for path in Path(temporary).iterdir()},
                expected,
            )
            layout = json.loads(
                (Path(temporary) / "flow_layout.json").read_text()
            )
            self.assertEqual(layout["status"], "feasible")
            report = json.loads(
                (
                    Path(temporary)
                    / "flow_layout_validation_report.json"
                ).read_text()
            )
            self.assertTrue(report["valid"], report)


if __name__ == "__main__":
    unittest.main()
