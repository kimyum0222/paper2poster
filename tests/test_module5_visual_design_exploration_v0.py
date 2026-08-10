from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
import unittest

from jsonschema import Draft202012Validator, ValidationError
from PIL import Image


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module3.common import load_json_object, write_json_atomic  # noqa: E402
from module5.experimental.visual_design_exploration_v0.build_mockup_request import build_request  # noqa: E402
from module5.experimental.visual_design_exploration_v0.build_visual_revision_plan import build_revision_plan  # noqa: E402
from module5.experimental.visual_design_exploration_v0.common import (  # noqa: E402
    CRITIQUE_DIMENSIONS,
    VisualDesignV0Error,
    component_catalog,
    file_sha256,
    numeric_tokens,
    schema_path,
    validate_schema,
    verify_bundle_manifest,
)
from module5.experimental.visual_design_exploration_v0.prepare_visual_design_bundle import prepare  # noqa: E402
from module5.experimental.visual_design_exploration_v0.validate_mockup_selection import validate_selection  # noqa: E402
from module5.experimental.visual_design_exploration_v0.validate_visual_critique import validate_critique  # noqa: E402


OUTPUT = PROJECT_ROOT / "evaluation/svg-flow-visual-design-v0/react"
PHASE2 = PROJECT_ROOT / "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase2"
PHASE4A = PROJECT_ROOT / "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase4a"
PHASE4B = PROJECT_ROOT / "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase4b"
SCHEMAS = (
    "visual-critique.schema.json", "visual-design-brief.schema.json",
    "protected-regions.schema.json", "mockup-request.schema.json",
    "mockup-selection.schema.json", "visual-revision-plan.schema.json",
    "visual-style-request.schema.json", "image-provider-result.schema.json",
    "visual-style-validation-report.schema.json",
    "visual-style-content-overlay-manifest.schema.json",
    "image-style-provider-config.schema.json",
)


def _h(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


class VisualDesignExplorationV0Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        prepare(OUTPUT)
        cls.manifest_path = OUTPUT / "visual_design_bundle_manifest.json"
        cls.protected_path = OUTPUT / "protected_regions.json"
        cls.scaffold_path = OUTPUT / "poster_style_scaffold.png"
        cls.manifest = load_json_object(cls.manifest_path)
        cls.protected = load_json_object(cls.protected_path)

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory(dir=OUTPUT)
        self.work = Path(self.temp_dir.name)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def valid_critique(self) -> dict:
        return {
            "artifact_type": "paper2poster.experimental.visual_critique",
            "schema_version": "0.1.0", "profile": "visual_design_exploration_v0",
            "document_id": self.manifest["document_id"],
            "source_bundle_sha256": self.manifest["source_bundle_sha256"],
            "protected_regions_sha256": file_sha256(self.protected_path),
            "dimensions": [{
                "dimension": name, "score": 3,
                "observation": "A visible condition is recorded.",
                "diagnosis": "The condition may affect scanning.",
                "recommendation": "Review one supported design-token capability.",
                "uncertainty": "Human viewing context may change this assessment.",
            } for name in CRITIQUE_DIMENSIONS],
            "issues": [],
            "overall_uncertainty": "This critique concerns visual presentation only.",
            "phase_boundary": {"poster_modified": False, "scientific_correctness_assessed": False, "mockup_final_artifact_eligible": False},
        }

    def valid_brief(self) -> dict:
        directions = []
        routes = {
            "conservative": ("design_token", "module4.design_tokens"),
            "editorial": ("spacing", "module4.design_tokens"),
            "exploratory": ("hero_share", "module4.template_manifest"),
        }
        for level, (capability, route) in routes.items():
            directions.append({
                "direction_id": f"direction-{level}", "exploration_level": level,
                "objective": f"Explore a bounded {level} visual direction.",
                "preserve": ["All protected text, assets, hierarchy, and A0 canvas."],
                "capability_mappings": [{"capability": capability, "route_to": route, "intent": "Adjust presentation without changing scientific content."}],
                "success_signals": ["Human reviewers can distinguish the intended visual hierarchy."],
                "uncertainties": ["Final appearance requires human review."],
            })
        return {
            "artifact_type": "paper2poster.experimental.visual_design_brief",
            "schema_version": "0.1.0", "profile": "visual_design_exploration_v0",
            "document_id": self.manifest["document_id"],
            "source_bundle_sha256": self.manifest["source_bundle_sha256"],
            "visual_critique_sha256": _h("critique"),
            "protected_regions_sha256": file_sha256(self.protected_path),
            "directions": directions,
            "protected_constraints": ["Never alter protected content or scientific assets."],
            "unsupported_features": [],
        }

    def build_request_file(self) -> tuple[dict, Path, Path]:
        brief = self.valid_brief()
        brief_path = self.work / "visual_design_brief.json"
        request_path = self.work / "mockup_request.json"
        write_json_atomic(brief_path, brief)
        request = build_request(
            brief, self.manifest, self.protected,
            brief_path=brief_path, protected_path=self.protected_path,
            scaffold_path=self.scaffold_path,
        )
        write_json_atomic(request_path, request)
        return request, request_path, brief_path

    def valid_selection(self, request_path: Path) -> dict:
        candidate_path = self.work / "candidate.png"
        shutil.copy2(self.scaffold_path, candidate_path)
        with Image.open(self.scaffold_path) as image:
            width, height = image.size
        return {
            "artifact_type": "paper2poster.experimental.mockup_selection",
            "schema_version": "0.1.0", "profile": "visual_design_exploration_v0",
            "document_id": self.manifest["document_id"],
            "source_bundle_sha256": self.manifest["source_bundle_sha256"],
            "mockup_request_sha256": file_sha256(request_path),
            "candidates": [{
                "candidate_id": "candidate-conservative-001", "request_id": "mockup-conservative",
                "exploration_level": "conservative", "path": "candidate.png",
                "sha256": file_sha256(candidate_path), "width_px": width, "height_px": height,
                "generator_record": "test fixture; no generator invoked", "final_artifact_eligible": False,
            }],
            "selection": {
                "selected_candidate_id": "candidate-conservative-001", "selected_by": "human",
                "human_reviewed": True, "rationale": "Fixture selection for contract validation.",
                "adopted_features": [{
                    "feature_id": "feature-001", "description": "Adjust subsection surface emphasis through shared tokens.",
                    "action": "adjust_subsection_style", "component_references": ["poster-subsec-001"],
                    "supported_by_contract": True,
                }],
                "rejected_features": [],
            },
            "final_artifact_eligible": False,
        }

    def test_all_schemas_are_closed_and_valid_draft_2020_12(self) -> None:
        for filename in SCHEMAS:
            schema = load_json_object(schema_path(filename))
            Draft202012Validator.check_schema(schema)
            self.assertFalse(schema["additionalProperties"])

    def test_protected_regions_cover_all_visible_text_and_numbers(self) -> None:
        text_layout = load_json_object(PHASE2 / "flow_text_layout.json")
        rendered = load_json_object(PHASE4A / "flow_render_manifest.json")["rendered_text"]
        self.assertEqual(len(text_layout["text_blocks"]), 56)
        self.assertEqual(len(self.protected["text_regions"]), len(rendered))
        expected_numbers = sum(len(numeric_tokens(item["text"])) for item in rendered)
        protected_numbers = sum(len(item["numeric_tokens"]) for item in self.protected["text_regions"])
        self.assertEqual(protected_numbers, expected_numbers)
        self.assertTrue(self.protected["coverage"]["complete"])

    def test_every_visual_has_protected_asset_reference(self) -> None:
        rendered = load_json_object(PHASE4A / "flow_render_manifest.json")["embedded_assets"]
        protected = {item["source_id"]: item for item in self.protected["scientific_assets"]}
        self.assertEqual(set(protected), {item["source_id"] for item in rendered})
        for item in rendered:
            record = protected[item["source_id"]]
            self.assertEqual(record["asset_sha256"], item["asset_sha256"])
            self.assertEqual(record["payload_sha256"], item["payload_sha256"])
            self.assertEqual(record["bbox"], item["bbox"])

    def test_scaffold_is_content_safe_and_preserves_canvas_pixels(self) -> None:
        with Image.open(self.scaffold_path) as scaffold, Image.open(PHASE4B / "poster_flow_preview.png") as preview:
            self.assertEqual(scaffold.size, preview.size)
        self.assertNotEqual(file_sha256(self.scaffold_path), file_sha256(PHASE4B / "poster_flow_preview.png"))
        context = load_json_object(OUTPUT / "visual_design_context.json")
        self.assertTrue(context["content_safety"]["scaffold_body_text_replaced_by_neutral_bars"])
        self.assertTrue(context["content_safety"]["scaffold_scientific_pixels_replaced_by_source_id_placeholders"])

    def test_unknown_component_is_rejected(self) -> None:
        critique = self.valid_critique()
        critique["issues"] = [{
            "issue_id": "VD-001", "dimension": "visual_hierarchy", "severity": "low",
            "observation": "A condition is visible.", "diagnosis": "It may affect scanning.",
            "recommendation": "Review one supported token.", "uncertainty": "Human review remains necessary.",
            "references": [{"component_id": "unknown-component", "component_kind": "primitive"}],
        }]
        with self.assertRaisesRegex(VisualDesignV0Error, "Unknown protected component"):
            validate_critique(critique, self.manifest, self.protected, protected_path=self.protected_path)

    def test_input_hash_tampering_is_rejected(self) -> None:
        manifest = copy.deepcopy(self.manifest)
        manifest["source_bundle_sha256"] = "0" * 64
        with self.assertRaisesRegex(VisualDesignV0Error, "tampered"):
            verify_bundle_manifest(manifest)

    def test_mockup_request_cannot_be_final_artifact(self) -> None:
        request, _, _ = self.build_request_file()
        self.assertFalse(request["output_policy"]["final_artifact_eligible"])
        request["output_policy"]["final_artifact_eligible"] = True
        with self.assertRaises(VisualDesignV0Error):
            validate_schema(request, "mockup-request.schema.json")

    def test_selection_and_revision_plan_use_finite_contract_actions(self) -> None:
        request, request_path, brief_path = self.build_request_file()
        selection = self.valid_selection(request_path)
        selection_path = self.work / "mockup_selection.json"
        write_json_atomic(selection_path, selection)
        report = validate_selection(
            selection, request, self.manifest, self.protected,
            selection_path=selection_path, request_path=request_path,
        )
        self.assertTrue(report["valid"])
        plan = build_revision_plan(
            selection, request, load_json_object(brief_path), self.manifest, self.protected,
            selection_path=selection_path, request_path=request_path,
            protected_path=self.protected_path,
        )
        self.assertEqual(plan["actions"][0]["route_to"], "module4.design_tokens")
        self.assertFalse(plan["execution"]["svg_direct_edit_allowed"])
        validate_schema(plan, "visual-revision-plan.schema.json")

    def test_revision_plan_rejects_svg_patch_text(self) -> None:
        request, request_path, brief_path = self.build_request_file()
        selection = self.valid_selection(request_path)
        selection["selection"]["adopted_features"][0]["description"] = "Replace <svg> node directly."
        selection_path = self.work / "bad_mockup_selection.json"
        write_json_atomic(selection_path, selection)
        with self.assertRaisesRegex(VisualDesignV0Error, "patch"):
            build_revision_plan(
                selection, request, load_json_object(brief_path), self.manifest, self.protected,
                selection_path=selection_path, request_path=request_path,
                protected_path=self.protected_path,
            )

    def test_no_external_api_or_browser_imports(self) -> None:
        package = PROJECT_ROOT / "module5/experimental/visual_design_exploration_v0"
        pattern = re.compile(r"^\s*(?:from|import)\s+(?:requests|httpx|openai|anthropic|selenium|playwright)\b", re.MULTILINE)
        for path in package.glob("*.py"):
            self.assertIsNone(pattern.search(path.read_text(encoding="utf-8")), path)

    def test_prepare_is_byte_deterministic_and_does_not_change_sources(self) -> None:
        upstream = [
            PHASE2 / "flow_layout.json", PHASE2 / "flow_text_layout.json",
            PHASE4A / "poster_flow.svg", PHASE4A / "flow_render_manifest.json",
            PHASE4B / "poster_flow_preview.png",
        ]
        before = {path: file_sha256(path) for path in upstream}
        first = {path.name: file_sha256(path) for path in OUTPUT.iterdir() if path.is_file() and not path.name.startswith("test_")}
        prepare(OUTPUT)
        second = {path.name: file_sha256(path) for path in OUTPUT.iterdir() if path.is_file() and not path.name.startswith("test_")}
        self.assertEqual(first, second)
        self.assertEqual(before, {path: file_sha256(path) for path in upstream})


if __name__ == "__main__":
    unittest.main()
