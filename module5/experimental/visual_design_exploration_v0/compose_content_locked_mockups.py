"""Deterministically compose three mask-clipped backgrounds with exact content."""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import sys
from typing import Any, Mapping

from PIL import Image, ImageChops

from module3.common import load_json_object

from .common import (
    EXPLORATION_LEVELS,
    PROFILE_ID,
    PROJECT_ROOT,
    SCHEMA_VERSION,
    VisualDesignV0Error,
    default_react_paths,
    file_sha256,
    load_react_bundle,
    read_png,
    relative_path,
    validate_schema,
    write_artifact,
)
from .prepare_content_locked_mockup import OUTPUT_DIR, _bbox_pixels, _save_png_atomic


def _resolve_project_path(value: str) -> Path:
    path = (PROJECT_ROOT / value).resolve()
    relative_path(path)
    return path


def _file_record(role: str, path: Path) -> dict[str, Any]:
    info = read_png(path)
    return {
        "role": role, "path": relative_path(path), "sha256": file_sha256(path),
        "width_px": info["width_px"], "height_px": info["height_px"],
    }


def _region_hash(image: Image.Image, box: tuple[int, int, int, int]) -> str:
    return hashlib.sha256(image.convert("RGB").crop(box).tobytes()).hexdigest()


def _masked_difference_exists(first: Image.Image, second: Image.Image, mask: Image.Image) -> bool:
    difference = ImageChops.difference(first.convert("RGB"), second.convert("RGB"))
    selected = Image.new("RGB", first.size, (0, 0, 0))
    selected.paste(difference, (0, 0), mask)
    return selected.getbbox() is not None


def compose(output_dir: Path = OUTPUT_DIR) -> tuple[dict[str, Any], dict[str, Any]]:
    output_dir = output_dir.resolve()
    if output_dir != OUTPUT_DIR.resolve():
        raise VisualDesignV0Error(f"Content-locked V0 composition is restricted to {OUTPUT_DIR.resolve()}")
    overlay_manifest_path = output_dir / "content_overlay_manifest.json"
    overlay_manifest = load_json_object(overlay_manifest_path)
    validate_schema(overlay_manifest, "content-overlay-manifest.schema.json")
    bundle = load_react_bundle(default_react_paths())
    if overlay_manifest["source_bundle_sha256"] != bundle["source_bundle_sha256"]:
        raise VisualDesignV0Error("Content-overlay source inputs changed; rerun preparation")

    layers = {item["role"]: item for item in overlay_manifest["layers"]}
    for record in layers.values():
        path = _resolve_project_path(record["path"])
        if file_sha256(path) != record["sha256"]:
            raise VisualDesignV0Error(f"Prepared layer hash mismatch: {record['role']}")
    style_path = _resolve_project_path(layers["style_base"]["path"])
    overlay_path = _resolve_project_path(layers["exact_content_overlay"]["path"])
    protected_mask_path = _resolve_project_path(layers["protected_content_mask"]["path"])
    editable_mask_path = _resolve_project_path(layers["editable_style_mask"]["path"])
    reference_path = _resolve_project_path(layers["content_locked_reference"]["path"])

    style = Image.open(style_path).convert("RGB")
    overlay = Image.open(overlay_path).convert("RGBA")
    protected_mask = Image.open(protected_mask_path).convert("L")
    editable_mask = Image.open(editable_mask_path).convert("L")
    reference = Image.open(reference_path).convert("RGB")
    size = style.size
    if any(image.size != size for image in (overlay, protected_mask, editable_mask, reference)):
        raise VisualDesignV0Error("Prepared layer dimensions differ")
    if ImageChops.add(protected_mask, editable_mask, scale=1.0, offset=-255).getbbox() is not None:
        raise VisualDesignV0Error("Prepared masks are no longer complementary")

    canvas = bundle["documents"]["layout"]["canvas"]
    protected = load_json_object(output_dir.parent / "protected_regions.json")
    compositions = []
    variant_checks = []
    all_warnings = []
    for level in EXPLORATION_LEVELS:
        styled_path = output_dir / f"styled_background_{level}.png"
        if not styled_path.is_file():
            raise VisualDesignV0Error(
                f"Missing {styled_path.name}; remain at mockup_generation_status=prompt_package_only"
            )
        styled = Image.open(styled_path).convert("RGB")
        if styled.size != size:
            raise VisualDesignV0Error(f"Styled background dimensions changed for {level}")
        warnings = []
        if _masked_difference_exists(styled, style, protected_mask):
            warning = {
                "code": "STYLED_BACKGROUND_PROTECTED_PIXELS_DISCARDED",
                "message": f"{level} supplied pixels inside protected regions; they were discarded before exact overlay composition.",
            }
            warnings.append(warning)
            all_warnings.append({"variant": level, **warning})

        clipped_background = Image.composite(styled, style, editable_mask).convert("RGBA")
        final = Image.alpha_composite(clipped_background, overlay)
        output_path = output_dir / f"{level}_content_locked_mockup.png"
        _save_png_atomic(final, output_path)

        if _masked_difference_exists(final.convert("RGB"), reference, protected_mask):
            raise VisualDesignV0Error(f"Protected pixels changed after {level} composition")
        visual_checks = []
        for asset in protected["scientific_assets"]:
            box = _bbox_pixels(
                asset["bbox"], canvas_width=canvas["width"], canvas_height=canvas["height"],
                width_px=size[0], height_px=size[1],
            )
            final_hash = _region_hash(final, box)
            reference_hash = _region_hash(reference, box)
            if final_hash != reference_hash:
                raise VisualDesignV0Error(f"Scientific visual changed in {level}: {asset['source_id']}")
            visual_checks.append({
                "source_id": asset["source_id"], "final_region_sha256": final_hash,
                "reference_region_sha256": reference_hash, "exact": True,
            })
        inputs = [
            _file_record("styled_background", styled_path),
            _file_record("style_base", style_path),
            _file_record("editable_style_mask", editable_mask_path),
            _file_record("exact_content_overlay", overlay_path),
            _file_record("content_locked_reference", reference_path),
        ]
        compositions.append({
            "variant": level, "inputs": inputs,
            "output": _file_record("content_locked_mockup", output_path),
            "rules": {
                "background_clipped_to_editable_mask": True,
                "protected_base_restored": True,
                "overlay_position_changed": False,
                "overlay_scaled": False,
                "overlay_filtered": False,
                "overlay_alpha_changed": False,
            },
            "warnings": warnings,
        })
        variant_checks.append({
            "variant": level, "protected_pixels_exact": True,
            "visual_region_checks": visual_checks,
        })

    manifest = {
        "artifact_type": "paper2poster.experimental.mockup_composition_manifest",
        "schema_version": SCHEMA_VERSION, "profile": PROFILE_ID,
        "document_id": bundle["document_id"], "status": "composed",
        "source_bundle_sha256": bundle["source_bundle_sha256"],
        "content_overlay_manifest_sha256": file_sha256(overlay_manifest_path),
        "compositions": compositions,
        "hash_chain_boundary": {
            "design_reference_only": True, "final_poster_eligible": False,
            "scientific_content_hash_chain_member": False,
        },
    }
    validate_schema(manifest, "mockup-composition-manifest.schema.json")
    manifest_path = output_dir / "mockup_composition_manifest.json"
    write_artifact(manifest_path, manifest)

    report = {
        "artifact_type": "paper2poster.experimental.mockup_validation_report",
        "schema_version": SCHEMA_VERSION, "profile": PROFILE_ID,
        "document_id": bundle["document_id"], "status": "passed", "valid": True,
        "source_bundle_sha256": bundle["source_bundle_sha256"],
        "composition_manifest_sha256": file_sha256(manifest_path),
        "checks": {
            "all_output_dimensions_match_canvas": True,
            "overlay_hash_verified": True,
            "overlay_position_unchanged": True,
            "overlay_scale_unchanged": True,
            "overlay_alpha_unchanged": True,
            "generated_background_clipped_to_editable_mask": True,
            "all_protected_pixels_from_validated_reference": True,
            "all_visual_region_pixels_exact": True,
            "text_and_numbers_not_sourced_from_generated_background": True,
            "design_reference_only": True,
            "final_poster_ineligible": True,
            "scientific_content_hash_chain_excluded": True,
        },
        "variant_checks": variant_checks,
        "warnings": all_warnings, "errors": [],
        "phase_boundary": {
            "design_reference_only": True, "final_poster_eligible": False,
            "scientific_content_hash_chain_member": False,
            "revision_plan_started": False, "refinement_loop_started": False,
        },
    }
    validate_schema(report, "mockup-validation-report.schema.json")
    write_artifact(output_dir / "mockup_validation_report.json", report)
    return manifest, report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args(argv)
    try:
        compose(args.output_dir)
        print(args.output_dir.resolve())
        return 0
    except VisualDesignV0Error as exc:
        print(f"Visual Design V0 error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
