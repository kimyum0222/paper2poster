"""Regression tests for the additive multi-template SVG Flow experiment."""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from module3.common import load_json_object, write_json_atomic
from module4.experimental.svg_flow_backend.agent_common import (
    load_phase2_inputs,
)
from module4.experimental.svg_flow_backend.content_fitting import (
    validate_fitted_content,
)
from module4.experimental.svg_flow_backend.fitting_reflow import (
    evaluate_fitting_reflow,
)
from module4.experimental.svg_flow_backend.flow_render_validator import (
    build_flow_render_report,
)
from module4.experimental.svg_flow_backend.flow_renderer import (
    build_flow_render_outputs,
)
from module4.experimental.svg_flow_backend.flow_typography import (
    build_flow_text_layout,
)
from module4.experimental.svg_flow_backend.slot_assignment import (
    validate_slot_assignment,
)
from module4.experimental.svg_flow_backend.template_selection import (
    candidate_scores,
    load_template_catalog,
    prepare_template_selection,
    recommended_template,
    save_template_selection,
    selection_signals,
    validate_template_selection,
)
from module4.experimental.svg_flow_backend.template_parser import (
    parse_template,
)


ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "module4" / "experimental" / "svg_flow_backend"
TEMPLATES = BACKEND / "templates"
EXAMPLES = BACKEND / "examples" / "multitemplate"
EVALUATION = ROOT / "evaluation" / "full-pipeline"
MULTITEMPLATE_EVALUATION = ROOT / "evaluation" / "svg-flow-multitemplate"

PAPER_CASES = {
    "react": {
        "template_id": "react_flow_v1",
        "selection": EXAMPLES / "react" / "template_selection.json",
    },
    "resnet": {
        "template_id": "method_heavy_v1",
        "selection": EXAMPLES / "resnet" / "template_selection.json",
        "assignment": EXAMPLES / "resnet" / "slot_assignment.json",
        "fitted": EXAMPLES / "resnet" / "fitted_poster_content.json",
    },
    "llama": {
        "template_id": "story_flow_v1",
        "selection": EXAMPLES / "llama" / "template_selection.json",
        "assignment": EXAMPLES / "llama" / "slot_assignment.json",
        "fitted": EXAMPLES / "llama" / "fitted_poster_content.json",
    },
}


class SVGFlowMultiTemplateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.catalog, cls.catalog_by_id = load_template_catalog()

    def _inputs(self, paper: str):
        output = EVALUATION / paper / "output"
        narrative, content, assets = load_phase2_inputs(
            narrative_path=output / "poster_narrative.json",
            content_path=output / "poster_content.json",
            assets_path=output / "poster_assets.json",
        )
        spec = load_json_object(output / "poster_spec.json")
        return output, narrative, content, spec, assets

    def test_catalog_covers_four_distinct_topologies(self) -> None:
        self.assertEqual(
            {entry["family"] for entry in self.catalog["templates"]},
            {
                "method-heavy",
                "result-heavy",
                "story-flow",
                "central-hero",
            },
        )
        for entry in self.catalog["templates"]:
            directory = TEMPLATES / entry["directory"]
            template = parse_template(
                directory / "template.svg",
                directory / "template_manifest.json",
            )
            self.assertEqual(template.canvas.width, 1189)
            self.assertEqual(template.canvas.height, 841)
            self.assertEqual(template.unit, "mm")
            self.assertTrue(
                all(
                    slot.max_visuals >= 0
                    for slot in template.slots
                )
            )

    def test_selection_recommends_expected_template_for_each_paper(self) -> None:
        expected = {
            "react": "react_flow_v1",
            "resnet": "method_heavy_v1",
            "llama": "story_flow_v1",
        }
        for paper, template_id in expected.items():
            with self.subTest(paper=paper):
                _, _, content, spec, _ = self._inputs(paper)
                scores = candidate_scores(
                    selection_signals(content=content, spec=spec)
                )
                self.assertEqual(
                    recommended_template(scores),
                    template_id,
                )

    def test_saved_template_selections_are_validated_and_grounded(self) -> None:
        for paper, case in PAPER_CASES.items():
            with self.subTest(paper=paper):
                _, _, content, spec, _ = self._inputs(paper)
                report = validate_template_selection(
                    load_json_object(case["selection"]),
                    content=content,
                    spec=spec,
                    catalog_by_id=self.catalog_by_id,
                )
                self.assertTrue(report["valid"], report)
                self.assertFalse(report["agent_override"])

    def test_selection_rejects_mutated_deterministic_score(self) -> None:
        _, _, content, spec, _ = self._inputs("resnet")
        value = deepcopy(
            load_json_object(PAPER_CASES["resnet"]["selection"])
        )
        value["candidate_scores"][0]["score"] += 1
        report = validate_template_selection(
            value,
            content=content,
            spec=spec,
            catalog_by_id=self.catalog_by_id,
        )
        self.assertFalse(report["valid"])
        self.assertIn(
            "CANDIDATE_SCORE_MISMATCH",
            {item["code"] for item in report["errors"]},
        )

    def test_template_selection_prepare_save_boundary(self) -> None:
        output, _, _, _, _ = self._inputs("resnet")
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            paths = prepare_template_selection(
                poster_narrative=output / "poster_narrative.json",
                poster_content=output / "poster_content.json",
                poster_spec=output / "poster_spec.json",
                poster_assets=output / "poster_assets.json",
                workspace=workspace,
            )
            self.assertTrue(Path(paths["context"]).is_file())
            self.assertTrue(Path(paths["prompt"]).is_file())
            self.assertTrue(Path(paths["response_schema"]).is_file())
            report = save_template_selection(
                response=PAPER_CASES["resnet"]["selection"],
                output=workspace / "template_selection.json",
                validation_report=workspace / "validation_report.json",
                poster_narrative=output / "poster_narrative.json",
                poster_content=output / "poster_content.json",
                poster_spec=output / "poster_spec.json",
                poster_assets=output / "poster_assets.json",
            )
            self.assertTrue(report["valid"], report)
            self.assertTrue(
                (workspace / "template_selection.json").is_file()
            )

    def test_resnet_two_visual_result_slot_renders_both_assets(self) -> None:
        output, narrative, content, _, assets = self._inputs("resnet")
        case = PAPER_CASES["resnet"]
        template_dir = TEMPLATES / case["template_id"]
        template = parse_template(
            template_dir / "template.svg",
            template_dir / "template_manifest.json",
        )
        assignment = load_json_object(case["assignment"])
        fitted = load_json_object(case["fitted"])
        assignment_report = validate_slot_assignment(
            assignment,
            template=template,
            narrative=narrative,
            content=content,
            assets=assets,
        )
        self.assertTrue(assignment_report["valid"], assignment_report)
        fitted_report = validate_fitted_content(
            fitted,
            template=template,
            narrative=narrative,
            content=content,
            assets=assets,
            assignment=assignment,
            expected_round=1,
        )
        self.assertTrue(fitted_report["valid"], fitted_report)
        reflow_report, rounds = evaluate_fitting_reflow(
            template=template,
            narrative=narrative,
            content=content,
            assets=assets,
            assignment=assignment,
            round_1_content=fitted,
            input_metadata={
                name: {
                    "path": (output / filename).name,
                    "sha256": "0" * 64,
                }
                for name, filename in {
                    "poster_narrative": "poster_narrative.json",
                    "poster_content": "poster_content.json",
                    "poster_spec": "poster_spec.json",
                    "poster_assets": "poster_assets.json",
                }.items()
            },
        )
        self.assertEqual(reflow_report["outcome"], "feasible")
        layout = rounds[-1][0]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            layout_path = root / "flow_layout.json"
            text_layout_path = root / "flow_text_layout.json"
            write_json_atomic(layout_path, layout)
            text_layout, text_report = build_flow_text_layout(
                template=template,
                assignment_path=case["assignment"],
                flow_layout_path=layout_path,
                fitted_content_path=case["fitted"],
                poster_content_path=output / "poster_content.json",
                output_path=text_layout_path,
                validation_report_path=root / "text_report.json",
            )
            self.assertTrue(text_report["valid"], text_report)
            self.assertEqual(len(text_layout["visuals"]), 4)
            svg_path, manifest = build_flow_render_outputs(
                template=template,
                assignment_path=case["assignment"],
                flow_layout_path=layout_path,
                fitted_content_path=case["fitted"],
                flow_text_layout_path=text_layout_path,
                poster_assets_path=output / "poster_assets.json",
                svg_output_path=root / "poster_flow.svg",
                manifest_output_path=root / "flow_render_manifest.json",
            )
            self.assertEqual(
                {value["source_id"] for value in manifest["visuals"]},
                {"fig-0001", "fig-0002", "fig-0004", "tbl-0003"},
            )
            result_visuals = [
                value
                for value in manifest["visuals"]
                if value["slot_id"] == "result-grid-slot"
            ]
            self.assertEqual(
                [value["source_id"] for value in result_visuals],
                ["fig-0004", "tbl-0003"],
            )
            images = [
                element
                for element in ET.parse(svg_path).getroot().iter()
                if element.tag.rsplit("}", 1)[-1] == "image"
            ]
            self.assertEqual(len(images), 4)
            report = build_flow_render_report(
                template=template,
                assignment_path=case["assignment"],
                flow_layout_path=layout_path,
                fitted_content_path=case["fitted"],
                flow_text_layout_path=text_layout_path,
                poster_assets_path=output / "poster_assets.json",
                poster_content_path=output / "poster_content.json",
                manifest_path=root / "flow_render_manifest.json",
                svg_path=svg_path,
                output_path=root / "flow_render_report.json",
                extra_input_paths={
                    "poster_narrative": output / "poster_narrative.json",
                    "poster_spec": output / "poster_spec.json",
                },
            )
            self.assertTrue(report["valid"], report)

    def test_all_three_comparison_bundles_pass_validation(self) -> None:
        for paper in PAPER_CASES:
            with self.subTest(paper=paper):
                root = MULTITEMPLATE_EVALUATION / paper
                report = load_json_object(
                    root
                    / "flow-backend"
                    / "flow_render_report.json"
                )
                pilot = load_json_object(
                    root / f"{paper}_flow_pilot_report.json"
                )
                self.assertTrue(report["valid"], report)
                self.assertEqual(
                    report["summary"]["failed_check_count"],
                    0,
                )
                self.assertTrue(
                    pilot["validation"]["template_selection"]
                )
                self.assertTrue(pilot["baseline_preserved"])
                self.assertTrue(
                    pilot["comparison_summary"]["inputs_same"]
                )
                self.assertTrue(
                    pilot["comparison_summary"]["figures_same"]
                )
                self.assertEqual(
                    pilot["comparison_summary"][
                        "compressed_block_count"
                    ],
                    0,
                )
                self.assertTrue(
                    (root / "comparison" / "side_by_side.png").is_file()
                )
                self.assertTrue(
                    (
                        root
                        / "comparison"
                        / "comparison_report.md"
                    ).is_file()
                )


if __name__ == "__main__":
    unittest.main()
