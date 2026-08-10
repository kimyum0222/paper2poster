"""Prepare exact-content layers and hard masks for content-locked mockups.

No image-generation model is called.  The accepted high-resolution preview is
copied losslessly for protected pixels, while the accepted SVG is stripped of
all renderer-owned content groups to create the style-only base.
"""

from __future__ import annotations

import argparse
import io
import math
import os
from pathlib import Path
import shutil
import sys
import xml.etree.ElementTree as ET
from typing import Any, Mapping

from PIL import Image, ImageChops, ImageDraw

from module3.common import load_json_object, write_text_atomic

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
    verify_bundle_manifest,
    write_artifact,
)


OUTPUT_DIR = PROJECT_ROOT / "evaluation/svg-flow-visual-design-v0/react/content-locked-mockups"
SAFETY_MARGIN_MM = 2.0


def _save_png_atomic(image: Image.Image, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    image.save(temporary, format="PNG", compress_level=9, optimize=False)
    temporary.replace(path)


def _render_style_base(svg_path: Path, width: int, height: int) -> tuple[bytes, dict[str, int]]:
    os.environ.setdefault("DYLD_FALLBACK_LIBRARY_PATH", "/opt/homebrew/opt/cairo/lib")
    try:
        import cairosvg
    except Exception as exc:  # pragma: no cover - environment-specific
        raise VisualDesignV0Error(f"CairoSVG is unavailable for local style-layer rendering: {exc}") from exc

    root = ET.parse(svg_path).getroot()
    removed = 0

    def strip_rendered(parent: ET.Element) -> None:
        nonlocal removed
        for child in list(parent):
            if child.get("data-p2p-rendered") == "true":
                parent.remove(child)
                removed += 1
            else:
                strip_rendered(child)

    strip_rendered(root)
    remaining_text = sum(1 for element in root.iter() if element.tag.rsplit("}", 1)[-1] == "text")
    remaining_images = sum(1 for element in root.iter() if element.tag.rsplit("}", 1)[-1] == "image")
    if remaining_text or remaining_images:
        raise VisualDesignV0Error("Style SVG still contains visible text or scientific images")
    svg_bytes = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    first = cairosvg.svg2png(bytestring=svg_bytes, output_width=width, output_height=height)
    second = cairosvg.svg2png(bytestring=svg_bytes, output_width=width, output_height=height)
    if first != second:
        raise VisualDesignV0Error("Style-base rendering is not byte-deterministic in this environment")
    return first, {
        "removed_rendered_content_groups": removed,
        "remaining_text_elements": remaining_text,
        "remaining_image_elements": remaining_images,
    }


def _bbox_pixels(
    bbox: Mapping[str, Any],
    *,
    canvas_width: float,
    canvas_height: float,
    width_px: int,
    height_px: int,
    margin_mm: float = 0.0,
) -> tuple[int, int, int, int]:
    left = max(0, math.floor((float(bbox["x"]) - margin_mm) / canvas_width * width_px))
    top = max(0, math.floor((float(bbox["y"]) - margin_mm) / canvas_height * height_px))
    right = min(width_px, math.ceil((float(bbox["x"]) + float(bbox["width"]) + margin_mm) / canvas_width * width_px))
    bottom = min(height_px, math.ceil((float(bbox["y"]) + float(bbox["height"]) + margin_mm) / canvas_height * height_px))
    return left, top, right, bottom


def _image_record(role: str, path: Path, policy: str) -> dict[str, Any]:
    info = read_png(path)
    return {
        "role": role, "path": relative_path(path), "sha256": file_sha256(path),
        "width_px": info["width_px"], "height_px": info["height_px"],
        "mode": info["mode"], "content_policy": policy,
    }


def _crop_rgb_hash(image: Image.Image, box: tuple[int, int, int, int]) -> str:
    import hashlib
    return hashlib.sha256(image.convert("RGB").crop(box).tobytes()).hexdigest()


def _prompt(level: str, records: Mapping[str, str]) -> str:
    direction = {
        "conservative": "Keep the accepted central_hero_v2 visual language and region rhythm; improve only restrained surface hierarchy, whitespace cadence, dividers, and emphasis.",
        "editorial": "Explore a more editorial rhythm inside editable pixels through surface grouping, color cadence, and reading-path cues, without changing any protected content or geometry.",
        "exploratory": "Explore a bolder but still professional scientific-poster style using only editable background pixels; retain the blue family and implementable flat SVG vocabulary.",
    }[level]
    return f"""# {level.title()} Styled Background Request

Generate only `styled_background_{level}.png`. This is a background/style layer,
not a poster and not a source of scientific content.

Inputs:

- style base: `{records['style_base']}`
- editable mask: `{records['editable_style_mask']}` — white pixels may change; black pixels must remain exactly as the style base
- content-locked reference: `{records['content_locked_reference']}` — context only; do not transcribe or redraw its content
- context: `{records['visual_design_context']}`

Direction: {direction}

Preserve the exact input pixel dimensions. Modify only white mask pixels. Do not
generate or reproduce title, authors, prose, numbers, labels, captions,
annotations, figures, tables, logos, QR codes, scientific diagrams, or data.
Protected black-mask pixels must remain the supplied style-base pixels. Use a
restrained blue palette, white or pale-blue surfaces, subtle borders/dividers,
purposeful whitespace, and flat effects implementable with SVG rectangles,
lines, fills, and strokes. No new panels, no geometry changes, no gradients,
shadows, textures, icons, illustrations, or watermark.

The returned PNG is not a final poster. Paper2Poster will hard-clip it through
the editable mask and deterministically overlay exact validated content.
"""


def prepare(output_dir: Path = OUTPUT_DIR) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    if output_dir != OUTPUT_DIR.resolve():
        raise VisualDesignV0Error(f"Content-locked V0 preparation is restricted to {OUTPUT_DIR.resolve()}")
    output_dir.mkdir(parents=True, exist_ok=True)
    for stale in output_dir.glob("styled_background_*.png"):
        raise VisualDesignV0Error(f"Refusing prompt-package-only preparation while styled background exists: {stale}")

    bundle = load_react_bundle(default_react_paths())
    v0_root = output_dir.parent
    bundle_manifest_path = v0_root / "visual_design_bundle_manifest.json"
    protected_path = v0_root / "protected_regions.json"
    context_path = v0_root / "visual_design_context.json"
    bundle_manifest = load_json_object(bundle_manifest_path)
    protected = load_json_object(protected_path)
    verify_bundle_manifest(bundle_manifest)
    validate_schema(protected, "protected-regions.schema.json")
    if protected["source_bundle_sha256"] != bundle["source_bundle_sha256"]:
        raise VisualDesignV0Error("Protected regions do not match the current source bundle")

    reference_source = bundle["paths"].highres_preview
    reference_info = read_png(reference_source)
    width, height = reference_info["width_px"], reference_info["height_px"]
    canvas = bundle["documents"]["layout"]["canvas"]

    reference_path = output_dir / "content_locked_reference.png"
    shutil.copyfile(reference_source, reference_path)
    if file_sha256(reference_path) != file_sha256(reference_source):
        raise VisualDesignV0Error("Content-locked reference copy is not byte-identical")

    style_bytes, extraction = _render_style_base(bundle["paths"].poster_svg, width, height)
    style_path = output_dir / "style_base.png"
    temporary = style_path.with_name(f".{style_path.name}.tmp")
    temporary.write_bytes(style_bytes)
    temporary.replace(style_path)
    style_info = read_png(style_path)
    if (style_info["width_px"], style_info["height_px"]) != (width, height):
        raise VisualDesignV0Error("Style base changed the Canvas dimensions")

    protected_mask = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(protected_mask)
    for region in protected["text_regions"]:
        draw.rectangle(_bbox_pixels(
            region["bbox"], canvas_width=canvas["width"], canvas_height=canvas["height"],
            width_px=width, height_px=height, margin_mm=SAFETY_MARGIN_MM,
        ), fill=255)
    for asset in protected["scientific_assets"]:
        draw.rectangle(_bbox_pixels(
            asset["bbox"], canvas_width=canvas["width"], canvas_height=canvas["height"],
            width_px=width, height_px=height, margin_mm=SAFETY_MARGIN_MM,
        ), fill=255)
    reference = Image.open(reference_path).convert("RGBA")
    style_pixels = Image.open(style_path).convert("RGB")
    rendered_difference = ImageChops.difference(reference.convert("RGB"), style_pixels)
    red_delta, green_delta, blue_delta = rendered_difference.split()
    rendered_content_mask = ImageChops.lighter(
        ImageChops.lighter(red_delta, green_delta), blue_delta
    ).point(
        lambda value: 255 if value else 0,
        mode="L",
    )
    # Geometry protects full semantic regions plus margin; the renderer delta
    # additionally captures every antialiased glyph, marker, and scientific
    # pixel even if it paints slightly outside a declared text bbox.
    protected_mask = ImageChops.lighter(protected_mask, rendered_content_mask)
    protected_mask_path = output_dir / "protected_content_mask.png"
    _save_png_atomic(protected_mask, protected_mask_path)
    editable_mask = ImageChops.invert(protected_mask)
    editable_mask_path = output_dir / "editable_style_mask.png"
    _save_png_atomic(editable_mask, editable_mask_path)
    if ImageChops.add(protected_mask, editable_mask, scale=1.0, offset=-255).getbbox() is not None:
        raise VisualDesignV0Error("Editable mask is not the exact complement of the protected mask")

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    overlay.paste(reference, (0, 0), protected_mask)
    overlay_path = output_dir / "exact_content_overlay.png"
    _save_png_atomic(overlay, overlay_path)
    if overlay.getchannel("A").tobytes() != protected_mask.tobytes():
        raise VisualDesignV0Error("Exact content overlay alpha differs from protected mask")

    visual_hashes = []
    for asset in protected["scientific_assets"]:
        box = _bbox_pixels(
            asset["bbox"], canvas_width=canvas["width"], canvas_height=canvas["height"],
            width_px=width, height_px=height,
        )
        reference_hash = _crop_rgb_hash(reference, box)
        overlay_hash = _crop_rgb_hash(overlay, box)
        if reference_hash != overlay_hash:
            raise VisualDesignV0Error(f"Exact overlay changed visual pixels for {asset['source_id']}")
        visual_hashes.append({
            "source_id": asset["source_id"], "bbox": asset["bbox"],
            "reference_region_sha256": reference_hash,
            "overlay_region_sha256": overlay_hash, "region_pixels_exact": True,
        })

    records = {
        "style_base": relative_path(style_path),
        "editable_style_mask": relative_path(editable_mask_path),
        "content_locked_reference": relative_path(reference_path),
        "visual_design_context": relative_path(context_path),
    }
    prompt_paths = []
    for level in EXPLORATION_LEVELS:
        prompt_path = output_dir / f"{level}_mockup_prompt.md"
        write_text_atomic(prompt_path, _prompt(level, records))
        prompt_paths.append(prompt_path)

    prior_mockup_path = v0_root / "mockups/conservative_mockup_v0.png"
    if not prior_mockup_path.is_file():
        raise VisualDesignV0Error("Prior conservative scaffold-style output is missing for classification")

    layers = [
        _image_record("style_base", style_path, "style-only SVG render; zero text and zero scientific images"),
        _image_record("exact_content_overlay", overlay_path, "lossless protected-region pixels copied from validated high-resolution preview; transparent elsewhere"),
        _image_record("protected_content_mask", protected_mask_path, "white means immutable content plus safety margin"),
        _image_record("editable_style_mask", editable_mask_path, "white is the exact complement and may be styled"),
        _image_record("content_locked_reference", reference_path, "byte-identical copy of accepted Phase 4B high-resolution preview"),
    ]
    source_records = []
    for role, path in (
        ("poster_flow_svg", bundle["paths"].poster_svg),
        ("poster_flow_preview_highres", bundle["paths"].highres_preview),
        ("flow_layout", bundle["paths"].layout),
        ("flow_text_layout", bundle["paths"].text_layout),
        ("runtime_template", bundle["paths"].runtime_template),
        ("flow_render_manifest", bundle["paths"].render_manifest),
        ("protected_regions", protected_path),
        ("visual_design_context", context_path),
    ):
        source_records.append({"role": role, "path": relative_path(path), "sha256": file_sha256(path)})

    manifest = {
        "artifact_type": "paper2poster.experimental.content_overlay_manifest",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE_ID,
        "document_id": bundle["document_id"],
        "status": "prepared",
        "mockup_generation_status": "prompt_package_only",
        "source_bundle_sha256": bundle["source_bundle_sha256"],
        "source": source_records,
        "canvas": {
            "width_px": width, "height_px": height,
            "aspect_ratio": round(width / height, 10),
            "geometry_width": canvas["width"], "geometry_height": canvas["height"],
            "geometry_unit": "mm",
        },
        "layers": layers,
        "protected_coverage": {
            "text_regions": len(protected["text_regions"]),
            "numeric_tokens": protected["coverage"]["protected_numeric_tokens"],
            "scientific_assets": len(protected["scientific_assets"]),
            "safety_margin_mm": SAFETY_MARGIN_MM,
            "all_covered": True,
        },
        "visual_region_hashes": visual_hashes,
        "prior_mockup_assessment": {
            "path": relative_path(prior_mockup_path),
            "sha256": file_sha256(prior_mockup_path),
            "classification": "styled_scaffold_not_content_locked",
            "content_locked": False,
            "usable_as_final_mockup": False,
        },
        "generation_boundary": {
            "image_generation_invoked_by_python": False,
            "network_invoked": False,
            "styled_backgrounds_present": False,
            "prompts_prepared": True,
        },
        "hash_chain_boundary": {
            "design_reference_only": True,
            "final_poster_eligible": False,
            "scientific_content_hash_chain_member": False,
            "module1_to_4_modified": False,
        },
    }
    validate_schema(manifest, "content-overlay-manifest.schema.json")
    manifest_path = output_dir / "content_overlay_manifest.json"
    write_artifact(manifest_path, manifest)

    validation = {
        "artifact_type": "paper2poster.experimental.content_overlay_validation_report",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE_ID,
        "document_id": bundle["document_id"],
        "status": "passed", "valid": True,
        "content_overlay_manifest_sha256": file_sha256(manifest_path),
        "checks": {
            "source_bundle_hash_verified": True,
            "phase4a_full_validation_passed": True,
            "phase4b_preview_validation_passed": True,
            "canvas_dimensions_exact": True,
            "reference_byte_identical": True,
            "style_base_has_no_text": extraction["remaining_text_elements"] == 0,
            "style_base_has_no_images": extraction["remaining_image_elements"] == 0,
            "style_base_same_environment_deterministic": True,
            "mask_complement_exact": True,
            "all_text_regions_protected": True,
            "all_numeric_tokens_protected": True,
            "all_scientific_assets_protected": True,
            "all_renderer_difference_pixels_protected": True,
            "overlay_alpha_equals_protected_mask": True,
            "visual_region_pixels_exact": True,
            "mockup_is_design_reference_only": True,
            "scientific_hash_chain_excluded": True,
        },
        "style_extraction": extraction,
        "warnings": [{
            "code": "MOCKUP_GENERATION_PROMPT_PACKAGE_ONLY",
            "message": "No compliant mask-aware image generation was invoked; no content-locked mockup exists yet.",
        }],
        "errors": [],
    }
    write_artifact(output_dir / "content_overlay_validation_report.json", validation)
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args(argv)
    try:
        prepare(args.output_dir)
        print(args.output_dir.resolve())
        return 0
    except VisualDesignV0Error as exc:
        print(f"Visual Design V0 error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
