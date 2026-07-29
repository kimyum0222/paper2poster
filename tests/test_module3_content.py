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
from module3.build_poster_content import (  # noqa: E402
    assemble as assemble_content,
    main as build_content_main,
)
from module3.build_poster_narrative import (  # noqa: E402
    assemble as assemble_narrative,
)
from module3.common import (  # noqa: E402
    DEFAULT_CONTENT_SCHEMA,
    DEFAULT_NARRATIVE_SCHEMA,
    Module3Error,
    content_response_schema,
    content_schema,
    file_sha256,
    load_json_object,
    validation_errors,
    write_json_atomic,
)
from module3.generate_content import (  # noqa: E402
    prepare,
    save,
)
from module3.plan_narrative import save as save_narrative  # noqa: E402
from module3.validate_content import (  # noqa: E402
    main as validate_content_main,
    validate_content_payload,
    validate_poster_content,
)
from tests.test_module3_narrative import (  # noqa: E402
    make_narrative_response,
    make_semantic,
)


def make_content_response() -> dict[str, object]:
    paragraph_id = "sec-0001-p0001"
    return {
        "language": "en",
        "sections": [
            {
                "id": "poster-sec-001",
                "title": "Why the Problem Matters",
                "title_source_ids": [paragraph_id],
                "content_blocks": [
                    {
                        "block_id": "content-0001",
                        "type": "problem_statement",
                        "text": (
                            "The paper identifies a concrete problem that "
                            "motivates a new method."
                        ),
                        "source_ids": [paragraph_id],
                        "claim_ids": ["clm-0001"],
                        "evidence_ids": [],
                    },
                    {
                        "block_id": "content-0002",
                        "type": "section_lede",
                        "text": (
                            "The audience first needs the grounded motivation "
                            "for changing the current approach."
                        ),
                        "source_ids": [paragraph_id],
                        "claim_ids": ["clm-0001"],
                        "evidence_ids": [],
                    },
                ],
            },
            {
                "id": "poster-sec-002",
                "title": "The Core Insight",
                "title_source_ids": [paragraph_id],
                "content_blocks": [
                    {
                        "block_id": "content-0003",
                        "type": "section_lede",
                        "text": (
                            "A grounded contribution reframes how the method "
                            "addresses the motivating problem."
                        ),
                        "source_ids": [paragraph_id],
                        "claim_ids": ["clm-0001"],
                        "evidence_ids": [],
                    },
                    {
                        "block_id": "content-0004",
                        "type": "takeaway",
                        "text": (
                            "The contribution connects the identified problem "
                            "to a concrete method."
                        ),
                        "source_ids": [paragraph_id],
                        "claim_ids": ["clm-0001"],
                        "evidence_ids": [],
                    },
                ],
            },
            {
                "id": "poster-sec-003",
                "title": "How the Method Works",
                "title_source_ids": ["fig-0001"],
                "content_blocks": [
                    {
                        "block_id": "content-0005",
                        "type": "method_steps",
                        "text": (
                            "The proposed system directly implements the "
                            "paper's method contribution."
                        ),
                        "source_ids": ["fig-0001"],
                        "claim_ids": ["clm-0001"],
                        "evidence_ids": ["evd-0001"],
                    },
                    {
                        "block_id": "content-0006",
                        "type": "figure_caption",
                        "text": (
                            "Method overview: the system components work "
                            "together to address the stated problem."
                        ),
                        "source_ids": ["fig-0001"],
                        "claim_ids": ["clm-0001"],
                        "evidence_ids": ["evd-0001"],
                        "visual_source_id": "fig-0001",
                    },
                    {
                        "block_id": "content-0007",
                        "type": "figure_annotation",
                        "text": (
                            "The visual connects the method components to the "
                            "paper's central claim."
                        ),
                        "source_ids": ["fig-0001"],
                        "claim_ids": ["clm-0001"],
                        "evidence_ids": ["evd-0001"],
                        "visual_source_id": "fig-0001",
                    },
                ],
            },
            {
                "id": "poster-sec-004",
                "title": "Evidence That It Works",
                "title_source_ids": ["tbl-0001"],
                "content_blocks": [
                    {
                        "block_id": "content-0008",
                        "type": "comparison",
                        "text": (
                            "The reported evaluation compares the proposed "
                            "method with the stated alternatives."
                        ),
                        "source_ids": ["tbl-0001"],
                        "claim_ids": ["clm-0001"],
                        "evidence_ids": ["evd-0001"],
                    },
                    {
                        "block_id": "content-0009",
                        "type": "figure_caption",
                        "text": (
                            "Main evaluation results compare the proposed "
                            "method with the reported alternatives."
                        ),
                        "source_ids": ["tbl-0001"],
                        "claim_ids": ["clm-0001"],
                        "evidence_ids": ["evd-0001"],
                        "visual_source_id": "tbl-0001",
                    },
                    {
                        "block_id": "content-0010",
                        "type": "key_number",
                        "text": (
                            "The proposed method reaches a score of 90 in "
                            "the reported test setting."
                        ),
                        "source_ids": ["tbl-0001"],
                        "claim_ids": ["clm-0001"],
                        "evidence_ids": ["evd-0001"],
                    },
                ],
            },
            {
                "id": "poster-sec-005",
                "title": "What to Remember",
                "title_source_ids": [paragraph_id],
                "content_blocks": [
                    {
                        "block_id": "content-0011",
                        "type": "takeaway",
                        "text": (
                            "The proposed method connects the grounded problem "
                            "to the paper's supported contribution."
                        ),
                        "source_ids": [paragraph_id],
                        "claim_ids": ["clm-0001"],
                        "evidence_ids": [],
                    }
                ],
            },
        ],
    }


class Module3ContentWorkflowTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.workspace = self.root / "poster_intermediate"
        self.semantic_path = self.root / "semantic_representation.json"
        self.narrative_path = self.root / "poster_narrative.json"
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

        narrative_response_path = self.root / "agent-narrative.json"
        write_json_atomic(
            narrative_response_path,
            make_narrative_response(),
        )
        save_narrative(
            self.semantic_path,
            workspace=self.workspace,
            response=narrative_response_path,
            check_source=False,
            check_assets=False,
        )
        narrative, narrative_report = assemble_narrative(
            self.semantic_path,
            workspace=self.workspace,
            narrative_schema_path=DEFAULT_NARRATIVE_SCHEMA,
            output_path=self.narrative_path,
            check_source=False,
            check_assets=False,
            skill_version="1.0.0",
        )
        self.assertTrue(
            narrative_report["valid"],
            narrative_report["errors"],
        )
        write_json_atomic(self.narrative_path, narrative)
        self.narrative = narrative

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def _response_path(
        self,
        value: dict[str, object] | None = None,
    ) -> Path:
        path = self.root / "agent-poster-content.json"
        write_json_atomic(path, value or make_content_response())
        return path

    def test_content_schema_rejects_layout_and_long_copy(self) -> None:
        response = make_content_response()
        self.assertEqual(
            validation_errors(response, content_response_schema()),
            [],
        )

        layout = copy.deepcopy(response)
        layout["sections"][0]["layout"] = {"columns": 2}
        self.assertTrue(
            validation_errors(layout, content_response_schema())
        )

        agent_identity = copy.deepcopy(response)
        agent_identity["poster_identity"] = {
            "source_title": "Invented",
        }
        self.assertTrue(
            validation_errors(agent_identity, content_response_schema())
        )

        verbose = copy.deepcopy(response)
        verbose["sections"][0]["content_blocks"][0]["text"] = "x" * 221
        self.assertTrue(
            validation_errors(verbose, content_response_schema())
        )

    def test_prepare_renders_grounded_content_prompt(self) -> None:
        prompt_path = prepare(
            self.narrative_path,
            self.semantic_path,
            workspace=self.workspace,
            check_source=False,
            check_assets=False,
        )
        prompt = prompt_path.read_text(encoding="utf-8")
        self.assertIn("# Poster Content Generation", prompt)
        self.assertIn("Why Existing Methods Fail", prompt)
        self.assertIn("fig-0001", prompt)
        self.assertIn("tbl-0001", prompt)
        self.assertIn("contentGenerationOutput", prompt)
        self.assertNotIn("$CONTENT_CONTEXT_JSON", prompt)
        self.assertTrue(
            (
                self.workspace / "contexts" / "poster_content.json"
            ).is_file()
        )

    def test_save_rejects_unknown_and_out_of_section_sources(self) -> None:
        unknown = make_content_response()
        unknown["sections"][0]["content_blocks"][0]["source_ids"] = [
            "sec-9999-p9999"
        ]
        with self.assertRaises(Module3Error):
            save(
                self.narrative_path,
                self.semantic_path,
                workspace=self.workspace,
                response=self._response_path(unknown),
                check_source=False,
                check_assets=False,
            )

        outside = make_content_response()
        outside["sections"][0]["content_blocks"][0]["source_ids"] = [
            "tbl-0001"
        ]
        with self.assertRaises(Module3Error):
            save(
                self.narrative_path,
                self.semantic_path,
                workspace=self.workspace,
                response=self._response_path(outside),
                check_source=False,
                check_assets=False,
            )

    def test_validator_rejects_ungrounded_numbers(self) -> None:
        response = make_content_response()
        response["sections"][3]["content_blocks"][2]["text"] = (
            "The proposed method reaches a score of 95."
        )
        report = validate_content_payload(
            response,
            semantic=self.semantic,
            narrative=self.narrative,
        )
        self.assertFalse(report["valid"])
        self.assertIn(
            "UNGROUNDED_NUMERIC_TOKEN",
            {error["code"] for error in report["errors"]},
        )

    def test_validator_requires_one_caption_per_selected_visual(self) -> None:
        response = make_content_response()
        response["sections"][2]["content_blocks"] = [
            response["sections"][2]["content_blocks"][0],
            response["sections"][2]["content_blocks"][2],
        ]
        report = validate_content_payload(
            response,
            semantic=self.semantic,
            narrative=self.narrative,
        )
        self.assertFalse(report["valid"])
        self.assertIn(
            "MISSING_VISUAL_CAPTION",
            {error["code"] for error in report["errors"]},
        )

    def test_full_handoff_builds_valid_poster_content(self) -> None:
        saved = save(
            self.narrative_path,
            self.semantic_path,
            workspace=self.workspace,
            response=self._response_path(),
            check_source=False,
            check_assets=False,
        )
        self.assertTrue(saved.is_file())

        output_path = self.root / "poster_content.json"
        content, report = assemble_content(
            self.narrative_path,
            self.semantic_path,
            workspace=self.workspace,
            content_schema_path=DEFAULT_CONTENT_SCHEMA,
            narrative_schema_path=DEFAULT_NARRATIVE_SCHEMA,
            output_path=output_path,
            check_source=False,
            check_assets=False,
            skill_version="1.0.0",
        )
        write_json_atomic(output_path, content)

        self.assertTrue(report["valid"], report["errors"])
        self.assertEqual(
            content["artifact_type"],
            "paper2poster.poster_content",
        )
        self.assertEqual(content["schema_version"], "3.0.0")
        self.assertEqual(content["document_id"], self.semantic["document_id"])
        self.assertEqual(
            content["poster_identity"],
            {
                "source_title": self.semantic["metadata"]["title"],
                "display_title": self.semantic["metadata"]["title"],
                "authors": [
                    {
                        "name": name,
                        "affiliation_ids": [],
                    }
                    for name in self.semantic["metadata"]["authors"]
                ],
                "affiliations": [],
                "logos": [],
                "source_refs": [
                    "semantic_representation#/metadata/title",
                    "semantic_representation#/metadata/authors",
                ],
            },
        )
        self.assertEqual(content["quality"]["status"], "degraded")
        self.assertIn(
            "POSTER_IDENTITY_AFFILIATIONS_MISSING",
            {
                warning["code"]
                for warning in content["quality"]["warnings"]
            },
        )
        self.assertEqual(
            content["source"]["semantic_representation_sha256"],
            file_sha256(self.semantic_path),
        )
        self.assertEqual(
            content["source"]["poster_narrative_sha256"],
            file_sha256(self.narrative_path),
        )
        self.assertEqual(
            content["quality"]["coverage"]["captioned_visual_count"],
            2,
        )
        self.assertEqual(
            content["quality"]["coverage"]["block_type_counts"]["key_number"],
            1,
        )

        second_report = validate_poster_content(
            load_json_object(output_path),
            semantic=self.semantic,
            narrative=self.narrative,
            semantic_path=self.semantic_path,
            narrative_path=self.narrative_path,
            schema=content_schema(),
        )
        self.assertTrue(second_report["valid"], second_report["errors"])

        tampered = copy.deepcopy(content)
        tampered["poster_identity"]["authors"][0]["name"] = "Invented Author"
        tampered_report = validate_poster_content(
            tampered,
            semantic=self.semantic,
            narrative=self.narrative,
            semantic_path=self.semantic_path,
            narrative_path=self.narrative_path,
            schema=content_schema(),
        )
        self.assertFalse(tampered_report["valid"])
        self.assertIn(
            "POSTER_IDENTITY_AUTHORS_MISMATCH",
            {error["code"] for error in tampered_report["errors"]},
        )

        tampered_title = copy.deepcopy(content)
        tampered_title["poster_identity"]["source_title"] = "Invented Title"
        title_report = validate_poster_content(
            tampered_title,
            semantic=self.semantic,
            narrative=self.narrative,
            semantic_path=self.semantic_path,
            narrative_path=self.narrative_path,
            schema=content_schema(),
        )
        self.assertIn(
            "POSTER_IDENTITY_SOURCE_TITLE_MISMATCH",
            {error["code"] for error in title_report["errors"]},
        )

        tampered_affiliation = copy.deepcopy(content)
        tampered_affiliation["poster_identity"]["affiliations"] = [
            {
                "id": "aff-0001",
                "name": "Invented Institution",
            }
        ]
        affiliation_report = validate_poster_content(
            tampered_affiliation,
            semantic=self.semantic,
            narrative=self.narrative,
            semantic_path=self.semantic_path,
            narrative_path=self.narrative_path,
            schema=content_schema(),
        )
        self.assertIn(
            "POSTER_IDENTITY_AFFILIATIONS_MISMATCH",
            {error["code"] for error in affiliation_report["errors"]},
        )

    def test_sparse_high_importance_sections_emit_soft_warnings(self) -> None:
        response = make_content_response()
        for index, section in enumerate(response["sections"]):
            if index in {2, 3}:
                section["content_blocks"] = [
                    section["content_blocks"][1]
                ]
            else:
                section["content_blocks"] = section["content_blocks"][:1]
        report = validate_content_payload(
            response,
            semantic=self.semantic,
            narrative=self.narrative,
        )
        self.assertTrue(report["valid"], report["errors"])
        codes = {warning["code"] for warning in report["warnings"]}
        self.assertIn("SPARSE_HIGH_IMPORTANCE_SECTION", codes)
        self.assertIn("UNIFORMLY_SPARSE_SECTIONS", codes)

    def test_build_and_validate_cli(self) -> None:
        save(
            self.narrative_path,
            self.semantic_path,
            workspace=self.workspace,
            response=self._response_path(),
            check_source=False,
            check_assets=False,
        )
        build_exit = build_content_main(
            [
                str(self.narrative_path),
                str(self.semantic_path),
                "--workspace",
                str(self.workspace),
                "--skip-source",
                "--skip-assets",
            ]
        )
        self.assertEqual(build_exit, 0)
        content_path = self.root / "poster_content.json"
        self.assertTrue(content_path.is_file())
        self.assertTrue(
            (self.root / "poster_content_validation_report.json").is_file()
        )

        validate_exit = validate_content_main(
            [
                str(content_path),
                "--skip-source",
                "--skip-assets",
            ]
        )
        self.assertEqual(validate_exit, 0)


if __name__ == "__main__":
    unittest.main()
