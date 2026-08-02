"""Prepare the deterministic ReAct Visual Design Exploration V0 bundle."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Mapping

from PIL import Image, ImageDraw, ImageFont

from module3.common import write_text_atomic

from .build_protected_regions import build_protected_regions
from .common import (
    CRITIQUE_DIMENSIONS,
    DETERMINISTIC_TIMESTAMP,
    EXPLORATION_LEVELS,
    PROFILE_ID,
    PROJECT_ROOT,
    SCHEMA_VERSION,
    VisualDesignV0Error,
    canonical_sha256,
    component_catalog,
    default_react_paths,
    file_sha256,
    load_react_bundle,
    read_png,
    relative_path,
    serializable_bundle_lock,
    validate_schema,
    write_artifact,
)


BRAND_BLUE = "#244f88"
LIGHT_BLUE = "#eef3f9"
BODY_INK = "#1f2933"
SECONDARY_INK = "#7b8794"
SURFACE_STROKE = "#b8c8dc"


def _scaled_bbox(bbox: Mapping[str, Any], scale_x: float, scale_y: float) -> tuple[int, int, int, int]:
    left = round(float(bbox["x"]) * scale_x)
    top = round(float(bbox["y"]) * scale_y)
    right = round((float(bbox["x"]) + float(bbox["width"])) * scale_x)
    bottom = round((float(bbox["y"]) + float(bbox["height"])) * scale_y)
    return left, top, right, bottom


def build_style_scaffold(bundle: Mapping[str, Any], output: Path) -> dict[str, Any]:
    """Draw structure from geometry only; no poster or scientific pixels are copied."""
    preview_info = read_png(bundle["paths"].preview)
    width, height = preview_info["width_px"], preview_info["height_px"]
    canvas = bundle["documents"]["layout"]["canvas"]
    scale_x, scale_y = width / canvas["width"], height / canvas["height"]
    image = Image.new("RGB", (width, height), LIGHT_BLUE)
    draw = ImageDraw.Draw(image)
    objects = bundle["documents"]["layout"]["objects"]

    for object_type in ("Column", "MacroSection", "MacroSectionFragment"):
        for item in objects:
            if item["object_type"] != object_type or item.get("visibility") != "visible":
                continue
            box = _scaled_bbox(item["bbox"], scale_x, scale_y)
            radius = max(4, round(3.5 * min(scale_x, scale_y)))
            draw.rounded_rectangle(box, radius=radius, fill="#ffffff", outline=SURFACE_STROKE, width=max(2, round(scale_x * 0.7)))

    for item in objects:
        if item["object_type"] == "Header" and item.get("visibility") == "visible":
            draw.rectangle(_scaled_bbox(item["bbox"], scale_x, scale_y), fill=BRAND_BLUE)
        elif item["object_type"] == "MacroHeader" and item.get("visibility") == "visible":
            box = _scaled_bbox(item["bbox"], scale_x, scale_y)
            draw.rounded_rectangle(box, radius=max(3, round(2 * scale_x)), fill=BRAND_BLUE)
        elif item["object_type"] in {"ExampleBox", "ComparisonItem"} and item.get("visibility") == "visible":
            box = _scaled_bbox(item["bbox"], scale_x, scale_y)
            draw.rounded_rectangle(box, radius=max(3, round(2 * scale_x)), fill=LIGHT_BLUE, outline=SURFACE_STROKE, width=max(1, round(scale_x * 0.45)))

    role_colors = {
        "poster_title": "#ffffff", "authors": "#dce8f5",
        "macro_section_title": "#ffffff", "subsection_title": BRAND_BLUE,
        "caption": SECONDARY_INK, "annotation": SECONDARY_INK,
    }
    for block in bundle["documents"]["text_layout"]["text_blocks"]:
        color = role_colors.get(block["text_role"], BODY_INK)
        for line in block["line_boxes"]:
            left, top, right, bottom = _scaled_bbox(line["bbox"], scale_x, scale_y)
            line_height = max(2, bottom - top)
            bar_height = max(2, round(line_height * 0.38))
            center_y = (top + bottom) // 2
            inset = max(1, round(line_height * 0.05))
            draw.rounded_rectangle(
                (left + inset, center_y - bar_height // 2, max(left + inset + 2, right - inset), center_y + (bar_height + 1) // 2),
                radius=max(1, bar_height // 3), fill=color,
            )

    font = ImageFont.load_default(size=max(14, round(5.5 * min(scale_x, scale_y))))
    for asset in bundle["documents"]["render_manifest"].get("embedded_assets", []):
        box = _scaled_bbox(asset["bbox"], scale_x, scale_y)
        left, top, right, bottom = box
        stroke = max(2, round(scale_x * 0.7))
        draw.rounded_rectangle(box, radius=max(4, round(3 * scale_x)), fill="#f8fafc", outline=BRAND_BLUE, width=stroke)
        draw.line((left, top, right, bottom), fill=SURFACE_STROKE, width=stroke)
        draw.line((right, top, left, bottom), fill=SURFACE_STROKE, width=stroke)
        label = f"{asset['source_id']} · protected {asset['scientific_role']}"
        text_box = draw.textbbox((0, 0), label, font=font)
        text_width = text_box[2] - text_box[0]
        text_height = text_box[3] - text_box[1]
        pad = max(5, round(scale_x * 2))
        label_box = (
            max(left + pad, (left + right - text_width) // 2 - pad),
            max(top + pad, (top + bottom - text_height) // 2 - pad),
            min(right - pad, (left + right + text_width) // 2 + pad),
            min(bottom - pad, (top + bottom + text_height) // 2 + pad),
        )
        draw.rounded_rectangle(label_box, radius=max(3, pad // 2), fill="#ffffff", outline=BRAND_BLUE, width=stroke)
        draw.text(((left + right - text_width) // 2, (top + bottom - text_height) // 2), label, font=font, fill=BRAND_BLUE)

    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(output, format="PNG", compress_level=9, optimize=False)
    info = read_png(output)
    if (info["width_px"], info["height_px"]) != (width, height):
        raise VisualDesignV0Error("Style scaffold did not preserve preview dimensions")
    return {**info, "sha256": file_sha256(output), "path": relative_path(output)}


def build_context(bundle: Mapping[str, Any], protected: Mapping[str, Any], protected_hash: str, scaffold: Mapping[str, Any]) -> dict[str, Any]:
    layout = bundle["documents"]["layout"]
    object_counts: dict[str, int] = {}
    for item in layout["objects"]:
        object_counts[item["object_type"]] = object_counts.get(item["object_type"], 0) + 1
    catalog = component_catalog(protected)
    return {
        "artifact_type": "paper2poster.experimental.visual_design_context",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE_ID,
        "document_id": bundle["document_id"],
        "source_bundle_sha256": bundle["source_bundle_sha256"],
        "protected_regions_sha256": protected_hash,
        "inspection": {
            "preview_path": relative_path(bundle["paths"].preview),
            "preview_sha256": bundle["locked_identity"]["preview_sha256"],
            "highres_preview_path": relative_path(bundle["paths"].highres_preview),
            "highres_preview_sha256": bundle["locked_identity"]["highres_preview_sha256"],
            "style_scaffold": scaffold,
        },
        "paper_context": {
            "paper_type": bundle["locked_identity"]["paper_type"],
            "story_archetype": bundle["locked_identity"]["story_archetype"],
            "narrative_summary": bundle["locked_identity"]["narrative_summary"],
            "narrative_summary_sha256": bundle["locked_identity"]["narrative_summary_sha256"],
            "hero_and_evidence_roles": bundle["locked_identity"]["hero_and_evidence_roles"],
        },
        "template_context": {
            "template_id": bundle["locked_identity"]["template_id"],
            "template_version": bundle["locked_identity"]["template_version"],
            "source_template_sha256": bundle["locked_identity"]["source_template_sha256"],
            "canvas": layout["canvas"],
            "object_counts": object_counts,
        },
        "component_catalog": [{"component_id": identifier, "component_kind": catalog[identifier]} for identifier in sorted(catalog)],
        "critique_contract": {
            "dimensions": list(CRITIQUE_DIMENSIONS),
            "separate_fields": ["observation", "diagnosis", "recommendation", "uncertainty"],
            "scientific_correctness_out_of_scope": True,
        },
        "exploration_contract": {
            "levels": list(EXPLORATION_LEVELS),
            "allowed": ["visual hierarchy", "color rhythm", "section surfaces", "whitespace", "spacing", "hero emphasis", "key-result emphasis", "reading-path cues", "subsection presentation", "comparison style"],
            "forbidden": ["scientific copy rewrite", "number changes", "scientific figure redraw as final asset", "direct SVG edit", "coordinate patch", "mockup as final poster"],
        },
        "content_safety": {
            "scaffold_body_text_replaced_by_neutral_bars": True,
            "scaffold_scientific_pixels_replaced_by_source_id_placeholders": True,
            "scientific_numeric_values_exposed_in_scaffold": False,
            "placeholder_source_ids_exposed": True,
        },
    }


def prompt_package(context: Mapping[str, Any]) -> str:
    scaffold = context["inspection"]["style_scaffold"]
    protected_hash = context["protected_regions_sha256"]
    lines = [
        "# Paper2Poster Visual Design Exploration V0 — Mockup Prompt Package",
        "",
        "This package is complete without a local image generator. No model call is performed by Python.",
        "",
        f"- Style scaffold: `{scaffold['path']}`",
        f"- Style scaffold SHA-256: `{scaffold['sha256']}`",
        f"- Protected regions SHA-256: `{protected_hash}`",
        "- The scaffold contains neutral bars instead of scientific copy and source_id placeholders instead of scientific pixels.",
        "- A generated mockup is a non-final design reference. Never read scientific text or assets back from it.",
        "",
    ]
    rules = {
        "conservative": "Keep the current central_hero_v2 layout and content positions; explore hierarchy, whitespace, surfaces, and emphasis only.",
        "editorial": "Keep all protected regions and figures; local section proportion and visual rhythm may be explored.",
        "exploratory": "Explore a bolder inspiration direction while preserving A0 canvas, hierarchy, and protected placeholders.",
    }
    for level in EXPLORATION_LEVELS:
        lines.extend([
            f"## {level}", "", rules[level],
            "Use only the supplied scaffold. Keep every placeholder region present and preserve its relative role and aspect ratio. Do not invent readable body text, numbers, scientific figures, tables, authors, or claims.", "",
        ])
    lines.extend([
        "## Required return metadata", "",
        "Record generator identity, request level, output path, PNG SHA-256, dimensions, and `final_artifact_eligible: false`. Human selection is mandatory before any revision plan can be prepared.", "",
    ])
    return "\n".join(lines)


def prepare(output_dir: Path) -> dict[str, Any]:
    output_dir = output_dir.resolve()
    expected_root = (PROJECT_ROOT / "evaluation/svg-flow-visual-design-v0/react").resolve()
    if output_dir != expected_root:
        raise VisualDesignV0Error(f"First V0 run is restricted to {expected_root}")
    output_dir.mkdir(parents=True, exist_ok=True)
    bundle = load_react_bundle(default_react_paths())
    input_lock = serializable_bundle_lock(bundle)
    input_lock_path = output_dir / "input_bundle_lock.json"
    write_artifact(input_lock_path, input_lock)

    protected = build_protected_regions(bundle)
    protected_path = output_dir / "protected_regions.json"
    write_artifact(protected_path, protected)
    protected_hash = file_sha256(protected_path)

    scaffold_path = output_dir / "poster_style_scaffold.png"
    scaffold = build_style_scaffold(bundle, scaffold_path)
    context = build_context(bundle, protected, protected_hash, scaffold)
    context_path = output_dir / "visual_design_context.json"
    write_artifact(context_path, context)

    prompt_path = output_dir / "mockup_prompt_package.md"
    write_text_atomic(prompt_path, prompt_package(context))
    outputs = [
        {"role": "input_bundle_lock", "path": relative_path(input_lock_path), "sha256": file_sha256(input_lock_path)},
        {"role": "protected_regions", "path": relative_path(protected_path), "sha256": protected_hash},
        {"role": "visual_design_context", "path": relative_path(context_path), "sha256": file_sha256(context_path)},
        {"role": "poster_style_scaffold", "path": relative_path(scaffold_path), "sha256": scaffold["sha256"], "width_px": scaffold["width_px"], "height_px": scaffold["height_px"]},
        {"role": "mockup_prompt_package", "path": relative_path(prompt_path), "sha256": file_sha256(prompt_path)},
    ]
    manifest = {
        "artifact_type": "paper2poster.experimental.visual_design_bundle_manifest",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE_ID,
        "document_id": bundle["document_id"],
        "status": "prepared",
        "build_timestamp": DETERMINISTIC_TIMESTAMP,
        "source_bundle_sha256": bundle["source_bundle_sha256"],
        "input_bundle_lock_sha256": file_sha256(input_lock_path),
        "locked_inputs": bundle["locked_identity"],
        "outputs": outputs,
        "hash_chain": {
            "source_bundle_to_protected_regions": canonical_sha256([bundle["source_bundle_sha256"], protected_hash]),
            "protected_regions_to_context": canonical_sha256([protected_hash, file_sha256(context_path)]),
            "context_to_prompt_package": canonical_sha256([file_sha256(context_path), file_sha256(prompt_path)]),
        },
        "capabilities": {
            "python_model_calls": False, "network_access": False, "browser_access": False,
            "image_generation_performed": False, "prompt_package_complete": True,
        },
        "phase_boundary": {
            "module1_to_4_modified": False, "poster_artifacts_modified": False,
            "refinement_loop_started": False, "module5_mockup_is_final_artifact": False,
        },
    }
    manifest_path = output_dir / "visual_design_bundle_manifest.json"
    write_artifact(manifest_path, manifest)
    return {"output_dir": output_dir, "manifest": manifest_path, "outputs": outputs}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir", type=Path,
        default=PROJECT_ROOT / "evaluation/svg-flow-visual-design-v0/react",
    )
    args = parser.parse_args(argv)
    try:
        result = prepare(args.output_dir)
        print(result["output_dir"])
        return 0
    except VisualDesignV0Error as exc:
        print(f"Visual Design V0 error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
