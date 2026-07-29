"""Load validated developer-provided templates for the Module 4 Layout Engine.

Templates describe canvas tracks, reusable regions, spacing, constraints, and
visual preferences. They never contain paper content, final geometry, drawing
commands, or SVG.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
import json
import math
from pathlib import Path
import sys
from typing import Any, cast


MODULE4_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = MODULE4_ROOT.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module4.design_system import font_role  # noqa: E402


DEFAULT_TEMPLATES_DIR = MODULE4_ROOT / "templates"
DEFAULT_SCHEMA_PATH = MODULE4_ROOT / "schemas" / "template.schema.json"
LAYOUT_POSITIONS = {
    "three_column": frozenset({"column_1", "column_2", "column_3"}),
    "two_column": frozenset({"column_1", "column_2"}),
    "central_method": frozenset(
        {
            "left_support",
            "center_focus",
            "right_support",
            "bottom_evidence",
        }
    ),
    "story_flow": frozenset({"flow_start", "flow_middle", "flow_end"}),
}


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    """One JSON Schema or cross-field template validation issue."""

    code: str
    path: str
    message: str


class TemplateError(RuntimeError):
    """Base error for Module 4 template operations."""


class TemplateLoadError(TemplateError):
    """Raised when a template or schema file cannot be read."""


class TemplateValidationError(TemplateError):
    """Raised when template JSON violates its contract."""

    def __init__(
        self,
        source_path: str | Path,
        issues: Iterable[ValidationIssue],
    ) -> None:
        self.source_path = Path(source_path).expanduser().resolve()
        self.issues = tuple(issues)
        details = "\n".join(
            f"- {issue.path}: {issue.message}" for issue in self.issues[:20]
        )
        if len(self.issues) > 20:
            details += f"\n- ... {len(self.issues) - 20} more error(s)"
        super().__init__(f"Invalid template '{self.source_path}':\n{details}")


class TemplateSelectionError(TemplateError):
    """Raised when layout_type cannot select exactly one template."""


@dataclass(frozen=True, slots=True)
class Canvas:
    width: float
    height: float
    unit: str
    orientation: str


@dataclass(frozen=True, slots=True)
class BoxSpacing:
    top: float
    right: float
    bottom: float
    left: float


@dataclass(frozen=True, slots=True)
class SectionGapLevels:
    small: float
    medium: float
    large: float

    def for_level(self, level: str) -> float:
        """Return the developer-defined gap for a Module 3 gap level."""
        if level not in {"small", "medium", "large"}:
            raise KeyError(f"Unknown section gap level: {level!r}")
        return float(getattr(self, level))


@dataclass(frozen=True, slots=True)
class Spacing:
    page_margin: BoxSpacing
    band_gap: float
    region_gap: float
    element_gap: float
    section_padding: float
    section_gap_levels: SectionGapLevels


@dataclass(frozen=True, slots=True)
class TemplateMetadata:
    display_name: str
    description: str
    recommended_usage: tuple[str, ...]
    visual_style_tag: str


@dataclass(frozen=True, slots=True)
class TemplateCompatibility:
    poster_spec_schema_version: str
    layout_type: str


@dataclass(frozen=True, slots=True)
class Flow:
    direction: str
    horizontal_alignment: str
    vertical_alignment: str


@dataclass(frozen=True, slots=True)
class RegionConstraints:
    max_sections: int
    min_section_extent: float
    supported_compositions: frozenset[str]
    allowed_span: frozenset[int]


@dataclass(frozen=True, slots=True)
class RegionPreferences:
    emphasis: str
    preferred_visual_forms: tuple[str, ...]
    allow_connector: bool
    supported_node_kinds: frozenset[str]


@dataclass(frozen=True, slots=True)
class Region:
    id: str
    role: str
    track_weight: float
    accepts_positions: tuple[str, ...]
    flow: Flow
    allowed_components: frozenset[str]
    constraints: RegionConstraints | None
    preferences: RegionPreferences

    def accepts(self, layout_position: str) -> bool:
        return layout_position in self.accepts_positions


@dataclass(frozen=True, slots=True)
class Band:
    id: str
    track_weight: float
    axis: str
    region_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SpanGroup:
    id: str
    region_ids: tuple[str, ...]
    allowed_span: int


@dataclass(frozen=True, slots=True)
class Topology:
    kind: str
    reading_axis: str
    connector_policy: str
    span_groups: tuple[SpanGroup, ...]


@dataclass(frozen=True, slots=True)
class TemplateLayout:
    root_axis: str
    topology: Topology
    bands: tuple[Band, ...]


@dataclass(frozen=True, slots=True)
class TitleConstraints:
    max_lines: int
    overflow_policy: str


@dataclass(frozen=True, slots=True)
class TextConstraints:
    min_height: float
    supported_density: frozenset[str]
    min_body_font_size_pt: float
    max_text_measure_width: float


@dataclass(frozen=True, slots=True)
class SizeLevelFractions:
    small: float
    medium: float
    large: float
    hero: float

    def for_level(self, level: str) -> float:
        """Return the template fraction for a Module 3 visual size level."""
        if level not in {"small", "medium", "large", "hero"}:
            raise KeyError(f"Unknown visual size level: {level!r}")
        return float(getattr(self, level))


@dataclass(frozen=True, slots=True)
class VisualConstraints:
    size_level_fractions: SizeLevelFractions
    caption_fraction: float
    min_visual_extent: float
    min_caption_extent: float
    min_caption_font_size_pt: float
    preferred_visual_aspect_ratio_min: float
    preferred_visual_aspect_ratio_max: float
    min_effective_image_coverage: float
    min_focal_visual_area_ratio: float
    supported_caption_positions: frozenset[str]
    preserve_source_aspect_ratio: bool


@dataclass(frozen=True, slots=True)
class ComponentConstraints:
    title: TitleConstraints
    text: TextConstraints
    visual: VisualConstraints


@dataclass(frozen=True, slots=True)
class Template:
    """Immutable template interface exposed to the Layout Engine."""

    schema_version: str
    template_id: str
    template_version: str
    metadata: TemplateMetadata
    compatibility: TemplateCompatibility
    canvas: Canvas
    spacing: Spacing
    layout: TemplateLayout
    regions: tuple[Region, ...]
    component_constraints: ComponentConstraints
    source_path: Path

    def supports(self, layout_type: str) -> bool:
        """Return whether this template is compatible with layout_type."""
        return self.compatibility.layout_type == layout_type

    def region(self, region_id: str) -> Region:
        """Return a region by its developer-authored ID."""
        for region in self.regions:
            if region.id == region_id:
                return region
        raise KeyError(
            f"Template {self.template_id!r} has no region {region_id!r}"
        )

    def region_for_layout_position(self, layout_position: str) -> Region:
        """Resolve a Module 3 abstract position without computing geometry."""
        matches = [
            region for region in self.regions if region.accepts(layout_position)
        ]
        if len(matches) != 1:
            raise KeyError(
                f"Template {self.template_id!r} maps layout position "
                f"{layout_position!r} to {len(matches)} regions"
            )
        return matches[0]

    @property
    def content_regions(self) -> tuple[Region, ...]:
        return tuple(region for region in self.regions if region.role == "content")


def _read_json(path: str | Path, *, label: str) -> Any:
    source = Path(path).expanduser().resolve()
    try:
        return json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise TemplateLoadError(f"Cannot read {label} '{source}': {exc}") from exc


def _load_schema(path: str | Path) -> dict[str, Any]:
    schema_path = Path(path).expanduser().resolve()
    value = _read_json(schema_path, label="template schema")
    if not isinstance(value, dict):
        raise TemplateLoadError(
            f"Template schema root must be an object: {schema_path}"
        )
    try:
        from jsonschema import Draft202012Validator
        from jsonschema.exceptions import SchemaError
    except ImportError as exc:
        raise TemplateLoadError(
            "jsonschema is not installed. Install requirements.txt."
        ) from exc
    try:
        Draft202012Validator.check_schema(value)
    except SchemaError as exc:
        raise TemplateLoadError(
            f"Invalid Draft 2020-12 template schema '{schema_path}': "
            f"{exc.message}"
        ) from exc
    return value


def _json_path(parts: Iterable[Any]) -> str:
    return "$" + "".join(
        f"[{part}]" if isinstance(part, int) else f".{part}"
        for part in parts
    )


def _schema_issues(
    value: Any,
    schema: Mapping[str, Any],
) -> list[ValidationIssue]:
    try:
        from jsonschema import Draft202012Validator, FormatChecker
    except ImportError as exc:
        raise TemplateLoadError(
            "jsonschema is not installed. Install requirements.txt."
        ) from exc

    validator = Draft202012Validator(
        schema,
        format_checker=FormatChecker(),
    )
    errors = sorted(
        validator.iter_errors(value),
        key=lambda error: tuple(str(part) for part in error.absolute_path),
    )
    return [
        ValidationIssue(
            code="JSON_SCHEMA",
            path=_json_path(error.absolute_path),
            message=error.message,
        )
        for error in errors
    ]


def _duplicate_values(values: Iterable[str]) -> list[str]:
    counts = Counter(values)
    return sorted(value for value, count in counts.items() if count > 1)


def _finite_number_issues(value: Any, path: str = "$") -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    if isinstance(value, bool):
        return issues
    if isinstance(value, (int, float)):
        if not math.isfinite(float(value)):
            issues.append(
                ValidationIssue(
                    code="NON_FINITE_NUMBER",
                    path=path,
                    message="template numeric values must be finite",
                )
            )
        return issues
    if isinstance(value, Mapping):
        for key, child in value.items():
            issues.extend(_finite_number_issues(child, f"{path}.{key}"))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            issues.extend(_finite_number_issues(child, f"{path}[{index}]"))
    return issues


def _semantic_issues(value: Mapping[str, Any]) -> list[ValidationIssue]:
    issues = _finite_number_issues(value)
    canvas = cast(Mapping[str, Any], value["canvas"])
    width = float(canvas["width"])
    height = float(canvas["height"])
    orientation = cast(str, canvas["orientation"])
    if orientation == "landscape" and width <= height:
        issues.append(
            ValidationIssue(
                code="CANVAS_ORIENTATION_MISMATCH",
                path="$.canvas.orientation",
                message="landscape canvas requires width greater than height",
            )
        )
    if orientation == "portrait" and height <= width:
        issues.append(
            ValidationIssue(
                code="CANVAS_ORIENTATION_MISMATCH",
                path="$.canvas.orientation",
                message="portrait canvas requires height greater than width",
            )
        )

    spacing = cast(Mapping[str, Any], value["spacing"])
    margin = cast(Mapping[str, Any], spacing["page_margin"])
    inner_width = width - float(margin["left"]) - float(margin["right"])
    inner_height = height - float(margin["top"]) - float(margin["bottom"])
    if inner_width <= 0 or inner_height <= 0:
        issues.append(
            ValidationIssue(
                code="PAGE_MARGIN_EXCEEDS_CANVAS",
                path="$.spacing.page_margin",
                message="page margins must leave positive canvas width and height",
            )
        )

    regions = cast(list[Mapping[str, Any]], value["regions"])
    region_ids = [cast(str, region["id"]) for region in regions]
    for duplicate in _duplicate_values(region_ids):
        issues.append(
            ValidationIssue(
                code="DUPLICATE_REGION_ID",
                path="$.regions",
                message=f"region id {duplicate!r} is declared more than once",
            )
        )

    layout = cast(Mapping[str, Any], value["layout"])
    topology = cast(Mapping[str, Any], layout["topology"])
    bands = cast(list[Mapping[str, Any]], layout["bands"])
    band_ids = [cast(str, band["id"]) for band in bands]
    for duplicate in _duplicate_values(band_ids):
        issues.append(
            ValidationIssue(
                code="DUPLICATE_BAND_ID",
                path="$.layout.bands",
                message=f"band id {duplicate!r} is declared more than once",
            )
        )

    assigned_region_ids: list[str] = []
    region_to_band: dict[str, str] = {}
    known_region_ids = set(region_ids)
    for index, band in enumerate(bands):
        for region_id in cast(list[str], band["region_ids"]):
            assigned_region_ids.append(region_id)
            region_to_band[region_id] = cast(str, band["id"])
            if region_id not in known_region_ids:
                issues.append(
                    ValidationIssue(
                        code="UNKNOWN_BAND_REGION",
                        path=f"$.layout.bands[{index}].region_ids",
                        message=f"band references unknown region {region_id!r}",
                    )
                )
    for duplicate in _duplicate_values(assigned_region_ids):
        issues.append(
            ValidationIssue(
                code="REGION_ASSIGNED_MULTIPLE_BANDS",
                path="$.layout.bands",
                message=f"region {duplicate!r} is assigned to multiple bands",
            )
        )
    for missing in sorted(known_region_ids - set(assigned_region_ids)):
        issues.append(
            ValidationIssue(
                code="UNASSIGNED_REGION",
                path="$.layout.bands",
                message=f"region {missing!r} is not assigned to a band",
            )
        )

    position_to_region_ids: dict[str, list[str]] = {}
    for index, region in enumerate(regions):
        role = cast(str, region["role"])
        positions = cast(list[str], region["accepts_positions"])
        constraints = region.get("constraints")
        if role == "content":
            if not positions:
                issues.append(
                    ValidationIssue(
                        code="CONTENT_REGION_WITHOUT_POSITION",
                        path=f"$.regions[{index}].accepts_positions",
                        message="content region must accept at least one position",
                    )
                )
            if constraints is None:
                issues.append(
                    ValidationIssue(
                        code="CONTENT_REGION_WITHOUT_CONSTRAINTS",
                        path=f"$.regions[{index}]",
                        message="content region must declare constraints",
                    )
                )
            else:
                allowed_span = set(
                    cast(
                        list[int],
                        cast(Mapping[str, Any], constraints)[
                            "allowed_span"
                        ],
                    )
                )
                if 1 not in allowed_span:
                    issues.append(
                        ValidationIssue(
                            code="REGION_MISSING_SINGLE_SPAN",
                            path=(
                                f"$.regions[{index}].constraints."
                                "allowed_span"
                            ),
                            message=(
                                "every content region must support span 1"
                            ),
                        )
                    )
            required_components = {"section", "text"}
            missing_components = required_components - set(
                cast(list[str], region["allowed_components"])
            )
            if missing_components:
                issues.append(
                    ValidationIssue(
                        code="CONTENT_REGION_COMPONENTS",
                        path=f"$.regions[{index}].allowed_components",
                        message=(
                            "content region must allow component(s): "
                            + ", ".join(sorted(missing_components))
                        ),
                    )
                )
        elif positions:
            issues.append(
                ValidationIssue(
                    code="NON_CONTENT_REGION_ACCEPTS_POSITION",
                    path=f"$.regions[{index}].accepts_positions",
                    message="header/footer regions cannot accept layout positions",
                )
            )
        elif cast(
            list[str],
            cast(Mapping[str, Any], region["preferences"])[
                "supported_node_kinds"
            ],
        ):
            issues.append(
                ValidationIssue(
                    code="NON_CONTENT_REGION_NODE_KINDS",
                    path=(
                        f"$.regions[{index}].preferences."
                        "supported_node_kinds"
                    ),
                    message=(
                        "header/footer regions cannot declare story node kinds"
                    ),
                )
            )
        for position in positions:
            position_to_region_ids.setdefault(position, []).append(
                cast(str, region["id"])
            )

    compatibility = cast(Mapping[str, Any], value["compatibility"])
    layout_type = cast(str, compatibility["layout_type"])
    topology_kind = cast(str, topology["kind"])
    expected_topology_kinds = {
        "three_column": {"asymmetric_columns"},
        "two_column": {"asymmetric_columns"},
        "central_method": {"focal_center"},
        "story_flow": {
            "horizontal_story_path",
            "alternating_story_nodes",
        },
    }
    if topology_kind not in expected_topology_kinds[layout_type]:
        issues.append(
            ValidationIssue(
                code="TOPOLOGY_LAYOUT_MISMATCH",
                path="$.layout.topology.kind",
                message=(
                    f"layout_type {layout_type!r} does not support topology "
                    f"{topology_kind!r}"
                ),
            )
        )
    required_positions = LAYOUT_POSITIONS[layout_type]
    mapped_positions = set(position_to_region_ids)
    missing_positions = required_positions - mapped_positions
    unexpected_positions = mapped_positions - required_positions
    if missing_positions:
        issues.append(
            ValidationIssue(
                code="LAYOUT_POSITION_COVERAGE",
                path="$.regions",
                message=(
                    f"layout_type {layout_type!r} requires position(s): "
                    f"{', '.join(sorted(missing_positions))}"
                ),
            )
        )
    if unexpected_positions:
        issues.append(
            ValidationIssue(
                code="UNEXPECTED_LAYOUT_POSITION",
                path="$.regions",
                message=(
                    f"layout_type {layout_type!r} does not use position(s): "
                    f"{', '.join(sorted(unexpected_positions))}"
                ),
            )
        )
    for position, mapped_regions in sorted(position_to_region_ids.items()):
        if len(mapped_regions) > 1:
            issues.append(
                ValidationIssue(
                    code="DUPLICATE_LAYOUT_POSITION",
                    path="$.regions",
                    message=(
                        f"layout position {position!r} is mapped by regions: "
                        f"{', '.join(mapped_regions)}"
                    ),
                )
            )

    span_groups = cast(
        list[Mapping[str, Any]],
        topology["span_groups"],
    )
    span_group_ids = [
        cast(str, group["id"]) for group in span_groups
    ]
    for duplicate in _duplicate_values(span_group_ids):
        issues.append(
            ValidationIssue(
                code="DUPLICATE_SPAN_GROUP_ID",
                path="$.layout.topology.span_groups",
                message=f"span group id {duplicate!r} is not unique",
            )
        )
    regions_with_declared_span: set[str] = set()
    region_by_id = {
        cast(str, region["id"]): region for region in regions
    }
    for index, group in enumerate(span_groups):
        group_regions = cast(list[str], group["region_ids"])
        allowed_span = cast(int, group["allowed_span"])
        if len(group_regions) != allowed_span:
            issues.append(
                ValidationIssue(
                    code="SPAN_GROUP_SIZE_MISMATCH",
                    path=(
                        f"$.layout.topology.span_groups[{index}]."
                        "allowed_span"
                    ),
                    message=(
                        "allowed_span must equal the number of grouped regions"
                    ),
                )
            )
        unknown_regions = set(group_regions) - known_region_ids
        if unknown_regions:
            issues.append(
                ValidationIssue(
                    code="UNKNOWN_SPAN_GROUP_REGION",
                    path=(
                        f"$.layout.topology.span_groups[{index}].region_ids"
                    ),
                    message=(
                        "span group references unknown region(s): "
                        + ", ".join(sorted(unknown_regions))
                    ),
                )
            )
            continue
        group_bands = {
            region_to_band[region_id] for region_id in group_regions
        }
        if len(group_bands) != 1:
            issues.append(
                ValidationIssue(
                    code="SPAN_GROUP_CROSSES_BANDS",
                    path=(
                        f"$.layout.topology.span_groups[{index}].region_ids"
                    ),
                    message=(
                        "span groups must contain adjacent macro regions "
                        "from one band"
                    ),
                )
            )
        for region_id in group_regions:
            region = region_by_id[region_id]
            constraints = region.get("constraints")
            if (
                region["role"] != "content"
                or constraints is None
                or allowed_span
                not in cast(
                    list[int],
                    cast(Mapping[str, Any], constraints)["allowed_span"],
                )
            ):
                issues.append(
                    ValidationIssue(
                        code="SPAN_GROUP_REGION_CAPABILITY",
                        path=(
                            f"$.layout.topology.span_groups[{index}]."
                            "region_ids"
                        ),
                        message=(
                            f"region {region_id!r} does not support span "
                            f"{allowed_span}"
                        ),
                    )
                )
            regions_with_declared_span.add(region_id)
    for index, region in enumerate(regions):
        constraints = region.get("constraints")
        if constraints is None:
            continue
        wide_spans = {
            span
            for span in cast(
                list[int],
                cast(Mapping[str, Any], constraints)["allowed_span"],
            )
            if span > 1
        }
        if wide_spans and cast(str, region["id"]) not in regions_with_declared_span:
            issues.append(
                ValidationIssue(
                    code="UNROUTED_REGION_SPAN",
                    path=f"$.regions[{index}].constraints.allowed_span",
                    message=(
                        "multi-region span capability requires a topology "
                        "span_group"
                    ),
                )
            )

    connector_policy = cast(str, topology["connector_policy"])
    connector_region_count = sum(
        1
        for region in regions
        if region["role"] == "content"
        and cast(Mapping[str, Any], region["preferences"])[
            "allow_connector"
        ]
    )
    if connector_policy == "none" and connector_region_count:
        issues.append(
            ValidationIssue(
                code="CONNECTOR_POLICY_MISMATCH",
                path="$.layout.topology.connector_policy",
                message="connector policy 'none' forbids connector regions",
            )
        )
    if connector_policy == "required" and connector_region_count < 2:
        issues.append(
            ValidationIssue(
                code="CONNECTOR_POLICY_MISMATCH",
                path="$.layout.topology.connector_policy",
                message=(
                    "required connector topology needs at least two "
                    "connector-capable content regions"
                ),
            )
        )

    fractions = cast(
        Mapping[str, Any],
        cast(Mapping[str, Any], value["component_constraints"])["visual"],
    )["size_level_fractions"]
    ordered = [
        float(cast(Mapping[str, Any], fractions)[level])
        for level in ("small", "medium", "large", "hero")
    ]
    if not all(left < right for left, right in zip(ordered, ordered[1:])):
        issues.append(
            ValidationIssue(
                code="VISUAL_SIZE_LEVEL_ORDER",
                path=(
                    "$.component_constraints.visual."
                    "size_level_fractions"
                ),
                message=(
                    "size fractions must be strictly increasing: "
                    "small < medium < large < hero"
                ),
            )
        )

    component_constraints = cast(
        Mapping[str, Any],
        value["component_constraints"],
    )
    text_constraints = cast(
        Mapping[str, Any],
        component_constraints["text"],
    )
    visual_constraints = cast(
        Mapping[str, Any],
        component_constraints["visual"],
    )
    body_minimum = font_role("body").minimum_size_pt
    caption_minimum = font_role("caption").minimum_size_pt
    if (
        float(text_constraints["min_body_font_size_pt"])
        != body_minimum
    ):
        issues.append(
            ValidationIssue(
                code="DESIGN_SYSTEM_FONT_CONFLICT",
                path=(
                    "$.component_constraints.text."
                    "min_body_font_size_pt"
                ),
                message=(
                    f"template must declare the design-system body minimum "
                    f"{body_minimum:g}pt"
                ),
            )
        )
    if (
        float(visual_constraints["min_caption_font_size_pt"])
        != caption_minimum
    ):
        issues.append(
            ValidationIssue(
                code="DESIGN_SYSTEM_FONT_CONFLICT",
                path=(
                    "$.component_constraints.visual."
                    "min_caption_font_size_pt"
                ),
                message=(
                    f"template must declare the design-system caption minimum "
                    f"{caption_minimum:g}pt"
                ),
            )
        )
    if (
        float(text_constraints["max_text_measure_width"])
        > inner_width
    ):
        issues.append(
            ValidationIssue(
                code="TEXT_MEASURE_WIDTH_EXCEEDS_CANVAS",
                path=(
                    "$.component_constraints.text."
                    "max_text_measure_width"
                ),
                message=(
                    "max text measure width cannot exceed the inner canvas"
                ),
            )
        )
    if (
        float(visual_constraints["min_caption_font_size_pt"])
        > float(text_constraints["min_body_font_size_pt"])
    ):
        issues.append(
            ValidationIssue(
                code="CAPTION_FONT_EXCEEDS_BODY_FONT",
                path=(
                    "$.component_constraints.visual."
                    "min_caption_font_size_pt"
                ),
                message=(
                    "minimum caption font size cannot exceed minimum body "
                    "font size"
                ),
            )
        )
    aspect_range = cast(
        Mapping[str, Any],
        visual_constraints["preferred_visual_aspect_ratio"],
    )
    if float(aspect_range["min"]) > float(aspect_range["max"]):
        issues.append(
            ValidationIssue(
                code="VISUAL_ASPECT_RATIO_RANGE",
                path=(
                    "$.component_constraints.visual."
                    "preferred_visual_aspect_ratio"
                ),
                message="preferred aspect ratio min cannot exceed max",
            )
        )

    total_band_weight = sum(float(band["track_weight"]) for band in bands)
    focal_area_ratios: list[float] = []
    for band in bands:
        band_regions = cast(list[str], band["region_ids"])
        region_weight_total = sum(
            float(region_by_id[region_id]["track_weight"])
            for region_id in band_regions
            if region_id in region_by_id
        )
        if region_weight_total <= 0:
            continue
        for region_id in band_regions:
            region = region_by_id.get(region_id)
            if region is None:
                continue
            if (
                region["role"] == "content"
                and cast(Mapping[str, Any], region["preferences"])[
                    "emphasis"
                ]
                == "focal"
            ):
                focal_area_ratios.append(
                    float(band["track_weight"])
                    / total_band_weight
                    * float(region["track_weight"])
                    / region_weight_total
                )
    required_focal_ratio = float(
        visual_constraints["min_focal_visual_area_ratio"]
    )
    if not focal_area_ratios or max(focal_area_ratios) < required_focal_ratio:
        issues.append(
            ValidationIssue(
                code="FOCAL_VISUAL_AREA_UNAVAILABLE",
                path=(
                    "$.component_constraints.visual."
                    "min_focal_visual_area_ratio"
                ),
                message=(
                    "no focal content region has enough relative macro area "
                    "for the declared minimum"
                ),
            )
        )
    return issues


def validate_template_data(
    value: Any,
    *,
    schema_path: str | Path = DEFAULT_SCHEMA_PATH,
) -> tuple[ValidationIssue, ...]:
    """Return all JSON Schema and cross-field validation issues."""
    schema = _load_schema(schema_path)
    issues = _schema_issues(value, schema)
    if issues or not isinstance(value, Mapping):
        return tuple(issues)
    return tuple(_semantic_issues(value))


def _template_from_mapping(
    value: Mapping[str, Any],
    *,
    source_path: Path,
) -> Template:
    metadata = cast(Mapping[str, Any], value["metadata"])
    compatibility = cast(Mapping[str, Any], value["compatibility"])
    canvas = cast(Mapping[str, Any], value["canvas"])
    spacing = cast(Mapping[str, Any], value["spacing"])
    margin = cast(Mapping[str, Any], spacing["page_margin"])
    gaps = cast(Mapping[str, Any], spacing["section_gap_levels"])
    layout = cast(Mapping[str, Any], value["layout"])
    topology = cast(Mapping[str, Any], layout["topology"])
    component_constraints = cast(
        Mapping[str, Any],
        value["component_constraints"],
    )
    title = cast(Mapping[str, Any], component_constraints["title"])
    text = cast(Mapping[str, Any], component_constraints["text"])
    visual = cast(Mapping[str, Any], component_constraints["visual"])
    fractions = cast(Mapping[str, Any], visual["size_level_fractions"])
    aspect_ratio = cast(
        Mapping[str, Any],
        visual["preferred_visual_aspect_ratio"],
    )

    regions: list[Region] = []
    for raw_region in cast(list[Mapping[str, Any]], value["regions"]):
        raw_flow = cast(Mapping[str, Any], raw_region["flow"])
        raw_preferences = cast(
            Mapping[str, Any],
            raw_region["preferences"],
        )
        raw_constraints = raw_region.get("constraints")
        constraints = (
            RegionConstraints(
                max_sections=cast(
                    int,
                    cast(Mapping[str, Any], raw_constraints)["max_sections"],
                ),
                min_section_extent=float(
                    cast(Mapping[str, Any], raw_constraints)[
                        "min_section_extent"
                    ]
                ),
                supported_compositions=frozenset(
                    cast(
                        list[str],
                        cast(Mapping[str, Any], raw_constraints)[
                            "supported_compositions"
                        ],
                    )
                ),
                allowed_span=frozenset(
                    cast(
                        list[int],
                        cast(Mapping[str, Any], raw_constraints)[
                            "allowed_span"
                        ],
                    )
                ),
            )
            if raw_constraints is not None
            else None
        )
        regions.append(
            Region(
                id=cast(str, raw_region["id"]),
                role=cast(str, raw_region["role"]),
                track_weight=float(raw_region["track_weight"]),
                accepts_positions=tuple(
                    cast(list[str], raw_region["accepts_positions"])
                ),
                flow=Flow(
                    direction=cast(str, raw_flow["direction"]),
                    horizontal_alignment=cast(
                        str,
                        raw_flow["horizontal_alignment"],
                    ),
                    vertical_alignment=cast(
                        str,
                        raw_flow["vertical_alignment"],
                    ),
                ),
                allowed_components=frozenset(
                    cast(list[str], raw_region["allowed_components"])
                ),
                constraints=constraints,
                preferences=RegionPreferences(
                    emphasis=cast(str, raw_preferences["emphasis"]),
                    preferred_visual_forms=tuple(
                        cast(
                            list[str],
                            raw_preferences["preferred_visual_forms"],
                        )
                    ),
                    allow_connector=cast(
                        bool,
                        raw_preferences["allow_connector"],
                    ),
                    supported_node_kinds=frozenset(
                        cast(
                            list[str],
                            raw_preferences["supported_node_kinds"],
                        )
                    ),
                ),
            )
        )

    return Template(
        schema_version=cast(str, value["schema_version"]),
        template_id=cast(str, value["template_id"]),
        template_version=cast(str, value["template_version"]),
        metadata=TemplateMetadata(
            display_name=cast(str, metadata["display_name"]),
            description=cast(str, metadata["description"]),
            recommended_usage=tuple(
                cast(list[str], metadata["recommended_usage"])
            ),
            visual_style_tag=cast(str, metadata["visual_style_tag"]),
        ),
        compatibility=TemplateCompatibility(
            poster_spec_schema_version=cast(
                str,
                compatibility["poster_spec_schema_version"],
            ),
            layout_type=cast(str, compatibility["layout_type"]),
        ),
        canvas=Canvas(
            width=float(canvas["width"]),
            height=float(canvas["height"]),
            unit=cast(str, canvas["unit"]),
            orientation=cast(str, canvas["orientation"]),
        ),
        spacing=Spacing(
            page_margin=BoxSpacing(
                top=float(margin["top"]),
                right=float(margin["right"]),
                bottom=float(margin["bottom"]),
                left=float(margin["left"]),
            ),
            band_gap=float(spacing["band_gap"]),
            region_gap=float(spacing["region_gap"]),
            element_gap=float(spacing["element_gap"]),
            section_padding=float(spacing["section_padding"]),
            section_gap_levels=SectionGapLevels(
                small=float(gaps["small"]),
                medium=float(gaps["medium"]),
                large=float(gaps["large"]),
            ),
        ),
        layout=TemplateLayout(
            root_axis=cast(str, layout["root_axis"]),
            topology=Topology(
                kind=cast(str, topology["kind"]),
                reading_axis=cast(str, topology["reading_axis"]),
                connector_policy=cast(
                    str,
                    topology["connector_policy"],
                ),
                span_groups=tuple(
                    SpanGroup(
                        id=cast(str, group["id"]),
                        region_ids=tuple(
                            cast(list[str], group["region_ids"])
                        ),
                        allowed_span=cast(int, group["allowed_span"]),
                    )
                    for group in cast(
                        list[Mapping[str, Any]],
                        topology["span_groups"],
                    )
                ),
            ),
            bands=tuple(
                Band(
                    id=cast(str, band["id"]),
                    track_weight=float(band["track_weight"]),
                    axis=cast(str, band["axis"]),
                    region_ids=tuple(cast(list[str], band["region_ids"])),
                )
                for band in cast(list[Mapping[str, Any]], layout["bands"])
            ),
        ),
        regions=tuple(regions),
        component_constraints=ComponentConstraints(
            title=TitleConstraints(
                max_lines=cast(int, title["max_lines"]),
                overflow_policy=cast(str, title["overflow_policy"]),
            ),
            text=TextConstraints(
                min_height=float(text["min_height"]),
                supported_density=frozenset(
                    cast(list[str], text["supported_density"])
                ),
                min_body_font_size_pt=float(
                    text["min_body_font_size_pt"]
                ),
                max_text_measure_width=float(
                    text["max_text_measure_width"]
                ),
            ),
            visual=VisualConstraints(
                size_level_fractions=SizeLevelFractions(
                    small=float(fractions["small"]),
                    medium=float(fractions["medium"]),
                    large=float(fractions["large"]),
                    hero=float(fractions["hero"]),
                ),
                caption_fraction=float(visual["caption_fraction"]),
                min_visual_extent=float(visual["min_visual_extent"]),
                min_caption_extent=float(visual["min_caption_extent"]),
                min_caption_font_size_pt=float(
                    visual["min_caption_font_size_pt"]
                ),
                preferred_visual_aspect_ratio_min=float(
                    aspect_ratio["min"]
                ),
                preferred_visual_aspect_ratio_max=float(
                    aspect_ratio["max"]
                ),
                min_effective_image_coverage=float(
                    visual["min_effective_image_coverage"]
                ),
                min_focal_visual_area_ratio=float(
                    visual["min_focal_visual_area_ratio"]
                ),
                supported_caption_positions=frozenset(
                    cast(list[str], visual["supported_caption_positions"])
                ),
                preserve_source_aspect_ratio=cast(
                    bool,
                    visual["preserve_source_aspect_ratio"],
                ),
            ),
        ),
        source_path=source_path,
    )


def load_template(
    path: str | Path,
    *,
    schema_path: str | Path = DEFAULT_SCHEMA_PATH,
) -> Template:
    """Load template.json, validate it, and return an immutable Template."""
    source_path = Path(path).expanduser().resolve()
    value = _read_json(source_path, label="template")
    issues = validate_template_data(value, schema_path=schema_path)
    if issues:
        raise TemplateValidationError(source_path, issues)
    return _template_from_mapping(
        cast(Mapping[str, Any], value),
        source_path=source_path,
    )


def review_loaded_template(template: Template) -> dict[str, Any]:
    """Return a deterministic, non-geometric topology and constraint review."""
    band_weight_total = sum(
        band.track_weight for band in template.layout.bands
    )
    bands: list[dict[str, Any]] = []
    for band in template.layout.bands:
        regions = [template.region(region_id) for region_id in band.region_ids]
        region_weight_total = sum(region.track_weight for region in regions)
        bands.append(
            {
                "id": band.id,
                "axis": band.axis,
                "relative_ratio": round(
                    band.track_weight / band_weight_total,
                    6,
                ),
                "regions": [
                    {
                        "id": region.id,
                        "role": region.role,
                        "relative_ratio": round(
                            region.track_weight / region_weight_total,
                            6,
                        ),
                        "emphasis": region.preferences.emphasis,
                    }
                    for region in regions
                ],
            }
        )

    content_regions = template.content_regions
    supported_compositions = sorted(
        {
            composition
            for region in content_regions
            if region.constraints is not None
            for composition in region.constraints.supported_compositions
        }
    )
    allowed_span = sorted(
        {
            span
            for region in content_regions
            if region.constraints is not None
            for span in region.constraints.allowed_span
        }
    )
    visual = template.component_constraints.visual
    text = template.component_constraints.text
    return {
        "valid": True,
        "schema_version": template.schema_version,
        "template_id": template.template_id,
        "template_version": template.template_version,
        "layout_type": template.compatibility.layout_type,
        "topology": {
            "kind": template.layout.topology.kind,
            "root_axis": template.layout.root_axis,
            "reading_axis": template.layout.topology.reading_axis,
            "connector_policy": template.layout.topology.connector_policy,
            "bands": bands,
            "span_groups": [
                {
                    "id": group.id,
                    "region_ids": list(group.region_ids),
                    "allowed_span": group.allowed_span,
                }
                for group in template.layout.topology.span_groups
            ],
            "focal_regions": [
                region.id
                for region in content_regions
                if region.preferences.emphasis == "focal"
            ],
            "connector_regions": [
                region.id
                for region in content_regions
                if region.preferences.allow_connector
            ],
        },
        "capabilities": {
            "supported_compositions": supported_compositions,
            "allowed_span": allowed_span,
            "supported_node_kinds": sorted(
                {
                    node_kind
                    for region in content_regions
                    for node_kind in region.preferences.supported_node_kinds
                }
            ),
        },
        "constraints": {
            "min_body_font_size_pt": text.min_body_font_size_pt,
            "min_caption_font_size_pt": visual.min_caption_font_size_pt,
            "preferred_visual_aspect_ratio": {
                "min": visual.preferred_visual_aspect_ratio_min,
                "max": visual.preferred_visual_aspect_ratio_max,
            },
            "min_effective_image_coverage": (
                visual.min_effective_image_coverage
            ),
            "max_text_measure_width": text.max_text_measure_width,
            "min_focal_visual_area_ratio": (
                visual.min_focal_visual_area_ratio
            ),
        },
    }


def review_template(
    path: str | Path,
    *,
    schema_path: str | Path = DEFAULT_SCHEMA_PATH,
) -> dict[str, Any]:
    """Load and deterministically review one template without geometry."""
    return review_loaded_template(
        load_template(path, schema_path=schema_path)
    )


def load_templates(
    directory: str | Path = DEFAULT_TEMPLATES_DIR,
    *,
    schema_path: str | Path = DEFAULT_SCHEMA_PATH,
) -> tuple[Template, ...]:
    """Load nested production templates named ``template.json``."""
    template_directory = Path(directory).expanduser().resolve()
    if not template_directory.is_dir():
        raise TemplateLoadError(
            f"Template directory does not exist: {template_directory}"
        )
    template_paths = sorted(
        path
        for path in template_directory.rglob("template.json")
        if path.is_file()
    )
    if not template_paths:
        raise TemplateSelectionError(
            f"No template.json files found in {template_directory}"
        )
    return tuple(
        load_template(path, schema_path=schema_path)
        for path in template_paths
    )


def select_template(
    layout_type: str,
    templates: Iterable[Template],
) -> Template:
    """Select exactly one template by Module 3 layout_type."""
    candidates = [
        template for template in templates if template.supports(layout_type)
    ]
    if not candidates:
        raise TemplateSelectionError(
            f"No template supports layout_type {layout_type!r}"
        )
    if len(candidates) > 1:
        names = sorted(template.template_id for template in candidates)
        raise TemplateSelectionError(
            f"Multiple templates support layout_type {layout_type!r}: "
            f"{', '.join(names)}"
        )
    return candidates[0]


def load_template_for_layout(
    layout_type: str,
    *,
    templates_dir: str | Path = DEFAULT_TEMPLATES_DIR,
    schema_path: str | Path = DEFAULT_SCHEMA_PATH,
) -> Template:
    """Load the developer template selected by Module 3 layout_type."""
    template_directory = Path(templates_dir).expanduser().resolve()
    conventional_path = template_directory / layout_type / "template.json"
    if conventional_path.is_file():
        template = load_template(
            conventional_path,
            schema_path=schema_path,
        )
        if not template.supports(layout_type):
            raise TemplateSelectionError(
                f"Template {conventional_path} declares layout_type "
                f"{template.compatibility.layout_type!r}, expected "
                f"{layout_type!r}"
            )
        return template
    return select_template(
        layout_type,
        load_templates(template_directory, schema_path=schema_path),
    )
