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
)
from module3.build_poster_narrative import (  # noqa: E402
    assemble as assemble_narrative,
)
from module3.build_poster_spec import (  # noqa: E402
    assemble as assemble_spec,
    main as build_spec_main,
)
from module3.common import (  # noqa: E402
    DEFAULT_CONTENT_SCHEMA,
    DEFAULT_NARRATIVE_SCHEMA,
    DEFAULT_SPEC_SCHEMA,
    Module3Error,
    file_sha256,
    load_json_object,
    spec_response_schema,
    spec_schema,
    validation_errors,
    write_json_atomic,
)
from module3.generate_content import save as save_content  # noqa: E402
from module3.plan_layout import prepare, save  # noqa: E402
from module3.plan_narrative import save as save_narrative  # noqa: E402
from module3.validate_spec import (  # noqa: E402
    load_layout_inputs,
    main as validate_spec_main,
    validate_poster_spec,
    validate_spec_payload,
)
from tests.test_module3_content import make_content_response  # noqa: E402
from tests.test_module3_narrative import (  # noqa: E402
    make_narrative_response,
    make_semantic,
)


def make_spec_response() -> dict[str, object]:
    return {
        "layout": {
            "type": "central_method",
            "rationale": (
                "The method is the visual focus, with motivation on the left "
                "and evidence on the right."
            ),
            "reading_order": [
                "poster-sec-001",
                "poster-sec-002",
                "poster-sec-003",
                "poster-sec-004",
                "poster-sec-005",
            ],
            "sections": [
                {
                    "id": "poster-sec-001",
                    "position": "left_support",
                    "priority": "secondary",
                    "space_weight": 2,
                    "order_in_position": 1,
                    "keep_together": True,
                    "composition": "text_only",
                    "visual_text_relation": "stacked",
                    "target_visual_share": "none",
                    "density_target": "medium",
                    "allow_span": 1,
                    "content_order": [
                        "content-0001",
                        "content-0002",
                    ],
                },
                {
                    "id": "poster-sec-002",
                    "position": "left_support",
                    "priority": "secondary",
                    "space_weight": 2,
                    "order_in_position": 2,
                    "keep_together": True,
                    "composition": "highlight_with_evidence",
                    "visual_text_relation": "stacked",
                    "target_visual_share": "none",
                    "density_target": "medium",
                    "allow_span": 1,
                    "content_order": [
                        "content-0003",
                        "content-0004",
                    ],
                },
                {
                    "id": "poster-sec-003",
                    "position": "center_focus",
                    "priority": "primary",
                    "space_weight": 3,
                    "order_in_position": 1,
                    "keep_together": True,
                    "composition": "visual_lead",
                    "visual_text_relation": "side_by_side",
                    "target_visual_share": "dominant",
                    "density_target": "high",
                    "allow_span": 2,
                    "content_order": [
                        "content-0005",
                        "fig-0001",
                        "content-0007",
                        "content-0006",
                    ],
                },
                {
                    "id": "poster-sec-004",
                    "position": "bottom_evidence",
                    "priority": "primary",
                    "space_weight": 3,
                    "order_in_position": 1,
                    "keep_together": True,
                    "composition": "highlight_with_evidence",
                    "visual_text_relation": "side_by_side",
                    "target_visual_share": "balanced",
                    "density_target": "high",
                    "allow_span": 2,
                    "content_order": [
                        "content-0008",
                        "tbl-0001",
                        "content-0010",
                        "content-0009",
                    ],
                },
                {
                    "id": "poster-sec-005",
                    "position": "right_support",
                    "priority": "secondary",
                    "space_weight": 2,
                    "order_in_position": 1,
                    "keep_together": True,
                    "composition": "text_only",
                    "visual_text_relation": "stacked",
                    "target_visual_share": "none",
                    "density_target": "low",
                    "allow_span": 1,
                    "content_order": [
                        "content-0011",
                    ],
                },
            ],
        },
        "visual_elements": [
            {
                "source_id": "fig-0001",
                "section_id": "poster-sec-003",
                "caption_block_id": "content-0006",
                "display_role": "focal_method",
                "size_level": "hero",
                "caption_position": "below",
                "order_in_section": 1,
            },
            {
                "source_id": "tbl-0001",
                "section_id": "poster-sec-004",
                "caption_block_id": "content-0009",
                "display_role": "primary_evidence",
                "size_level": "large",
                "caption_position": "below",
                "order_in_section": 1,
            },
        ],
        "rendering_hints": {
            "orientation": "landscape",
            "reading_direction": "left_to_right",
            "density": "balanced",
            "section_gap_level": "medium",
            "content_overflow_policy": "fail",
        },
    }


class Module3SpecWorkflowTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.workspace = self.root / "poster_intermediate"
        self.semantic_path = self.root / "semantic_representation.json"
        self.narrative_path = self.root / "poster_narrative.json"
        self.content_path = self.root / "poster_content.json"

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

        content_response_path = self.root / "agent-content.json"
        write_json_atomic(content_response_path, make_content_response())
        save_content(
            self.narrative_path,
            self.semantic_path,
            workspace=self.workspace,
            response=content_response_path,
            check_source=False,
            check_assets=False,
        )
        content, content_report = assemble_content(
            self.narrative_path,
            self.semantic_path,
            workspace=self.workspace,
            content_schema_path=DEFAULT_CONTENT_SCHEMA,
            narrative_schema_path=DEFAULT_NARRATIVE_SCHEMA,
            output_path=self.content_path,
            check_source=False,
            check_assets=False,
            skill_version="1.0.0",
        )
        self.assertTrue(content_report["valid"], content_report["errors"])
        write_json_atomic(self.content_path, content)
        self.content = content

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def _response_path(
        self,
        value: dict[str, object] | None = None,
    ) -> Path:
        path = self.root / "agent-poster-spec.json"
        write_json_atomic(path, value or make_spec_response())
        return path

    def test_spec_schema_rejects_coordinates_fonts_and_svg(self) -> None:
        response = make_spec_response()
        self.assertEqual(
            validation_errors(response, spec_response_schema()),
            [],
        )
        for field, value in (
            ("x", 10),
            ("font_size", 24),
            ("svg", "<svg/>"),
        ):
            with self.subTest(field=field):
                invalid = copy.deepcopy(response)
                invalid["layout"]["sections"][0][field] = value
                self.assertTrue(
                    validation_errors(invalid, spec_response_schema())
                )

    def test_prepare_uses_content_as_only_explicit_input(self) -> None:
        prompt_path = prepare(
            self.content_path,
            workspace=self.workspace,
        )
        prompt = prompt_path.read_text(encoding="utf-8")
        self.assertIn("# Poster Layout Planning", prompt)
        self.assertIn("central_method", prompt)
        self.assertIn("content-0005", prompt)
        self.assertIn("target_visual_share", prompt)
        self.assertIn("poster-sec-005", prompt)
        self.assertIn("layoutPlanningOutput", prompt)
        self.assertNotIn("$LAYOUT_CONTEXT_JSON", prompt)
        self.assertTrue(
            (self.workspace / "contexts" / "poster_spec.json").is_file()
        )

    def test_save_rejects_position_for_wrong_layout(self) -> None:
        response = make_spec_response()
        response["layout"]["sections"][0]["position"] = "column_1"
        with self.assertRaises(Module3Error):
            save(
                self.content_path,
                workspace=self.workspace,
                response=self._response_path(response),
            )

    def test_validator_requires_every_section_and_reading_order(self) -> None:
        response = make_spec_response()
        response["layout"]["sections"] = response["layout"]["sections"][:-1]
        response["layout"]["reading_order"] = list(
            reversed(response["layout"]["reading_order"])
        )
        report = validate_spec_payload(
            response,
            content=self.content,
            narrative=self.narrative,
        )
        self.assertFalse(report["valid"])
        codes = {error["code"] for error in report["errors"]}
        self.assertIn("SECTION_ALLOCATION_MISMATCH", codes)
        self.assertIn("READING_ORDER_MISMATCH", codes)

    def test_validator_checks_visual_size_role_and_caption(self) -> None:
        response = make_spec_response()
        response["visual_elements"][0]["size_level"] = "small"
        response["visual_elements"][0]["display_role"] = "context"
        response["visual_elements"][1]["caption_block_id"] = "content-0006"
        report = validate_spec_payload(
            response,
            content=self.content,
            narrative=self.narrative,
        )
        self.assertFalse(report["valid"])
        codes = {error["code"] for error in report["errors"]}
        self.assertIn("ESSENTIAL_VISUAL_TOO_SMALL", codes)
        self.assertIn("DISPLAY_ROLE_MISMATCH", codes)
        self.assertIn("CAPTION_BLOCK_MISMATCH", codes)

    def test_validator_checks_section_composition_and_content_order(self) -> None:
        response = make_spec_response()
        response["layout"]["sections"][2]["composition"] = "text_only"
        response["layout"]["sections"][2]["content_order"] = [
            "content-0005"
        ]
        report = validate_spec_payload(
            response,
            content=self.content,
            narrative=self.narrative,
        )
        self.assertFalse(report["valid"])
        codes = {error["code"] for error in report["errors"]}
        self.assertIn("TEXT_ONLY_SECTION_HAS_VISUAL", codes)
        self.assertIn("SECTION_CONTENT_ORDER_MISMATCH", codes)

    def test_input_loader_rejects_tampered_narrative_hash(self) -> None:
        tampered = copy.deepcopy(self.content)
        tampered["source"]["poster_narrative_sha256"] = "f" * 64
        tampered_path = self.root / "tampered-content.json"
        write_json_atomic(tampered_path, tampered)
        with self.assertRaises(Module3Error):
            load_layout_inputs(tampered_path)

    def test_full_handoff_builds_valid_poster_spec(self) -> None:
        saved = save(
            self.content_path,
            workspace=self.workspace,
            response=self._response_path(),
        )
        self.assertTrue(saved.is_file())

        output_path = self.root / "poster_spec.json"
        spec, report = assemble_spec(
            self.content_path,
            workspace=self.workspace,
            spec_schema_path=DEFAULT_SPEC_SCHEMA,
            content_schema_path=DEFAULT_CONTENT_SCHEMA,
            narrative_schema_path=DEFAULT_NARRATIVE_SCHEMA,
            output_path=output_path,
            skill_version="1.0.0",
        )
        write_json_atomic(output_path, spec)

        self.assertTrue(report["valid"], report["errors"])
        self.assertEqual(
            spec["artifact_type"],
            "paper2poster.poster_spec",
        )
        self.assertEqual(spec["document_id"], self.content["document_id"])
        self.assertEqual(
            spec["source"]["poster_content_sha256"],
            file_sha256(self.content_path),
        )
        self.assertEqual(
            spec["source"]["poster_narrative_sha256"],
            file_sha256(self.narrative_path),
        )
        self.assertEqual(spec["layout"]["type"], "central_method")
        self.assertEqual(
            spec["quality"]["coverage"]["allocated_section_ratio"],
            1.0,
        )
        self.assertEqual(
            spec["quality"]["coverage"]["allocated_visual_ratio"],
            1.0,
        )

        second_report = validate_poster_spec(
            load_json_object(output_path),
            content=self.content,
            narrative=self.narrative,
            content_path=self.content_path,
            narrative_path=self.narrative_path,
            schema=spec_schema(),
        )
        self.assertTrue(second_report["valid"], second_report["errors"])

    def test_build_and_validate_cli(self) -> None:
        save(
            self.content_path,
            workspace=self.workspace,
            response=self._response_path(),
        )
        build_exit = build_spec_main(
            [
                str(self.content_path),
                "--workspace",
                str(self.workspace),
                "--skip-poster-assets",
            ]
        )
        self.assertEqual(build_exit, 0)
        spec_path = self.root / "poster_spec.json"
        self.assertTrue(spec_path.is_file())
        self.assertTrue(
            (self.root / "poster_spec_validation_report.json").is_file()
        )

        validate_exit = validate_spec_main([str(spec_path)])
        self.assertEqual(validate_exit, 0)


if __name__ == "__main__":
    unittest.main()
