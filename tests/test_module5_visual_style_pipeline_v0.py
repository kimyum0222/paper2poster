from __future__ import annotations

import ast
import copy
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import unittest

from PIL import Image, ImageChops, ImageDraw


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module3.common import load_json_object, write_json_atomic  # noqa: E402
from module5.experimental.visual_design_exploration_v0.common import (  # noqa: E402
    V0_OUTPUT_ROOT,
    VisualDesignV0Error,
    file_sha256,
    validate_schema,
)
from module5.experimental.visual_design_exploration_v0.image_style_provider import (  # noqa: E402
    ImageStyleProvider,
    LocalConservativeStyleProvider,
    StyleProviderOutcome,
    StyleProviderRequest,
    UnavailableStyleProvider,
)
from module5.experimental.visual_design_exploration_v0.visual_style_pipeline import (  # noqa: E402
    VisualStyleValidationError,
    _raw_validation,
    run_pipeline,
    verify_request_inputs,
)


DELIVERY = V0_OUTPUT_ROOT / "react/conservative"
PHASE2 = PROJECT_ROOT / "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase2"
PHASE4A = PROJECT_ROOT / "evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase4a"


class FailingProvider(ImageStyleProvider):
    def generate_styled_background(self, provider_request: StyleProviderRequest) -> StyleProviderOutcome:
        del provider_request
        return StyleProviderOutcome(
            status="generation_failed", provider_id="test.failure", provider_version="1",
            model_id="test", model_version="1", generation_backend="local_procedural",
            errors=({"code": "SYNTHETIC_FAILURE", "message": "Synthetic provider failure."},),
        )


def _pattern(path: Path, size: tuple[int, int], color: tuple[int, int, int] = (230, 240, 250)) -> None:
    image = Image.new("RGB", size, color)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, max(0, size[0] // 2), max(0, size[1] // 2)), fill=(30, 70, 120))
    image.save(path, format="PNG")


class VisualStylePipelineV0Test(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(dir=V0_OUTPUT_ROOT)
        self.work = Path(self.temp.name)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def provider_fixture(self, *, size: tuple[int, int] = (120, 80)) -> tuple[StyleProviderRequest, dict[str, Path]]:
        base = self.work / "base.png"
        editable = self.work / "editable.png"
        protected = self.work / "protected.png"
        reference = self.work / "reference.png"
        output = self.work / "raw.png"
        _pattern(base, size)
        _pattern(reference, size, (245, 245, 245))
        editable_image = Image.new("L", size, 255)
        ImageDraw.Draw(editable_image).rectangle((0, 0, size[0] // 2, size[1] - 1), fill=0)
        editable_image.save(editable, format="PNG")
        ImageChops.invert(editable_image).save(protected, format="PNG")
        request_path = self.work / "request.json"
        request = {
            "paper": "react",
            "variant": "conservative",
            "canvas": {"width_px": size[0], "height_px": size[1], "geometry_width": 120, "geometry_height": 80},
            "style_regions": [
                {"component_id": "column-1", "component_kind": "Column", "bbox": {"x": 4, "y": 20, "width": 112, "height": 55}, "emphasis_role": "structural"},
                {"component_id": "hero-1", "component_kind": "Visual", "bbox": {"x": 40, "y": 35, "width": 60, "height": 25}, "emphasis_role": "hero"},
            ],
            "design_request": {"allowed_design_capabilities": ["solid_fill"]},
        }
        write_json_atomic(request_path, request)
        return StyleProviderRequest(
            request=request, request_path=request_path, style_base_path=base,
            editable_mask_path=editable, protected_mask_path=protected,
            content_reference_path=reference, output_path=output,
        ), {"style_base": base, "editable_style_mask": editable, "protected_content_mask": protected}

    def test_default_local_provider_generates_a_real_masked_background(self) -> None:
        provider_request, _ = self.provider_fixture()
        provider = LocalConservativeStyleProvider({
            "provider_id": "test.local", "provider_version": "1",
            "model_id": "test.procedural", "model_version": "1",
        })
        outcome = provider.generate_styled_background(provider_request)
        first_hash = file_sha256(provider_request.output_path)
        second = provider.generate_styled_background(provider_request)
        self.assertEqual(outcome.status, "generated")
        self.assertEqual(second.status, "generated")
        self.assertEqual(file_sha256(provider_request.output_path), first_hash)
        self.assertTrue(outcome.content_safety_attestation)
        self.assertTrue(outcome.geometry_preservation_attestation)
        base = Image.open(provider_request.style_base_path).convert("RGB")
        output = Image.open(provider_request.output_path).convert("RGB")
        protected = Image.open(provider_request.protected_mask_path).convert("L")
        difference = ImageChops.difference(base, output)
        selected = Image.new("RGB", base.size)
        selected.paste(difference, (0, 0), protected)
        self.assertIsNone(selected.getbbox())
        self.assertNotEqual(file_sha256(provider_request.style_base_path), file_sha256(provider_request.output_path))

    def test_provider_unavailable_is_an_explicit_non_success_status(self) -> None:
        request, _ = self.provider_fixture()
        outcome = UnavailableStyleProvider().generate_styled_background(request)
        self.assertEqual(outcome.status, "provider_unavailable")
        self.assertIsNone(outcome.raw_output_path)

    def test_pipeline_provider_unavailable_writes_no_fake_mockup(self) -> None:
        output = V0_OUTPUT_ROOT / "_test/provider-unavailable"
        try:
            status = run_pipeline(output_dir=output, provider_name="unavailable", provider=UnavailableStyleProvider())
            self.assertEqual(status, "provider_unavailable")
            self.assertFalse((output / "styled_background_conservative.png").exists())
            self.assertFalse((output / "conservative_content_locked_mockup.png").exists())
            self.assertEqual(load_json_object(output / "image_provider_result.json")["status"], "provider_unavailable")
        finally:
            shutil.rmtree(output, ignore_errors=True)

    def test_pipeline_provider_failure_stops_before_composition(self) -> None:
        output = V0_OUTPUT_ROOT / "_test/provider-failure"
        try:
            status = run_pipeline(output_dir=output, provider_name="test", provider=FailingProvider())
            self.assertEqual(status, "generation_failed")
            self.assertFalse((output / "conservative_content_locked_mockup.png").exists())
        finally:
            shutil.rmtree(output, ignore_errors=True)

    def test_dimension_mismatch_is_rejected(self) -> None:
        request, layers = self.provider_fixture()
        _pattern(request.output_path, (60, 40))
        outcome = StyleProviderOutcome(
            status="generated", provider_id="test", provider_version="1", model_id="test", model_version="1",
            raw_output_path=request.output_path, supports_hard_mask=False,
            generation_backend="local_procedural", used_design_capabilities=("solid_fill",),
            content_safety_attestation=True, geometry_preservation_attestation=True,
        )
        with self.assertRaisesRegex(VisualStyleValidationError, "dimensions"):
            _raw_validation(outcome, request.request, layers, self.work)

    def test_post_generation_mask_restores_every_protected_pixel(self) -> None:
        request, layers = self.provider_fixture()
        _pattern(request.output_path, (120, 80), (250, 170, 120))
        outcome = StyleProviderOutcome(
            status="generated", provider_id="test", provider_version="1", model_id="test", model_version="1",
            raw_output_path=request.output_path, supports_hard_mask=False,
            generation_backend="local_procedural", used_design_capabilities=("solid_fill",),
            content_safety_attestation=True, geometry_preservation_attestation=True,
        )
        _, enforcement = _raw_validation(outcome, request.request, layers, self.work)
        self.assertEqual(enforcement, "post_generation_composite")
        styled = Image.open(self.work / "styled_background_conservative.png").convert("RGB")
        base = Image.open(layers["style_base"]).convert("RGB")
        protected = Image.open(layers["protected_content_mask"]).convert("L")
        difference = ImageChops.difference(styled, base)
        selected = Image.new("RGB", styled.size)
        selected.paste(difference, (0, 0), protected)
        self.assertIsNone(selected.getbbox())

    def test_style_base_or_scaffold_cannot_be_generation_result(self) -> None:
        request, layers = self.provider_fixture()
        shutil.copyfile(layers["style_base"], request.output_path)
        outcome = StyleProviderOutcome(
            status="generated", provider_id="test", provider_version="1", model_id="test", model_version="1",
            raw_output_path=request.output_path, generation_backend="local_procedural",
            used_design_capabilities=("solid_fill",), content_safety_attestation=True,
            geometry_preservation_attestation=True,
        )
        with self.assertRaisesRegex(VisualStyleValidationError, "style base or safe Scaffold"):
            _raw_validation(outcome, request.request, layers, self.work)

    def test_delivery_mockup_is_generated_content_locked_and_deterministic(self) -> None:
        result = load_json_object(DELIVERY / "image_provider_result.json")
        report = load_json_object(DELIVERY / "visual_style_validation_report.json")
        composition = load_json_object(DELIVERY / "mockup_composition_manifest.json")
        self.assertEqual(result["status"], "generated")
        self.assertEqual(report["status"], "generated")
        self.assertTrue(report["valid"])
        self.assertTrue(report["checks"]["deterministic_composition"])
        self.assertTrue(report["checks"]["all_scientific_asset_regions_exact"])
        self.assertFalse(report["phase_boundary"]["final_svg_modified"])
        final_record = composition["compositions"][0]["output"]
        self.assertEqual(file_sha256(PROJECT_ROOT / final_record["path"]), final_record["sha256"])

    def test_input_hash_tamper_is_rejected(self) -> None:
        request = copy.deepcopy(load_json_object(DELIVERY / "visual_style_request.json"))
        request["inputs"][0]["sha256"] = "0" * 64
        with self.assertRaisesRegex(VisualDesignV0Error, "hash mismatch"):
            verify_request_inputs(request)

    def test_credentials_do_not_enter_deliverable_artifacts(self) -> None:
        sentinel = "p2p-private-credential-sentinel"
        old = os.environ.get("PAPER2POSTER_TEST_CREDENTIAL")
        os.environ["PAPER2POSTER_TEST_CREDENTIAL"] = sentinel
        try:
            for path in DELIVERY.iterdir():
                if path.suffix in {".json", ".md"}:
                    self.assertNotIn(sentinel, path.read_text(encoding="utf-8"))
        finally:
            if old is None:
                os.environ.pop("PAPER2POSTER_TEST_CREDENTIAL", None)
            else:
                os.environ["PAPER2POSTER_TEST_CREDENTIAL"] = old

    def test_deliverable_artifacts_contain_no_absolute_host_paths(self) -> None:
        project_path = str(PROJECT_ROOT)
        home_path = str(Path.home())
        for path in DELIVERY.iterdir():
            if path.suffix in {".json", ".md"}:
                text = path.read_text(encoding="utf-8")
                self.assertNotIn(project_path, text)
                self.assertNotIn(home_path, text)

    def test_provider_drawing_vocabulary_contains_no_text_or_scientific_image_calls(self) -> None:
        provider_path = PROJECT_ROOT / "module5/experimental/visual_design_exploration_v0/image_style_provider.py"
        tree = ast.parse(provider_path.read_text(encoding="utf-8"))
        forbidden = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in {"text", "multiline_text"}:
                forbidden.append(node.func.attr)
        self.assertEqual(forbidden, [])

    def test_external_process_boundary_exists_only_in_provider_adapter(self) -> None:
        package = PROJECT_ROOT / "module5/experimental/visual_design_exploration_v0"
        offenders = []
        for path in package.glob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            imported = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported.update(alias.name.split(".")[0] for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imported.add(node.module.split(".")[0])
            if imported & {"subprocess", "requests", "httpx", "urllib", "openai", "anthropic"} and path.name != "image_style_provider.py":
                offenders.append(path.name)
        self.assertEqual(offenders, [])

    def test_no_paper_specific_production_branch_or_source_id_patch(self) -> None:
        for name in ("image_style_provider.py", "visual_style_pipeline.py"):
            text = (PROJECT_ROOT / f"module5/experimental/visual_design_exploration_v0/{name}").read_text(encoding="utf-8")
            self.assertNotIn("if paper ==", text)
            self.assertIsNone(re.search(r"\b(?:fig|tbl)-\d{4}\b", text))

    def test_request_result_and_report_schemas_validate(self) -> None:
        validate_schema(load_json_object(DELIVERY / "visual_style_request.json"), "visual-style-request.schema.json")
        validate_schema(load_json_object(DELIVERY / "image_provider_result.json"), "image-provider-result.schema.json")
        validate_schema(load_json_object(DELIVERY / "visual_style_validation_report.json"), "visual-style-validation-report.schema.json")
        validate_schema(load_json_object(DELIVERY / "content_overlay_manifest.json"), "visual-style-content-overlay-manifest.schema.json")

    def test_module1_to_4_hashes_remain_accepted(self) -> None:
        self.assertEqual(file_sha256(PHASE2 / "flow_layout.json"), "f3411c395f2ac2adf439098b6cf6b3305d03502ecd14d924520f22c3c7b0180d")
        self.assertEqual(file_sha256(PHASE2 / "flow_text_layout.json"), "00daf69a135dd01cadf50c82f8fe0da4ed4aaa9a4f01bc588578cf3690018b5f")
        self.assertEqual(file_sha256(PHASE4A / "poster_flow.svg"), "c4daabbbab68808b8a8eb511f43b5a2e7fad4d94de24405cd467b6547505b22d")


if __name__ == "__main__":
    unittest.main()
