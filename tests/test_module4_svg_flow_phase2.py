"""Tests for Agent Slot Assignment and template-aware Content Fitting."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from module4.experimental.svg_flow_backend.content_fitting import (
    prepare_content_fitting,
    save_fitted_content,
    validate_fitted_content,
)
from module4.experimental.svg_flow_backend.fitting_reflow import (
    evaluate_fitting_reflow,
)
from module4.experimental.svg_flow_backend.slot_assignment import (
    prepare_slot_assignment,
    save_slot_assignment,
    validate_slot_assignment,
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
REACT_OUTPUT = REPO_ROOT / "evaluation" / "full-pipeline" / "react" / "output"
NARRATIVE_PATH = REACT_OUTPUT / "poster_narrative.json"
CONTENT_PATH = REACT_OUTPUT / "poster_content.json"
ASSETS_PATH = REACT_OUTPUT / "poster_assets.json"
PHASE2_EXAMPLE = BACKEND_ROOT / "examples" / "react_flow_v1" / "phase2"
ASSIGNMENT_PATH = PHASE2_EXAMPLE / "slot_assignment.json"
FITTED_PATH = PHASE2_EXAMPLE / "fitted_poster_content.json"


class SVGFlowPhase2Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.template = parse_template(TEMPLATE_SVG, TEMPLATE_MANIFEST)
        cls.narrative = json.loads(NARRATIVE_PATH.read_text())
        cls.content = json.loads(CONTENT_PATH.read_text())
        cls.assets = json.loads(ASSETS_PATH.read_text())
        cls.assignment = json.loads(ASSIGNMENT_PATH.read_text())
        cls.fitted = json.loads(FITTED_PATH.read_text())

    @staticmethod
    def _codes(report):
        return {item["code"] for item in report["errors"]}

    def _assignment_report(self, value, *, template=None):
        return validate_slot_assignment(
            value,
            template=template or self.template,
            narrative=self.narrative,
            content=self.content,
            assets=self.assets,
        )

    def _fitted_report(
        self,
        value,
        *,
        template=None,
        expected_round=1,
        previous=None,
    ):
        return validate_fitted_content(
            value,
            template=template or self.template,
            narrative=self.narrative,
            content=self.content,
            assets=self.assets,
            assignment=self.assignment,
            expected_round=expected_round,
            previous_fitted=previous,
        )

    def _round_two(self):
        value = deepcopy(self.fitted)
        value["fitting_round"] = 2
        section = value["sections"][0]
        section["content_blocks"][0]["text"] = "Reasoning guides action."
        section["content_blocks"][0]["lineage"]["compressed"] = True
        section["content_blocks"][0]["lineage"][
            "compression_summary"
        ] = "Kept only the grounded action-guidance relation."
        section["content_blocks"][0]["lineage"][
            "removed_low_priority_content"
        ] = ["The observation-to-next-step detail."]
        section["content_blocks"][2][
            "text"
        ] = "The trajectory loop remains directly inspectable."
        section["content_blocks"][2]["lineage"]["compressed"] = True
        section["content_blocks"][2]["lineage"][
            "compression_summary"
        ] = "Condensed the named loop while preserving inspectability."
        section["content_blocks"][2]["lineage"][
            "removed_low_priority_content"
        ] = ["The expanded reasoning-action-observation label."]
        section["budget_status"] = {
            "status": "insufficient_grounded_content",
            "reason": (
                "Further grounded compression leaves fewer than the Slot "
                "minimum without adding filler."
            ),
        }
        return value

    def _center_height_template(self, height):
        groups = tuple(
            replace(group, box=replace(group.box, height=height))
            if group.id == "center-flow"
            else group
            for group in self.template.flow_groups
        )
        return self._compression_template(
            replace(self.template, flow_groups=groups)
        )

    def _compression_template(self, template=None):
        source = template or self.template
        return replace(
            source,
            content_policy=replace(
                source.content_policy,
                require_exact_module3_text=False,
                allow_compression=True,
            ),
        )

    def test_prepare_save_and_valid_slot_assignment(self) -> None:
        report = self._assignment_report(self.assignment)
        self.assertTrue(report["valid"], report)
        with tempfile.TemporaryDirectory() as temporary:
            paths = prepare_slot_assignment(
                template_svg=TEMPLATE_SVG,
                template_manifest=TEMPLATE_MANIFEST,
                poster_narrative=NARRATIVE_PATH,
                poster_content_draft=CONTENT_PATH,
                poster_assets=ASSETS_PATH,
                workspace=temporary,
            )
            prompt = Path(paths["prompt"]).read_text()
            self.assertIn("coordinates_exposed", prompt)
            self.assertNotIn('"initial_bbox"', prompt)
            output = Path(temporary) / "slot_assignment.json"
            report_path = Path(temporary) / "assignment-report.json"
            saved = save_slot_assignment(
                response=ASSIGNMENT_PATH,
                output=output,
                validation_report=report_path,
                template_svg=TEMPLATE_SVG,
                template_manifest=TEMPLATE_MANIFEST,
                poster_narrative=NARRATIVE_PATH,
                poster_content_draft=CONTENT_PATH,
                poster_assets=ASSETS_PATH,
            )
            self.assertTrue(saved["valid"])
            self.assertEqual(json.loads(output.read_text()), self.assignment)

    def test_unknown_slot_is_rejected(self) -> None:
        value = deepcopy(self.assignment)
        value["assignments"][0]["slot_id"] = "missing-slot"
        self.assertIn("UNKNOWN_SLOT", self._codes(self._assignment_report(value)))

    def test_unknown_section_is_rejected(self) -> None:
        value = deepcopy(self.assignment)
        value["assignments"][0]["section_id"] = "poster-sec-999"
        self.assertIn(
            "UNKNOWN_SECTION", self._codes(self._assignment_report(value))
        )

    def test_unknown_content_block_is_rejected(self) -> None:
        value = deepcopy(self.assignment)
        value["assignments"][0]["content_block_ids"][0] = "content-9999"
        self.assertIn(
            "UNKNOWN_CONTENT_BLOCK",
            self._codes(self._assignment_report(value)),
        )

    def test_unknown_visual_is_rejected(self) -> None:
        value = deepcopy(self.assignment)
        value["assignments"][0]["visual_source_ids"] = ["fig-9999"]
        self.assertIn(
            "UNKNOWN_VISUAL", self._codes(self._assignment_report(value))
        )

    def test_content_type_incompatibility_is_rejected(self) -> None:
        value = deepcopy(self.assignment)
        context = value["assignments"][1]
        context["content_type"] = "figure_text"
        context["visual_source_ids"] = ["fig-0001"]
        context["display_role"] = "supporting"
        self.assertIn(
            "CONTENT_TYPE_NOT_ALLOWED",
            self._codes(self._assignment_report(value)),
        )

    def test_required_slot_cannot_be_empty(self) -> None:
        slots = tuple(
            replace(
                slot,
                budget=replace(slot.budget, required=True),
            )
            if slot.id == "mechanism-slot"
            else slot
            for slot in self.template.slots
        )
        template = replace(self.template, slots=slots)
        self.assertIn(
            "REQUIRED_SLOT_EMPTY",
            self._codes(self._assignment_report(self.assignment, template=template)),
        )

    def test_duplicate_visual_is_rejected(self) -> None:
        value = deepcopy(self.assignment)
        value["assignments"][3]["visual_source_ids"] = ["tbl-0001"]
        self.assertIn(
            "DUPLICATE_VISUAL", self._codes(self._assignment_report(value))
        )

    def test_agent_coordinate_is_rejected(self) -> None:
        value = deepcopy(self.assignment)
        value["assignments"][0]["x"] = 10
        self.assertIn(
            "FORBIDDEN_GEOMETRY",
            self._codes(self._assignment_report(value)),
        )

    def test_agent_svg_patch_is_rejected(self) -> None:
        value = deepcopy(self.assignment)
        value["assignments"][0]["rationale"] = "<svg><rect /></svg>"
        self.assertIn(
            "FORBIDDEN_SVG_XML",
            self._codes(self._assignment_report(value)),
        )

    def test_prepare_save_and_valid_fitted_content(self) -> None:
        report = self._fitted_report(self.fitted)
        self.assertTrue(report["valid"], report)
        self.assertTrue(report["grounding_valid"])
        self.assertTrue(report["budget_valid"])
        with tempfile.TemporaryDirectory() as temporary:
            paths = prepare_content_fitting(
                template_svg=TEMPLATE_SVG,
                template_manifest=TEMPLATE_MANIFEST,
                poster_narrative=NARRATIVE_PATH,
                poster_content_draft=CONTENT_PATH,
                poster_assets=ASSETS_PATH,
                slot_assignment=ASSIGNMENT_PATH,
                workspace=temporary,
                fitting_round=1,
            )
            self.assertIn(
                "target word count is advisory",
                Path(paths["prompt"]).read_text(),
            )
            output = Path(temporary) / "fitted.json"
            report_path = Path(temporary) / "fitted-report.json"
            saved = save_fitted_content(
                response=FITTED_PATH,
                output=output,
                validation_report=report_path,
                template_svg=TEMPLATE_SVG,
                template_manifest=TEMPLATE_MANIFEST,
                poster_narrative=NARRATIVE_PATH,
                poster_content_draft=CONTENT_PATH,
                poster_assets=ASSETS_PATH,
                slot_assignment=ASSIGNMENT_PATH,
                fitting_round=1,
            )
            self.assertTrue(saved["valid"])

    def test_text_over_max_words_is_rejected(self) -> None:
        value = deepcopy(self.fitted)
        block = value["sections"][1]["content_blocks"][0]
        block["text"] = "grounded " * 40
        block["lineage"]["compressed"] = True
        block["lineage"]["compression_summary"] = "Changed for test."
        self.assertIn(
            "TEXT_WORD_BUDGET_EXCEEDED",
            self._codes(self._fitted_report(value)),
        )

    def test_bullets_over_max_is_rejected(self) -> None:
        value = deepcopy(self.fitted)
        block = value["sections"][0]["content_blocks"][0]
        block["text"] = "\n".join(f"step {index}" for index in range(7))
        block["lineage"]["compressed"] = True
        block["lineage"]["compression_summary"] = "Changed for test."
        self.assertIn(
            "TEXT_BULLET_BUDGET_EXCEEDED",
            self._codes(self._fitted_report(value)),
        )

    def test_invented_number_is_rejected(self) -> None:
        value = deepcopy(self.fitted)
        block = value["sections"][1]["content_blocks"][0]
        block["text"] += " 99."
        block["lineage"]["compressed"] = True
        block["lineage"]["compression_summary"] = "Changed for test."
        self.assertIn(
            "UNGROUNDED_NUMBER", self._codes(self._fitted_report(value))
        )

    def test_missing_grounding_is_rejected(self) -> None:
        value = deepcopy(self.fitted)
        value["sections"][0]["content_blocks"][1]["claim_ids"] = []
        self.assertIn(
            "CLAIM_LINEAGE_MUTATED",
            self._codes(self._fitted_report(value)),
        )

    def test_unknown_source_id_is_rejected(self) -> None:
        value = deepcopy(self.fitted)
        value["sections"][1]["content_blocks"][0]["source_ids"] = [
            "sec-unknown"
        ]
        self.assertIn(
            "UNKNOWN_SOURCE_REF", self._codes(self._fitted_report(value))
        )

    def test_lineage_and_claim_survive_compression(self) -> None:
        value = deepcopy(self.fitted)
        first = value["sections"][0]["content_blocks"][0]
        first["text"] = (
            "Reasoning guides actions while observations ground the next step."
        )
        first["lineage"]["compressed"] = True
        first["lineage"]["compression_summary"] = (
            "Removed repeated modifiers while preserving the sequence."
        )
        first["lineage"]["removed_low_priority_content"] = [
            "The repeated reasoning modifier."
        ]
        report = self._fitted_report(
            value,
            template=self._compression_template(),
        )
        self.assertTrue(report["valid"], report)
        self.assertTrue(report["checks"]["lineage_complete"])
        self.assertTrue(report["checks"]["claims_preserved"])
        self.assertTrue(first["lineage"]["compressed"])
        self.assertEqual(
            first["lineage"]["original_content_block_ids"],
            ["content-0001"],
        )

    def test_exact_content_policy_rejects_rewrite(self) -> None:
        value = deepcopy(self.fitted)
        block = value["sections"][0]["content_blocks"][0]
        block["text"] = "Reasoning guides action."
        block["lineage"]["compressed"] = True
        block["lineage"]["compression_summary"] = "Compressed for test."
        block["lineage"]["removed_low_priority_content"] = ["Detail."]
        codes = self._codes(self._fitted_report(value))
        self.assertIn("TEMPLATE_EXACT_TEXT_REQUIRED", codes)
        self.assertIn("TEMPLATE_COMPRESSION_FORBIDDEN", codes)

    def test_insufficient_grounded_content_is_allowed_with_reason(self) -> None:
        value = deepcopy(self.fitted)
        section = value["sections"][1]
        block = section["content_blocks"][0]
        block["text"] = "Grounded trajectory."
        block["lineage"]["compressed"] = True
        block["lineage"]["compression_summary"] = "Kept the grounded core."
        block["lineage"]["removed_low_priority_content"] = [
            "The expanded thought-action-observation wording."
        ]
        section["budget_status"] = {
            "status": "insufficient_grounded_content",
            "reason": "The draft contains no additional grounded concept detail.",
        }
        report = self._fitted_report(
            value,
            template=self._compression_template(),
        )
        self.assertTrue(report["valid"], report)
        self.assertIn(
            "INSUFFICIENT_GROUNDED_CONTENT",
            {item["code"] for item in report["warnings"]},
        )

    def test_second_round_can_repair_first_round_overflow(self) -> None:
        template = self._center_height_template(490)
        round_2 = self._round_two()
        report, rounds = evaluate_fitting_reflow(
            template=template,
            narrative=self.narrative,
            content=self.content,
            assets=self.assets,
            assignment=self.assignment,
            round_1_content=self.fitted,
            round_2_content=round_2,
        )
        self.assertEqual(len(rounds), 2)
        self.assertEqual(rounds[0][0]["status"], "infeasible")
        self.assertEqual(rounds[1][0]["status"], "feasible")
        self.assertEqual(report["outcome"], "feasible")
        self.assertEqual(report["rounds_used"], 2)

    def test_second_round_overflow_becomes_feasibility_failure(self) -> None:
        template = self._center_height_template(400)
        report, rounds = evaluate_fitting_reflow(
            template=template,
            narrative=self.narrative,
            content=self.content,
            assets=self.assets,
            assignment=self.assignment,
            round_1_content=self.fitted,
            round_2_content=self._round_two(),
        )
        self.assertEqual(len(rounds), 2)
        self.assertEqual(rounds[1][0]["status"], "infeasible")
        self.assertEqual(report["outcome"], "feasibility_failure")
        self.assertEqual(
            report["next_action"], "stop_and_report_infeasibility"
        )

    def test_phase_two_validate_and_reflow_clis_integrate(self) -> None:
        common = [
            "--template-svg",
            str(TEMPLATE_SVG),
            "--template-manifest",
            str(TEMPLATE_MANIFEST),
            "--poster-narrative",
            str(NARRATIVE_PATH),
            "--poster-content-draft",
            str(CONTENT_PATH),
            "--poster-assets",
            str(ASSETS_PATH),
        ]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            commands = [
                [
                    sys.executable,
                    "-m",
                    (
                        "module4.experimental.svg_flow_backend."
                        "slot_assignment"
                    ),
                    "validate",
                    *common,
                    "--assignment",
                    str(ASSIGNMENT_PATH),
                    "--validation-report",
                    str(root / "assignment-report.json"),
                ],
                [
                    sys.executable,
                    "-m",
                    (
                        "module4.experimental.svg_flow_backend."
                        "content_fitting"
                    ),
                    "validate",
                    *common,
                    "--slot-assignment",
                    str(ASSIGNMENT_PATH),
                    "--fitted-content",
                    str(FITTED_PATH),
                    "--validation-report",
                    str(root / "fitted-report.json"),
                    "--round",
                    "1",
                ],
                [
                    sys.executable,
                    "-m",
                    (
                        "module4.experimental.svg_flow_backend."
                        "fitting_reflow"
                    ),
                    *common,
                    "--slot-assignment",
                    str(ASSIGNMENT_PATH),
                    "--round-1-content",
                    str(FITTED_PATH),
                    "--output-dir",
                    str(root / "reflow"),
                ],
            ]
            for command in commands:
                completed = subprocess.run(
                    command,
                    cwd=REPO_ROOT,
                    check=False,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(
                    completed.returncode,
                    0,
                    f"{completed.stdout}\n{completed.stderr}",
                )
            report = json.loads(
                (root / "reflow" / "fitting_reflow_report.json").read_text()
            )
            self.assertEqual(report["outcome"], "feasible")
            self.assertTrue(
                (
                    root
                    / "reflow"
                    / "round_1"
                    / "flow_layout_validation_report.json"
                ).is_file()
            )


if __name__ == "__main__":
    unittest.main()
