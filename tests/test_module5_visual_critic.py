from __future__ import annotations

import copy
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

from PIL import Image


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module3.common import file_sha256, load_json_object, write_json_atomic  # noqa: E402
from module5.common import (  # noqa: E402
    CATEGORIES,
    DEFAULT_REPORT_SCHEMA,
    DEFAULT_SCHEMA,
    BundlePaths,
    Module5Error,
    critic_response_schema,
    load_action_catalog,
    load_bundle,
    validate_critic_response,
    validation_errors,
)
from module5.visual_critic import (  # noqa: E402
    main as workflow_main,
    prepare_visual_critic,
    save_visual_critic,
)
from module5.validate_visual_critique import main as validator_main  # noqa: E402


GENERATED_AT = "2026-07-29T00:00:00Z"
SOURCE = PROJECT_ROOT / "evaluation" / "full-pipeline" / "react" / "output"
FILENAMES = (
    "preview.png",
    "poster_spec.json",
    "poster_content.json",
    "layout.json",
    "text_layout.json",
    "render_manifest.json",
    "render_report.json",
)


def empty_references() -> dict[str, list[object]]:
    return {
        "section_ids": [],
        "component_refs": [],
        "visual_ids": [],
        "text_block_ids": [],
        "manifest_element_ids": [],
    }


def valid_response(document_id: str, *, with_issue: bool = True) -> dict:
    scores = [
        {
            "category": category,
            "score": (
                4
                if with_issue and category == "professional_appearance"
                else 5
            ),
            "confidence": "high",
            "rationale": "The visible presentation supports this assessment.",
            "references": empty_references(),
        }
        for category in CATEGORIES
    ]
    issues = []
    if with_issue:
        issues.append(
            {
                "issue_id": "vc-issue-0001",
                "category": "professional_appearance",
                "issue_type": "PROFESSIONAL_SPACING_INCONSISTENT",
                "severity": "low",
                "confidence": "high",
                "impact_scope": "section",
                "observation": {
                    "evidence_type": "visible_spacing",
                    "statement": "Visible spacing differs within the cited section.",
                },
                "diagnosis": {
                    "viewer_impact": "polish",
                    "statement": "The local rhythm appears less consistent.",
                },
                "recommendation": {
                    "recommended_action": "change_section_gap_level",
                    "route_to": "module3.spec",
                    "expected_visual_effect": "more_consistent_finish",
                },
                "references": {
                    "section_ids": ["poster-sec-001"],
                    "component_refs": [
                        {
                            "component_kind": "section",
                            "component_id": "poster-sec-001",
                        }
                    ],
                    "visual_ids": [],
                    "text_block_ids": [],
                    "manifest_element_ids": [],
                },
            }
        )
    return {
        "schema_version": "1.0.0",
        "document_id": document_id,
        "overall_summary": (
            "The poster is visually usable with a localized observation."
            if with_issue
            else "No reportable visual issue is identified."
        ),
        "dimension_scores": scores,
        "strengths": [],
        "issues": issues,
    }


class Module5VisualCriticTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.inputs = self.root / "inputs"
        self.inputs.mkdir()
        for filename in FILENAMES:
            shutil.copy2(SOURCE / filename, self.inputs / filename)
        self.workspace = self.root / "workspace"
        self.bundle_paths = BundlePaths.create(
            preview=self.inputs / "preview.png",
            poster_spec=self.inputs / "poster_spec.json",
            poster_content=self.inputs / "poster_content.json",
            layout=self.inputs / "layout.json",
            text_layout=self.inputs / "text_layout.json",
            render_manifest=self.inputs / "render_manifest.json",
            render_report=self.inputs / "render_report.json",
        )
        self.bundle = load_bundle(self.bundle_paths)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def response_problems(self, response: dict) -> list[dict[str, str]]:
        return validate_critic_response(response, self.bundle)

    def assert_problem(self, response: dict, code: str) -> None:
        codes = {problem["code"] for problem in self.response_problems(response)}
        self.assertIn(code, codes, codes)

    def cli_bundle_args(self) -> list[str]:
        return [
            "--preview",
            str(self.inputs / "preview.png"),
            "--poster-spec",
            str(self.inputs / "poster_spec.json"),
            "--poster-content",
            str(self.inputs / "poster_content.json"),
            "--layout",
            str(self.inputs / "layout.json"),
            "--text-layout",
            str(self.inputs / "text_layout.json"),
            "--render-manifest",
            str(self.inputs / "render_manifest.json"),
            "--render-report",
            str(self.inputs / "render_report.json"),
        ]

    def test_legal_critic_response_prepare_save_and_validation_report(self) -> None:
        paths = prepare_visual_critic(self.bundle_paths, self.workspace)
        response_path = self.root / "response.json"
        write_json_atomic(response_path, valid_response(self.bundle.document_id))

        output_path, report_path = save_visual_critic(
            self.bundle_paths,
            self.workspace,
            response_path,
            skill_version="1.0.0",
            generated_at=GENERATED_AT,
        )

        critique = load_json_object(output_path)
        report = load_json_object(report_path)
        self.assertEqual(critique["artifact_type"], "paper2poster.visual_critique")
        self.assertEqual(critique["source"]["preview"]["width_px"], 4494)
        self.assertEqual(
            critique["issues"][0]["action_capability"],
            "upstream_regeneration_required",
        )
        self.assertTrue(report["valid"])
        self.assertEqual(report["status"], "passed")
        self.assertTrue(paths["prompt"].is_file())

    def test_prepare_save_and_independent_validator_cli(self) -> None:
        response_path = self.root / "cli-response.json"
        write_json_atomic(response_path, valid_response(self.bundle.document_id))
        stream = io.StringIO()
        with redirect_stdout(stream):
            self.assertEqual(
                workflow_main(
                    [
                        "prepare",
                        *self.cli_bundle_args(),
                        "--workspace",
                        str(self.workspace),
                    ]
                ),
                0,
            )
            self.assertEqual(
                workflow_main(
                    [
                        "save",
                        *self.cli_bundle_args(),
                        "--workspace",
                        str(self.workspace),
                        "--response",
                        str(response_path),
                    ]
                ),
                0,
            )
        critique = self.workspace / "output" / "visual_critique.json"
        independent_report = self.root / "independent-report.json"
        with redirect_stdout(stream):
            self.assertEqual(
                validator_main(
                    [
                        "--critique",
                        str(critique),
                        *self.cli_bundle_args(),
                        "--output",
                        str(independent_report),
                    ]
                ),
                0,
            )
        self.assertTrue(load_json_object(independent_report)["valid"])

    def test_missing_field_is_rejected(self) -> None:
        response = valid_response(self.bundle.document_id)
        del response["overall_summary"]
        self.assert_problem(response, "CRITIC_RESPONSE_SCHEMA_INVALID")

    def test_illegal_severity_is_rejected(self) -> None:
        response = valid_response(self.bundle.document_id)
        response["issues"][0]["severity"] = "urgent"
        self.assert_problem(response, "CRITIC_RESPONSE_SCHEMA_INVALID")

    def test_illegal_category_is_rejected(self) -> None:
        response = valid_response(self.bundle.document_id)
        response["issues"][0]["category"] = "beauty"
        self.assert_problem(response, "CRITIC_RESPONSE_SCHEMA_INVALID")

    def test_unknown_section_is_rejected(self) -> None:
        response = valid_response(self.bundle.document_id)
        response["issues"][0]["references"]["section_ids"] = ["poster-sec-999"]
        response["issues"][0]["references"]["component_refs"][0][
            "component_id"
        ] = "poster-sec-999"
        self.assert_problem(response, "UNKNOWN_SECTION_REFERENCE")

    def test_unknown_component_is_rejected(self) -> None:
        response = valid_response(self.bundle.document_id)
        response["issues"][0]["references"]["component_refs"][0][
            "component_id"
        ] = "poster-sec-999"
        self.assert_problem(response, "UNKNOWN_COMPONENT_REFERENCE")

    def test_illegal_route_is_rejected(self) -> None:
        response = valid_response(self.bundle.document_id)
        response["issues"][0]["recommendation"]["route_to"] = "module2.semantic"
        self.assert_problem(response, "CRITIC_RESPONSE_SCHEMA_INVALID")

    def test_route_action_mismatch_is_rejected(self) -> None:
        response = valid_response(self.bundle.document_id)
        response["issues"][0]["recommendation"]["route_to"] = "module4.layout"
        self.assert_problem(response, "ROUTE_ACTION_MISMATCH")

    def test_illegal_action_is_rejected(self) -> None:
        response = valid_response(self.bundle.document_id)
        response["issues"][0]["recommendation"][
            "recommended_action"
        ] = "make_it_prettier"
        self.assert_problem(response, "CRITIC_RESPONSE_SCHEMA_INVALID")

    def test_direct_svg_patch_is_rejected(self) -> None:
        response = valid_response(self.bundle.document_id)
        response["issues"][0]["observation"]["statement"] = (
            "<svg><rect width='20'/></svg>"
        )
        self.assert_problem(response, "DIRECT_MARKUP_PATCH_FORBIDDEN")

    def test_coordinate_patch_is_rejected(self) -> None:
        response = valid_response(self.bundle.document_id)
        response["issues"][0]["diagnosis"]["statement"] = "Set x=20 and width=30."
        self.assert_problem(response, "DIRECT_COORDINATE_PATCH_FORBIDDEN")

    def test_fabricated_asset_is_rejected(self) -> None:
        response = valid_response(self.bundle.document_id)
        response["issues"][0]["diagnosis"]["statement"] = (
            "Add a new figure to improve the section."
        )
        self.assert_problem(response, "UNGROUNDED_CONTENT_OR_ASSET_FORBIDDEN")

    def test_ungrounded_number_is_rejected(self) -> None:
        response = valid_response(self.bundle.document_id)
        response["issues"][0]["observation"]["statement"] = (
            "The cited section contains 98765 visible items."
        )
        self.assert_problem(response, "UNGROUNDED_NUMBER")

    def test_unknown_visual_is_rejected(self) -> None:
        response = valid_response(self.bundle.document_id)
        refs = response["issues"][0]["references"]
        refs["visual_ids"] = ["fig-9999"]
        refs["component_refs"].append(
            {"component_kind": "visual", "component_id": "fig-9999"}
        )
        self.assert_problem(response, "UNKNOWN_VISUAL_REFERENCE")

    def test_unknown_text_block_is_rejected(self) -> None:
        response = valid_response(self.bundle.document_id)
        refs = response["issues"][0]["references"]
        refs["text_block_ids"] = ["text-block-9999"]
        refs["component_refs"].append(
            {
                "component_kind": "text_block",
                "component_id": "text-block-9999",
            }
        )
        self.assert_problem(response, "UNKNOWN_TEXT_BLOCK_REFERENCE")

    def test_unknown_manifest_element_is_rejected(self) -> None:
        response = valid_response(self.bundle.document_id)
        response["issues"][0]["references"]["manifest_element_ids"] = [
            "render-fabricated-element"
        ]
        self.assert_problem(response, "UNKNOWN_MANIFEST_ELEMENT_REFERENCE")

    def test_scientific_correctness_judgment_is_rejected(self) -> None:
        response = valid_response(self.bundle.document_id)
        response["issues"][0]["diagnosis"]["statement"] = (
            "The paper conclusion appears scientifically correct."
        )
        self.assert_problem(response, "SCIENTIFIC_JUDGMENT_FORBIDDEN")

    def test_document_id_mismatch_is_rejected(self) -> None:
        response = valid_response("sha256:" + "0" * 64)
        self.assert_problem(response, "DOCUMENT_ID_MISMATCH")

    def test_preview_hash_change_after_prepare_is_rejected(self) -> None:
        prepare_visual_critic(self.bundle_paths, self.workspace)
        response_path = self.root / "response.json"
        write_json_atomic(response_path, valid_response(self.bundle.document_id))
        with Image.open(self.inputs / "preview.png") as image:
            changed = image.copy()
        changed.putpixel((0, 0), (1, 2, 3, 4))
        changed.save(self.inputs / "preview.png", format="PNG")

        with self.assertRaisesRegex(Module5Error, "changed after prepare"):
            save_visual_critic(
                self.bundle_paths,
                self.workspace,
                response_path,
                generated_at=GENERATED_AT,
            )

    def test_invalid_preview_format_is_rejected(self) -> None:
        (self.inputs / "preview.png").write_bytes(b"not-a-png")
        with self.assertRaisesRegex(Module5Error, "PNG signature"):
            load_bundle(self.bundle_paths)

    def test_output_cannot_overwrite_source_artifact(self) -> None:
        prepare_visual_critic(self.bundle_paths, self.workspace)
        response_path = self.root / "response.json"
        write_json_atomic(response_path, valid_response(self.bundle.document_id))
        before = file_sha256(self.inputs / "layout.json")
        with self.assertRaisesRegex(Module5Error, "overwrite source artifact"):
            save_visual_critic(
                self.bundle_paths,
                self.workspace,
                response_path,
                output_path=self.inputs / "layout.json",
                generated_at=GENERATED_AT,
            )
        self.assertEqual(file_sha256(self.inputs / "layout.json"), before)

    def test_duplicate_issue_id_is_rejected(self) -> None:
        response = valid_response(self.bundle.document_id)
        duplicate = copy.deepcopy(response["issues"][0])
        response["issues"].append(duplicate)
        self.assert_problem(response, "ISSUE_ID_INVALID")

    def test_strength_and_issue_on_same_component_conflict(self) -> None:
        response = valid_response(self.bundle.document_id)
        response["strengths"] = [
            {
                "strength_id": "vc-strength-0001",
                "category": "professional_appearance",
                "statement": "The cited section has consistent local polish.",
                "references": copy.deepcopy(response["issues"][0]["references"]),
            }
        ]
        self.assert_problem(response, "STRENGTH_ISSUE_CONFLICT")

    def test_empty_issue_list_is_legal(self) -> None:
        response = valid_response(self.bundle.document_id, with_issue=False)
        self.assertEqual(self.response_problems(response), [])

    def test_schema_version_error_is_rejected(self) -> None:
        response = valid_response(self.bundle.document_id)
        response["schema_version"] = "2.0.0"
        self.assert_problem(response, "CRITIC_RESPONSE_SCHEMA_INVALID")

    def test_incomplete_artifact_bundle_is_rejected(self) -> None:
        missing_paths = BundlePaths.create(
            preview=self.inputs / "preview.png",
            poster_spec=self.inputs / "poster_spec.json",
            poster_content=self.inputs / "poster_content.json",
            layout=self.inputs / "layout.json",
            text_layout=self.inputs / "text_layout.json",
            render_manifest=self.inputs / "render_manifest.json",
            render_report=self.inputs / "missing-render-report.json",
        )
        with self.assertRaisesRegex(Module5Error, "input bundle"):
            load_bundle(missing_paths)

    def test_module1_and_module2_files_are_not_modified(self) -> None:
        roots = (PROJECT_ROOT / "module1", PROJECT_ROOT / "module2")
        before = {
            path: file_sha256(path)
            for root in roots
            for path in root.rglob("*")
            if path.is_file() and "__pycache__" not in path.parts
        }
        paths = prepare_visual_critic(self.bundle_paths, self.workspace)
        response_path = self.root / "response.json"
        write_json_atomic(response_path, valid_response(self.bundle.document_id))
        save_visual_critic(
            self.bundle_paths,
            self.workspace,
            response_path,
            generated_at=GENERATED_AT,
        )
        after = {path: file_sha256(path) for path in before}
        self.assertEqual(before, after)
        self.assertTrue(paths["lock"].is_file())

    def test_schema_action_enum_matches_catalog(self) -> None:
        response_schema = critic_response_schema()
        schema_actions = set(
            response_schema["$defs"]["recommendedAction"]["enum"]
        )
        catalog_actions = {
            action["action"] for action in load_action_catalog()["actions"]
        }
        self.assertEqual(schema_actions, catalog_actions)
        self.assertEqual(validation_errors({}, response_schema)[0]["path"], "$")

    def test_module5_schemas_are_draft_2020_12(self) -> None:
        for path in (DEFAULT_SCHEMA, DEFAULT_REPORT_SCHEMA):
            schema = load_json_object(path)
            self.assertEqual(
                schema["$schema"],
                "https://json-schema.org/draft/2020-12/schema",
            )

    def test_react_resnet_llama_full_render_bundles_regress(self) -> None:
        for case in ("react", "resnet", "llama"):
            with self.subTest(case=case):
                source = (
                    PROJECT_ROOT
                    / "evaluation"
                    / "full-pipeline"
                    / case
                    / "output"
                )
                bundle_paths = BundlePaths.create(
                    preview=source / "preview.png",
                    poster_spec=source / "poster_spec.json",
                    poster_content=source / "poster_content.json",
                    layout=source / "layout.json",
                    text_layout=source / "text_layout.json",
                    render_manifest=source / "render_manifest.json",
                    render_report=source / "render_report.json",
                )
                bundle = load_bundle(bundle_paths)
                workspace = self.root / f"regression-{case}"
                prepare_visual_critic(bundle_paths, workspace)
                response_path = self.root / f"{case}-response.json"
                write_json_atomic(
                    response_path,
                    valid_response(bundle.document_id, with_issue=False),
                )
                output, report = save_visual_critic(
                    bundle_paths,
                    workspace,
                    response_path,
                    generated_at=GENERATED_AT,
                )
                self.assertTrue(load_json_object(report)["valid"])
                self.assertEqual(
                    load_json_object(output)["document_id"],
                    bundle.document_id,
                )


class Module5StaticBoundaryTest(unittest.TestCase):
    def test_module5_python_has_no_external_api_or_network_clients(self) -> None:
        forbidden_imports = {
            "anthropic",
            "boto3",
            "google.generativeai",
            "http.client",
            "httpx",
            "openai",
            "requests",
            "selenium",
            "socket",
            "urllib",
            "webbrowser",
        }
        import_lines: list[str] = []
        for path in (PROJECT_ROOT / "module5").glob("*.py"):
            for line in path.read_text(encoding="utf-8").splitlines():
                stripped = line.strip().lower()
                if stripped.startswith(("import ", "from ")):
                    import_lines.append(stripped)
        for forbidden in forbidden_imports:
            self.assertFalse(
                any(
                    line == f"import {forbidden}"
                    or line.startswith(f"from {forbidden} ")
                    for line in import_lines
                ),
                forbidden,
            )

    def test_module5_has_no_revision_or_svg_mutation_api(self) -> None:
        names = {
            "refinement_loop",
            "revision_router",
            "patch_svg",
            "write_svg",
        }
        source = "\n".join(
            path.read_text(encoding="utf-8").lower()
            for path in (PROJECT_ROOT / "module5").glob("*.py")
        )
        for name in names:
            self.assertNotIn(f"def {name}", source)


if __name__ == "__main__":
    unittest.main()
