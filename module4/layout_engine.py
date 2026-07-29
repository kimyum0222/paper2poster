"""Aspect-aware, composition-aware geometry for Paper2Poster Module 4.

The engine consumes four immutable inputs:

* poster_spec.json: abstract layout intent and selected visual IDs;
* poster_content.json: exact text used only for deterministic size estimates;
* poster_assets.json: immutable native visual metadata;
* template.json: developer-authored macro topology and constraints.

It emits geometry only. It never rewrites text, changes visual selection,
renders SVG, or calls a model.
"""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import math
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
    spec_schema,
    validation_errors,
    write_json_atomic,
)
from module3.validate_poster_assets import poster_assets_schema  # noqa: E402
from module4.design_system import (  # noqa: E402
    DESIGN_SYSTEM_ID,
    DESIGN_SYSTEM_VERSION,
    design_system_snapshot,
    font_role,
    typography_style,
)
from module4.template_loader import (  # noqa: E402
    DEFAULT_TEMPLATES_DIR,
    Region,
    SpanGroup,
    Template,
    load_template,
)
from module4.text_measurement import (  # noqa: E402
    UnicodeTextMeasurer,
    points_to_unit,
    unit_to_points,
    wrap_text,
)


DEFAULT_LAYOUT_SCHEMA_PATH = MODULE4_ROOT / "schemas" / "layout.schema.json"
LAYOUT_SCHEMA_VERSION = "2.1.0"
EPSILON = 1e-6
LOW_OCCUPANCY_THRESHOLD = 0.30

PRIORITY_SLACK = {
    "primary": 1.08,
    "secondary": 1.04,
    "supporting": 1.0,
}
SPACE_WEIGHT_SLACK = {
    1: 1.0,
    2: 1.05,
    3: 1.10,
}
DENSITY_SLACK = {
    "low": 1.14,
    "medium": 1.07,
    "high": 1.01,
}
VISUAL_SHARE = {
    "dominant": 0.70,
    "balanced": 0.52,
    "supporting": 0.38,
    "none": 0.0,
}
SIZE_WEIGHTS = {
    "small": 0.75,
    "medium": 1.0,
    "large": 1.45,
    "hero": 2.35,
}
VISUAL_COMPOSITIONS = frozenset(
    {
        "visual_lead",
        "text_visual_split",
        "comparison_pair",
        "result_grid",
    }
)


@dataclass(frozen=True, slots=True)
class LayoutIssue:
    """One deterministic input, feasibility, or geometry issue."""

    code: str
    path: str
    message: str


class LayoutError(RuntimeError):
    """Base error for deterministic layout operations."""


class LayoutInputError(LayoutError):
    """Raised when the four inputs are invalid or inconsistent."""

    def __init__(self, issues: Iterable[LayoutIssue]) -> None:
        self.issues = tuple(issues)
        super().__init__(_format_issues("Invalid layout input", self.issues))


class LayoutConstraintError(LayoutError):
    """Raised when calculated or supplied geometry violates constraints."""

    def __init__(self, issues: Iterable[LayoutIssue]) -> None:
        self.issues = tuple(issues)
        super().__init__(_format_issues("Invalid layout geometry", self.issues))


class LayoutOverflowError(LayoutConstraintError):
    """Raised when minimum required geometry cannot fit the template."""


class LayoutFeasibilityError(LayoutConstraintError):
    """Raised when composition, visual coverage, or hero rules cannot fit."""


@dataclass(frozen=True, slots=True)
class Box:
    x: float
    y: float
    width: float
    height: float

    @property
    def area(self) -> float:
        return self.width * self.height

    @property
    def right(self) -> float:
        return self.x + self.width

    @property
    def bottom(self) -> float:
        return self.y + self.height

    @property
    def aspect_ratio(self) -> float:
        return self.width / self.height

    def inset(
        self,
        *,
        top: float,
        right: float,
        bottom: float,
        left: float,
        path: str,
    ) -> Box:
        width = self.width - left - right
        height = self.height - top - bottom
        if width <= EPSILON or height <= EPSILON:
            raise LayoutOverflowError(
                [
                    LayoutIssue(
                        code="INSUFFICIENT_SPACE",
                        path=path,
                        message=(
                            "spacing leaves no positive geometry "
                            f"(available {self.width:.3f}×{self.height:.3f}, "
                            f"insets {left:.3f}/{top:.3f}/"
                            f"{right:.3f}/{bottom:.3f})"
                        ),
                    )
                ]
            )
        return Box(
            x=self.x + left,
            y=self.y + top,
            width=width,
            height=height,
        )

    def to_geometry(self) -> dict[str, float]:
        return {
            "x": _rounded(self.x),
            "y": _rounded(self.y),
            "width": _rounded(self.width),
            "height": _rounded(self.height),
        }


@dataclass(frozen=True, slots=True)
class TextEstimate:
    required_height: float
    content_area: float


@dataclass(frozen=True, slots=True)
class SectionAllocation:
    box: Box
    region_ids: tuple[str, ...]
    resolved_span: int


@dataclass(frozen=True, slots=True)
class GeometryModel:
    region_boxes: Mapping[str, Box]
    section_allocations: Mapping[str, SectionAllocation]
    visual_geometry: tuple[dict[str, Any], ...]
    text_geometry: tuple[dict[str, Any], ...]
    section_metrics: Mapping[str, Mapping[str, float]]
    warnings: tuple[dict[str, Any], ...]


def _format_issues(label: str, issues: Sequence[LayoutIssue]) -> str:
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


def _layout_schema(
    path: str | Path = DEFAULT_LAYOUT_SCHEMA_PATH,
) -> dict[str, Any]:
    schema_path = Path(path).expanduser().resolve()
    try:
        value = json.loads(schema_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise LayoutError(
            f"Cannot read layout schema '{schema_path}': {exc}"
        ) from exc
    if not isinstance(value, dict):
        raise LayoutError(f"Layout schema root must be an object: {schema_path}")
    return value


def _split_box(
    box: Box,
    *,
    axis: str,
    weights: Sequence[float],
    gap: float,
    path: str,
) -> tuple[Box, ...]:
    if not weights:
        return ()
    if axis not in {"horizontal", "vertical"}:
        raise LayoutConstraintError(
            [
                LayoutIssue(
                    code="TEMPLATE_RULE",
                    path=path,
                    message=f"unsupported split axis {axis!r}",
                )
            ]
        )
    if any(not math.isfinite(weight) or weight <= 0 for weight in weights):
        raise LayoutConstraintError(
            [
                LayoutIssue(
                    code="TEMPLATE_RULE",
                    path=path,
                    message="track weights must be finite and positive",
                )
            ]
        )
    extent = box.width if axis == "horizontal" else box.height
    available = extent - gap * (len(weights) - 1)
    if available <= EPSILON:
        raise LayoutOverflowError(
            [
                LayoutIssue(
                    code="OVERFLOW",
                    path=path,
                    message=f"gaps consume all available {axis} extent",
                )
            ]
        )
    total_weight = sum(weights)
    extents = [available * weight / total_weight for weight in weights]
    result: list[Box] = []
    cursor = box.x if axis == "horizontal" else box.y
    for index, child_extent in enumerate(extents):
        if axis == "horizontal":
            result.append(Box(cursor, box.y, child_extent, box.height))
        else:
            result.append(Box(box.x, cursor, box.width, child_extent))
        cursor += child_extent
        if index < len(extents) - 1:
            cursor += gap
    return tuple(result)


def _duplicates(values: Iterable[str]) -> tuple[str, ...]:
    counts = Counter(values)
    return tuple(sorted(value for value, count in counts.items() if count > 1))


def _schema_issues(
    value: Any,
    schema: Mapping[str, Any],
    *,
    code: str,
) -> list[LayoutIssue]:
    return [
        LayoutIssue(
            code=code,
            path=cast(str, issue.get("path", "$")),
            message=cast(str, issue.get("message", "schema validation failed")),
        )
        for issue in validation_errors(value, cast(dict[str, Any], schema))
    ]


def _resolved_declared_path(base_path: Path, declared: str) -> Path:
    return (base_path.parent / declared).resolve()


def _lineage_issues(
    *,
    poster_spec: Mapping[str, Any],
    poster_content: Mapping[str, Any],
    poster_assets: Mapping[str, Any],
    poster_spec_path: Path | None,
    poster_content_path: Path | None,
    poster_assets_path: Path | None,
    poster_spec_sha256: str | None,
    poster_content_sha256: str | None,
) -> list[LayoutIssue]:
    issues: list[LayoutIssue] = []
    document_ids = {
        cast(str, artifact["document_id"])
        for artifact in (poster_spec, poster_content, poster_assets)
    }
    if len(document_ids) != 1:
        issues.append(
            LayoutIssue(
                code="DOCUMENT_ID_MISMATCH",
                path="$.document_id",
                message=(
                    "poster_spec, poster_content, and poster_assets must have "
                    "the same document_id"
                ),
            )
        )

    spec_source = cast(Mapping[str, Any], poster_spec["source"])
    asset_source = cast(Mapping[str, Any], poster_assets["source"])
    if (
        spec_source["poster_content_schema_version"]
        != poster_content["schema_version"]
    ):
        issues.append(
            LayoutIssue(
                code="CONTENT_SCHEMA_VERSION_MISMATCH",
                path="$.poster_spec.source.poster_content_schema_version",
                message=f"expected {poster_content['schema_version']!r}",
            )
        )
    if (
        asset_source["poster_spec_schema_version"]
        != poster_spec["schema_version"]
    ):
        issues.append(
            LayoutIssue(
                code="ASSET_SPEC_SCHEMA_VERSION_MISMATCH",
                path="$.poster_assets.source.poster_spec_schema_version",
                message=f"expected {poster_spec['schema_version']!r}",
            )
        )

    if poster_spec_path is not None and poster_content_path is not None:
        declared_content = _resolved_declared_path(
            poster_spec_path,
            cast(str, spec_source["poster_content_path"]),
        )
        if declared_content != poster_content_path:
            issues.append(
                LayoutIssue(
                    code="CONTENT_PATH_MISMATCH",
                    path="$.poster_spec.source.poster_content_path",
                    message=f"resolves to {declared_content}, not {poster_content_path}",
                )
            )
    if (
        poster_content_sha256 is not None
        and spec_source["poster_content_sha256"] != poster_content_sha256
    ):
        issues.append(
            LayoutIssue(
                code="CONTENT_HASH_MISMATCH",
                path="$.poster_spec.source.poster_content_sha256",
                message=f"expected {poster_content_sha256}",
            )
        )

    if poster_assets_path is not None and poster_spec_path is not None:
        declared_spec = _resolved_declared_path(
            poster_assets_path,
            cast(str, asset_source["poster_spec_path"]),
        )
        if declared_spec != poster_spec_path:
            issues.append(
                LayoutIssue(
                    code="ASSET_SPEC_PATH_MISMATCH",
                    path="$.poster_assets.source.poster_spec_path",
                    message=f"resolves to {declared_spec}, not {poster_spec_path}",
                )
            )
    if (
        poster_spec_sha256 is not None
        and asset_source["poster_spec_sha256"] != poster_spec_sha256
    ):
        issues.append(
            LayoutIssue(
                code="ASSET_SPEC_HASH_MISMATCH",
                path="$.poster_assets.source.poster_spec_sha256",
                message=f"expected {poster_spec_sha256}",
            )
        )
    return issues


def validate_layout_inputs(
    poster_spec: Any,
    poster_content: Any,
    poster_assets: Any,
    template: Template,
    *,
    poster_spec_path: str | Path | None = None,
    poster_content_path: str | Path | None = None,
    poster_assets_path: str | Path | None = None,
    poster_spec_sha256: str | None = None,
    poster_content_sha256: str | None = None,
) -> tuple[LayoutIssue, ...]:
    """Validate all four Module 4.2 inputs and their exact linkage."""
    issues = _schema_issues(
        poster_spec,
        spec_schema(),
        code="POSTER_SPEC_SCHEMA",
    )
    issues.extend(
        _schema_issues(
            poster_content,
            content_schema(),
            code="POSTER_CONTENT_SCHEMA",
        )
    )
    issues.extend(
        _schema_issues(
            poster_assets,
            poster_assets_schema(),
            code="POSTER_ASSETS_SCHEMA",
        )
    )
    if issues or not all(
        isinstance(value, Mapping)
        for value in (poster_spec, poster_content, poster_assets)
    ):
        return tuple(issues)

    spec = cast(Mapping[str, Any], poster_spec)
    content = cast(Mapping[str, Any], poster_content)
    assets_registry = cast(Mapping[str, Any], poster_assets)
    resolved_spec_path = (
        Path(poster_spec_path).expanduser().resolve()
        if poster_spec_path is not None
        else None
    )
    resolved_content_path = (
        Path(poster_content_path).expanduser().resolve()
        if poster_content_path is not None
        else None
    )
    resolved_assets_path = (
        Path(poster_assets_path).expanduser().resolve()
        if poster_assets_path is not None
        else None
    )
    issues.extend(
        _lineage_issues(
            poster_spec=spec,
            poster_content=content,
            poster_assets=assets_registry,
            poster_spec_path=resolved_spec_path,
            poster_content_path=resolved_content_path,
            poster_assets_path=resolved_assets_path,
            poster_spec_sha256=poster_spec_sha256,
            poster_content_sha256=poster_content_sha256,
        )
    )

    layout = cast(Mapping[str, Any], spec["layout"])
    rendering_hints = cast(Mapping[str, Any], spec["rendering_hints"])
    sections = cast(list[Mapping[str, Any]], layout["sections"])
    visuals = cast(list[Mapping[str, Any]], spec["visual_elements"])
    layout_type = cast(str, layout["type"])
    if not template.supports(layout_type):
        issues.append(
            LayoutIssue(
                code="TEMPLATE_LAYOUT_MISMATCH",
                path="$.poster_spec.layout.type",
                message=(
                    f"poster_spec requests {layout_type!r}, but template "
                    f"{template.template_id!r} supports "
                    f"{template.compatibility.layout_type!r}"
                ),
            )
        )
    if spec["schema_version"] != template.compatibility.poster_spec_schema_version:
        issues.append(
            LayoutIssue(
                code="SCHEMA_VERSION_MISMATCH",
                path="$.poster_spec.schema_version",
                message=(
                    "template requires poster_spec schema "
                    f"{template.compatibility.poster_spec_schema_version!r}"
                ),
            )
        )
    if rendering_hints["orientation"] != template.canvas.orientation:
        issues.append(
            LayoutIssue(
                code="ORIENTATION_MISMATCH",
                path="$.poster_spec.rendering_hints.orientation",
                message=f"template canvas is {template.canvas.orientation!r}",
            )
        )
    if (
        rendering_hints["density"]
        not in template.component_constraints.text.supported_density
    ):
        issues.append(
            LayoutIssue(
                code="UNSUPPORTED_DENSITY",
                path="$.poster_spec.rendering_hints.density",
                message=(
                    f"template does not support density "
                    f"{rendering_hints['density']!r}"
                ),
            )
        )
    body_floor = font_role("body").minimum_size_pt
    caption_floor = font_role("caption").minimum_size_pt
    if (
        abs(
            template.component_constraints.text.min_body_font_size_pt
            - body_floor
        )
        > EPSILON
    ):
        issues.append(
            LayoutIssue(
                code="DESIGN_SYSTEM_FONT_CONFLICT",
                path="$.template.component_constraints.text."
                "min_body_font_size_pt",
                message=(
                    f"template must declare the design-system body minimum "
                    f"{body_floor:g}pt"
                ),
            )
        )
    if (
        abs(
            template.component_constraints.visual.min_caption_font_size_pt
            - caption_floor
        )
        > EPSILON
    ):
        issues.append(
            LayoutIssue(
                code="DESIGN_SYSTEM_FONT_CONFLICT",
                path="$.template.component_constraints.visual."
                "min_caption_font_size_pt",
                message=(
                    f"template must declare the design-system caption minimum "
                    f"{caption_floor:g}pt"
                ),
            )
        )

    section_ids = [cast(str, section["id"]) for section in sections]
    content_sections = cast(list[Mapping[str, Any]], content["sections"])
    content_ids = [cast(str, section["id"]) for section in content_sections]
    if section_ids != content_ids:
        issues.append(
            LayoutIssue(
                code="CONTENT_SECTION_ORDER_MISMATCH",
                path="$.poster_content.sections",
                message=(
                    "poster_content sections must exactly match poster_spec "
                    "layout sections in source order"
                ),
            )
        )
    for duplicate in _duplicates(section_ids):
        issues.append(
            LayoutIssue(
                code="DUPLICATE_SECTION_ID",
                path="$.poster_spec.layout.sections",
                message=f"section id {duplicate!r} is repeated",
            )
        )
    reading_order = cast(list[str], layout["reading_order"])
    if len(reading_order) != len(set(reading_order)):
        issues.append(
            LayoutIssue(
                code="DUPLICATE_READING_ORDER_ID",
                path="$.poster_spec.layout.reading_order",
                message="reading_order contains duplicates",
            )
        )
    if set(reading_order) != set(section_ids):
        issues.append(
            LayoutIssue(
                code="READING_ORDER_COVERAGE",
                path="$.poster_spec.layout.reading_order",
                message="reading_order must cover every section exactly once",
            )
        )

    visual_by_section: dict[str, list[Mapping[str, Any]]] = {}
    for visual in visuals:
        visual_by_section.setdefault(cast(str, visual["section_id"]), []).append(
            visual
        )
    known_sections = set(section_ids)
    section_to_region: dict[str, Region] = {}
    per_region: dict[str, list[Mapping[str, Any]]] = {}
    per_position_orders: dict[str, list[int]] = {}
    for index, section in enumerate(sections):
        position = cast(str, section["position"])
        try:
            region = template.region_for_layout_position(position)
        except KeyError as exc:
            issues.append(
                LayoutIssue(
                    code="UNMAPPED_LAYOUT_POSITION",
                    path=f"$.poster_spec.layout.sections[{index}].position",
                    message=str(exc),
                )
            )
            continue
        constraints = region.constraints
        if "section" not in region.allowed_components or constraints is None:
            issues.append(
                LayoutIssue(
                    code="TEMPLATE_COMPONENT_RULE",
                    path=f"$.template.regions.{region.id}",
                    message="mapped region does not allow constrained sections",
                )
            )
            continue
        composition = cast(str, section["composition"])
        if composition not in constraints.supported_compositions:
            issues.append(
                LayoutIssue(
                    code="UNSUPPORTED_COMPOSITION",
                    path=f"$.poster_spec.layout.sections[{index}].composition",
                    message=(
                        f"region {region.id!r} does not support "
                        f"{composition!r}"
                    ),
                )
            )
        allow_span = cast(int, section["allow_span"])
        if allow_span not in constraints.allowed_span:
            issues.append(
                LayoutIssue(
                    code="UNSUPPORTED_SPAN",
                    path=f"$.poster_spec.layout.sections[{index}].allow_span",
                    message=f"region {region.id!r} does not support span {allow_span}",
                )
            )
        section_id = cast(str, section["id"])
        section_to_region[section_id] = region
        per_region.setdefault(region.id, []).append(section)
        per_position_orders.setdefault(position, []).append(
            cast(int, section["order_in_position"])
        )

        section_visuals = visual_by_section.get(section_id, [])
        composition_count = len(section_visuals)
        if composition == "text_only" and composition_count:
            issues.append(
                LayoutIssue(
                    code="TEXT_ONLY_HAS_VISUAL",
                    path=f"$.poster_spec.layout.sections[{index}].composition",
                    message="text_only sections cannot contain selected visuals",
                )
            )
        if composition in {"visual_lead", "text_visual_split"} and not section_visuals:
            issues.append(
                LayoutIssue(
                    code="COMPOSITION_REQUIRES_VISUAL",
                    path=f"$.poster_spec.layout.sections[{index}].composition",
                    message=f"{composition} requires at least one visual",
                )
            )
        if composition in {"comparison_pair", "result_grid"} and composition_count < 2:
            issues.append(
                LayoutIssue(
                    code="COMPOSITION_REQUIRES_MULTIPLE_VISUALS",
                    path=f"$.poster_spec.layout.sections[{index}].composition",
                    message=f"{composition} requires at least two visuals",
                )
            )

    for position, orders in per_position_orders.items():
        if sorted(orders) != list(range(1, len(orders) + 1)):
            issues.append(
                LayoutIssue(
                    code="POSITION_ORDER_SEQUENCE",
                    path="$.poster_spec.layout.sections",
                    message=(
                        f"order_in_position for {position!r} must be "
                        "contiguous starting at 1"
                    ),
                )
            )
    for region_id, region_sections in per_region.items():
        constraints = template.region(region_id).constraints
        if constraints is not None and len(region_sections) > constraints.max_sections:
            issues.append(
                LayoutIssue(
                    code="REGION_SECTION_LIMIT",
                    path="$.poster_spec.layout.sections",
                    message=(
                        f"region {region_id!r} allows {constraints.max_sections} "
                        f"sections, got {len(region_sections)}"
                    ),
                )
            )

    content_by_section = {
        cast(str, section["id"]): section for section in content_sections
    }
    for index, section in enumerate(sections):
        section_id = cast(str, section["id"])
        content_section = content_by_section.get(section_id)
        if content_section is None:
            continue
        block_ids = [
            cast(str, block["block_id"])
            for block in cast(
                list[Mapping[str, Any]],
                content_section["content_blocks"],
            )
        ]
        section_visual_ids = [
            cast(str, visual["source_id"])
            for visual in visual_by_section.get(section_id, [])
        ]
        content_order = cast(list[str], section["content_order"])
        if (
            len(content_order) != len(block_ids) + len(section_visual_ids)
            or set(content_order) != set(block_ids) | set(section_visual_ids)
        ):
            issues.append(
                LayoutIssue(
                    code="CONTENT_ORDER_COVERAGE",
                    path=f"$.poster_spec.layout.sections[{index}].content_order",
                    message=(
                        "content_order must contain every immutable content "
                        "block and selected visual in this section exactly once"
                    ),
                )
            )

    visual_source_ids = [cast(str, visual["source_id"]) for visual in visuals]
    for duplicate in _duplicates(visual_source_ids):
        issues.append(
            LayoutIssue(
                code="DUPLICATE_VISUAL_SOURCE_ID",
                path="$.poster_spec.visual_elements",
                message=f"visual source {duplicate!r} is repeated",
            )
        )
    assets = cast(list[Mapping[str, Any]], assets_registry["assets"])
    asset_ids = [cast(str, asset["source_id"]) for asset in assets]
    if asset_ids != visual_source_ids:
        issues.append(
            LayoutIssue(
                code="ASSET_SELECTION_MISMATCH",
                path="$.poster_assets.assets",
                message=(
                    "poster_assets order and IDs must exactly equal the final "
                    "poster_spec visual selection"
                ),
            )
        )
    asset_by_id = {
        cast(str, asset["source_id"]): asset for asset in assets
    }
    content_blocks = {
        cast(str, block["block_id"]): block
        for section in content_sections
        for block in cast(
            list[Mapping[str, Any]],
            section["content_blocks"],
        )
    }
    per_section_visual_orders: dict[str, list[int]] = {}
    for index, visual in enumerate(visuals):
        source_id = cast(str, visual["source_id"])
        section_id = cast(str, visual["section_id"])
        if section_id not in known_sections:
            issues.append(
                LayoutIssue(
                    code="UNKNOWN_VISUAL_SECTION",
                    path=f"$.poster_spec.visual_elements[{index}].section_id",
                    message=f"unknown section {section_id!r}",
                )
            )
            continue
        region = section_to_region.get(section_id)
        asset = asset_by_id.get(source_id)
        if asset is not None:
            expected_type = "figure" if source_id.startswith("fig-") else "table"
            if asset["asset_type"] != expected_type:
                issues.append(
                    LayoutIssue(
                        code="ASSET_TYPE_MISMATCH",
                        path=f"$.poster_assets.assets[{index}].asset_type",
                        message=f"expected {expected_type!r}",
                    )
                )
            calculated_ratio = float(asset["width_px"]) / float(asset["height_px"])
            if abs(calculated_ratio - float(asset["aspect_ratio"])) > 1e-5:
                issues.append(
                    LayoutIssue(
                        code="ASSET_ASPECT_RATIO_MISMATCH",
                        path=f"$.poster_assets.assets[{index}].aspect_ratio",
                        message=(
                            "aspect_ratio is inconsistent with width_px/"
                            "height_px"
                        ),
                    )
                )
        if region is not None:
            element_type = "figure" if source_id.startswith("fig-") else "table"
            missing = {element_type, "caption"} - region.allowed_components
            if missing:
                issues.append(
                    LayoutIssue(
                        code="TEMPLATE_COMPONENT_RULE",
                        path=f"$.poster_spec.visual_elements[{index}]",
                        message=(
                            f"region {region.id!r} does not allow "
                            + ", ".join(sorted(missing))
                        ),
                    )
                )
        caption_id = cast(str, visual["caption_block_id"])
        caption = content_blocks.get(caption_id)
        if (
            caption is None
            or caption["type"] != "figure_caption"
            or caption.get("visual_source_id") != source_id
        ):
            issues.append(
                LayoutIssue(
                    code="CAPTION_LINK_MISMATCH",
                    path=f"$.poster_spec.visual_elements[{index}].caption_block_id",
                    message=(
                        "caption_block_id must reference the immutable matching "
                        "figure_caption block"
                    ),
                )
            )
        requested_caption = cast(str, visual["caption_position"])
        if (
            requested_caption
            not in template.component_constraints.visual.supported_caption_positions
        ):
            issues.append(
                LayoutIssue(
                    code="UNSUPPORTED_CAPTION_POSITION",
                    path=f"$.poster_spec.visual_elements[{index}].caption_position",
                    message=f"template does not support {requested_caption!r}",
                )
            )
        per_section_visual_orders.setdefault(section_id, []).append(
            cast(int, visual["order_in_section"])
        )
    for section_id, orders in per_section_visual_orders.items():
        if sorted(orders) != list(range(1, len(orders) + 1)):
            issues.append(
                LayoutIssue(
                    code="VISUAL_ORDER_SEQUENCE",
                    path="$.poster_spec.visual_elements",
                    message=(
                        f"order_in_section for {section_id!r} must be "
                        "contiguous starting at 1"
                    ),
                )
            )
    return tuple(issues)


def _allocate_regions(template: Template) -> dict[str, Box]:
    margin = template.spacing.page_margin
    canvas = Box(0.0, 0.0, template.canvas.width, template.canvas.height)
    inner = canvas.inset(
        top=margin.top,
        right=margin.right,
        bottom=margin.bottom,
        left=margin.left,
        path="$.template.spacing.page_margin",
    )
    bands = _split_box(
        inner,
        axis=template.layout.root_axis,
        weights=[band.track_weight for band in template.layout.bands],
        gap=template.spacing.band_gap,
        path="$.template.layout.bands",
    )
    result: dict[str, Box] = {}
    for band_index, (band, band_box) in enumerate(
        zip(template.layout.bands, bands)
    ):
        regions = [template.region(region_id) for region_id in band.region_ids]
        region_boxes = _split_box(
            band_box,
            axis=band.axis,
            weights=[region.track_weight for region in regions],
            gap=template.spacing.region_gap,
            path=f"$.template.layout.bands[{band_index}].region_ids",
        )
        result.update(
            (region.id, region_box)
            for region, region_box in zip(regions, region_boxes)
        )
    return result


def _content_indexes(
    poster_content: Mapping[str, Any],
) -> tuple[
    dict[str, Mapping[str, Any]],
    dict[str, Mapping[str, Any]],
]:
    sections = cast(list[Mapping[str, Any]], poster_content["sections"])
    section_index = {
        cast(str, section["id"]): section for section in sections
    }
    block_index = {
        cast(str, block["block_id"]): block
        for section in sections
        for block in cast(
            list[Mapping[str, Any]],
            section["content_blocks"],
        )
    }
    return section_index, block_index


def _asset_index(
    poster_assets: Mapping[str, Any],
) -> dict[str, Mapping[str, Any]]:
    return {
        cast(str, asset["source_id"]): asset
        for asset in cast(
            list[Mapping[str, Any]],
            poster_assets["assets"],
        )
    }


def _visuals_by_section(
    poster_spec: Mapping[str, Any],
) -> dict[str, list[Mapping[str, Any]]]:
    result: dict[str, list[Mapping[str, Any]]] = {}
    for visual in cast(
        list[Mapping[str, Any]],
        poster_spec["visual_elements"],
    ):
        result.setdefault(cast(str, visual["section_id"]), []).append(visual)
    for visuals in result.values():
        visuals.sort(key=lambda item: cast(int, item["order_in_section"]))
    return result


def _text_estimate(
    section: Mapping[str, Any],
    *,
    width: float,
    template: Template,
    include_captions: bool = False,
) -> TextEstimate:
    if width <= EPSILON:
        return TextEstimate(required_height=math.inf, content_area=math.inf)
    max_width = min(
        width,
        template.component_constraints.text.max_text_measure_width,
    )
    max_width_pt = unit_to_points(max_width, template.canvas.unit)
    measurer = UnicodeTextMeasurer()
    block_gap = template.spacing.element_gap * 0.45
    height = 0.0
    area = 0.0

    title = cast(str, section["title"])
    title_style = typography_style(
        "section_title",
        font_family="Noto Sans",
    )
    wrapped_title = wrap_text(
        title,
        max_width=max_width_pt,
        font_size=title_style.font_size,
        font_weight=title_style.font_weight,
        measurer=measurer,
    )
    title_line_height = points_to_unit(
        title_style.line_height,
        template.canvas.unit,
    )
    title_lines = max(1, len(wrapped_title.lines))
    title_height = title_lines * title_line_height
    height += title_height
    area += sum(
        points_to_unit(line_width, template.canvas.unit) * title_line_height
        for line_width in wrapped_title.line_widths
    )

    blocks = [
        block
        for block in cast(
            list[Mapping[str, Any]],
            section["content_blocks"],
        )
        if include_captions or block["type"] != "figure_caption"
    ]
    for block in blocks:
        if height > 0:
            height += block_gap
        block_style = typography_style(
            cast(str, block["type"]),
            font_family="Noto Sans",
        )
        line_height = points_to_unit(
            block_style.line_height,
            template.canvas.unit,
        )
        wrapped = wrap_text(
            cast(str, block["text"]),
            max_width=max_width_pt,
            font_size=block_style.font_size,
            font_weight=block_style.font_weight,
            measurer=measurer,
        )
        block_height = max(1, len(wrapped.lines)) * line_height
        height += block_height
        area += sum(
            points_to_unit(line_width, template.canvas.unit) * line_height
            for line_width in wrapped.line_widths
        )
    return TextEstimate(
        required_height=max(
            height,
            template.component_constraints.text.min_height,
        ),
        content_area=area,
    )


def _caption_estimate(
    text: str,
    *,
    width: float,
    template: Template,
) -> TextEstimate:
    if width <= EPSILON:
        return TextEstimate(required_height=math.inf, content_area=math.inf)
    caption_style = typography_style(
        "figure_caption",
        font_family="Noto Sans",
    )
    max_width = min(
        width,
        template.component_constraints.text.max_text_measure_width,
    )
    wrapped = wrap_text(
        text,
        max_width=unit_to_points(max_width, template.canvas.unit),
        font_size=caption_style.font_size,
        font_weight=caption_style.font_weight,
    )
    line_height = points_to_unit(
        caption_style.line_height,
        template.canvas.unit,
    )
    return TextEstimate(
        required_height=max(
            template.component_constraints.visual.min_caption_extent,
            len(wrapped.lines) * line_height,
        ),
        content_area=sum(
            points_to_unit(line_width, template.canvas.unit) * line_height
            for line_width in wrapped.line_widths
        ),
    )


def _target_viewport_aspect(
    source_aspect: float,
    template: Template,
) -> float:
    visual = template.component_constraints.visual
    target = min(
        max(source_aspect, visual.preferred_visual_aspect_ratio_min),
        visual.preferred_visual_aspect_ratio_max,
    )
    coverage = min(target / source_aspect, source_aspect / target)
    if coverage + EPSILON < visual.min_effective_image_coverage:
        if target < source_aspect:
            target = source_aspect * visual.min_effective_image_coverage
        else:
            target = source_aspect / visual.min_effective_image_coverage
    return target


def _visual_widths(
    width: float,
    visuals: Sequence[Mapping[str, Any]],
    gap: float,
) -> tuple[float, ...]:
    if not visuals:
        return ()
    available = width - gap * (len(visuals) - 1)
    if available <= EPSILON:
        return tuple(0.0 for _ in visuals)
    weights = [
        SIZE_WEIGHTS[cast(str, visual["size_level"])] for visual in visuals
    ]
    total = sum(weights)
    return tuple(available * weight / total for weight in weights)


def _visual_row_required_height(
    width: float,
    visuals: Sequence[Mapping[str, Any]],
    *,
    asset_by_id: Mapping[str, Mapping[str, Any]],
    block_by_id: Mapping[str, Mapping[str, Any]],
    template: Template,
) -> float:
    widths = _visual_widths(width, visuals, template.spacing.element_gap)
    heights: list[float] = []
    for visual, visual_width in zip(visuals, widths):
        asset = asset_by_id[cast(str, visual["source_id"])]
        viewport_aspect = _target_viewport_aspect(
            float(asset["aspect_ratio"]),
            template,
        )
        caption = block_by_id[cast(str, visual["caption_block_id"])]
        requested = cast(str, visual["caption_position"])
        minimum_extent = (
            template.component_constraints.visual.min_visual_extent
        )
        if requested == "side":
            viewport_width = visual_width * 0.68 - template.spacing.element_gap
            if viewport_width + EPSILON < minimum_extent:
                heights.append(math.inf)
                continue
            viewport_height = max(
                viewport_width / viewport_aspect,
                minimum_extent,
            )
            caption_height = _caption_estimate(
                cast(str, caption["text"]),
                width=max(visual_width * 0.32, EPSILON),
                template=template,
            ).required_height
            heights.append(max(viewport_height, caption_height))
        else:
            if visual_width + EPSILON < minimum_extent * viewport_aspect:
                heights.append(math.inf)
                continue
            caption_height = _caption_estimate(
                cast(str, caption["text"]),
                width=max(visual_width, EPSILON),
                template=template,
            ).required_height
            heights.append(
                max(
                    visual_width / viewport_aspect,
                    minimum_extent,
                )
                + template.spacing.element_gap
                + caption_height
            )
    return max(heights, default=0.0)


def _visual_grid_required_height(
    width: float,
    visuals: Sequence[Mapping[str, Any]],
    *,
    asset_by_id: Mapping[str, Mapping[str, Any]],
    block_by_id: Mapping[str, Mapping[str, Any]],
    template: Template,
    columns: int,
) -> float:
    if not visuals:
        return 0.0
    rows = [
        visuals[index : index + columns]
        for index in range(0, len(visuals), columns)
    ]
    return sum(
        _visual_row_required_height(
            width,
            row,
            asset_by_id=asset_by_id,
            block_by_id=block_by_id,
            template=template,
        )
        for row in rows
    ) + template.spacing.element_gap * (len(rows) - 1)


def _section_required_height(
    width: float,
    *,
    section_spec: Mapping[str, Any],
    content_section: Mapping[str, Any],
    visuals: Sequence[Mapping[str, Any]],
    asset_by_id: Mapping[str, Mapping[str, Any]],
    block_by_id: Mapping[str, Mapping[str, Any]],
    template: Template,
) -> float:
    padding = template.spacing.section_padding
    content_width = width - 2 * padding
    if content_width <= EPSILON:
        return math.inf
    composition = cast(str, section_spec["composition"])
    relation = cast(str, section_spec["visual_text_relation"])
    text_full = _text_estimate(
        content_section,
        width=content_width,
        template=template,
    )
    if composition == "text_only" or not visuals:
        required = text_full.required_height
    elif composition in {"comparison_pair", "result_grid"}:
        columns = 2 if len(visuals) > 1 else 1
        visual_height = _visual_grid_required_height(
            content_width,
            visuals,
            asset_by_id=asset_by_id,
            block_by_id=block_by_id,
            template=template,
            columns=columns,
        )
        required = (
            text_full.required_height
            + template.spacing.element_gap
            + visual_height
        )
    elif relation in {"side_by_side", "overlay_callout"}:
        share = VISUAL_SHARE[cast(str, section_spec["target_visual_share"])]
        if share <= EPSILON:
            share = 0.5
        visual_width = (
            content_width - template.spacing.element_gap
        ) * share
        text_width = (
            content_width - template.spacing.element_gap
        ) - visual_width
        text_side = _text_estimate(
            content_section,
            width=max(text_width, EPSILON),
            template=template,
        )
        visual_height = _visual_grid_required_height(
            visual_width,
            visuals,
            asset_by_id=asset_by_id,
            block_by_id=block_by_id,
            template=template,
            columns=1 if len(visuals) == 1 else 2,
        )
        required = max(text_side.required_height, visual_height)
    else:
        visual_height = _visual_grid_required_height(
            content_width,
            visuals,
            asset_by_id=asset_by_id,
            block_by_id=block_by_id,
            template=template,
            columns=1 if composition != "result_grid" else 2,
        )
        required = (
            text_full.required_height
            + template.spacing.element_gap
            + visual_height
        )
    slack = (
        PRIORITY_SLACK[cast(str, section_spec["priority"])]
        * SPACE_WEIGHT_SLACK[cast(int, section_spec["space_weight"])]
        * DENSITY_SLACK[cast(str, section_spec["density_target"])]
    )
    return 2 * padding + required * slack


def _section_span_group(
    section: Mapping[str, Any],
    region: Region,
    visuals: Sequence[Mapping[str, Any]],
    template: Template,
) -> SpanGroup | None:
    allow_span = cast(int, section["allow_span"])
    if allow_span <= 1:
        return None
    needs_span = (
        any(visual["size_level"] == "hero" for visual in visuals)
        or (
            section["composition"] in {"comparison_pair", "result_grid"}
            and len(visuals) >= 2
        )
        or (
            section["composition"] == "visual_lead"
            and section["target_visual_share"] == "dominant"
        )
    )
    if not needs_span:
        return None
    candidates = [
        group
        for group in template.layout.topology.span_groups
        if region.id in group.region_ids and group.allowed_span <= allow_span
    ]
    if not candidates:
        return None
    candidates.sort(
        key=lambda group: (
            0 if group.region_ids[0] == region.id else 1,
            group.allowed_span,
            group.id,
        )
    )
    return candidates[0]


def _union_boxes(boxes: Sequence[Box]) -> Box:
    return Box(
        x=min(box.x for box in boxes),
        y=min(box.y for box in boxes),
        width=max(box.right for box in boxes) - min(box.x for box in boxes),
        height=max(box.bottom for box in boxes) - min(box.y for box in boxes),
    )


def _compress_extents(
    minimums: Sequence[float],
    desired: Sequence[float],
    *,
    available: float,
    gap: float,
    path: str,
) -> tuple[float, ...]:
    gap_total = gap * max(0, len(minimums) - 1)
    minimum_total = sum(minimums) + gap_total
    if minimum_total > available + EPSILON:
        raise LayoutOverflowError(
            [
                LayoutIssue(
                    code="SECTION_FEASIBILITY",
                    path=path,
                    message=(
                        f"minimum content-aware extent {minimum_total:.3f} "
                        f"exceeds available {available:.3f}"
                    ),
                )
            ]
        )
    desired_total = sum(desired) + gap_total
    if desired_total <= available + EPSILON:
        return tuple(desired)
    surplus_available = available - minimum_total
    slack = [
        max(0.0, desired_value - minimum)
        for minimum, desired_value in zip(minimums, desired)
    ]
    total_slack = sum(slack)
    if total_slack <= EPSILON:
        return tuple(minimums)
    factor = surplus_available / total_slack
    return tuple(
        minimum + extra * factor
        for minimum, extra in zip(minimums, slack)
    )


def _minimum_required_height(
    width: float,
    *,
    section: Mapping[str, Any],
    content_section: Mapping[str, Any],
    visuals: Sequence[Mapping[str, Any]],
    asset_by_id: Mapping[str, Mapping[str, Any]],
    block_by_id: Mapping[str, Mapping[str, Any]],
    template: Template,
) -> float:
    desired = _section_required_height(
        width,
        section_spec=section,
        content_section=content_section,
        visuals=visuals,
        asset_by_id=asset_by_id,
        block_by_id=block_by_id,
        template=template,
    )
    slack = (
        PRIORITY_SLACK[cast(str, section["priority"])]
        * SPACE_WEIGHT_SLACK[cast(int, section["space_weight"])]
        * DENSITY_SLACK[cast(str, section["density_target"])]
    )
    padding = 2 * template.spacing.section_padding
    return padding + max(0.0, desired - padding) / slack


def _required_width_for_height(
    *,
    section: Mapping[str, Any],
    content_section: Mapping[str, Any],
    visuals: Sequence[Mapping[str, Any]],
    asset_by_id: Mapping[str, Mapping[str, Any]],
    block_by_id: Mapping[str, Mapping[str, Any]],
    template: Template,
    min_width: float,
    max_width: float,
    available_height: float,
) -> tuple[float, float]:
    def height_for(width: float) -> float:
        return _minimum_required_height(
            width,
            section=section,
            content_section=content_section,
            visuals=visuals,
            asset_by_id=asset_by_id,
            block_by_id=block_by_id,
            template=template,
        )

    lower_bound = min(min_width, max_width)
    samples = [
        lower_bound + (max_width - lower_bound) * index / 100
        for index in range(101)
    ]
    feasible_index = next(
        (
            index
            for index, width in enumerate(samples)
            if height_for(width) <= available_height + EPSILON
        ),
        None,
    )
    if feasible_index is None:
        raise LayoutOverflowError(
            [
                LayoutIssue(
                    code="SECTION_FEASIBILITY",
                    path=f"$.poster_spec.layout.sections.{section['id']}",
                    message=(
                        "content and visuals cannot fit the macro region at "
                        "the template minimum text/caption sizes"
                    ),
                )
            ]
        )
    upper = samples[feasible_index]
    if feasible_index == 0:
        return upper, height_for(upper)
    lower = samples[feasible_index - 1]
    for _ in range(50):
        midpoint = (lower + upper) / 2
        if height_for(midpoint) <= available_height + EPSILON:
            upper = midpoint
        else:
            lower = midpoint
    return upper, height_for(upper)


def _allocate_sections_with_spans(
    *,
    sections: Sequence[Mapping[str, Any]],
    reading_order: Sequence[str],
    template: Template,
    region_boxes: Mapping[str, Box],
    content_by_section: Mapping[str, Mapping[str, Any]],
    visuals_by_section: Mapping[str, Sequence[Mapping[str, Any]]],
    asset_by_id: Mapping[str, Mapping[str, Any]],
    block_by_id: Mapping[str, Mapping[str, Any]],
    section_gap: float,
) -> dict[str, SectionAllocation]:
    padding = template.spacing.section_padding
    inner_regions = {
        region.id: region_boxes[region.id].inset(
            top=padding,
            right=padding,
            bottom=padding,
            left=padding,
            path=f"$.template.regions.{region.id}",
        )
        for region in template.content_regions
    }
    cursor_y = {
        region.id: inner_regions[region.id].y
        for region in template.content_regions
    }
    section_by_id = {
        cast(str, section["id"]): section for section in sections
    }
    allocations: dict[str, SectionAllocation] = {}
    for section_id in reading_order:
        section = section_by_id[section_id]
        region = template.region_for_layout_position(
            cast(str, section["position"])
        )
        section_visuals = visuals_by_section.get(section_id, ())
        span_group = _section_span_group(
            section,
            region,
            section_visuals,
            template,
        )
        region_ids = (
            span_group.region_ids if span_group is not None else (region.id,)
        )
        union = _union_boxes([inner_regions[value] for value in region_ids])
        y = max(cursor_y[value] for value in region_ids)
        available_height = min(
            inner_regions[value].bottom for value in region_ids
        ) - y
        constraints = region.constraints
        if constraints is None:
            raise LayoutConstraintError(
                [
                    LayoutIssue(
                        code="TEMPLATE_RULE",
                        path=f"$.template.regions.{region.id}",
                        message="content region has no constraints",
                    )
                ]
            )
        minimum = max(
            constraints.min_section_extent,
            _minimum_required_height(
                union.width,
                section=section,
                content_section=content_by_section[section_id],
                visuals=section_visuals,
                asset_by_id=asset_by_id,
                block_by_id=block_by_id,
                template=template,
            ),
        )
        desired = max(
            minimum,
            _section_required_height(
                union.width,
                section_spec=section,
                content_section=content_by_section[section_id],
                visuals=section_visuals,
                asset_by_id=asset_by_id,
                block_by_id=block_by_id,
                template=template,
            ),
        )
        height = min(desired, available_height)
        if height + EPSILON < minimum:
            raise LayoutOverflowError(
                [
                    LayoutIssue(
                        code="SECTION_FEASIBILITY",
                        path=f"$.poster_spec.layout.sections.{section_id}",
                        message=(
                            f"requires {minimum:.3f} height across "
                            f"{region_ids}, only {available_height:.3f} remains"
                        ),
                    )
                ]
            )
        box = Box(union.x, y, union.width, height)
        allocations[section_id] = SectionAllocation(
            box=box,
            region_ids=tuple(region_ids),
            resolved_span=len(region_ids),
        )
        for region_id in region_ids:
            cursor_y[region_id] = box.bottom + section_gap
    return allocations


def _allocate_sections_by_region(
    *,
    sections: Sequence[Mapping[str, Any]],
    reading_order: Sequence[str],
    template: Template,
    region_boxes: Mapping[str, Box],
    content_by_section: Mapping[str, Mapping[str, Any]],
    visuals_by_section: Mapping[str, Sequence[Mapping[str, Any]]],
    asset_by_id: Mapping[str, Mapping[str, Any]],
    block_by_id: Mapping[str, Mapping[str, Any]],
    section_gap: float,
) -> dict[str, SectionAllocation]:
    reading_rank = {
        section_id: index for index, section_id in enumerate(reading_order)
    }
    allocations: dict[str, SectionAllocation] = {}
    for region in template.content_regions:
        region_sections = [
            section
            for section in sections
            if region.accepts(cast(str, section["position"]))
        ]
        if not region_sections:
            continue
        region_sections.sort(
            key=lambda section: reading_rank[cast(str, section["id"])]
        )
        constraints = region.constraints
        if constraints is None:
            raise LayoutConstraintError(
                [
                    LayoutIssue(
                        code="TEMPLATE_RULE",
                        path=f"$.template.regions.{region.id}",
                        message="content region has no constraints",
                    )
                ]
            )
        padded = region_boxes[region.id].inset(
            top=template.spacing.section_padding,
            right=template.spacing.section_padding,
            bottom=template.spacing.section_padding,
            left=template.spacing.section_padding,
            path=f"$.template.regions.{region.id}",
        )
        if region.flow.direction == "vertical":
            minimums: list[float] = []
            desired: list[float] = []
            for section in region_sections:
                section_id = cast(str, section["id"])
                section_visuals = visuals_by_section.get(section_id, ())
                minimums.append(
                    max(
                        constraints.min_section_extent,
                        _minimum_required_height(
                            padded.width,
                            section=section,
                            content_section=content_by_section[section_id],
                            visuals=section_visuals,
                            asset_by_id=asset_by_id,
                            block_by_id=block_by_id,
                            template=template,
                        ),
                    )
                )
                desired.append(
                    max(
                        minimums[-1],
                        _section_required_height(
                            padded.width,
                            section_spec=section,
                            content_section=content_by_section[section_id],
                            visuals=section_visuals,
                            asset_by_id=asset_by_id,
                            block_by_id=block_by_id,
                            template=template,
                        ),
                    )
                )
            extents = _compress_extents(
                minimums,
                desired,
                available=padded.height,
                gap=section_gap,
                path=f"$.template.regions.{region.id}.sections",
            )
            used = sum(extents) + section_gap * (len(extents) - 1)
            remaining = max(0.0, padded.height - used)
            offset = (
                remaining / 2
                if region.flow.vertical_alignment == "center"
                else remaining
                if region.flow.vertical_alignment == "bottom"
                else 0.0
            )
            cursor = padded.y + offset
            for section, extent in zip(region_sections, extents):
                section_id = cast(str, section["id"])
                allocations[section_id] = SectionAllocation(
                    box=Box(padded.x, cursor, padded.width, extent),
                    region_ids=(region.id,),
                    resolved_span=1,
                )
                cursor += extent + section_gap
        else:
            minimums = []
            desired = []
            for section in region_sections:
                section_id = cast(str, section["id"])
                section_visuals = visuals_by_section.get(section_id, ())
                required_width, _ = _required_width_for_height(
                    section=section,
                    content_section=content_by_section[section_id],
                    visuals=section_visuals,
                    asset_by_id=asset_by_id,
                    block_by_id=block_by_id,
                    template=template,
                    min_width=constraints.min_section_extent,
                    max_width=padded.width,
                    available_height=padded.height,
                )
                minimums.append(max(constraints.min_section_extent, required_width))
                desired.append(
                    min(
                        padded.width,
                        minimums[-1]
                        * PRIORITY_SLACK[cast(str, section["priority"])]
                        * SPACE_WEIGHT_SLACK[cast(int, section["space_weight"])],
                    )
                )
            extents = _compress_extents(
                minimums,
                desired,
                available=padded.width,
                gap=section_gap,
                path=f"$.template.regions.{region.id}.sections",
            )
            used = sum(extents) + section_gap * (len(extents) - 1)
            remaining = max(0.0, padded.width - used)
            offset = (
                remaining / 2
                if region.flow.horizontal_alignment == "center"
                else remaining
                if region.flow.horizontal_alignment == "right"
                else 0.0
            )
            cursor = padded.x + offset
            for section, extent in zip(region_sections, extents):
                section_id = cast(str, section["id"])
                allocations[section_id] = SectionAllocation(
                    box=Box(cursor, padded.y, extent, padded.height),
                    region_ids=(region.id,),
                    resolved_span=1,
                )
                cursor += extent + section_gap
    return allocations


def _allocate_sections(
    poster_spec: Mapping[str, Any],
    poster_content: Mapping[str, Any],
    poster_assets: Mapping[str, Any],
    template: Template,
    region_boxes: Mapping[str, Box],
) -> dict[str, SectionAllocation]:
    layout = cast(Mapping[str, Any], poster_spec["layout"])
    sections = cast(list[Mapping[str, Any]], layout["sections"])
    reading_order = cast(list[str], layout["reading_order"])
    content_by_section, block_by_id = _content_indexes(poster_content)
    asset_by_id = _asset_index(poster_assets)
    visuals_by_section = _visuals_by_section(poster_spec)
    section_gap = template.spacing.section_gap_levels.for_level(
        cast(
            str,
            cast(Mapping[str, Any], poster_spec["rendering_hints"])[
                "section_gap_level"
            ],
        )
    )
    has_resolved_span = any(
        _section_span_group(
            section,
            template.region_for_layout_position(cast(str, section["position"])),
            visuals_by_section.get(cast(str, section["id"]), ()),
            template,
        )
        is not None
        for section in sections
    )
    if has_resolved_span:
        allocations = _allocate_sections_with_spans(
            sections=sections,
            reading_order=reading_order,
            template=template,
            region_boxes=region_boxes,
            content_by_section=content_by_section,
            visuals_by_section=visuals_by_section,
            asset_by_id=asset_by_id,
            block_by_id=block_by_id,
            section_gap=section_gap,
        )
    else:
        allocations = _allocate_sections_by_region(
            sections=sections,
            reading_order=reading_order,
            template=template,
            region_boxes=region_boxes,
            content_by_section=content_by_section,
            visuals_by_section=visuals_by_section,
            asset_by_id=asset_by_id,
            block_by_id=block_by_id,
            section_gap=section_gap,
        )
    section_ids = {cast(str, section["id"]) for section in sections}
    if set(allocations) != section_ids:
        missing = sorted(section_ids - set(allocations))
        raise LayoutConstraintError(
            [
                LayoutIssue(
                    code="SECTION_ALLOCATION_INCOMPLETE",
                    path="$.poster_spec.layout.sections",
                    message=f"sections were not allocated: {', '.join(missing)}",
                )
            ]
        )
    return allocations


def _fit_aspect(box: Box, aspect_ratio: float) -> Box:
    if box.aspect_ratio > aspect_ratio:
        height = box.height
        width = height * aspect_ratio
    else:
        width = box.width
        height = width / aspect_ratio
    return Box(
        x=box.x + (box.width - width) / 2,
        y=box.y + (box.height - height) / 2,
        width=width,
        height=height,
    )


def _fitted_contain(viewport: Box, source_aspect: float) -> Box:
    return _fit_aspect(viewport, source_aspect)


def _resolve_caption_position(
    requested: str,
    *,
    source_aspect: float,
    cell: Box,
) -> str:
    if requested != "adaptive":
        return requested
    below_score = min(cell.aspect_ratio, source_aspect) / max(
        cell.aspect_ratio,
        source_aspect,
    )
    side_visual_width = cell.width * 0.68
    side_aspect = side_visual_width / cell.height
    side_score = min(side_aspect, source_aspect) / max(
        side_aspect,
        source_aspect,
    )
    return "side" if side_score > below_score + 0.05 else "below"


def _visual_cell_geometry(
    *,
    cell: Box,
    visual: Mapping[str, Any],
    asset: Mapping[str, Any],
    caption_block: Mapping[str, Any],
    caption_id: str,
    section_id: str,
    region_id: str,
    template: Template,
) -> tuple[dict[str, Any], dict[str, Any], float]:
    source_id = cast(str, visual["source_id"])
    source_aspect = float(asset["aspect_ratio"])
    requested = cast(str, visual["caption_position"])
    resolved = _resolve_caption_position(
        requested,
        source_aspect=source_aspect,
        cell=cell,
    )
    gap = template.spacing.element_gap
    visual_constraints = template.component_constraints.visual
    if resolved == "below":
        caption_estimate = _caption_estimate(
            cast(str, caption_block["text"]),
            width=cell.width,
            template=template,
        )
        caption_height = caption_estimate.required_height
        available_height = cell.height - gap - caption_height
        if available_height <= EPSILON:
            raise LayoutFeasibilityError(
                [
                    LayoutIssue(
                        code="VISUAL_FEASIBILITY",
                        path=f"$.visual_elements.{source_id}",
                        message="caption leaves no positive visual viewport",
                    )
                ]
            )
        visual_area = Box(cell.x, cell.y, cell.width, available_height)
        caption_box = Box(
            cell.x,
            cell.y + available_height + gap,
            cell.width,
            caption_height,
        )
    else:
        caption_width = max(
            visual_constraints.min_caption_extent,
            cell.width * 0.32,
        )
        visual_width = cell.width - gap - caption_width
        if visual_width <= EPSILON:
            raise LayoutFeasibilityError(
                [
                    LayoutIssue(
                        code="VISUAL_FEASIBILITY",
                        path=f"$.visual_elements.{source_id}",
                        message="side caption leaves no positive visual viewport",
                    )
                ]
            )
        caption_box = Box(
            cell.x + visual_width + gap,
            cell.y,
            caption_width,
            cell.height,
        )
        caption_estimate = _caption_estimate(
            cast(str, caption_block["text"]),
            width=caption_width,
            template=template,
        )
        if caption_estimate.required_height > caption_box.height + EPSILON:
            raise LayoutFeasibilityError(
                [
                    LayoutIssue(
                        code="CAPTION_FEASIBILITY",
                        path=f"$.visual_elements.{source_id}",
                        message=(
                            f"side caption needs {caption_estimate.required_height:.3f} "
                            f"height, only {caption_box.height:.3f} is available"
                        ),
                    )
                ]
            )
        visual_area = Box(cell.x, cell.y, visual_width, cell.height)

    viewport_aspect = _target_viewport_aspect(source_aspect, template)
    viewport = _fit_aspect(visual_area, viewport_aspect)
    if (
        viewport.width + EPSILON < visual_constraints.min_visual_extent
        or viewport.height + EPSILON < visual_constraints.min_visual_extent
    ):
        raise LayoutFeasibilityError(
            [
                LayoutIssue(
                    code="VISUAL_MIN_EXTENT",
                    path=f"$.visual_elements.{source_id}",
                    message=(
                        f"aspect-aware viewport {viewport.width:.3f}×"
                        f"{viewport.height:.3f} is below min_visual_extent "
                        f"{visual_constraints.min_visual_extent:.3f}"
                    ),
                )
            ]
        )
    fitted = _fitted_contain(viewport, source_aspect)
    coverage = fitted.area / viewport.area
    if coverage + EPSILON < visual_constraints.min_effective_image_coverage:
        raise LayoutFeasibilityError(
            [
                LayoutIssue(
                    code="IMAGE_COVERAGE_FEASIBILITY",
                    path=f"$.visual_elements.{source_id}",
                    message=(
                        f"contain coverage {coverage:.4f} is below template "
                        f"minimum "
                        f"{visual_constraints.min_effective_image_coverage:.4f}"
                    ),
                )
            ]
        )
    visual_geometry = {
        "source_id": source_id,
        "asset_ref": asset["path"],
        "asset_sha256": asset["sha256"],
        "element_type": asset["asset_type"],
        "section_id": section_id,
        "region_id": region_id,
        "size_level": visual["size_level"],
        "requested_caption_position": requested,
        "resolved_caption_position": resolved,
        "caption_text_region_id": caption_id,
        "order_in_section": visual["order_in_section"],
        "viewport_bbox": viewport.to_geometry(),
        "fitted_bbox": fitted.to_geometry(),
        "source_aspect_ratio": _rounded(source_aspect),
        "viewport_aspect_ratio": _rounded(viewport.aspect_ratio),
        "fit_mode": "contain",
        "effective_coverage_ratio": _rounded(coverage),
        **viewport.to_geometry(),
    }
    caption_geometry = {
        "id": caption_id,
        "section_id": section_id,
        "region_id": region_id,
        "purpose": "caption",
        "visual_source_id": source_id,
        **caption_box.to_geometry(),
    }
    return visual_geometry, caption_geometry, caption_estimate.content_area


def _grid_cells(
    box: Box,
    visuals: Sequence[Mapping[str, Any]],
    *,
    columns: int,
    gap: float,
) -> tuple[Box, ...]:
    if not visuals:
        return ()
    rows = math.ceil(len(visuals) / columns)
    row_boxes = _split_box(
        box,
        axis="vertical",
        weights=[1.0] * rows,
        gap=gap,
        path="$.composition.visual_grid.rows",
    )
    cells: list[Box] = []
    for row_index, row_box in enumerate(row_boxes):
        row_visuals = visuals[
            row_index * columns : min(len(visuals), (row_index + 1) * columns)
        ]
        widths = _visual_widths(row_box.width, row_visuals, gap)
        cursor = row_box.x
        for index, width in enumerate(widths):
            cells.append(Box(cursor, row_box.y, width, row_box.height))
            cursor += width
            if index < len(widths) - 1:
                cursor += gap
    return tuple(cells)


def _cap_text_measure(box: Box, template: Template) -> Box:
    max_width = template.component_constraints.text.max_text_measure_width
    if box.width <= max_width + EPSILON:
        return box
    return Box(box.x, box.y, max_width, box.height)


def _composition_boxes(
    *,
    section_spec: Mapping[str, Any],
    content_section: Mapping[str, Any],
    section_box: Box,
    visuals: Sequence[Mapping[str, Any]],
    asset_by_id: Mapping[str, Mapping[str, Any]],
    block_by_id: Mapping[str, Mapping[str, Any]],
    template: Template,
) -> tuple[Box, tuple[Box, ...]]:
    padding = template.spacing.section_padding
    content_box = section_box.inset(
        top=padding,
        right=padding,
        bottom=padding,
        left=padding,
        path=f"$.sections.{section_spec['id']}",
    )
    composition = cast(str, section_spec["composition"])
    relation = cast(str, section_spec["visual_text_relation"])
    gap = template.spacing.element_gap
    if composition == "text_only" or not visuals:
        return _cap_text_measure(content_box, template), ()

    if composition in {"comparison_pair", "result_grid"}:
        text_estimate = _text_estimate(
            content_section,
            width=content_box.width,
            template=template,
        )
        text_height = text_estimate.required_height
        visual_height = content_box.height - text_height - gap
        if visual_height <= EPSILON:
            raise LayoutFeasibilityError(
                [
                    LayoutIssue(
                        code="COMPOSITION_FEASIBILITY",
                        path=f"$.sections.{section_spec['id']}",
                        message=f"{composition} leaves no visual grid area",
                    )
                ]
            )
        body = _cap_text_measure(
            Box(
                content_box.x,
                content_box.y,
                content_box.width,
                text_height,
            ),
            template,
        )
        visual_group = Box(
            content_box.x,
            content_box.y + text_height + gap,
            content_box.width,
            visual_height,
        )
        return body, _grid_cells(
            visual_group,
            visuals,
            columns=2 if len(visuals) > 1 else 1,
            gap=gap,
        )

    if relation in {"side_by_side", "overlay_callout"}:
        share = VISUAL_SHARE[cast(str, section_spec["target_visual_share"])]
        if share <= EPSILON:
            share = 0.5
        usable_width = content_box.width - gap
        visual_width = usable_width * share
        text_width = usable_width - visual_width
        if composition == "visual_lead":
            visual_group = Box(
                content_box.x,
                content_box.y,
                visual_width,
                content_box.height,
            )
            body = Box(
                content_box.x + visual_width + gap,
                content_box.y,
                text_width,
                content_box.height,
            )
        else:
            body = Box(
                content_box.x,
                content_box.y,
                text_width,
                content_box.height,
            )
            visual_group = Box(
                content_box.x + text_width + gap,
                content_box.y,
                visual_width,
                content_box.height,
            )
        body = _cap_text_measure(body, template)
        return body, _grid_cells(
            visual_group,
            visuals,
            columns=1 if len(visuals) == 1 else 2,
            gap=gap,
        )

    text_estimate = _text_estimate(
        content_section,
        width=content_box.width,
        template=template,
    )
    text_height = text_estimate.required_height
    visual_height = content_box.height - text_height - gap
    if visual_height <= EPSILON:
        raise LayoutFeasibilityError(
            [
                LayoutIssue(
                    code="COMPOSITION_FEASIBILITY",
                    path=f"$.sections.{section_spec['id']}",
                    message="stacked composition leaves no visual area",
                )
            ]
        )
    if composition == "visual_lead":
        visual_group = Box(
            content_box.x,
            content_box.y,
            content_box.width,
            visual_height,
        )
        body = Box(
            content_box.x,
            content_box.y + visual_height + gap,
            content_box.width,
            text_height,
        )
    else:
        body = Box(
            content_box.x,
            content_box.y,
            content_box.width,
            text_height,
        )
        visual_group = Box(
            content_box.x,
            content_box.y + text_height + gap,
            content_box.width,
            visual_height,
        )
    return _cap_text_measure(body, template), _grid_cells(
        visual_group,
        visuals,
        columns=1,
        gap=gap,
    )


def _allocate_leaf_geometry(
    poster_spec: Mapping[str, Any],
    poster_content: Mapping[str, Any],
    poster_assets: Mapping[str, Any],
    template: Template,
    region_boxes: Mapping[str, Box],
    section_allocations: Mapping[str, SectionAllocation],
) -> tuple[
    tuple[dict[str, Any], ...],
    tuple[dict[str, Any], ...],
    dict[str, Mapping[str, float]],
    tuple[dict[str, Any], ...],
]:
    layout_spec = cast(Mapping[str, Any], poster_spec["layout"])
    section_specs = {
        cast(str, section["id"]): section
        for section in cast(
            list[Mapping[str, Any]],
            layout_spec["sections"],
        )
    }
    reading_order = cast(list[str], layout_spec["reading_order"])
    content_by_section, block_by_id = _content_indexes(poster_content)
    asset_by_id = _asset_index(poster_assets)
    visuals_by_section = _visuals_by_section(poster_spec)
    visual_geometry: list[dict[str, Any]] = []
    text_geometry: list[dict[str, Any]] = []
    section_metrics: dict[str, Mapping[str, float]] = {}
    warnings: list[dict[str, Any]] = []
    text_counter = 0

    for section_id in reading_order:
        section_spec = section_specs[section_id]
        content_section = content_by_section[section_id]
        section_visuals = visuals_by_section.get(section_id, [])
        allocation = section_allocations[section_id]
        anchor_region = template.region_for_layout_position(
            cast(str, section_spec["position"])
        )
        body_box, visual_cells = _composition_boxes(
            section_spec=section_spec,
            content_section=content_section,
            section_box=allocation.box,
            visuals=section_visuals,
            asset_by_id=asset_by_id,
            block_by_id=block_by_id,
            template=template,
        )
        body_estimate = _text_estimate(
            content_section,
            width=body_box.width,
            template=template,
        )
        if body_estimate.required_height > body_box.height + EPSILON:
            raise LayoutFeasibilityError(
                [
                    LayoutIssue(
                        code="TEXT_FEASIBILITY",
                        path=f"$.sections.{section_id}",
                        message=(
                            f"immutable title/body estimate needs "
                            f"{body_estimate.required_height:.3f} height, "
                            f"only {body_box.height:.3f} is allocated"
                        ),
                    )
                ]
            )
        text_counter += 1
        text_geometry.append(
            {
                "id": f"layout-text-{text_counter:04d}",
                "section_id": section_id,
                "region_id": anchor_region.id,
                "purpose": "section_body",
                **body_box.to_geometry(),
            }
        )

        estimated_content_area = body_estimate.content_area
        if len(visual_cells) != len(section_visuals):
            raise LayoutConstraintError(
                [
                    LayoutIssue(
                        code="VISUAL_ALLOCATION_INCOMPLETE",
                        path=f"$.sections.{section_id}",
                        message="composition did not allocate every selected visual",
                    )
                ]
            )
        for visual, cell in zip(section_visuals, visual_cells):
            source_id = cast(str, visual["source_id"])
            text_counter += 1
            caption_id = f"layout-text-{text_counter:04d}"
            visual_record, caption_record, caption_content_area = (
                _visual_cell_geometry(
                    cell=cell,
                    visual=visual,
                    asset=asset_by_id[source_id],
                    caption_block=block_by_id[
                        cast(str, visual["caption_block_id"])
                    ],
                    caption_id=caption_id,
                    section_id=section_id,
                    region_id=anchor_region.id,
                    template=template,
                )
            )
            if visual["caption_position"] == "adaptive":
                warnings.append(
                    {
                        "code": "ADAPTIVE_CAPTION_RESOLVED",
                        "path": f"$.visual_elements.{source_id}",
                        "message": (
                            "adaptive caption resolved deterministically to "
                            f"{visual_record['resolved_caption_position']}"
                        ),
                        "section_id": section_id,
                        "source_id": source_id,
                    }
                )
            if visual["size_level"] == "hero":
                focal_ratio = (
                    _box_from_geometry(
                        cast(Mapping[str, Any], visual_record["viewport_bbox"])
                    ).area
                    / allocation.box.area
                )
                minimum_ratio = (
                    template.component_constraints.visual
                    .min_focal_visual_area_ratio
                )
                if focal_ratio + EPSILON < minimum_ratio:
                    raise LayoutFeasibilityError(
                        [
                            LayoutIssue(
                                code="HERO_FOCAL_AREA_FEASIBILITY",
                                path=f"$.visual_elements.{source_id}",
                                message=(
                                    f"hero viewport occupies {focal_ratio:.4f} "
                                    f"of its resolved section, below template "
                                    f"minimum {minimum_ratio:.4f}"
                                ),
                            )
                        ]
                    )
                visual_record["focal_visual_area_ratio"] = _rounded(focal_ratio)
            visual_geometry.append(visual_record)
            text_geometry.append(caption_record)
            estimated_content_area += (
                _box_from_geometry(
                    cast(Mapping[str, Any], visual_record["fitted_bbox"])
                ).area
                + caption_content_area
            )

        allocated_area = allocation.box.area
        occupancy = min(1.0, estimated_content_area / allocated_area)
        section_metrics[section_id] = {
            "allocated_area": _rounded(allocated_area),
            "estimated_content_area": _rounded(estimated_content_area),
            "estimated_occupancy_ratio": _rounded(occupancy),
        }
        if occupancy < LOW_OCCUPANCY_THRESHOLD:
            warnings.append(
                {
                    "code": "LOW_SECTION_OCCUPANCY",
                    "path": f"$.sections.{section_id}",
                    "message": (
                        f"estimated occupancy {occupancy:.3f} is below "
                        f"{LOW_OCCUPANCY_THRESHOLD:.2f}; section extent was "
                        "content-capped rather than stretched to fill its region"
                    ),
                    "section_id": section_id,
                }
            )
    return (
        tuple(visual_geometry),
        tuple(text_geometry),
        section_metrics,
        tuple(warnings),
    )


def _geometry_model(
    poster_spec: Mapping[str, Any],
    poster_content: Mapping[str, Any],
    poster_assets: Mapping[str, Any],
    template: Template,
) -> GeometryModel:
    region_boxes = _allocate_regions(template)
    section_allocations = _allocate_sections(
        poster_spec,
        poster_content,
        poster_assets,
        template,
        region_boxes,
    )
    visuals, texts, metrics, warnings = _allocate_leaf_geometry(
        poster_spec,
        poster_content,
        poster_assets,
        template,
        region_boxes,
        section_allocations,
    )
    return GeometryModel(
        region_boxes=region_boxes,
        section_allocations=section_allocations,
        visual_geometry=visuals,
        text_geometry=texts,
        section_metrics=metrics,
        warnings=warnings,
    )


def _box_from_geometry(value: Mapping[str, Any]) -> Box:
    return Box(
        x=float(value["x"]),
        y=float(value["y"]),
        width=float(value["width"]),
        height=float(value["height"]),
    )


def _contains(outer: Box, inner: Box) -> bool:
    return (
        inner.x + EPSILON >= outer.x
        and inner.y + EPSILON >= outer.y
        and inner.right <= outer.right + EPSILON
        and inner.bottom <= outer.bottom + EPSILON
    )


def _overlaps(left: Box, right: Box) -> bool:
    return (
        left.x < right.right - EPSILON
        and right.x < left.right - EPSILON
        and left.y < right.bottom - EPSILON
        and right.y < left.bottom - EPSILON
    )


def _same_geometry(actual: Mapping[str, Any], expected: Box) -> bool:
    expected_values = expected.to_geometry()
    return all(
        abs(float(actual[field]) - expected_values[field]) <= EPSILON
        for field in ("x", "y", "width", "height")
    )


def _pairwise_overlap_issues(
    items: Sequence[Mapping[str, Any]],
    *,
    label_key: str,
    path: str,
) -> list[LayoutIssue]:
    issues: list[LayoutIssue] = []
    for left_index, left in enumerate(items):
        for right in items[left_index + 1 :]:
            if _overlaps(_box_from_geometry(left), _box_from_geometry(right)):
                issues.append(
                    LayoutIssue(
                        code="ELEMENT_OVERLAP",
                        path=path,
                        message=f"{left[label_key]!r} overlaps {right[label_key]!r}",
                    )
                )
    return issues


def _geometry_issues(layout: Mapping[str, Any]) -> list[LayoutIssue]:
    issues: list[LayoutIssue] = []
    canvas = _box_from_geometry(cast(Mapping[str, Any], layout["canvas"]))
    regions = cast(list[Mapping[str, Any]], layout["regions"])
    sections = cast(list[Mapping[str, Any]], layout["sections"])
    visuals = cast(list[Mapping[str, Any]], layout["visual_elements"])
    text_regions = cast(list[Mapping[str, Any]], layout["text_regions"])

    for path, values in (
        ("$.regions", [cast(str, value["id"]) for value in regions]),
        ("$.sections", [cast(str, value["id"]) for value in sections]),
        (
            "$.visual_elements",
            [cast(str, value["source_id"]) for value in visuals],
        ),
        ("$.text_regions", [cast(str, value["id"]) for value in text_regions]),
    ):
        for duplicate in _duplicates(values):
            issues.append(
                LayoutIssue(
                    code="DUPLICATE_GEOMETRY_ID",
                    path=path,
                    message=f"geometry id {duplicate!r} is not unique",
                )
            )

    region_by_id = {
        cast(str, region["id"]): region for region in regions
    }
    section_by_id = {
        cast(str, section["id"]): section for section in sections
    }
    for index, region in enumerate(regions):
        if not _contains(canvas, _box_from_geometry(region)):
            issues.append(
                LayoutIssue(
                    code="REGION_OUT_OF_BOUNDS",
                    path=f"$.regions[{index}]",
                    message=f"region {region['id']!r} exceeds canvas",
                )
            )
    issues.extend(
        _pairwise_overlap_issues(regions, label_key="id", path="$.regions")
    )

    for index, section in enumerate(sections):
        covered_ids = cast(list[str], section["region_ids"])
        covered = [region_by_id.get(region_id) for region_id in covered_ids]
        if any(region is None for region in covered):
            issues.append(
                LayoutIssue(
                    code="UNKNOWN_SECTION_REGION",
                    path=f"$.sections[{index}].region_ids",
                    message="section references an unknown region",
                )
            )
            continue
        union = _union_boxes(
            [
                _box_from_geometry(cast(Mapping[str, Any], region))
                for region in covered
                if region is not None
            ]
        )
        if not _contains(union, _box_from_geometry(section)):
            issues.append(
                LayoutIssue(
                    code="SECTION_OUT_OF_BOUNDS",
                    path=f"$.sections[{index}]",
                    message=(
                        f"section {section['id']!r} exceeds its resolved "
                        f"region span {covered_ids}"
                    ),
                )
            )
        if section["resolved_span"] != len(covered_ids):
            issues.append(
                LayoutIssue(
                    code="SECTION_SPAN_MISMATCH",
                    path=f"$.sections[{index}].resolved_span",
                    message="resolved_span does not equal region_ids length",
                )
            )
        box = _box_from_geometry(section)
        if abs(float(section["allocated_area"]) - box.area) > 1e-3:
            issues.append(
                LayoutIssue(
                    code="ALLOCATED_AREA_MISMATCH",
                    path=f"$.sections[{index}].allocated_area",
                    message="allocated_area differs from width × height",
                )
            )
        expected_occupancy = min(
            1.0,
            float(section["estimated_content_area"])
            / float(section["allocated_area"]),
        )
        if (
            abs(
                float(section["estimated_occupancy_ratio"])
                - expected_occupancy
            )
            > 1e-5
        ):
            issues.append(
                LayoutIssue(
                    code="OCCUPANCY_RATIO_MISMATCH",
                    path=f"$.sections[{index}].estimated_occupancy_ratio",
                    message="occupancy ratio is inconsistent with area metrics",
                )
            )

    for left_index, left in enumerate(sections):
        left_regions = set(cast(list[str], left["region_ids"]))
        for right in sections[left_index + 1 :]:
            if not left_regions.intersection(cast(list[str], right["region_ids"])):
                continue
            if _overlaps(_box_from_geometry(left), _box_from_geometry(right)):
                issues.append(
                    LayoutIssue(
                        code="ELEMENT_OVERLAP",
                        path="$.sections",
                        message=f"{left['id']!r} overlaps {right['id']!r}",
                    )
                )

    leaves_by_section: dict[str, list[Mapping[str, Any]]] = {}
    for collection_name, collection in (
        ("visual_elements", visuals),
        ("text_regions", text_regions),
    ):
        for index, leaf in enumerate(collection):
            section_id = cast(str, leaf["section_id"])
            section = section_by_id.get(section_id)
            if section is None:
                issues.append(
                    LayoutIssue(
                        code="UNKNOWN_ELEMENT_SECTION",
                        path=f"$.{collection_name}[{index}].section_id",
                        message=f"unknown section {section_id!r}",
                    )
                )
            elif not _contains(
                _box_from_geometry(section),
                _box_from_geometry(leaf),
            ):
                issues.append(
                    LayoutIssue(
                        code="ELEMENT_OUT_OF_BOUNDS",
                        path=f"$.{collection_name}[{index}]",
                        message=(
                            f"element {leaf.get('source_id', leaf.get('id'))!r} "
                            f"exceeds section {section_id!r}"
                        ),
                    )
                )
            leaves_by_section.setdefault(section_id, []).append(leaf)

    for visual_index, visual in enumerate(visuals):
        viewport = cast(Mapping[str, Any], visual["viewport_bbox"])
        fitted = cast(Mapping[str, Any], visual["fitted_bbox"])
        if not _same_geometry(visual, _box_from_geometry(viewport)):
            issues.append(
                LayoutIssue(
                    code="VIEWPORT_GEOMETRY_MISMATCH",
                    path=f"$.visual_elements[{visual_index}]",
                    message="top-level visual geometry must equal viewport_bbox",
                )
            )
        viewport_box = _box_from_geometry(viewport)
        fitted_box = _box_from_geometry(fitted)
        if not _contains(viewport_box, fitted_box):
            issues.append(
                LayoutIssue(
                    code="FITTED_BBOX_OUT_OF_VIEWPORT",
                    path=f"$.visual_elements[{visual_index}].fitted_bbox",
                    message="fitted_bbox must be contained by viewport_bbox",
                )
            )
        expected_viewport_aspect = viewport_box.aspect_ratio
        if (
            abs(
                expected_viewport_aspect
                - float(visual["viewport_aspect_ratio"])
            )
            > 1e-5
        ):
            issues.append(
                LayoutIssue(
                    code="VIEWPORT_ASPECT_RATIO_MISMATCH",
                    path=(
                        f"$.visual_elements[{visual_index}]."
                        "viewport_aspect_ratio"
                    ),
                    message="viewport_aspect_ratio differs from viewport_bbox",
                )
            )
        expected_coverage = fitted_box.area / viewport_box.area
        if (
            abs(
                expected_coverage
                - float(visual["effective_coverage_ratio"])
            )
            > 1e-5
        ):
            issues.append(
                LayoutIssue(
                    code="EFFECTIVE_COVERAGE_MISMATCH",
                    path=(
                        f"$.visual_elements[{visual_index}]."
                        "effective_coverage_ratio"
                    ),
                    message="coverage ratio differs from fitted/viewport area",
                )
            )

    for section_id, leaves in leaves_by_section.items():
        labeled = [
            {
                **leaf,
                "_geometry_label": leaf.get("source_id", leaf.get("id")),
            }
            for leaf in leaves
        ]
        issues.extend(
            _pairwise_overlap_issues(
                labeled,
                label_key="_geometry_label",
                path=f"$.elements[section_id={section_id!r}]",
            )
        )

    checked = cast(
        Mapping[str, Any],
        cast(Mapping[str, Any], layout["quality"])["checked_counts"],
    )
    actual_counts = {
        "regions": len(regions),
        "sections": len(sections),
        "visual_elements": len(visuals),
        "text_regions": len(text_regions),
    }
    for field, actual in actual_counts.items():
        if checked[field] != actual:
            issues.append(
                LayoutIssue(
                    code="CHECKED_COUNT_MISMATCH",
                    path=f"$.quality.checked_counts.{field}",
                    message=f"declares {checked[field]}, actual is {actual}",
                )
            )
    return issues


def _typography_constraint_issues(
    layout: Mapping[str, Any],
) -> list[LayoutIssue]:
    constraints = cast(
        Mapping[str, Any],
        layout["typography_constraints"],
    )
    issues: list[LayoutIssue] = []
    if constraints["design_system_id"] != DESIGN_SYSTEM_ID:
        issues.append(
            LayoutIssue(
                code="DESIGN_SYSTEM_MISMATCH",
                path="$.typography_constraints.design_system_id",
                message=f"expected {DESIGN_SYSTEM_ID!r}",
            )
        )
    if constraints["design_system_version"] != DESIGN_SYSTEM_VERSION:
        issues.append(
            LayoutIssue(
                code="DESIGN_SYSTEM_MISMATCH",
                path="$.typography_constraints.design_system_version",
                message=f"expected {DESIGN_SYSTEM_VERSION!r}",
            )
        )
    if constraints["font_roles"] != design_system_snapshot()["font_roles"]:
        issues.append(
            LayoutIssue(
                code="DESIGN_SYSTEM_MISMATCH",
                path="$.typography_constraints.font_roles",
                message="font role snapshot differs from the code design system",
            )
        )
    return issues


def _mapping_issues(
    layout: Mapping[str, Any],
    poster_spec: Mapping[str, Any],
    poster_content: Mapping[str, Any],
    poster_assets: Mapping[str, Any],
    template: Template,
) -> list[LayoutIssue]:
    issues: list[LayoutIssue] = []
    typography_constraints = cast(
        Mapping[str, Any],
        layout["typography_constraints"],
    )
    if (
        abs(
            float(typography_constraints["max_text_measure_width"])
            - template.component_constraints.text.max_text_measure_width
        )
        > EPSILON
    ):
        issues.append(
            LayoutIssue(
                code="TEXT_MEASURE_CONSTRAINT_MISMATCH",
                path="$.typography_constraints.max_text_measure_width",
                message="layout measure limit differs from the template",
            )
        )
    expected_model = _geometry_model(
        poster_spec,
        poster_content,
        poster_assets,
        template,
    )
    actual_regions = {
        cast(str, region["id"]): region
        for region in cast(list[Mapping[str, Any]], layout["regions"])
    }
    for region_id, expected_box in expected_model.region_boxes.items():
        actual = actual_regions.get(region_id)
        if actual is None or not _same_geometry(actual, expected_box):
            issues.append(
                LayoutIssue(
                    code="TEMPLATE_GEOMETRY",
                    path=f"$.regions.{region_id}",
                    message="region geometry differs from template allocation",
                )
            )

    actual_sections = {
        cast(str, section["id"]): section
        for section in cast(list[Mapping[str, Any]], layout["sections"])
    }
    for section_id, allocation in expected_model.section_allocations.items():
        actual = actual_sections.get(section_id)
        metrics = expected_model.section_metrics[section_id]
        if actual is None:
            issues.append(
                LayoutIssue(
                    code="SECTION_COVERAGE",
                    path="$.sections",
                    message=f"missing section {section_id!r}",
                )
            )
            continue
        if (
            not _same_geometry(actual, allocation.box)
            or actual["region_ids"] != list(allocation.region_ids)
            or actual["resolved_span"] != allocation.resolved_span
            or any(
                abs(float(actual[field]) - float(metrics[field])) > 1e-5
                for field in (
                    "allocated_area",
                    "estimated_content_area",
                    "estimated_occupancy_ratio",
                )
            )
        ):
            issues.append(
                LayoutIssue(
                    code="SECTION_MAPPING",
                    path=f"$.sections.{section_id}",
                    message="section geometry or occupancy differs from inputs",
                )
            )

    actual_visuals = {
        cast(str, visual["source_id"]): visual
        for visual in cast(
            list[Mapping[str, Any]],
            layout["visual_elements"],
        )
    }
    for expected in expected_model.visual_geometry:
        source_id = cast(str, expected["source_id"])
        if actual_visuals.get(source_id) != expected:
            issues.append(
                LayoutIssue(
                    code="VISUAL_MAPPING",
                    path=f"$.visual_elements.{source_id}",
                    message=(
                        "visual geometry or asset/aspect metadata differs "
                        "from deterministic allocation"
                    ),
                )
            )
    actual_texts = {
        cast(str, text["id"]): text
        for text in cast(list[Mapping[str, Any]], layout["text_regions"])
    }
    for expected in expected_model.text_geometry:
        text_id = cast(str, expected["id"])
        if actual_texts.get(text_id) != expected:
            issues.append(
                LayoutIssue(
                    code="TEXT_MAPPING",
                    path=f"$.text_regions.{text_id}",
                    message="text region differs from deterministic allocation",
                )
            )
    return issues


def validate_layout_document(
    layout: Any,
    *,
    poster_spec: Mapping[str, Any] | None = None,
    poster_content: Mapping[str, Any] | None = None,
    poster_assets: Mapping[str, Any] | None = None,
    template: Template | None = None,
    schema_path: str | Path = DEFAULT_LAYOUT_SCHEMA_PATH,
) -> tuple[LayoutIssue, ...]:
    """Validate layout structure, geometry, fitting, and optional input mapping."""
    issues = _schema_issues(
        layout,
        _layout_schema(schema_path),
        code="LAYOUT_SCHEMA",
    )
    if issues or not isinstance(layout, Mapping):
        return tuple(issues)
    document = cast(Mapping[str, Any], layout)
    issues.extend(_geometry_issues(document))
    issues.extend(_typography_constraint_issues(document))
    provided = (
        poster_spec is not None,
        poster_content is not None,
        poster_assets is not None,
        template is not None,
    )
    if any(provided) and not all(provided):
        issues.append(
            LayoutIssue(
                code="INCOMPLETE_VALIDATION_CONTEXT",
                path="$",
                message=(
                    "poster_spec, poster_content, poster_assets, and template "
                    "must be supplied together for mapping validation"
                ),
            )
        )
    elif all(provided):
        issues.extend(
            _mapping_issues(
                document,
                cast(Mapping[str, Any], poster_spec),
                cast(Mapping[str, Any], poster_content),
                cast(Mapping[str, Any], poster_assets),
                cast(Template, template),
            )
        )
    return tuple(issues)


def compute_layout(
    poster_spec: Mapping[str, Any],
    poster_content: Mapping[str, Any],
    poster_assets: Mapping[str, Any],
    template: Template,
    *,
    poster_spec_path: str | Path | None = None,
    poster_content_path: str | Path | None = None,
    poster_assets_path: str | Path | None = None,
    poster_spec_sha256: str | None = None,
    poster_content_sha256: str | None = None,
    poster_assets_sha256: str | None = None,
    template_sha256: str | None = None,
    generated_at: str | None = None,
    skill_version: str = "1.0.0",
    layout_schema_path: str | Path = DEFAULT_LAYOUT_SCHEMA_PATH,
) -> dict[str, Any]:
    """Compute validated layout geometry without modifying any input."""
    input_issues = validate_layout_inputs(
        poster_spec,
        poster_content,
        poster_assets,
        template,
        poster_spec_path=poster_spec_path,
        poster_content_path=poster_content_path,
        poster_assets_path=poster_assets_path,
        poster_spec_sha256=poster_spec_sha256,
        poster_content_sha256=poster_content_sha256,
    )
    if input_issues:
        raise LayoutInputError(input_issues)
    model = _geometry_model(
        poster_spec,
        poster_content,
        poster_assets,
        template,
    )
    layout_spec = cast(Mapping[str, Any], poster_spec["layout"])
    sections = cast(list[Mapping[str, Any]], layout_spec["sections"])
    section_by_id = {
        cast(str, section["id"]): section for section in sections
    }
    reading_order = cast(list[str], layout_spec["reading_order"])
    reading_rank = {
        section_id: index + 1
        for index, section_id in enumerate(reading_order)
    }

    source_spec_path = (
        Path(poster_spec_path).expanduser().resolve()
        if poster_spec_path is not None
        else Path("poster_spec.json")
    )
    source_content_path = (
        Path(poster_content_path).expanduser().resolve()
        if poster_content_path is not None
        else Path("poster_content.json")
    )
    source_assets_path = (
        Path(poster_assets_path).expanduser().resolve()
        if poster_assets_path is not None
        else Path("poster_assets.json")
    )
    source_template_path = template.source_path
    resolved_template_hash = (
        template_sha256
        if template_sha256 is not None
        else file_sha256(source_template_path)
        if source_template_path.is_file()
        else "0" * 64
    )
    result: dict[str, Any] = {
        "artifact_type": "paper2poster.layout",
        "schema_version": LAYOUT_SCHEMA_VERSION,
        "document_id": poster_spec["document_id"],
        "source": {
            "poster_spec_path": _source_label(source_spec_path),
            "poster_spec_sha256": (
                poster_spec_sha256 or _canonical_sha256(poster_spec)
            ),
            "poster_spec_schema_version": poster_spec["schema_version"],
            "poster_content_path": _source_label(source_content_path),
            "poster_content_sha256": (
                poster_content_sha256 or _canonical_sha256(poster_content)
            ),
            "poster_content_schema_version": poster_content["schema_version"],
            "poster_assets_path": _source_label(source_assets_path),
            "poster_assets_sha256": (
                poster_assets_sha256 or _canonical_sha256(poster_assets)
            ),
            "poster_assets_schema_version": poster_assets["schema_version"],
            "template_path": _source_label(source_template_path),
            "template_sha256": resolved_template_hash,
            "template_schema_version": template.schema_version,
            "template_id": template.template_id,
            "template_version": template.template_version,
        },
        "provenance": {
            "method": "deterministic_geometry",
            "module": "poster_layout_engine",
            "skill": "paper2poster",
            "skill_version": skill_version,
            "generated_at": generated_at or _utc_now(),
        },
        "layout_type": layout_spec["type"],
        "coordinate_system": {
            "origin": "top_left",
            "unit": template.canvas.unit,
        },
        "typography_constraints": {
            "design_system_id": DESIGN_SYSTEM_ID,
            "design_system_version": DESIGN_SYSTEM_VERSION,
            "max_text_measure_width": (
                template.component_constraints.text.max_text_measure_width
            ),
            "font_roles": design_system_snapshot()["font_roles"],
        },
        "canvas": {
            "x": 0,
            "y": 0,
            "width": template.canvas.width,
            "height": template.canvas.height,
            "unit": template.canvas.unit,
            "orientation": template.canvas.orientation,
        },
        "regions": [
            {
                "id": region.id,
                "role": region.role,
                "layout_positions": list(region.accepts_positions),
                **model.region_boxes[region.id].to_geometry(),
            }
            for region in template.regions
        ],
        "sections": [
            {
                "id": section_id,
                "region_id": template.region_for_layout_position(
                    cast(str, section_by_id[section_id]["position"])
                ).id,
                "region_ids": list(
                    model.section_allocations[section_id].region_ids
                ),
                "resolved_span": (
                    model.section_allocations[section_id].resolved_span
                ),
                "position": section_by_id[section_id]["position"],
                "priority": section_by_id[section_id]["priority"],
                "space_weight": section_by_id[section_id]["space_weight"],
                "composition": section_by_id[section_id]["composition"],
                "visual_text_relation": section_by_id[section_id][
                    "visual_text_relation"
                ],
                "density_target": section_by_id[section_id]["density_target"],
                "allow_span": section_by_id[section_id]["allow_span"],
                "reading_order_index": reading_rank[section_id],
                **model.section_allocations[section_id].box.to_geometry(),
                **model.section_metrics[section_id],
            }
            for section_id in reading_order
        ],
        "visual_elements": list(model.visual_geometry),
        "text_regions": list(model.text_geometry),
        "quality": {
            "status": "complete",
            "constraints": {
                "in_bounds": True,
                "no_overlaps": True,
                "template_rules_satisfied": True,
                "asset_metadata_consistent": True,
                "composition_feasible": True,
                "visual_coverage_satisfied": True,
                "hero_rules_satisfied": True,
                "content_occupancy_estimated": True,
                "overflow": False,
            },
            "checked_counts": {
                "regions": len(template.regions),
                "sections": len(sections),
                "visual_elements": len(model.visual_geometry),
                "text_regions": len(model.text_geometry),
            },
            "warnings": list(model.warnings),
        },
    }
    result_issues = validate_layout_document(
        result,
        poster_spec=poster_spec,
        poster_content=poster_content,
        poster_assets=poster_assets,
        template=template,
        schema_path=layout_schema_path,
    )
    if result_issues:
        raise LayoutConstraintError(result_issues)
    return result


def build_layout(
    poster_spec_path: str | Path,
    poster_content_path: str | Path,
    poster_assets_path: str | Path,
    template_path: str | Path,
    *,
    output_path: str | Path | None = None,
    validation_report_path: str | Path | None = None,
    layout_schema_path: str | Path = DEFAULT_LAYOUT_SCHEMA_PATH,
    skill_version: str = "1.0.0",
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Load four inputs, compute layout.json, and publish it atomically."""
    resolved_spec_path = Path(poster_spec_path).expanduser().resolve()
    resolved_content_path = Path(poster_content_path).expanduser().resolve()
    resolved_assets_path = Path(poster_assets_path).expanduser().resolve()
    resolved_template_path = Path(template_path).expanduser().resolve()
    poster_spec = load_json_object(resolved_spec_path)
    poster_content = load_json_object(resolved_content_path)
    poster_assets = load_json_object(resolved_assets_path)
    template = load_template(resolved_template_path)
    layout = compute_layout(
        poster_spec,
        poster_content,
        poster_assets,
        template,
        poster_spec_path=resolved_spec_path,
        poster_content_path=resolved_content_path,
        poster_assets_path=resolved_assets_path,
        poster_spec_sha256=file_sha256(resolved_spec_path),
        poster_content_sha256=file_sha256(resolved_content_path),
        poster_assets_sha256=file_sha256(resolved_assets_path),
        template_sha256=file_sha256(resolved_template_path),
        layout_schema_path=layout_schema_path,
        skill_version=skill_version,
    )
    resolved_output_path = (
        Path(output_path).expanduser().resolve()
        if output_path is not None
        else resolved_spec_path.with_name("layout.json")
    )
    report: dict[str, Any] = {
        "valid": True,
        "schema_version": LAYOUT_SCHEMA_VERSION,
        "layout_path": resolved_output_path.name,
        "errors": [],
        "warnings": list(layout["quality"]["warnings"]),
        "checks": dict(layout["quality"]["constraints"]),
    }
    write_json_atomic(resolved_output_path, layout)
    resolved_report_path = (
        Path(validation_report_path).expanduser().resolve()
        if validation_report_path is not None
        else resolved_output_path.with_name("layout_validation_report.json")
    )
    write_json_atomic(resolved_report_path, report)
    return layout, report


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Calculate aspect-aware, composition-aware Module 4 geometry from "
            "poster_spec.json, poster_content.json, poster_assets.json, and "
            "template.json. No model or renderer is called."
        )
    )
    parser.add_argument("poster_spec", type=Path)
    parser.add_argument("poster_content", type=Path)
    parser.add_argument("poster_assets", type=Path)
    parser.add_argument("template", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--validation-report", type=Path)
    parser.add_argument(
        "--layout-schema",
        type=Path,
        default=DEFAULT_LAYOUT_SCHEMA_PATH,
    )
    parser.add_argument("--skill-version", default="1.0.0")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_argument_parser().parse_args(argv)
    try:
        layout, report = build_layout(
            args.poster_spec,
            args.poster_content,
            args.poster_assets,
            args.template,
            output_path=args.output,
            validation_report_path=args.validation_report,
            layout_schema_path=args.layout_schema,
            skill_version=args.skill_version,
        )
    except LayoutError as exc:
        raise SystemExit(str(exc)) from exc
    print(
        json.dumps(
            {
                "valid": report["valid"],
                "layout_type": layout["layout_type"],
                "sections": len(layout["sections"]),
                "visual_elements": len(layout["visual_elements"]),
                "warnings": len(layout["quality"]["warnings"]),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
