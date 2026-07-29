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

from module3.common import file_sha256, validation_errors  # noqa: E402
from module4.layout_engine import (  # noqa: E402
    DEFAULT_LAYOUT_SCHEMA_PATH,
    LayoutFeasibilityError,
    LayoutInputError,
    LayoutOverflowError,
    build_layout,
    compute_layout,
    validate_layout_document,
)
from module4.template_loader import (  # noqa: E402
    load_template,
    load_template_for_layout,
)
from tests.test_module3_content import make_content_response  # noqa: E402
from tests.test_module3_spec import make_spec_response  # noqa: E402


HASH_A = "a" * 64
HASH_B = "b" * 64
HASH_C = "c" * 64
HASH_D = "d" * 64
GENERATED_AT = "2026-01-01T00:00:00Z"


def make_poster_content() -> dict[str, object]:
    response = make_content_response()
    return {
        "artifact_type": "paper2poster.poster_content",
        "schema_version": "3.0.0",
        "document_id": f"sha256:{HASH_A}",
        "source": {
            "semantic_representation_path": "semantic_representation.json",
            "semantic_representation_sha256": HASH_B,
            "semantic_schema_version": "4.0.0",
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
                    "affiliation_ids": ["aff-0001"],
                }
            ],
            "affiliations": [
                {
                    "id": "aff-0001",
                    "name": "Paper2Poster Research Lab",
                }
            ],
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


def make_poster_spec(layout_type: str) -> dict[str, object]:
    response = make_spec_response()
    sections = response["layout"]["sections"]
    if layout_type == "three_column":
        placements = [
            ("column_1", 1),
            ("column_1", 2),
            ("column_2", 1),
            ("column_2", 2),
            ("column_3", 1),
        ]
    elif layout_type == "central_method":
        placements = [
            ("left_support", 1),
            ("left_support", 2),
            ("center_focus", 1),
            ("bottom_evidence", 1),
            ("right_support", 1),
        ]
        for section in sections:
            section["allow_span"] = 1
    elif layout_type == "story_flow":
        placements = [
            ("flow_start", 1),
            ("flow_start", 2),
            ("flow_middle", 1),
            ("flow_middle", 2),
            ("flow_end", 1),
        ]
        for section in sections:
            section["allow_span"] = 1
    else:
        raise ValueError(layout_type)

    response["layout"]["type"] = layout_type
    response["rendering_hints"]["reading_direction"] = "left_to_right"
    for section, (position, order) in zip(sections, placements):
        section["position"] = position
        section["order_in_position"] = order

    positions_used: list[str] = []
    for section in sections:
        position = section["position"]
        if position not in positions_used:
            positions_used.append(position)
    return {
        "artifact_type": "paper2poster.poster_spec",
        "schema_version": "2.0.0",
        "document_id": f"sha256:{HASH_A}",
        "source": {
            "poster_content_path": "poster_content.json",
            "poster_content_sha256": HASH_B,
            "poster_content_schema_version": "3.0.0",
            "poster_narrative_path": "poster_narrative.json",
            "poster_narrative_sha256": HASH_C,
            "poster_narrative_schema_version": "2.0.0",
        },
        "provenance": {
            "method": "agent_reasoning",
            "module": "poster_layout_planning",
            "skill": "paper2poster",
            "skill_version": "1.0.0",
            "generated_at": GENERATED_AT,
        },
        **response,
        "quality": {
            "status": "complete",
            "input_validation": {
                "content_valid": True,
                "narrative_valid": True,
                "input_hashes_checked": True,
            },
            "coverage": {
                "section_count": 5,
                "allocated_section_count": 5,
                "visual_count": 2,
                "allocated_visual_count": 2,
                "positions_used": positions_used,
                "hero_visual_count": 1,
                "multi_visual_section_count": 0,
                "content_order_complete_ratio": 1,
                "allocated_section_ratio": 1,
                "allocated_visual_ratio": 1,
            },
            "warnings": [],
        },
    }


def make_poster_assets() -> dict[str, object]:
    return {
        "artifact_type": "paper2poster.poster_assets",
        "schema_version": "1.0.0",
        "document_id": f"sha256:{HASH_A}",
        "source": {
            "poster_spec_path": "poster_spec.json",
            "poster_spec_sha256": HASH_D,
            "poster_spec_schema_version": "2.0.0",
            "semantic_representation_path": "semantic_representation.json",
            "semantic_representation_sha256": HASH_B,
            "semantic_schema_version": "4.0.0",
        },
        "provenance": {
            "method": "deterministic_metadata_copy",
            "module": "poster_asset_handoff",
            "skill": "paper2poster",
            "skill_version": "1.0.0",
            "generated_at": GENERATED_AT,
        },
        "assets": [
            {
                "source_id": "fig-0001",
                "asset_type": "figure",
                "path": "figures/method.png",
                "media_type": "image/png",
                "sha256": "e" * 64,
                "width_px": 1600,
                "height_px": 1000,
                "aspect_ratio": 1.6,
            },
            {
                "source_id": "tbl-0001",
                "asset_type": "table",
                "path": "tables/results.png",
                "media_type": "image/png",
                "sha256": "f" * 64,
                "width_px": 1200,
                "height_px": 480,
                "aspect_ratio": 2.5,
            },
        ],
        "quality": {
            "status": "complete",
            "input_validation": {
                "poster_spec_valid": True,
                "semantic_valid": True,
                "source_hashes_checked": True,
                "asset_files_checked": True,
            },
            "coverage": {
                "selected_visual_count": 2,
                "registered_asset_count": 2,
                "registered_visual_ratio": 1,
            },
            "warnings": [],
        },
    }


def _real_inputs(
    case: str,
) -> tuple[dict[str, object], dict[str, object], dict[str, object]]:
    output = PROJECT_ROOT / "evaluation" / "full-pipeline" / case / "output"
    return tuple(
        json.loads((output / filename).read_text(encoding="utf-8"))
        for filename in (
            "poster_spec.json",
            "poster_content.json",
            "poster_assets.json",
        )
    )


def _adapt_real_spec(
    case: str,
    layout_type: str,
    spec: dict[str, object],
) -> dict[str, object]:
    """Map immutable real-paper sections onto another abstract template."""
    placements = {
        ("react", "three_column"): [
            "column_1",
            "column_1",
            "column_2",
            "column_3",
        ],
        ("react", "central_method"): [
            "center_focus",
            "left_support",
            "right_support",
            "bottom_evidence",
        ],
        ("react", "story_flow"): [
            "flow_start",
            "flow_start",
            "flow_middle",
            "flow_end",
        ],
        ("resnet", "three_column"): [
            "column_1",
            "column_2",
            "column_3",
            "column_2",
        ],
        ("resnet", "central_method"): [
            "center_focus",
            "left_support",
            "right_support",
            "bottom_evidence",
        ],
        ("resnet", "story_flow"): [
            "flow_start",
            "flow_middle",
            "flow_start",
            "flow_end",
        ],
        ("llama", "three_column"): [
            "column_1",
            "column_1",
            "column_2",
            "column_2",
            "column_3",
        ],
        ("llama", "central_method"): [
            "center_focus",
            "left_support",
            "left_support",
            "right_support",
            "right_support",
        ],
        ("llama", "story_flow"): [
            "flow_middle",
            "flow_start",
            "flow_start",
            "flow_end",
            "flow_end",
        ],
    }
    adapted = copy.deepcopy(spec)
    adapted["layout"]["type"] = layout_type
    counts: dict[str, int] = {}
    for section, position in zip(
        adapted["layout"]["sections"],
        placements[(case, layout_type)],
    ):
        counts[position] = counts.get(position, 0) + 1
        section["position"] = position
        section["order_in_position"] = counts[position]
        section["allow_span"] = (
            2
            if layout_type == "three_column"
            and section["allow_span"] == 2
            else 1
        )
    adapted["quality"]["coverage"]["positions_used"] = list(counts)
    return adapted


class Module4LayoutEngineTest(unittest.TestCase):
    def setUp(self) -> None:
        self.layout_schema = json.loads(
            DEFAULT_LAYOUT_SCHEMA_PATH.read_text(encoding="utf-8")
        )
        self.content = make_poster_content()
        self.assets = make_poster_assets()

    def _compute(self, layout_type: str) -> dict[str, object]:
        return compute_layout(
            make_poster_spec(layout_type),
            self.content,
            self.assets,
            load_template_for_layout(layout_type),
            generated_at=GENERATED_AT,
        )

    def test_layout_schema_is_valid_draft_2020_12(self) -> None:
        Draft202012Validator.check_schema(self.layout_schema)
        example = json.loads(
            (
                PROJECT_ROOT
                / "module4"
                / "examples"
                / "layout.example.json"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(validation_errors(example, self.layout_schema), [])
        self.assertEqual(validate_layout_document(example), ())

    def test_layout_schema_rejects_content_and_rendering_payloads(self) -> None:
        layout = self._compute("three_column")
        for field, value in (
            ("final_text", "Layout must not copy poster content."),
            ("svg", "<svg/>"),
            ("css", "body {}"),
        ):
            with self.subTest(field=field):
                invalid = copy.deepcopy(layout)
                invalid["sections"][0][field] = value
                self.assertTrue(validation_errors(invalid, self.layout_schema))

    def test_three_column_resolves_real_two_column_span(self) -> None:
        layout = self._compute("three_column")
        hero_section = next(
            section
            for section in layout["sections"]
            if section["id"] == "poster-sec-003"
        )
        regions = {region["id"]: region for region in layout["regions"]}

        self.assertEqual(validation_errors(layout, self.layout_schema), [])
        self.assertEqual(hero_section["resolved_span"], 2)
        self.assertEqual(
            hero_section["region_ids"],
            ["center_column", "right_column"],
        )
        self.assertGreater(
            hero_section["width"],
            regions["center_column"]["width"],
        )
        self.assertEqual(len(layout["visual_elements"]), 2)
        self.assertEqual(len(layout["text_regions"]), 7)
        self.assertEqual(
            validate_layout_document(
                layout,
                poster_spec=make_poster_spec("three_column"),
                poster_content=self.content,
                poster_assets=self.assets,
                template=load_template_for_layout("three_column"),
            ),
            (),
        )

    def test_central_method_has_true_aspect_aware_hero(self) -> None:
        layout = self._compute("central_method")
        regions = {region["id"]: region for region in layout["regions"]}
        hero = next(
            visual
            for visual in layout["visual_elements"]
            if visual["source_id"] == "fig-0001"
        )

        self.assertLess(regions["left_support"]["x"], regions["hero_center"]["x"])
        self.assertLess(regions["hero_center"]["x"], regions["right_support"]["x"])
        self.assertGreater(
            regions["hero_center"]["height"],
            regions["bottom_evidence"]["height"],
        )
        self.assertEqual(hero["region_id"], "hero_center")
        self.assertEqual(hero["asset_ref"], "figures/method.png")
        self.assertEqual(hero["fit_mode"], "contain")
        self.assertAlmostEqual(hero["source_aspect_ratio"], 1.6)
        self.assertGreater(hero["height"], 100)
        self.assertLess(hero["viewport_aspect_ratio"], 2.1)
        self.assertGreaterEqual(hero["effective_coverage_ratio"], 0.42)
        self.assertGreaterEqual(hero["focal_visual_area_ratio"], 0.22)

    def test_story_flow_uses_content_capped_story_nodes(self) -> None:
        layout = self._compute("story_flow")
        regions = {region["id"]: region for region in layout["regions"]}
        sections = layout["sections"]

        self.assertEqual(
            {section["region_id"] for section in sections},
            {"story_start", "story_middle", "story_end"},
        )
        self.assertEqual(
            [section["reading_order_index"] for section in sections],
            [1, 2, 3, 4, 5],
        )
        self.assertLess(regions["story_start"]["x"], regions["story_middle"]["x"])
        self.assertLess(regions["story_middle"]["x"], regions["story_end"]["x"])
        sparse = next(
            section
            for section in sections
            if section["id"] == "poster-sec-005"
        )
        self.assertLess(sparse["height"], regions["story_end"]["height"] / 2)
        self.assertIn(
            "estimated_occupancy_ratio",
            sparse,
        )
        self.assertEqual(validate_layout_document(layout), ())

    def test_visual_contains_asset_and_fit_geometry_contract(self) -> None:
        layout = self._compute("central_method")
        for visual in layout["visual_elements"]:
            viewport = visual["viewport_bbox"]
            fitted = visual["fitted_bbox"]
            self.assertEqual(
                {key: visual[key] for key in ("x", "y", "width", "height")},
                viewport,
            )
            self.assertGreaterEqual(fitted["x"], viewport["x"])
            self.assertGreaterEqual(fitted["y"], viewport["y"])
            self.assertLessEqual(
                fitted["x"] + fitted["width"],
                viewport["x"] + viewport["width"] + 1e-6,
            )
            self.assertLessEqual(
                fitted["y"] + fitted["height"],
                viewport["y"] + viewport["height"] + 1e-6,
            )
            self.assertGreaterEqual(
                visual["effective_coverage_ratio"],
                0.42,
            )

    def test_asset_aspect_ratio_tampering_is_rejected(self) -> None:
        assets = copy.deepcopy(self.assets)
        assets["assets"][0]["aspect_ratio"] = 9.0
        with self.assertRaises(LayoutInputError) as context:
            compute_layout(
                make_poster_spec("central_method"),
                self.content,
                assets,
                load_template_for_layout("central_method"),
            )
        self.assertIn(
            "ASSET_ASPECT_RATIO_MISMATCH",
            {issue.code for issue in context.exception.issues},
        )

    def test_extreme_source_aspect_adjusts_viewport_before_letterboxing(self) -> None:
        spec, content, assets = _real_inputs("react")
        layout = compute_layout(
            spec,
            content,
            assets,
            load_template_for_layout("story_flow"),
        )
        wide_table = next(
            visual
            for visual in layout["visual_elements"]
            if visual["source_id"] == "tbl-0002"
        )
        self.assertAlmostEqual(
            wide_table["source_aspect_ratio"],
            6.478528,
            places=5,
        )
        self.assertAlmostEqual(
            wide_table["viewport_aspect_ratio"],
            2.591411,
            places=5,
        )
        self.assertAlmostEqual(
            wide_table["effective_coverage_ratio"],
            0.4,
            places=5,
        )
        self.assertGreater(wide_table["height"], 40)

    def test_hero_feasibility_fails_instead_of_emitting_blank_viewport(self) -> None:
        spec = make_poster_spec("central_method")
        hero_section = spec["layout"]["sections"][2]
        hero_section["target_visual_share"] = "supporting"
        source = (
            PROJECT_ROOT
            / "module4"
            / "templates"
            / "central_method"
            / "template.json"
        )
        template_data = json.loads(source.read_text(encoding="utf-8"))
        template_data["component_constraints"]["visual"][
            "min_focal_visual_area_ratio"
        ] = 0.23
        with tempfile.TemporaryDirectory() as temporary_directory:
            template_path = Path(temporary_directory) / "template.json"
            template_path.write_text(
                json.dumps(template_data, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            template = load_template(template_path)
            with self.assertRaises(LayoutFeasibilityError) as context:
                compute_layout(
                    spec,
                    self.content,
                    self.assets,
                    template,
                )
        self.assertIn(
            "HERO_FOCAL_AREA_FEASIBILITY",
            {issue.code for issue in context.exception.issues},
        )

    def test_low_occupancy_is_warning_and_section_is_not_stretched(self) -> None:
        layout = self._compute("story_flow")
        warnings = layout["quality"]["warnings"]
        self.assertIn(
            "LOW_SECTION_OCCUPANCY",
            {warning["code"] for warning in warnings},
        )
        low_ids = {
            warning["section_id"]
            for warning in warnings
            if warning["code"] == "LOW_SECTION_OCCUPANCY"
        }
        self.assertTrue(low_ids)
        for section in layout["sections"]:
            if section["id"] in low_ids:
                self.assertLess(section["estimated_occupancy_ratio"], 0.30)

    def test_real_react_resnet_llama_layout_regressions(self) -> None:
        expected = {
            "react": "story_flow",
            "resnet": "central_method",
            "llama": "three_column",
        }
        seen_compositions: set[str] = set()
        for case, layout_type in expected.items():
            with self.subTest(case=case):
                spec, content, assets = _real_inputs(case)
                layout = compute_layout(
                    spec,
                    content,
                    assets,
                    load_template_for_layout(layout_type),
                    generated_at=GENERATED_AT,
                )
                seen_compositions.update(
                    section["composition"] for section in layout["sections"]
                )
                self.assertEqual(layout["layout_type"], layout_type)
                self.assertEqual(validation_errors(layout, self.layout_schema), [])
                self.assertEqual(validate_layout_document(layout), ())
                minimum_coverage = (
                    load_template_for_layout(layout_type)
                    .component_constraints.visual.min_effective_image_coverage
                )
                self.assertTrue(
                    all(
                        visual["effective_coverage_ratio"] + 1e-6
                        >= minimum_coverage
                        for visual in layout["visual_elements"]
                    )
                )
        self.assertEqual(
            seen_compositions,
            {
                "text_only",
                "visual_lead",
                "text_visual_split",
                "comparison_pair",
                "result_grid",
                "highlight_with_evidence",
            },
        )

    def test_three_templates_by_three_real_papers_layout_matrix(self) -> None:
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
                    self.assertEqual(layout["layout_type"], layout_type)
                    self.assertEqual(
                        len(layout["sections"]),
                        len(content["sections"]),
                    )
                    self.assertEqual(
                        [item["source_id"] for item in layout["visual_elements"]],
                        [item["source_id"] for item in assets["assets"]],
                    )
                    self.assertEqual(validate_layout_document(layout), ())

    def test_template_mismatch_fails_before_geometry(self) -> None:
        with self.assertRaises(LayoutInputError) as context:
            compute_layout(
                make_poster_spec("story_flow"),
                self.content,
                self.assets,
                load_template_for_layout("three_column"),
                generated_at=GENERATED_AT,
            )
        self.assertIn(
            "TEMPLATE_LAYOUT_MISMATCH",
            {issue.code for issue in context.exception.issues},
        )

    def test_template_rejects_unsupported_composition_and_span(self) -> None:
        span_spec = make_poster_spec("central_method")
        span_spec["layout"]["sections"][2]["allow_span"] = 2
        with self.assertRaises(LayoutInputError) as context:
            compute_layout(
                span_spec,
                self.content,
                self.assets,
                load_template_for_layout("central_method"),
            )
        self.assertIn(
            "UNSUPPORTED_SPAN",
            {issue.code for issue in context.exception.issues},
        )

        composition_spec = make_poster_spec("story_flow")
        composition_spec["layout"]["sections"][0]["composition"] = "result_grid"
        with self.assertRaises(LayoutInputError) as context:
            compute_layout(
                composition_spec,
                self.content,
                self.assets,
                load_template_for_layout("story_flow"),
            )
        self.assertIn(
            "UNSUPPORTED_COMPOSITION",
            {issue.code for issue in context.exception.issues},
        )

    def test_overflow_detection_reports_insufficient_region_space(self) -> None:
        source = (
            PROJECT_ROOT
            / "module4"
            / "templates"
            / "story_flow"
            / "template.json"
        )
        data = json.loads(source.read_text(encoding="utf-8"))
        data["regions"][1]["constraints"]["min_section_extent"] = 400
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "template.json"
            path.write_text(
                json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            template = load_template(path)
            with self.assertRaises(LayoutOverflowError):
                compute_layout(
                    make_poster_spec("story_flow"),
                    self.content,
                    self.assets,
                    template,
                    generated_at=GENERATED_AT,
                )

    def test_constraint_checker_detects_bounds_overlap_and_mapping(self) -> None:
        spec = make_poster_spec("central_method")
        template = load_template_for_layout("central_method")
        layout = compute_layout(
            spec,
            self.content,
            self.assets,
            template,
            generated_at=GENERATED_AT,
        )
        out_of_bounds = copy.deepcopy(layout)
        out_of_bounds["sections"][0]["x"] = layout["canvas"]["width"] + 1
        self.assertIn(
            "SECTION_OUT_OF_BOUNDS",
            {issue.code for issue in validate_layout_document(out_of_bounds)},
        )

        overlapping = copy.deepcopy(layout)
        for field in ("x", "y", "width", "height"):
            overlapping["sections"][1][field] = overlapping["sections"][0][field]
        self.assertIn(
            "ELEMENT_OVERLAP",
            {issue.code for issue in validate_layout_document(overlapping)},
        )

        template_violation = copy.deepcopy(layout)
        template_violation["regions"][1]["x"] += 1
        self.assertIn(
            "TEMPLATE_GEOMETRY",
            {
                issue.code
                for issue in validate_layout_document(
                    template_violation,
                    poster_spec=spec,
                    poster_content=self.content,
                    poster_assets=self.assets,
                    template=template,
                )
            },
        )

        typography_violation = copy.deepcopy(layout)
        typography_violation["typography_constraints"]["font_roles"][
            "body"
        ]["minimum_size_pt"] = 18
        self.assertTrue(
            validation_errors(typography_violation, self.layout_schema)
        )
        self.assertIn(
            "LAYOUT_SCHEMA",
            {
                issue.code
                for issue in validate_layout_document(typography_violation)
            },
        )

    def test_build_writes_layout_without_mutating_any_input(self) -> None:
        content = make_poster_content()
        spec = make_poster_spec("three_column")
        assets = make_poster_assets()
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            content_path = root / "poster_content.json"
            spec_path = root / "poster_spec.json"
            assets_path = root / "poster_assets.json"
            content_path.write_text(
                json.dumps(content, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            spec["source"]["poster_content_sha256"] = file_sha256(content_path)
            spec_path.write_text(
                json.dumps(spec, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            assets["source"]["poster_spec_sha256"] = file_sha256(spec_path)
            assets_path.write_text(
                json.dumps(assets, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            originals = {
                path: path.read_bytes()
                for path in (spec_path, content_path, assets_path)
            }
            template_path = (
                PROJECT_ROOT
                / "module4"
                / "templates"
                / "three_column"
                / "template.json"
            )
            layout, report = build_layout(
                spec_path,
                content_path,
                assets_path,
                template_path,
            )

            self.assertTrue((root / "layout.json").is_file())
            self.assertTrue((root / "layout_validation_report.json").is_file())
            self.assertTrue(report["valid"])
            self.assertEqual(layout["schema_version"], "2.1.0")
            for path, original in originals.items():
                self.assertEqual(path.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
