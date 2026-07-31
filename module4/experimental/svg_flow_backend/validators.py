"""Validators for flow-layout geometry and generated scaffold SVG."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any
import xml.etree.ElementTree as ET

from .models import (
    RICH_SCHEMA_VERSION,
    SCHEMA_VERSION,
    ParsedTemplate,
    ValidationIssue,
)
from .template_parser import (
    PARSED_SCHEMA_PATH,
    RICH_PARSED_SCHEMA_PATH,
    SVG_NS,
    _json_schema_issues,
    _load_svg,
    _svg_safety_issues,
)


FLOW_LAYOUT_SCHEMA_PATH = (
    Path(__file__).resolve().parent / "schemas" / "flow-layout.schema.json"
)
RICH_FLOW_LAYOUT_SCHEMA_PATH = (
    Path(__file__).resolve().parent
    / "schemas"
    / "flow-layout-rich.schema.json"
)
TOLERANCE = 0.02


def _box(value: dict[str, Any]) -> tuple[float, float, float, float]:
    return (
        float(value["x"]),
        float(value["y"]),
        float(value["width"]),
        float(value["height"]),
    )


def _inside(
    inner: tuple[float, float, float, float],
    outer: tuple[float, float, float, float],
) -> bool:
    x, y, width, height = inner
    ox, oy, owidth, oheight = outer
    return (
        x >= ox - TOLERANCE
        and y >= oy - TOLERANCE
        and x + width <= ox + owidth + TOLERANCE
        and y + height <= oy + oheight + TOLERANCE
    )


def validate_parsed_template(value: dict[str, Any]) -> dict[str, Any]:
    """Validate a serialized parsed-template artifact."""
    parsed_schema = (
        RICH_PARSED_SCHEMA_PATH
        if value.get("schema_version") == "1.1.0"
        else PARSED_SCHEMA_PATH
    )
    errors = _json_schema_issues(value, parsed_schema)
    return {
        "artifact_type": (
            "paper2poster.experimental.svg_flow.template_validation_report"
        ),
        "schema_version": (
            RICH_SCHEMA_VERSION
            if value.get("schema_version") == RICH_SCHEMA_VERSION
            else SCHEMA_VERSION
        ),
        "valid": not errors,
        "errors": [issue.as_dict() for issue in errors],
        "warnings": [],
    }


def validate_flow_layout(
    layout: dict[str, Any],
    template: ParsedTemplate,
) -> dict[str, Any]:
    """Check schema, bounds, flow continuity, anchoring, and feasibility."""
    layout_schema = (
        RICH_FLOW_LAYOUT_SCHEMA_PATH
        if layout.get("schema_version") == "1.1.0"
        else FLOW_LAYOUT_SCHEMA_PATH
    )
    errors = _json_schema_issues(layout, layout_schema)
    warnings: list[ValidationIssue] = []
    canvas = (0.0, 0.0, template.canvas.width, template.canvas.height)
    slots = layout.get("slots", [])
    ids = [slot.get("slot_id") for slot in slots]
    if len(ids) != len(set(ids)):
        errors.append(
            ValidationIssue(
                "DUPLICATE_LAYOUT_SLOT_ID",
                "$.slots",
                "layout slot ids must be unique",
            )
        )
    if set(ids) != set(template.slot_by_id):
        errors.append(
            ValidationIssue(
                "LAYOUT_SLOT_COVERAGE",
                "$.slots",
                "layout must cover every parsed template slot exactly once",
            )
        )
    slot_by_id = {
        slot["slot_id"]: slot
        for slot in slots
        if isinstance(slot, dict) and "slot_id" in slot
    }
    group_by_id = {
        group["flow_group_id"]: group
        for group in layout.get("flow_groups", [])
        if isinstance(group, dict) and "flow_group_id" in group
    }

    for slot_id, value in slot_by_id.items():
        try:
            box = _box(value["bbox"])
        except (KeyError, TypeError, ValueError):
            continue
        if not all(math.isfinite(number) for number in box):
            errors.append(
                ValidationIssue(
                    "NONFINITE_BBOX",
                    f"$.slots[{slot_id}].bbox",
                    "bbox values must be finite",
                )
            )
            continue
        if not _inside(box, canvas):
            errors.append(
                ValidationIssue(
                    "SLOT_OUT_OF_CANVAS",
                    f"$.slots[{slot_id}].bbox",
                    "final slot bbox exceeds canvas",
                )
            )
        template_slot = template.slot_by_id.get(slot_id)
        if template_slot is None:
            continue
        if template_slot.placement == "anchored":
            initial = _box(value["initial_bbox"])
            if any(abs(left - right) > TOLERANCE for left, right in zip(box, initial)):
                errors.append(
                    ValidationIssue(
                        "ANCHORED_SLOT_MOVED",
                        f"$.slots[{slot_id}].bbox",
                        "anchored slot must preserve its initial geometry",
                    )
                )

    for group in template.flow_groups:
        value = group_by_id.get(group.id)
        if value is None:
            errors.append(
                ValidationIssue(
                    "MISSING_FLOW_GROUP",
                    "$.flow_groups",
                    f"missing flow group {group.id!r}",
                )
            )
            continue
        actual_gap = float(value["gap"]["actual"])
        previous: dict[str, Any] | None = None
        for slot_id in group.slot_ids:
            slot = slot_by_id.get(slot_id)
            if slot is None:
                continue
            box = _box(slot["bbox"])
            if not _inside(box, (group.box.x, group.box.y, group.box.width, group.box.height)):
                errors.append(
                    ValidationIssue(
                        "SLOT_OUT_OF_FLOW_GROUP",
                        f"$.slots[{slot_id}].bbox",
                        "flow slot bbox exceeds its flow group",
                    )
                )
            collapsed = box[3] <= TOLERANCE and not slot.get(
                "measurement", {}
            ).get("assigned")
            if collapsed:
                continue
            if previous is not None:
                previous_box = _box(previous["bbox"])
                expected_y = previous_box[1] + previous_box[3] + actual_gap
                if abs(box[1] - expected_y) > TOLERANCE:
                    errors.append(
                        ValidationIssue(
                            "FLOW_CONTINUITY",
                            f"$.slots[{slot_id}].bbox.y",
                            f"expected y={expected_y:.4f}, got {box[1]:.4f}",
                        )
                    )
                if box[1] < previous_box[1] + previous_box[3] - TOLERANCE:
                    errors.append(
                        ValidationIssue(
                            "FLOW_OVERLAP",
                            f"$.slots[{slot_id}].bbox",
                            "consecutive flow slots overlap",
                        )
                    )
            previous = slot

    for source_issue in layout.get("issues", []):
        errors.append(
            ValidationIssue(
                source_issue.get("code", "LAYOUT_INFEASIBLE"),
                source_issue.get("path", "$"),
                source_issue.get("message", "layout reported infeasibility"),
                context=source_issue.get("context"),
            )
        )
    for source_warning in layout.get("warnings", []):
        warnings.append(
            ValidationIssue(
                source_warning.get("code", "LAYOUT_WARNING"),
                source_warning.get("path", "$"),
                source_warning.get("message", "layout warning"),
                severity="warning",
                context=source_warning.get("context"),
            )
        )
    feasible = layout.get("status") == "feasible"
    if feasible == bool(layout.get("issues")):
        errors.append(
            ValidationIssue(
                "STATUS_ISSUE_MISMATCH",
                "$.status",
                "feasible status and issue list disagree",
            )
        )
    return {
        "artifact_type": (
            "paper2poster.experimental.svg_flow.layout_validation_report"
        ),
        "schema_version": (
            RICH_SCHEMA_VERSION
            if layout.get("schema_version") == RICH_SCHEMA_VERSION
            else SCHEMA_VERSION
        ),
        "document_id": layout.get("document_id"),
        "target_artifact_type": layout.get("artifact_type"),
        "valid": not errors,
        "feasible": feasible and not errors,
        "checks": {
            "json_schema": not any(
                issue.code == "JSON_SCHEMA" for issue in errors
            ),
            "slot_coverage": set(ids) == set(template.slot_by_id),
            "canvas_bounds": not any(
                issue.code == "SLOT_OUT_OF_CANVAS" for issue in errors
            ),
            "flow_continuity": not any(
                issue.code in {"FLOW_CONTINUITY", "FLOW_OVERLAP"}
                for issue in errors
            ),
            "anchored_geometry_preserved": not any(
                issue.code == "ANCHORED_SLOT_MOVED" for issue in errors
            ),
            "no_font_floor_violation": not layout.get("font_policy", {}).get(
                "below_minimum_font_size_used", True
            ),
        },
        "errors": [issue.as_dict() for issue in errors],
        "warnings": [issue.as_dict() for issue in warnings],
    }


def validate_scaffold(
    scaffold_path: str | Path,
    layout: dict[str, Any],
) -> dict[str, Any]:
    """Ensure scaffold metadata and geometry derive exactly from layout."""
    path = Path(scaffold_path).expanduser().resolve()
    errors: list[ValidationIssue] = []
    try:
        root = _load_svg(path)
    except Exception as exc:
        return {
            "artifact_type": (
                "paper2poster.experimental.svg_flow.scaffold_validation_report"
            ),
            "schema_version": SCHEMA_VERSION,
            "valid": False,
            "errors": [
                ValidationIssue(
                    "SCAFFOLD_LOAD", "$.svg", str(exc)
                ).as_dict()
            ],
            "warnings": [],
        }
    errors.extend(_svg_safety_issues(root))
    if root.tag != f"{{{SVG_NS}}}svg":
        errors.append(
            ValidationIssue("SVG_ROOT", "$.svg", "root must be SVG")
        )
    if any(
        element.tag == f"{{{SVG_NS}}}image" for element in root.iter()
    ):
        errors.append(
            ValidationIssue(
                "CONTENT_IMAGE_PRESENT",
                "$.svg",
                "phase-one scaffold must not contain image elements",
            )
        )
    scaffold_groups = [
        element
        for element in root.iter()
        if element.get("data-p2p-scaffold-slot-id")
    ]
    by_id = {
        element.get("data-p2p-scaffold-slot-id"): element
        for element in scaffold_groups
    }
    expected_ids = {slot["slot_id"] for slot in layout.get("slots", [])}
    if set(by_id) != expected_ids or len(scaffold_groups) != len(expected_ids):
        errors.append(
            ValidationIssue(
                "SCAFFOLD_SLOT_COVERAGE",
                "$.svg",
                "scaffold must contain exactly one derived group per layout slot",
            )
        )
    for slot in layout.get("slots", []):
        slot_id = slot["slot_id"]
        element = by_id.get(slot_id)
        if element is None:
            continue
        expected = slot["bbox"]
        for key in ("x", "y", "width", "height"):
            name = f"data-p2p-final-{key}"
            try:
                actual = float(element.get(name, "nan"))
            except ValueError:
                actual = math.nan
            if not math.isfinite(actual) or abs(actual - float(expected[key])) > TOLERANCE:
                errors.append(
                    ValidationIssue(
                        "SCAFFOLD_GEOMETRY_MISMATCH",
                        f"$.svg.slots[{slot_id}].@{name}",
                        f"expected {expected[key]!r}, got {element.get(name)!r}",
                    )
                )
        expected_metadata = {
            "data-p2p-placement": slot["placement"],
            "data-p2p-section-id": slot["section_id"] or "unassigned",
            "data-p2p-content-type": slot["content_type"] or "unassigned",
        }
        for name, expected_value in expected_metadata.items():
            if element.get(name) != expected_value:
                errors.append(
                    ValidationIssue(
                        "SCAFFOLD_METADATA_MISMATCH",
                        f"$.svg.slots[{slot_id}].@{name}",
                        f"expected {expected_value!r}",
                    )
                )
        if slot["placement"] == "flow":
            slot_boxes = [
                child
                for child in element.iter()
                if child.get("data-p2p-slot-box") == "true"
            ]
            if len(slot_boxes) != 1:
                errors.append(
                    ValidationIssue(
                        "SCAFFOLD_SLOT_BOX_COUNT",
                        f"$.svg.slots[{slot_id}]",
                        "flow scaffold slot must contain one surface box",
                    )
                )
            else:
                surface = slot_boxes[0]
                fill = surface.get("fill", "").strip().lower()
                try:
                    is_opaque = (
                        float(surface.get("fill-opacity", "1")) == 1.0
                        and float(surface.get("opacity", "1")) == 1.0
                    )
                except ValueError:
                    is_opaque = False
                if fill != "#ffffff" or not is_opaque:
                    errors.append(
                        ValidationIssue(
                            "CONTENT_SURFACE_NOT_WHITE",
                            f"$.svg.slots[{slot_id}]",
                            "flow scaffold content surface must remain "
                            "opaque #ffffff",
                        )
                    )
    return {
        "artifact_type": (
            "paper2poster.experimental.svg_flow.scaffold_validation_report"
        ),
        "schema_version": SCHEMA_VERSION,
        "document_id": layout.get("document_id"),
        "target": path.name,
        "valid": not errors,
        "checks": {
            "safe_svg": not any(
                issue.code.startswith("UNSAFE")
                or issue.code == "EXTERNAL_SVG_REFERENCE"
                for issue in errors
            ),
            "no_content_images": not any(
                issue.code == "CONTENT_IMAGE_PRESENT" for issue in errors
            ),
            "slot_coverage": not any(
                issue.code == "SCAFFOLD_SLOT_COVERAGE" for issue in errors
            ),
            "geometry_matches_layout": not any(
                issue.code == "SCAFFOLD_GEOMETRY_MISMATCH"
                for issue in errors
            ),
            "white_content_surfaces": not any(
                issue.code == "CONTENT_SURFACE_NOT_WHITE"
                for issue in errors
            ),
        },
        "errors": [issue.as_dict() for issue in errors],
        "warnings": [],
    }
