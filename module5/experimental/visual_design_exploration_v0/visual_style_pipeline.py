"""Run conservative, provider-backed, content-locked visual style exploration.

The pipeline validates the accepted Module 4 chain, generates only an editable
background, hard-enforces the mask, and overlays exact validated content.  It
never changes the final SVG or starts interpretation/refinement.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from typing import Any, Callable, Mapping

from PIL import Image, ImageChops

from module3.common import load_json_object, write_text_atomic

from .common import (
    PROFILE_ID,
    PROJECT_ROOT,
    V0_OUTPUT_ROOT,
    VisualDesignV0Error,
    default_react_paths,
    file_sha256,
    load_react_bundle,
    read_png,
    relative_path,
    validate_schema,
    write_artifact,
)
from .image_style_provider import (
    ALLOWED_CAPABILITIES,
    CONFIG_PATH,
    ImageStyleProvider,
    StyleProviderOutcome,
    StyleProviderRequest,
    resolve_provider,
)
from .prepare_content_locked_mockup import (
    OUTPUT_DIR as CONTENT_LAYER_DIR,
    _bbox_pixels,
    _save_png_atomic,
    prepare as prepare_content_layers,
)


PIPELINE_SCHEMA_VERSION = "1.0.0"
DEFAULT_OUTPUT = V0_OUTPUT_ROOT / "react/conservative"
PAPER_RESOLVERS: dict[str, Callable[[], Any]] = {"react": default_react_paths}
VARIANTS = ("conservative",)
PIPELINE_OUTPUT_NAMES = (
    "visual_style_request.json",
    "image_provider_result.json",
    "provider_raw_background_conservative.png",
    "provider_raw_background_conservative.provider.json",
    "styled_background_conservative.png",
    "conservative_content_locked_mockup.png",
    "content_overlay_manifest.json",
    "mockup_composition_manifest.json",
    "visual_style_validation_report.json",
    "conservative_visual_style_summary.md",
)


class VisualStyleValidationError(VisualDesignV0Error):
    """Raised after a Provider returned an unsafe or incompatible image."""


def _resolve_project_path(value: str) -> Path:
    path = (PROJECT_ROOT / value).resolve()
    relative_path(path)
    return path


def _safe_output_dir(output_dir: Path) -> Path:
    output_dir = output_dir.resolve()
    root = V0_OUTPUT_ROOT.resolve()
    if root not in output_dir.parents:
        raise VisualDesignV0Error(f"Visual style output must be below {root}")
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


def _clear_pipeline_outputs(output_dir: Path) -> None:
    for name in PIPELINE_OUTPUT_NAMES:
        path = output_dir / name
        if path.is_file():
            path.unlink()


def _image_record(role: str, path: Path) -> dict[str, Any]:
    info = read_png(path)
    return {
        "role": role,
        "path": relative_path(path),
        "sha256": file_sha256(path),
        "width_px": info["width_px"],
        "height_px": info["height_px"],
        "mode": info["mode"],
    }


def _output_record(path: Path) -> dict[str, Any]:
    info = read_png(path)
    return {
        "path": relative_path(path),
        "sha256": file_sha256(path),
        "width_px": info["width_px"],
        "height_px": info["height_px"],
    }


def _file_record(role: str, path: Path) -> dict[str, str]:
    return {"role": role, "path": relative_path(path), "sha256": file_sha256(path)}


def _load_content_layers(bundle: Mapping[str, Any]) -> tuple[Path, dict[str, Any], dict[str, Path]]:
    manifest_path = CONTENT_LAYER_DIR / "content_overlay_manifest.json"
    if not manifest_path.is_file():
        prepare_content_layers()
    manifest = load_json_object(manifest_path)
    validate_schema(manifest, "content-overlay-manifest.schema.json")
    if manifest["source_bundle_sha256"] != bundle["source_bundle_sha256"]:
        raise VisualDesignV0Error("Content layers do not match the verified source bundle")
    paths: dict[str, Path] = {}
    for record in manifest["layers"]:
        path = _resolve_project_path(record["path"])
        if file_sha256(path) != record["sha256"]:
            raise VisualDesignV0Error(f"Prepared layer hash mismatch: {record['role']}")
        info = read_png(path)
        if (info["width_px"], info["height_px"], info["mode"]) != (
            record["width_px"], record["height_px"], record["mode"]
        ):
            raise VisualDesignV0Error(f"Prepared layer metadata mismatch: {record['role']}")
        paths[record["role"]] = path
    required = {"style_base", "exact_content_overlay", "protected_content_mask", "editable_style_mask", "content_locked_reference"}
    if set(paths) != required:
        raise VisualDesignV0Error("Prepared content layer set is incomplete")
    return manifest_path, manifest, paths


def _direct_input_path(bundle: Mapping[str, Any], role: str) -> Path:
    records = [record for record in bundle["documents"]["render_manifest"]["direct_inputs"] if record["role"] == role]
    if len(records) != 1:
        raise VisualDesignV0Error(f"Expected one render input: {role}")
    record = records[0]
    path = (bundle["paths"].render_manifest.parent / record["path"]).resolve()
    relative_path(path)
    if file_sha256(path) != record["sha256"]:
        raise VisualDesignV0Error(f"Render input hash mismatch: {role}")
    return path


def _style_regions(bundle: Mapping[str, Any]) -> list[dict[str, Any]]:
    layout = bundle["documents"]["layout"]
    assets = {item["layout_object_id"]: item["placement_role"] for item in bundle["documents"]["render_manifest"]["embedded_assets"]}
    role_by_source = {item["source_id"]: item["placement_role"] for item in bundle["documents"]["render_manifest"]["embedded_assets"]}
    included = {
        "Header", "Column", "MacroSection", "MacroHeader", "Subsection",
        "Primitive", "ComparisonItem", "ExampleBox", "Visual", "FigureBundle",
    }
    regions: list[dict[str, Any]] = []
    for item in layout["objects"]:
        kind = item["object_type"]
        if kind not in included or item.get("visibility") == "collapsed":
            continue
        emphasis = "neutral"
        if kind in {"Header", "Column", "MacroSection", "MacroHeader"}:
            emphasis = "structural"
        placement = assets.get(item["id"]) or role_by_source.get(item.get("source_id"))
        if placement in {"hero", "evidence"}:
            emphasis = placement
        elif kind == "Primitive" and item.get("primitive_type") in {"evidence_interpretation", "takeaway"}:
            emphasis = "evidence"
        regions.append({
            "component_id": item["id"], "component_kind": kind,
            "bbox": item["bbox"], "emphasis_role": emphasis,
        })
    return regions


def _build_request(
    *, paper: str, variant: str, provider_name: str, provider_id: str | None,
    bundle: Mapping[str, Any], layer_manifest_path: Path, layers: Mapping[str, Path],
) -> dict[str, Any]:
    tokens_path = _direct_input_path(bundle, "resolved_design_tokens")
    context_path = V0_OUTPUT_ROOT / f"{paper}/visual_design_context.json"
    protected_regions_path = V0_OUTPUT_ROOT / f"{paper}/protected_regions.json"
    for path in (context_path, protected_regions_path):
        if not path.is_file():
            raise VisualDesignV0Error(f"Missing Module 5 prepared context: {path}")
    inputs = [_image_record(role, layers[role]) for role in (
        "style_base", "editable_style_mask", "protected_content_mask",
        "content_locked_reference", "exact_content_overlay",
    )]
    canvas = bundle["documents"]["layout"]["canvas"]
    width = inputs[0]["width_px"]
    height = inputs[0]["height_px"]
    request = {
        "artifact_type": "paper2poster.experimental.visual_style_request",
        "schema_version": PIPELINE_SCHEMA_VERSION,
        "profile": PROFILE_ID,
        "document_id": bundle["document_id"],
        "paper": paper,
        "variant": variant,
        "source_bundle_sha256": bundle["source_bundle_sha256"],
        "source_artifacts": [
            _file_record("poster_flow_svg", bundle["paths"].poster_svg),
            _file_record("flow_render_manifest", bundle["paths"].render_manifest),
            _file_record("flow_render_report", bundle["paths"].render_report),
            _file_record("flow_layout", bundle["paths"].layout),
            _file_record("flow_text_layout", bundle["paths"].text_layout),
            _file_record("resolved_design_tokens", tokens_path),
            _file_record("content_overlay_manifest", layer_manifest_path),
            _file_record("visual_design_context", context_path),
            _file_record("protected_regions", protected_regions_path),
            _file_record("image_style_provider_config", CONFIG_PATH),
        ],
        "inputs": inputs,
        "canvas": {
            "width_px": width, "height_px": height,
            "aspect_ratio": round(width / height, 10),
            "geometry_width": canvas["width"], "geometry_height": canvas["height"],
            "geometry_unit": "mm",
        },
        "design_request": {
            "objective": "Professional academic editorial styling with restrained blue rhythm, central hero emphasis, refined surfaces, and reduced dashboard repetition.",
            "aesthetic": [
                "professional_academic_editorial", "restrained_blue_palette",
                "clear_content_readability", "purposeful_whitespace",
                "central_hero_emphasis", "refined_section_hierarchy",
            ],
            "allowed_design_capabilities": sorted(ALLOWED_CAPABILITIES),
            "prohibited_content_rules": [
                "text", "pseudo_text", "numbers", "scientific_figure", "table",
                "logo", "qr_code", "complex_texture", "three_dimensional_effect",
                "photograph", "hand_drawn_effect", "content_geometry_change",
                "protected_region_decoration",
            ],
            "geometry_rules": {
                "preserve_canvas": True, "preserve_content_bboxes": True,
                "preserve_panel_bboxes": True, "editable_pixels_only": True,
            },
        },
        "style_regions": _style_regions(bundle),
        "provider_selection": {
            "requested_provider": provider_name,
            "resolved_provider_id": provider_id,
        },
        "phase_boundary": {
            "design_reference_only": True, "final_poster_eligible": False,
            "module1_to_4_modified": False, "mockup_interpreter_started": False,
            "refinement_loop_started": False,
        },
    }
    validate_schema(request, "visual-style-request.schema.json")
    return request


def verify_request_inputs(request: Mapping[str, Any]) -> None:
    for record in [*request["source_artifacts"], *request["inputs"]]:
        path = _resolve_project_path(record["path"])
        if not path.is_file() or file_sha256(path) != record["sha256"]:
            raise VisualDesignV0Error(f"Visual style request input hash mismatch: {record['role']}")
    for record in request["inputs"]:
        info = read_png(_resolve_project_path(record["path"]))
        if (info["width_px"], info["height_px"], info["mode"]) != (
            record["width_px"], record["height_px"], record["mode"]
        ):
            raise VisualDesignV0Error(f"Visual style request image metadata mismatch: {record['role']}")


def _issues(values: tuple[dict[str, str], ...] | list[dict[str, str]]) -> list[dict[str, str]]:
    return [{"code": item["code"], "message": item["message"]} for item in values]


def _provider_result(
    bundle: Mapping[str, Any], request_sha: str, outcome: StyleProviderOutcome,
    *, status: str | None = None, raw_output: dict[str, Any] | None = None,
    validated_output: dict[str, Any] | None = None, mask_enforcement: str = "not_applied",
    extra_errors: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    result_status = status or outcome.status
    result = {
        "artifact_type": "paper2poster.experimental.image_provider_result",
        "schema_version": PIPELINE_SCHEMA_VERSION, "profile": PROFILE_ID,
        "document_id": bundle["document_id"], "variant": "conservative",
        "status": result_status,
        "provider": {"id": outcome.provider_id, "version": outcome.provider_version},
        "model": {"id": outcome.model_id, "version": outcome.model_version},
        "request_sha256": request_sha,
        "raw_output": raw_output,
        "validated_output": validated_output,
        "mask_enforcement": mask_enforcement,
        "generation_metadata": {
            "used_design_capabilities": list(outcome.used_design_capabilities),
            "content_safety_attestation": outcome.content_safety_attestation,
            "geometry_preservation_attestation": outcome.geometry_preservation_attestation,
            "supports_hard_mask": outcome.supports_hard_mask,
            "deterministic_generation": outcome.deterministic_generation,
            "generation_backend": outcome.generation_backend,
        },
        "credentials_policy": {
            "source": "environment_or_secure_config" if outcome.generation_backend == "configured_command" else "none",
            "persisted": False, "logged": False,
        },
        "warnings": _issues(outcome.warnings),
        "errors": [*_issues(outcome.errors), *(extra_errors or [])],
    }
    validate_schema(result, "image-provider-result.schema.json")
    return result


def _masked_difference(first: Image.Image, second: Image.Image, mask: Image.Image) -> bool:
    difference = ImageChops.difference(first.convert("RGB"), second.convert("RGB"))
    selected = Image.new("RGB", first.size, (0, 0, 0))
    selected.paste(difference, (0, 0), mask)
    return selected.getbbox() is not None


def _raw_validation(
    outcome: StyleProviderOutcome, request: Mapping[str, Any], layers: Mapping[str, Path],
    output_dir: Path,
) -> tuple[dict[str, Any], str]:
    output_dir = output_dir.resolve()
    if outcome.raw_output_path is None or not outcome.raw_output_path.is_file():
        raise VisualStyleValidationError("Provider reported generated without a PNG")
    raw_path = outcome.raw_output_path.resolve()
    if raw_path.parent != output_dir:
        raise VisualStyleValidationError("Provider output path escaped the pipeline output directory")
    raw_info = read_png(raw_path)
    expected = (request["canvas"]["width_px"], request["canvas"]["height_px"])
    if (raw_info["width_px"], raw_info["height_px"]) != expected:
        raise VisualStyleValidationError("Provider output dimensions differ from the Canvas")
    if not outcome.content_safety_attestation:
        raise VisualStyleValidationError("Provider did not attest that it generated no text, numbers, logos, figures, or tables")
    if not outcome.geometry_preservation_attestation:
        raise VisualStyleValidationError("Provider did not attest that panel and content geometry was preserved")
    used = set(outcome.used_design_capabilities)
    allowed = set(request["design_request"]["allowed_design_capabilities"])
    if not used or not used <= allowed:
        raise VisualStyleValidationError("Provider used undeclared or empty design capabilities")
    raw_hash = file_sha256(raw_path)
    disallowed_hashes = {file_sha256(layers["style_base"])}
    scaffold = V0_OUTPUT_ROOT / f"{request['paper']}/poster_style_scaffold.png"
    if scaffold.is_file():
        disallowed_hashes.add(file_sha256(scaffold))
    if raw_hash in disallowed_hashes:
        raise VisualStyleValidationError("Provider returned the style base or safe Scaffold instead of a generated background")

    base = Image.open(layers["style_base"]).convert("RGB")
    raw = Image.open(raw_path).convert("RGB")
    editable = Image.open(layers["editable_style_mask"]).convert("L")
    protected = Image.open(layers["protected_content_mask"]).convert("L")
    if not _masked_difference(raw, base, editable):
        raise VisualStyleValidationError("Provider made no visible change inside the editable mask")
    native = not _masked_difference(raw, base, protected)
    enforced = Image.composite(raw, base, editable)
    styled_path = output_dir / "styled_background_conservative.png"
    _save_png_atomic(enforced, styled_path)
    if _masked_difference(Image.open(styled_path).convert("RGB"), base, protected):
        raise VisualStyleValidationError("Hard mask enforcement did not restore protected style pixels")
    mask_enforcement = "native_hard_mask_verified" if native and outcome.supports_hard_mask else "post_generation_composite"
    return _output_record(raw_path), mask_enforcement


def _region_hash(image: Image.Image, box: tuple[int, int, int, int]) -> str:
    return hashlib.sha256(image.convert("RGB").crop(box).tobytes()).hexdigest()


def _compose_and_validate(
    *, bundle: Mapping[str, Any], layers: Mapping[str, Path], output_dir: Path,
    content_overlay_manifest_path: Path, provider_result_path: Path,
    mask_enforcement: str, protected_regions_path: Path,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    if not provider_result_path.is_file() or mask_enforcement not in {
        "native_hard_mask_verified", "post_generation_composite"
    }:
        raise VisualStyleValidationError("Composition requires a validated Provider result and enforced mask")
    styled_path = output_dir / "styled_background_conservative.png"
    final_path = output_dir / "conservative_content_locked_mockup.png"
    style = Image.open(styled_path).convert("RGBA")
    overlay = Image.open(layers["exact_content_overlay"]).convert("RGBA")
    reference = Image.open(layers["content_locked_reference"]).convert("RGB")
    protected = Image.open(layers["protected_content_mask"]).convert("L")
    if any(image.size != style.size for image in (overlay, reference, protected)):
        raise VisualStyleValidationError("Composition layer dimensions differ")
    final = Image.alpha_composite(style, overlay)
    _save_png_atomic(final, final_path)
    repeat_path = output_dir / ".conservative_content_locked_mockup.repeat.png"
    _save_png_atomic(Image.alpha_composite(style, overlay), repeat_path)
    deterministic = file_sha256(final_path) == file_sha256(repeat_path)
    repeat_path.unlink()
    if not deterministic:
        raise VisualStyleValidationError("Content-locked composition is not byte-deterministic")
    if _masked_difference(Image.open(final_path).convert("RGB"), reference, protected):
        raise VisualStyleValidationError("Protected pixels changed during content composition")

    protected_regions = load_json_object(protected_regions_path)
    canvas = bundle["documents"]["layout"]["canvas"]
    asset_checks = []
    for asset in protected_regions["scientific_assets"]:
        box = _bbox_pixels(
            asset["bbox"], canvas_width=canvas["width"], canvas_height=canvas["height"],
            width_px=final.width, height_px=final.height,
        )
        reference_hash = _region_hash(reference, box)
        final_hash = _region_hash(final, box)
        if reference_hash != final_hash:
            raise VisualStyleValidationError(f"Scientific asset pixels changed: {asset['source_id']}")
        asset_checks.append({
            "source_id": asset["source_id"], "reference_region_sha256": reference_hash,
            "mockup_region_sha256": final_hash, "exact": True,
        })

    composition = {
        "artifact_type": "paper2poster.experimental.mockup_composition_manifest",
        "schema_version": "0.1.0", "profile": PROFILE_ID,
        "document_id": bundle["document_id"], "status": "composed",
        "source_bundle_sha256": bundle["source_bundle_sha256"],
        "content_overlay_manifest_sha256": file_sha256(content_overlay_manifest_path),
        "compositions": [{
            "variant": "conservative",
            "inputs": [
                {**_output_record(styled_path), "role": "styled_background"},
                {**_output_record(layers["style_base"]), "role": "style_base"},
                {**_output_record(layers["editable_style_mask"]), "role": "editable_style_mask"},
                {**_output_record(layers["exact_content_overlay"]), "role": "exact_content_overlay"},
                {**_output_record(layers["content_locked_reference"]), "role": "content_locked_reference"},
            ],
            "output": {**_output_record(final_path), "role": "content_locked_mockup"},
            "rules": {
                "background_clipped_to_editable_mask": True, "protected_base_restored": True,
                "overlay_position_changed": False, "overlay_scaled": False,
                "overlay_filtered": False, "overlay_alpha_changed": False,
            },
            "warnings": [],
        }],
        "hash_chain_boundary": {
            "design_reference_only": True, "final_poster_eligible": False,
            "scientific_content_hash_chain_member": False,
        },
    }
    validate_schema(composition, "mockup-composition-manifest.schema.json")
    write_artifact(output_dir / "mockup_composition_manifest.json", composition)
    return composition, asset_checks


def _write_overlay_manifest(
    *, bundle: Mapping[str, Any], source_manifest_path: Path,
    layers: Mapping[str, Path], output_dir: Path,
) -> Path:
    manifest = {
        "artifact_type": "paper2poster.experimental.visual_style_content_overlay_manifest",
        "schema_version": PIPELINE_SCHEMA_VERSION, "profile": PROFILE_ID,
        "document_id": bundle["document_id"], "status": "generated",
        "source_bundle_sha256": bundle["source_bundle_sha256"],
        "source_content_overlay_manifest": {
            "path": relative_path(source_manifest_path), "sha256": file_sha256(source_manifest_path),
        },
        "layers": [_image_record(role, layers[role]) for role in (
            "style_base", "editable_style_mask", "protected_content_mask",
            "content_locked_reference", "exact_content_overlay",
        )],
        "checks": {
            "input_hashes_verified": True, "canvas_dimensions_equal": True,
            "overlay_alpha_equals_protected_mask": True,
            "all_text_and_numbers_protected": True, "all_scientific_assets_protected": True,
        },
        "hash_chain_boundary": {
            "design_reference_only": True, "final_poster_eligible": False,
            "scientific_content_hash_chain_member": False, "module1_to_4_modified": False,
        },
    }
    validate_schema(manifest, "visual-style-content-overlay-manifest.schema.json")
    path = output_dir / "content_overlay_manifest.json"
    write_artifact(path, manifest)
    return path


def _write_failure_report(
    *, bundle: Mapping[str, Any], request_path: Path, result_path: Path,
    status: str, errors: list[dict[str, str]], output_dir: Path,
) -> None:
    report = {
        "artifact_type": "paper2poster.experimental.visual_style_validation_report",
        "schema_version": PIPELINE_SCHEMA_VERSION, "profile": PROFILE_ID,
        "document_id": bundle["document_id"], "variant": "conservative",
        "status": status, "valid": False,
        "source_bundle_sha256": bundle["source_bundle_sha256"],
        "visual_style_request_sha256": file_sha256(request_path),
        "image_provider_result_sha256": file_sha256(result_path),
        "composition_manifest_sha256": None,
        "checks": {
            "source_bundle_hash_verified": True, "module4_validation_passed": True,
            "prepared_layer_hashes_verified": True, "request_schema_valid": True,
            "provider_generated": False, "provider_content_safety_attested": False,
            "hard_mask_enforced": False, "composition_completed": False,
        },
        "scientific_asset_region_checks": [], "warnings": [], "errors": errors,
        "phase_boundary": {
            "design_reference_only": True, "final_poster_eligible": False,
            "scientific_content_hash_chain_member": False, "final_svg_modified": False,
            "mockup_interpreter_started": False, "revision_plan_started": False,
            "refinement_loop_started": False,
        },
    }
    validate_schema(report, "visual-style-validation-report.schema.json")
    write_artifact(output_dir / "visual_style_validation_report.json", report)
    summary = f"""# Conservative Visual Style Pipeline

- Status: `{status}`
- Provider generation did not produce a validated background.
- No content-locked mockup was composed.
- Final SVG and Module 1–4 artifacts were not modified.
- Mockup Interpreter, Revision Plan, and Refinement Loop were not started.

Errors:
""" + "".join(f"\n- `{item['code']}`: {item['message']}" for item in errors) + "\n"
    write_text_atomic(output_dir / "conservative_visual_style_summary.md", summary)


def run_pipeline(
    *, paper: str = "react", variant: str = "conservative",
    provider_name: str = "configured", output_dir: Path | None = None,
    provider: ImageStyleProvider | None = None,
) -> str:
    if paper not in PAPER_RESOLVERS:
        raise VisualDesignV0Error(f"V0 has no accepted artifact resolver for paper: {paper}")
    if variant not in VARIANTS:
        raise VisualDesignV0Error("V0 currently supports only the conservative variant")
    output_dir = _safe_output_dir(output_dir or (V0_OUTPUT_ROOT / paper / variant))
    _clear_pipeline_outputs(output_dir)
    bundle = load_react_bundle(PAPER_RESOLVERS[paper]())
    source_manifest_path, _source_manifest, layers = _load_content_layers(bundle)
    resolved_name, resolved_provider = resolve_provider(provider_name) if provider is None else (provider_name, provider)
    provider_object = resolved_provider
    provider_id = getattr(getattr(provider_object, "config", None), "get", lambda *_: None)("provider_id")
    if provider_id is None and provider_name == "unavailable":
        provider_id = "paper2poster.unavailable"
    request = _build_request(
        paper=paper, variant=variant, provider_name=provider_name,
        provider_id=provider_id, bundle=bundle,
        layer_manifest_path=source_manifest_path, layers=layers,
    )
    request_path = output_dir / "visual_style_request.json"
    write_artifact(request_path, request)
    verify_request_inputs(request)
    overlay_manifest_path = _write_overlay_manifest(
        bundle=bundle, source_manifest_path=source_manifest_path,
        layers=layers, output_dir=output_dir,
    )
    raw_path = output_dir / "provider_raw_background_conservative.png"
    provider_request = StyleProviderRequest(
        request=request, request_path=request_path,
        style_base_path=layers["style_base"], editable_mask_path=layers["editable_style_mask"],
        protected_mask_path=layers["protected_content_mask"],
        content_reference_path=layers["content_locked_reference"], output_path=raw_path,
    )
    try:
        outcome = provider_object.generate_styled_background(provider_request)
    except Exception as exc:
        outcome = StyleProviderOutcome(
            status="generation_failed", provider_id=provider_id or resolved_name,
            provider_version="unknown", model_id="unknown", model_version="unknown",
            generation_backend="configured_command" if resolved_name == "command" else "local_procedural",
            errors=({"code": "PROVIDER_EXCEPTION", "message": f"Provider failed with {type(exc).__name__}."},),
        )

    request_sha = file_sha256(request_path)
    result_path = output_dir / "image_provider_result.json"
    if outcome.status != "generated":
        if raw_path.is_file():
            raw_path.unlink()
        result = _provider_result(bundle, request_sha, outcome)
        write_artifact(result_path, result)
        _write_failure_report(
            bundle=bundle, request_path=request_path, result_path=result_path,
            status=outcome.status, errors=result["errors"], output_dir=output_dir,
        )
        return outcome.status

    raw_record: dict[str, Any] | None = None
    try:
        if outcome.raw_output_path is not None and outcome.raw_output_path.is_file():
            raw_record = _output_record(outcome.raw_output_path)
        raw_record, enforcement = _raw_validation(outcome, request, layers, output_dir)
    except (VisualDesignV0Error, OSError) as exc:
        failed = _provider_result(
            bundle, request_sha, outcome, status="validation_failed",
            raw_output=raw_record, extra_errors=[{"code": "PROVIDER_OUTPUT_VALIDATION_FAILED", "message": str(exc)}],
        )
        write_artifact(result_path, failed)
        _write_failure_report(
            bundle=bundle, request_path=request_path, result_path=result_path,
            status="validation_failed", errors=failed["errors"], output_dir=output_dir,
        )
        return "validation_failed"

    styled_path = output_dir / "styled_background_conservative.png"
    result = _provider_result(
        bundle, request_sha, outcome, raw_output=raw_record,
        validated_output=_output_record(styled_path), mask_enforcement=enforcement,
    )
    write_artifact(result_path, result)
    try:
        protected_regions_path = V0_OUTPUT_ROOT / f"{paper}/protected_regions.json"
        composition, asset_checks = _compose_and_validate(
            bundle=bundle, layers=layers, output_dir=output_dir,
            content_overlay_manifest_path=overlay_manifest_path,
            provider_result_path=result_path, mask_enforcement=enforcement,
            protected_regions_path=protected_regions_path,
        )
    except (VisualDesignV0Error, OSError) as exc:
        failed = _provider_result(
            bundle, request_sha, outcome, status="validation_failed", raw_output=raw_record,
            extra_errors=[{"code": "MOCKUP_COMPOSITION_VALIDATION_FAILED", "message": str(exc)}],
        )
        write_artifact(result_path, failed)
        for name in ("styled_background_conservative.png", "conservative_content_locked_mockup.png", "mockup_composition_manifest.json"):
            path = output_dir / name
            if path.is_file():
                path.unlink()
        _write_failure_report(
            bundle=bundle, request_path=request_path, result_path=result_path,
            status="validation_failed", errors=failed["errors"], output_dir=output_dir,
        )
        return "validation_failed"

    composition_path = output_dir / "mockup_composition_manifest.json"
    report = {
        "artifact_type": "paper2poster.experimental.visual_style_validation_report",
        "schema_version": PIPELINE_SCHEMA_VERSION, "profile": PROFILE_ID,
        "document_id": bundle["document_id"], "variant": variant,
        "status": "generated", "valid": True,
        "source_bundle_sha256": bundle["source_bundle_sha256"],
        "visual_style_request_sha256": request_sha,
        "image_provider_result_sha256": file_sha256(result_path),
        "composition_manifest_sha256": file_sha256(composition_path),
        "checks": {
            "source_bundle_hash_verified": True, "module4_validation_passed": True,
            "prepared_layer_hashes_verified": True, "request_schema_valid": True,
            "provider_generated": True, "provider_content_safety_attested": True,
            "provider_geometry_preservation_attested": True,
            "provider_capabilities_allowlisted": True,
            "png_signature_and_dimensions_valid": True,
            "fake_scaffold_rejected": True, "hard_mask_enforced": True,
            "protected_style_pixels_restored": True,
            "exact_content_overlay_unchanged": True,
            "all_protected_pixels_from_formal_artifact": True,
            "all_scientific_asset_regions_exact": True,
            "deterministic_composition": True,
            "credentials_not_persisted_or_logged": True,
            "content_locked_mockup_is_design_reference_only": True,
            "final_svg_unchanged": True,
        },
        "scientific_asset_region_checks": asset_checks,
        "warnings": _issues(outcome.warnings), "errors": [],
        "phase_boundary": {
            "design_reference_only": True, "final_poster_eligible": False,
            "scientific_content_hash_chain_member": False, "final_svg_modified": False,
            "mockup_interpreter_started": False, "revision_plan_started": False,
            "refinement_loop_started": False,
        },
    }
    validate_schema(report, "visual-style-validation-report.schema.json")
    write_artifact(output_dir / "visual_style_validation_report.json", report)
    summary = f"""# Conservative Visual Style Pipeline

- Status: `generated`
- Provider: `{result['provider']['id']}` `{result['provider']['version']}`
- Model: `{result['model']['id']}` `{result['model']['version']}`
- Mask enforcement: `{enforcement}`
- Styled background: `{relative_path(styled_path)}`
- Content-locked mockup: `{relative_path(output_dir / 'conservative_content_locked_mockup.png')}`
- Composition deterministic: `true`
- Exact content, numbers, and scientific assets remain sourced from accepted Module 4 artifacts.
- Final SVG and Module 1–4 artifacts were not modified.
- Mockup Interpreter, Revision Plan, and Refinement Loop were not started.
"""
    write_text_atomic(output_dir / "conservative_visual_style_summary.md", summary)
    return "generated"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paper", choices=sorted(PAPER_RESOLVERS), required=True)
    parser.add_argument("--variant", choices=VARIANTS, required=True)
    parser.add_argument("--provider", default="configured")
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args(argv)
    try:
        status = run_pipeline(
            paper=args.paper, variant=args.variant, provider_name=args.provider,
            output_dir=args.output_dir,
        )
        print(json.dumps({"status": status, "output_dir": str((args.output_dir or DEFAULT_OUTPUT).resolve())}))
        return 0 if status == "generated" else 3
    except VisualDesignV0Error as exc:
        print(f"Visual Style Pipeline error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
