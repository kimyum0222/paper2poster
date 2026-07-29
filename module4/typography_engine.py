#!/usr/bin/env python3
"""Deterministic Typography Engine for Paper2Poster Module 4.

The engine maps immutable poster content into the text regions already fixed
by layout.json. It preserves every source string, estimates text metrics,
wraps lines, and reports overflow without changing content or geometry.
"""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from typing import Any, cast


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
from module4.layout_engine import (  # noqa: E402
    DEFAULT_LAYOUT_SCHEMA_PATH,
    validate_layout_document,
)
from module4.design_system import (  # noqa: E402
    DESIGN_SYSTEM_ID,
    DESIGN_SYSTEM_VERSION,
    design_system_snapshot,
    font_role,
    font_role_for_content,
    typography_style,
)
from module4.text_measurement import (  # noqa: E402
    TypographyStyle,
    UnicodeTextMeasurer,
    points_to_unit,
    unit_to_points,
    wrap_text,
)


DEFAULT_TEXT_LAYOUT_SCHEMA_PATH = (
    MODULE4_ROOT / "schemas" / "text-layout.schema.json"
)
TEXT_LAYOUT_SCHEMA_VERSION = "2.0.0"
EPSILON = 1e-6
CAPTION_CONTENT_KINDS = frozenset({"figure_caption", "caption"})


@dataclass(frozen=True, slots=True)
class TypographyIssue:
    """One input, integrity, geometry, or overflow validation issue."""

    code: str
    path: str
    message: str


class TypographyError(RuntimeError):
    """Base error for Typography Engine operations."""


class TypographyInputError(TypographyError):
    """Raised when layout and poster content cannot be mapped exactly."""

    def __init__(self, issues: Iterable[TypographyIssue]) -> None:
        self.issues = tuple(issues)
        super().__init__(_format_issues("Invalid typography input", self.issues))


class TextLayoutValidationError(TypographyError):
    """Raised when generated or supplied text_layout.json is invalid."""

    def __init__(self, issues: Iterable[TypographyIssue]) -> None:
        self.issues = tuple(issues)
        super().__init__(_format_issues("Invalid text layout", self.issues))


@dataclass(frozen=True, slots=True)
class RegionBox:
    id: str
    section_id: str
    purpose: str
    visual_source_id: str | None
    x: float
    y: float
    width: float
    height: float

    @property
    def bottom(self) -> float:
        return self.y + self.height


@dataclass(frozen=True, slots=True)
class ContentItem:
    section_id: str
    kind: str
    order_in_section: int
    text: str
    content_block_id: str | None = None
    visual_source_id: str | None = None


def _format_issues(
    label: str,
    issues: Sequence[TypographyIssue],
) -> str:
    details = "\n".join(
        f"- [{issue.code}] {issue.path}: {issue.message}"
        for issue in issues[:20]
    )
    if len(issues) > 20:
        details += f"\n- ... {len(issues) - 20} more error(s)"
    return f"{label}:\n{details}"


def _rounded(value: float) -> float:
    rounded = round(float(value), 6)
    return 0.0 if abs(rounded) < EPSILON else rounded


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
    schema_path = Path(path).expanduser().resolve()
    try:
        value = json.loads(schema_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise TypographyError(
            f"Cannot read text layout schema '{schema_path}': {exc}"
        ) from exc
    if not isinstance(value, dict):
        raise TypographyError(
            f"Text layout schema root must be an object: {schema_path}"
        )
    return value


def _duplicates(values: Iterable[str]) -> tuple[str, ...]:
    counts = Counter(values)
    return tuple(sorted(value for value, count in counts.items() if count > 1))


def _region_box(value: Mapping[str, Any]) -> RegionBox:
    return RegionBox(
        id=cast(str, value["id"]),
        section_id=cast(str, value["section_id"]),
        purpose=cast(str, value["purpose"]),
        visual_source_id=cast(str | None, value.get("visual_source_id")),
        x=float(value["x"]),
        y=float(value["y"]),
        width=float(value["width"]),
        height=float(value["height"]),
    )


def _content_items(
    poster_content: Mapping[str, Any],
    *,
    section_order: Sequence[str],
) -> tuple[ContentItem, ...]:
    sections = {
        cast(str, section["id"]): section
        for section in cast(
            list[Mapping[str, Any]],
            poster_content["sections"],
        )
    }
    items: list[ContentItem] = []
    for section_id in section_order:
        section = sections[section_id]
        items.append(
            ContentItem(
                section_id=section_id,
                kind="section_title",
                order_in_section=0,
                text=cast(str, section["title"]),
            )
        )
        for index, block in enumerate(
            cast(list[Mapping[str, Any]], section["content_blocks"]),
            start=1,
        ):
            items.append(
                ContentItem(
                    section_id=section_id,
                    kind=cast(str, block["type"]),
                    order_in_section=index,
                    text=cast(str, block["text"]),
                    content_block_id=cast(str, block["block_id"]),
                    visual_source_id=cast(
                        str | None,
                        block.get("visual_source_id"),
                    ),
                )
            )
    return tuple(items)


def validate_typography_inputs(
    layout: Any,
    poster_content: Any,
) -> tuple[TypographyIssue, ...]:
    """Validate both schemas and the exact content-to-region mapping."""
    issues: list[TypographyIssue] = []
    layout_issues = validate_layout_document(layout)
    issues.extend(
        TypographyIssue(
            code="LAYOUT_INVALID",
            path=issue.path,
            message=issue.message,
        )
        for issue in layout_issues
    )
    content_errors = validation_errors(poster_content, content_schema())
    issues.extend(
        TypographyIssue(
            code="POSTER_CONTENT_SCHEMA",
            path=cast(str, error["path"]),
            message=cast(str, error["message"]),
        )
        for error in content_errors
    )
    if issues or not isinstance(layout, Mapping) or not isinstance(
        poster_content,
        Mapping,
    ):
        return tuple(issues)

    layout_doc = cast(Mapping[str, Any], layout)
    content_doc = cast(Mapping[str, Any], poster_content)
    if layout_doc["document_id"] != content_doc["document_id"]:
        issues.append(
            TypographyIssue(
                code="DOCUMENT_ID_MISMATCH",
                path="$.document_id",
                message="layout and poster_content document_id values differ",
            )
        )

    layout_sections = cast(
        list[Mapping[str, Any]],
        layout_doc["sections"],
    )
    content_sections = cast(
        list[Mapping[str, Any]],
        content_doc["sections"],
    )
    layout_section_ids = [
        cast(str, section["id"]) for section in layout_sections
    ]
    content_section_ids = [
        cast(str, section["id"]) for section in content_sections
    ]
    for duplicate in _duplicates(content_section_ids):
        issues.append(
            TypographyIssue(
                code="DUPLICATE_CONTENT_SECTION",
                path="$.sections",
                message=f"content section {duplicate!r} is not unique",
            )
        )
    if set(layout_section_ids) != set(content_section_ids):
        issues.append(
            TypographyIssue(
                code="SECTION_COVERAGE",
                path="$.sections",
                message=(
                    "poster_content sections must exactly match layout "
                    "sections"
                ),
            )
        )

    text_regions = [
        _region_box(region)
        for region in cast(
            list[Mapping[str, Any]],
            layout_doc["text_regions"],
        )
    ]
    body_regions: dict[str, list[RegionBox]] = {}
    caption_regions: dict[str, list[RegionBox]] = {}
    for region in text_regions:
        if region.purpose == "section_body":
            body_regions.setdefault(region.section_id, []).append(region)
        elif region.visual_source_id is not None:
            caption_regions.setdefault(
                region.visual_source_id,
                [],
            ).append(region)

    for section_id in layout_section_ids:
        count = len(body_regions.get(section_id, []))
        if count != 1:
            issues.append(
                TypographyIssue(
                    code="SECTION_BODY_REGION_COUNT",
                    path="$.text_regions",
                    message=(
                        f"section {section_id!r} requires exactly one "
                        f"section_body region, got {count}"
                    ),
                )
            )

    caption_blocks: dict[str, list[tuple[str, str]]] = {}
    content_block_ids: list[str] = []
    for section in content_sections:
        section_id = cast(str, section["id"])
        for block in cast(
            list[Mapping[str, Any]],
            section["content_blocks"],
        ):
            block_id = cast(str, block["block_id"])
            content_block_ids.append(block_id)
            if block["type"] in CAPTION_CONTENT_KINDS:
                visual_source_id = cast(str, block["visual_source_id"])
                caption_blocks.setdefault(
                    visual_source_id,
                    [],
                ).append((section_id, block_id))
    for duplicate in _duplicates(content_block_ids):
        issues.append(
            TypographyIssue(
                code="DUPLICATE_CONTENT_BLOCK",
                path="$.sections[*].content_blocks",
                message=f"content block {duplicate!r} is not unique",
            )
        )

    visual_ids = set(caption_regions) | set(caption_blocks)
    for visual_source_id in sorted(visual_ids):
        regions = caption_regions.get(visual_source_id, [])
        blocks = caption_blocks.get(visual_source_id, [])
        if len(regions) != 1 or len(blocks) != 1:
            issues.append(
                TypographyIssue(
                    code="CAPTION_REGION_COVERAGE",
                    path="$.text_regions",
                    message=(
                        f"visual {visual_source_id!r} requires one caption "
                        f"block and one caption region; got "
                        f"{len(blocks)} block(s), {len(regions)} region(s)"
                    ),
                )
            )
            continue
        if regions[0].section_id != blocks[0][0]:
            issues.append(
                TypographyIssue(
                    code="CAPTION_SECTION_MISMATCH",
                    path=f"$.text_regions.{regions[0].id}",
                    message=(
                        f"caption block {blocks[0][1]!r} belongs to "
                        f"{blocks[0][0]!r}, not {regions[0].section_id!r}"
                    ),
                )
            )
    return tuple(issues)


def _font_family(language: str) -> str:
    primary = language.lower().split("-", 1)[0]
    return {
        "zh": "Noto Sans CJK SC",
        "ja": "Noto Sans CJK JP",
        "ko": "Noto Sans CJK KR",
    }.get(primary, "Noto Sans")


def select_typography_style(
    content_kind: str,
    *,
    language: str,
    available_width: float,
    geometry_unit: str,
) -> TypographyStyle:
    """Select the design-system default; geometry never scales the font."""
    del available_width, geometry_unit
    return typography_style(
        content_kind,
        font_family=_font_family(language),
    )


def _measurement_region(
    region: RegionBox,
    *,
    max_text_measure_width: float,
) -> RegionBox:
    """Cap line measure while preserving the composition-created region."""
    return replace(
        region,
        width=min(region.width, max_text_measure_width),
    )


def _aligned_x(
    *,
    alignment: str,
    region: RegionBox,
    width: float,
) -> float:
    if alignment == "center":
        return region.x + (region.width - width) / 2
    if alignment == "right":
        return region.x + region.width - width
    return region.x


def _layout_text_block(
    item: ContentItem,
    *,
    block_id: str,
    region: RegionBox,
    y: float,
    language: str,
    geometry_unit: str,
    max_text_measure_width: float,
    measurer: UnicodeTextMeasurer,
) -> dict[str, Any]:
    measure_region = _measurement_region(
        region,
        max_text_measure_width=max_text_measure_width,
    )
    style = select_typography_style(
        item.kind,
        language=language,
        available_width=measure_region.width,
        geometry_unit=geometry_unit,
    )
    role_name = font_role_for_content(item.kind)
    role = font_role(role_name)
    max_width_points = unit_to_points(measure_region.width, geometry_unit)
    wrapped = wrap_text(
        item.text,
        max_width=max_width_points,
        font_size=style.font_size,
        font_weight=style.font_weight,
        measurer=measurer,
    )
    line_height = points_to_unit(style.line_height, geometry_unit)
    line_widths = tuple(
        points_to_unit(width, geometry_unit)
        for width in wrapped.line_widths
    )
    required_height = line_height * len(wrapped.lines)
    required_width = max(line_widths, default=0.0)
    available_height = max(0.0, region.bottom - y)
    width_overflow = (
        wrapped.glyph_overflow
        or required_width > measure_region.width + EPSILON
    )
    height_overflow = required_height > available_height + EPSILON
    overflow = width_overflow or height_overflow
    reason = (
        "text width exceeds region"
        if width_overflow
        else "text height exceeds region"
        if height_overflow
        else None
    )

    line_boxes: list[dict[str, Any]] = []
    for index, (line, line_width) in enumerate(
        zip(wrapped.lines, line_widths),
        start=1,
    ):
        line_boxes.append(
            {
                "line_index": index,
                "text": line,
                "x": _rounded(
                    _aligned_x(
                        alignment=style.alignment,
                        region=measure_region,
                        width=line_width,
                    )
                ),
                "y": _rounded(y + (index - 1) * line_height),
                "width": _rounded(line_width),
                "height": _rounded(line_height),
            }
        )

    positive_width = max(required_width, EPSILON)
    block_x = _aligned_x(
        alignment=style.alignment,
        region=measure_region,
        width=positive_width,
    )
    result: dict[str, Any] = {
        "id": block_id,
        "section_id": item.section_id,
        "region_id": region.id,
        "content_kind": item.kind,
        "order_in_section": item.order_in_section,
        "text": item.text,
        "x": _rounded(block_x),
        "y": _rounded(y),
        "width": _rounded(positive_width),
        "height": _rounded(required_height),
        "typography": {
            "font_family": style.font_family,
            "font_role": role_name,
            "font_size": style.font_size,
            "default_size": role.default_size_pt,
            "minimum_size": role.minimum_size_pt,
            "size_source": "design_system_default",
            "font_weight": style.font_weight,
            "line_height": style.line_height,
            "alignment": style.alignment,
            "unit": "pt",
        },
        "lines": list(wrapped.lines),
        "line_boxes": line_boxes,
        "overflow": {
            "overflow": overflow,
            "reason": reason,
            "required_width": _rounded(required_width),
            "required_height": _rounded(required_height),
            "available_width": _rounded(measure_region.width),
            "available_height": _rounded(available_height),
        },
    }
    if item.content_block_id is not None:
        result["content_block_id"] = item.content_block_id
    if item.visual_source_id is not None:
        result["visual_source_id"] = item.visual_source_id
    return result


def _expected_content_map(
    poster_content: Mapping[str, Any],
) -> dict[
    tuple[str, str | None],
    tuple[str, str, str | None, int],
]:
    expected: dict[
        tuple[str, str | None],
        tuple[str, str, str | None, int],
    ] = {}
    for section in cast(
        list[Mapping[str, Any]],
        poster_content["sections"],
    ):
        section_id = cast(str, section["id"])
        expected[(section_id, None)] = (
            "section_title",
            cast(str, section["title"]),
            None,
            0,
        )
        for order, block in enumerate(
            cast(
                list[Mapping[str, Any]],
                section["content_blocks"],
            ),
            start=1,
        ):
            expected[(section_id, cast(str, block["block_id"]))] = (
                cast(str, block["type"]),
                cast(str, block["text"]),
                cast(str | None, block.get("visual_source_id")),
                order,
            )
    return expected


def _feasibility_result(
    *,
    layout: Mapping[str, Any],
    text_blocks: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Run the deterministic pre-render Layout/Typography joint gate."""
    issues: list[dict[str, Any]] = []
    overflow_by_section: dict[str, list[Mapping[str, Any]]] = {}
    block_by_region = {
        cast(str, block["region_id"]): block for block in text_blocks
    }
    for block in text_blocks:
        typography = cast(Mapping[str, Any], block["typography"])
        section_id = cast(str, block["section_id"])
        source_id = cast(str | None, block.get("visual_source_id"))
        if float(typography["font_size"]) + EPSILON < float(
            typography["minimum_size"]
        ):
            issue = {
                "code": "FONT_BELOW_DESIGN_MINIMUM",
                "severity": "error",
                "path": f"$.text_blocks.{block['id']}.typography.font_size",
                "message": (
                    f"{typography['font_role']} is "
                    f"{typography['font_size']}pt; minimum is "
                    f"{typography['minimum_size']}pt"
                ),
                "section_id": section_id,
                "component_id": cast(str, block["id"]),
            }
            if source_id is not None:
                issue["source_id"] = source_id
            issues.append(issue)
        if cast(Mapping[str, Any], block["overflow"])["overflow"]:
            overflow_by_section.setdefault(section_id, []).append(block)
            issue = {
                "code": "TEXT_REGION_MINIMUM_FONT_OVERFLOW",
                "severity": "error",
                "path": f"$.text_blocks.{block['id']}.overflow",
                "message": (
                    f"immutable {block['content_kind']} text requires "
                    f"{block['overflow']['required_width']}×"
                    f"{block['overflow']['required_height']}, but only "
                    f"{block['overflow']['available_width']}×"
                    f"{block['overflow']['available_height']} is available "
                    "at the design-system font size"
                ),
                "section_id": section_id,
                "component_id": cast(str, block["id"]),
            }
            if source_id is not None:
                issue["source_id"] = source_id
            issues.append(issue)

    for section in cast(
        list[Mapping[str, Any]],
        layout["sections"],
    ):
        section_id = cast(str, section["id"])
        section_overflow = overflow_by_section.get(section_id, [])
        if section_overflow:
            issues.append(
                {
                    "code": "SECTION_COMPONENTS_INFEASIBLE",
                    "severity": "error",
                    "path": f"$.sections.{section_id}",
                    "message": (
                        "section component stack exceeds its composition "
                        f"region; overflowing components: "
                        + ", ".join(
                            cast(str, block["id"])
                            for block in section_overflow
                        )
                    ),
                    "section_id": section_id,
                    "component_id": section_id,
                }
            )
        occupancy = float(section["estimated_occupancy_ratio"])
        if occupancy < 0.30 - EPSILON:
            issues.append(
                {
                    "code": "LOW_CONTENT_OCCUPANCY",
                    "severity": "warning",
                    "path": (
                        f"$.sections.{section_id}."
                        "estimated_occupancy_ratio"
                    ),
                    "message": (
                        f"estimated occupancy {occupancy:.3f} is below 0.300"
                    ),
                    "section_id": section_id,
                    "component_id": section_id,
                }
            )

    for visual in cast(
        list[Mapping[str, Any]],
        layout["visual_elements"],
    ):
        caption_region_id = cast(str, visual["caption_text_region_id"])
        caption_block = block_by_region.get(caption_region_id)
        if caption_block is None or cast(
            Mapping[str, Any],
            caption_block["overflow"],
        )["overflow"]:
            issues.append(
                {
                    "code": "VISUAL_CAPTION_INFEASIBLE",
                    "severity": "error",
                    "path": f"$.visual_elements.{visual['source_id']}",
                    "message": (
                        "visual and immutable caption cannot both fit their "
                        f"composition allocation; caption region "
                        f"{caption_region_id!r}"
                    ),
                    "section_id": cast(str, visual["section_id"]),
                    "component_id": caption_region_id,
                    "source_id": cast(str, visual["source_id"]),
                }
            )

    def check_status(*codes: str) -> str:
        matching = [
            issue for issue in issues if issue["code"] in set(codes)
        ]
        if any(issue["severity"] == "error" for issue in matching):
            return "failed"
        if matching:
            return "warning"
        return "passed"

    errors = [issue for issue in issues if issue["severity"] == "error"]
    return {
        "status": "failed" if errors else "passed",
        "checks": {
            "minimum_font_sizes": check_status(
                "FONT_BELOW_DESIGN_MINIMUM",
            ),
            "text_region_capacity": check_status(
                "TEXT_REGION_MINIMUM_FONT_OVERFLOW",
            ),
            "visual_caption_capacity": check_status(
                "VISUAL_CAPTION_INFEASIBLE",
            ),
            "section_component_capacity": check_status(
                "SECTION_COMPONENTS_INFEASIBLE",
            ),
            "content_occupancy": check_status(
                "LOW_CONTENT_OCCUPANCY",
            ),
        },
        "error_count": len(errors),
        "warning_count": len(issues) - len(errors),
        "issues": issues,
    }


def validate_overflow_status(
    text_layout: Mapping[str, Any],
    *,
    layout: Mapping[str, Any],
) -> tuple[TypographyIssue, ...]:
    """Check block overflow flags against their fixed layout regions."""
    issues: list[TypographyIssue] = []
    regions = {
        cast(str, region["id"]): _region_box(region)
        for region in cast(
            list[Mapping[str, Any]],
            layout["text_regions"],
        )
    }
    blocks = cast(
        list[Mapping[str, Any]],
        text_layout["text_blocks"],
    )
    max_text_measure_width = float(
        cast(Mapping[str, Any], text_layout["measurement"])[
            "max_text_measure_width"
        ]
    )
    layout_constraints = cast(
        Mapping[str, Any],
        layout["typography_constraints"],
    )
    measurement = cast(Mapping[str, Any], text_layout["measurement"])
    if measurement["design_system_id"] != DESIGN_SYSTEM_ID or (
        measurement["design_system_version"] != DESIGN_SYSTEM_VERSION
    ):
        issues.append(
            TypographyIssue(
                code="DESIGN_SYSTEM_MISMATCH",
                path="$.measurement",
                message="text layout does not use the active design system",
            )
        )
    if measurement["font_roles"] != design_system_snapshot()["font_roles"]:
        issues.append(
            TypographyIssue(
                code="DESIGN_SYSTEM_MISMATCH",
                path="$.measurement.font_roles",
                message="font role snapshot differs from the design system",
            )
        )
    if (
        abs(
            max_text_measure_width
            - float(layout_constraints["max_text_measure_width"])
        )
        > EPSILON
    ):
        issues.append(
            TypographyIssue(
                code="TEXT_MEASURE_CONSTRAINT_MISMATCH",
                path="$.measurement.max_text_measure_width",
                message="measure limit differs from layout.json",
            )
        )
    overflow_ids: list[str] = []
    blocks_by_region: dict[str, list[Mapping[str, Any]]] = {}
    for index, block in enumerate(blocks):
        block_id = cast(str, block["id"])
        region_id = cast(str, block["region_id"])
        region = regions.get(region_id)
        if region is None:
            issues.append(
                TypographyIssue(
                    code="UNKNOWN_TEXT_REGION",
                    path=f"$.text_blocks[{index}].region_id",
                    message=f"unknown layout text region {region_id!r}",
                )
            )
            continue
        overflow = cast(Mapping[str, Any], block["overflow"])
        required_width = float(overflow["required_width"])
        required_height = float(overflow["required_height"])
        available_width = float(overflow["available_width"])
        available_height = float(overflow["available_height"])
        expected_available_height = max(
            0.0,
            region.bottom - float(block["y"]),
        )
        expected_available_width = min(
            region.width,
            max_text_measure_width,
        )
        if (
            abs(available_width - expected_available_width) > EPSILON
            or abs(available_height - expected_available_height) > EPSILON
        ):
            issues.append(
                TypographyIssue(
                    code="AVAILABLE_SPACE_MISMATCH",
                    path=f"$.text_blocks[{index}].overflow",
                    message="available space differs from the layout region",
                )
            )
        if abs(required_height - float(block["height"])) > EPSILON:
            issues.append(
                TypographyIssue(
                    code="REQUIRED_SPACE_MISMATCH",
                    path=f"$.text_blocks[{index}].overflow.required_height",
                    message="required height differs from text block height",
                )
            )
        if (
            abs(
                max(required_width, EPSILON)
                - float(block["width"])
            )
            > EPSILON
        ):
            issues.append(
                TypographyIssue(
                    code="REQUIRED_SPACE_MISMATCH",
                    path=f"$.text_blocks[{index}].overflow.required_width",
                    message="required width differs from text block width",
                )
            )
        width_overflow = required_width > available_width + EPSILON
        height_overflow = required_height > available_height + EPSILON
        expected_overflow = width_overflow or height_overflow
        expected_reason = (
            "text width exceeds region"
            if width_overflow
            else "text height exceeds region"
            if height_overflow
            else None
        )
        if bool(overflow["overflow"]) != expected_overflow:
            issues.append(
                TypographyIssue(
                    code="OVERFLOW_STATUS_MISMATCH",
                    path=f"$.text_blocks[{index}].overflow",
                    message=(
                        f"overflow should be {expected_overflow} for "
                        f"{block_id!r}"
                    ),
                )
            )
        if overflow["reason"] != expected_reason:
            issues.append(
                TypographyIssue(
                    code="OVERFLOW_REASON_MISMATCH",
                    path=f"$.text_blocks[{index}].overflow.reason",
                    message=f"overflow reason should be {expected_reason!r}",
                )
            )
        if expected_overflow:
            overflow_ids.append(block_id)
        else:
            block_right = float(block["x"]) + float(block["width"])
            block_bottom = float(block["y"]) + float(block["height"])
            if (
                float(block["x"]) + EPSILON < region.x
                or float(block["y"]) + EPSILON < region.y
                or block_right > region.x + region.width + EPSILON
                or block_bottom > region.bottom + EPSILON
            ):
                issues.append(
                    TypographyIssue(
                        code="TEXT_BLOCK_OUT_OF_REGION",
                        path=f"$.text_blocks[{index}]",
                        message=(
                            f"non-overflow block {block_id!r} exceeds "
                            f"region {region_id!r}"
                        ),
                    )
                )
        blocks_by_region.setdefault(region_id, []).append(block)

    for region_id, region_blocks in blocks_by_region.items():
        ordered = sorted(region_blocks, key=lambda value: float(value["y"]))
        for upper, lower in zip(ordered, ordered[1:]):
            if (
                float(upper["y"]) + float(upper["height"])
                > float(lower["y"]) + EPSILON
            ):
                issues.append(
                    TypographyIssue(
                        code="TEXT_BLOCK_OVERLAP",
                        path=f"$.text_blocks[region_id={region_id!r}]",
                        message=(
                            f"{upper['id']!r} overlaps {lower['id']!r}"
                        ),
                    )
                )

    summary = cast(
        Mapping[str, Any],
        cast(Mapping[str, Any], text_layout["quality"])["overflow"],
    )
    if bool(summary["any_overflow"]) != bool(overflow_ids):
        issues.append(
            TypographyIssue(
                code="OVERFLOW_SUMMARY_MISMATCH",
                path="$.quality.overflow.any_overflow",
                message="root overflow status does not match text blocks",
            )
        )
    if int(summary["overflow_block_count"]) != len(overflow_ids):
        issues.append(
            TypographyIssue(
                code="OVERFLOW_SUMMARY_MISMATCH",
                path="$.quality.overflow.overflow_block_count",
                message="root overflow count does not match text blocks",
            )
        )
    if cast(list[str], summary["overflow_block_ids"]) != overflow_ids:
        issues.append(
            TypographyIssue(
                code="OVERFLOW_SUMMARY_MISMATCH",
                path="$.quality.overflow.overflow_block_ids",
                message="root overflow block IDs do not match text blocks",
            )
        )
    quality = cast(Mapping[str, Any], text_layout["quality"])
    expected_feasibility = _feasibility_result(
        layout=layout,
        text_blocks=blocks,
    )
    expected_status = (
        "failed"
        if expected_feasibility["status"] == "failed"
        else "complete"
    )
    if quality["status"] != expected_status:
        issues.append(
            TypographyIssue(
                code="OVERFLOW_STATUS_MISMATCH",
                path="$.quality.status",
                message=f"quality status must be {expected_status!r}",
            )
        )
    if quality["feasibility"] != expected_feasibility:
        issues.append(
            TypographyIssue(
                code="FEASIBILITY_STATUS_MISMATCH",
                path="$.quality.feasibility",
                message="joint feasibility result is not reproducible",
            )
        )
    expected_errors = [
        issue
        for issue in cast(
            list[Mapping[str, Any]],
            expected_feasibility["issues"],
        )
        if issue["severity"] == "error"
    ]
    expected_warnings = [
        issue
        for issue in cast(
            list[Mapping[str, Any]],
            expected_feasibility["issues"],
        )
        if issue["severity"] == "warning"
    ]
    if quality["errors"] != expected_errors:
        issues.append(
            TypographyIssue(
                code="FEASIBILITY_ERROR_MISMATCH",
                path="$.quality.errors",
                message="quality errors differ from the joint gate",
            )
        )
    if quality["warnings"] != expected_warnings:
        issues.append(
            TypographyIssue(
                code="FEASIBILITY_WARNING_MISMATCH",
                path="$.quality.warnings",
                message="quality warnings differ from the joint gate",
            )
        )
    return tuple(issues)


def _text_integrity_issues(
    text_layout: Mapping[str, Any],
    *,
    layout: Mapping[str, Any],
    poster_content: Mapping[str, Any],
    measurer: UnicodeTextMeasurer,
) -> list[TypographyIssue]:
    issues: list[TypographyIssue] = []
    expected = _expected_content_map(poster_content)
    actual: dict[
        tuple[str, str | None],
        list[Mapping[str, Any]],
    ] = {}
    blocks = cast(
        list[Mapping[str, Any]],
        text_layout["text_blocks"],
    )
    block_ids = [cast(str, block["id"]) for block in blocks]
    for duplicate in _duplicates(block_ids):
        issues.append(
            TypographyIssue(
                code="DUPLICATE_TEXT_BLOCK_ID",
                path="$.text_blocks",
                message=f"text block ID {duplicate!r} is not unique",
            )
        )

    geometry_unit = cast(
        str,
        cast(Mapping[str, Any], text_layout["coordinate_system"])[
            "geometry_unit"
        ],
    )
    max_text_measure_width = float(
        cast(Mapping[str, Any], text_layout["measurement"])[
            "max_text_measure_width"
        ]
    )
    regions = {
        cast(str, region["id"]): _region_box(region)
        for region in cast(
            list[Mapping[str, Any]],
            layout["text_regions"],
        )
    }
    body_region_by_section = {
        region.section_id: region.id
        for region in regions.values()
        if region.purpose == "section_body"
    }
    caption_region_by_visual = {
        cast(str, region.visual_source_id): region.id
        for region in regions.values()
        if region.purpose == "caption"
        and region.visual_source_id is not None
    }
    for index, block in enumerate(blocks):
        key = (
            cast(str, block["section_id"]),
            cast(str | None, block.get("content_block_id")),
        )
        actual.setdefault(key, []).append(block)
        lines = cast(list[str], block["lines"])
        line_boxes = cast(
            list[Mapping[str, Any]],
            block["line_boxes"],
        )
        if len(lines) != len(line_boxes):
            issues.append(
                TypographyIssue(
                    code="LINE_COUNT_MISMATCH",
                    path=f"$.text_blocks[{index}]",
                    message="lines and line_boxes counts differ",
                )
            )
        if lines != [line_box["text"] for line_box in line_boxes]:
            issues.append(
                TypographyIssue(
                    code="LINE_TEXT_MISMATCH",
                    path=f"$.text_blocks[{index}]",
                    message="lines and line_boxes text values differ",
                )
            )
        if [line_box["line_index"] for line_box in line_boxes] != list(
            range(1, len(line_boxes) + 1)
        ):
            issues.append(
                TypographyIssue(
                    code="LINE_INDEX_SEQUENCE",
                    path=f"$.text_blocks[{index}].line_boxes",
                    message="line indexes must be contiguous starting at 1",
                )
            )
        typography = cast(Mapping[str, Any], block["typography"])
        region = regions.get(cast(str, block["region_id"]))
        if region is None:
            issues.append(
                TypographyIssue(
                    code="UNKNOWN_TEXT_REGION",
                    path=f"$.text_blocks[{index}].region_id",
                    message="text block references an unknown layout region",
                )
            )
            continue
        expected_style = select_typography_style(
            cast(str, block["content_kind"]),
            language=cast(str, poster_content["language"]),
            available_width=region.width,
            geometry_unit=geometry_unit,
        )
        role_name = font_role_for_content(cast(str, block["content_kind"]))
        role = font_role(role_name)
        expected_typography = {
            "font_family": expected_style.font_family,
            "font_role": role_name,
            "font_size": expected_style.font_size,
            "default_size": role.default_size_pt,
            "minimum_size": role.minimum_size_pt,
            "size_source": "design_system_default",
            "font_weight": expected_style.font_weight,
            "line_height": expected_style.line_height,
            "alignment": expected_style.alignment,
            "unit": "pt",
        }
        if dict(typography) != expected_typography:
            issues.append(
                TypographyIssue(
                    code="TYPOGRAPHY_POLICY_MISMATCH",
                    path=f"$.text_blocks[{index}].typography",
                    message="typography differs from the deterministic policy",
                )
            )
        available_width_points = unit_to_points(
            float(
                cast(Mapping[str, Any], block["overflow"])[
                    "available_width"
                ]
            ),
            geometry_unit,
        )
        expected_wrap = wrap_text(
            cast(str, block["text"]),
            max_width=available_width_points,
            font_size=float(typography["font_size"]),
            font_weight=int(typography["font_weight"]),
            measurer=measurer,
        )
        if list(expected_wrap.lines) != lines:
            issues.append(
                TypographyIssue(
                    code="WRAPPING_MISMATCH",
                    path=f"$.text_blocks[{index}].lines",
                    message="line wrapping is not reproducible from source text",
                )
            )
        expected_line_height = points_to_unit(
            float(typography["line_height"]),
            geometry_unit,
        )
        expected_line_widths = [
            points_to_unit(
                measurer.measure(
                    line,
                    font_size=float(typography["font_size"]),
                    font_weight=int(typography["font_weight"]),
                ),
                geometry_unit,
            )
            for line in lines
        ]
        expected_required_width = max(expected_line_widths, default=0.0)
        expected_block_width = max(expected_required_width, EPSILON)
        expected_block_height = expected_line_height * len(lines)
        expected_block_x = _aligned_x(
            alignment=cast(str, typography["alignment"]),
            region=_measurement_region(
                region,
                max_text_measure_width=max_text_measure_width,
            ),
            width=expected_block_width,
        )
        if (
            abs(float(block["x"]) - expected_block_x) > EPSILON
            or abs(float(block["width"]) - expected_block_width) > EPSILON
            or abs(float(block["height"]) - expected_block_height) > EPSILON
        ):
            issues.append(
                TypographyIssue(
                    code="TEXT_GEOMETRY_MISMATCH",
                    path=f"$.text_blocks[{index}]",
                    message="text block geometry differs from measured text",
                )
            )
        overflow = cast(Mapping[str, Any], block["overflow"])
        if (
            abs(
                float(overflow["required_width"])
                - expected_required_width
            )
            > EPSILON
            or abs(
                float(overflow["required_height"])
                - expected_block_height
            )
            > EPSILON
        ):
            issues.append(
                TypographyIssue(
                    code="REQUIRED_SPACE_MISMATCH",
                    path=f"$.text_blocks[{index}].overflow",
                    message="required space differs from measured text",
                )
            )
        for line_index, (line, line_box) in enumerate(
            zip(lines, line_boxes),
        ):
            expected_width = expected_line_widths[line_index]
            expected_x = _aligned_x(
                alignment=cast(str, typography["alignment"]),
                region=_measurement_region(
                    region,
                    max_text_measure_width=max_text_measure_width,
                ),
                width=expected_width,
            )
            expected_y = float(block["y"]) + (
                line_index * expected_line_height
            )
            if (
                abs(float(line_box["x"]) - expected_x) > EPSILON
                or abs(float(line_box["width"]) - expected_width) > EPSILON
                or abs(float(line_box["height"]) - expected_line_height)
                > EPSILON
                or abs(float(line_box["y"]) - expected_y) > EPSILON
            ):
                issues.append(
                    TypographyIssue(
                        code="LINE_GEOMETRY_MISMATCH",
                        path=(
                            f"$.text_blocks[{index}]."
                            f"line_boxes[{line_index}]"
                        ),
                        message="line geometry differs from measured text",
                    )
                )

    if set(actual) != set(expected):
        issues.append(
            TypographyIssue(
                code="CONTENT_COVERAGE",
                path="$.text_blocks",
                message=(
                    "text blocks must cover every section title and content "
                    "block exactly once"
                ),
            )
        )
    for key in set(actual) & set(expected):
        candidates = actual[key]
        if len(candidates) != 1:
            issues.append(
                TypographyIssue(
                    code="CONTENT_COVERAGE",
                    path="$.text_blocks",
                    message=f"content reference {key!r} appears multiple times",
                )
            )
            continue
        block = candidates[0]
        (
            expected_kind,
            expected_text,
            expected_visual,
            expected_order,
        ) = expected[key]
        if block["content_kind"] != expected_kind:
            issues.append(
                TypographyIssue(
                    code="CONTENT_KIND_MISMATCH",
                    path=f"$.text_blocks.{block['id']}.content_kind",
                    message=f"expected {expected_kind!r}",
                )
            )
        if block["text"] != expected_text:
            issues.append(
                TypographyIssue(
                    code="TEXT_MODIFIED",
                    path=f"$.text_blocks.{block['id']}.text",
                    message="text differs from poster_content.json",
                )
            )
        if block.get("visual_source_id") != expected_visual:
            issues.append(
                TypographyIssue(
                    code="VISUAL_SOURCE_MISMATCH",
                    path=f"$.text_blocks.{block['id']}",
                    message="caption visual_source_id differs from content",
                )
            )
        if block["order_in_section"] != expected_order:
            issues.append(
                TypographyIssue(
                    code="CONTENT_ORDER_MISMATCH",
                    path=f"$.text_blocks.{block['id']}.order_in_section",
                    message=f"expected source order {expected_order}",
                )
            )
        expected_region_id = (
            caption_region_by_visual[cast(str, expected_visual)]
            if expected_kind in CAPTION_CONTENT_KINDS
            else body_region_by_section[key[0]]
        )
        if block["region_id"] != expected_region_id:
            issues.append(
                TypographyIssue(
                    code="TEXT_REGION_MISMATCH",
                    path=f"$.text_blocks.{block['id']}.region_id",
                    message=f"expected region {expected_region_id!r}",
                )
            )

    quality = cast(Mapping[str, Any], text_layout["quality"])
    coverage = cast(Mapping[str, Any], quality["coverage"])
    section_count = len(
        cast(list[Mapping[str, Any]], poster_content["sections"])
    )
    content_count = len(expected) - section_count
    expected_coverage = {
        "section_title_count": section_count,
        "content_block_count": content_count,
        "laid_out_section_title_count": sum(
            block["content_kind"] == "section_title" for block in blocks
        ),
        "laid_out_content_block_count": sum(
            block["content_kind"] != "section_title" for block in blocks
        ),
    }
    for field, value in expected_coverage.items():
        if coverage[field] != value:
            issues.append(
                TypographyIssue(
                    code="COVERAGE_COUNT_MISMATCH",
                    path=f"$.quality.coverage.{field}",
                    message=f"expected {value}, got {coverage[field]}",
                )
            )
    issues.extend(
        validate_overflow_status(text_layout, layout=layout)
    )
    return issues


def validate_text_layout_document(
    text_layout: Any,
    *,
    layout: Mapping[str, Any] | None = None,
    poster_content: Mapping[str, Any] | None = None,
    schema_path: str | Path = DEFAULT_TEXT_LAYOUT_SCHEMA_PATH,
    measurer: UnicodeTextMeasurer | None = None,
) -> tuple[TypographyIssue, ...]:
    """Validate schema, text integrity, wrapping, geometry, and overflow."""
    schema_errors = validation_errors(text_layout, _load_schema(schema_path))
    issues = [
        TypographyIssue(
            code="TEXT_LAYOUT_SCHEMA",
            path=cast(str, error["path"]),
            message=cast(str, error["message"]),
        )
        for error in schema_errors
    ]
    if issues or not isinstance(text_layout, Mapping):
        return tuple(issues)
    if layout is not None and poster_content is not None:
        issues.extend(
            _text_integrity_issues(
                cast(Mapping[str, Any], text_layout),
                layout=layout,
                poster_content=poster_content,
                measurer=measurer or UnicodeTextMeasurer(),
            )
        )
    return tuple(issues)


def compute_text_layout(
    layout: Mapping[str, Any],
    poster_content: Mapping[str, Any],
    *,
    layout_path: str | Path | None = None,
    layout_sha256: str | None = None,
    poster_content_path: str | Path | None = None,
    poster_content_sha256: str | None = None,
    generated_at: str | None = None,
    skill_version: str = "1.0.0",
    schema_path: str | Path = DEFAULT_TEXT_LAYOUT_SCHEMA_PATH,
    measurer: UnicodeTextMeasurer | None = None,
) -> dict[str, Any]:
    """Calculate text geometry while preserving both inputs."""
    input_issues = validate_typography_inputs(layout, poster_content)
    if input_issues:
        raise TypographyInputError(input_issues)

    resolved_measurer = measurer or UnicodeTextMeasurer()
    geometry_unit = cast(
        str,
        cast(Mapping[str, Any], layout["coordinate_system"])["unit"],
    )
    language = cast(str, poster_content["language"])
    max_text_measure_width = float(
        cast(Mapping[str, Any], layout["typography_constraints"])[
            "max_text_measure_width"
        ]
    )
    ordered_sections = sorted(
        cast(list[Mapping[str, Any]], layout["sections"]),
        key=lambda section: cast(int, section["reading_order_index"]),
    )
    section_order = [
        cast(str, section["id"]) for section in ordered_sections
    ]
    items = _content_items(
        poster_content,
        section_order=section_order,
    )

    regions = [
        _region_box(region)
        for region in cast(
            list[Mapping[str, Any]],
            layout["text_regions"],
        )
    ]
    body_region_by_section = {
        region.section_id: region
        for region in regions
        if region.purpose == "section_body"
    }
    caption_region_by_visual = {
        cast(str, region.visual_source_id): region
        for region in regions
        if region.purpose == "caption"
        and region.visual_source_id is not None
    }
    body_cursors = {
        section_id: region.y
        for section_id, region in body_region_by_section.items()
    }

    text_blocks: list[dict[str, Any]] = []
    for index, item in enumerate(items, start=1):
        if item.kind in CAPTION_CONTENT_KINDS:
            region = caption_region_by_visual[cast(str, item.visual_source_id)]
            y = region.y
        else:
            region = body_region_by_section[item.section_id]
            y = body_cursors[item.section_id]
        text_block_id = f"text-block-{index:04d}"
        block = _layout_text_block(
            item,
            block_id=text_block_id,
            region=region,
            y=y,
            language=language,
            geometry_unit=geometry_unit,
            max_text_measure_width=max_text_measure_width,
            measurer=resolved_measurer,
        )
        text_blocks.append(block)
        if item.kind not in CAPTION_CONTENT_KINDS:
            gap = points_to_unit(
                select_typography_style(
                    item.kind,
                    language=language,
                    available_width=region.width,
                    geometry_unit=geometry_unit,
                ).block_gap,
                geometry_unit,
            )
            body_cursors[item.section_id] = (
                y + float(block["height"]) + gap
            )
    overflow_ids = [
        cast(str, block["id"])
        for block in text_blocks
        if cast(Mapping[str, Any], block["overflow"])["overflow"]
    ]
    source_layout_path = (
        Path(layout_path).expanduser().resolve()
        if layout_path is not None
        else Path("layout.json")
    )
    source_content_path = (
        Path(poster_content_path).expanduser().resolve()
        if poster_content_path is not None
        else Path("poster_content.json")
    )
    content_sections = cast(
        list[Mapping[str, Any]],
        poster_content["sections"],
    )
    content_block_count = sum(
        len(cast(list[Any], section["content_blocks"]))
        for section in content_sections
    )
    feasibility = _feasibility_result(
        layout=layout,
        text_blocks=text_blocks,
    )
    feasibility_issues = cast(
        list[Mapping[str, Any]],
        feasibility["issues"],
    )
    feasibility_errors = [
        dict(issue)
        for issue in feasibility_issues
        if issue["severity"] == "error"
    ]
    feasibility_warnings = [
        dict(issue)
        for issue in feasibility_issues
        if issue["severity"] == "warning"
    ]
    result: dict[str, Any] = {
        "artifact_type": "paper2poster.text_layout",
        "schema_version": TEXT_LAYOUT_SCHEMA_VERSION,
        "document_id": layout["document_id"],
        "source": {
            "layout_path": _source_label(source_layout_path),
            "layout_sha256": layout_sha256 or _canonical_sha256(layout),
            "layout_schema_version": layout["schema_version"],
            "poster_content_path": _source_label(source_content_path),
            "poster_content_sha256": (
                poster_content_sha256
                or _canonical_sha256(poster_content)
            ),
            "poster_content_schema_version": poster_content[
                "schema_version"
            ],
        },
        "provenance": {
            "method": "deterministic_typography",
            "module": "poster_typography_engine",
            "skill": "paper2poster",
            "skill_version": skill_version,
            "generated_at": generated_at or _utc_now(),
        },
        "language": language,
        "coordinate_system": {
            "origin": "top_left",
            "geometry_unit": geometry_unit,
            "font_unit": "pt",
        },
        "measurement": {
            "engine": resolved_measurer.name,
            "engine_version": resolved_measurer.version,
            "mode": resolved_measurer.mode,
            "font_dependency": "none",
            "design_system_id": DESIGN_SYSTEM_ID,
            "design_system_version": DESIGN_SYSTEM_VERSION,
            "max_text_measure_width": max_text_measure_width,
            "max_text_measure_width_unit": geometry_unit,
            "font_roles": design_system_snapshot()["font_roles"],
        },
        "text_blocks": text_blocks,
        "quality": {
            "status": (
                "failed"
                if feasibility["status"] == "failed"
                else "complete"
            ),
            "input_validation": {
                "layout_valid": True,
                "poster_content_valid": True,
                "document_id_match": True,
                "content_coverage_complete": True,
            },
            "coverage": {
                "section_title_count": len(content_sections),
                "content_block_count": content_block_count,
                "laid_out_section_title_count": len(content_sections),
                "laid_out_content_block_count": content_block_count,
            },
            "overflow": {
                "any_overflow": bool(overflow_ids),
                "overflow_block_count": len(overflow_ids),
                "overflow_block_ids": overflow_ids,
            },
            "feasibility": feasibility,
            "errors": feasibility_errors,
            "warnings": feasibility_warnings,
        },
    }
    result_issues = validate_text_layout_document(
        result,
        layout=layout,
        poster_content=poster_content,
        schema_path=schema_path,
        measurer=resolved_measurer,
    )
    if result_issues:
        raise TextLayoutValidationError(result_issues)
    return result


def build_text_layout(
    layout_path: str | Path,
    poster_content_path: str | Path,
    *,
    output_path: str | Path | None = None,
    validation_report_path: str | Path | None = None,
    schema_path: str | Path = DEFAULT_TEXT_LAYOUT_SCHEMA_PATH,
    skill_version: str = "1.0.0",
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Load inputs, calculate text_layout.json, and write both outputs."""
    resolved_layout_path = Path(layout_path).expanduser().resolve()
    resolved_content_path = Path(poster_content_path).expanduser().resolve()
    layout = load_json_object(resolved_layout_path)
    poster_content = load_json_object(resolved_content_path)
    text_layout = compute_text_layout(
        layout,
        poster_content,
        layout_path=resolved_layout_path,
        layout_sha256=file_sha256(resolved_layout_path),
        poster_content_path=resolved_content_path,
        poster_content_sha256=file_sha256(resolved_content_path),
        schema_path=schema_path,
        skill_version=skill_version,
    )
    resolved_output_path = (
        Path(output_path).expanduser().resolve()
        if output_path is not None
        else resolved_layout_path.with_name("text_layout.json")
    )
    quality = cast(Mapping[str, Any], text_layout["quality"])
    feasible = quality["status"] == "complete"
    report: dict[str, Any] = {
        "valid": feasible,
        "schema_version": TEXT_LAYOUT_SCHEMA_VERSION,
        "text_layout_path": resolved_output_path.name,
        "errors": quality["errors"],
        "warnings": quality["warnings"],
        "checks": {
            "source_text_preserved": True,
            "content_coverage_complete": True,
            "wrapping_reproducible": True,
            "layout_typography_feasible": feasible,
            **cast(
                Mapping[str, Any],
                cast(Mapping[str, Any], quality["feasibility"])[
                    "checks"
                ],
            ),
        },
    }
    write_json_atomic(resolved_output_path, text_layout)
    resolved_report_path = (
        Path(validation_report_path).expanduser().resolve()
        if validation_report_path is not None
        else resolved_output_path.with_name(
            "text_layout_validation_report.json"
        )
    )
    write_json_atomic(resolved_report_path, report)
    return text_layout, report


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Calculate deterministic text geometry from layout.json and "
            "poster_content.json without changing text or rendering SVG."
        )
    )
    parser.add_argument("layout", type=Path)
    parser.add_argument("poster_content", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--validation-report", type=Path)
    parser.add_argument(
        "--schema",
        type=Path,
        default=DEFAULT_TEXT_LAYOUT_SCHEMA_PATH,
    )
    parser.add_argument("--skill-version", default="1.0.0")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_argument_parser().parse_args(argv)
    try:
        text_layout, report = build_text_layout(
            args.layout,
            args.poster_content,
            output_path=args.output,
            validation_report_path=args.validation_report,
            schema_path=args.schema,
            skill_version=args.skill_version,
        )
    except TypographyError as exc:
        raise SystemExit(str(exc)) from exc
    overflow = cast(
        Mapping[str, Any],
        cast(Mapping[str, Any], text_layout["quality"])["overflow"],
    )
    print(
        json.dumps(
            {
                "valid": report["valid"],
                "text_blocks": len(text_layout["text_blocks"]),
                "overflow": overflow["any_overflow"],
                "overflow_block_count": overflow[
                    "overflow_block_count"
                ],
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
