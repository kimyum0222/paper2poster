from __future__ import annotations

import copy
from pathlib import Path
import sys
import tempfile
import unittest


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module2.common import semantic_schema  # noqa: E402
from module2.validate_semantic import (  # noqa: E402
    validate_semantic_representation,
)
from module3.build_poster_narrative import (  # noqa: E402
    assemble,
    main as build_main,
)
from module3.common import (  # noqa: E402
    DEFAULT_NARRATIVE_SCHEMA,
    Module3Error,
    file_sha256,
    load_json_object,
    narrative_response_schema,
    narrative_schema,
    validation_errors,
    write_json_atomic,
)
from module3.plan_narrative import prepare, save  # noqa: E402
from module3.validate_narrative import (  # noqa: E402
    main as validate_main,
    validate_narrative_payload,
    validate_poster_narrative,
)


def _importance() -> dict[str, object]:
    return {
        "score": 0.9,
        "level": "essential",
        "rationale": "Central to the paper's scientific story.",
    }


def _confidence() -> dict[str, object]:
    return {
        "score": 0.9,
        "basis": "explicit",
        "uncertainties": [],
    }


def _semantic_analysis(
    *,
    primary: str,
    content_type: str,
    audience_question: str | None = None,
    communication_role: str | None = None,
) -> dict[str, object]:
    value: dict[str, object] = {
        "semantic_role": {
            "primary": primary,
            "secondary": [],
        },
        "content_type": content_type,
        "semantic_description": "Grounded semantic description.",
        "key_message": "Grounded semantic message.",
        "importance": _importance(),
        "claim_ids": ["clm-0001"],
        "evidence_ids": ["evd-0001"],
        "confidence": _confidence(),
    }
    if audience_question is not None:
        value["audience_question"] = audience_question
    if communication_role is not None:
        value["communication_role"] = communication_role
    return value


def make_semantic() -> dict[str, object]:
    document_hash = "0" * 64
    paragraph_id = "sec-0001-p0001"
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
                    "importance": _importance(),
                    "source_ids": [paragraph_id],
                    "claim_ids": ["clm-0001"],
                    "confidence": _confidence(),
                }
            ],
        }

    paragraph = {
        "source_id": paragraph_id,
        "source_type": "paragraph",
        "source_payload": {
            "text": "The paper identifies a problem and proposes a method.",
            "section_id": "sec-0001",
            "section_title": "Introduction",
            "page_start": 0,
            "page_end": 0,
        },
        **_semantic_analysis(
            primary="problem",
            content_type="claim",
        ),
    }
    figure = {
        "source_id": "fig-0001",
        "source_type": "figure",
        "source_payload": {
            "label": "Figure 1",
            "caption": "Overview of the proposed method.",
            "context": "The figure explains the system.",
            "section_id": "sec-0001",
            "page": 0,
            "asset": None,
        },
        **_semantic_analysis(
            primary="method",
            content_type="method_description",
            audience_question="How does the proposed method work?",
            communication_role="explain_method",
        ),
    }
    table = {
        "source_id": "tbl-0001",
        "source_type": "table",
        "source_payload": {
            "label": "Table 1",
            "caption": "Main evaluation results.",
            "content": [["Method", "Score"], ["Ours", "90"]],
            "section_id": "sec-0001",
            "page": 0,
            "asset": None,
        },
        **_semantic_analysis(
            primary="evidence",
            content_type="quantitative_result",
            audience_question="What evidence supports the main claim?",
            communication_role="show_evidence",
        ),
    }

    return {
        "artifact_type": "paper2poster.semantic_representation",
        "schema_version": "4.0.0",
        "document_id": f"sha256:{document_hash}",
        "source": {
            "representation_path": "paper_representation.json",
            "representation_sha256": "1" * 64,
            "representation_schema_version": "1.0.0",
            "pdf_file_name": "paper.pdf",
            "pdf_sha256": document_hash,
            "page_count": 1,
        },
        "provenance": {
            "method": "agent_reasoning",
            "module": "paper_understanding",
            "skill": "paper2poster",
            "skill_version": "1.0.0",
            "taxonomy_version": "3.0.0",
            "importance_policy_version": "1.0.0",
            "generated_at": "2026-01-01T00:00:00Z",
        },
        "metadata": {
            "title": "A Grounded Test Paper",
            "authors": ["Researcher"],
            "abstract": "A test abstract.",
            "language": "en",
            "keywords": ["testing"],
        },
        "paper_story": slots,
        "contributions": [
            {
                "contribution_id": "con-0001",
                "description": "A grounded method contribution.",
                "type": "method",
                "importance": _importance(),
                "source_ids": [paragraph_id, "fig-0001"],
                "claim_ids": ["clm-0001"],
                "confidence": _confidence(),
            }
        ],
        "content_elements": [paragraph, figure, table],
        "figure_analysis": [
            {
                "analysis_id": "fig-analysis-0001",
                "source_id": "fig-0001",
                "visual_form": "diagram",
                "scientific_role": "method",
                "experiment_role": None,
                "explanation": "The figure explains the proposed method.",
                "audience_question": "How does the proposed method work?",
                "communication_role": "explain_method",
                "claim_ids": ["clm-0001"],
                "evidence_ids": ["evd-0001"],
                "confidence": _confidence(),
            }
        ],
        "evidence_map": {
            "claims": [
                {
                    "claim_id": "clm-0001",
                    "statement": "The proposed method addresses the problem.",
                    "claim_type": "solution",
                    "source_ids": [paragraph_id, "fig-0001"],
                    "importance": _importance(),
                    "support_status": "supported",
                    "confidence": _confidence(),
                }
            ],
            "evidence": [
                {
                    "evidence_id": "evd-0001",
                    "description": "The main result supports the claim.",
                    "evidence_type": "quantitative_result",
                    "origin": "this_paper",
                    "key_result": "The proposed method performs best.",
                    "observations": [
                        {
                            "metric": "Score",
                            "value_text": "90",
                            "comparator": "baselines",
                            "condition": "test set",
                            "direction": "improves",
                        }
                    ],
                    "source_ids": ["tbl-0001"],
                    "importance": _importance(),
                    "confidence": _confidence(),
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
                    "explanation": "The result directly supports the claim.",
                }
            ],
        },
        "quality": {
            "status": "complete",
            "input_validation": {
                "schema_valid": True,
                "document_identity_valid": True,
                "asset_integrity_valid": False,
            },
            "coverage": {
                "input_counts": {
                    "paragraph": 1,
                    "figure": 1,
                    "table": 1,
                    "equation": 0,
                },
                "represented_counts": {
                    "paragraph": 1,
                    "figure": 1,
                    "table": 1,
                    "equation": 0,
                },
                "omitted_paragraph_count": 0,
                "figure_analysis_count": 1,
                "grounded_story_item_ratio": 1.0,
                "grounded_contribution_ratio": 1.0,
                "grounded_claim_ratio": 1.0,
            },
            "warnings": [],
        },
    }


def make_narrative_response() -> dict[str, object]:
    paragraph_id = "sec-0001-p0001"
    stage_sources = {
        "problem": [paragraph_id],
        "gap": [paragraph_id],
        "insight": [paragraph_id],
        "solution": ["fig-0001"],
        "evidence": ["tbl-0001"],
    }
    sections = []
    story_flow = []
    stages = ["problem", "gap", "insight", "solution", "evidence"]
    for index, stage in enumerate(stages, start=1):
        section_id = f"poster-sec-{index:03d}"
        evidence_ids = ["evd-0001"] if stage in {
            "solution",
            "evidence",
        } else []
        contribution_ids = ["con-0001"] if stage in {
            "insight",
            "solution",
        } else []
        story_flow.append(
            {
                "beat_id": f"beat-{index:03d}",
                "stage": stage,
                "purpose": f"Establish the {stage} in the paper's story.",
                "key_question": f"What should the audience know about {stage}?",
                "narrative_intent": (
                    f"Ground the audience's understanding of {stage}."
                ),
                "section_ids": [section_id],
                "source_ids": stage_sources[stage],
                "claim_ids": ["clm-0001"],
                "evidence_ids": evidence_ids,
                "contribution_ids": contribution_ids,
            }
        )
        sections.append(
            {
                "id": section_id,
                "purpose": f"Explain the {stage} narrative function.",
                "key_question": f"How does {stage} advance the story?",
                "importance": "essential",
                "source_ids": stage_sources[stage],
                "claim_ids": ["clm-0001"],
                "evidence_ids": evidence_ids,
                "contribution_ids": contribution_ids,
            }
        )
    return {
        "poster_story": {
            "main_message": (
                "The proposed method addresses the identified problem and "
                "is supported by the reported evaluation."
            ),
            "main_message_source_ids": [paragraph_id],
            "main_message_claim_ids": ["clm-0001"],
            "main_message_evidence_ids": ["evd-0001"],
            "main_message_contribution_ids": ["con-0001"],
            "story_flow": story_flow,
        },
        "sections": sections,
        "visual_story": [
            {
                "source_id": "fig-0001",
                "role": "explain_solution",
                "reason": "It grounds how the proposed method works.",
                "section_ids": ["poster-sec-004"],
                "importance": "essential",
                "claim_ids": ["clm-0001"],
                "evidence_ids": ["evd-0001"],
            },
            {
                "source_id": "tbl-0001",
                "role": "show_evidence",
                "reason": "It provides the result supporting the main claim.",
                "section_ids": ["poster-sec-005"],
                "importance": "essential",
                "claim_ids": ["clm-0001"],
                "evidence_ids": ["evd-0001"],
            },
        ],
    }


class Module3NarrativeWorkflowTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.workspace = self.root / "poster_intermediate"
        self.semantic_path = self.root / "semantic_representation.json"
        self.semantic = make_semantic()
        write_json_atomic(self.semantic_path, self.semantic)
        semantic_report = validate_semantic_representation(
            self.semantic,
            schema=semantic_schema(),
            base_dir=self.root,
            check_source=False,
            check_assets=False,
        )
        self.assertTrue(semantic_report["valid"], semantic_report["errors"])

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def _response_path(
        self,
        value: dict[str, object] | None = None,
    ) -> Path:
        path = self.root / "agent-poster-narrative.json"
        write_json_atomic(path, value or make_narrative_response())
        return path

    def test_schema_fixes_required_story_flow(self) -> None:
        response = make_narrative_response()
        self.assertEqual(
            validation_errors(response, narrative_response_schema()),
            [],
        )
        invalid = copy.deepcopy(response)
        invalid["poster_story"]["story_flow"][0]["stage"] = "gap"
        self.assertTrue(
            validation_errors(invalid, narrative_response_schema())
        )

    def test_prepare_renders_prompt_and_semantic_context(self) -> None:
        prompt_path = prepare(
            self.semantic_path,
            workspace=self.workspace,
            check_source=False,
            check_assets=False,
        )
        prompt = prompt_path.read_text(encoding="utf-8")
        self.assertIn("# Poster Narrative Planning", prompt)
        self.assertIn("problem → gap → insight → solution → evidence", prompt)
        self.assertIn("fig-0001", prompt)
        self.assertIn("tbl-0001", prompt)
        self.assertIn("narrativePlanningOutput", prompt)
        self.assertNotIn("$OUTPUT_SCHEMA_JSON", prompt)
        self.assertTrue(
            (
                self.workspace
                / "contexts"
                / "poster_narrative.json"
            ).is_file()
        )

    def test_save_rejects_layout_fields_and_unknown_visuals(self) -> None:
        layout_response = make_narrative_response()
        layout_response["sections"][0]["font_size"] = 24
        with self.assertRaises(Module3Error):
            save(
                self.semantic_path,
                workspace=self.workspace,
                response=self._response_path(layout_response),
                check_source=False,
                check_assets=False,
            )

        unknown_visual = make_narrative_response()
        unknown_visual["visual_story"][0]["source_id"] = "fig-9999"
        with self.assertRaises(Module3Error):
            save(
                self.semantic_path,
                workspace=self.workspace,
                response=self._response_path(unknown_visual),
                check_source=False,
                check_assets=False,
            )

    def test_full_handoff_builds_valid_poster_narrative(self) -> None:
        saved = save(
            self.semantic_path,
            workspace=self.workspace,
            response=self._response_path(),
            check_source=False,
            check_assets=False,
        )
        self.assertTrue(saved.is_file())

        output_path = self.root / "poster_narrative.json"
        narrative, report = assemble(
            self.semantic_path,
            workspace=self.workspace,
            narrative_schema_path=DEFAULT_NARRATIVE_SCHEMA,
            output_path=output_path,
            check_source=False,
            check_assets=False,
            skill_version="1.0.0",
        )
        write_json_atomic(output_path, narrative)

        self.assertTrue(report["valid"], report["errors"])
        self.assertEqual(
            narrative["artifact_type"],
            "paper2poster.poster_narrative",
        )
        self.assertEqual(narrative["document_id"], self.semantic["document_id"])
        self.assertEqual(
            narrative["source"]["semantic_representation_sha256"],
            file_sha256(self.semantic_path),
        )
        self.assertEqual(
            [
                beat["stage"]
                for beat in narrative["poster_story"]["story_flow"]
            ],
            ["problem", "gap", "insight", "solution", "evidence"],
        )
        self.assertEqual(
            narrative["quality"]["coverage"]["selected_figure_count"],
            1,
        )
        self.assertEqual(
            narrative["quality"]["coverage"]["selected_table_count"],
            1,
        )
        self.assertEqual(narrative["quality"]["status"], "degraded")

        second_report = validate_poster_narrative(
            load_json_object(output_path),
            semantic=self.semantic,
            semantic_path=self.semantic_path,
            schema=narrative_schema(),
        )
        self.assertTrue(second_report["valid"], second_report["errors"])

    def test_build_and_validate_cli(self) -> None:
        save(
            self.semantic_path,
            workspace=self.workspace,
            response=self._response_path(),
            check_source=False,
            check_assets=False,
        )
        build_exit = build_main(
            [
                str(self.semantic_path),
                "--workspace",
                str(self.workspace),
                "--skip-source",
                "--skip-assets",
            ]
        )
        self.assertEqual(build_exit, 0)
        narrative_path = self.root / "poster_narrative.json"
        self.assertTrue(narrative_path.is_file())
        self.assertTrue(
            (self.root / "poster_narrative_validation_report.json").is_file()
        )

        validate_exit = validate_main(
            [
                str(narrative_path),
                "--skip-source",
                "--skip-assets",
            ]
        )
        self.assertEqual(validate_exit, 0)

    def test_validator_rejects_visual_story_inconsistency(self) -> None:
        response = make_narrative_response()
        response["visual_story"][0]["section_ids"] = ["poster-sec-005"]
        report = validate_narrative_payload(
            response,
            semantic=self.semantic,
        )
        self.assertFalse(report["valid"])
        self.assertIn(
            "VISUAL_NOT_IN_SECTION_SOURCES",
            {error["code"] for error in report["errors"]},
        )
        self.assertIn(
            "VISUAL_ROLE_STAGE_MISMATCH",
            {error["code"] for error in report["errors"]},
        )

    def test_validator_rejects_tampered_semantic_hash(self) -> None:
        save(
            self.semantic_path,
            workspace=self.workspace,
            response=self._response_path(),
            check_source=False,
            check_assets=False,
        )
        narrative, report = assemble(
            self.semantic_path,
            workspace=self.workspace,
            narrative_schema_path=DEFAULT_NARRATIVE_SCHEMA,
            output_path=self.root / "poster_narrative.json",
            check_source=False,
            check_assets=False,
            skill_version="1.0.0",
        )
        self.assertTrue(report["valid"], report["errors"])
        narrative["source"]["semantic_representation_sha256"] = "f" * 64
        invalid_report = validate_poster_narrative(
            narrative,
            semantic=self.semantic,
            semantic_path=self.semantic_path,
            schema=narrative_schema(),
        )
        self.assertFalse(invalid_report["valid"])
        self.assertIn(
            "SEMANTIC_HASH_MISMATCH",
            {error["code"] for error in invalid_report["errors"]},
        )


if __name__ == "__main__":
    unittest.main()
