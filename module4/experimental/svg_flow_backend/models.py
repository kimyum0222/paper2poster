"""Immutable data objects for the experimental SVG flow backend."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "1.0.0"
RICH_SCHEMA_VERSION = "1.1.0"
PROTOCOL_VERSION = "1.0.0"
ALLOWED_CONTENT_TYPES = frozenset(
    {"text", "figure", "figure_text", "result_highlight"}
)
PLACEMENT_MODES = frozenset({"anchored", "flow"})
PRIORITY_ORDER = {
    "supporting": 0,
    "secondary": 1,
    "primary": 2,
    "hero": 3,
}


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    """One machine-readable protocol, layout, or scaffold issue."""

    code: str
    path: str
    message: str
    severity: str = "error"
    context: dict[str, Any] | None = None

    def as_dict(self) -> dict[str, Any]:
        value: dict[str, Any] = {
            "code": self.code,
            "path": self.path,
            "message": self.message,
            "severity": self.severity,
        }
        if self.context:
            value["context"] = self.context
        return value


class SVGFlowError(RuntimeError):
    """Base error for the experimental backend."""


class TemplateProtocolError(SVGFlowError):
    """Raised when SVG and manifest cannot form a valid template."""

    def __init__(self, issues: list[ValidationIssue]) -> None:
        self.issues = tuple(issues)
        details = "\n".join(
            f"- {issue.path}: {issue.message}" for issue in self.issues[:20]
        )
        super().__init__(f"Invalid SVG flow template:\n{details}")


class AssignmentError(SVGFlowError):
    """Raised when a fixed assignment is not source-grounded or compatible."""

    def __init__(self, issues: list[ValidationIssue]) -> None:
        self.issues = tuple(issues)
        details = "\n".join(
            f"- {issue.path}: {issue.message}" for issue in self.issues[:20]
        )
        super().__init__(f"Invalid slot assignment:\n{details}")


@dataclass(frozen=True, slots=True)
class Box:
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
            "x": round(self.x, 4),
            "y": round(self.y, 4),
            "width": round(self.width, 4),
            "height": round(self.height, 4),
        }


@dataclass(frozen=True, slots=True)
class TextBudget:
    min_words: int
    target_words: int
    max_words: int
    max_lines: int
    max_bullets: int
    required: bool

    def as_dict(self) -> dict[str, Any]:
        return {
            "min_words": self.min_words,
            "target_words": self.target_words,
            "max_words": self.max_words,
            "max_lines": self.max_lines,
            "max_bullets": self.max_bullets,
            "required": self.required,
        }


@dataclass(frozen=True, slots=True)
class HeightPolicy:
    min_height: float
    max_height: float
    grow_weight: float
    shrink_weight: float

    def as_dict(self, *, base_height: float) -> dict[str, float]:
        return {
            "base_height": round(base_height, 4),
            "min_height": round(self.min_height, 4),
            "max_height": round(self.max_height, 4),
            "grow_weight": round(self.grow_weight, 4),
            "shrink_weight": round(self.shrink_weight, 4),
        }


@dataclass(frozen=True, slots=True)
class FigurePolicy:
    min_readable_height: float
    max_height: float
    allow_supporting_shrink: bool

    def as_dict(self) -> dict[str, Any]:
        return {
            "min_readable_height": round(self.min_readable_height, 4),
            "max_height": round(self.max_height, 4),
            "allow_supporting_shrink": self.allow_supporting_shrink,
            "fit": "contain",
            "crop": False,
        }


@dataclass(frozen=True, slots=True)
class SurfacePolicy:
    """Template-wide surface invariant for paper content slots."""

    content_slot_fill: str
    require_opaque_content_surface: bool

    def as_dict(self) -> dict[str, Any]:
        return {
            "content_slot_fill": self.content_slot_fill,
            "require_opaque_content_surface": (
                self.require_opaque_content_surface
            ),
        }


@dataclass(frozen=True, slots=True)
class ContentPolicy:
    """Template-level rules for fitting immutable Module 3 copy."""

    require_exact_module3_text: bool
    allow_compression: bool
    fit_assigned_slots_to_content: bool
    max_internal_blank_height: float
    max_internal_blank_ratio: float

    def as_dict(self) -> dict[str, Any]:
        return {
            "require_exact_module3_text": (
                self.require_exact_module3_text
            ),
            "allow_compression": self.allow_compression,
            "fit_assigned_slots_to_content": (
                self.fit_assigned_slots_to_content
            ),
            "max_internal_blank_height": round(
                self.max_internal_blank_height, 4
            ),
            "max_internal_blank_ratio": round(
                self.max_internal_blank_ratio, 4
            ),
        }


@dataclass(frozen=True, slots=True)
class TypographyPolicy:
    """Readable experimental sizes owned by the SVG template manifest."""

    font_family: str
    section_title_size_pt: float
    section_title_font_weight: int
    section_title_alignment: str
    body_size_pt: float
    caption_size_pt: float
    header_title_size_pt: float
    header_title_font_weight: int
    header_author_min_size_pt: float
    header_author_max_size_pt: float
    header_affiliation_size_pt: float
    header_max_title_lines: int
    header_vertical_fill_min_ratio: float

    def as_dict(self) -> dict[str, Any]:
        return {
            "font_family": self.font_family,
            "section_title_size_pt": round(
                self.section_title_size_pt, 3
            ),
            "section_title_font_weight": self.section_title_font_weight,
            "section_title_alignment": self.section_title_alignment,
            "body_size_pt": round(self.body_size_pt, 3),
            "caption_size_pt": round(self.caption_size_pt, 3),
            "header_title_size_pt": round(
                self.header_title_size_pt, 3
            ),
            "header_title_font_weight": self.header_title_font_weight,
            "header_author_min_size_pt": round(
                self.header_author_min_size_pt, 3
            ),
            "header_author_max_size_pt": round(
                self.header_author_max_size_pt, 3
            ),
            "header_affiliation_size_pt": round(
                self.header_affiliation_size_pt, 3
            ),
            "header_max_title_lines": self.header_max_title_lines,
            "header_vertical_fill_min_ratio": round(
                self.header_vertical_fill_min_ratio, 4
            ),
        }


@dataclass(frozen=True, slots=True)
class Slot:
    id: str
    placement: str
    initial_box: Box
    column_id: str | None
    flow_group_id: str | None
    order: int | None
    span: int
    priority: str
    allowed_content: frozenset[str]
    allowed_content_roles: frozenset[str]
    preferred_content_roles: tuple[str, ...]
    requirement_policy: str
    collapse_when_empty: bool
    empty_height: float
    max_visuals: int
    budget: TextBudget
    height_policy: HeightPolicy
    height_policy_v2: dict[str, Any] | None
    figure_policy: FigurePolicy
    padding: float
    internal_gap: float
    svg_element_id: str

    def as_dict(self, *, rich: bool = False) -> dict[str, Any]:
        value = {
            "id": self.id,
            "placement": self.placement,
            "initial_bbox": self.initial_box.as_dict(),
            "column_id": self.column_id,
            "flow_group_id": self.flow_group_id,
            "order": self.order,
            "span": self.span,
            "priority": self.priority,
            "allowed_content": sorted(self.allowed_content),
            "max_visuals": self.max_visuals,
            "text_budget": self.budget.as_dict(),
            "height": self.height_policy.as_dict(
                base_height=self.initial_box.height
            ),
            "figure": self.figure_policy.as_dict(),
            "padding": self.padding,
            "internal_gap": self.internal_gap,
            "svg_element_id": self.svg_element_id,
        }
        if rich:
            value.update(
                {
                    "allowed_content_roles": sorted(
                        self.allowed_content_roles
                    ),
                    "preferred_content_roles": list(
                        self.preferred_content_roles
                    ),
                    "requirement_policy": self.requirement_policy,
                    "collapse_when_empty": self.collapse_when_empty,
                    "empty_height": round(self.empty_height, 4),
                }
            )
        if self.height_policy_v2 is not None:
            value["height_v2"] = self.height_policy_v2
        return value


@dataclass(frozen=True, slots=True)
class Column:
    id: str
    box: Box

    def as_dict(self) -> dict[str, Any]:
        return {"id": self.id, "bbox": self.box.as_dict()}


@dataclass(frozen=True, slots=True)
class FlowGroup:
    id: str
    column_id: str
    box: Box
    slot_ids: tuple[str, ...]
    gap: float
    min_gap: float
    max_gap: float

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "column_id": self.column_id,
            "bbox": self.box.as_dict(),
            "slot_ids": list(self.slot_ids),
            "gap": self.gap,
            "min_gap": self.min_gap,
            "max_gap": self.max_gap,
        }


@dataclass(frozen=True, slots=True)
class ParsedTemplate:
    manifest_schema_version: str
    template_id: str
    template_version: str
    canvas: Box
    unit: str
    columns: tuple[Column, ...]
    flow_groups: tuple[FlowGroup, ...]
    slots: tuple[Slot, ...]
    surface_policy: SurfacePolicy
    content_policy: ContentPolicy
    typography_policy: TypographyPolicy
    hierarchical_capabilities: dict[str, Any] | None
    hierarchical_geometry: dict[str, Any] | None
    design_tokens: dict[str, Any] | None
    blue_family_design_contract: dict[str, Any] | None
    slot_capacity_policy: dict[str, Any] | None
    svg_path: Path
    manifest_path: Path
    svg_sha256: str
    manifest_sha256: str

    @property
    def slot_by_id(self) -> dict[str, Slot]:
        return {slot.id: slot for slot in self.slots}

    @property
    def flow_group_by_id(self) -> dict[str, FlowGroup]:
        return {group.id: group for group in self.flow_groups}

    @property
    def column_by_id(self) -> dict[str, Column]:
        return {column.id: column for column in self.columns}

    def as_dict(self) -> dict[str, Any]:
        rich = self.manifest_schema_version in {"1.5.0", "3.0.0"}
        value = {
            "artifact_type": "paper2poster.experimental.svg_flow.parsed_template",
            "schema_version": RICH_SCHEMA_VERSION if rich else SCHEMA_VERSION,
            "protocol_version": PROTOCOL_VERSION,
            "template_id": self.template_id,
            "template_version": self.template_version,
            "source": {
                "template_svg": self.svg_path.name,
                "template_svg_sha256": self.svg_sha256,
                "template_manifest": self.manifest_path.name,
                "template_manifest_sha256": self.manifest_sha256,
            },
            "coordinate_system": {
                "origin": "top_left",
                "x_direction": "right",
                "y_direction": "down",
                "unit": self.unit,
            },
            "canvas": {
                "width": self.canvas.width,
                "height": self.canvas.height,
            },
            "surface_policy": self.surface_policy.as_dict(),
            "content_policy": self.content_policy.as_dict(),
            "typography": self.typography_policy.as_dict(),
            "columns": [column.as_dict() for column in self.columns],
            "flow_groups": [group.as_dict() for group in self.flow_groups],
            "slots": [slot.as_dict(rich=rich) for slot in self.slots],
        }
        if self.hierarchical_capabilities is not None:
            value["hierarchical_capabilities"] = self.hierarchical_capabilities
        if self.hierarchical_geometry is not None:
            value["hierarchical_geometry"] = self.hierarchical_geometry
        if self.design_tokens is not None:
            value["design_tokens"] = self.design_tokens
        if self.blue_family_design_contract is not None:
            value["blue_family_design_contract"] = self.blue_family_design_contract
        if self.slot_capacity_policy is not None:
            value["slot_capacity_policy"] = self.slot_capacity_policy
        return value
