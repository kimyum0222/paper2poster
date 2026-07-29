from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

from jsonschema import Draft202012Validator


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module3.common import validation_errors  # noqa: E402
from module4.layout_engine import compute_layout  # noqa: E402
from module4.template_loader import load_template_for_layout  # noqa: E402
from module4.text_measurement import (  # noqa: E402
    UnicodeTextMeasurer,
    points_to_unit,
    unit_to_points,
    wrap_text,
)
from module4.typography_engine import (  # noqa: E402
    DEFAULT_TEXT_LAYOUT_SCHEMA_PATH,
    TypographyInputError,
    build_text_layout,
    compute_text_layout,
    validate_text_layout_document,
)
from tests.test_module3_content import make_content_response  # noqa: E402
from tests.test_module4_layout_engine import (  # noqa: E402
    GENERATED_AT,
    HASH_A,
    HASH_B,
    HASH_C,
    _adapt_real_spec,
    _real_inputs,
    make_poster_assets,
    make_poster_spec,
)


def make_poster_content() -> dict[str, object]:
    response = make_content_response()
    return {
        "artifact_type": "paper2poster.poster_content",
        "schema_version": "3.0.0",
        "document_id": f"sha256:{HASH_A}",
        "source": {
            "semantic_representation_path": "semantic_representation.json",
            "semantic_representation_sha256": HASH_B,
            "semantic_schema_version": "1.0.0",
            "poster_narrative_path": "poster_narrative.json",
            "poster_narrative_sha256": HASH_C,
            "poster_narrative_schema_version": "2.0.0",
        },
        "provenance": {
            "method": "agent_reasoning",
            "module": "poster_content_generation",
            "skill": "paper2poster",
            "skill_version": "1.0.0",
            "generated_at": GENERATED_AT,
        },
        "poster_identity": {
            "source_title": "A Grounded Research Paper",
            "display_title": "A Grounded Research Paper",
            "authors": [
                {
                    "name": "Researcher",
                    "affiliation_ids": [],
                }
            ],
            "affiliations": [],
            "logos": [],
            "source_refs": [
                "semantic_representation#/metadata/title",
                "semantic_representation#/metadata/authors",
            ],
        },
        **response,
        "quality": {
            "status": "complete",
            "input_validation": {
                "semantic_valid": True,
                "narrative_valid": True,
                "source_checked": True,
                "assets_checked": True,
            },
            "coverage": {
                "section_count": 5,
                "content_block_count": 11,
                "block_type_counts": {
                    "section_lede": 2,
                    "problem_statement": 1,
                    "bullet_list": 0,
                    "method_steps": 1,
                    "equation_callout": 0,
                    "key_number": 1,
                    "comparison": 1,
                    "result_highlight": 0,
                    "figure_annotation": 1,
                    "figure_caption": 2,
                    "takeaway": 2,
                },
                "selected_visual_count": 2,
                "figure_caption_count": 2,
                "figure_annotation_count": 1,
                "captioned_visual_count": 2,
                "essential_high_section_count": 4,
                "enriched_essential_high_section_count": 4,
                "uniformly_sparse_section_count": 1,
                "grounded_title_ratio": 1,
                "grounded_block_ratio": 1,
            },
            "warnings": [],
        },
    }


class Module4TypographyEngineTest(unittest.TestCase):
    def setUp(self) -> None:
        self.schema = json.loads(
            DEFAULT_TEXT_LAYOUT_SCHEMA_PATH.read_text(encoding="utf-8")
        )
        self.content = make_poster_content()
        self.layout = compute_layout(
            make_poster_spec("three_column"),
            self.content,
            make_poster_assets(),
            load_template_for_layout("three_column"),
            generated_at=GENERATED_AT,
        )

    def _compute(
        self,
        *,
        layout: dict[str, object] | None = None,
        content: dict[str, object] | None = None,
    ) -> dict[str, object]:
        return compute_text_layout(
            layout or self.layout,
            content or self.content,
            generated_at=GENERATED_AT,
        )

    def test_schema_and_normal_short_text(self) -> None:
        Draft202012Validator.check_schema(self.schema)
        example = json.loads(
            (
                PROJECT_ROOT
                / "module4"
                / "examples"
                / "text_layout.example.json"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(validation_errors(example, self.schema), [])
        text_layout = self._compute()

        self.assertEqual(validation_errors(text_layout, self.schema), [])
        self.assertEqual(
            validate_text_layout_document(
                text_layout,
                layout=self.layout,
                poster_content=self.content,
            ),
            (),
        )
        self.assertEqual(text_layout["quality"]["status"], "complete")
        self.assertFalse(
            text_layout["quality"]["overflow"]["any_overflow"]
        )
        title = text_layout["text_blocks"][0]
        self.assertEqual(title["content_kind"], "section_title")
        self.assertEqual(title["text"], "Why the Problem Matters")
        self.assertEqual(title["typography"]["font_family"], "Noto Sans")
        self.assertEqual(title["typography"]["font_weight"], 700)
        self.assertEqual(title["typography"]["font_size"], 36.0)
        self.assertEqual(title["typography"]["minimum_size"], 32.0)
        self.assertEqual(
            text_layout["measurement"]["font_roles"]["poster_title"],
            {
                "default_size_pt": 80.0,
                "minimum_size_pt": 72.0,
            },
        )
        sizes = {
            block["content_kind"]: block["typography"]["font_size"]
            for block in text_layout["text_blocks"]
        }
        self.assertEqual(sizes["section_lede"], 24.0)
        self.assertEqual(sizes["figure_caption"], 18.0)

    def test_wrapping_example_and_long_paragraph(self) -> None:
        measurer = UnicodeTextMeasurer()
        example = (
            "Memory augmented agents improve long horizon reasoning"
        )
        width = measurer.measure(
            "Memory augmented agents",
            font_size=18,
        ) + 0.01
        wrapped = wrap_text(
            example,
            max_width=width,
            font_size=18,
        )
        self.assertEqual(
            wrapped.lines,
            (
                "Memory augmented agents",
                "improve long horizon",
                "reasoning",
            ),
        )

        long_content = copy.deepcopy(self.content)
        paragraph = (
            "Memory augmented agents combine retrieved evidence with "
            "structured reasoning while preserving every reported "
            "condition and qualification from the experiment."
        )
        long_content["sections"][0]["content_blocks"][0]["text"] = paragraph
        text_layout = self._compute(content=long_content)
        block = next(
            value
            for value in text_layout["text_blocks"]
            if value.get("content_block_id") == "content-0001"
        )
        self.assertGreater(len(block["lines"]), 1)
        self.assertEqual(block["text"], paragraph)
        self.assertEqual(" ".join(block["lines"]), paragraph)

    def test_multi_section_text_uses_each_fixed_section_region(self) -> None:
        text_layout = self._compute()
        content_sections = self.content["sections"]
        body_regions = {
            region["section_id"]: region
            for region in self.layout["text_regions"]
            if region["purpose"] == "section_body"
        }
        self.assertGreater(len(content_sections), 1)
        self.assertEqual(
            {block["section_id"] for block in text_layout["text_blocks"]},
            {section["id"] for section in content_sections},
        )

        for section in content_sections:
            section_id = section["id"]
            body_blocks = [
                block
                for block in text_layout["text_blocks"]
                if block["section_id"] == section_id
                and block["content_kind"] != "figure_caption"
            ]
            self.assertEqual(
                body_blocks[0]["content_kind"],
                "section_title",
            )
            self.assertTrue(
                all(
                    block["region_id"] == body_regions[section_id]["id"]
                    for block in body_blocks
                )
            )
            for upper, lower in zip(body_blocks, body_blocks[1:]):
                self.assertLessEqual(
                    upper["y"] + upper["height"],
                    lower["y"],
                )

    def test_oversized_unbroken_bullet_wraps_without_rewriting(self) -> None:
        content = copy.deepcopy(self.content)
        bullet = "MemoryAugmentedReasoning" * 9
        self.assertLessEqual(len(bullet), 220)
        content["sections"][1]["content_blocks"][0]["text"] = bullet

        text_layout = self._compute(content=content)
        block = next(
            value
            for value in text_layout["text_blocks"]
            if value.get("content_block_id") == "content-0003"
        )
        self.assertGreater(len(block["lines"]), 1)
        self.assertEqual("".join(block["lines"]), bullet)
        self.assertNotIn("-", "".join(block["lines"]))

    def test_multilingual_cjk_text_is_measured_and_wrapped(self) -> None:
        content = copy.deepcopy(self.content)
        content["language"] = "zh-CN"
        title = "记忆增强智能体推理"
        bullet = "记忆增强智能体通过检索证据与结构化推理提升复杂任务表现"
        content["sections"][0]["title"] = title
        content["sections"][0]["content_blocks"][0]["text"] = bullet

        text_layout = self._compute(content=content)
        title_block = text_layout["text_blocks"][0]
        body_block = next(
            value
            for value in text_layout["text_blocks"]
            if value.get("content_block_id") == "content-0001"
        )
        self.assertEqual(
            title_block["typography"]["font_family"],
            "Noto Sans CJK SC",
        )
        self.assertEqual("".join(title_block["lines"]), title)
        self.assertEqual("".join(body_block["lines"]), bullet)
        self.assertTrue(
            all(line_box["width"] > 0 for line_box in body_block["line_boxes"])
        )

    def test_overflow_fails_feasibility_without_changing_content(self) -> None:
        constrained_layout = copy.deepcopy(self.layout)
        body_region = next(
            region
            for region in constrained_layout["text_regions"]
            if region["section_id"] == "poster-sec-002"
            and region["purpose"] == "section_body"
        )
        body_region["height"] = 4
        original = copy.deepcopy(self.content)

        text_layout = self._compute(layout=constrained_layout)
        summary = text_layout["quality"]["overflow"]
        overflow_blocks = [
            block
            for block in text_layout["text_blocks"]
            if block["overflow"]["overflow"]
        ]
        self.assertTrue(summary["any_overflow"])
        self.assertGreater(summary["overflow_block_count"], 0)
        self.assertEqual(text_layout["quality"]["status"], "failed")
        self.assertEqual(
            text_layout["quality"]["feasibility"]["status"],
            "failed",
        )
        self.assertTrue(text_layout["quality"]["errors"])
        self.assertIn(
            "TEXT_REGION_MINIMUM_FONT_OVERFLOW",
            {
                issue["code"]
                for issue in text_layout["quality"]["errors"]
            },
        )
        self.assertTrue(
            any(
                block["overflow"]["reason"]
                == "text height exceeds region"
                for block in overflow_blocks
            )
        )
        self.assertEqual(self.content, original)

    def test_measure_width_is_capped_and_composition_aware(self) -> None:
        text_layout = self._compute()
        max_width = text_layout["measurement"]["max_text_measure_width"]
        available_widths = {
            block["section_id"]: block["overflow"]["available_width"]
            for block in text_layout["text_blocks"]
            if block["content_kind"] == "section_title"
        }
        self.assertTrue(
            all(width <= max_width for width in available_widths.values())
        )
        self.assertGreater(len(set(available_widths.values())), 1)

    def test_three_templates_by_three_real_papers_are_feasible(self) -> None:
        for case in ("react", "resnet", "llama"):
            original_spec, content, assets = _real_inputs(case)
            for layout_type in (
                "three_column",
                "central_method",
                "story_flow",
            ):
                with self.subTest(case=case, layout_type=layout_type):
                    spec = _adapt_real_spec(
                        case,
                        layout_type,
                        original_spec,
                    )
                    layout = compute_layout(
                        spec,
                        content,
                        assets,
                        load_template_for_layout(layout_type),
                        generated_at=GENERATED_AT,
                    )
                    text_layout = compute_text_layout(
                        layout,
                        content,
                        generated_at=GENERATED_AT,
                    )
                    self.assertEqual(text_layout["quality"]["status"], "complete")
                    self.assertEqual(
                        text_layout["quality"]["feasibility"]["status"],
                        "passed",
                    )
                    self.assertTrue(
                        all(
                            block["typography"]["font_size"]
                            >= block["typography"]["minimum_size"]
                            for block in text_layout["text_blocks"]
                        )
                    )

    def test_caption_overflow_identifies_visual_and_section(self) -> None:
        constrained_layout = copy.deepcopy(self.layout)
        caption_region = next(
            region
            for region in constrained_layout["text_regions"]
            if region["purpose"] == "caption"
        )
        caption_region["height"] = 1
        text_layout = self._compute(layout=constrained_layout)
        issue = next(
            issue
            for issue in text_layout["quality"]["errors"]
            if issue["code"] == "VISUAL_CAPTION_INFEASIBLE"
        )
        self.assertEqual(issue["source_id"], caption_region["visual_source_id"])
        self.assertEqual(issue["section_id"], caption_region["section_id"])
        self.assertEqual(issue["component_id"], caption_region["id"])

    def test_validator_detects_modified_text_and_overflow_status(self) -> None:
        text_layout = self._compute()
        modified = copy.deepcopy(text_layout)
        modified["text_blocks"][0]["text"] = "Rewritten title"
        codes = {
            issue.code
            for issue in validate_text_layout_document(
                modified,
                layout=self.layout,
                poster_content=self.content,
            )
        }
        self.assertIn("TEXT_MODIFIED", codes)

        bad_overflow = copy.deepcopy(text_layout)
        bad_overflow["text_blocks"][0]["overflow"]["overflow"] = True
        bad_overflow["text_blocks"][0]["overflow"]["reason"] = (
            "text height exceeds region"
        )
        codes = {
            issue.code
            for issue in validate_text_layout_document(
                bad_overflow,
                layout=self.layout,
                poster_content=self.content,
            )
        }
        self.assertIn("OVERFLOW_STATUS_MISMATCH", codes)

        bad_geometry = copy.deepcopy(text_layout)
        bad_geometry["text_blocks"][0]["x"] += 1
        codes = {
            issue.code
            for issue in validate_text_layout_document(
                bad_geometry,
                layout=self.layout,
                poster_content=self.content,
            )
        }
        self.assertIn("TEXT_GEOMETRY_MISMATCH", codes)

        below_minimum = copy.deepcopy(text_layout)
        below_minimum["text_blocks"][0]["typography"]["font_size"] = 31
        self.assertTrue(validation_errors(below_minimum, self.schema))
        codes = {
            issue.code
            for issue in validate_text_layout_document(
                below_minimum,
                layout=self.layout,
                poster_content=self.content,
            )
        }
        self.assertIn("TEXT_LAYOUT_SCHEMA", codes)

        constrained_layout = copy.deepcopy(self.layout)
        body_region = next(
            region
            for region in constrained_layout["text_regions"]
            if region["section_id"] == "poster-sec-002"
            and region["purpose"] == "section_body"
        )
        body_region["height"] = 4
        overflow_layout = self._compute(layout=constrained_layout)
        overflow_block = next(
            block
            for block in overflow_layout["text_blocks"]
            if block["overflow"]["overflow"]
        )
        overflow_block["overflow"]["reason"] = "text width exceeds region"
        codes = {
            issue.code
            for issue in validate_text_layout_document(
                overflow_layout,
                layout=constrained_layout,
                poster_content=self.content,
            )
        }
        self.assertIn("OVERFLOW_REASON_MISMATCH", codes)

    def test_schema_rejects_svg_html_and_css(self) -> None:
        text_layout = self._compute()
        for field, value in (
            ("svg", "<svg/>"),
            ("html", "<p>text</p>"),
            ("css", "p {}"),
        ):
            with self.subTest(field=field):
                invalid = copy.deepcopy(text_layout)
                invalid["text_blocks"][0][field] = value
                self.assertTrue(validation_errors(invalid, self.schema))

    def test_document_mismatch_is_rejected(self) -> None:
        content = copy.deepcopy(self.content)
        content["document_id"] = f"sha256:{'f' * 64}"
        with self.assertRaises(TypographyInputError) as context:
            self._compute(content=content)
        self.assertIn(
            "DOCUMENT_ID_MISMATCH",
            {issue.code for issue in context.exception.issues},
        )

    def test_unit_conversion_is_reversible(self) -> None:
        for unit in ("mm", "cm", "in", "pt", "px"):
            with self.subTest(unit=unit):
                converted = points_to_unit(72, unit)
                self.assertAlmostEqual(
                    unit_to_points(converted, unit),
                    72,
                )

    def test_build_writes_outputs_and_preserves_inputs(self) -> None:
        original_layout = copy.deepcopy(self.layout)
        original_content = copy.deepcopy(self.content)
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            layout_path = root / "layout.json"
            content_path = root / "poster_content.json"
            layout_path.write_text(
                json.dumps(self.layout, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            content_path.write_text(
                json.dumps(self.content, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

            text_layout, report = build_text_layout(
                layout_path,
                content_path,
            )

            self.assertTrue((root / "text_layout.json").is_file())
            self.assertTrue(
                (root / "text_layout_validation_report.json").is_file()
            )
            self.assertTrue(report["valid"])
            self.assertEqual(text_layout["artifact_type"], "paper2poster.text_layout")
            self.assertEqual(
                json.loads(layout_path.read_text(encoding="utf-8")),
                original_layout,
            )
            self.assertEqual(
                json.loads(content_path.read_text(encoding="utf-8")),
                original_content,
            )

    def test_build_gate_returns_invalid_report_on_overflow(self) -> None:
        constrained_layout = copy.deepcopy(self.layout)
        body_region = next(
            region
            for region in constrained_layout["text_regions"]
            if region["section_id"] == "poster-sec-002"
            and region["purpose"] == "section_body"
        )
        body_region["height"] = 4
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            layout_path = root / "layout.json"
            content_path = root / "poster_content.json"
            layout_path.write_text(
                json.dumps(constrained_layout, ensure_ascii=False, indent=2)
                + "\n",
                encoding="utf-8",
            )
            content_path.write_text(
                json.dumps(self.content, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            text_layout, report = build_text_layout(
                layout_path,
                content_path,
            )
            self.assertFalse(report["valid"])
            self.assertEqual(text_layout["quality"]["status"], "failed")
            self.assertFalse(
                report["checks"]["layout_typography_feasible"]
            )
            self.assertTrue(report["errors"])


if __name__ == "__main__":
    unittest.main()
