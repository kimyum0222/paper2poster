"""Hash-verified SVG population renderer for the experimental flow backend."""

from __future__ import annotations

import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import tempfile
from typing import Any, Mapping
import xml.etree.ElementTree as ET

from module3.common import (
    file_sha256,
    load_json_object,
    validation_errors,
    write_json_atomic,
)
from module4.text_measurement import points_to_unit

from .agent_common import SCHEMA_ROOT
from .models import ParsedTemplate
from .scaffold_renderer import build_scaffold_tree
from .template_parser import SVG_NS


FLOW_BACKEND_ID = "paper2poster.experimental.svg_flow"
FLOW_BACKEND_VERSION = "0.7.0"
FLOW_RENDER_MANIFEST_VERSION = "1.0.0"
FLOW_RENDER_MANIFEST_SCHEMA_PATH = (
    SCHEMA_ROOT / "flow-render-manifest.schema.json"
)
XLINK_HREF = "{http://www.w3.org/1999/xlink}href"
ET.register_namespace("", SVG_NS)


class FlowRendererError(RuntimeError):
    """Raised when a validated flow bundle cannot be rendered exactly."""


def _tag(name: str) -> str:
    return f"{{{SVG_NS}}}{name}"


def _number(value: Any) -> str:
    return f"{float(value):.6f}".rstrip("0").rstrip(".")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _safe_asset_path(base: Path, value: str) -> Path:
    relative = Path(value)
    if relative.is_absolute() or ".." in relative.parts:
        raise FlowRendererError(f"unsafe asset path {value!r}")
    root = base.resolve()
    resolved = (root / relative).resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise FlowRendererError(
            f"asset path escapes registry directory: {value!r}"
        ) from exc
    return resolved


def _resolve_assets(
    *,
    assignment: Mapping[str, Any],
    poster_assets: Mapping[str, Any],
    poster_assets_path: Path,
) -> dict[str, dict[str, Any]]:
    selected = [
        source_id
        for item in assignment["assignments"]
        for source_id in item["visual_source_ids"]
    ]
    registry = {
        asset["source_id"]: asset for asset in poster_assets["assets"]
    }
    if len(selected) != len(set(selected)):
        raise FlowRendererError(
            "selected visuals contain a duplicate source_id"
        )
    unknown = sorted(set(selected) - set(registry))
    if unknown:
        raise FlowRendererError(
            f"selected visuals are missing from poster_assets: {unknown}"
        )
    resolved: dict[str, dict[str, Any]] = {}
    for source_id in selected:
        asset = registry.get(source_id)
        if asset is None:
            raise FlowRendererError(f"missing selected visual {source_id!r}")
        path = _safe_asset_path(
            poster_assets_path.parent,
            asset["path"],
        )
        try:
            payload = path.read_bytes()
        except OSError as exc:
            raise FlowRendererError(
                f"cannot read selected visual {source_id!r}: {exc}"
            ) from exc
        actual = hashlib.sha256(payload).hexdigest()
        if actual != asset["sha256"]:
            raise FlowRendererError(
                f"asset hash mismatch for {source_id!r}: "
                f"expected {asset['sha256']}, got {actual}"
            )
        resolved[source_id] = {
            **asset,
            "absolute_path": path,
            "payload": payload,
            "data_uri": (
                f"data:{asset['media_type']};base64,"
                + base64.b64encode(payload).decode("ascii")
            ),
        }
    return resolved


def _resolve_logos(
    *,
    flow_text_layout: Mapping[str, Any],
    poster_assets_path: Path,
) -> list[dict[str, Any]]:
    """Resolve only source-declared identity logos; never create a fallback."""
    resolved: list[dict[str, Any]] = []
    for logo in flow_text_layout.get("header", {}).get("logos", []):
        path = _safe_asset_path(poster_assets_path.parent, logo["path"])
        try:
            payload = path.read_bytes()
        except OSError as exc:
            raise FlowRendererError(
                f"cannot read identity logo {logo['id']!r}: {exc}"
            ) from exc
        actual = hashlib.sha256(payload).hexdigest()
        if actual != logo["sha256"]:
            raise FlowRendererError(
                f"logo hash mismatch for {logo['id']!r}: "
                f"expected {logo['sha256']}, got {actual}"
            )
        resolved.append(
            {
                **dict(logo),
                "absolute_path": path,
                "data_uri": (
                    f"data:{logo['media_type']};base64,"
                    + base64.b64encode(payload).decode("ascii")
                ),
            }
        )
    return resolved


def _bbox_attributes(
    bbox: Mapping[str, Any],
) -> dict[str, str]:
    return {
        "data-bbox-x": _number(bbox["x"]),
        "data-bbox-y": _number(bbox["y"]),
        "data-bbox-width": _number(bbox["width"]),
        "data-bbox-height": _number(bbox["height"]),
    }


def _find_slot_groups(root: ET.Element) -> dict[str, ET.Element]:
    return {
        group.get("data-p2p-slot-id", ""): group
        for group in root.iter()
        if group.get("data-p2p-slot") == "true"
    }


def _text_fill(content_kind: str) -> str:
    if content_kind in {"poster_title", "authors", "affiliations"}:
        return "#ffffff"
    if content_kind == "section_title":
        return "#ffffff"
    if content_kind == "result_highlight":
        return "#244878"
    if content_kind == "figure_caption":
        return "#4b5563"
    return "#14213d"


def _render_text_block(
    parent: ET.Element,
    *,
    block: Mapping[str, Any],
    geometry_unit: str,
) -> str:
    block_id = block["id"]
    typography = block["typography"]
    lineage = block.get("lineage")
    group = ET.SubElement(
        parent,
        _tag("g"),
        {
            "id": f"render-{block_id}",
            "data-p2p-role": "text-block",
            "data-text-block-id": block_id,
            "data-slot-id": block["slot_id"],
            "data-section-id": block["section_id"] or "",
            "data-content-block-id": block.get("content_block_id", ""),
            "data-content-kind": block["content_kind"],
            "data-source-ids": " ".join(block["source_ids"]),
            "data-claim-ids": " ".join(block["claim_ids"]),
            "data-evidence-ids": " ".join(block["evidence_ids"]),
            "data-lineage-block-ids": " ".join(
                (lineage or {}).get("original_content_block_ids", [])
            ),
            "data-font-role": typography["font_role"],
            "data-font-size-pt": _number(typography["font_size_pt"]),
            "data-minimum-font-size-pt": _number(
                typography["minimum_size_pt"]
            ),
            "data-line-count": str(len(block["lines"])),
            "data-overflow": "true" if block["overflow"] else "false",
            **_bbox_attributes(block["bbox"]),
        },
    )
    font_size = points_to_unit(
        float(typography["font_size_pt"]),
        geometry_unit,
    )
    for line_box in block["line_boxes"]:
        baseline = (
            float(line_box["y"])
            + float(line_box["height"]) * 0.82
        )
        line = ET.SubElement(
            group,
            _tag("text"),
            {
                "x": _number(line_box["x"]),
                "y": _number(baseline),
                "fill": _text_fill(block["content_kind"]),
                "font-family": (
                    f"{typography['font_family']}, Arial Unicode MS, "
                    "Apple Symbols, Arial, sans-serif"
                ),
                "font-size": _number(font_size),
                "font-weight": str(typography["font_weight"]),
                "text-anchor": "start",
            },
        )
        line.text = line_box["text"]
    return group.get("id", "")


def _render_visual(
    parent: ET.Element,
    *,
    visual: Mapping[str, Any],
    asset: Mapping[str, Any],
) -> str:
    source_id = visual["source_id"]
    fitted = visual["fitted_bbox"]
    viewport = visual["viewport_bbox"]
    group = ET.SubElement(
        parent,
        _tag("g"),
        {
            "id": f"render-flow-visual-{source_id}",
            "data-p2p-role": "visual",
            "data-source-id": source_id,
            "data-slot-id": visual["slot_id"],
            "data-section-id": visual["section_id"],
            "data-display-role": visual["display_role"],
            "data-asset-sha256": asset["sha256"],
            "data-embed-status": "embedded",
            "data-fit": "contain",
            "data-crop": "false",
            "data-effective-coverage-ratio": _number(
                visual["effective_coverage_ratio"]
            ),
            "data-min-readable-height": _number(
                visual["min_readable_height"]
            ),
            "data-readable": "true" if visual["readable"] else "false",
            "data-caption-content-block-id": visual[
                "caption_content_block_id"
            ],
            **_bbox_attributes(viewport),
            "data-fitted-bbox-x": _number(fitted["x"]),
            "data-fitted-bbox-y": _number(fitted["y"]),
            "data-fitted-bbox-width": _number(fitted["width"]),
            "data-fitted-bbox-height": _number(fitted["height"]),
        },
    )
    ET.SubElement(
        group,
        _tag("rect"),
        {
            "x": _number(viewport["x"]),
            "y": _number(viewport["y"]),
            "width": _number(viewport["width"]),
            "height": _number(viewport["height"]),
            "fill": "#ffffff",
            "stroke": "#d1d5db",
            "stroke-width": "0.8",
        },
    )
    ET.SubElement(
        group,
        _tag("image"),
        {
            "id": f"asset-flow-image-{source_id}",
            "data-source-id": source_id,
            "data-asset-sha256": asset["sha256"],
            "data-embed-status": "embedded",
            "x": _number(fitted["x"]),
            "y": _number(fitted["y"]),
            "width": _number(fitted["width"]),
            "height": _number(fitted["height"]),
            "href": asset["data_uri"],
            "preserveAspectRatio": "xMidYMid meet",
        },
    )
    return group.get("id", "")


def _render_brand_logos(
    parent: ET.Element,
    *,
    logos: list[Mapping[str, Any]],
    bbox: Mapping[str, Any],
) -> list[dict[str, Any]]:
    if not logos:
        return []
    gap = 6.0
    padding = 4.0
    available_width = max(
        0.01,
        float(bbox["width"]) - 2 * padding - gap * (len(logos) - 1),
    )
    cell_width = available_width / len(logos)
    height = max(0.01, float(bbox["height"]) - 2 * padding)
    records: list[dict[str, Any]] = []
    for index, logo in enumerate(logos):
        logo_box = {
            "x": float(bbox["x"]) + padding + index * (cell_width + gap),
            "y": float(bbox["y"]) + padding,
            "width": cell_width,
            "height": height,
        }
        image = ET.SubElement(
            parent,
            _tag("image"),
            {
                "id": f"identity-{logo['id']}",
                "data-p2p-role": "identity-logo",
                "data-logo-id": logo["id"],
                "data-asset-sha256": logo["sha256"],
                "data-embed-status": "embedded",
                "x": _number(logo_box["x"]),
                "y": _number(logo_box["y"]),
                "width": _number(logo_box["width"]),
                "height": _number(logo_box["height"]),
                "href": logo["data_uri"],
                "preserveAspectRatio": "xMidYMid meet",
                "aria-label": logo["alt_text"],
            },
        )
        records.append(
            {
                "logo_id": logo["id"],
                "path": logo["path"],
                "media_type": logo["media_type"],
                "sha256": logo["sha256"],
                "alt_text": logo["alt_text"],
                "bbox": {
                    key: round(float(value), 4)
                    for key, value in logo_box.items()
                },
                "embed_status": "embedded",
                "svg_element_id": image.get("id"),
            }
        )
    return records


def render_flow_svg(
    *,
    template: ParsedTemplate,
    assignment: Mapping[str, Any],
    flow_layout: Mapping[str, Any],
    fitted_content: Mapping[str, Any],
    flow_text_layout: Mapping[str, Any],
    poster_assets: Mapping[str, Any],
    poster_assets_path: str | Path,
) -> tuple[bytes, dict[str, Any]]:
    """Render only supplied, validated geometry/text/assets."""
    documents = (
        assignment,
        flow_layout,
        fitted_content,
        flow_text_layout,
        poster_assets,
    )
    if len({value.get("document_id") for value in documents}) != 1:
        raise FlowRendererError("Renderer input document_id values differ")
    if flow_layout.get("status") != "feasible":
        raise FlowRendererError("Renderer requires feasible flow_layout")
    if flow_text_layout.get("quality", {}).get("status") != "complete":
        raise FlowRendererError(
            "Renderer requires complete flow_text_layout"
        )
    if (
        assignment.get("template_id") != template.template_id
        or fitted_content.get("template_id") != template.template_id
        or flow_text_layout.get("template", {}).get("template_id")
        != template.template_id
    ):
        raise FlowRendererError("Renderer input template IDs differ")

    resolved_assets = _resolve_assets(
        assignment=assignment,
        poster_assets=poster_assets,
        poster_assets_path=Path(poster_assets_path).expanduser().resolve(),
    )
    resolved_logos = _resolve_logos(
        flow_text_layout=flow_text_layout,
        poster_assets_path=Path(poster_assets_path).expanduser().resolve(),
    )
    tree = build_scaffold_tree(template, dict(flow_layout), mode="clean")
    root = tree.getroot()
    root.set("width", f"{_number(template.canvas.width)}{template.unit}")
    root.set("height", f"{_number(template.canvas.height)}{template.unit}")
    root.set(
        "viewBox",
        f"0 0 {_number(template.canvas.width)} "
        f"{_number(template.canvas.height)}",
    )
    root.set("role", "img")
    root.set("aria-label", "ReAct SVG Flow experimental poster")
    root.set("data-p2p-artifact-type", "poster_flow")
    root.set("data-p2p-flow-backend-id", FLOW_BACKEND_ID)
    root.set("data-p2p-flow-backend-version", FLOW_BACKEND_VERSION)
    root.set("data-p2p-template-id", template.template_id)
    root.set("data-p2p-template-version", template.template_version)
    root.set("data-p2p-geometry-source", "flow_layout.json")
    root.set("data-p2p-typography-source", "flow_text_layout.json")
    title = ET.SubElement(root, _tag("title"))
    title.text = "ReAct SVG Flow experimental poster"
    description = ET.SubElement(root, _tag("desc"))
    description.text = (
        "Deterministic experimental render from validated Slot Assignment, "
        "vertical Flow Layout, fitted content, typography, and embedded assets."
    )

    slot_groups = _find_slot_groups(root)
    layout_slots = {
        slot["slot_id"]: slot for slot in flow_layout["slots"]
    }
    assignments = {
        item["slot_id"]: item for item in assignment["assignments"]
    }
    text_by_slot: dict[str, list[Mapping[str, Any]]] = {}
    for block in flow_text_layout["text_blocks"]:
        text_by_slot.setdefault(block["slot_id"], []).append(block)
    visuals_by_slot: dict[str, list[Mapping[str, Any]]] = {}
    for visual in flow_text_layout["visuals"]:
        visuals_by_slot.setdefault(visual["slot_id"], []).append(visual)
    slot_records: list[dict[str, Any]] = []
    text_records: list[dict[str, Any]] = []
    visual_records: list[dict[str, Any]] = []
    logo_records: list[dict[str, Any]] = []

    for template_slot in template.slots:
        group = slot_groups[template_slot.id]
        layout_slot = layout_slots[template_slot.id]
        assigned = assignments.get(template_slot.id)
        group.set("data-p2p-role", "slot")
        group.set("data-slot-id", template_slot.id)
        group.set("data-section-id", layout_slot["section_id"] or "")
        group.set("data-placement", template_slot.placement)
        group.set("data-content-type", layout_slot["content_type"] or "")
        group.set("data-required", str(template_slot.budget.required).lower())
        group.set("data-empty", "false" if assigned else "true")
        for key, value in _bbox_attributes(layout_slot["bbox"]).items():
            group.set(key, value)
        if assigned is not None:
            refs = assigned["source_refs"]
            group.set("data-display-role", assigned["display_role"])
            group.set("data-priority", assigned["priority"])
            group.set("data-source-ids", " ".join(refs["source_ids"]))
            group.set("data-claim-ids", " ".join(refs["claim_ids"]))
            group.set(
                "data-evidence-ids", " ".join(refs["evidence_ids"])
            )
            group.set("data-render-status", "populated")
        elif template_slot.placement == "flow":
            group.set("data-render-status", "empty_optional")
            group.set("opacity", "0")
        elif template_slot.id == "brand-footer-slot":
            if resolved_logos:
                group.set("data-render-status", "populated_brand_assets")
                logo_records.extend(
                    _render_brand_logos(
                        group,
                        logos=resolved_logos,
                        bbox=layout_slot["bbox"],
                    )
                )
            else:
                group.set("data-render-status", "empty_optional_anchor")
                group.set("opacity", "0")
        else:
            group.set("data-render-status", "populated_header")

        for visual in visuals_by_slot.get(template_slot.id, []):
            source_id = visual["source_id"]
            svg_id = _render_visual(
                group,
                visual=visual,
                asset=resolved_assets[source_id],
            )
            asset = resolved_assets[source_id]
            visual_records.append(
                {
                    **dict(visual),
                    "asset_type": asset["asset_type"],
                    "resolved_path": asset["path"],
                    "media_type": asset["media_type"],
                    "asset_sha256": asset["sha256"],
                    "embed_status": "embedded",
                    "svg_element_id": svg_id,
                }
            )
        for block in text_by_slot.get(template_slot.id, []):
            svg_id = _render_text_block(
                group,
                block=block,
                geometry_unit=template.unit,
            )
            text_records.append(
                {
                    "text_block_id": block["id"],
                    "slot_id": block["slot_id"],
                    "section_id": block["section_id"],
                    "content_block_id": block.get("content_block_id"),
                    "content_kind": block["content_kind"],
                    "source_ids": block["source_ids"],
                    "claim_ids": block["claim_ids"],
                    "evidence_ids": block["evidence_ids"],
                    "lineage": block["lineage"],
                    "font_role": block["typography"]["font_role"],
                    "font_size_pt": block["typography"]["font_size_pt"],
                    "minimum_font_size_pt": block["typography"][
                        "minimum_size_pt"
                    ],
                    "line_count": len(block["lines"]),
                    "bbox": block["bbox"],
                    "overflow_status": block["overflow"],
                    "svg_element_id": svg_id,
                }
            )
        slot_records.append(
            {
                "slot_id": template_slot.id,
                "section_id": layout_slot["section_id"],
                "placement": template_slot.placement,
                "column_id": template_slot.column_id,
                "flow_group_id": template_slot.flow_group_id,
                "order": template_slot.order,
                "required": template_slot.budget.required,
                "empty": assigned is None
                and template_slot.placement == "flow",
                "bbox": layout_slot["bbox"],
                "svg_element_id": group.get("id"),
                "render_status": group.get("data-render-status"),
            }
        )

    for element in root.iter():
        if element.text is not None and not element.text.strip():
            element.text = None
        if element.tail is not None and not element.tail.strip():
            element.tail = None
    ET.indent(tree, space="  ")
    payload = ET.tostring(
        root,
        encoding="utf-8",
        xml_declaration=True,
    )
    render_data = {
        "header": {
            **dict(flow_text_layout["header"]),
            "render_status": "rendered",
            "rendered_logos": logo_records,
            "text_block_ids": [
                block["id"]
                for block in flow_text_layout["text_blocks"]
                if block["slot_id"] == flow_text_layout["header"]["slot_id"]
            ],
        },
        "slots": slot_records,
        "visuals": visual_records,
        "texts": text_records,
    }
    return payload, render_data


def _write_bytes_atomic(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=path.parent,
    )
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, path)
    finally:
        temporary = Path(name)
        if temporary.exists():
            temporary.unlink()


def build_flow_render_outputs(
    *,
    template: ParsedTemplate,
    assignment_path: str | Path,
    flow_layout_path: str | Path,
    fitted_content_path: str | Path,
    flow_text_layout_path: str | Path,
    poster_assets_path: str | Path,
    svg_output_path: str | Path,
    manifest_output_path: str | Path,
) -> tuple[Path, dict[str, Any]]:
    """Render SVG and a hash-locked experimental manifest."""
    paths = {
        "slot_assignment": Path(assignment_path).expanduser().resolve(),
        "flow_layout": Path(flow_layout_path).expanduser().resolve(),
        "fitted_content": Path(fitted_content_path).expanduser().resolve(),
        "flow_text_layout": Path(
            flow_text_layout_path
        ).expanduser().resolve(),
        "poster_assets": Path(poster_assets_path).expanduser().resolve(),
    }
    assignment = load_json_object(paths["slot_assignment"])
    flow_layout = load_json_object(paths["flow_layout"])
    fitted_content = load_json_object(paths["fitted_content"])
    flow_text_layout = load_json_object(paths["flow_text_layout"])
    poster_assets = load_json_object(paths["poster_assets"])
    payload, records = render_flow_svg(
        template=template,
        assignment=assignment,
        flow_layout=flow_layout,
        fitted_content=fitted_content,
        flow_text_layout=flow_text_layout,
        poster_assets=poster_assets,
        poster_assets_path=paths["poster_assets"],
    )
    svg_path = Path(svg_output_path).expanduser().resolve()
    _write_bytes_atomic(svg_path, payload)
    source = {
        "template_svg": {
            "path": template.svg_path.name,
            "sha256": template.svg_sha256,
            "schema_version": template.template_version,
        },
        "template_manifest": {
            "path": template.manifest_path.name,
            "sha256": template.manifest_sha256,
            "schema_version": "1.4.0",
        },
        **{
            name: {
                "path": path.name,
                "sha256": file_sha256(path),
                "schema_version": load_json_object(path).get(
                    "schema_version"
                ),
            }
            for name, path in paths.items()
        },
        "svg": {
            "path": svg_path.name,
            "sha256": file_sha256(svg_path),
        },
    }
    expected_content_count = sum(
        len(section["content_blocks"])
        for section in fitted_content["sections"]
    )
    expected_visual_count = sum(
        len(item["visual_source_ids"])
        for item in assignment["assignments"]
    )
    manifest = {
        "artifact_type": (
            "paper2poster.experimental.svg_flow.flow_render_manifest"
        ),
        "schema_version": FLOW_RENDER_MANIFEST_VERSION,
        "document_id": assignment["document_id"],
        "source": source,
        "provenance": {
            "method": "deterministic_svg_population",
            "module": "experimental_svg_flow_renderer",
            "skill": "paper2poster",
            "skill_version": "1.0.0",
            "renderer_id": FLOW_BACKEND_ID,
            "renderer_version": FLOW_BACKEND_VERSION,
            "generated_at": _utc_now(),
        },
        "template": {
            "template_id": template.template_id,
            "template_version": template.template_version,
            "flow_backend_version": FLOW_BACKEND_VERSION,
            "geometry_truth": "flow_layout.json",
            "surface_policy": template.surface_policy.as_dict(),
        },
        "header": records["header"],
        "slots": records["slots"],
        "visuals": records["visuals"],
        "texts": records["texts"],
        "quality": {
            "slot_coverage_complete": len(records["slots"])
            == len(template.slots),
            "section_coverage_complete": len(
                [
                    value
                    for value in records["slots"]
                    if value["section_id"] is not None
                ]
            )
            == len(fitted_content["sections"]),
            "visual_coverage_complete": len(records["visuals"])
            == expected_visual_count,
            "text_coverage_complete": len(
                [
                    record
                    for record in records["texts"]
                    if record["content_block_id"] is not None
                ]
            )
            == expected_content_count,
            "all_assets_embedded": all(
                record["embed_status"] == "embedded"
                for record in records["visuals"]
            ),
            "no_content_rewrite": True,
        },
    }
    schema_errors = validation_errors(
        manifest,
        load_json_object(FLOW_RENDER_MANIFEST_SCHEMA_PATH),
    )
    if schema_errors:
        details = "; ".join(
            f"{item['path']}: {item['message']}"
            for item in schema_errors[:20]
        )
        raise FlowRendererError(
            f"flow_render_manifest violates schema: {details}"
        )
    write_json_atomic(manifest_output_path, manifest)
    return svg_path, manifest


__all__ = [
    "FLOW_BACKEND_ID",
    "FLOW_BACKEND_VERSION",
    "FlowRendererError",
    "build_flow_render_outputs",
    "render_flow_svg",
]
