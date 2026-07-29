#!/usr/bin/env python3
"""Formal deterministic, template-aware SVG Renderer for Module 4.

The renderer consumes only validated Module 4 contracts plus immutable
poster_content.json and poster_assets.json. It never reselects assets, rewrites
text, calls a model, or derives new geometry. Selected assets are resolved,
hash-checked, and embedded before any output is published.
"""

from __future__ import annotations

import argparse
import base64
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
from typing import Any, cast
import xml.etree.ElementTree as ET


MODULE4_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = MODULE4_ROOT.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module3.common import (  # noqa: E402
    content_schema,
    file_sha256,
    load_json_object,
    validation_errors,
    write_json_atomic,
)
from module3.validate_poster_assets import poster_assets_schema  # noqa: E402
from module4.design_system import font_role  # noqa: E402
from module4.layout_engine import validate_layout_document  # noqa: E402
from module4.render_validator import compute_render_report  # noqa: E402
from module4.svg_preview_renderer import render_svg_preview  # noqa: E402
from module4.template_loader import Template, load_template  # noqa: E402
from module4.text_measurement import (  # noqa: E402
    UnicodeTextMeasurer,
    points_to_unit,
    unit_to_points,
    wrap_text,
)
from module4.typography_engine import validate_text_layout_document  # noqa: E402


DEFAULT_RENDER_MANIFEST_SCHEMA_PATH = (
    MODULE4_ROOT / "schemas" / "render-manifest.schema.json"
)
RENDER_MANIFEST_SCHEMA_VERSION = "3.0.0"
RENDERER_ID = "paper2poster.template_aware_svg"
RENDERER_VERSION = "1.0.0"
SVG_NAMESPACE = "http://www.w3.org/2000/svg"
EPSILON = 1e-6
ET.register_namespace("", SVG_NAMESPACE)


STYLE_THEMES: dict[str, dict[str, str]] = {
    "asymmetric_column_field": {
        "background": "#F4F7FA",
        "ink": "#17324D",
        "muted": "#526C80",
        "primary": "#0B4F6C",
        "accent": "#0E9F9A",
        "warm": "#E9A23B",
        "surface": "#FFFFFF",
        "surface_alt": "#EAF2F7",
        "focal": "#DDECF3",
        "rule": "#A9BEC9",
    },
    "center_stage": {
        "background": "#F7F5F2",
        "ink": "#26324A",
        "muted": "#59657A",
        "primary": "#334E8C",
        "accent": "#DF6C55",
        "warm": "#D9A441",
        "surface": "#FFFEFC",
        "surface_alt": "#EEEAF4",
        "focal": "#E0E6F5",
        "rule": "#B8B4C3",
    },
    "horizontal_story_path": {
        "background": "#F7F7F2",
        "ink": "#163B43",
        "muted": "#5A6E6E",
        "primary": "#176B72",
        "accent": "#D68C45",
        "warm": "#E9C46A",
        "surface": "#FFFEF8",
        "surface_alt": "#E9F2EF",
        "focal": "#DCECE7",
        "rule": "#AABCB6",
    },
}


@dataclass(frozen=True, slots=True)
class ResolvedAsset:
    source_id: str
    asset_type: str
    registry_path: str
    absolute_path: Path
    media_type: str
    sha256: str
    payload: bytes

    @property
    def data_uri(self) -> str:
        encoded = base64.b64encode(self.payload).decode("ascii")
        return f"data:{self.media_type};base64,{encoded}"


@dataclass(frozen=True, slots=True)
class ResolvedLogo:
    logo_id: str
    registry_path: str
    absolute_path: Path
    media_type: str
    sha256: str
    alt_text: str
    payload: bytes

    @property
    def data_uri(self) -> str:
        encoded = base64.b64encode(self.payload).decode("ascii")
        return f"data:{self.media_type};base64,{encoded}"


@dataclass(frozen=True, slots=True)
class RenderInputs:
    template: Template
    layout: Mapping[str, Any]
    text_layout: Mapping[str, Any]
    poster_content: Mapping[str, Any]
    poster_assets: Mapping[str, Any]
    template_path: Path
    layout_path: Path
    text_layout_path: Path
    poster_content_path: Path
    poster_assets_path: Path
    assets: Mapping[str, ResolvedAsset]
    logos: Mapping[str, ResolvedLogo]


class SvgRendererError(RuntimeError):
    """Base class for formal Renderer failures."""


class SvgRendererInputError(SvgRendererError):
    """Raised when one or more immutable Renderer inputs are inconsistent."""


class AssetResolutionError(SvgRendererInputError):
    """Raised when a selected asset cannot be resolved and verified."""


class SvgRendererOutputError(SvgRendererError):
    """Raised when a generated artifact fails its deterministic contract."""


def _svg_tag(name: str) -> str:
    return f"{{{SVG_NAMESPACE}}}{name}"


def _rounded(value: float) -> float:
    rounded = round(float(value), 6)
    return 0.0 if abs(rounded) < EPSILON else rounded


def _number(value: Any) -> str:
    return f"{_rounded(float(value)):.6f}".rstrip("0").rstrip(".")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _canonical_sha256(value: Any) -> str:
    encoded = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _source_label(path: Path) -> str:
    resolved = path.expanduser().resolve()
    try:
        return resolved.relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return resolved.name


def _safe_resolve_asset(base: Path, relative_path: str) -> Path:
    candidate = Path(relative_path)
    if candidate.is_absolute() or ".." in candidate.parts:
        raise AssetResolutionError(
            f"Unsafe asset path {relative_path!r}"
        )
    root = base.resolve()
    resolved = (root / candidate).resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise AssetResolutionError(
            f"Asset path escapes registry directory: {relative_path!r}"
        ) from exc
    return resolved


def _artifact_hash_matches(
    declared: str,
    *,
    path: Path,
    value: Mapping[str, Any],
) -> bool:
    return declared in {file_sha256(path), _canonical_sha256(value)}


def _format_schema_errors(
    label: str,
    errors: Sequence[Mapping[str, Any]],
) -> str:
    details = "; ".join(
        f"{error.get('path', '$')}: {error.get('message', 'invalid')}"
        for error in errors[:12]
    )
    return f"{label}: {details}"


def _resolve_assets(
    poster_assets: Mapping[str, Any],
    *,
    poster_assets_path: Path,
    layout: Mapping[str, Any],
) -> dict[str, ResolvedAsset]:
    registry = {
        cast(str, asset["source_id"]): asset
        for asset in cast(
            list[Mapping[str, Any]],
            poster_assets["assets"],
        )
    }
    selected = [
        cast(str, visual["source_id"])
        for visual in cast(
            list[Mapping[str, Any]],
            layout["visual_elements"],
        )
    ]
    if selected != list(registry):
        raise AssetResolutionError(
            "poster_assets registry must exactly match layout visual order; "
            f"layout={selected}, registry={list(registry)}"
        )
    resolved: dict[str, ResolvedAsset] = {}
    visual_by_id = {
        cast(str, visual["source_id"]): visual
        for visual in cast(
            list[Mapping[str, Any]],
            layout["visual_elements"],
        )
    }
    for source_id in selected:
        asset = registry[source_id]
        path = _safe_resolve_asset(
            poster_assets_path.parent,
            cast(str, asset["path"]),
        )
        try:
            payload = path.read_bytes()
        except OSError as exc:
            raise AssetResolutionError(
                f"Selected visual {source_id!r} cannot be read at {path}: {exc}"
            ) from exc
        if not payload:
            raise AssetResolutionError(
                f"Selected visual {source_id!r} resolves to an empty file"
            )
        actual_hash = hashlib.sha256(payload).hexdigest()
        declared_hash = cast(str, asset["sha256"])
        if actual_hash != declared_hash:
            raise AssetResolutionError(
                f"Selected visual {source_id!r} hash mismatch: "
                f"registry={declared_hash}, actual={actual_hash}"
            )
        layout_visual = visual_by_id[source_id]
        if (
            layout_visual["asset_ref"] != asset["path"]
            or layout_visual["asset_sha256"] != declared_hash
            or layout_visual["element_type"] != asset["asset_type"]
        ):
            raise AssetResolutionError(
                f"Selected visual {source_id!r} metadata differs between "
                "layout.json and poster_assets.json"
            )
        resolved[source_id] = ResolvedAsset(
            source_id=source_id,
            asset_type=cast(str, asset["asset_type"]),
            registry_path=cast(str, asset["path"]),
            absolute_path=path,
            media_type=cast(str, asset["media_type"]),
            sha256=actual_hash,
            payload=payload,
        )
    return resolved


def _resolve_logos(
    poster_content: Mapping[str, Any],
    *,
    poster_content_path: Path,
) -> dict[str, ResolvedLogo]:
    logo_entries = cast(
        list[Mapping[str, Any]],
        cast(Mapping[str, Any], poster_content["poster_identity"])["logos"],
    )
    resolved: dict[str, ResolvedLogo] = {}
    for logo in logo_entries:
        logo_id = cast(str, logo["id"])
        if logo_id in resolved:
            raise AssetResolutionError(
                f"poster_identity logo ID {logo_id!r} is duplicated"
            )
        registry_path = cast(str, logo["path"])
        path = _safe_resolve_asset(
            poster_content_path.parent,
            registry_path,
        )
        try:
            payload = path.read_bytes()
        except OSError as exc:
            raise AssetResolutionError(
                f"Header logo {logo_id!r} cannot be read at {path}: {exc}"
            ) from exc
        if not payload:
            raise AssetResolutionError(
                f"Header logo {logo_id!r} resolves to an empty file"
            )
        actual_hash = hashlib.sha256(payload).hexdigest()
        declared_hash = cast(str, logo["sha256"])
        if actual_hash != declared_hash:
            raise AssetResolutionError(
                f"Header logo {logo_id!r} hash mismatch: "
                f"poster_identity={declared_hash}, actual={actual_hash}"
            )
        resolved[logo_id] = ResolvedLogo(
            logo_id=logo_id,
            registry_path=registry_path,
            absolute_path=path,
            media_type=cast(str, logo["media_type"]),
            sha256=actual_hash,
            alt_text=cast(str, logo["alt_text"]),
            payload=payload,
        )
    return resolved


def load_render_inputs(
    template_path: str | Path,
    layout_path: str | Path,
    text_layout_path: str | Path,
    poster_content_path: str | Path,
    poster_assets_path: str | Path,
) -> RenderInputs:
    """Load, validate, and cross-check all five formal Renderer inputs."""
    resolved_template_path = Path(template_path).expanduser().resolve()
    resolved_layout_path = Path(layout_path).expanduser().resolve()
    resolved_text_path = Path(text_layout_path).expanduser().resolve()
    resolved_content_path = Path(poster_content_path).expanduser().resolve()
    resolved_assets_path = Path(poster_assets_path).expanduser().resolve()
    template = load_template(resolved_template_path)
    layout = load_json_object(resolved_layout_path)
    text_layout = load_json_object(resolved_text_path)
    poster_content = load_json_object(resolved_content_path)
    poster_assets = load_json_object(resolved_assets_path)

    errors: list[str] = []
    layout_errors = validate_layout_document(layout)
    if layout_errors:
        errors.append(
            "layout.json: "
            + "; ".join(
                f"{issue.path}: {issue.message}"
                for issue in layout_errors[:12]
            )
        )
    content_errors = validation_errors(poster_content, content_schema())
    if content_errors:
        errors.append(
            _format_schema_errors("poster_content.json", content_errors)
        )
    assets_errors = validation_errors(
        poster_assets,
        poster_assets_schema(),
    )
    if assets_errors:
        errors.append(
            _format_schema_errors("poster_assets.json", assets_errors)
        )
    if not errors:
        text_errors = validate_text_layout_document(
            text_layout,
            layout=layout,
            poster_content=poster_content,
        )
        if text_errors:
            errors.append(
                "text_layout.json: "
                + "; ".join(
                    f"{issue.path}: {issue.message}"
                    for issue in text_errors[:12]
                )
            )
    document_ids = {
        cast(str, artifact["document_id"])
        for artifact in (layout, text_layout, poster_content, poster_assets)
    }
    if len(document_ids) != 1:
        errors.append("all Renderer inputs must have the same document_id")
    if layout["layout_type"] != template.compatibility.layout_type:
        errors.append(
            "template layout_type does not match layout.json"
        )
    layout_source = cast(Mapping[str, Any], layout["source"])
    if (
        layout_source["template_id"] != template.template_id
        or layout_source["template_version"] != template.template_version
        or layout_source["template_schema_version"] != template.schema_version
    ):
        errors.append("layout template identity/version does not match input")
    if layout_source["template_sha256"] != file_sha256(
        resolved_template_path
    ):
        errors.append("layout template hash does not match template.json")
    for label, declared, path, value in (
        (
            "poster_content",
            cast(str, layout_source["poster_content_sha256"]),
            resolved_content_path,
            poster_content,
        ),
        (
            "poster_assets",
            cast(str, layout_source["poster_assets_sha256"]),
            resolved_assets_path,
            poster_assets,
        ),
    ):
        if not _artifact_hash_matches(
            declared,
            path=path,
            value=cast(Mapping[str, Any], value),
        ):
            errors.append(f"layout source hash for {label} does not match")
    text_source = cast(Mapping[str, Any], text_layout["source"])
    for label, declared, path, value in (
        (
            "layout",
            cast(str, text_source["layout_sha256"]),
            resolved_layout_path,
            layout,
        ),
        (
            "poster_content",
            cast(str, text_source["poster_content_sha256"]),
            resolved_content_path,
            poster_content,
        ),
    ):
        if not _artifact_hash_matches(
            declared,
            path=path,
            value=cast(Mapping[str, Any], value),
        ):
            errors.append(f"text layout source hash for {label} does not match")
    if cast(Mapping[str, Any], text_layout["quality"])["status"] != "complete":
        errors.append("text_layout quality must be complete before rendering")
    if errors:
        raise SvgRendererInputError("\n".join(f"- {error}" for error in errors))
    assets = _resolve_assets(
        poster_assets,
        poster_assets_path=resolved_assets_path,
        layout=layout,
    )
    logos = _resolve_logos(
        poster_content,
        poster_content_path=resolved_content_path,
    )
    return RenderInputs(
        template=template,
        layout=layout,
        text_layout=text_layout,
        poster_content=poster_content,
        poster_assets=poster_assets,
        template_path=resolved_template_path,
        layout_path=resolved_layout_path,
        text_layout_path=resolved_text_path,
        poster_content_path=resolved_content_path,
        poster_assets_path=resolved_assets_path,
        assets=assets,
        logos=logos,
    )


def _add_rect(
    parent: ET.Element,
    geometry: Mapping[str, Any],
    *,
    fill: str,
    stroke: str = "none",
    stroke_width: float = 0.0,
    radius: float = 0.0,
    opacity: float | None = None,
    extra: Mapping[str, str] | None = None,
) -> ET.Element:
    attributes = {
        "x": _number(geometry["x"]),
        "y": _number(geometry["y"]),
        "width": _number(geometry["width"]),
        "height": _number(geometry["height"]),
        "fill": fill,
        "stroke": stroke,
        "stroke-width": _number(stroke_width),
    }
    if radius > 0:
        attributes["rx"] = _number(radius)
        attributes["ry"] = _number(radius)
    if opacity is not None:
        attributes["opacity"] = _number(opacity)
    if extra:
        attributes.update(extra)
    return ET.SubElement(parent, _svg_tag("rect"), attributes)


def _managed_attributes(
    *,
    element_id: str,
    role: str,
    layout_id: str,
    geometry: Mapping[str, Any],
) -> dict[str, str]:
    return {
        "id": element_id,
        "data-p2p-role": role,
        "data-layout-id": layout_id,
        "data-bbox-x": _number(geometry["x"]),
        "data-bbox-y": _number(geometry["y"]),
        "data-bbox-width": _number(geometry["width"]),
        "data-bbox-height": _number(geometry["height"]),
        "data-overflow": "false",
    }


def _region_emphasis(template: Template, region_id: str) -> str:
    return template.region(region_id).preferences.emphasis


def _display_role(
    section: Mapping[str, Any],
    *,
    visuals_by_section: Mapping[str, Sequence[Mapping[str, Any]]],
    blocks_by_section: Mapping[str, Sequence[Mapping[str, Any]]],
) -> str:
    section_id = cast(str, section["id"])
    composition = cast(str, section["composition"])
    if visuals_by_section.get(section_id):
        if composition in {"comparison_pair", "result_grid"}:
            return "evidence"
        return "visual"
    evidence_kinds = {
        "key_number",
        "comparison",
        "result_highlight",
        "takeaway",
    }
    if composition == "highlight_with_evidence" or any(
        block["content_kind"] in evidence_kinds
        for block in blocks_by_section.get(section_id, ())
    ):
        return "evidence"
    return "standard"


def _surface_style(
    *,
    topology_kind: str,
    emphasis: str,
    display_role: str,
    section_index: int,
    region_id: str,
) -> str:
    if topology_kind == "asymmetric_columns":
        if emphasis == "focal":
            return "column_focal"
        if display_role == "visual":
            return "column_visual"
        if display_role == "evidence":
            return "column_evidence"
        return "column_open"
    if topology_kind == "focal_center":
        if emphasis == "focal":
            return "center_stage"
        if region_id == "bottom_evidence":
            return "evidence_strip"
        return "support_rail"
    if topology_kind in {
        "horizontal_story_path",
        "alternating_story_nodes",
    }:
        if display_role == "visual":
            return "visual_node"
        if display_role == "evidence":
            return "evidence_node"
        return "story_node_a" if section_index % 2 else "story_node_b"
    return "section"


def _surface_palette(
    style: str,
    theme: Mapping[str, str],
) -> tuple[str, str, float, float]:
    if style in {"center_stage", "column_focal", "visual_node"}:
        return theme["focal"], theme["primary"], 2.2, 8.0
    if style in {"evidence_strip", "column_evidence", "evidence_node"}:
        return theme["surface_alt"], theme["warm"], 1.7, 6.0
    if style in {"support_rail", "column_visual", "story_node_b"}:
        return theme["surface"], theme["accent"], 1.2, 5.0
    if style == "column_open":
        return "none", theme["rule"], 0.8, 0.0
    return theme["surface"], theme["rule"], 1.0, 5.0


def _render_defs(root: ET.Element, theme: Mapping[str, str]) -> None:
    defs = ET.SubElement(root, _svg_tag("defs"))
    marker = ET.SubElement(
        defs,
        _svg_tag("marker"),
        {
            "id": "p2p-arrow",
            "viewBox": "0 0 10 10",
            "refX": "8.5",
            "refY": "5",
            "markerWidth": "6",
            "markerHeight": "6",
            "orient": "auto-start-reverse",
        },
    )
    ET.SubElement(
        marker,
        _svg_tag("path"),
        {
            "d": "M 0 0 L 10 5 L 0 10 z",
            "fill": theme["accent"],
        },
    )


def _render_macro_regions(
    root: ET.Element,
    *,
    inputs: RenderInputs,
    theme: Mapping[str, str],
) -> None:
    topology = inputs.template.layout.topology.kind
    for region in cast(
        list[Mapping[str, Any]],
        inputs.layout["regions"],
    ):
        emphasis = _region_emphasis(inputs.template, cast(str, region["id"]))
        group = ET.SubElement(
            root,
            _svg_tag("g"),
            {
                "id": f"macro-region-{region['id']}",
                "data-p2p-decor-role": (
                    "focal-region"
                    if emphasis == "focal"
                    else "macro-region"
                ),
                "data-region-id": cast(str, region["id"]),
                "data-region-role": cast(str, region["role"]),
                "data-emphasis": emphasis,
            },
        )
        if region["role"] == "header":
            _add_rect(
                group,
                region,
                fill=theme["primary"],
                radius=(
                    10.0
                    if topology == "focal_center"
                    else 4.0
                    if topology == "asymmetric_columns"
                    else 18.0
                ),
            )
            accent_width = min(18.0, float(region["width"]) * 0.08)
            _add_rect(
                group,
                {
                    "x": region["x"],
                    "y": region["y"],
                    "width": accent_width,
                    "height": region["height"],
                },
                fill=theme["accent"],
                radius=4.0,
            )
        elif region["role"] == "footer":
            ET.SubElement(
                group,
                _svg_tag("line"),
                {
                    "x1": _number(region["x"]),
                    "y1": _number(float(region["y"]) + 2.0),
                    "x2": _number(float(region["x"]) + float(region["width"])),
                    "y2": _number(float(region["y"]) + 2.0),
                    "stroke": theme["rule"],
                    "stroke-width": "1",
                },
            )
        elif topology == "asymmetric_columns":
            if emphasis == "focal":
                _add_rect(
                    group,
                    region,
                    fill=theme["focal"],
                    opacity=0.42,
                    radius=5.0,
                )
            else:
                ET.SubElement(
                    group,
                    _svg_tag("line"),
                    {
                        "x1": _number(region["x"]),
                        "y1": _number(region["y"]),
                        "x2": _number(region["x"]),
                        "y2": _number(
                            float(region["y"]) + float(region["height"])
                        ),
                        "stroke": theme["rule"],
                        "stroke-width": "0.8",
                    },
                )
        elif topology == "focal_center":
            _add_rect(
                group,
                region,
                fill=(
                    theme["focal"]
                    if emphasis == "focal"
                    else theme["surface_alt"]
                    if region["id"] == "bottom_evidence"
                    else theme["surface"]
                ),
                stroke=(
                    theme["primary"]
                    if emphasis == "focal"
                    else theme["rule"]
                ),
                stroke_width=1.0 if emphasis != "focal" else 2.2,
                radius=9.0 if emphasis == "focal" else 5.0,
                opacity=0.62,
            )
        else:
            _add_rect(
                group,
                region,
                fill=(
                    theme["focal"]
                    if emphasis == "focal"
                    else "none"
                ),
                stroke=theme["rule"],
                stroke_width=0.8,
                radius=14.0,
                opacity=0.35 if emphasis == "focal" else 1.0,
            )


def _render_connectors(
    root: ET.Element,
    *,
    inputs: RenderInputs,
    theme: Mapping[str, str],
) -> None:
    policy = inputs.template.layout.topology.connector_policy
    if policy == "none":
        return
    sections = sorted(
        cast(list[Mapping[str, Any]], inputs.layout["sections"]),
        key=lambda item: cast(int, item["reading_order_index"]),
    )
    for index, (left, right) in enumerate(
        zip(sections, sections[1:]),
        start=1,
    ):
        left_center = (
            float(left["x"]) + float(left["width"]) / 2,
            float(left["y"]) + float(left["height"]) / 2,
        )
        right_center = (
            float(right["x"]) + float(right["width"]) / 2,
            float(right["y"]) + float(right["height"]) / 2,
        )
        middle_x = (left_center[0] + right_center[0]) / 2
        path = (
            f"M {_number(left_center[0])} {_number(left_center[1])} "
            f"C {_number(middle_x)} {_number(left_center[1])}, "
            f"{_number(middle_x)} {_number(right_center[1])}, "
            f"{_number(right_center[0])} {_number(right_center[1])}"
        )
        ET.SubElement(
            root,
            _svg_tag("path"),
            {
                "id": f"connector-{index:03d}",
                "data-p2p-decor-role": "connector",
                "data-from-section": cast(str, left["id"]),
                "data-to-section": cast(str, right["id"]),
                "d": path,
                "fill": "none",
                "stroke": theme["accent"],
                "stroke-width": "2.2",
                "stroke-linecap": "round",
                "stroke-dasharray": (
                    "none"
                    if policy == "required"
                    else "7 5"
                ),
                "marker-end": "url(#p2p-arrow)",
                "opacity": "0.72",
            },
        )


def _render_sections(
    root: ET.Element,
    *,
    inputs: RenderInputs,
    theme: Mapping[str, str],
    display_roles: Mapping[str, str],
) -> None:
    topology = inputs.template.layout.topology.kind
    sections = sorted(
        cast(list[Mapping[str, Any]], inputs.layout["sections"]),
        key=lambda item: cast(int, item["reading_order_index"]),
    )
    for index, section in enumerate(sections, start=1):
        section_id = cast(str, section["id"])
        region_id = cast(str, section["region_id"])
        template_region = inputs.template.region(region_id)
        emphasis = template_region.preferences.emphasis
        display_role = display_roles[section_id]
        supported_display_roles = (
            template_region.preferences.supported_node_kinds
        )
        if display_role not in supported_display_roles:
            raise SvgRendererInputError(
                f"section {section_id!r} display role {display_role!r} is "
                f"not supported by template region {region_id!r}"
            )
        surface = _surface_style(
            topology_kind=topology,
            emphasis=emphasis,
            display_role=display_role,
            section_index=index,
            region_id=region_id,
        )
        group = ET.SubElement(
            root,
            _svg_tag("g"),
            {
                **_managed_attributes(
                    element_id=f"render-section-{index:03d}",
                    role="section",
                    layout_id=section_id,
                    geometry=section,
                ),
                "data-region-id": region_id,
                "data-composition": cast(str, section["composition"]),
                "data-visual-text-relation": cast(
                    str,
                    section["visual_text_relation"],
                ),
                "data-region-emphasis": emphasis,
                "data-display-role": display_role,
                "data-supported-display-roles": " ".join(
                    sorted(supported_display_roles)
                ),
                "data-surface-style": surface,
                "data-occupancy-ratio": _number(
                    section["estimated_occupancy_ratio"]
                ),
            },
        )
        fill, stroke, stroke_width, radius = _surface_palette(surface, theme)
        _add_rect(
            group,
            section,
            fill=fill,
            stroke=stroke,
            stroke_width=stroke_width,
            radius=radius,
        )
        if surface in {
            "column_focal",
            "column_visual",
            "column_evidence",
            "support_rail",
        }:
            _add_rect(
                group,
                {
                    "x": section["x"],
                    "y": section["y"],
                    "width": 5.0,
                    "height": section["height"],
                },
                fill=(
                    theme["warm"]
                    if display_role == "evidence"
                    else theme["accent"]
                ),
                radius=2.5,
            )
        elif topology in {
            "horizontal_story_path",
            "alternating_story_nodes",
        }:
            badge_radius = 11.0 if emphasis == "focal" else 8.0
            ET.SubElement(
                group,
                _svg_tag("circle"),
                {
                    "cx": _number(float(section["x"]) + badge_radius + 4.0),
                    "cy": _number(float(section["y"]) + badge_radius + 4.0),
                    "r": _number(badge_radius),
                    "fill": (
                        theme["accent"]
                        if display_role == "visual"
                        else theme["warm"]
                        if display_role == "evidence"
                        else theme["primary"]
                    ),
                },
            )


def _render_visuals(
    root: ET.Element,
    *,
    inputs: RenderInputs,
    theme: Mapping[str, str],
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for index, visual in enumerate(
        cast(
            list[Mapping[str, Any]],
            inputs.layout["visual_elements"],
        ),
        start=1,
    ):
        source_id = cast(str, visual["source_id"])
        asset = inputs.assets[source_id]
        element_id = f"render-visual-{index:03d}"
        group = ET.SubElement(
            root,
            _svg_tag("g"),
            {
                **_managed_attributes(
                    element_id=element_id,
                    role="visual",
                    layout_id=source_id,
                    geometry=visual,
                ),
                "data-source-id": source_id,
                "data-section-id": cast(str, visual["section_id"]),
                "data-asset-sha256": asset.sha256,
                "data-embed-status": "embedded",
                "data-effective-coverage-ratio": _number(
                    visual["effective_coverage_ratio"]
                ),
                "data-fit-mode": cast(str, visual["fit_mode"]),
                "data-caption-position": cast(
                    str,
                    visual["resolved_caption_position"],
                ),
                "data-caption-region-id": cast(
                    str,
                    visual["caption_text_region_id"],
                ),
            },
        )
        _add_rect(
            group,
            cast(Mapping[str, Any], visual["viewport_bbox"]),
            fill="#FFFFFF",
            stroke=theme["rule"],
            stroke_width=1.0,
            radius=4.0,
        )
        fitted = cast(Mapping[str, Any], visual["fitted_bbox"])
        ET.SubElement(
            group,
            _svg_tag("image"),
            {
                "id": f"asset-image-{index:03d}",
                "data-source-id": source_id,
                "data-asset-sha256": asset.sha256,
                "data-embed-status": "embedded",
                "x": _number(fitted["x"]),
                "y": _number(fitted["y"]),
                "width": _number(fitted["width"]),
                "height": _number(fitted["height"]),
                "href": asset.data_uri,
                "preserveAspectRatio": "xMidYMid meet",
            },
        )
        records.append(
            {
                "source_id": source_id,
                "section_id": visual["section_id"],
                "asset_type": asset.asset_type,
                "resolved_path": asset.registry_path,
                "media_type": asset.media_type,
                "asset_sha256": asset.sha256,
                "viewport_bbox": dict(
                    cast(Mapping[str, Any], visual["viewport_bbox"])
                ),
                "fitted_bbox": dict(fitted),
                "fit_mode": visual["fit_mode"],
                "effective_coverage_ratio": visual[
                    "effective_coverage_ratio"
                ],
                "caption_position": visual["resolved_caption_position"],
                "embed_status": "embedded",
                "svg_element_id": element_id,
            }
        )
    return records


def _text_fill(content_kind: str, theme: Mapping[str, str]) -> str:
    if content_kind == "section_title":
        return theme["primary"]
    if content_kind in {
        "key_number",
        "result_highlight",
        "equation_callout",
        "takeaway",
    }:
        return theme["accent"]
    if content_kind in {"figure_caption", "caption"}:
        return theme["muted"]
    return theme["ink"]


def _render_text(
    root: ET.Element,
    *,
    inputs: RenderInputs,
) -> list[dict[str, Any]]:
    theme = STYLE_THEMES[inputs.template.metadata.visual_style_tag]
    blocks_by_region: dict[str, list[Mapping[str, Any]]] = {}
    for block in cast(
        list[Mapping[str, Any]],
        inputs.text_layout["text_blocks"],
    ):
        blocks_by_region.setdefault(
            cast(str, block["region_id"]),
            [],
        ).append(block)
    geometry_unit = cast(
        str,
        cast(Mapping[str, Any], inputs.layout["coordinate_system"])["unit"],
    )
    records: list[dict[str, Any]] = []
    for region_index, region in enumerate(
        cast(
            list[Mapping[str, Any]],
            inputs.layout["text_regions"],
        ),
        start=1,
    ):
        region_id = cast(str, region["id"])
        blocks = blocks_by_region.get(region_id, [])
        region_group = ET.SubElement(
            root,
            _svg_tag("g"),
            {
                **_managed_attributes(
                    element_id=f"render-text-{region_index:04d}",
                    role="text",
                    layout_id=region_id,
                    geometry=region,
                ),
                "data-section-id": cast(str, region["section_id"]),
                "data-purpose": cast(str, region["purpose"]),
                "data-overflow": (
                    "true"
                    if any(
                        cast(Mapping[str, Any], block["overflow"])[
                            "overflow"
                        ]
                        for block in blocks
                    )
                    else "false"
                ),
            },
        )
        for block in blocks:
            block_id = cast(str, block["id"])
            typography = cast(Mapping[str, Any], block["typography"])
            overflow = bool(
                cast(Mapping[str, Any], block["overflow"])["overflow"]
            )
            block_element_id = f"render-{block_id}"
            block_group = ET.SubElement(
                region_group,
                _svg_tag("g"),
                {
                    "id": block_element_id,
                    "data-p2p-text-block-id": block_id,
                    "data-content-block-id": cast(
                        str,
                        block.get("content_block_id") or "",
                    ),
                    "data-section-id": cast(str, block["section_id"]),
                    "data-content-kind": cast(str, block["content_kind"]),
                    "data-font-role": cast(str, typography["font_role"]),
                    "data-font-size-pt": _number(typography["font_size"]),
                    "data-minimum-font-size-pt": _number(
                        typography["minimum_size"]
                    ),
                    "data-line-count": str(len(cast(list[Any], block["lines"]))),
                    "data-block-bbox-x": _number(block["x"]),
                    "data-block-bbox-y": _number(block["y"]),
                    "data-block-bbox-width": _number(block["width"]),
                    "data-block-bbox-height": _number(block["height"]),
                    "data-overflow": "true" if overflow else "false",
                },
            )
            font_size_canvas = points_to_unit(
                float(typography["font_size"]),
                geometry_unit,
            )
            for line_box in cast(
                list[Mapping[str, Any]],
                block["line_boxes"],
            ):
                alignment = cast(str, typography["alignment"])
                x = float(line_box["x"])
                if alignment == "center":
                    x += float(line_box["width"]) / 2
                elif alignment == "right":
                    x += float(line_box["width"])
                baseline = (
                    float(line_box["y"])
                    + float(line_box["height"]) * 0.82
                )
                line = ET.SubElement(
                    block_group,
                    _svg_tag("text"),
                    {
                        "x": _number(x),
                        "y": _number(baseline),
                        "fill": _text_fill(
                            cast(str, block["content_kind"]),
                            theme,
                        ),
                        "font-family": (
                            f"{typography['font_family']}, Arial, sans-serif"
                        ),
                        "font-size": _number(font_size_canvas),
                        "font-weight": str(typography["font_weight"]),
                        "text-anchor": {
                            "left": "start",
                            "center": "middle",
                            "right": "end",
                        }[alignment],
                    },
                )
                line.text = cast(str, line_box["text"])
            records.append(
                {
                    "text_block_id": block_id,
                    "section_id": block["section_id"],
                    "content_block_id": block.get("content_block_id"),
                    "content_kind": block["content_kind"],
                    "region_id": region_id,
                    "font_role": typography["font_role"],
                    "font_size_pt": typography["font_size"],
                    "minimum_font_size_pt": typography["minimum_size"],
                    "line_count": len(cast(list[Any], block["lines"])),
                    "bbox": {
                        "x": block["x"],
                        "y": block["y"],
                        "width": block["width"],
                        "height": block["height"],
                    },
                    "overflow_status": overflow,
                    "svg_element_id": block_element_id,
                }
            )
    return records


def _header_region(layout: Mapping[str, Any]) -> Mapping[str, Any]:
    headers = [
        region
        for region in cast(
            list[Mapping[str, Any]],
            layout["regions"],
        )
        if region["role"] == "header"
    ]
    if len(headers) != 1:
        raise SvgRendererInputError(
            "layout.json must contain exactly one template header region"
        )
    return headers[0]


def _header_font_family(language: str) -> str:
    primary = language.lower().split("-", 1)[0]
    return {
        "zh": "Noto Sans CJK SC",
        "ja": "Noto Sans CJK JP",
        "ko": "Noto Sans CJK KR",
    }.get(primary, "Noto Sans")


def _header_bbox(
    *,
    x: float,
    y: float,
    width: float,
    height: float,
) -> dict[str, float]:
    return {
        "x": _rounded(x),
        "y": _rounded(y),
        "width": _rounded(width),
        "height": _rounded(height),
    }


def _omitted_header_record(
    *,
    block_type: str,
    source_field: str,
    source_value: Any,
    values: Sequence[str],
) -> dict[str, Any]:
    return {
        "block_type": block_type,
        "source_field": source_field,
        "source_value_sha256": _canonical_sha256(source_value),
        "values": list(values),
        "item_count": len(values),
        "bbox": None,
        "font_role": None,
        "font_size_pt": None,
        "line_count": 0,
        "render_status": "omitted_missing",
        "svg_element_ids": [],
        "asset_sha256s": [],
    }


def _render_header_text_block(
    parent: ET.Element,
    *,
    block_type: str,
    source_field: str,
    source_value: Any,
    values: Sequence[str],
    text: str,
    x: float,
    y: float,
    available_width: float,
    geometry_unit: str,
    language: str,
    role_name: str,
    font_weight: int,
    fill: str,
) -> tuple[dict[str, Any], float]:
    role = font_role(role_name)
    wrapped = wrap_text(
        text,
        max_width=unit_to_points(available_width, geometry_unit),
        font_size=role.default_size_pt,
        font_weight=font_weight,
        measurer=UnicodeTextMeasurer(),
    )
    line_height = points_to_unit(
        role.default_size_pt * role.line_height_ratio,
        geometry_unit,
    )
    line_widths = [
        points_to_unit(width, geometry_unit)
        for width in wrapped.line_widths
    ]
    width = max(line_widths, default=0.0)
    height = line_height * len(wrapped.lines)
    if wrapped.glyph_overflow or width > available_width + EPSILON:
        raise SvgRendererInputError(
            f"{block_type} cannot fit the template header width"
        )
    bbox = _header_bbox(
        x=x,
        y=y,
        width=max(width, EPSILON),
        height=height,
    )
    element_id = f"header-{source_field.replace('_', '-')}-block"
    group = ET.SubElement(
        parent,
        _svg_tag("g"),
        {
            "id": element_id,
            "data-p2p-header-block": block_type,
            "data-source-field": source_field,
            "data-source-value-sha256": _canonical_sha256(source_value),
            "data-render-status": "rendered",
            "data-bbox-x": _number(bbox["x"]),
            "data-bbox-y": _number(bbox["y"]),
            "data-bbox-width": _number(bbox["width"]),
            "data-bbox-height": _number(bbox["height"]),
            "data-font-role": role_name,
            "data-font-size-pt": _number(role.default_size_pt),
            "data-line-count": str(len(wrapped.lines)),
        },
    )
    font_size_canvas = points_to_unit(
        role.default_size_pt,
        geometry_unit,
    )
    family = _header_font_family(language)
    for index, line_text in enumerate(wrapped.lines):
        line = ET.SubElement(
            group,
            _svg_tag("text"),
            {
                "x": _number(x),
                "y": _number(y + line_height * (index + 0.82)),
                "fill": fill,
                "font-family": f"{family}, Arial, sans-serif",
                "font-size": _number(font_size_canvas),
                "font-weight": str(font_weight),
                "text-anchor": "start",
            },
        )
        line.text = line_text
    return (
        {
            "block_type": block_type,
            "source_field": source_field,
            "source_value_sha256": _canonical_sha256(source_value),
            "values": list(values),
            "item_count": len(values),
            "bbox": bbox,
            "font_role": role_name,
            "font_size_pt": role.default_size_pt,
            "line_count": len(wrapped.lines),
            "render_status": "rendered",
            "svg_element_ids": [element_id],
            "asset_sha256s": [],
        },
        y + height,
    )


def _render_header_logos(
    parent: ET.Element,
    *,
    inputs: RenderInputs,
    source_value: Sequence[Mapping[str, Any]],
    bbox: Mapping[str, Any],
) -> dict[str, Any]:
    logos = [
        inputs.logos[cast(str, logo["id"])]
        for logo in source_value
    ]
    if not logos:
        return _omitted_header_record(
            block_type="LogoBlock",
            source_field="logos",
            source_value=source_value,
            values=[],
        )
    element_id = "header-logos-block"
    group = ET.SubElement(
        parent,
        _svg_tag("g"),
        {
            "id": element_id,
            "data-p2p-header-block": "LogoBlock",
            "data-source-field": "logos",
            "data-source-value-sha256": _canonical_sha256(source_value),
            "data-render-status": "rendered",
            "data-bbox-x": _number(bbox["x"]),
            "data-bbox-y": _number(bbox["y"]),
            "data-bbox-width": _number(bbox["width"]),
            "data-bbox-height": _number(bbox["height"]),
            "data-line-count": "0",
        },
    )
    cell_width = float(bbox["width"]) / len(logos)
    svg_ids: list[str] = [element_id]
    for index, logo in enumerate(logos, start=1):
        image_id = f"header-logo-{index:04d}"
        svg_ids.append(image_id)
        image = ET.SubElement(
            group,
            _svg_tag("image"),
            {
                "id": image_id,
                "data-p2p-logo-id": logo.logo_id,
                "data-logo-asset-sha256": logo.sha256,
                "x": _number(float(bbox["x"]) + cell_width * (index - 1)),
                "y": _number(bbox["y"]),
                "width": _number(cell_width),
                "height": _number(bbox["height"]),
                "href": logo.data_uri,
                "preserveAspectRatio": "xMidYMid meet",
            },
        )
        image_title = ET.SubElement(image, _svg_tag("title"))
        image_title.text = logo.alt_text
    return {
        "block_type": "LogoBlock",
        "source_field": "logos",
        "source_value_sha256": _canonical_sha256(source_value),
        "values": [logo.alt_text for logo in logos],
        "item_count": len(logos),
        "bbox": dict(bbox),
        "font_role": None,
        "font_size_pt": None,
        "line_count": 0,
        "render_status": "rendered",
        "svg_element_ids": svg_ids,
        "asset_sha256s": [logo.sha256 for logo in logos],
    }


def _render_poster_header(
    root: ET.Element,
    *,
    inputs: RenderInputs,
    theme: Mapping[str, str],
) -> tuple[dict[str, Any], list[str]]:
    identity = cast(
        Mapping[str, Any],
        inputs.poster_content["poster_identity"],
    )
    region = _header_region(inputs.layout)
    geometry_unit = cast(
        str,
        cast(Mapping[str, Any], inputs.layout["coordinate_system"])["unit"],
    )
    padding_x = min(24.0, float(region["width"]) * 0.03)
    padding_y = min(12.0, float(region["height"]) * 0.14)
    accent_clearance = min(32.0, float(region["width"]) * 0.05)
    logo_entries = cast(list[Mapping[str, Any]], identity["logos"])
    logo_width = (
        min(180.0, float(region["width"]) * 0.18)
        if logo_entries
        else 0.0
    )
    logo_gap = 18.0 if logo_entries else 0.0
    x = float(region["x"]) + max(padding_x, accent_clearance)
    y = float(region["y"]) + padding_y
    available_width = (
        float(region["width"])
        - max(padding_x, accent_clearance)
        - padding_x
        - logo_width
        - logo_gap
    )
    if available_width <= 0:
        raise SvgRendererInputError(
            "template header has no positive width for poster identity"
        )
    header_group = ET.SubElement(
        root,
        _svg_tag("g"),
        {
            "id": "poster-identity-header",
            "data-p2p-decor-role": "poster-header",
            "data-layout-region-id": cast(str, region["id"]),
            "data-source-value-sha256": _canonical_sha256(identity),
        },
    )
    records: list[dict[str, Any]] = []
    title = cast(str, identity["display_title"])
    title_record, y = _render_header_text_block(
        header_group,
        block_type="TitleBlock",
        source_field="display_title",
        source_value=title,
        values=[title],
        text=title,
        x=x,
        y=y,
        available_width=available_width,
        geometry_unit=geometry_unit,
        language=cast(str, inputs.poster_content["language"]),
        role_name="poster_title",
        font_weight=700,
        fill="#FFFFFF",
    )
    records.append(title_record)
    y += points_to_unit(9.0, geometry_unit)

    authors = cast(list[Mapping[str, Any]], identity["authors"])
    author_names = [cast(str, author["name"]) for author in authors]
    if author_names:
        author_record, y = _render_header_text_block(
            header_group,
            block_type="AuthorBlock",
            source_field="authors",
            source_value=authors,
            values=author_names,
            text=" · ".join(author_names),
            x=x,
            y=y,
            available_width=available_width,
            geometry_unit=geometry_unit,
            language=cast(str, inputs.poster_content["language"]),
            role_name="body",
            font_weight=600,
            fill="#FFFFFF",
        )
        records.append(author_record)
        y += points_to_unit(5.0, geometry_unit)
    else:
        records.append(
            _omitted_header_record(
                block_type="AuthorBlock",
                source_field="authors",
                source_value=authors,
                values=[],
            )
        )

    affiliations = cast(
        list[Mapping[str, Any]],
        identity["affiliations"],
    )
    affiliation_names = [
        cast(str, affiliation["name"])
        for affiliation in affiliations
    ]
    if affiliation_names:
        affiliation_record, y = _render_header_text_block(
            header_group,
            block_type="AffiliationBlock",
            source_field="affiliations",
            source_value=affiliations,
            values=affiliation_names,
            text=" · ".join(affiliation_names),
            x=x,
            y=y,
            available_width=available_width,
            geometry_unit=geometry_unit,
            language=cast(str, inputs.poster_content["language"]),
            role_name="caption",
            font_weight=400,
            fill=theme["surface_alt"],
        )
        records.append(affiliation_record)
    else:
        records.append(
            _omitted_header_record(
                block_type="AffiliationBlock",
                source_field="affiliations",
                source_value=affiliations,
                values=[],
            )
        )

    logo_bbox = _header_bbox(
        x=(
            float(region["x"])
            + float(region["width"])
            - padding_x
            - logo_width
        ),
        y=float(region["y"]) + padding_y,
        width=max(logo_width, EPSILON),
        height=max(float(region["height"]) - 2 * padding_y, EPSILON),
    )
    records.append(
        _render_header_logos(
            header_group,
            inputs=inputs,
            source_value=logo_entries,
            bbox=logo_bbox,
        )
    )

    if y > float(region["y"]) + float(region["height"]) - padding_y + EPSILON:
        raise SvgRendererInputError(
            "poster identity text cannot fit the template header height"
        )
    warnings: list[str] = []
    if not author_names:
        warnings.append(
            "AuthorBlock omitted because immutable metadata has no authors"
        )
    if not affiliation_names:
        warnings.append(
            "AffiliationBlock omitted because immutable metadata has no "
            "affiliations"
        )
    return (
        {
            "region_id": region["id"],
            "bbox": {
                key: region[key]
                for key in ("x", "y", "width", "height")
            },
            "identity_sha256": _canonical_sha256(identity),
            "blocks": records,
            "identity_preserved": True,
        },
        warnings,
    )


def _render_svg_tree(
    inputs: RenderInputs,
) -> tuple[
    ET.Element,
    dict[str, Any],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[str],
]:
    template = inputs.template
    layout = inputs.layout
    style_tag = template.metadata.visual_style_tag
    try:
        theme = STYLE_THEMES[style_tag]
    except KeyError as exc:
        raise SvgRendererInputError(
            f"No deterministic renderer theme for visual_style_tag {style_tag!r}"
        ) from exc
    canvas = cast(Mapping[str, Any], layout["canvas"])
    root = ET.Element(
        _svg_tag("svg"),
        {
            "id": "paper2poster-render",
            "width": f"{_number(canvas['width'])}{canvas['unit']}",
            "height": f"{_number(canvas['height'])}{canvas['unit']}",
            "viewBox": (
                f"{_number(canvas['x'])} {_number(canvas['y'])} "
                f"{_number(canvas['width'])} {_number(canvas['height'])}"
            ),
            "role": "img",
            "aria-label": "Paper2Poster research poster",
            "data-template-id": template.template_id,
            "data-template-version": template.template_version,
            "data-layout-type": cast(str, layout["layout_type"]),
            "data-topology-kind": template.layout.topology.kind,
            "data-reading-axis": template.layout.topology.reading_axis,
            "data-connector-policy": template.layout.topology.connector_policy,
            "data-visual-style-tag": style_tag,
        },
    )
    identity = cast(
        Mapping[str, Any],
        inputs.poster_content["poster_identity"],
    )
    display_title = cast(str, identity["display_title"])
    root.set("aria-label", display_title)
    title = ET.SubElement(root, _svg_tag("title"))
    title.text = display_title
    description = ET.SubElement(root, _svg_tag("desc"))
    description.text = (
        "Deterministic template-aware render of immutable grounded poster "
        "content and verified embedded visual assets."
    )
    _render_defs(root, theme)
    _add_rect(root, canvas, fill=theme["background"])
    _render_macro_regions(root, inputs=inputs, theme=theme)
    header_record, header_warnings = _render_poster_header(
        root,
        inputs=inputs,
        theme=theme,
    )

    visuals_by_section: dict[str, list[Mapping[str, Any]]] = {}
    for visual in cast(
        list[Mapping[str, Any]],
        layout["visual_elements"],
    ):
        visuals_by_section.setdefault(
            cast(str, visual["section_id"]),
            [],
        ).append(visual)
    blocks_by_section: dict[str, list[Mapping[str, Any]]] = {}
    for block in cast(
        list[Mapping[str, Any]],
        inputs.text_layout["text_blocks"],
    ):
        blocks_by_section.setdefault(
            cast(str, block["section_id"]),
            [],
        ).append(block)
    display_roles = {
        cast(str, section["id"]): _display_role(
            section,
            visuals_by_section=visuals_by_section,
            blocks_by_section=blocks_by_section,
        )
        for section in cast(
            list[Mapping[str, Any]],
            layout["sections"],
        )
    }
    _render_connectors(root, inputs=inputs, theme=theme)
    _render_sections(
        root,
        inputs=inputs,
        theme=theme,
        display_roles=display_roles,
    )
    visual_records = _render_visuals(root, inputs=inputs, theme=theme)
    text_records = _render_text(root, inputs=inputs)
    return (
        root,
        header_record,
        visual_records,
        text_records,
        header_warnings,
    )


def render_svg_bytes(
    inputs: RenderInputs,
) -> tuple[
    bytes,
    dict[str, Any],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[str],
]:
    """Render verified inputs into deterministic SVG bytes and audit records."""
    root, header, visuals, texts, warnings = _render_svg_tree(inputs)
    ET.indent(root, space="  ")
    payload = ET.tostring(
        root,
        encoding="utf-8",
        xml_declaration=True,
        short_empty_elements=True,
    )
    return payload, header, visuals, texts, warnings


def _load_manifest_schema(
    path: str | Path = DEFAULT_RENDER_MANIFEST_SCHEMA_PATH,
) -> dict[str, Any]:
    resolved = Path(path).expanduser().resolve()
    value = json.loads(resolved.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise SvgRendererOutputError("render manifest schema must be an object")
    return value


def validate_render_manifest_document(
    manifest: Any,
    *,
    schema_path: str | Path = DEFAULT_RENDER_MANIFEST_SCHEMA_PATH,
) -> tuple[dict[str, str], ...]:
    return tuple(
        {
            "path": cast(str, error["path"]),
            "message": cast(str, error["message"]),
        }
        for error in validation_errors(
            manifest,
            _load_manifest_schema(schema_path),
        )
    )


def _source_artifact(path: Path, value: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "path": _source_label(path),
        "sha256": file_sha256(path),
        "schema_version": value["schema_version"],
    }


def compute_render_manifest(
    inputs: RenderInputs,
    *,
    svg_path: Path,
    svg_sha256: str,
    header_record: Mapping[str, Any],
    visual_records: Sequence[Mapping[str, Any]],
    text_records: Sequence[Mapping[str, Any]],
    warnings: Sequence[str],
    generated_at: str | None = None,
    skill_version: str = "1.0.0",
    schema_path: str | Path = DEFAULT_RENDER_MANIFEST_SCHEMA_PATH,
) -> dict[str, Any]:
    template = inputs.template
    manifest: dict[str, Any] = {
        "artifact_type": "paper2poster.render_manifest",
        "schema_version": RENDER_MANIFEST_SCHEMA_VERSION,
        "document_id": inputs.layout["document_id"],
        "source": {
            "template": {
                "path": _source_label(inputs.template_path),
                "sha256": file_sha256(inputs.template_path),
                "schema_version": template.schema_version,
            },
            "layout": _source_artifact(inputs.layout_path, inputs.layout),
            "text_layout": _source_artifact(
                inputs.text_layout_path,
                inputs.text_layout,
            ),
            "poster_content": _source_artifact(
                inputs.poster_content_path,
                inputs.poster_content,
            ),
            "poster_assets": _source_artifact(
                inputs.poster_assets_path,
                inputs.poster_assets,
            ),
            "svg": {
                "path": _source_label(svg_path),
                "sha256": svg_sha256,
            },
        },
        "provenance": {
            "method": "deterministic_rendering",
            "module": "poster_svg_renderer",
            "skill": "paper2poster",
            "skill_version": skill_version,
            "renderer_id": RENDERER_ID,
            "renderer_version": RENDERER_VERSION,
            "generated_at": generated_at or _utc_now(),
        },
        "template": {
            "template_id": template.template_id,
            "template_version": template.template_version,
            "layout_type": template.compatibility.layout_type,
            "topology_kind": template.layout.topology.kind,
            "reading_axis": template.layout.topology.reading_axis,
            "connector_policy": template.layout.topology.connector_policy,
            "visual_style_tag": template.metadata.visual_style_tag,
            "focal_region_ids": [
                region.id
                for region in template.content_regions
                if region.preferences.emphasis == "focal"
            ],
        },
        "header": dict(header_record),
        "visuals": [dict(record) for record in visual_records],
        "texts": [dict(record) for record in text_records],
        "quality": {
            "status": "complete",
            "visual_count": len(visual_records),
            "embedded_visual_count": sum(
                record["embed_status"] == "embedded"
                for record in visual_records
            ),
            "text_count": len(text_records),
            "overflow_text_count": sum(
                bool(record["overflow_status"]) for record in text_records
            ),
            "asset_hashes_verified": True,
            "text_preserved": True,
            "template_applied": True,
            "header_block_count": len(header_record["blocks"]),
            "rendered_header_block_count": sum(
                block["render_status"] == "rendered"
                for block in cast(
                    list[Mapping[str, Any]],
                    header_record["blocks"],
                )
            ),
            "header_identity_preserved": bool(
                header_record["identity_preserved"]
            ),
            "warnings": list(warnings),
        },
    }
    errors = validate_render_manifest_document(
        manifest,
        schema_path=schema_path,
    )
    if errors:
        details = "; ".join(
            f"{error['path']}: {error['message']}" for error in errors[:12]
        )
        raise SvgRendererOutputError(
            f"Generated render_manifest.json is invalid: {details}"
        )
    return manifest


def _write_bytes_atomic(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
            temporary_path = Path(handle.name)
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def build_render_outputs(
    template_path: str | Path,
    layout_path: str | Path,
    text_layout_path: str | Path,
    poster_content_path: str | Path,
    poster_assets_path: str | Path,
    *,
    svg_output_path: str | Path | None = None,
    manifest_output_path: str | Path | None = None,
    report_output_path: str | Path | None = None,
    preview_output_path: str | Path | None = None,
    preview_dpi: float = 96.0,
    generated_at: str | None = None,
    skill_version: str = "1.0.0",
) -> tuple[Path, dict[str, Any], dict[str, Any], Path]:
    """Build SVG, manifest, full render report, and PNG preview."""
    inputs = load_render_inputs(
        template_path,
        layout_path,
        text_layout_path,
        poster_content_path,
        poster_assets_path,
    )
    (
        svg_payload,
        header_record,
        visual_records,
        text_records,
        warnings,
    ) = render_svg_bytes(inputs)
    resolved_svg_path = (
        Path(svg_output_path).expanduser().resolve()
        if svg_output_path is not None
        else inputs.layout_path.with_name("poster.svg")
    )
    _write_bytes_atomic(resolved_svg_path, svg_payload)
    svg_sha256 = hashlib.sha256(svg_payload).hexdigest()
    manifest = compute_render_manifest(
        inputs,
        svg_path=resolved_svg_path,
        svg_sha256=svg_sha256,
        header_record=header_record,
        visual_records=visual_records,
        text_records=text_records,
        warnings=warnings,
        generated_at=generated_at,
        skill_version=skill_version,
    )
    resolved_manifest_path = (
        Path(manifest_output_path).expanduser().resolve()
        if manifest_output_path is not None
        else resolved_svg_path.with_name("render_manifest.json")
    )
    write_json_atomic(resolved_manifest_path, manifest)
    report = compute_render_report(
        resolved_svg_path,
        inputs.layout,
        layout_path=inputs.layout_path,
        svg_sha256=svg_sha256,
        layout_sha256=file_sha256(inputs.layout_path),
        template=inputs.template,
        template_path=inputs.template_path,
        text_layout=inputs.text_layout,
        text_layout_path=inputs.text_layout_path,
        poster_content=inputs.poster_content,
        poster_content_path=inputs.poster_content_path,
        poster_assets=inputs.poster_assets,
        poster_assets_path=inputs.poster_assets_path,
        render_manifest=manifest,
        render_manifest_path=resolved_manifest_path,
        generated_at=generated_at,
        skill_version=skill_version,
    )
    resolved_report_path = (
        Path(report_output_path).expanduser().resolve()
        if report_output_path is not None
        else resolved_svg_path.with_name("render_report.json")
    )
    write_json_atomic(resolved_report_path, report)
    if not report["valid"]:
        raise SvgRendererOutputError(
            "Generated poster.svg failed full render validation: "
            + "; ".join(
                cast(str, issue["code"])
                for issue in cast(
                    list[Mapping[str, Any]],
                    report["issues"],
                )[:12]
            )
        )
    resolved_preview_path = (
        Path(preview_output_path).expanduser().resolve()
        if preview_output_path is not None
        else resolved_svg_path.with_name("preview.png")
    )
    preview_path, _ = render_svg_preview(
        resolved_svg_path,
        output_path=resolved_preview_path,
        dpi=preview_dpi,
        generated_at=generated_at,
    )
    return resolved_svg_path, manifest, report, preview_path


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Render template-aware poster.svg, render_manifest.json, "
            "render_report.json, and preview.png from five validated inputs."
        )
    )
    parser.add_argument("template", type=Path)
    parser.add_argument("layout", type=Path)
    parser.add_argument("text_layout", type=Path)
    parser.add_argument("poster_content", type=Path)
    parser.add_argument("poster_assets", type=Path)
    parser.add_argument("--svg-output", type=Path)
    parser.add_argument("--manifest-output", type=Path)
    parser.add_argument("--report-output", type=Path)
    parser.add_argument("--preview-output", type=Path)
    parser.add_argument("--preview-dpi", type=float, default=96.0)
    parser.add_argument("--skill-version", default="1.0.0")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_argument_parser().parse_args(argv)
    try:
        svg_path, manifest, report, preview_path = build_render_outputs(
            args.template,
            args.layout,
            args.text_layout,
            args.poster_content,
            args.poster_assets,
            svg_output_path=args.svg_output,
            manifest_output_path=args.manifest_output,
            report_output_path=args.report_output,
            preview_output_path=args.preview_output,
            preview_dpi=args.preview_dpi,
            skill_version=args.skill_version,
        )
    except SvgRendererError as exc:
        raise SystemExit(str(exc)) from exc
    print(
        json.dumps(
            {
                "valid": report["valid"],
                "template_id": manifest["template"]["template_id"],
                "visual_count": manifest["quality"]["visual_count"],
                "text_count": manifest["quality"]["text_count"],
                "svg_path": _source_label(svg_path),
                "preview_path": _source_label(preview_path),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
