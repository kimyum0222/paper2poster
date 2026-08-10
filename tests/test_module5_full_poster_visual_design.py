from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest


PROJECT_ROOT = Path(__file__).resolve().parents[1]

from module3.common import load_json_object  # noqa: E402
from module5.experimental.visual_design_exploration_v0.common import (  # noqa: E402
    V0_OUTPUT_ROOT,
    VisualDesignV0Error,
    file_sha256,
    validate_schema,
)
from module5.experimental.visual_design_exploration_v0.full_poster_visual_design import (  # noqa: E402
    run_configured,
)
from module5.experimental.visual_design_exploration_v0.image_style_provider import (  # noqa: E402
    full_poster_provider_metadata,
)


PACKAGE = PROJECT_ROOT / "module5/experimental/visual_design_exploration_v0"
DELIVERY = V0_OUTPUT_ROOT / "react/generative-mockups-v1"
PHASE4A = PROJECT_ROOT / "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase4a"
PHASE4B = PROJECT_ROOT / "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase4b"
VARIANTS = ("refined_academic", "editorial_scientific", "modern_conference")


class FullPosterVisualDesignTest(unittest.TestCase):
    def test_primary_request_uses_full_highres_preview_and_locked_context(self) -> None:
        request = load_json_object(DELIVERY / "visual_design_request.json")
        primary = request["primary_visual_input"]
        self.assertEqual(
            primary["path"],
            "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase4b/poster_flow_preview_highres.png",
        )
        self.assertEqual(file_sha256(PROJECT_ROOT / primary["path"]), primary["sha256"])
        self.assertGreater(primary["width_px"], 7000)
        self.assertEqual(request["context"]["paper_type"], "agent_method_interactive_reasoning_system")
        self.assertTrue(request["context"]["narrative_summary"])
        self.assertTrue(request["context"]["visual_hierarchy"]["central_hero_required"])
        self.assertEqual([item["variant"] for item in request["variants"]], list(VARIANTS))
        serialized = json.dumps(request, sort_keys=True)
        for legacy_input in ("neutral_style_base", "protected_content_mask", "editable_style_mask", "exact_content_overlay"):
            self.assertNotIn(legacy_input, serialized)

    def test_provider_types_are_not_interchangeable(self) -> None:
        legacy = load_json_object(PACKAGE / "image_style_provider_config.json")
        self.assertEqual(legacy["providers"]["local-conservative-v2"]["provider_type"], "deterministic_baseline")
        name, provider = full_poster_provider_metadata("codex-image-tool")
        self.assertEqual(name, "codex-image-tool")
        self.assertEqual(provider["provider_type"], "generative_visual_design_provider")
        with self.assertRaisesRegex(VisualDesignV0Error, "deterministic_baseline"):
            full_poster_provider_metadata("local-conservative-v2")

    def test_unavailable_host_provider_is_explicit_and_publishes_no_mockup(self) -> None:
        with tempfile.TemporaryDirectory(dir=V0_OUTPUT_ROOT) as directory:
            output = Path(directory)
            status = run_configured(output_dir=output, provider_name="codex-image-tool")
            self.assertEqual(status, "provider_unavailable")
            result = load_json_object(output / "image_generation_provider_result.json")
            report = load_json_object(output / "mockup_validation_report.json")
            self.assertEqual(result["status"], "provider_unavailable")
            self.assertEqual(report["status"], "provider_unavailable")
            self.assertFalse(report["valid"])
            self.assertFalse(any(output.glob("mockup_*.png")))

    def test_generated_delivery_has_three_distinct_generative_references(self) -> None:
        result = load_json_object(DELIVERY / "image_generation_provider_result.json")
        report = load_json_object(DELIVERY / "mockup_validation_report.json")
        self.assertEqual(result["status"], "generated")
        self.assertEqual(result["provider"]["provider_type"], "generative_visual_design_provider")
        self.assertEqual(result["provider"]["provider_id"], "openai.codex.builtin_image_gen")
        self.assertEqual(report["status"], "passed")
        self.assertTrue(report["valid"])
        self.assertTrue(report["checks"]["variant_hashes_distinct"])
        self.assertTrue(report["checks"]["no_source_copy"])
        hashes = set()
        for record in result["outputs"]:
            self.assertIn(record["variant"], VARIANTS)
            path = PROJECT_ROOT / record["path"]
            self.assertTrue(path.is_file())
            self.assertEqual(file_sha256(path), record["sha256"])
            self.assertEqual((record["width_px"], record["height_px"]), (1536, 1024))
            hashes.add(record["sha256"])
        self.assertEqual(len(hashes), 3)

    def test_generated_mockups_are_never_scientific_or_final_sources(self) -> None:
        request = load_json_object(DELIVERY / "visual_design_request.json")
        report = load_json_object(DELIVERY / "mockup_validation_report.json")
        self.assertEqual(request["content_boundary"], {
            "text_accuracy_required": False,
            "figure_accuracy_required": False,
            "ocr_mockup": False,
            "copy_mockup_content": False,
            "mockup_is_content_source": False,
        })
        self.assertTrue(report["boundary"]["design_reference_only"])
        self.assertFalse(report["boundary"]["scientific_content_source"])
        self.assertTrue(report["boundary"]["human_selection_required"])
        self.assertFalse(report["boundary"]["mockup_interpreter_started"])
        self.assertFalse(report["boundary"]["revision_plan_started"])
        self.assertFalse(report["boundary"]["refinement_loop_started"])
        self.assertFalse(report["boundary"]["final_svg_modified"])
        self.assertIn("No option has been selected", (DELIVERY / "human_selection.md").read_text(encoding="utf-8"))

    def test_delivery_artifacts_validate_against_closed_schemas(self) -> None:
        cases = (
            (PACKAGE / "full_poster_design_capabilities.json", "full-poster-design-capabilities.schema.json"),
            (PACKAGE / "full_poster_provider_config.json", "full-poster-provider-config.schema.json"),
            (DELIVERY / "visual_design_request.json", "full-poster-visual-design-request.schema.json"),
            (DELIVERY / "image_generation_provider_result.json", "full-poster-provider-result.schema.json"),
            (DELIVERY / "mockup_validation_report.json", "full-poster-mockup-validation.schema.json"),
        )
        for artifact, schema in cases:
            validate_schema(load_json_object(artifact), schema)

    def test_accepted_poster_inputs_remain_frozen(self) -> None:
        self.assertEqual(
            file_sha256(PHASE4A / "poster_flow.svg"),
            "c4daabbbab68808b8a8eb511f43b5a2e7fad4d94de24405cd467b6547505b22d",
        )
        manifest = load_json_object(PHASE4B / "preview_manifest.json")
        highres_record = manifest["outputs"]["high_resolution"]
        self.assertEqual(file_sha256(PHASE4B / "poster_flow_preview_highres.png"), highres_record["sha256"])


if __name__ == "__main__":
    unittest.main()
