"""Primary full-poster generative visual-design exploration workflow.

The accepted high-resolution poster preview is the primary model input.  The
workflow produces three design references, stops for human selection, and
never reads scientific content back from a mockup or changes Module 1-4.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import sys
from typing import Any, Mapping, Sequence

from PIL import Image

from module3.common import load_json_object, write_text_atomic

from .common import (
    PROFILE_ID, PROJECT_ROOT, V0_OUTPUT_ROOT, VisualDesignV0Error,
    default_react_paths, file_sha256, load_react_bundle, read_png,
    relative_path, validate_schema, write_artifact,
)
from .image_style_provider import (
    FULL_POSTER_CONFIG_PATH, FULL_POSTER_VARIANTS,
    ConfiguredFullPosterProvider, FullPosterProviderOutcome,
    full_poster_provider_metadata,
)


CAPABILITIES_PATH = Path(__file__).resolve().parent / "full_poster_design_capabilities.json"
DEFAULT_OUTPUT = V0_OUTPUT_ROOT / "react/generative-mockups-v1"
SCHEMA_VERSION = "1.0.0"
DELIVERABLES = (
    "design_capabilities.json", "visual_design_request.json", "image_generation_provider_result.json",
    "mockup_refined_academic.png", "mockup_editorial_scientific.png", "mockup_modern_conference.png",
    "mockup_validation_report.json", "human_selection.md", "full_poster_mockup_summary.md",
)


def _safe_output(path: Path) -> Path:
    result = path.resolve()
    if V0_OUTPUT_ROOT.resolve() not in result.parents:
        raise VisualDesignV0Error("Full-poster mockups must remain below the Module 5 evaluation root")
    result.mkdir(parents=True, exist_ok=True)
    return result


def _file(path: Path) -> dict[str, str]:
    return {"path": relative_path(path), "sha256": file_sha256(path)}


def _image(path: Path) -> dict[str, Any]:
    info = read_png(path)
    return {**_file(path), "width_px": info["width_px"], "height_px": info["height_px"], "aspect_ratio": info["aspect_ratio"]}


def _hierarchy(bundle: Mapping[str, Any]) -> dict[str, Any]:
    sections = bundle["documents"]["content"]["macro_sections"]
    return {
        "macro_section_count": len(sections),
        "macro_sections": [
            {
                "display_title": section["display_title"],
                "subsection_titles": [subsection["display_title"] for subsection in section["subsections"]],
            }
            for section in sections
        ],
        "hierarchy_levels": ["poster_title", "authors", "macro_section", "subsection", "primitive"],
        "reading_direction": "left_to_right",
        "central_hero_required": True,
    }


def _variant_prompt(variant: str, summary: str) -> tuple[list[str], str]:
    common = f"""Use case: productivity-visual
Asset type: full academic conference poster visual-design mockup
Primary request: Redesign the complete supplied poster preview as a coherent visual mockup for an Agent / method / interactive reasoning system paper.
Reference role: The supplied high-resolution poster preview is the primary visual and density reference. Preserve its A0 landscape intent, broad left-to-right reading flow, section coverage, and central method-figure prominence, but explore a materially new visual design.
Story context: {summary}
Content policy: This is a design reference, not a scientific source. Text, numbers, authors, citations, and figure internals do not need to be correct. Do not spend effort reproducing readable copy or scientifically accurate figures. Use the reference only to understand density, hierarchy, and content roles.
Design goals: strong academic hierarchy, clear reading path, intentional whitespace, prominent central method story, visible evidence/results, coherent comparison and takeaway treatments, and fewer repetitive dashboard-like boxes.
Constraints: full-poster composition; no photographic scene; no 3D poster mockup in a room; no hands, walls, frames, or perspective distortion; no watermark; no unrelated illustrations; no corporate dashboard aesthetic. Keep the output flat and front-facing so its visual ideas can later be interpreted into SVG contracts.
"""
    directions = {
        "refined_academic": [
            "restrained scholarly blue palette", "precise typographic hierarchy",
            "calm white-space rhythm", "subtle surfaces and rules", "central method emphasis",
        ],
        "editorial_scientific": [
            "scientific magazine editorial rhythm", "asymmetric but legible emphasis",
            "strong section pacing", "selective color fields", "evidence-led visual storytelling",
        ],
        "modern_conference": [
            "contemporary conference identity", "confident blue-to-cyan accent system",
            "bold hero framing", "clean modular grouping without dashboard repetition",
            "subtle geometric navigation cues",
        ],
    }[variant]
    prompt = common + "Design direction: " + "; ".join(directions) + ".\n"
    return directions, prompt


def prepare_request(*, output_dir: Path = DEFAULT_OUTPUT, provider_name: str = "configured") -> Path:
    output_dir = _safe_output(output_dir)
    bundle = load_react_bundle(default_react_paths())
    capabilities = load_json_object(CAPABILITIES_PATH)
    validate_schema(capabilities, "full-poster-design-capabilities.schema.json")
    resolved_name, provider = full_poster_provider_metadata(provider_name)
    capabilities_output = output_dir / "design_capabilities.json"
    write_artifact(capabilities_output, capabilities)
    preview = bundle["paths"].highres_preview
    locked = bundle["locked_identity"]
    variants = []
    for variant in FULL_POSTER_VARIANTS:
        direction, prompt = _variant_prompt(variant, locked["narrative_summary"])
        variants.append({"variant": variant, "design_direction": direction, "prompt": prompt})
    request = {
        "artifact_type": "paper2poster.experimental.full_poster_visual_design_request",
        "schema_version": SCHEMA_VERSION, "profile": PROFILE_ID,
        "document_id": bundle["document_id"], "source_bundle_sha256": bundle["source_bundle_sha256"],
        "primary_visual_input": _image(preview),
        "context": {
            "paper_type": locked["paper_type"], "story_archetype": locked["story_archetype"],
            "narrative_summary": locked["narrative_summary"], "template_id": locked["template_id"],
            "visual_hierarchy": _hierarchy(bundle), "hero_and_evidence_roles": locked["hero_and_evidence_roles"],
        },
        "design_capabilities": _file(capabilities_output),
        "provider": {
            "requested_name": resolved_name, "provider_type": provider["provider_type"],
            "provider_id": provider["provider_id"], "provider_version": provider["provider_version"],
            "model_id": provider["model_id"], "model_version": provider["model_version"],
            "invocation_mode": provider["invocation_mode"],
        },
        "variants": variants,
        "content_boundary": {"text_accuracy_required": False, "figure_accuracy_required": False, "ocr_mockup": False, "copy_mockup_content": False, "mockup_is_content_source": False},
        "workflow_boundary": {"human_selection_required": True, "mockup_interpreter_started": False, "revision_plan_started": False, "final_svg_modified": False, "refinement_loop_started": False},
    }
    validate_schema(request, "full-poster-visual-design-request.schema.json")
    request_path = output_dir / "visual_design_request.json"
    write_artifact(request_path, request)
    return request_path


def _provider_record(request: Mapping[str, Any]) -> dict[str, Any]:
    return {key: request["provider"][key] for key in ("provider_type", "provider_id", "provider_version", "model_id", "model_version", "invocation_mode")}


def _write_provider_result(request: Mapping[str, Any], request_path: Path, outcome: FullPosterProviderOutcome, output_records: list[dict[str, Any]], output_dir: Path) -> Path:
    result = {
        "artifact_type": "paper2poster.experimental.full_poster_provider_result", "schema_version": SCHEMA_VERSION,
        "profile": PROFILE_ID, "document_id": request["document_id"], "status": outcome.status,
        "request_sha256": file_sha256(request_path), "provider": _provider_record(request),
        "outputs": output_records, "warnings": list(outcome.warnings), "errors": list(outcome.errors),
        "boundary": {"design_reference_only": True, "human_selection_required": True, "final_svg_modified": False, "mockup_interpreter_started": False, "refinement_loop_started": False},
    }
    validate_schema(result, "full-poster-provider-result.schema.json")
    path = output_dir / "image_generation_provider_result.json"
    write_artifact(path, result)
    return path


def _validation(request: Mapping[str, Any], provider_result_path: Path, records: list[dict[str, Any]], output_dir: Path, *, status: str) -> Path:
    source = request["primary_visual_input"]
    source_ratio = float(source["aspect_ratio"])
    variant_checks = []
    hashes = {record["sha256"] for record in records}
    for record in records:
        variant_checks.append({
            "variant": record["variant"], "png_valid": True,
            "dimensions_valid": record["width_px"] >= 512 and record["height_px"] >= 512,
            "aspect_ratio_compatible": abs(float(record["aspect_ratio"]) - source_ratio) <= 0.12,
            "not_source_copy": record["sha256"] != source["sha256"],
            "not_deterministic_baseline": request["provider"]["provider_type"] == "generative_visual_design_provider",
        })
    passed = status == "generated" and len(records) == 3 and len(hashes) == 3 and all(all(check[key] for key in ("png_valid", "dimensions_valid", "aspect_ratio_compatible", "not_source_copy", "not_deterministic_baseline")) for check in variant_checks)
    report = {
        "artifact_type": "paper2poster.experimental.full_poster_mockup_validation", "schema_version": SCHEMA_VERSION,
        "profile": PROFILE_ID, "document_id": request["document_id"],
        "status": "passed" if passed else ("provider_unavailable" if status == "provider_unavailable" else "failed"),
        "valid": passed, "provider_result_sha256": file_sha256(provider_result_path),
        "checks": {
            "source_preview_hash_verified": file_sha256(PROJECT_ROOT / source["path"]) == source["sha256"],
            "provider_is_generative": request["provider"]["provider_type"] == "generative_visual_design_provider",
            "three_variants_present": len(records) == 3, "variant_hashes_distinct": len(hashes) == 3,
            "all_png_valid": all(item["png_valid"] for item in variant_checks),
            "all_dimensions_valid": all(item["dimensions_valid"] for item in variant_checks),
            "all_aspect_ratios_compatible": all(item["aspect_ratio_compatible"] for item in variant_checks),
            "no_source_copy": all(item["not_source_copy"] for item in variant_checks),
            "no_mockup_ocr": True, "mockups_not_content_source": True,
            "human_selection_pending": True, "final_svg_unchanged": True,
        },
        "variant_checks": variant_checks,
        "warnings": [{"code": "MOCKUP_CONTENT_NOT_AUTHORITATIVE", "message": "Text and scientific figure details in generated mockups are intentionally non-authoritative."}] if passed else [],
        "errors": [] if passed else [{"code": status.upper(), "message": "No complete validated generative mockup set is available."}],
        "boundary": {"design_reference_only": True, "scientific_content_source": False, "human_selection_required": True, "final_svg_modified": False, "mockup_interpreter_started": False, "revision_plan_started": False, "refinement_loop_started": False},
    }
    validate_schema(report, "full-poster-mockup-validation.schema.json")
    path = output_dir / "mockup_validation_report.json"; write_artifact(path, report)
    return path


def import_codex_outputs(*, output_dir: Path, refined_academic: Path, editorial_scientific: Path, modern_conference: Path) -> str:
    output_dir = _safe_output(output_dir)
    request_path = output_dir / "visual_design_request.json"
    if not request_path.is_file():
        raise VisualDesignV0Error("Run prepare before importing provider outputs")
    request = load_json_object(request_path); validate_schema(request, "full-poster-visual-design-request.schema.json")
    if request["provider"]["provider_type"] != "generative_visual_design_provider":
        raise VisualDesignV0Error("Deterministic baseline output cannot be imported as a generative mockup")
    source_hash_before = file_sha256(PROJECT_ROOT / request["primary_visual_input"]["path"])
    inputs = dict(zip(FULL_POSTER_VARIANTS, (refined_academic, editorial_scientific, modern_conference)))
    records = []
    for variant, source_path in inputs.items():
        if not source_path.is_file():
            raise VisualDesignV0Error(f"Generated provider output missing: {source_path}")
        info = read_png(source_path)
        target = output_dir / f"mockup_{variant}.png"
        if source_path.resolve() != target.resolve():
            shutil.copyfile(source_path, target)
        records.append({
            "variant": variant, "path": relative_path(target), "sha256": file_sha256(target),
            "width_px": info["width_px"], "height_px": info["height_px"],
            "aspect_ratio": info["aspect_ratio"], "source_preview_hash_unchanged": source_hash_before == file_sha256(PROJECT_ROOT / request["primary_visual_input"]["path"]),
        })
    outcome = FullPosterProviderOutcome(
        status="generated", provider_id=request["provider"]["provider_id"], provider_version=request["provider"]["provider_version"],
        model_id=request["provider"]["model_id"], model_version=request["provider"]["model_version"],
        invocation_mode="codex_builtin_tool", output_paths={variant: output_dir / f"mockup_{variant}.png" for variant in FULL_POSTER_VARIANTS},
    )
    provider_path = _write_provider_result(request, request_path, outcome, records, output_dir)
    report_path = _validation(request, provider_path, records, output_dir, status="generated")
    report = load_json_object(report_path)
    if not report["valid"]:
        return "validation_failed"
    selection = """# Human Mockup Selection

No option has been selected. Review the three full-poster design references:

- `refined_academic`: restrained scholarly refinement.
- `editorial_scientific`: stronger editorial pacing and evidence emphasis.
- `modern_conference`: contemporary conference identity and hero framing.

For each option, record: `select`, `reject`, or `needs_revision`, plus notes on
hierarchy, reading flow, hero emphasis, whitespace, section rhythm, and
implementability. Do not assess scientific text or figure correctness from a
mockup. After explicit human selection, Mockup Interpreter may analyze visual
features and build `visual_revision_plan.json`; until then it must not run.
"""
    write_text_atomic(output_dir / "human_selection.md", selection)
    summary = """# Full-poster Generative Mockups V1

- Status: `generated`; three mockups are available for human selection.
- Primary input: accepted high-resolution full poster preview.
- Provider type: `generative_visual_design_provider`.
- Mockups are visual references only; their text and scientific figures are non-authoritative.
- No OCR, content copying, Mockup Interpreter, Revision Plan, Refinement Loop, or final SVG modification was performed.
"""
    write_text_atomic(output_dir / "full_poster_mockup_summary.md", summary)
    return "generated"


def run_configured(*, output_dir: Path = DEFAULT_OUTPUT, provider_name: str = "configured-command") -> str:
    request_path = prepare_request(output_dir=output_dir, provider_name=provider_name)
    request = load_json_object(request_path)
    _, provider = full_poster_provider_metadata(provider_name)
    if provider["invocation_mode"] != "configured_command":
        outcome = FullPosterProviderOutcome(
            status="provider_unavailable",
            provider_id=provider["provider_id"],
            provider_version=provider["provider_version"],
            model_id=provider["model_id"],
            model_version=provider["model_version"],
            invocation_mode=provider["invocation_mode"],
            errors=({
                "code": "GEN_IMAGE_PROVIDER_REQUIRES_HOST_TOOL",
                "message": "The selected built-in image provider must be invoked by the Codex host; this Python CLI cannot invoke it directly.",
            },),
        )
    else:
        outcome = ConfiguredFullPosterProvider(provider).generate_full_poster_mockups(request_path, output_dir)
    if outcome.status != "generated":
        provider_path = _write_provider_result(request, request_path, outcome, [], output_dir)
        _validation(request, provider_path, [], output_dir, status=outcome.status)
        return outcome.status
    return import_codex_outputs(
        output_dir=output_dir,
        refined_academic=outcome.output_paths["refined_academic"],
        editorial_scientific=outcome.output_paths["editorial_scientific"],
        modern_conference=outcome.output_paths["modern_conference"],
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate three full-poster visual-design mockups")
    sub = parser.add_subparsers(dest="command", required=True)
    prepare = sub.add_parser("prepare"); prepare.add_argument("--provider", default="configured"); prepare.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    generate = sub.add_parser("generate"); generate.add_argument("--provider", default="configured-command"); generate.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    ingest = sub.add_parser("import-codex-results"); ingest.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT); ingest.add_argument("--refined-academic", type=Path, required=True); ingest.add_argument("--editorial-scientific", type=Path, required=True); ingest.add_argument("--modern-conference", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            path = prepare_request(output_dir=args.output_dir, provider_name=args.provider); print(path); return 0
        if args.command == "generate":
            status = run_configured(output_dir=args.output_dir, provider_name=args.provider)
        else:
            status = import_codex_outputs(output_dir=args.output_dir, refined_academic=args.refined_academic, editorial_scientific=args.editorial_scientific, modern_conference=args.modern_conference)
    except (VisualDesignV0Error, OSError, ValueError) as exc:
        print(f"full-poster-visual-design: {exc}", file=sys.stderr); return 2
    print(f"full-poster-visual-design: {status}")
    return 0 if status == "generated" else 2


if __name__ == "__main__":
    raise SystemExit(main())
