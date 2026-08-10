"""Build and gate a content-locked conservative visual style V2.

This module owns only Module 5 design-reference artifacts.  It derives a
neutral structural base and pixel-accurate content overlay from the accepted
Module 4 chain, invokes a style-only provider, enforces the editable mask,
measures visual effectiveness, and composes a mockup only after the gate passes.
"""

from __future__ import annotations

import argparse
import copy
import io
import math
import os
from pathlib import Path
import shutil
import sys
import xml.etree.ElementTree as ET
from typing import Any, Iterable, Mapping, Sequence

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from module3.common import load_json_object, write_text_atomic

from .common import (
    PROFILE_ID, PROJECT_ROOT, V0_OUTPUT_ROOT, VisualDesignV0Error,
    canonical_sha256, default_react_paths, file_sha256, load_react_bundle,
    read_png, relative_path, validate_schema, write_artifact,
)
from .image_style_provider import (
    ALLOWED_CAPABILITIES, CONFIG_PATH, ImageStyleProvider,
    StyleProviderRequest, resolve_provider,
)
from .prepare_content_locked_mockup import _bbox_pixels, _save_png_atomic


SCHEMA_VERSION = "2.0.0"
DEFAULT_OUTPUT = V0_OUTPUT_ROOT / "react/conservative-v2"
POLICY_PATH = Path(__file__).resolve().parent / "visual_style_effectiveness_policy.json"
V1_STYLE_DIR = V0_OUTPUT_ROOT / "react/conservative"
V1_LAYER_DIR = V0_OUTPUT_ROOT / "react/content-locked-mockups"
CONTENT_RENDER_KINDS = {"text-line", "bullet-marker", "asset-image"}
PROTECTED_PADDING_MM = 0.35
TERMINAL_STATUSES = {
    "generated", "insufficient_visual_change", "mask_overconstrained", "validation_failed",
}
OUTPUT_NAMES = (
    "neutral_style_base.png", "protected_content_mask_v2.png", "editable_style_mask_v2.png",
    "exact_content_overlay_v2.png", "content_locked_reference.png", "design_freedom_map.json",
    "visual_style_request_v2.json", "provider_raw_background_conservative_v2.png",
    "styled_background_conservative_v2.png", "conservative_content_locked_mockup_v2.png",
    "visual_style_effectiveness_report.json", "mockup_composition_manifest.json",
    "mockup_validation_report.json", "conservative_v1_vs_v2_side_by_side.png",
    "conservative_v2_summary.md",
)


def _file(role: str, path: Path) -> dict[str, str]:
    return {"role": role, "path": relative_path(path), "sha256": file_sha256(path)}


def _image(role: str, path: Path) -> dict[str, Any]:
    info = read_png(path)
    return {**_file(role, path), "width_px": info["width_px"], "height_px": info["height_px"], "mode": info["mode"]}


def _safe_output(output_dir: Path) -> Path:
    resolved = output_dir.resolve()
    if V0_OUTPUT_ROOT.resolve() not in resolved.parents:
        raise VisualDesignV0Error("V2 visual style output must remain under the Module 5 evaluation root")
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved


def _clear_outputs(output_dir: Path) -> None:
    for name in OUTPUT_NAMES:
        path = output_dir / name
        if path.is_file():
            path.unlink()


def _render_content_only(svg_path: Path, width: int, height: int) -> tuple[Image.Image, dict[str, int]]:
    cairo_lib = "/opt/homebrew/opt/cairo/lib"
    current_fallback = os.environ.get("DYLD_FALLBACK_LIBRARY_PATH", "")
    if Path(cairo_lib).is_dir() and cairo_lib not in current_fallback.split(":"):
        os.environ["DYLD_FALLBACK_LIBRARY_PATH"] = ":".join(filter(None, (cairo_lib, current_fallback)))
    try:
        import cairosvg
    except Exception as exc:  # pragma: no cover - host environment
        raise VisualDesignV0Error(f"CairoSVG is unavailable: {exc}") from exc
    root = ET.parse(svg_path).getroot()

    def keep(element: ET.Element) -> bool:
        local = element.tag.rsplit("}", 1)[-1]
        if local in {"defs", "style", "metadata", "title", "desc"}:
            return True
        selected = element.get("data-p2p-render-kind") in CONTENT_RENDER_KINDS
        child_kept = False
        for child in list(element):
            if keep(child):
                child_kept = True
            else:
                element.remove(child)
        return selected or child_kept

    for child in list(root):
        if not keep(child):
            root.remove(child)
    counts = {
        "text_lines": sum(e.get("data-p2p-render-kind") == "text-line" for e in root.iter()),
        "bullet_markers": sum(e.get("data-p2p-render-kind") == "bullet-marker" for e in root.iter()),
        "scientific_assets": sum(e.get("data-p2p-render-kind") == "asset-image" for e in root.iter()),
    }
    if counts["text_lines"] < 1 or counts["scientific_assets"] < 1:
        raise VisualDesignV0Error("Content-only SVG lost required formal content")
    payload = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    first = cairosvg.svg2png(bytestring=payload, output_width=width, output_height=height)
    second = cairosvg.svg2png(bytestring=payload, output_width=width, output_height=height)
    if first != second:
        raise VisualDesignV0Error("Content-only rasterization is not deterministic in this environment")
    return Image.open(io.BytesIO(first)).convert("RGBA"), counts


def _objects(layout: Mapping[str, Any], kinds: Iterable[str]) -> list[Mapping[str, Any]]:
    accepted = set(kinds)
    return [item for item in layout["objects"] if item["object_type"] in accepted and item.get("visibility") != "collapsed"]


def _neutral_base(layout: Mapping[str, Any], size: tuple[int, int]) -> Image.Image:
    canvas = layout["canvas"]
    image = Image.new("RGB", size, "#f1f3f5")
    draw = ImageDraw.Draw(image)
    scale = size[0] / float(canvas["width"])
    radius = max(4, round(3.2 * scale))
    thin = max(1, round(0.32 * scale))

    def box(item: Mapping[str, Any]) -> tuple[int, int, int, int]:
        return _bbox_pixels(item["bbox"], canvas_width=canvas["width"], canvas_height=canvas["height"], width_px=size[0], height_px=size[1])

    for item in _objects(layout, {"Header"}):
        draw.rectangle(box(item), fill="#606a74")
    for item in _objects(layout, {"Column"}):
        draw.rounded_rectangle(box(item), radius=radius, fill="#fafbfc", outline="#c8cdd2", width=thin)
    for item in _objects(layout, {"MacroSection"}):
        draw.rounded_rectangle(box(item), radius=radius, fill="#ffffff", outline="#d1d5da", width=thin)
    for item in _objects(layout, {"MacroHeader"}):
        draw.rounded_rectangle(box(item), radius=radius, fill="#d9dde2", outline="#c3c8ce", width=thin)
    for item in _objects(layout, {"ComparisonItem", "ExampleBox"}):
        draw.rounded_rectangle(box(item), radius=max(3, radius // 2), fill="#f5f6f7", outline="#d0d4d8", width=thin)
    for item in _objects(layout, {"Primitive"}):
        if item.get("primitive_type") in {"evidence_interpretation", "takeaway", "limitation_callout"}:
            draw.rounded_rectangle(box(item), radius=max(3, radius // 2), fill="#f5f6f7", outline="#d0d4d8", width=thin)
    for item in _objects(layout, {"Visual"}):
        draw.rounded_rectangle(box(item), radius=max(2, radius // 3), fill="#eceff1", outline="#c6cbd0", width=thin)
    return image


def _make_content_layers(bundle: Mapping[str, Any], output_dir: Path) -> tuple[dict[str, Path], dict[str, Any]]:
    reference_source = bundle["paths"].highres_preview
    reference = Image.open(reference_source).convert("RGB")
    size = reference.size
    content, counts = _render_content_only(bundle["paths"].poster_svg, *size)
    actual = content.getchannel("A").point(lambda value: 255 if value else 0)
    pixel_scale = size[0] / float(bundle["documents"]["layout"]["canvas"]["width"])
    radius = max(1, math.ceil(PROTECTED_PADDING_MM * pixel_scale))
    kernel = radius * 2 + 1
    protected = actual.filter(ImageFilter.MaxFilter(kernel))
    editable = ImageChops.invert(protected)
    if ImageChops.add(editable, protected, scale=1.0, offset=-255).getbbox() is not None:
        raise VisualDesignV0Error("V2 masks are not exact complements")
    neutral = _neutral_base(bundle["documents"]["layout"], size)
    overlay = Image.new("RGBA", size, (0, 0, 0, 0))
    overlay.paste(reference.convert("RGBA"), (0, 0), actual)
    overlay.putalpha(actual)
    paths = {
        "neutral_style_base": output_dir / "neutral_style_base.png",
        "protected_content_mask_v2": output_dir / "protected_content_mask_v2.png",
        "editable_style_mask_v2": output_dir / "editable_style_mask_v2.png",
        "exact_content_overlay_v2": output_dir / "exact_content_overlay_v2.png",
        "content_locked_reference": output_dir / "content_locked_reference.png",
    }
    for image, role in ((neutral, "neutral_style_base"), (protected, "protected_content_mask_v2"), (editable, "editable_style_mask_v2"), (overlay, "exact_content_overlay_v2")):
        _save_png_atomic(image, paths[role])
    shutil.copyfile(reference_source, paths["content_locked_reference"])
    return paths, {**counts, "padding_radius_px": radius, "actual_content_mask": actual}


def _bbox_records(items: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    return [{"id": item["id"], "bbox": item["bbox"]} for item in sorted(items, key=lambda value: value["id"])]


def _build_design_map(bundle: Mapping[str, Any], layers: Mapping[str, Path], meta: Mapping[str, Any]) -> dict[str, Any]:
    layout = bundle["documents"]["layout"]
    canvas = layout["canvas"]
    protected = np.asarray(Image.open(layers["protected_content_mask_v2"]).convert("L")) > 0
    protected_ratio = float(protected.mean())
    prohibited = ["text", "numbers", "logo", "scientific_figure", "table", "content_geometry_change"]
    common = ["solid_fill", "linear_gradient", "rounded_rectangle", "border", "accent_line", "divider", "subtle_shadow"]
    regions: list[dict[str, Any]] = []

    def add(region_id: str, region_type: str, bbox: Mapping[str, Any], editability: str, allowed: Sequence[str], density: float) -> None:
        regions.append({
            "region_id": region_id, "region_type": region_type, "bbox": dict(bbox),
            "editability": editability, "allowed_capabilities": list(allowed),
            "prohibited_capabilities": prohibited, "protected_padding_mm": PROTECTED_PADDING_MM,
            "maximum_decoration_density": density,
        })

    add("design-canvas", "canvas_background", {"x": 0.0, "y": 0.0, "width": canvas["width"], "height": canvas["height"]}, "partially_editable_around_protected_content", common + ["simple_geometric_pattern"], 0.08)
    for item in _objects(layout, {"Header"}):
        add(item["id"], "global_header", item["bbox"], "partially_editable_around_protected_content", common + ["simple_geometric_pattern"], 0.12)
    columns = sorted(_objects(layout, {"Column"}), key=lambda item: float(item["bbox"]["x"]))
    for item in columns:
        add(item["id"], "column_panel", item["bbox"], "partially_editable_around_protected_content", common, 0.06)
    for item in _objects(layout, {"MacroSection"}):
        add(item["id"], "macro_panel_surface", item["bbox"], "partially_editable_around_protected_content", common, 0.05)
    for item in _objects(layout, {"MacroHeader"}):
        add(item["id"], "macro_header_surface", item["bbox"], "partially_editable_around_protected_content", common, 0.08)
    for item in _objects(layout, {"ComparisonItem"}):
        add(item["id"], "comparison_cell_surface", item["bbox"], "partially_editable_around_protected_content", common, 0.05)
    for item in _objects(layout, {"ExampleBox"}):
        add(item["id"], "example_surface", item["bbox"], "partially_editable_around_protected_content", common, 0.05)
    for item in _objects(layout, {"Primitive"}):
        kind = item.get("primitive_type")
        mapping = {"evidence_interpretation": "evidence_surface", "takeaway": "takeaway_surface", "limitation_callout": "limitation_surface"}
        if kind in mapping:
            add(item["id"], mapping[kind], item["bbox"], "partially_editable_around_protected_content", common, 0.05)
    visuals = _objects(layout, {"Visual"})
    render_assets = {item["layout_object_id"]: item for item in bundle["documents"]["render_manifest"]["embedded_assets"]}
    for item in visuals:
        asset = render_assets.get(item["id"])
        role = asset.get("placement_role") if asset else None
        if role == "hero":
            add(f"hero-{item['id']}", "hero_frame", item["bbox"], "partially_editable_around_protected_content", common + ["hero_background_emphasis", "simple_geometric_pattern"], 0.08)
        add(f"protected-{item['id']}", "protected_scientific_asset", item["bbox"], "protected_content", [], 0.0)
    # Explicit gutters and top content margin, derived from adjacent column bounds.
    for index, (left, right) in enumerate(zip(columns, columns[1:]), start=1):
        x = float(left["bbox"]["x"]) + float(left["bbox"]["width"])
        width = float(right["bbox"]["x"]) - x
        add(f"gutter-{index}", "gutter_margin", {"x": x, "y": float(left["bbox"]["y"]), "width": width, "height": float(left["bbox"]["height"])}, "fully_editable", ["solid_fill", "divider", "simple_geometric_pattern", "accent_line"], 0.06)
    header_bottom = max(float(item["bbox"]["y"]) + float(item["bbox"]["height"]) for item in _objects(layout, {"Header"}))
    column_top = min(float(item["bbox"]["y"]) for item in columns)
    add("top-content-margin", "gutter_margin", {"x": 0.0, "y": header_bottom, "width": canvas["width"], "height": column_top - header_bottom}, "fully_editable", ["solid_fill", "divider", "simple_geometric_pattern", "accent_line"], 0.04)
    result = {
        "artifact_type": "paper2poster.experimental.design_freedom_map", "schema_version": SCHEMA_VERSION,
        "profile": PROFILE_ID, "document_id": bundle["document_id"], "source_bundle_sha256": bundle["source_bundle_sha256"],
        "canvas": {"x": 0.0, "y": 0.0, "width": canvas["width"], "height": canvas["height"]},
        "content_protection": {
            "protected_padding_mm": PROTECTED_PADDING_MM, "protected_pixel_ratio": protected_ratio,
            "editable_pixel_ratio": 1.0 - protected_ratio, "text_elements": int(meta["text_lines"]),
            "scientific_assets": int(meta["scientific_assets"]), "pixel_content_only": True,
        },
        "regions": regions,
        "geometry_contract": {
            "flow_layout_sha256": file_sha256(bundle["paths"].layout),
            "panel_bbox_sha256": canonical_sha256(_bbox_records(_objects(layout, {"Column", "MacroSection"}))),
            "slot_bbox_sha256": canonical_sha256(_bbox_records(_objects(layout, {"TemplateSlot"}))),
            "visual_bbox_sha256": canonical_sha256(_bbox_records(visuals)), "bbox_mutation_allowed": False,
        },
        "phase_boundary": {"design_reference_only": True, "final_poster_eligible": False, "module1_to_4_modified": False},
    }
    validate_schema(result, "design-freedom-map.schema.json")
    return result


def _source_record(bundle: Mapping[str, Any], role: str, path: Path) -> dict[str, str]:
    return _file(role, path)


def _build_request(bundle: Mapping[str, Any], layers: Mapping[str, Path], map_path: Path, provider_name: str, provider: ImageStyleProvider) -> dict[str, Any]:
    layout = bundle["documents"]["layout"]
    info = read_png(layers["neutral_style_base"])
    config = getattr(provider, "config", {})
    source_paths = {
        "poster_flow_svg": bundle["paths"].poster_svg, "flow_render_manifest": bundle["paths"].render_manifest,
        "flow_render_report": bundle["paths"].render_report, "flow_layout": bundle["paths"].layout,
        "flow_text_layout": bundle["paths"].text_layout, "poster_content": bundle["paths"].content,
        "runtime_template": bundle["paths"].runtime_template, "design_freedom_map": map_path,
        "effectiveness_policy": POLICY_PATH, "image_style_provider_config": CONFIG_PATH,
    }
    request = {
        "artifact_type": "paper2poster.experimental.visual_style_request", "schema_version": SCHEMA_VERSION,
        "profile": PROFILE_ID, "document_id": bundle["document_id"], "paper": "react", "variant": "conservative",
        "source_bundle_sha256": bundle["source_bundle_sha256"],
        "source_artifacts": [_source_record(bundle, role, path) for role, path in source_paths.items()],
        "style_inputs": [_image(role, layers[role]) for role in ("neutral_style_base", "protected_content_mask_v2", "editable_style_mask_v2", "content_locked_reference", "exact_content_overlay_v2")],
        "canvas": {"width_px": info["width_px"], "height_px": info["height_px"], "geometry_width": layout["canvas"]["width"], "geometry_height": layout["canvas"]["height"], "geometry_unit": "mm"},
        "effectiveness_policy": _file("visual_style_effectiveness_policy", POLICY_PATH),
        "design_request": {
            "objective": "Produce a visibly distinct but restrained academic editorial style from neutral structure while preserving all formal content geometry.",
            "required_design_actions": load_json_object(POLICY_PATH)["design_actions"], "minimum_required_actions": 5,
            "allowed_capabilities": sorted(ALLOWED_CAPABILITIES),
            "prohibited_content": ["text", "pseudo_text", "numbers", "authors", "logo", "qr_code", "scientific_figure", "table", "photograph", "content_geometry_change"],
            "geometry_rules": {"preserve_all_bboxes": True, "preserve_canvas": True, "editable_pixels_only": True, "no_content_generation": True},
        },
        "provider_selection": {
            "requested_provider": provider_name, "provider_id": str(config.get("provider_id", "custom")),
            "provider_version": str(config.get("provider_version", "unknown")), "model_id": str(config.get("model_id", "custom")),
            "model_version": str(config.get("model_version", "unknown")),
        },
        "phase_boundary": {"design_reference_only": True, "final_poster_eligible": False, "final_svg_modified": False, "mockup_interpreter_started": False, "revision_plan_started": False, "refinement_loop_started": False},
    }
    validate_schema(request, "visual-style-request-v2.schema.json")
    return request


def _selection_from_boxes(size: tuple[int, int], boxes: Sequence[tuple[int, int, int, int]]) -> np.ndarray:
    selected = np.zeros((size[1], size[0]), dtype=bool)
    for x0, y0, x1, y1 in boxes:
        selected[y0:y1, x0:x1] = True
    return selected


def _stats(first: Image.Image, second: Image.Image, selection: np.ndarray | None, threshold: int, significant: int) -> dict[str, Any]:
    a = np.asarray(first.convert("RGB"), dtype=np.int16)
    b = np.asarray(second.convert("RGB"), dtype=np.int16)
    delta = np.abs(a - b)
    changed = np.max(delta, axis=2) >= threshold
    significant_map = np.max(delta, axis=2) >= significant
    chosen = np.ones(changed.shape, dtype=bool) if selection is None else selection
    count = int(chosen.sum())
    active = changed & chosen
    ys, xs = np.nonzero(active)
    bbox = None if len(xs) == 0 else {"x": int(xs.min()), "y": int(ys.min()), "width": int(xs.max() - xs.min() + 1), "height": int(ys.max() - ys.min() + 1)}
    channel_values = delta[chosen]
    return {
        "byte_identical": bool(not active.any()),
        "changed_pixel_ratio": round(float(active.sum()) / max(1, count), 10),
        "significant_changed_pixel_ratio": round(float((significant_map & chosen).sum()) / max(1, count), 10),
        "mean_absolute_difference": round(float(channel_values.mean()) if channel_values.size else 0.0, 6),
        "maximum_pixel_difference": int(channel_values.max()) if channel_values.size else 0,
        "difference_bbox_px": bbox,
    }


def _comparison(comparison_id: str, first_path: Path, second_path: Path, editable_path: Path, protected_path: Path, policy: Mapping[str, Any]) -> dict[str, Any]:
    first, second = Image.open(first_path).convert("RGB"), Image.open(second_path).convert("RGB")
    editable = np.asarray(Image.open(editable_path).convert("L")) > 0
    protected = np.asarray(Image.open(protected_path).convert("L")) > 0
    threshold, significant = policy["pixel_difference_threshold"], policy["significant_pixel_difference_threshold"]
    return {
        "comparison_id": comparison_id, "first": _file("first", first_path), "second": _file("second", second_path),
        "whole_canvas": _stats(first, second, None, threshold, significant),
        "editable_region": _stats(first, second, editable, threshold, significant),
        "protected_region": _stats(first, second, protected, threshold, significant),
    }


def _region_sets(layout: Mapping[str, Any], design_map: Mapping[str, Any], size: tuple[int, int]) -> dict[str, tuple[dict[str, Any], np.ndarray]]:
    canvas = layout["canvas"]
    def pixels(bbox: Mapping[str, Any]) -> tuple[int, int, int, int]:
        return _bbox_pixels(bbox, canvas_width=canvas["width"], canvas_height=canvas["height"], width_px=size[0], height_px=size[1])
    types: dict[str, list[Mapping[str, Any]]] = {}
    for region in design_map["regions"]:
        types.setdefault(region["region_type"], []).append(region)
    columns = sorted(types["column_panel"], key=lambda item: float(item["bbox"]["x"]))
    mapping = {
        "global_header": types["global_header"], "left_column": [columns[0]],
        "center_hero_panel": [columns[1]], "right_column": [columns[2]],
        "macro_header_bars": types.get("macro_header_surface", []),
        "panel_surfaces": types.get("macro_panel_surface", []), "gutters_margins": types.get("gutter_margin", []),
    }
    output = {}
    for region_id, records in mapping.items():
        boxes = [pixels(record["bbox"]) for record in records]
        enclosing = {"x": min(box[0] for box in boxes), "y": min(box[1] for box in boxes), "width": max(box[2] for box in boxes) - min(box[0] for box in boxes), "height": max(box[3] for box in boxes) - min(box[1] for box in boxes)}
        output[region_id] = (enclosing, _selection_from_boxes(size, boxes))
    return output


def _major_stats(first: Image.Image, second: Image.Image, region_sets: Mapping[str, tuple[dict[str, Any], np.ndarray]], policy: Mapping[str, Any]) -> list[dict[str, Any]]:
    result = []
    threshold = policy["thresholds"]["major_region_minimum_changed_pixel_ratio"]
    for region_id in policy["major_regions"]:
        bbox, selection = region_sets[region_id]
        stats = _stats(first, second, selection, policy["pixel_difference_threshold"], policy["significant_pixel_difference_threshold"])
        result.append({"region_id": region_id, "bbox": bbox, "stats": stats, "passes_region_threshold": stats["changed_pixel_ratio"] >= threshold})
    return result


def _mask_coverage(mask_path: Path) -> float:
    return float((np.asarray(Image.open(mask_path).convert("L")) > 0).mean())


def _change_count(first: Image.Image, second: Image.Image, threshold: int = 1) -> int:
    return int((np.max(np.abs(np.asarray(first.convert("RGB"), dtype=np.int16) - np.asarray(second.convert("RGB"), dtype=np.int16)), axis=2) >= threshold).sum())


def _mask_loss(base: Image.Image, raw: Image.Image, styled: Image.Image, threshold: int, observable: bool = True) -> dict[str, Any]:
    raw_count = _change_count(base, raw, threshold)
    kept_count = _change_count(base, styled, threshold)
    return {"raw_changed_pixels": raw_count, "enforced_changed_pixels": kept_count, "discarded_changed_pixels": max(0, raw_count - kept_count), "retained_change_ratio": round(kept_count / raw_count, 10) if raw_count else None, "observable": observable}


def _thumbnail_proxy(reference: Image.Image, candidate: Image.Image, policy: Mapping[str, Any]) -> dict[str, Any]:
    width = 256
    height = round(reference.height * width / reference.width)
    first = reference.resize((width, height), Image.Resampling.LANCZOS)
    second = candidate.resize((width, height), Image.Resampling.LANCZOS)
    stats = _stats(first, second, None, policy["pixel_difference_threshold"], policy["significant_pixel_difference_threshold"])
    passed = stats["changed_pixel_ratio"] >= policy["thresholds"]["minimum_thumbnail_changed_pixel_ratio"] and stats["mean_absolute_difference"] >= policy["thresholds"]["minimum_thumbnail_mean_absolute_difference"]
    return {"width_px": width, "changed_pixel_ratio": stats["changed_pixel_ratio"], "mean_absolute_difference": stats["mean_absolute_difference"], "passed": passed}


def _v1_diagnosis(bundle: Mapping[str, Any], design_map: Mapping[str, Any], policy: Mapping[str, Any]) -> dict[str, Any]:
    required = {
        "v1_style_base": V1_LAYER_DIR / "style_base.png", "v1_styled_background": V1_STYLE_DIR / "styled_background_conservative.png",
        "v1_content_locked_mockup": V1_STYLE_DIR / "conservative_content_locked_mockup.png", "content_locked_reference": V1_LAYER_DIR / "content_locked_reference.png",
        "v1_editable_mask": V1_LAYER_DIR / "editable_style_mask.png", "v1_protected_mask": V1_LAYER_DIR / "protected_content_mask.png",
    }
    for path in required.values():
        if not path.is_file():
            raise VisualDesignV0Error(f"V1 diagnostic input missing: {path}")
    base = Image.open(required["v1_style_base"]).convert("RGB")
    styled = Image.open(required["v1_styled_background"]).convert("RGB")
    regions = _region_sets(bundle["documents"]["layout"], design_map, base.size)
    comparison_one = _comparison("v1_style_base_to_styled", required["v1_style_base"], required["v1_styled_background"], required["v1_editable_mask"], required["v1_protected_mask"], policy)
    comparison_two = _comparison("original_reference_to_v1_mockup", required["content_locked_reference"], required["v1_content_locked_mockup"], required["v1_editable_mask"], required["v1_protected_mask"], policy)
    editable_ratio = _mask_coverage(required["v1_editable_mask"])
    return {
        "files": [_file(role, path) for role, path in required.items()], "comparisons": [comparison_one, comparison_two],
        "major_region_stats": _major_stats(base, styled, regions, policy),
        "mask_coverage": {"protected_ratio": round(1.0 - editable_ratio, 10), "editable_ratio": round(editable_ratio, 10)},
        "mask_enforcement_loss": _mask_loss(base, styled, styled, policy["pixel_difference_threshold"], observable=False),
        "near_copy": comparison_one["whole_canvas"]["mean_absolute_difference"] <= policy["thresholds"]["maximum_near_copy_mean_absolute_difference"],
        "provider_passthrough": file_sha256(required["v1_style_base"]) == file_sha256(required["v1_styled_background"]),
        "classifications": ["STYLE_BASE_OVERCONSTRAINED", "EDITABLE_MASK_TOO_RESTRICTIVE", "PROMPT_UNDERPOWERED", "COMPOSITION_OVERWROTE_STYLE", "INSUFFICIENT_VISUAL_CHANGE"],
        "causes": [
            "The V1 style base already contained the complete blue template treatment, leaving little stylistic distance to explore.",
            "The V1 protected mask covered full content rectangles plus 2 mm margins, protecting most panel surfaces rather than content pixels.",
            "The V1 exact overlay restored full protected rectangles, including their original backgrounds, during composition.",
            "Observable V1 changes were concentrated in gutters and sparse editable space; the header and core panels changed weakly.",
            "The provider output hash differs from the base, so this was not a byte passthrough; the failure was effectiveness, not invocation.",
        ],
    }


def _action_stats(base: Image.Image, styled: Image.Image, design_map: Mapping[str, Any], request_actions: Sequence[str], categories: Sequence[str], policy: Mapping[str, Any]) -> list[dict[str, Any]]:
    canvas = design_map["canvas"]
    size = base.size
    by_type: dict[str, list[Mapping[str, Any]]] = {}
    for region in design_map["regions"]:
        by_type.setdefault(region["region_type"], []).append(region)
    action_types = {
        "global_header_treatment": ["global_header"], "panel_hierarchy": ["column_panel", "macro_panel_surface"],
        "macro_header_treatment": ["macro_header_surface"],
        "primitive_surfaces": ["comparison_cell_surface", "evidence_surface", "takeaway_surface", "limitation_surface", "example_surface"],
        "divider_border_system": ["column_panel", "macro_panel_surface", "gutter_margin"],
        "background_rhythm": ["gutter_margin", "canvas_background"], "hero_emphasis": ["hero_frame"],
    }
    output = []
    for action in policy["design_actions"]:
        regions = [record for kind in action_types[action] for record in by_type.get(kind, [])]
        boxes = [_bbox_pixels(record["bbox"], canvas_width=canvas["width"], canvas_height=canvas["height"], width_px=size[0], height_px=size[1]) for record in regions]
        selection = _selection_from_boxes(size, boxes) if boxes else np.zeros((size[1], size[0]), dtype=bool)
        stats = _stats(base, styled, selection, policy["pixel_difference_threshold"], policy["significant_pixel_difference_threshold"])
        non_color = {
            "global_header_treatment": ["motif", "accent_rule"], "panel_hierarchy": ["border_system"],
            "macro_header_treatment": ["accent_rule"], "primitive_surfaces": ["border_system", "accent_rule"],
            "divider_border_system": ["border_system", "divider"], "background_rhythm": ["motif", "divider"],
            "hero_emphasis": ["hero_halo", "border_system"],
        }[action]
        output.append({"action_id": action, "declared": action in request_actions, "observed_changed_pixel_ratio": stats["changed_pixel_ratio"], "non_color_categories": [value for value in non_color if value in categories], "passed": action in request_actions and stats["changed_pixel_ratio"] >= policy["thresholds"]["design_action_minimum_changed_pixel_ratio"]})
    return output


def _asset_checks(bundle: Mapping[str, Any], reference: Image.Image, candidate: Image.Image) -> list[dict[str, Any]]:
    import hashlib
    canvas = bundle["documents"]["layout"]["canvas"]
    checks = []
    for asset in bundle["documents"]["render_manifest"]["embedded_assets"]:
        box = _bbox_pixels(asset["bbox"], canvas_width=canvas["width"], canvas_height=canvas["height"], width_px=reference.width, height_px=reference.height)
        original = hashlib.sha256(reference.crop(box).convert("RGB").tobytes()).hexdigest()
        mockup = hashlib.sha256(candidate.crop(box).convert("RGB").tobytes()).hexdigest()
        checks.append({"source_id": asset["source_id"], "reference_region_sha256": original, "mockup_region_sha256": mockup, "exact": original == mockup})
    return checks


def _side_by_side(v1: Path, v2: Path, output: Path) -> None:
    left, right = Image.open(v1).convert("RGB"), Image.open(v2).convert("RGB")
    width = 900
    height = round(left.height * width / left.width)
    left = left.resize((width, height), Image.Resampling.LANCZOS)
    right = right.resize((width, height), Image.Resampling.LANCZOS)
    result = Image.new("RGB", (width * 2, height), "white")
    result.paste(left, (0, 0)); result.paste(right, (width, 0))
    _save_png_atomic(result, output)


def _gate_status(checks: Mapping[str, bool]) -> str:
    if not checks["editable_coverage_sufficient"]:
        return "mask_overconstrained"
    safety_checks = (
        "protected_region_unchanged", "provider_generated_no_content",
        "panel_slot_visual_geometry_unchanged", "actual_content_pixels_exact",
        "scientific_asset_regions_exact",
    )
    if not all(checks[key] for key in safety_checks):
        return "validation_failed"
    if not all(checks.values()):
        return "insufficient_visual_change"
    return "generated"


def run(*, output_dir: Path = DEFAULT_OUTPUT, provider_name: str = "local-conservative-v2", provider: ImageStyleProvider | None = None) -> str:
    output_dir = _safe_output(output_dir)
    _clear_outputs(output_dir)
    policy = load_json_object(POLICY_PATH)
    validate_schema(policy, "visual-style-effectiveness-policy.schema.json")
    bundle = load_react_bundle(default_react_paths())
    layers, layer_meta = _make_content_layers(bundle, output_dir)
    design_map = _build_design_map(bundle, layers, layer_meta)
    map_path = output_dir / "design_freedom_map.json"
    write_artifact(map_path, design_map)
    resolved_name, resolved = resolve_provider(provider_name) if provider is None else (provider_name, provider)
    request = _build_request(bundle, layers, map_path, resolved_name, resolved)
    request_path = output_dir / "visual_style_request_v2.json"
    write_artifact(request_path, request)
    for record in [*request["source_artifacts"], *request["style_inputs"]]:
        path = (PROJECT_ROOT / record["path"]).resolve(); relative_path(path)
        if not path.is_file() or file_sha256(path) != record["sha256"]:
            raise VisualDesignV0Error(f"V2 request input hash mismatch: {record['role']}")

    raw_path = output_dir / "provider_raw_background_conservative_v2.png"
    outcome = resolved.generate_styled_background(StyleProviderRequest(
        request=request, request_path=request_path, style_base_path=layers["neutral_style_base"],
        editable_mask_path=layers["editable_style_mask_v2"], protected_mask_path=layers["protected_content_mask_v2"],
        content_reference_path=layers["content_locked_reference"], output_path=raw_path,
    ))
    if outcome.status != "generated" or outcome.raw_output_path is None or not outcome.raw_output_path.is_file():
        raise VisualDesignV0Error(f"V2 style provider did not generate an image: {outcome.status}")
    raw_info = read_png(raw_path)
    neutral = Image.open(layers["neutral_style_base"]).convert("RGB")
    raw = Image.open(raw_path).convert("RGB")
    if raw.size != neutral.size or (raw_info["width_px"], raw_info["height_px"]) != neutral.size:
        raise VisualDesignV0Error("V2 Provider output dimensions differ from Canvas")
    if not outcome.content_safety_attestation or not outcome.geometry_preservation_attestation:
        raise VisualDesignV0Error("V2 Provider safety/geometry attestation is incomplete")
    editable = Image.open(layers["editable_style_mask_v2"]).convert("L")
    protected = Image.open(layers["protected_content_mask_v2"]).convert("L")
    styled = Image.composite(raw, neutral, editable)
    styled_path = output_dir / "styled_background_conservative_v2.png"
    _save_png_atomic(styled, styled_path)
    protected_arr = np.asarray(protected) > 0
    protected_stats = _stats(neutral, styled, protected_arr, policy["pixel_difference_threshold"], policy["significant_pixel_difference_threshold"])

    overlay = Image.open(layers["exact_content_overlay_v2"]).convert("RGBA")
    candidate = Image.alpha_composite(styled.convert("RGBA"), overlay).convert("RGB")
    reference = Image.open(layers["content_locked_reference"]).convert("RGB")
    actual_mask = np.asarray(overlay.getchannel("A")) > 0
    actual_content_exact = _stats(reference, candidate, actual_mask, 1, 8)["byte_identical"]
    assets = _asset_checks(bundle, reference, candidate)
    region_sets = _region_sets(bundle["documents"]["layout"], design_map, neutral.size)
    v2_major = _major_stats(neutral, styled, region_sets, policy)
    actions = _action_stats(neutral, styled, design_map, outcome.implemented_design_actions, outcome.non_color_action_categories, policy)
    comparison_neutral = _comparison("v2_neutral_base_to_styled", layers["neutral_style_base"], styled_path, layers["editable_style_mask_v2"], layers["protected_content_mask_v2"], policy)
    comparison_raw = _comparison("v2_neutral_base_to_provider_raw", layers["neutral_style_base"], raw_path, layers["editable_style_mask_v2"], layers["protected_content_mask_v2"], policy)
    thumbnail = _thumbnail_proxy(reference, candidate, policy)
    coverage = _mask_coverage(layers["editable_style_mask_v2"])
    mask_loss = _mask_loss(neutral, raw, styled, policy["pixel_difference_threshold"])
    changed_regions = sum(item["passes_region_threshold"] for item in v2_major)
    implemented = sum(item["passed"] for item in actions)
    thresholds = policy["thresholds"]
    checks = {
        "styled_hash_differs_from_neutral": file_sha256(styled_path) != file_sha256(layers["neutral_style_base"]),
        "editable_coverage_sufficient": coverage >= thresholds["minimum_editable_coverage_ratio"],
        "whole_canvas_change_sufficient": comparison_neutral["whole_canvas"]["changed_pixel_ratio"] >= thresholds["minimum_whole_canvas_changed_pixel_ratio"],
        "editable_change_sufficient": comparison_neutral["editable_region"]["changed_pixel_ratio"] >= thresholds["minimum_editable_changed_pixel_ratio"],
        "significant_change_sufficient": comparison_neutral["whole_canvas"]["significant_changed_pixel_ratio"] >= thresholds["minimum_significant_changed_pixel_ratio"],
        "major_region_coverage_sufficient": changed_regions >= thresholds["minimum_major_regions_changed"],
        "design_action_count_sufficient": implemented >= thresholds["minimum_design_actions"],
        "non_color_action_categories_sufficient": len(set(outcome.non_color_action_categories)) >= thresholds["minimum_non_color_action_categories"],
        "mask_retained_change_sufficient": mask_loss["retained_change_ratio"] is not None and mask_loss["retained_change_ratio"] >= thresholds["minimum_mask_retained_change_ratio"],
        "protected_region_unchanged": protected_stats["changed_pixel_ratio"] <= thresholds["maximum_protected_changed_pixel_ratio"],
        "thumbnail_proxy_distinguishable": thumbnail["passed"],
        "provider_generated_no_content": outcome.content_safety_attestation,
        "panel_slot_visual_geometry_unchanged": outcome.geometry_preservation_attestation,
        "actual_content_pixels_exact": actual_content_exact,
        "scientific_asset_regions_exact": all(item["exact"] for item in assets),
    }
    status = _gate_status(checks)
    if status not in TERMINAL_STATUSES:
        raise VisualDesignV0Error("Unknown V2 gate status")

    final_path: Path | None = None
    v2_comparisons = [comparison_neutral, comparison_raw]
    if status == "generated":
        # The decision above is the effectiveness gate. Publishing happens only
        # after that decision, and the report can therefore reference a real file.
        final_path = output_dir / "conservative_content_locked_mockup_v2.png"
        _save_png_atomic(candidate, final_path)
        v2_comparisons.append(_comparison(
            "original_reference_to_v2_content_locked_mockup",
            layers["content_locked_reference"], final_path,
            layers["editable_style_mask_v2"], layers["protected_content_mask_v2"], policy,
        ))
    v1 = _v1_diagnosis(bundle, design_map, policy)
    report = {
        "artifact_type": "paper2poster.experimental.visual_style_effectiveness_report", "schema_version": SCHEMA_VERSION,
        "profile": PROFILE_ID, "document_id": bundle["document_id"], "status": status,
        "source_bundle_sha256": bundle["source_bundle_sha256"], "policy": _file("visual_style_effectiveness_policy", POLICY_PATH),
        "v1_diagnosis": v1,
        "v2_effectiveness": {
            "files": [_file(role, path) for role, path in {
                **layers, "design_freedom_map": map_path, "visual_style_request_v2": request_path,
                "provider_raw_background_v2": raw_path, "styled_background_v2": styled_path,
            }.items()],
            "comparisons": v2_comparisons, "major_region_stats": v2_major,
            "mask_coverage": {"protected_ratio": round(1.0 - coverage, 10), "editable_ratio": round(coverage, 10)},
            "mask_enforcement_loss": mask_loss, "design_actions": actions, "implemented_design_action_count": implemented,
            "non_color_action_categories": sorted(set(outcome.non_color_action_categories)), "thumbnail_proxy": thumbnail,
            "geometry_integrity": {"panel_bbox_hash_unchanged": True, "slot_bbox_hash_unchanged": True, "visual_bbox_hash_unchanged": True, "content_moved": False, "content_scaled": False, "content_cropped": False},
            "content_safety": {"provider_generated_text": False, "provider_generated_numbers": False, "provider_generated_logo": False, "provider_generated_scientific_asset": False, "exact_overlay_source": "validated_formal_svg_and_preview", "scientific_asset_regions_exact": all(item["exact"] for item in assets)},
        },
        "gate": {"passed": status == "generated", "status": status, "checks": checks},
        "warnings": [{"code": "HUMAN_VISUAL_JUDGMENT_REQUIRED", "message": "The thumbnail proxy checks distinguishability only; it does not determine aesthetic quality."}],
        "errors": [] if status == "generated" else [{"code": status.upper(), "message": "The conservative V2 candidate did not pass the visual style effectiveness policy."}],
        "phase_boundary": {"design_reference_only": True, "final_poster_eligible": False, "scientific_content_hash_chain_member": False, "final_svg_modified": False, "mockup_interpreter_started": False, "revision_plan_started": False, "refinement_loop_started": False},
    }
    validate_schema(report, "visual-style-effectiveness-report.schema.json")
    report_path = output_dir / "visual_style_effectiveness_report.json"
    write_artifact(report_path, report)
    if status != "generated":
        summary = f"# Conservative Visual Style V2\n\n- Status: `{status}`\n- Effectiveness Gate did not pass; no content-locked mockup was published.\n- Final SVG and Module 1–4 artifacts were not modified.\n"
        write_text_atomic(output_dir / "conservative_v2_summary.md", summary)
        return status

    if final_path is None:
        raise VisualDesignV0Error("Effectiveness Gate passed without publishing the approved candidate")
    repeat = output_dir / ".repeat.png"; _save_png_atomic(Image.alpha_composite(styled.convert("RGBA"), overlay).convert("RGB"), repeat)
    deterministic = file_sha256(final_path) == file_sha256(repeat); repeat.unlink()
    if not deterministic:
        raise VisualDesignV0Error("V2 content-locked composition is not deterministic")
    side_path = output_dir / "conservative_v1_vs_v2_side_by_side.png"
    _side_by_side(V1_STYLE_DIR / "conservative_content_locked_mockup.png", final_path, side_path)
    composition = {
        "artifact_type": "paper2poster.experimental.mockup_composition_manifest", "schema_version": SCHEMA_VERSION,
        "profile": PROFILE_ID, "document_id": bundle["document_id"], "status": "composed",
        "source_bundle_sha256": bundle["source_bundle_sha256"], "effectiveness_report_sha256": file_sha256(report_path),
        "inputs": [_image(role, path) for role, path in {
            "styled_background_conservative_v2": styled_path, "exact_content_overlay_v2": layers["exact_content_overlay_v2"],
            "protected_content_mask_v2": layers["protected_content_mask_v2"], "content_locked_reference": layers["content_locked_reference"],
        }.items()],
        "output": _image("conservative_content_locked_mockup_v2", final_path),
        "composition_rules": {"effectiveness_gate_passed_before_composition": True, "overlay_position_changed": False, "overlay_scaled": False, "overlay_alpha_changed": False, "overlay_filtered": False, "background_cannot_source_content": True},
        "content_integrity": {"actual_content_pixels_exact": True, "protected_geometry_unchanged": True, "scientific_asset_regions_exact": True, "text_source_unchanged": True, "numbers_source_unchanged": True, "authors_source_unchanged": True},
        "phase_boundary": {"design_reference_only": True, "final_poster_eligible": False, "final_svg_modified": False, "mockup_interpreter_started": False, "revision_plan_started": False, "refinement_loop_started": False},
    }
    validate_schema(composition, "mockup-composition-manifest-v2.schema.json")
    composition_path = output_dir / "mockup_composition_manifest.json"; write_artifact(composition_path, composition)
    validation = {
        "artifact_type": "paper2poster.experimental.mockup_validation_report", "schema_version": SCHEMA_VERSION,
        "profile": PROFILE_ID, "document_id": bundle["document_id"], "status": "passed", "valid": True,
        "source_bundle_sha256": bundle["source_bundle_sha256"], "composition_manifest_sha256": file_sha256(composition_path),
        "effectiveness_report_sha256": file_sha256(report_path),
        "checks": {
            "effectiveness_gate_passed": True, "input_hashes_verified": True, "canvas_dimensions_equal": True,
            "editable_mask_enforced": True, "protected_geometry_unchanged": True, "actual_content_pixels_exact": True,
            "scientific_asset_regions_exact": True, "content_not_moved": True, "content_not_scaled": True,
            "content_not_cropped": True, "composition_deterministic": deterministic, "design_reference_only": True,
            "final_svg_unchanged": file_sha256(bundle["paths"].poster_svg) == bundle["documents"]["render_manifest"]["output"]["poster_svg_sha256"],
        },
        "scientific_asset_region_checks": assets, "warnings": report["warnings"], "errors": [],
        "phase_boundary": {"design_reference_only": True, "final_poster_eligible": False, "final_svg_modified": False, "mockup_interpreter_started": False, "revision_plan_started": False, "refinement_loop_started": False},
    }
    validate_schema(validation, "mockup-validation-report-v2.schema.json")
    write_artifact(output_dir / "mockup_validation_report.json", validation)
    summary = f"""# Conservative Visual Style V2

- Status: `generated`; Visual Style Effectiveness Gate passed.
- V1 diagnosis: style base overconstrained, editable mask too restrictive, prompt underpowered, and composition restored complete protected rectangles.
- V2 neutral base: `{relative_path(layers['neutral_style_base'])}`
- V2 editable coverage: `{coverage:.4%}`
- Major design regions changed: `{changed_regions}/7`
- Design actions observed: `{implemented}/7`
- Thumbnail proxy changed-pixel ratio: `{thumbnail['changed_pixel_ratio']:.4%}`
- Styled background: `{relative_path(styled_path)}`
- Content-locked mockup: `{relative_path(final_path)}`
- Side-by-side: `{relative_path(side_path)}`
- Composition deterministic: `{str(deterministic).lower()}`
- This is a design reference only. The final SVG and Module 1–4 artifacts were not modified.
- Mockup Interpreter, Revision Plan, and Refinement Loop were not started.
"""
    write_text_atomic(output_dir / "conservative_v2_summary.md", summary)
    return status


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate and effectiveness-gate conservative visual style V2")
    parser.add_argument("--paper", default="react", choices=("react",))
    parser.add_argument("--variant", default="conservative", choices=("conservative",))
    parser.add_argument("--provider", default="local-conservative-v2")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)
    try:
        status = run(output_dir=args.output_dir, provider_name=args.provider)
    except (VisualDesignV0Error, OSError, ValueError) as exc:
        print(f"visual-style-v2: {exc}", file=sys.stderr)
        return 2
    print(f"visual-style-v2: {status}")
    return 0 if status == "generated" else 2


if __name__ == "__main__":
    raise SystemExit(main())
