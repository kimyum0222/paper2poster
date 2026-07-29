#!/usr/bin/env python3
"""Deterministically validate poster.svg against layout.json.

The validator parses XML, checks the SVG canvas and Paper2Poster metadata,
compares managed element boxes with layout geometry, detects pairwise overlap,
verifies local or embedded image references, and reports text overflow. It
does not render pixels, start a browser, use the network, or call a model.
"""

from __future__ import annotations

import argparse
import base64
import binascii
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import sys
from typing import Any, cast
from urllib.parse import unquote, unquote_to_bytes, urlsplit
import xml.etree.ElementTree as ET


MODULE4_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = MODULE4_ROOT.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module3.common import (  # noqa: E402
    file_sha256,
    load_json_object,
    validation_errors,
    write_json_atomic,
)
from module4.layout_engine import validate_layout_document  # noqa: E402
from module4.template_loader import Template, load_template  # noqa: E402
from module4.text_measurement import (  # noqa: E402
    points_to_unit,
    unit_to_points,
)


DEFAULT_RENDER_REPORT_SCHEMA_PATH = (
    MODULE4_ROOT / "schemas" / "render-report.schema.json"
)
DEFAULT_RENDER_MANIFEST_SCHEMA_PATH = (
    MODULE4_ROOT / "schemas" / "render-manifest.schema.json"
)
RENDER_REPORT_SCHEMA_VERSION = "2.0.0"
SVG_NAMESPACE = "http://www.w3.org/2000/svg"
XLINK_HREF = "{http://www.w3.org/1999/xlink}href"
EPSILON = 1e-6
NUMBER_SPLIT = re.compile(r"[\s,]+")
FORBIDDEN_DECLARATION = re.compile(
    br"<!\s*(?:DOCTYPE|ENTITY)\b",
    re.IGNORECASE,
)
MANAGED_ROLES = frozenset({"section", "visual", "text"})


@dataclass(frozen=True, slots=True)
class Box:
    """One axis-aligned box in layout canvas units."""

    x: float
    y: float
    width: float
    height: float

    @property
    def right(self) -> float:
        return self.x + self.width

    @property
    def bottom(self) -> float:
        return self.y + self.height

    def as_dict(self) -> dict[str, float]:
        return {
            "x": _rounded(self.x),
            "y": _rounded(self.y),
            "width": _rounded(self.width),
            "height": _rounded(self.height),
        }


@dataclass(frozen=True, slots=True)
class ManagedElement:
    """A renderer-annotated SVG element mapped to layout geometry."""

    element_id: str
    layout_id: str
    role: str
    bbox: Box
    declared_overflow: bool
    node: ET.Element


@dataclass(frozen=True, slots=True)
class RenderIssue:
    """One deterministic render validation finding."""

    code: str
    check: str
    message: str
    severity: str = "error"
    element_id: str | None = None
    layout_id: str | None = None
    related_element_id: str | None = None
    section_id: str | None = None
    source_id: str | None = None
    content_block_id: str | None = None
    bbox: Box | None = None

    def as_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "code": self.code,
            "severity": self.severity,
            "check": self.check,
            "message": self.message,
        }
        if self.element_id is not None:
            result["element_id"] = self.element_id
        if self.layout_id is not None:
            result["layout_id"] = self.layout_id
        if self.related_element_id is not None:
            result["related_element_id"] = self.related_element_id
        if self.section_id is not None:
            result["section_id"] = self.section_id
        if self.source_id is not None:
            result["source_id"] = self.source_id
        if self.content_block_id is not None:
            result["content_block_id"] = self.content_block_id
        if self.bbox is not None:
            result["bbox"] = self.bbox.as_dict()
        return result


class RenderValidationError(RuntimeError):
    """Raised when an upstream input or report contract is invalid."""


def _rounded(value: float) -> float:
    result = round(float(value), 6)
    return 0.0 if abs(result) < EPSILON else result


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


def _load_schema(path: str | Path) -> dict[str, Any]:
    resolved = Path(path).expanduser().resolve()
    try:
        value = json.loads(resolved.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RenderValidationError(
            f"Cannot read render report schema '{resolved}': {exc}"
        ) from exc
    if not isinstance(value, dict):
        raise RenderValidationError(
            f"Render report schema root must be an object: {resolved}"
        )
    return value


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _namespace(tag: str) -> str | None:
    if tag.startswith("{") and "}" in tag:
        return tag[1 : tag.index("}")]
    return None


def _parse_finite_number(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("number must be finite")
    return number


def _box_from_mapping(value: Mapping[str, Any]) -> Box:
    return Box(
        x=float(value["x"]),
        y=float(value["y"]),
        width=float(value["width"]),
        height=float(value["height"]),
    )


def _managed_bbox(node: ET.Element) -> Box:
    names = (
        "data-bbox-x",
        "data-bbox-y",
        "data-bbox-width",
        "data-bbox-height",
    )
    missing = [name for name in names if name not in node.attrib]
    if missing:
        raise ValueError(
            "missing " + ", ".join(missing)
        )
    x, y, width, height = (
        _parse_finite_number(node.attrib[name]) for name in names
    )
    if width <= 0 or height <= 0:
        raise ValueError("bbox width and height must be positive")
    return Box(x=x, y=y, width=width, height=height)


def _contains(outer: Box, inner: Box) -> bool:
    return (
        inner.x + EPSILON >= outer.x
        and inner.y + EPSILON >= outer.y
        and inner.right <= outer.right + EPSILON
        and inner.bottom <= outer.bottom + EPSILON
    )


def _intersects(first: Box, second: Box) -> bool:
    return (
        min(first.right, second.right)
        - max(first.x, second.x)
        > EPSILON
        and min(first.bottom, second.bottom)
        - max(first.y, second.y)
        > EPSILON
    )


def _parse_view_box(value: str) -> Box:
    parts = [
        part for part in NUMBER_SPLIT.split(value.strip()) if part
    ]
    if len(parts) != 4:
        raise ValueError("viewBox must contain four numbers")
    x, y, width, height = map(_parse_finite_number, parts)
    if width <= 0 or height <= 0:
        raise ValueError("viewBox width and height must be positive")
    return Box(x=x, y=y, width=width, height=height)


def _parse_svg_length(value: str, *, layout_unit: str) -> float:
    match = re.fullmatch(
        r"\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)"
        r"(?:[eE][+-]?\d+)?)\s*(mm|cm|in|pt|px)?\s*",
        value,
    )
    if match is None:
        raise ValueError(f"unsupported SVG length {value!r}")
    number = _parse_finite_number(match.group(1))
    source_unit = match.group(2)
    if source_unit is None or source_unit == layout_unit:
        return number
    return points_to_unit(
        unit_to_points(number, source_unit),
        layout_unit,
    )


def _layout_indexes(
    layout: Mapping[str, Any],
) -> tuple[
    dict[str, Box],
    dict[str, Box],
    dict[str, Box],
    dict[str, Mapping[str, Any]],
]:
    sections = {
        cast(str, item["id"]): _box_from_mapping(item)
        for item in cast(
            list[Mapping[str, Any]],
            layout["sections"],
        )
    }
    visuals_raw = cast(
        list[Mapping[str, Any]],
        layout["visual_elements"],
    )
    visuals = {
        cast(str, item["source_id"]): _box_from_mapping(item)
        for item in visuals_raw
    }
    visual_metadata = {
        cast(str, item["source_id"]): item for item in visuals_raw
    }
    text_regions = {
        cast(str, item["id"]): _box_from_mapping(item)
        for item in cast(
            list[Mapping[str, Any]],
            layout["text_regions"],
        )
    }
    return sections, visuals, text_regions, visual_metadata


def _layout_box_for(
    element: ManagedElement,
    *,
    sections: Mapping[str, Box],
    visuals: Mapping[str, Box],
    text_regions: Mapping[str, Box],
) -> Box | None:
    if element.role == "section":
        return sections.get(element.layout_id)
    if element.role == "visual":
        return visuals.get(element.layout_id)
    return text_regions.get(element.layout_id)


def _validate_svg_structure(
    raw_svg: bytes,
    *,
    layout: Mapping[str, Any],
) -> tuple[ET.Element | None, list[ManagedElement], list[RenderIssue]]:
    issues: list[RenderIssue] = []
    if FORBIDDEN_DECLARATION.search(raw_svg):
        issues.append(
            RenderIssue(
                code="SVG_DECLARATION_FORBIDDEN",
                check="svg_validity",
                message="DOCTYPE and ENTITY declarations are not allowed",
            )
        )
        return None, [], issues
    try:
        root = ET.fromstring(raw_svg)
    except ET.ParseError as exc:
        issues.append(
            RenderIssue(
                code="SVG_PARSE_ERROR",
                check="svg_validity",
                message=f"SVG is not well-formed XML: {exc}",
            )
        )
        return None, [], issues

    if _local_name(root.tag) != "svg":
        issues.append(
            RenderIssue(
                code="SVG_ROOT_INVALID",
                check="svg_validity",
                message="root element must be svg",
            )
        )
    if _namespace(root.tag) != SVG_NAMESPACE:
        issues.append(
            RenderIssue(
                code="SVG_NAMESPACE_INVALID",
                check="svg_validity",
                message=(
                    "root SVG namespace must be "
                    f"{SVG_NAMESPACE!r}"
                ),
            )
        )

    canvas = _box_from_mapping(
        cast(Mapping[str, Any], layout["canvas"])
    )
    layout_unit = cast(
        str,
        cast(Mapping[str, Any], layout["coordinate_system"])["unit"],
    )
    try:
        view_box = _parse_view_box(root.attrib["viewBox"])
    except (KeyError, ValueError) as exc:
        issues.append(
            RenderIssue(
                code="SVG_VIEWBOX_INVALID",
                check="svg_validity",
                message=f"valid viewBox is required: {exc}",
            )
        )
    else:
        if any(
            abs(first - second) > EPSILON
            for first, second in (
                (view_box.x, canvas.x),
                (view_box.y, canvas.y),
                (view_box.width, canvas.width),
                (view_box.height, canvas.height),
            )
        ):
            issues.append(
                RenderIssue(
                    code="SVG_CANVAS_MISMATCH",
                    check="svg_validity",
                    message="SVG viewBox differs from layout canvas",
                    bbox=view_box,
                )
            )

    root_width = root.attrib.get("width")
    root_height = root.attrib.get("height")
    if (root_width is None) != (root_height is None):
        issues.append(
            RenderIssue(
                code="SVG_SIZE_INVALID",
                check="svg_validity",
                message="root width and height must be supplied together",
            )
        )
    elif root_width is not None and root_height is not None:
        try:
            width = _parse_svg_length(
                root_width,
                layout_unit=layout_unit,
            )
            height = _parse_svg_length(
                root_height,
                layout_unit=layout_unit,
            )
        except ValueError as exc:
            issues.append(
                RenderIssue(
                    code="SVG_SIZE_INVALID",
                    check="svg_validity",
                    message=str(exc),
                )
            )
        else:
            if (
                abs(width - canvas.width) > EPSILON
                or abs(height - canvas.height) > EPSILON
            ):
                issues.append(
                    RenderIssue(
                        code="SVG_CANVAS_MISMATCH",
                        check="svg_validity",
                        message=(
                            "SVG physical width/height differ from "
                            "layout canvas"
                        ),
                    )
                )

    all_nodes = list(root.iter())
    identifiers = [
        node.attrib["id"] for node in all_nodes if "id" in node.attrib
    ]
    for identifier, count in sorted(Counter(identifiers).items()):
        if count > 1:
            issues.append(
                RenderIssue(
                    code="SVG_ID_DUPLICATE",
                    check="svg_validity",
                    element_id=identifier,
                    message=f"SVG id appears {count} times",
                )
            )
    for node in all_nodes:
        if _local_name(node.tag) in {"script", "foreignObject"}:
            issues.append(
                RenderIssue(
                    code="SVG_ELEMENT_FORBIDDEN",
                    check="svg_validity",
                    element_id=node.attrib.get("id"),
                    message=(
                        f"{_local_name(node.tag)} is not allowed in "
                        "deterministic poster SVG"
                    ),
                )
            )

    sections, visuals, text_regions, _ = _layout_indexes(layout)
    role_indexes: dict[str, Mapping[str, Box]] = {
        "section": sections,
        "visual": visuals,
        "text": text_regions,
    }
    managed: list[ManagedElement] = []
    for node in all_nodes:
        role = node.attrib.get("data-p2p-role")
        if role is None:
            continue
        element_id = node.attrib.get("id")
        layout_id = node.attrib.get("data-layout-id")
        if role not in MANAGED_ROLES:
            issues.append(
                RenderIssue(
                    code="MANAGED_ROLE_INVALID",
                    check="svg_validity",
                    element_id=element_id,
                    message=f"unsupported data-p2p-role {role!r}",
                )
            )
            continue
        if not element_id:
            issues.append(
                RenderIssue(
                    code="MANAGED_ELEMENT_ID_MISSING",
                    check="svg_validity",
                    layout_id=layout_id,
                    message="managed SVG element requires an id",
                )
            )
            continue
        if not layout_id:
            issues.append(
                RenderIssue(
                    code="LAYOUT_REFERENCE_MISSING",
                    check="svg_validity",
                    element_id=element_id,
                    message="managed element requires data-layout-id",
                )
            )
            continue
        if layout_id not in role_indexes[role]:
            issues.append(
                RenderIssue(
                    code="LAYOUT_REFERENCE_UNKNOWN",
                    check="svg_validity",
                    element_id=element_id,
                    layout_id=layout_id,
                    message=(
                        f"{role} element references no matching "
                        "layout geometry"
                    ),
                )
            )
            continue
        try:
            bbox = _managed_bbox(node)
        except ValueError as exc:
            issues.append(
                RenderIssue(
                    code="MANAGED_BBOX_INVALID",
                    check="svg_validity",
                    element_id=element_id,
                    layout_id=layout_id,
                    message=str(exc),
                )
            )
            continue
        overflow_value = node.attrib.get("data-overflow", "false")
        if overflow_value not in {"true", "false"}:
            issues.append(
                RenderIssue(
                    code="TEXT_OVERFLOW_VALUE_INVALID",
                    check="svg_validity",
                    element_id=element_id,
                    layout_id=layout_id,
                    message="data-overflow must be true or false",
                )
            )
            continue
        managed.append(
            ManagedElement(
                element_id=element_id,
                layout_id=layout_id,
                role=role,
                bbox=bbox,
                declared_overflow=overflow_value == "true",
                node=node,
            )
        )
    return root, managed, issues


def _check_bounds(
    managed: Sequence[ManagedElement],
    *,
    layout: Mapping[str, Any],
) -> tuple[list[RenderIssue], int]:
    issues: list[RenderIssue] = []
    out_of_bounds: set[str] = set()
    canvas = _box_from_mapping(
        cast(Mapping[str, Any], layout["canvas"])
    )
    sections, visuals, text_regions, _ = _layout_indexes(layout)
    for element in managed:
        if not _contains(canvas, element.bbox):
            out_of_bounds.add(element.element_id)
            issues.append(
                RenderIssue(
                    code="ELEMENT_OUT_OF_CANVAS",
                    check="bounds",
                    element_id=element.element_id,
                    layout_id=element.layout_id,
                    bbox=element.bbox,
                    message="element bbox exceeds SVG/layout canvas",
                )
            )
        expected = _layout_box_for(
            element,
            sections=sections,
            visuals=visuals,
            text_regions=text_regions,
        )
        if expected is not None and not _contains(expected, element.bbox):
            out_of_bounds.add(element.element_id)
            issues.append(
                RenderIssue(
                    code="ELEMENT_OUT_OF_LAYOUT_SLOT",
                    check="bounds",
                    element_id=element.element_id,
                    layout_id=element.layout_id,
                    bbox=element.bbox,
                    message="element bbox exceeds its mapped layout box",
                )
            )
    return issues, len(out_of_bounds)


def _check_overlaps(
    managed: Sequence[ManagedElement],
) -> tuple[list[RenderIssue], int]:
    issues: list[RenderIssue] = []
    candidates = [
        element
        for element in managed
        if element.role in {"visual", "text"}
    ]
    checked_pairs = 0
    for index, first in enumerate(candidates):
        for second in candidates[index + 1 :]:
            checked_pairs += 1
            if _intersects(first.bbox, second.bbox):
                issues.append(
                    RenderIssue(
                        code="ELEMENT_OVERLAP",
                        check="overlaps",
                        element_id=first.element_id,
                        layout_id=first.layout_id,
                        related_element_id=second.element_id,
                        bbox=first.bbox,
                        message=(
                            f"element overlaps {second.element_id!r}"
                        ),
                    )
                )
    return issues, checked_pairs


def _descendant_images(node: ET.Element) -> list[ET.Element]:
    return [
        child
        for child in node.iter()
        if _local_name(child.tag) == "image"
    ]


def _validate_image_href(
    node: ET.Element,
    *,
    svg_directory: Path,
) -> RenderIssue | None:
    element_id = node.attrib.get("id")
    href = node.attrib.get("href") or node.attrib.get(XLINK_HREF)
    if not href:
        return RenderIssue(
            code="IMAGE_HREF_MISSING",
            check="images",
            element_id=element_id,
            message="image element has no href",
        )
    if href.startswith("data:"):
        header, separator, payload = href.partition(",")
        if not separator or not header[5:].lower().startswith("image/"):
            return RenderIssue(
                code="IMAGE_DATA_INVALID",
                check="images",
                element_id=element_id,
                message="embedded image must use a non-empty image data URI",
            )
        try:
            decoded = (
                base64.b64decode(payload, validate=True)
                if ";base64" in header.lower()
                else unquote_to_bytes(payload)
            )
        except (ValueError, binascii.Error):
            decoded = b""
        if not decoded:
            return RenderIssue(
                code="IMAGE_DATA_INVALID",
                check="images",
                element_id=element_id,
                message="embedded image data is empty or invalid",
            )
        return None

    parsed = urlsplit(href)
    if parsed.scheme in {"http", "https"}:
        return RenderIssue(
            code="IMAGE_REFERENCE_UNSUPPORTED",
            check="images",
            element_id=element_id,
            message="remote images are not fetched during validation",
        )
    if parsed.scheme not in {"", "file"} or parsed.netloc:
        return RenderIssue(
            code="IMAGE_REFERENCE_UNSUPPORTED",
            check="images",
            element_id=element_id,
            message=f"unsupported image reference {href!r}",
        )
    path_text = unquote(parsed.path)
    if not path_text:
        return RenderIssue(
            code="IMAGE_HREF_MISSING",
            check="images",
            element_id=element_id,
            message="image reference has no file path",
        )
    candidate = Path(path_text)
    if not candidate.is_absolute():
        candidate = svg_directory / candidate
    try:
        exists = candidate.is_file() and candidate.stat().st_size > 0
    except OSError:
        exists = False
    if not exists:
        return RenderIssue(
            code="IMAGE_FILE_MISSING",
            check="images",
            element_id=element_id,
            message=f"image file does not exist or is empty: {path_text}",
        )
    return None


def _check_images(
    root: ET.Element,
    managed: Sequence[ManagedElement],
    *,
    layout: Mapping[str, Any],
    svg_directory: Path,
) -> tuple[list[RenderIssue], int, int]:
    issues: list[RenderIssue] = []
    image_nodes = [
        node
        for node in root.iter()
        if _local_name(node.tag) == "image"
    ]
    for node in image_nodes:
        issue = _validate_image_href(
            node,
            svg_directory=svg_directory,
        )
        if issue is not None:
            issues.append(issue)

    _, _, _, visual_metadata = _layout_indexes(layout)
    rendered = [
        element for element in managed if element.role == "visual"
    ]
    by_layout_id: dict[str, list[ManagedElement]] = {}
    for element in rendered:
        by_layout_id.setdefault(element.layout_id, []).append(element)
    for source_id, metadata in visual_metadata.items():
        candidates = by_layout_id.get(source_id, [])
        if not candidates:
            issues.append(
                RenderIssue(
                    code="VISUAL_ELEMENT_MISSING",
                    check="images",
                    layout_id=source_id,
                    message="layout visual has no managed SVG element",
                )
            )
            continue
        if len(candidates) > 1:
            issues.append(
                RenderIssue(
                    code="VISUAL_ELEMENT_DUPLICATE",
                    check="images",
                    layout_id=source_id,
                    message=(
                        f"layout visual has {len(candidates)} managed "
                        "SVG elements"
                    ),
                )
            )
        if metadata["element_type"] == "figure" and not any(
            _descendant_images(candidate.node)
            for candidate in candidates
        ):
            issues.append(
                RenderIssue(
                    code="FIGURE_IMAGE_MISSING",
                    check="images",
                    layout_id=source_id,
                    message="figure visual contains no image element",
                )
            )
    missing_codes = {
        "IMAGE_HREF_MISSING",
        "IMAGE_DATA_INVALID",
        "IMAGE_FILE_MISSING",
        "IMAGE_REFERENCE_UNSUPPORTED",
        "VISUAL_ELEMENT_MISSING",
        "VISUAL_ELEMENT_DUPLICATE",
        "FIGURE_IMAGE_MISSING",
    }
    missing_count = sum(issue.code in missing_codes for issue in issues)
    return issues, len(rendered), missing_count


def _check_text_overflow(
    managed: Sequence[ManagedElement],
    *,
    layout: Mapping[str, Any],
) -> tuple[list[RenderIssue], int]:
    issues: list[RenderIssue] = []
    _, _, text_regions, _ = _layout_indexes(layout)
    text_elements = [
        element for element in managed if element.role == "text"
    ]
    by_region: dict[str, list[ManagedElement]] = {}
    for element in text_elements:
        by_region.setdefault(element.layout_id, []).append(element)
    for region_id in sorted(text_regions):
        if region_id not in by_region:
            issues.append(
                RenderIssue(
                    code="TEXT_REGION_MISSING",
                    check="text_overflow",
                    layout_id=region_id,
                    message="layout text region has no managed text element",
                )
            )

    overflow_elements: set[str] = set()
    for element in text_elements:
        region = text_regions[element.layout_id]
        geometric_overflow = not _contains(region, element.bbox)
        if geometric_overflow or element.declared_overflow:
            overflow_elements.add(element.element_id)
            reason = (
                "text bbox exceeds its layout text region"
                if geometric_overflow
                else "renderer declared text overflow"
            )
            issues.append(
                RenderIssue(
                    code="TEXT_OVERFLOW",
                    check="text_overflow",
                    element_id=element.element_id,
                    layout_id=element.layout_id,
                    bbox=element.bbox,
                    message=reason,
                )
            )
    return issues, len(overflow_elements)


def _nodes_with_attribute(
    root: ET.Element,
    attribute: str,
) -> list[ET.Element]:
    return [node for node in root.iter() if attribute in node.attrib]


def _parse_prefixed_bbox(node: ET.Element, prefix: str) -> Box:
    names = tuple(
        f"{prefix}{name}" for name in ("x", "y", "width", "height")
    )
    if any(name not in node.attrib for name in names):
        raise ValueError(f"missing one or more {prefix} bbox fields")
    x, y, width, height = (
        _parse_finite_number(node.attrib[name]) for name in names
    )
    if width <= 0 or height <= 0:
        raise ValueError("bbox width and height must be positive")
    return Box(x, y, width, height)


def _same_box(first: Box, second: Box) -> bool:
    return all(
        abs(left - right) <= EPSILON
        for left, right in (
            (first.x, second.x),
            (first.y, second.y),
            (first.width, second.width),
            (first.height, second.height),
        )
    )


def _check_font_sizes(
    root: ET.Element,
    *,
    text_layout: Mapping[str, Any],
    render_manifest: Mapping[str, Any],
    layout_unit: str,
) -> tuple[list[RenderIssue], int, int]:
    issues: list[RenderIssue] = []
    nodes = _nodes_with_attribute(root, "data-p2p-text-block-id")
    by_id: dict[str, list[ET.Element]] = {}
    for node in nodes:
        by_id.setdefault(node.attrib["data-p2p-text-block-id"], []).append(node)
    manifest_texts = {
        cast(str, record["text_block_id"]): record
        for record in cast(
            list[Mapping[str, Any]],
            render_manifest["texts"],
        )
    }
    manifest_text_ids = [
        cast(str, record["text_block_id"])
        for record in cast(
            list[Mapping[str, Any]],
            render_manifest["texts"],
        )
    ]
    expected_blocks = cast(
        list[Mapping[str, Any]],
        text_layout["text_blocks"],
    )
    failed: set[str] = set()
    for block in expected_blocks:
        block_id = cast(str, block["id"])
        section_id = cast(str, block["section_id"])
        content_block_id = cast(str | None, block.get("content_block_id"))
        candidates = by_id.get(block_id, [])
        if len(candidates) != 1:
            failed.add(block_id)
            issues.append(
                RenderIssue(
                    code="TEXT_BLOCK_COVERAGE",
                    check="font_sizes",
                    message=(
                        f"expected exactly one SVG text block, got "
                        f"{len(candidates)}"
                    ),
                    element_id=block_id,
                    section_id=section_id,
                    content_block_id=content_block_id,
                )
            )
            continue
        node = candidates[0]
        typography = cast(Mapping[str, Any], block["typography"])
        expected_size = float(typography["font_size"])
        minimum_size = float(typography["minimum_size"])
        try:
            actual_size = _parse_finite_number(
                node.attrib["data-font-size-pt"]
            )
            declared_minimum = _parse_finite_number(
                node.attrib["data-minimum-font-size-pt"]
            )
            line_count = int(node.attrib["data-line-count"])
            block_bbox = _parse_prefixed_bbox(
                node,
                "data-block-bbox-",
            )
        except (KeyError, ValueError) as exc:
            failed.add(block_id)
            issues.append(
                RenderIssue(
                    code="TEXT_BLOCK_METADATA_INVALID",
                    check="font_sizes",
                    message=str(exc),
                    element_id=node.attrib.get("id"),
                    layout_id=cast(str, block["region_id"]),
                    section_id=section_id,
                    content_block_id=content_block_id,
                )
            )
            continue
        expected_bbox = _box_from_mapping(block)
        manifest_record = manifest_texts.get(block_id)
        descendants = [
            child
            for child in node.iter()
            if _local_name(child.tag) == "text"
        ]
        expected_canvas_size = points_to_unit(expected_size, layout_unit)
        descendant_sizes_valid = True
        for descendant in descendants:
            try:
                descendant_size = _parse_finite_number(
                    descendant.attrib["font-size"]
                )
            except (KeyError, ValueError):
                descendant_sizes_valid = False
                break
            if abs(descendant_size - expected_canvas_size) > 1e-5:
                descendant_sizes_valid = False
                break
        mismatches = (
            actual_size + EPSILON < minimum_size
            or abs(actual_size - expected_size) > EPSILON
            or abs(declared_minimum - minimum_size) > EPSILON
            or line_count != len(cast(list[Any], block["lines"]))
            or len(descendants) != len(cast(list[Any], block["lines"]))
            or not descendant_sizes_valid
            or not _same_box(block_bbox, expected_bbox)
            or node.attrib.get("data-overflow")
            != (
                "true"
                if cast(Mapping[str, Any], block["overflow"])["overflow"]
                else "false"
            )
            or manifest_record is None
            or (
                manifest_record is not None
                and (
                    manifest_record["section_id"] != section_id
                    or manifest_record["content_block_id"]
                    != content_block_id
                    or manifest_record["content_kind"]
                    != block["content_kind"]
                    or manifest_record["region_id"] != block["region_id"]
                    or manifest_record["font_role"]
                    != typography["font_role"]
                    or manifest_record["svg_element_id"]
                    != node.attrib.get("id")
                    or float(manifest_record["font_size_pt"])
                    != expected_size
                    or float(manifest_record["minimum_font_size_pt"])
                    != minimum_size
                    or int(manifest_record["line_count"])
                    != len(cast(list[Any], block["lines"]))
                    or bool(manifest_record["overflow_status"])
                    != bool(
                        cast(Mapping[str, Any], block["overflow"])["overflow"]
                    )
                    or not _same_box(
                        _box_from_mapping(
                            cast(
                                Mapping[str, Any],
                                manifest_record["bbox"],
                            )
                        ),
                        expected_bbox,
                    )
                )
            )
        )
        if mismatches:
            failed.add(block_id)
            issues.append(
                RenderIssue(
                    code=(
                        "FONT_BELOW_MINIMUM"
                        if actual_size + EPSILON < minimum_size
                        else "TEXT_BLOCK_RENDER_MISMATCH"
                    ),
                    check="font_sizes",
                    message=(
                        f"rendered text metadata/glyphs differ from "
                        f"text_layout; font={actual_size:g}pt, "
                        f"minimum={minimum_size:g}pt"
                    ),
                    element_id=node.attrib.get("id"),
                    layout_id=cast(str, block["region_id"]),
                    section_id=section_id,
                    content_block_id=content_block_id,
                    bbox=block_bbox,
                )
            )
    unexpected = set(by_id) - {
        cast(str, block["id"]) for block in expected_blocks
    }
    for block_id in sorted(unexpected):
        failed.add(block_id)
        issues.append(
            RenderIssue(
                code="TEXT_BLOCK_UNEXPECTED",
                check="font_sizes",
                message="SVG contains a text block absent from text_layout",
                element_id=block_id,
            )
        )
    expected_ids = {
        cast(str, block["id"]) for block in expected_blocks
    }
    if (
        set(manifest_text_ids) != expected_ids
        or len(manifest_text_ids) != len(set(manifest_text_ids))
    ):
        failed.add("render_manifest.texts")
        issues.append(
            RenderIssue(
                code="TEXT_MANIFEST_COVERAGE",
                check="font_sizes",
                message=(
                    "render manifest text IDs must exactly and uniquely "
                    "cover text_layout blocks"
                ),
            )
        )
    return issues, len(expected_blocks), len(failed)


def _decode_data_image(node: ET.Element) -> bytes | None:
    href = node.attrib.get("href") or node.attrib.get(XLINK_HREF)
    if href is None or not href.startswith("data:image/"):
        return None
    header, separator, payload = href.partition(",")
    if not separator:
        return None
    try:
        return (
            base64.b64decode(payload, validate=True)
            if ";base64" in header.lower()
            else unquote_to_bytes(payload)
        )
    except (ValueError, binascii.Error):
        return None


def _check_asset_hashes(
    root: ET.Element,
    managed: Sequence[ManagedElement],
    *,
    layout: Mapping[str, Any],
    poster_assets: Mapping[str, Any],
    poster_assets_path: Path,
    render_manifest: Mapping[str, Any],
) -> tuple[list[RenderIssue], int, int]:
    issues: list[RenderIssue] = []
    assets = {
        cast(str, asset["source_id"]): asset
        for asset in cast(
            list[Mapping[str, Any]],
            poster_assets["assets"],
        )
    }
    manifest_visuals = {
        cast(str, record["source_id"]): record
        for record in cast(
            list[Mapping[str, Any]],
            render_manifest["visuals"],
        )
    }
    manifest_visual_ids = [
        cast(str, record["source_id"])
        for record in cast(
            list[Mapping[str, Any]],
            render_manifest["visuals"],
        )
    ]
    managed_visuals = {
        element.layout_id: element
        for element in managed
        if element.role == "visual"
    }
    failed: set[str] = set()
    for visual in cast(
        list[Mapping[str, Any]],
        layout["visual_elements"],
    ):
        source_id = cast(str, visual["source_id"])
        asset = assets.get(source_id)
        element = managed_visuals.get(source_id)
        manifest_record = manifest_visuals.get(source_id)
        if asset is None or element is None or manifest_record is None:
            failed.add(source_id)
            issues.append(
                RenderIssue(
                    code="ASSET_RENDER_COVERAGE",
                    check="asset_hashes",
                    message="asset, managed visual, or manifest record is missing",
                    layout_id=source_id,
                    source_id=source_id,
                    section_id=cast(str, visual["section_id"]),
                )
            )
            continue
        images = _descendant_images(element.node)
        payload = _decode_data_image(images[0]) if len(images) == 1 else None
        actual_embedded_hash = (
            hashlib.sha256(payload).hexdigest()
            if payload is not None
            else None
        )
        registry_path = (
            poster_assets_path.parent / cast(str, asset["path"])
        ).resolve()
        try:
            registry_hash = file_sha256(registry_path)
        except OSError:
            registry_hash = None
        expected_hash = cast(str, asset["sha256"])
        valid = (
            visual["asset_sha256"] == expected_hash
            and element.node.attrib.get("data-asset-sha256") == expected_hash
            and len(images) == 1
            and images[0].attrib.get("data-asset-sha256") == expected_hash
            and images[0].attrib.get("data-embed-status") == "embedded"
            and actual_embedded_hash == expected_hash
            and registry_hash == expected_hash
            and manifest_record["asset_sha256"] == expected_hash
            and manifest_record["embed_status"] == "embedded"
            and manifest_record["resolved_path"] == asset["path"]
            and manifest_record["svg_element_id"] == element.element_id
            and manifest_record["section_id"] == visual["section_id"]
            and manifest_record["asset_type"] == asset["asset_type"]
            and manifest_record["media_type"] == asset["media_type"]
            and manifest_record["fit_mode"] == visual["fit_mode"]
            and manifest_record["caption_position"]
            == visual["resolved_caption_position"]
            and abs(
                float(manifest_record["effective_coverage_ratio"])
                - float(visual["effective_coverage_ratio"])
            )
            <= EPSILON
            and _same_box(
                _box_from_mapping(
                    cast(
                        Mapping[str, Any],
                        manifest_record["viewport_bbox"],
                    )
                ),
                _box_from_mapping(
                    cast(Mapping[str, Any], visual["viewport_bbox"])
                ),
            )
            and _same_box(
                _box_from_mapping(
                    cast(
                        Mapping[str, Any],
                        manifest_record["fitted_bbox"],
                    )
                ),
                _box_from_mapping(
                    cast(Mapping[str, Any], visual["fitted_bbox"])
                ),
            )
        )
        if not valid:
            failed.add(source_id)
            issues.append(
                RenderIssue(
                    code="ASSET_HASH_MISMATCH",
                    check="asset_hashes",
                    message=(
                        "registry, layout, SVG embedded payload, or manifest "
                        "asset hash/status differs"
                    ),
                    element_id=element.element_id,
                    layout_id=source_id,
                    source_id=source_id,
                    section_id=cast(str, visual["section_id"]),
                )
            )
    if (
        manifest_visual_ids != list(assets)
        or len(manifest_visual_ids) != len(set(manifest_visual_ids))
    ):
        failed.add("render_manifest.visuals")
        issues.append(
            RenderIssue(
                code="VISUAL_MANIFEST_COVERAGE",
                check="asset_hashes",
                message=(
                    "render manifest visual IDs must exactly, uniquely, and "
                    "in order cover poster_assets"
                ),
            )
        )
    return issues, len(assets), len(failed)


def _check_manifest_source_hashes(
    *,
    raw_svg: bytes,
    layout_path: Path,
    template_path: Path,
    text_layout_path: Path,
    poster_content_path: Path,
    poster_assets_path: Path,
    render_manifest: Mapping[str, Any],
) -> list[RenderIssue]:
    source = cast(Mapping[str, Mapping[str, Any]], render_manifest["source"])
    actual = {
        "svg": hashlib.sha256(raw_svg).hexdigest(),
        "layout": file_sha256(layout_path),
        "template": file_sha256(template_path),
        "text_layout": file_sha256(text_layout_path),
        "poster_content": file_sha256(poster_content_path),
        "poster_assets": file_sha256(poster_assets_path),
    }
    issues: list[RenderIssue] = []
    for artifact, digest in actual.items():
        if source[artifact]["sha256"] != digest:
            issues.append(
                RenderIssue(
                    code="RENDER_MANIFEST_SOURCE_HASH_MISMATCH",
                    check="asset_hashes",
                    message=(
                        f"render manifest {artifact} hash differs from "
                        "the validated file"
                    ),
                )
            )
    return issues


def _check_image_coverage(
    managed: Sequence[ManagedElement],
    *,
    layout: Mapping[str, Any],
    template: Template,
) -> tuple[list[RenderIssue], int, int]:
    issues: list[RenderIssue] = []
    managed_visuals = {
        element.layout_id: element
        for element in managed
        if element.role == "visual"
    }
    minimum = (
        template.component_constraints.visual.min_effective_image_coverage
    )
    failed: set[str] = set()
    visuals = cast(
        list[Mapping[str, Any]],
        layout["visual_elements"],
    )
    for visual in visuals:
        source_id = cast(str, visual["source_id"])
        element = managed_visuals.get(source_id)
        coverage = float(visual["effective_coverage_ratio"])
        valid = element is not None and coverage + EPSILON >= minimum
        if element is not None:
            try:
                declared = _parse_finite_number(
                    element.node.attrib["data-effective-coverage-ratio"]
                )
            except (KeyError, ValueError):
                valid = False
            else:
                valid = valid and abs(declared - coverage) <= EPSILON
            images = _descendant_images(element.node)
            if len(images) != 1:
                valid = False
            else:
                try:
                    image_box = Box(
                        _parse_finite_number(images[0].attrib["x"]),
                        _parse_finite_number(images[0].attrib["y"]),
                        _parse_finite_number(images[0].attrib["width"]),
                        _parse_finite_number(images[0].attrib["height"]),
                    )
                except (KeyError, ValueError):
                    valid = False
                else:
                    valid = valid and _same_box(
                        image_box,
                        _box_from_mapping(
                            cast(Mapping[str, Any], visual["fitted_bbox"])
                        ),
                    )
        if visual["size_level"] == "hero":
            valid = valid and (
                float(visual["focal_visual_area_ratio"]) + EPSILON
                >= (
                    template.component_constraints.visual
                    .min_focal_visual_area_ratio
                )
            )
        if not valid:
            failed.add(source_id)
            issues.append(
                RenderIssue(
                    code="IMAGE_COVERAGE_INVALID",
                    check="image_coverage",
                    message=(
                        f"effective coverage {coverage:.4f} must be at least "
                        f"{minimum:.4f}, with fitted image bbox preserved"
                    ),
                    element_id=element.element_id if element else None,
                    layout_id=source_id,
                    source_id=source_id,
                    section_id=cast(str, visual["section_id"]),
                    bbox=(
                        element.bbox
                        if element is not None
                        else _box_from_mapping(visual)
                    ),
                )
            )
    return issues, len(visuals), len(failed)


def _check_section_occupancy(
    managed: Sequence[ManagedElement],
    *,
    layout: Mapping[str, Any],
) -> tuple[list[RenderIssue], int, int]:
    issues: list[RenderIssue] = []
    managed_sections = {
        element.layout_id: element
        for element in managed
        if element.role == "section"
    }
    failed: set[str] = set()
    sections = cast(list[Mapping[str, Any]], layout["sections"])
    for section in sections:
        section_id = cast(str, section["id"])
        element = managed_sections.get(section_id)
        if element is None:
            failed.add(section_id)
            issues.append(
                RenderIssue(
                    code="SECTION_RENDER_MISSING",
                    check="section_occupancy",
                    message="section has no managed SVG element",
                    section_id=section_id,
                    layout_id=section_id,
                )
            )
            continue
        expected = float(section["estimated_occupancy_ratio"])
        try:
            declared = _parse_finite_number(
                element.node.attrib["data-occupancy-ratio"]
            )
        except (KeyError, ValueError):
            declared = math.nan
        if not math.isfinite(declared) or abs(declared - expected) > EPSILON:
            failed.add(section_id)
            issues.append(
                RenderIssue(
                    code="SECTION_OCCUPANCY_MISMATCH",
                    check="section_occupancy",
                    message="SVG occupancy metadata differs from layout",
                    element_id=element.element_id,
                    layout_id=section_id,
                    section_id=section_id,
                )
            )
        elif expected < 0.30 - EPSILON:
            issues.append(
                RenderIssue(
                    code="LOW_SECTION_OCCUPANCY",
                    check="section_occupancy",
                    severity="warning",
                    message=f"section occupancy {expected:.3f} is below 0.300",
                    element_id=element.element_id,
                    layout_id=section_id,
                    section_id=section_id,
                )
            )
    return issues, len(sections), len(failed)


def _expected_display_role(
    section: Mapping[str, Any],
    *,
    layout: Mapping[str, Any],
    text_layout: Mapping[str, Any],
) -> str:
    section_id = cast(str, section["id"])
    visuals = [
        visual
        for visual in cast(
            list[Mapping[str, Any]],
            layout["visual_elements"],
        )
        if visual["section_id"] == section_id
    ]
    if visuals:
        return (
            "evidence"
            if section["composition"] in {"comparison_pair", "result_grid"}
            else "visual"
        )
    evidence_kinds = {
        "key_number",
        "comparison",
        "result_highlight",
        "takeaway",
    }
    if section["composition"] == "highlight_with_evidence" or any(
        block["section_id"] == section_id
        and block["content_kind"] in evidence_kinds
        for block in cast(
            list[Mapping[str, Any]],
            text_layout["text_blocks"],
        )
    ):
        return "evidence"
    return "standard"


def _expected_surface_style(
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


def _check_poster_header(
    root: ET.Element,
    *,
    layout: Mapping[str, Any],
    poster_content: Mapping[str, Any],
    render_manifest: Mapping[str, Any],
) -> tuple[list[RenderIssue], int, int]:
    issues: list[RenderIssue] = []
    failed: set[str] = set()
    identity = cast(
        Mapping[str, Any],
        poster_content["poster_identity"],
    )
    header_regions = [
        region
        for region in cast(
            list[Mapping[str, Any]],
            layout["regions"],
        )
        if region["role"] == "header"
    ]
    if len(header_regions) != 1:
        return (
            [
                RenderIssue(
                    code="POSTER_HEADER_REGION_INVALID",
                    check="template_composition",
                    message="layout must contain exactly one header region",
                )
            ],
            4,
            4,
        )
    header_region = header_regions[0]
    header_box = _box_from_mapping(header_region)
    manifest_header = cast(
        Mapping[str, Any],
        render_manifest["header"],
    )
    manifest_blocks = cast(
        list[Mapping[str, Any]],
        manifest_header["blocks"],
    )
    expected_specs = (
        (
            "TitleBlock",
            "display_title",
            identity["display_title"],
            [identity["display_title"]],
            str(identity["display_title"]),
        ),
        (
            "AuthorBlock",
            "authors",
            identity["authors"],
            [
                author["name"]
                for author in cast(
                    list[Mapping[str, Any]],
                    identity["authors"],
                )
            ],
            " · ".join(
                cast(str, author["name"])
                for author in cast(
                    list[Mapping[str, Any]],
                    identity["authors"],
                )
            ),
        ),
        (
            "AffiliationBlock",
            "affiliations",
            identity["affiliations"],
            [
                affiliation["name"]
                for affiliation in cast(
                    list[Mapping[str, Any]],
                    identity["affiliations"],
                )
            ],
            " · ".join(
                cast(str, affiliation["name"])
                for affiliation in cast(
                    list[Mapping[str, Any]],
                    identity["affiliations"],
                )
            ),
        ),
        (
            "LogoBlock",
            "logos",
            identity["logos"],
            [
                logo["alt_text"]
                for logo in cast(
                    list[Mapping[str, Any]],
                    identity["logos"],
                )
            ],
            "",
        ),
    )
    root_titles = [
        node
        for node in root
        if _local_name(node.tag) == "title"
    ]
    if (
        len(root_titles) != 1
        or root_titles[0].text != identity["display_title"]
        or root.attrib.get("aria-label") != identity["display_title"]
    ):
        failed.add("TitleBlock")
        issues.append(
            RenderIssue(
                code="POSTER_HEADER_ACCESSIBLE_TITLE_MISMATCH",
                check="template_composition",
                message="SVG title and aria-label must equal display_title",
            )
        )
    header_groups = [
        node
        for node in root.iter()
        if node.attrib.get("data-p2p-decor-role") == "poster-header"
    ]
    if (
        len(header_groups) != 1
        or header_groups[0].attrib.get("data-layout-region-id")
        != header_region["id"]
        or header_groups[0].attrib.get("data-source-value-sha256")
        != _canonical_sha256(identity)
        or manifest_header["region_id"] != header_region["id"]
        or manifest_header["identity_sha256"] != _canonical_sha256(identity)
        or not _same_box(
            _box_from_mapping(
                cast(Mapping[str, Any], manifest_header["bbox"])
            ),
            header_box,
        )
    ):
        failed.add("header")
        issues.append(
            RenderIssue(
                code="POSTER_HEADER_IDENTITY_MISMATCH",
                check="template_composition",
                message="header SVG/manifest identity or geometry differs",
            )
        )

    svg_blocks: dict[str, list[ET.Element]] = {}
    for node in root.iter():
        block_type = node.attrib.get("data-p2p-header-block")
        if block_type is not None:
            svg_blocks.setdefault(block_type, []).append(node)
    manifest_by_type = {
        cast(str, block["block_type"]): block for block in manifest_blocks
    }
    for block_type, source_field, source_value, values, joined_text in (
        expected_specs
    ):
        expected_status = "rendered" if values else "omitted_missing"
        manifest_block = manifest_by_type.get(block_type)
        nodes = svg_blocks.get(block_type, [])
        mismatch = (
            manifest_block is None
            or (
                manifest_block is not None
                and (
                    manifest_block["source_field"] != source_field
                    or manifest_block["source_value_sha256"]
                    != _canonical_sha256(source_value)
                    or manifest_block["values"] != values
                    or manifest_block["item_count"] != len(values)
                    or manifest_block["render_status"] != expected_status
                    or len(nodes) != (1 if values else 0)
                )
            )
        )
        if mismatch:
            failed.add(block_type)
            issues.append(
                RenderIssue(
                    code="POSTER_HEADER_BLOCK_MISMATCH",
                    check="template_composition",
                    message=(
                        f"{block_type} does not match "
                        f"poster_identity.{source_field}"
                    ),
                )
            )
            continue
        if not values:
            continue
        assert manifest_block is not None
        node = nodes[0]
        try:
            block_box = _parse_prefixed_bbox(node, "data-bbox-")
        except ValueError as exc:
            failed.add(block_type)
            issues.append(
                RenderIssue(
                    code="POSTER_HEADER_BBOX_INVALID",
                    check="template_composition",
                    message=str(exc),
                    element_id=node.attrib.get("id"),
                )
            )
            continue
        if (
            node.attrib.get("data-source-field") != source_field
            or node.attrib.get("data-source-value-sha256")
            != _canonical_sha256(source_value)
            or node.attrib.get("data-render-status") != "rendered"
            or manifest_block["bbox"] is None
            or not _same_box(
                block_box,
                _box_from_mapping(
                    cast(Mapping[str, Any], manifest_block["bbox"])
                ),
            )
            or not _contains(header_box, block_box)
            or node.attrib.get("id")
            not in cast(list[str], manifest_block["svg_element_ids"])
        ):
            failed.add(block_type)
            issues.append(
                RenderIssue(
                    code="POSTER_HEADER_RENDER_MISMATCH",
                    check="template_composition",
                    message=f"{block_type} metadata or bounds differ",
                    element_id=node.attrib.get("id"),
                    bbox=block_box,
                )
            )
            continue
        if block_type == "LogoBlock":
            logo_images = [
                child
                for child in node
                if _local_name(child.tag) == "image"
            ]
            expected_hashes = [
                logo["sha256"]
                for logo in cast(
                    list[Mapping[str, Any]],
                    identity["logos"],
                )
            ]
            expected_logo_ids = [
                logo["id"]
                for logo in cast(
                    list[Mapping[str, Any]],
                    identity["logos"],
                )
            ]
            embedded_hashes = [
                hashlib.sha256(
                    _decode_data_image(image) or b""
                ).hexdigest()
                for image in logo_images
            ]
            if (
                len(logo_images) != len(values)
                or [
                    image.attrib.get("data-logo-asset-sha256")
                    for image in logo_images
                ]
                != expected_hashes
                or [
                    image.attrib.get("data-p2p-logo-id")
                    for image in logo_images
                ]
                != expected_logo_ids
                or embedded_hashes != expected_hashes
                or manifest_block["asset_sha256s"] != expected_hashes
            ):
                failed.add(block_type)
                issues.append(
                    RenderIssue(
                        code="POSTER_LOGO_RENDER_MISMATCH",
                        check="template_composition",
                        message="LogoBlock assets differ from poster_identity",
                        element_id=node.attrib.get("id"),
                    )
                )
        else:
            text_nodes = [
                child
                for child in node
                if _local_name(child.tag) == "text"
            ]
            rendered_text = " ".join(
                child.text or "" for child in text_nodes
            )
            if (
                rendered_text != joined_text
                or len(text_nodes) != manifest_block["line_count"]
                or int(node.attrib.get("data-line-count", "-1"))
                != manifest_block["line_count"]
            ):
                failed.add(block_type)
                issues.append(
                    RenderIssue(
                        code="POSTER_HEADER_TEXT_MISMATCH",
                        check="template_composition",
                        message=f"{block_type} visible text differs",
                        element_id=node.attrib.get("id"),
                    )
                )
    if set(manifest_by_type) != {
        "TitleBlock",
        "AuthorBlock",
        "AffiliationBlock",
        "LogoBlock",
    }:
        failed.add("manifest.header.blocks")
        issues.append(
            RenderIssue(
                code="POSTER_HEADER_MANIFEST_COVERAGE",
                check="template_composition",
                message="manifest must cover exactly four HeaderBlock types",
            )
        )
    return issues, 4, len(failed)


def _check_template_composition(
    root: ET.Element,
    managed: Sequence[ManagedElement],
    *,
    layout: Mapping[str, Any],
    text_layout: Mapping[str, Any],
    template: Template,
) -> tuple[list[RenderIssue], int, int]:
    issues: list[RenderIssue] = []
    failed: set[str] = set()
    root_expected = {
        "data-template-id": template.template_id,
        "data-template-version": template.template_version,
        "data-layout-type": template.compatibility.layout_type,
        "data-topology-kind": template.layout.topology.kind,
        "data-reading-axis": template.layout.topology.reading_axis,
        "data-connector-policy": template.layout.topology.connector_policy,
        "data-visual-style-tag": template.metadata.visual_style_tag,
    }
    for attribute, expected in root_expected.items():
        if root.attrib.get(attribute) != expected:
            failed.add("root")
            issues.append(
                RenderIssue(
                    code="TEMPLATE_ROOT_METADATA_MISMATCH",
                    check="template_composition",
                    message=f"{attribute} must equal {expected!r}",
                    element_id=root.attrib.get("id"),
                )
            )
    managed_sections = {
        element.layout_id: element
        for element in managed
        if element.role == "section"
    }
    sections = sorted(
        cast(list[Mapping[str, Any]], layout["sections"]),
        key=lambda item: cast(int, item["reading_order_index"]),
    )
    surface_styles: set[str] = set()
    for index, section in enumerate(sections, start=1):
        section_id = cast(str, section["id"])
        element = managed_sections.get(section_id)
        if element is None:
            failed.add(section_id)
            continue
        region_id = cast(str, section["region_id"])
        emphasis = template.region(region_id).preferences.emphasis
        display_role = _expected_display_role(
            section,
            layout=layout,
            text_layout=text_layout,
        )
        supported_display_roles = (
            template.region(region_id).preferences.supported_node_kinds
        )
        surface = _expected_surface_style(
            topology_kind=template.layout.topology.kind,
            emphasis=emphasis,
            display_role=display_role,
            section_index=index,
            region_id=region_id,
        )
        surface_styles.add(surface)
        expected_attributes = {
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
        }
        if display_role not in supported_display_roles or any(
            element.node.attrib.get(attribute) != expected
            for attribute, expected in expected_attributes.items()
        ):
            failed.add(section_id)
            issues.append(
                RenderIssue(
                    code="SECTION_COMPOSITION_MISMATCH",
                    check="template_composition",
                    message=(
                        "section composition, emphasis, supported display "
                        "role, or surface style does not match template/layout"
                    ),
                    element_id=element.element_id,
                    layout_id=section_id,
                    section_id=section_id,
                )
            )
    if len(sections) > 1 and len(surface_styles) < 2:
        failed.add("surface_styles")
        issues.append(
            RenderIssue(
                code="TEMPLATE_SURFACE_VARIATION_MISSING",
                check="template_composition",
                message=(
                    "template-aware rendering must expose at least two "
                    "section surface roles"
                ),
            )
        )
    connectors = [
        node
        for node in root.iter()
        if node.attrib.get("data-p2p-decor-role") == "connector"
    ]
    expected_connectors = (
        0
        if template.layout.topology.connector_policy == "none"
        else max(0, len(sections) - 1)
    )
    if len(connectors) != expected_connectors:
        failed.add("connectors")
        issues.append(
            RenderIssue(
                code="TEMPLATE_CONNECTOR_MISMATCH",
                check="template_composition",
                message=(
                    f"expected {expected_connectors} connector(s), got "
                    f"{len(connectors)}"
                ),
            )
        )
    focal_regions = {
        region.id
        for region in template.content_regions
        if region.preferences.emphasis == "focal"
    }
    rendered_focal = {
        node.attrib.get("data-region-id")
        for node in root.iter()
        if node.attrib.get("data-p2p-decor-role") == "focal-region"
    }
    if not focal_regions.issubset(rendered_focal):
        failed.add("focal_regions")
        issues.append(
            RenderIssue(
                code="TEMPLATE_FOCAL_REGION_MISSING",
                check="template_composition",
                message="one or more template focal regions are not rendered",
            )
        )
    visual_by_id = {
        element.layout_id: element
        for element in managed
        if element.role == "visual"
    }
    for visual in cast(
        list[Mapping[str, Any]],
        layout["visual_elements"],
    ):
        source_id = cast(str, visual["source_id"])
        element = visual_by_id.get(source_id)
        if element is None or (
            element.node.attrib.get("data-caption-position")
            != visual["resolved_caption_position"]
            or element.node.attrib.get("data-caption-region-id")
            != visual["caption_text_region_id"]
        ):
            failed.add(source_id)
            issues.append(
                RenderIssue(
                    code="CAPTION_PLACEMENT_MISMATCH",
                    check="template_composition",
                    message="visual caption placement differs from layout",
                    element_id=element.element_id if element else None,
                    layout_id=source_id,
                    source_id=source_id,
                    section_id=cast(str, visual["section_id"]),
                )
            )
    return issues, len(sections), len(failed)


def validate_render_report_document(
    report: Any,
    *,
    schema_path: str | Path = DEFAULT_RENDER_REPORT_SCHEMA_PATH,
) -> tuple[dict[str, str], ...]:
    """Validate render_report.json against its closed JSON Schema."""
    return tuple(
        {
            "path": cast(str, error["path"]),
            "message": cast(str, error["message"]),
        }
        for error in validation_errors(report, _load_schema(schema_path))
    )


def compute_render_report(
    svg_path: str | Path,
    layout: Mapping[str, Any],
    *,
    layout_path: str | Path | None = None,
    svg_sha256: str | None = None,
    layout_sha256: str | None = None,
    generated_at: str | None = None,
    skill_version: str = "1.0.0",
    schema_path: str | Path = DEFAULT_RENDER_REPORT_SCHEMA_PATH,
    template: Template | None = None,
    template_path: str | Path | None = None,
    text_layout: Mapping[str, Any] | None = None,
    text_layout_path: str | Path | None = None,
    poster_content: Mapping[str, Any] | None = None,
    poster_content_path: str | Path | None = None,
    poster_assets: Mapping[str, Any] | None = None,
    poster_assets_path: str | Path | None = None,
    render_manifest: Mapping[str, Any] | None = None,
    render_manifest_path: str | Path | None = None,
) -> dict[str, Any]:
    """Validate one SVG file against an immutable validated layout."""
    full_context_values = (
        template,
        template_path,
        text_layout,
        text_layout_path,
        poster_content,
        poster_content_path,
        poster_assets,
        poster_assets_path,
        render_manifest,
        render_manifest_path,
    )
    if any(value is not None for value in full_context_values) and not all(
        value is not None for value in full_context_values
    ):
        raise RenderValidationError(
            "full render validation requires template, text_layout, "
            "poster_content, poster_assets, render_manifest, and every path"
        )
    full_validation = all(
        value is not None for value in full_context_values
    )
    layout_issues = validate_layout_document(layout)
    if layout_issues:
        details = "; ".join(
            f"{issue.path}: {issue.message}"
            for issue in layout_issues[:10]
        )
        raise RenderValidationError(f"Invalid layout.json: {details}")

    resolved_svg_path = Path(svg_path).expanduser().resolve()
    try:
        raw_svg = resolved_svg_path.read_bytes()
    except OSError as exc:
        raise RenderValidationError(
            f"Cannot read poster SVG '{resolved_svg_path}': {exc}"
        ) from exc
    resolved_layout_path = (
        Path(layout_path).expanduser().resolve()
        if layout_path is not None
        else Path("layout.json")
    )
    if full_validation:
        resolved_template_path = Path(
            cast(str | Path, template_path)
        ).expanduser().resolve()
        resolved_text_layout_path = Path(
            cast(str | Path, text_layout_path)
        ).expanduser().resolve()
        resolved_content_path = Path(
            cast(str | Path, poster_content_path)
        ).expanduser().resolve()
        resolved_assets_path = Path(
            cast(str | Path, poster_assets_path)
        ).expanduser().resolve()
        resolved_manifest_path = Path(
            cast(str | Path, render_manifest_path)
        ).expanduser().resolve()
        documents = (
            layout,
            cast(Mapping[str, Any], text_layout),
            cast(Mapping[str, Any], poster_content),
            cast(Mapping[str, Any], poster_assets),
            cast(Mapping[str, Any], render_manifest),
        )
        if len({cast(str, document["document_id"]) for document in documents}) != 1:
            raise RenderValidationError(
                "full render validation document_id values differ"
            )
        manifest_schema_issues = validation_errors(
            render_manifest,
            _load_schema(DEFAULT_RENDER_MANIFEST_SCHEMA_PATH),
        )
        if manifest_schema_issues:
            details = "; ".join(
                f"{issue['path']}: {issue['message']}"
                for issue in manifest_schema_issues[:10]
            )
            raise RenderValidationError(
                f"Invalid render_manifest.json: {details}"
            )
    root, managed, svg_issues = _validate_svg_structure(
        raw_svg,
        layout=layout,
    )
    issues: list[RenderIssue] = list(svg_issues)
    parsed = root is not None

    if root is None:
        bounds_issues: list[RenderIssue] = []
        overlap_issues: list[RenderIssue] = []
        image_issues: list[RenderIssue] = []
        text_issues: list[RenderIssue] = []
        out_of_bounds_count = 0
        checked_pairs = 0
        rendered_visual_count = 0
        missing_image_count = 0
        text_overflow_count = 0
        font_issues: list[RenderIssue] = []
        asset_issues: list[RenderIssue] = []
        coverage_issues: list[RenderIssue] = []
        occupancy_issues: list[RenderIssue] = []
        template_issues: list[RenderIssue] = []
        font_checked = 0
        font_failed = 0
        asset_checked = 0
        asset_failed = 0
        coverage_checked = 0
        coverage_failed = 0
        occupancy_checked = 0
        occupancy_failed = 0
        template_checked = 0
        template_failed = 0
    else:
        bounds_issues, out_of_bounds_count = _check_bounds(
            managed,
            layout=layout,
        )
        overlap_issues, checked_pairs = _check_overlaps(managed)
        (
            image_issues,
            rendered_visual_count,
            missing_image_count,
        ) = _check_images(
            root,
            managed,
            layout=layout,
            svg_directory=resolved_svg_path.parent,
        )
        text_issues, text_overflow_count = _check_text_overflow(
            managed,
            layout=layout,
        )
        issues.extend(bounds_issues)
        issues.extend(overlap_issues)
        issues.extend(image_issues)
        issues.extend(text_issues)
        if full_validation:
            assert template is not None
            assert text_layout is not None
            assert poster_content is not None
            assert poster_assets is not None
            assert render_manifest is not None
            font_issues, font_checked, font_failed = _check_font_sizes(
                root,
                text_layout=text_layout,
                render_manifest=render_manifest,
                layout_unit=cast(
                    str,
                    cast(Mapping[str, Any], layout["canvas"])["unit"],
                ),
            )
            asset_issues, asset_checked, asset_failed = (
                _check_asset_hashes(
                    root,
                    managed,
                    layout=layout,
                    poster_assets=poster_assets,
                    poster_assets_path=resolved_assets_path,
                    render_manifest=render_manifest,
                )
            )
            manifest_source_issues = _check_manifest_source_hashes(
                raw_svg=raw_svg,
                layout_path=resolved_layout_path,
                template_path=resolved_template_path,
                text_layout_path=resolved_text_layout_path,
                poster_content_path=resolved_content_path,
                poster_assets_path=resolved_assets_path,
                render_manifest=render_manifest,
            )
            asset_issues.extend(manifest_source_issues)
            if manifest_source_issues:
                asset_failed += len(manifest_source_issues)
            coverage_issues, coverage_checked, coverage_failed = (
                _check_image_coverage(
                    managed,
                    layout=layout,
                    template=template,
                )
            )
            occupancy_issues, occupancy_checked, occupancy_failed = (
                _check_section_occupancy(
                    managed,
                    layout=layout,
                )
            )
            template_issues, template_checked, template_failed = (
                _check_template_composition(
                    root,
                    managed,
                    layout=layout,
                    text_layout=text_layout,
                    template=template,
                )
            )
            header_issues, header_checked, header_failed = (
                _check_poster_header(
                    root,
                    layout=layout,
                    poster_content=poster_content,
                    render_manifest=render_manifest,
                )
            )
            template_issues.extend(header_issues)
            template_checked += header_checked
            template_failed += header_failed
            issues.extend(font_issues)
            issues.extend(asset_issues)
            issues.extend(coverage_issues)
            issues.extend(occupancy_issues)
            issues.extend(template_issues)
        else:
            font_issues = []
            asset_issues = []
            coverage_issues = []
            occupancy_issues = []
            template_issues = []
            font_checked = 0
            font_failed = 0
            asset_checked = 0
            asset_failed = 0
            coverage_checked = 0
            coverage_failed = 0
            occupancy_checked = 0
            occupancy_failed = 0
            template_checked = 0
            template_failed = 0

    def check_status(
        check_issues: Sequence[RenderIssue],
        *,
        did_run: bool = True,
    ) -> str:
        if not did_run:
            return "not_run"
        return (
            "failed"
            if any(issue.severity == "error" for issue in check_issues)
            else "passed"
        )

    expected_visual_count = len(
        cast(list[Any], layout["visual_elements"])
    )
    expected_text_region_count = len(
        cast(list[Any], layout["text_regions"])
    )
    checks: dict[str, Any] = {
        "svg_validity": {
            "status": check_status(svg_issues),
            "parsed": parsed,
            "tracked_element_count": len(managed),
            "issue_count": len(svg_issues),
        },
        "bounds": {
            "status": check_status(
                bounds_issues,
                did_run=parsed,
            ),
            "checked_element_count": len(managed) if parsed else 0,
            "out_of_bounds_count": out_of_bounds_count,
            "issue_count": len(bounds_issues),
        },
        "overlaps": {
            "status": check_status(
                overlap_issues,
                did_run=parsed,
            ),
            "checked_pair_count": checked_pairs,
            "overlap_count": len(overlap_issues),
            "issue_count": len(overlap_issues),
        },
        "images": {
            "status": check_status(
                image_issues,
                did_run=parsed,
            ),
            "expected_visual_count": expected_visual_count,
            "rendered_visual_count": rendered_visual_count,
            "image_reference_count": (
                len(
                    [
                        node
                        for node in root.iter()
                        if _local_name(node.tag) == "image"
                    ]
                )
                if root is not None
                else 0
            ),
            "missing_count": missing_image_count,
            "issue_count": len(image_issues),
        },
        "text_overflow": {
            "status": check_status(
                text_issues,
                did_run=parsed,
            ),
            "expected_region_count": expected_text_region_count,
            "checked_text_element_count": (
                sum(element.role == "text" for element in managed)
                if parsed
                else 0
            ),
            "overflow_count": text_overflow_count,
            "issue_count": len(text_issues),
        },
        "font_sizes": {
            "status": check_status(
                font_issues,
                did_run=parsed and full_validation,
            ),
            "checked_count": font_checked,
            "failed_count": font_failed,
            "issue_count": len(font_issues),
        },
        "image_coverage": {
            "status": check_status(
                coverage_issues,
                did_run=parsed and full_validation,
            ),
            "checked_count": coverage_checked,
            "failed_count": coverage_failed,
            "issue_count": len(coverage_issues),
        },
        "asset_hashes": {
            "status": check_status(
                asset_issues,
                did_run=parsed and full_validation,
            ),
            "checked_count": asset_checked,
            "failed_count": asset_failed,
            "issue_count": len(asset_issues),
        },
        "section_occupancy": {
            "status": check_status(
                occupancy_issues,
                did_run=parsed and full_validation,
            ),
            "checked_count": occupancy_checked,
            "failed_count": occupancy_failed,
            "issue_count": len(occupancy_issues),
        },
        "template_composition": {
            "status": check_status(
                template_issues,
                did_run=parsed and full_validation,
            ),
            "checked_count": template_checked,
            "failed_count": template_failed,
            "issue_count": len(template_issues),
        },
    }
    error_count = sum(issue.severity == "error" for issue in issues)
    warning_count = sum(issue.severity == "warning" for issue in issues)
    failed_check_count = sum(
        value["status"] == "failed" for value in checks.values()
    )
    full_checks_ran = all(
        checks[name]["status"] != "not_run"
        for name in (
            "font_sizes",
            "image_coverage",
            "asset_hashes",
            "section_occupancy",
            "template_composition",
        )
    )
    valid = (
        error_count == 0
        and failed_check_count == 0
        and (not full_validation or full_checks_ran)
    )
    source: dict[str, Any] = {
        "svg_path": _source_label(resolved_svg_path),
        "svg_sha256": (
            svg_sha256
            or hashlib.sha256(raw_svg).hexdigest()
        ),
        "layout_path": _source_label(resolved_layout_path),
        "layout_sha256": (
            layout_sha256 or _canonical_sha256(layout)
        ),
        "layout_schema_version": layout["schema_version"],
    }
    if full_validation:
        assert template is not None
        assert text_layout is not None
        assert poster_content is not None
        assert poster_assets is not None
        assert render_manifest is not None
        source.update(
            {
                "template_path": _source_label(resolved_template_path),
                "template_sha256": file_sha256(resolved_template_path),
                "template_schema_version": template.schema_version,
                "template_id": template.template_id,
                "template_version": template.template_version,
                "text_layout_path": _source_label(
                    resolved_text_layout_path
                ),
                "text_layout_sha256": file_sha256(
                    resolved_text_layout_path
                ),
                "text_layout_schema_version": text_layout[
                    "schema_version"
                ],
                "poster_content_path": _source_label(
                    resolved_content_path
                ),
                "poster_content_sha256": file_sha256(
                    resolved_content_path
                ),
                "poster_content_schema_version": poster_content[
                    "schema_version"
                ],
                "poster_assets_path": _source_label(
                    resolved_assets_path
                ),
                "poster_assets_sha256": file_sha256(
                    resolved_assets_path
                ),
                "poster_assets_schema_version": poster_assets[
                    "schema_version"
                ],
                "render_manifest_path": _source_label(
                    resolved_manifest_path
                ),
                "render_manifest_sha256": file_sha256(
                    resolved_manifest_path
                ),
                "render_manifest_schema_version": render_manifest[
                    "schema_version"
                ],
            }
        )
    result: dict[str, Any] = {
        "artifact_type": "paper2poster.render_report",
        "schema_version": RENDER_REPORT_SCHEMA_VERSION,
        "document_id": layout["document_id"],
        "validation_mode": (
            "full" if full_validation else "geometry_only"
        ),
        "source": source,
        "provenance": {
            "method": "deterministic_render_validation",
            "module": "poster_render_validator",
            "skill": "paper2poster",
            "skill_version": skill_version,
            "generated_at": generated_at or _utc_now(),
        },
        "valid": valid,
        "status": "passed" if valid else "failed",
        "checks": checks,
        "issues": [issue.as_dict() for issue in issues],
        "summary": {
            "error_count": error_count,
            "warning_count": warning_count,
            "failed_check_count": failed_check_count,
        },
    }
    schema_errors = validate_render_report_document(
        result,
        schema_path=schema_path,
    )
    if schema_errors:
        details = "; ".join(
            f"{error['path']}: {error['message']}"
            for error in schema_errors[:10]
        )
        raise RenderValidationError(
            f"Generated render report violates schema: {details}"
        )
    return result


def build_render_report(
    svg_path: str | Path,
    layout_path: str | Path,
    *,
    output_path: str | Path | None = None,
    schema_path: str | Path = DEFAULT_RENDER_REPORT_SCHEMA_PATH,
    skill_version: str = "1.0.0",
    template_path: str | Path | None = None,
    text_layout_path: str | Path | None = None,
    poster_content_path: str | Path | None = None,
    poster_assets_path: str | Path | None = None,
    render_manifest_path: str | Path | None = None,
) -> dict[str, Any]:
    """Load inputs, validate the render, and write render_report.json."""
    resolved_svg_path = Path(svg_path).expanduser().resolve()
    resolved_layout_path = Path(layout_path).expanduser().resolve()
    layout = load_json_object(resolved_layout_path)
    full_paths = (
        template_path,
        text_layout_path,
        poster_content_path,
        poster_assets_path,
        render_manifest_path,
    )
    if any(path is not None for path in full_paths) and not all(
        path is not None for path in full_paths
    ):
        raise RenderValidationError(
            "full validation CLI requires --template, --text-layout, "
            "--poster-content, --poster-assets, and --render-manifest"
        )
    full_validation = all(path is not None for path in full_paths)
    resolved_template_path: Path | None = None
    resolved_text_layout_path: Path | None = None
    resolved_content_path: Path | None = None
    resolved_assets_path: Path | None = None
    resolved_manifest_path: Path | None = None
    template: Template | None = None
    text_layout: Mapping[str, Any] | None = None
    poster_content: Mapping[str, Any] | None = None
    poster_assets: Mapping[str, Any] | None = None
    render_manifest: Mapping[str, Any] | None = None
    if full_validation:
        resolved_template_path = Path(
            cast(str | Path, template_path)
        ).expanduser().resolve()
        resolved_text_layout_path = Path(
            cast(str | Path, text_layout_path)
        ).expanduser().resolve()
        resolved_content_path = Path(
            cast(str | Path, poster_content_path)
        ).expanduser().resolve()
        resolved_assets_path = Path(
            cast(str | Path, poster_assets_path)
        ).expanduser().resolve()
        resolved_manifest_path = Path(
            cast(str | Path, render_manifest_path)
        ).expanduser().resolve()
        template = load_template(resolved_template_path)
        text_layout = load_json_object(resolved_text_layout_path)
        poster_content = load_json_object(resolved_content_path)
        poster_assets = load_json_object(resolved_assets_path)
        render_manifest = load_json_object(resolved_manifest_path)
    report = compute_render_report(
        resolved_svg_path,
        layout,
        layout_path=resolved_layout_path,
        svg_sha256=file_sha256(resolved_svg_path),
        layout_sha256=file_sha256(resolved_layout_path),
        schema_path=schema_path,
        skill_version=skill_version,
        template=template,
        template_path=resolved_template_path,
        text_layout=text_layout,
        text_layout_path=resolved_text_layout_path,
        poster_content=poster_content,
        poster_content_path=resolved_content_path,
        poster_assets=poster_assets,
        poster_assets_path=resolved_assets_path,
        render_manifest=render_manifest,
        render_manifest_path=resolved_manifest_path,
    )
    resolved_output_path = (
        Path(output_path).expanduser().resolve()
        if output_path is not None
        else resolved_svg_path.with_name("render_report.json")
    )
    write_json_atomic(resolved_output_path, report)
    return report


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Deterministically validate poster.svg against layout.json "
            "without a browser, visual model, network, or LLM API."
        )
    )
    parser.add_argument("svg", type=Path)
    parser.add_argument("layout", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument(
        "--schema",
        type=Path,
        default=DEFAULT_RENDER_REPORT_SCHEMA_PATH,
    )
    parser.add_argument("--skill-version", default="1.0.0")
    parser.add_argument("--template", type=Path)
    parser.add_argument("--text-layout", type=Path)
    parser.add_argument("--poster-content", type=Path)
    parser.add_argument("--poster-assets", type=Path)
    parser.add_argument("--render-manifest", type=Path)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_argument_parser().parse_args(argv)
    try:
        report = build_render_report(
            args.svg,
            args.layout,
            output_path=args.output,
            schema_path=args.schema,
            skill_version=args.skill_version,
            template_path=args.template,
            text_layout_path=args.text_layout,
            poster_content_path=args.poster_content,
            poster_assets_path=args.poster_assets,
            render_manifest_path=args.render_manifest,
        )
    except RenderValidationError as exc:
        raise SystemExit(str(exc)) from exc
    print(
        json.dumps(
            {
                "valid": report["valid"],
                "status": report["status"],
                **cast(dict[str, Any], report["summary"]),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
