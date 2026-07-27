from __future__ import annotations

import copy
from pathlib import Path
import sys
import tempfile
import unittest


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from build_paper_representation import main as build_main  # noqa: E402
from module2.analyze_figures import (  # noqa: E402
    prepare as prepare_figures,
    save as save_figure,
)
from module2.analyze_paper import (  # noqa: E402
    prepare as prepare_paper,
    save as save_paper,
)
from module2.analyze_tables import (  # noqa: E402
    prepare as prepare_tables,
    save as save_table,
)
from module2.build_semantic_representation import assemble  # noqa: E402
from module2.common import (  # noqa: E402
    DEFAULT_PAPER_SCHEMA,
    DEFAULT_SEMANTIC_SCHEMA,
    Module2Error,
    load_json_object,
    require_valid,
    semantic_schema,
    stage_schema,
    write_json_atomic,
)
from module2.validate_semantic import (  # noqa: E402
    validate_semantic_representation,
)
from tests.test_visual_assets import create_visual_pdf  # noqa: E402


def importance(score: float = 0.9) -> dict[str, object]:
    return {
        "score": score,
        "level": "essential",
        "rationale": "Central to the paper's semantic story.",
    }


def confidence() -> dict[str, object]:
    return {
        "score": 0.9,
        "basis": "explicit",
        "uncertainties": [],
    }


def role(primary: str) -> dict[str, object]:
    return {"primary": primary, "secondary": []}


def semantic_analysis(
    *,
    primary: str,
    content_type: str,
    audience_question: str | None = None,
    communication_role: str | None = None,
) -> dict[str, object]:
    analysis: dict[str, object] = {
        "semantic_role": role(primary),
        "content_type": content_type,
        "semantic_description": "Grounded semantic description.",
        "key_message": "Grounded key message.",
        "importance": importance(),
        "claim_ids": ["clm-0001"],
        "evidence_ids": ["evd-0001"],
        "confidence": confidence(),
    }
    if audience_question is not None:
        analysis["audience_question"] = audience_question
    if communication_role is not None:
        analysis["communication_role"] = communication_role
    return analysis


class Module2WorkflowTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.pdf_path = self.root / "paper.pdf"
        self.output_dir = self.root / "output"
        self.workspace = self.output_dir / "semantic_intermediate"
        create_visual_pdf(self.pdf_path)
        exit_code = build_main(
            [
                str(self.pdf_path),
                "--output-dir",
                str(self.output_dir),
                "--dpi",
                "144",
                "--debug-dpi",
                "72",
            ]
        )
        self.assertEqual(exit_code, 0)
        self.representation_path = (
            self.output_dir / "paper_representation.json"
        )
        self.paper = load_json_object(self.representation_path)
        self.paragraph_id = next(
            paragraph["id"]
            for section in self.paper["sections"]
            for paragraph in section["paragraphs"]
        )

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def _story_response(self) -> dict[str, object]:
        slots = {}
        for name in (
            "motivation",
            "problem",
            "research_gap",
            "key_insight",
            "solution",
            "evidence",
            "impact",
        ):
            slots[name] = {
                "status": "present",
                "items": [
                    {
                        "story_id": f"story-{name}-001",
                        "description": f"Grounded {name} description.",
                        "key_message": f"Grounded {name} message.",
                        "importance": importance(),
                        "source_ids": [self.paragraph_id],
                        "claim_ids": ["clm-0001"],
                        "confidence": confidence(),
                    }
                ],
            }
        return {
            "metadata_enrichment": {
                "language": "en",
                "keywords": ["testing", "agents"],
            },
            "paper_story": slots,
            "content_analyses": [
                {
                    "source_id": self.paragraph_id,
                    "analysis": semantic_analysis(
                        primary="key_insight",
                        content_type="claim",
                    ),
                }
            ],
        }

    def _contribution_response(self) -> dict[str, object]:
        return {
            "contributions": [
                {
                    "contribution_id": "con-0001",
                    "description": "A grounded method contribution.",
                    "type": "method",
                    "importance": importance(),
                    "source_ids": [self.paragraph_id],
                    "claim_ids": ["clm-0001"],
                    "confidence": confidence(),
                }
            ]
        }

    def _figure_response(self, source_id: str) -> dict[str, object]:
        figure_role = role("method")
        audience_question = "How does the proposed method work?"
        communication_role = "explain_method"
        return {
            "source_id": source_id,
            "analysis": {
                **semantic_analysis(
                    primary="method",
                    content_type="method_description",
                    audience_question=audience_question,
                    communication_role=communication_role,
                ),
                "semantic_role": figure_role,
            },
            "figure_analysis": {
                "analysis_id": (
                    "fig-analysis-" + source_id.removeprefix("fig-")
                ),
                "source_id": source_id,
                "visual_form": "diagram",
                "scientific_role": "method",
                "experiment_role": None,
                "explanation": "The figure explains the method.",
                "audience_question": audience_question,
                "communication_role": communication_role,
                "claim_ids": ["clm-0001"],
                "evidence_ids": ["evd-0001"],
                "confidence": confidence(),
            },
        }

    def _table_response(self, source_id: str) -> dict[str, object]:
        return {
            "source_id": source_id,
            "analysis": semantic_analysis(
                primary="evidence",
                content_type="quantitative_result",
                audience_question=(
                    "What evidence supports the paper's main claim?"
                ),
                communication_role="show_evidence",
            ),
        }

    def _evidence_response(self) -> dict[str, object]:
        return {
            "evidence_map": {
                "claims": [
                    {
                        "claim_id": "clm-0001",
                        "statement": "The paper makes a grounded claim.",
                        "claim_type": "key_insight",
                        "source_ids": [self.paragraph_id],
                        "importance": importance(),
                        "support_status": "supported",
                        "confidence": confidence(),
                    }
                ],
                "evidence": [
                    {
                        "evidence_id": "evd-0001",
                        "description": "A grounded source supports the claim.",
                        "evidence_type": "qualitative_result",
                        "origin": "this_paper",
                        "key_result": "The source supports the claim.",
                        "observations": [],
                        "source_ids": [self.paragraph_id],
                        "importance": importance(),
                        "confidence": confidence(),
                    }
                ],
                "links": [
                    {
                        "link_id": "link-0001",
                        "claim_id": "clm-0001",
                        "evidence_id": "evd-0001",
                        "relation": "supports",
                        "directness": "direct",
                        "strength": 0.9,
                        "explanation": "The evidence directly supports the claim.",
                    }
                ],
            }
        }

    def _write_response(self, name: str, value: object) -> Path:
        path = self.root / "agent-responses" / f"{name}.json"
        write_json_atomic(path, value)
        return path

    def _complete_stages(self) -> None:
        story_path = self._write_response("story", self._story_response())
        save_paper(
            self.representation_path,
            stage="story",
            workspace=self.workspace,
            response=story_path,
            semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
            paper_schema_path=DEFAULT_PAPER_SCHEMA,
            check_assets=True,
        )
        contribution_path = self._write_response(
            "contributions",
            self._contribution_response(),
        )
        save_paper(
            self.representation_path,
            stage="contributions",
            workspace=self.workspace,
            response=contribution_path,
            semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
            paper_schema_path=DEFAULT_PAPER_SCHEMA,
            check_assets=True,
        )
        for figure in self.paper["figures"]:
            response = self._figure_response(figure["asset_id"])
            save_figure(
                self.representation_path,
                workspace=self.workspace,
                response=self._write_response(
                    figure["asset_id"],
                    response,
                ),
                semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
                paper_schema_path=DEFAULT_PAPER_SCHEMA,
                check_assets=True,
            )
        for table in self.paper["tables"]:
            response = self._table_response(table["asset_id"])
            save_table(
                self.representation_path,
                workspace=self.workspace,
                response=self._write_response(
                    table["asset_id"],
                    response,
                ),
                semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
                paper_schema_path=DEFAULT_PAPER_SCHEMA,
                check_assets=True,
            )
        evidence_path = self._write_response(
            "evidence",
            self._evidence_response(),
        )
        save_paper(
            self.representation_path,
            stage="evidence",
            workspace=self.workspace,
            response=evidence_path,
            semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
            paper_schema_path=DEFAULT_PAPER_SCHEMA,
            check_assets=True,
        )

    def test_prepare_renders_external_prompt_templates(self) -> None:
        prompt = prepare_paper(
            self.representation_path,
            stage="story",
            workspace=self.workspace,
            semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
            paper_schema_path=DEFAULT_PAPER_SCHEMA,
            check_assets=True,
        )
        text = prompt.read_text(encoding="utf-8")
        self.assertIn("# Paper Story Analysis", text)
        self.assertIn(self.paragraph_id, text)
        self.assertIn("storyAnalysisOutput", text)

    def test_visual_examples_validate_against_stage_schemas(self) -> None:
        examples = PROJECT_ROOT / "module2" / "examples"
        for stage, file_name in (
            ("figure", "figure-analysis-response.example.json"),
            ("table", "table-analysis-response.example.json"),
        ):
            with self.subTest(stage=stage):
                require_valid(
                    load_json_object(examples / file_name),
                    stage_schema(stage),
                    label=f"{stage} example",
                )

    def test_full_agent_handoff_builds_valid_semantic_representation(
        self,
    ) -> None:
        self._complete_stages()

        # Once story and contribution outputs exist, visual/evidence prompts
        # can be prepared without any model client.
        figure_prompts = prepare_figures(
            self.representation_path,
            workspace=self.workspace,
            source_id=None,
            semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
            paper_schema_path=DEFAULT_PAPER_SCHEMA,
            check_assets=True,
        )
        table_prompts = prepare_tables(
            self.representation_path,
            workspace=self.workspace,
            source_id=None,
            semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
            paper_schema_path=DEFAULT_PAPER_SCHEMA,
            check_assets=True,
        )
        evidence_prompt = prepare_paper(
            self.representation_path,
            stage="evidence",
            workspace=self.workspace,
            semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
            paper_schema_path=DEFAULT_PAPER_SCHEMA,
            check_assets=True,
        )
        self.assertEqual(len(figure_prompts), len(self.paper["figures"]))
        self.assertEqual(len(table_prompts), len(self.paper["tables"]))
        self.assertTrue(evidence_prompt.is_file())

        output_path = self.output_dir / "semantic_representation.json"
        semantic, report = assemble(
            self.representation_path,
            workspace=self.workspace,
            semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
            paper_schema_path=DEFAULT_PAPER_SCHEMA,
            output_path=output_path,
            check_assets=True,
            skill_version="1.0.0",
            taxonomy_version="3.0.0",
            importance_policy_version="1.0.0",
        )
        write_json_atomic(output_path, semantic)
        self.assertTrue(report["valid"], report["errors"])
        self.assertEqual(
            len(semantic["figure_analysis"]),
            len(self.paper["figures"]),
        )
        self.assertEqual(
            semantic["quality"]["coverage"]["represented_counts"]["table"],
            len(self.paper["tables"]),
        )
        self.assertEqual(semantic["schema_version"], "4.0.0")
        self.assertEqual(
            semantic["figure_analysis"][0]["visual_form"],
            "diagram",
        )
        self.assertEqual(
            semantic["figure_analysis"][0]["scientific_role"],
            "method",
        )
        self.assertIsNone(
            semantic["figure_analysis"][0]["experiment_role"],
        )
        self.assertEqual(
            semantic["figure_analysis"][0]["communication_role"],
            "explain_method",
        )
        self.assertNotIn("poster_usage", str(semantic))

        second_report = validate_semantic_representation(
            semantic,
            schema=semantic_schema(),
            base_dir=self.output_dir,
            check_source=True,
            check_assets=True,
        )
        self.assertTrue(second_report["valid"], second_report["errors"])

    def test_validator_rejects_unknown_story_source(self) -> None:
        self._complete_stages()
        output_path = self.output_dir / "semantic_representation.json"
        semantic, report = assemble(
            self.representation_path,
            workspace=self.workspace,
            semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
            paper_schema_path=DEFAULT_PAPER_SCHEMA,
            output_path=output_path,
            check_assets=True,
            skill_version="1.0.0",
            taxonomy_version="3.0.0",
            importance_policy_version="1.0.0",
        )
        self.assertTrue(report["valid"], report["errors"])
        invalid = copy.deepcopy(semantic)
        invalid["paper_story"]["motivation"]["items"][0]["source_ids"] = [
            "sec-9999-p9999"
        ]
        invalid_report = validate_semantic_representation(
            invalid,
            schema=semantic_schema(),
            base_dir=self.output_dir,
            check_source=True,
            check_assets=True,
        )
        self.assertFalse(invalid_report["valid"])
        self.assertIn(
            "UNKNOWN_SOURCE_REF",
            {error["code"] for error in invalid_report["errors"]},
        )

    def test_figure_stage_rejects_legacy_visual_type_fields(self) -> None:
        source_id = self.paper["figures"][0]["asset_id"]
        legacy = self._figure_response(source_id)
        figure_analysis = legacy["figure_analysis"]
        figure_analysis.pop("visual_form")
        figure_analysis.pop("scientific_role")
        figure_analysis.pop("experiment_role")
        figure_analysis["visual_type"] = "framework_diagram"
        figure_analysis["secondary_visual_types"] = []
        with self.assertRaises(Module2Error):
            save_figure(
                self.representation_path,
                workspace=self.workspace,
                response=self._write_response("legacy-figure", legacy),
                semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
                paper_schema_path=DEFAULT_PAPER_SCHEMA,
                check_assets=True,
            )

    def test_figure_stage_rejects_legacy_poster_usage(self) -> None:
        source_id = self.paper["figures"][0]["asset_id"]
        legacy = self._figure_response(source_id)
        legacy["analysis"]["poster_usage"] = {
            "recommendation": "primary",
            "suggested_roles": ["method"],
            "preferred_form": "original_visual",
            "rationale": "Legacy presentation directive.",
            "constraints": [],
        }
        with self.assertRaises(Module2Error):
            save_figure(
                self.representation_path,
                workspace=self.workspace,
                response=self._write_response("legacy-poster-usage", legacy),
                semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
                paper_schema_path=DEFAULT_PAPER_SCHEMA,
                check_assets=True,
            )

    def test_stage_schema_rejects_importance_level_mismatch(self) -> None:
        source_id = self.paper["figures"][0]["asset_id"]
        invalid = self._figure_response(source_id)
        invalid["analysis"]["importance"]["level"] = "medium"
        with self.assertRaises(Module2Error):
            save_figure(
                self.representation_path,
                workspace=self.workspace,
                response=self._write_response(
                    "importance-level-mismatch",
                    invalid,
                ),
                semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
                paper_schema_path=DEFAULT_PAPER_SCHEMA,
                check_assets=True,
            )

    def test_validator_rejects_experiment_role_content_mismatch(self) -> None:
        self._complete_stages()
        output_path = self.output_dir / "semantic_representation.json"
        semantic, report = assemble(
            self.representation_path,
            workspace=self.workspace,
            semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
            paper_schema_path=DEFAULT_PAPER_SCHEMA,
            output_path=output_path,
            check_assets=True,
            skill_version="1.0.0",
            taxonomy_version="3.0.0",
            importance_policy_version="1.0.0",
        )
        self.assertTrue(report["valid"], report["errors"])
        invalid = copy.deepcopy(semantic)
        invalid["figure_analysis"][0]["experiment_role"] = "ablation"
        invalid_report = validate_semantic_representation(
            invalid,
            schema=semantic_schema(),
            base_dir=self.output_dir,
            check_source=True,
            check_assets=True,
        )
        self.assertFalse(invalid_report["valid"])
        self.assertIn(
            "EXPERIMENT_ROLE_CONTENT_MISMATCH",
            {error["code"] for error in invalid_report["errors"]},
        )

    def test_validator_rejects_scientific_role_mismatch(self) -> None:
        self._complete_stages()
        output_path = self.output_dir / "semantic_representation.json"
        semantic, report = assemble(
            self.representation_path,
            workspace=self.workspace,
            semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
            paper_schema_path=DEFAULT_PAPER_SCHEMA,
            output_path=output_path,
            check_assets=True,
            skill_version="1.0.0",
            taxonomy_version="3.0.0",
            importance_policy_version="1.0.0",
        )
        self.assertTrue(report["valid"], report["errors"])
        invalid = copy.deepcopy(semantic)
        invalid["figure_analysis"][0]["scientific_role"] = "problem"
        invalid_report = validate_semantic_representation(
            invalid,
            schema=semantic_schema(),
            base_dir=self.output_dir,
            check_source=True,
            check_assets=True,
        )
        self.assertFalse(invalid_report["valid"])
        self.assertIn(
            "FIGURE_SCIENTIFIC_ROLE_MISMATCH",
            {error["code"] for error in invalid_report["errors"]},
        )

    def test_validator_rejects_communication_role_mismatch(self) -> None:
        self._complete_stages()
        output_path = self.output_dir / "semantic_representation.json"
        semantic, report = assemble(
            self.representation_path,
            workspace=self.workspace,
            semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
            paper_schema_path=DEFAULT_PAPER_SCHEMA,
            output_path=output_path,
            check_assets=True,
            skill_version="1.0.0",
            taxonomy_version="3.0.0",
            importance_policy_version="1.0.0",
        )
        self.assertTrue(report["valid"], report["errors"])
        invalid = copy.deepcopy(semantic)
        invalid["figure_analysis"][0]["communication_role"] = (
            "show_evidence"
        )
        invalid_report = validate_semantic_representation(
            invalid,
            schema=semantic_schema(),
            base_dir=self.output_dir,
            check_source=True,
            check_assets=True,
        )
        self.assertFalse(invalid_report["valid"])
        self.assertIn(
            "FIGURE_COMMUNICATION_ROLE_MISMATCH",
            {error["code"] for error in invalid_report["errors"]},
        )

    def test_validator_rejects_module3_presentation_fields(self) -> None:
        self._complete_stages()
        output_path = self.output_dir / "semantic_representation.json"
        semantic, report = assemble(
            self.representation_path,
            workspace=self.workspace,
            semantic_schema_path=DEFAULT_SEMANTIC_SCHEMA,
            paper_schema_path=DEFAULT_PAPER_SCHEMA,
            output_path=output_path,
            check_assets=True,
            skill_version="1.0.0",
            taxonomy_version="3.0.0",
            importance_policy_version="1.0.0",
        )
        self.assertTrue(report["valid"], report["errors"])
        for field, value in (
            ("layout", {"columns": 3}),
            ("fontSize", 24),
            ("final_poster_structure", ["problem", "method", "results"]),
            ("rendering", {"format": "svg"}),
        ):
            with self.subTest(field=field):
                invalid = copy.deepcopy(semantic)
                invalid[field] = value
                invalid_report = validate_semantic_representation(
                    invalid,
                    schema=semantic_schema(),
                    base_dir=self.output_dir,
                    check_source=True,
                    check_assets=True,
                )
                self.assertFalse(invalid_report["valid"])
                self.assertIn(
                    "MODULE_BOUNDARY_VIOLATION",
                    {
                        error["code"]
                        for error in invalid_report["errors"]
                    },
                )


if __name__ == "__main__":
    unittest.main()
