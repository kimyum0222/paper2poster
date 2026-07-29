from __future__ import annotations

import copy
from dataclasses import FrozenInstanceError
import json
from pathlib import Path
import sys
import tempfile
import unittest

from jsonschema import Draft202012Validator


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module4.template_loader import (  # noqa: E402
    DEFAULT_SCHEMA_PATH,
    TemplateLoadError,
    TemplateSelectionError,
    TemplateValidationError,
    load_template,
    load_template_for_layout,
    load_templates,
    review_template,
    validate_template_data,
)


EXAMPLE_TEMPLATE_PATH = (
    PROJECT_ROOT / "module4" / "templates" / "template.example.json"
)


class Module4TemplateLoaderTest(unittest.TestCase):
    def setUp(self) -> None:
        self.template_data = json.loads(
            EXAMPLE_TEMPLATE_PATH.read_text(encoding="utf-8")
        )

    def _write_template(self, path: Path, value: object) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(value, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    def test_schema_and_all_production_templates_are_valid(self) -> None:
        schema = json.loads(DEFAULT_SCHEMA_PATH.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        self.assertEqual(validate_template_data(self.template_data), ())

        templates = load_templates()
        self.assertEqual(
            {template.template_id for template in templates},
            {"three_column", "central_method", "story_flow"},
        )
        self.assertEqual(
            {template.schema_version for template in templates},
            {"3.0.0"},
        )

    def test_load_example_returns_immutable_engine_interface(self) -> None:
        template = load_template(EXAMPLE_TEMPLATE_PATH)

        self.assertEqual(template.schema_version, "3.0.0")
        self.assertEqual(template.template_id, "example_three_column")
        self.assertEqual(
            template.metadata.display_name,
            "Example Three Column Template",
        )
        self.assertTrue(template.supports("three_column"))
        self.assertFalse(template.supports("story_flow"))
        self.assertEqual(template.canvas.orientation, "landscape")
        self.assertEqual(template.canvas.unit, "mm")
        self.assertEqual(template.layout.root_axis, "vertical")
        self.assertEqual(template.layout.bands[0].id, "content_band")
        self.assertEqual(len(template.content_regions), 3)
        self.assertEqual(template.region("left_column").track_weight, 28.0)
        self.assertEqual(
            template.region_for_layout_position("column_2").id,
            "center_column",
        )
        self.assertEqual(
            template.spacing.section_gap_levels.for_level("medium"),
            12.0,
        )
        self.assertEqual(
            template.component_constraints.visual.size_level_fractions.for_level(
                "hero"
            ),
            0.6,
        )
        self.assertEqual(
            template.layout.topology.kind,
            "asymmetric_columns",
        )
        self.assertEqual(
            template.region("center_column").constraints.allowed_span,
            frozenset({1, 2}),
        )
        self.assertEqual(
            template.component_constraints.text.min_body_font_size_pt,
            24,
        )
        self.assertEqual(
            template.component_constraints.visual.min_caption_font_size_pt,
            18,
        )
        self.assertEqual(template.source_path, EXAMPLE_TEMPLATE_PATH.resolve())

        with self.assertRaises(FrozenInstanceError):
            template.canvas.width = 1000

    def test_schema_rejects_geometry_content_and_rendering_fields(self) -> None:
        probes = (
            ("x", 10),
            ("y", 20),
            ("bbox", [0, 0, 10, 10]),
            ("svg", "<svg/>"),
            ("source_id", "fig-0001"),
            ("scientific_section", "method"),
            ("final_text", "Do not put content in templates."),
        )
        for field, value in probes:
            with self.subTest(field=field):
                invalid = copy.deepcopy(self.template_data)
                invalid["regions"][0][field] = value
                issues = validate_template_data(invalid)
                self.assertTrue(issues)
                self.assertTrue(
                    any(issue.code == "JSON_SCHEMA" for issue in issues)
                )

    def test_cross_field_validation_reports_inconsistent_template(self) -> None:
        invalid = copy.deepcopy(self.template_data)
        invalid["canvas"]["orientation"] = "portrait"
        invalid["regions"][1]["id"] = "left_column"
        invalid["regions"][1]["accepts_positions"] = ["column_1"]
        invalid["layout"]["bands"].append(
            copy.deepcopy(invalid["layout"]["bands"][0])
        )
        invalid["spacing"]["page_margin"]["left"] = 700
        invalid["spacing"]["page_margin"]["right"] = 700
        fractions = invalid["component_constraints"]["visual"][
            "size_level_fractions"
        ]
        fractions["medium"] = fractions["hero"]

        codes = {issue.code for issue in validate_template_data(invalid)}
        self.assertIn("CANVAS_ORIENTATION_MISMATCH", codes)
        self.assertIn("DUPLICATE_REGION_ID", codes)
        self.assertIn("DUPLICATE_LAYOUT_POSITION", codes)
        self.assertIn("DUPLICATE_BAND_ID", codes)
        self.assertIn("REGION_ASSIGNED_MULTIPLE_BANDS", codes)
        self.assertIn("PAGE_MARGIN_EXCEEDS_CANVAS", codes)
        self.assertIn("VISUAL_SIZE_LEVEL_ORDER", codes)

        invalid = copy.deepcopy(self.template_data)
        invalid["component_constraints"]["visual"][
            "preferred_visual_aspect_ratio"
        ] = {"min": 2.0, "max": 1.0}
        invalid["component_constraints"]["text"][
            "max_text_measure_width"
        ] = 2000
        codes = {issue.code for issue in validate_template_data(invalid)}
        self.assertIn("VISUAL_ASPECT_RATIO_RANGE", codes)
        self.assertIn("TEXT_MEASURE_WIDTH_EXCEEDS_CANVAS", codes)

        invalid_fonts = copy.deepcopy(self.template_data)
        invalid_fonts["component_constraints"]["text"][
            "min_body_font_size_pt"
        ] = 18
        invalid_fonts["component_constraints"]["visual"][
            "min_caption_font_size_pt"
        ] = 14
        codes = {
            issue.code for issue in validate_template_data(invalid_fonts)
        }
        self.assertIn("JSON_SCHEMA", codes)

    def test_validation_requires_exact_positions_for_layout_type(self) -> None:
        invalid = copy.deepcopy(self.template_data)
        invalid["regions"][2]["accepts_positions"] = ["flow_end"]

        issues = validate_template_data(invalid)
        codes = {issue.code for issue in issues}
        self.assertIn("LAYOUT_POSITION_COVERAGE", codes)
        self.assertIn("UNEXPECTED_LAYOUT_POSITION", codes)

    def test_review_rejects_unrouted_spans_and_connector_mismatch(
        self,
    ) -> None:
        invalid = copy.deepcopy(self.template_data)
        invalid["layout"]["topology"]["span_groups"] = []
        codes = {issue.code for issue in validate_template_data(invalid)}
        self.assertIn("UNROUTED_REGION_SPAN", codes)

        invalid = copy.deepcopy(self.template_data)
        invalid["layout"]["topology"]["connector_policy"] = "required"
        codes = {issue.code for issue in validate_template_data(invalid)}
        self.assertIn("CONNECTOR_POLICY_MISMATCH", codes)

    def test_loader_rejects_invalid_json_and_non_object_root(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            malformed_path = root / "malformed.json"
            malformed_path.write_text("{", encoding="utf-8")
            with self.assertRaises(TemplateLoadError):
                load_template(malformed_path)

            array_path = root / "array.json"
            self._write_template(array_path, [])
            with self.assertRaises(TemplateValidationError) as context:
                load_template(array_path)
            self.assertEqual(context.exception.issues[0].path, "$")

    def test_load_template_for_layout_uses_nested_convention(self) -> None:
        for layout_type in ("three_column", "central_method", "story_flow"):
            with self.subTest(layout_type=layout_type):
                template = load_template_for_layout(layout_type)
                self.assertEqual(template.template_id, layout_type)
                self.assertEqual(
                    template.compatibility.layout_type,
                    layout_type,
                )

    def test_production_template_topologies_are_explicitly_distinct(
        self,
    ) -> None:
        reviews = {
            layout_type: review_template(
                PROJECT_ROOT
                / "module4"
                / "templates"
                / layout_type
                / "template.json"
            )
            for layout_type in (
                "three_column",
                "central_method",
                "story_flow",
            )
        }

        self.assertEqual(
            reviews["three_column"]["topology"]["kind"],
            "asymmetric_columns",
        )
        column_band = next(
            band
            for band in reviews["three_column"]["topology"]["bands"]
            if band["id"] == "column_field"
        )
        self.assertEqual(
            [region["relative_ratio"] for region in column_band["regions"]],
            [0.28, 0.44, 0.28],
        )
        self.assertEqual(
            {
                group["allowed_span"]
                for group in reviews["three_column"]["topology"][
                    "span_groups"
                ]
            },
            {2},
        )

        self.assertEqual(
            reviews["central_method"]["topology"]["kind"],
            "focal_center",
        )
        focal_stage = next(
            band
            for band in reviews["central_method"]["topology"]["bands"]
            if band["id"] == "focal_stage"
        )
        self.assertEqual(
            [region["id"] for region in focal_stage["regions"]],
            ["left_support", "hero_center", "right_support"],
        )
        self.assertIn(
            "bottom_evidence",
            {
                region["id"]
                for band in reviews["central_method"]["topology"]["bands"]
                for region in band["regions"]
            },
        )

        self.assertEqual(
            reviews["story_flow"]["topology"]["kind"],
            "horizontal_story_path",
        )
        self.assertEqual(
            reviews["story_flow"]["topology"]["connector_policy"],
            "required",
        )
        self.assertEqual(
            reviews["story_flow"]["topology"]["connector_regions"],
            ["story_start", "story_middle", "story_end"],
        )
        self.assertEqual(
            set(reviews["story_flow"]["capabilities"][
                "supported_node_kinds"
            ]),
            {"standard", "visual", "evidence"},
        )

        self.assertEqual(
            {
                review["topology"]["kind"]
                for review in reviews.values()
            },
            {
                "asymmetric_columns",
                "focal_center",
                "horizontal_story_path",
            },
        )

    def test_layout_selection_rejects_ambiguous_templates(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            first = copy.deepcopy(self.template_data)
            second = copy.deepcopy(self.template_data)
            first["template_id"] = "first_template"
            second["template_id"] = "second_template"
            first["metadata"]["display_name"] = "First Template"
            second["metadata"]["display_name"] = "Second Template"
            self._write_template(root / "first" / "template.json", first)
            self._write_template(root / "second" / "template.json", second)

            with self.assertRaises(TemplateSelectionError) as context:
                load_template_for_layout(
                    "three_column",
                    templates_dir=root,
                )
            self.assertIn("first_template", str(context.exception))
            self.assertIn("second_template", str(context.exception))


if __name__ == "__main__":
    unittest.main()
