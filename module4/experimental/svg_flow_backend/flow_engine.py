"""Deterministic per-column vertical reflow for parsed SVG slots."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from .content_estimator import estimate_slot_content
from .models import (
    PRIORITY_ORDER,
    RICH_SCHEMA_VERSION,
    SCHEMA_VERSION,
    Box,
    ParsedTemplate,
    Slot,
)


EPSILON = 0.01


def _weighted_grow(
    values: list[dict[str, Any]],
    amount: float,
) -> float:
    """Distribute positive space by grow weight, respecting max height."""
    remaining = amount
    active = [
        value
        for value in values
        if value["measurement"].get("assigned")
        and value["slot"].height_policy.grow_weight > 0
        and value["height"] < value["slot"].height_policy.max_height - EPSILON
    ]
    while active and remaining > EPSILON:
        total_weight = sum(
            value["slot"].height_policy.grow_weight for value in active
        )
        consumed = 0.0
        for value in active:
            weight = value["slot"].height_policy.grow_weight
            share = remaining * weight / total_weight
            capacity = value["slot"].height_policy.max_height - value["height"]
            delta = min(share, capacity)
            value["height"] += delta
            value["allocation_events"].append(
                {"phase": "distribute_remaining_space", "delta": round(delta, 4)}
            )
            consumed += delta
        if consumed <= EPSILON:
            break
        remaining -= consumed
        active = [
            value
            for value in active
            if value["height"]
            < value["slot"].height_policy.max_height - EPSILON
        ]
    return max(0.0, remaining)


def _shrink_slots(
    values: list[dict[str, Any]],
    amount: float,
) -> float:
    """Compress elastic slot slack toward the content-safe floor."""
    remaining = amount
    candidates = sorted(
        (
            value
            for value in values
            if value["slot"].height_policy.shrink_weight > 0
            and value["height"] > value["floor"] + EPSILON
        ),
        key=lambda value: (
            PRIORITY_ORDER[value["slot"].priority],
            value["slot"].height_policy.grow_weight,
            value["slot"].id,
        ),
    )
    for value in candidates:
        if remaining <= EPSILON:
            break
        capacity = value["height"] - value["floor"]
        delta = min(capacity, remaining)
        value["height"] -= delta
        value["allocation_events"].append(
            {"phase": "compress_slot_slack", "delta": round(-delta, 4)}
        )
        remaining -= delta
    return max(0.0, remaining)


def _reclaim_low_growth(
    values: list[dict[str, Any]],
    amount: float,
) -> float:
    """Reclaim any remaining optional height from low-growth slots."""
    remaining = amount
    candidates = sorted(
        (
            value
            for value in values
            if value["height"] > value["floor"] + EPSILON
        ),
        key=lambda value: (
            value["slot"].height_policy.grow_weight,
            PRIORITY_ORDER[value["slot"].priority],
            value["slot"].id,
        ),
    )
    for value in candidates:
        if remaining <= EPSILON:
            break
        capacity = value["height"] - value["floor"]
        delta = min(capacity, remaining)
        value["height"] -= delta
        value["allocation_events"].append(
            {"phase": "reclaim_low_grow_priority", "delta": round(-delta, 4)}
        )
        remaining -= delta
    return max(0.0, remaining)


def _shrink_supporting_figures(
    values: list[dict[str, Any]],
    amount: float,
) -> float:
    """Shrink only explicitly eligible supporting figures without cropping."""
    remaining = amount
    candidates = sorted(
        (
            value
            for value in values
            if (
                value["measurement"].get("figures")
                or value["measurement"].get("figure")
            )
            and value["slot"].priority in {"supporting", "secondary"}
            and value["slot"].figure_policy.allow_supporting_shrink
        ),
        key=lambda value: (
            PRIORITY_ORDER[value["slot"].priority],
            value["slot"].id,
        ),
    )
    for value in candidates:
        if remaining <= EPSILON:
            break
        figures = value["measurement"].get("figures")
        if not figures:
            figures = [value["measurement"]["figure"]]
            value["measurement"]["figures"] = figures
        for figure in reversed(figures):
            if remaining <= EPSILON:
                break
            current_height = float(figure["fitted_height"])
            floor_height = float(figure["min_readable_height"])
            image_capacity = max(0.0, current_height - floor_height)
            slot_capacity = max(
                0.0,
                value["height"] - value["slot"].height_policy.min_height,
            )
            delta = min(image_capacity, slot_capacity, remaining)
            if delta <= EPSILON:
                continue
            old_allocated_height = value["height"]
            new_height = current_height - delta
            aspect = float(figure["source_aspect_ratio"])
            figure["fitted_height"] = round(new_height, 4)
            figure["fitted_width"] = round(new_height * aspect, 4)
            figure["overflow_shrink_applied"] = True
            for component in value["measurement"].get("components", []):
                if (
                    component.get("role") == "figure"
                    and component.get("source_id") == figure.get("source_id")
                ):
                    component["height"] = round(new_height, 4)
                    component["width"] = round(new_height * aspect, 4)
            value["measurement"]["required_height"] = round(
                float(value["measurement"]["required_height"]) - delta, 4
            )
            value["measurement"]["content_min_height"] = round(
                max(
                    value["slot"].height_policy.min_height,
                    float(value["measurement"]["required_height"]),
                ),
                4,
            )
            value["floor"] = max(
                value["slot"].height_policy.min_height,
                float(value["measurement"]["required_height"]),
            )
            value["height"] = max(value["floor"], value["height"] - delta)
            recovered = old_allocated_height - value["height"]
            if recovered <= EPSILON:
                continue
            value["allocation_events"].append(
                {
                    "phase": "shrink_supporting_figure",
                    "source_id": figure.get("source_id"),
                    "delta": round(-recovered, 4),
                    "crop": False,
                }
            )
            remaining -= recovered
        value["measurement"]["figure"] = figures[0]
    return max(0.0, remaining)


def _slot_result(
    slot: Slot,
    *,
    box: Box,
    measurement: dict[str, Any],
    runtime_value: dict[str, Any] | None,
    allocation_events: list[dict[str, Any]],
) -> dict[str, Any]:
    assignment = runtime_value["assignment"] if runtime_value else None
    return {
        "slot_id": slot.id,
        "section_id": assignment["section_id"] if assignment else None,
        "content_type": assignment["content_type"] if assignment else None,
        "source_id": assignment["source_id"] if assignment else None,
        "placement": slot.placement,
        "column_id": slot.column_id,
        "flow_group_id": slot.flow_group_id,
        "order": slot.order,
        "span": slot.span,
        "priority": slot.priority,
        "initial_bbox": slot.initial_box.as_dict(),
        "bbox": box.as_dict(),
        "moved": (
            abs(box.x - slot.initial_box.x) > EPSILON
            or abs(box.y - slot.initial_box.y) > EPSILON
        ),
        "height_changed": abs(box.height - slot.initial_box.height) > EPSILON,
        "measurement": measurement,
        "allocation": {
            "base_height": slot.initial_box.height,
            "min_height": slot.height_policy.min_height,
            "max_height": slot.height_policy.max_height,
            "grow_weight": slot.height_policy.grow_weight,
            "shrink_weight": slot.height_policy.shrink_weight,
            "events": allocation_events,
        },
    }


def build_flow_layout(
    template: ParsedTemplate,
    resolved_assignment: dict[str, Any],
    runtime_assignments: dict[str, Any],
) -> dict[str, Any]:
    """Compute final geometry; the returned artifact is the geometry truth."""
    issues: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    measurements: dict[str, dict[str, Any]] = {}
    for slot in template.slots:
        measurement, slot_issues = estimate_slot_content(
            slot,
            runtime_assignments.get(slot.id),
            unit=template.unit,
            typography_policy=template.typography_policy,
        )
        measurements[slot.id] = measurement
        for issue in slot_issues:
            target = warnings if issue.severity == "warning" else issues
            target.append(issue.as_dict())

    slot_results: list[dict[str, Any]] = []
    group_results: list[dict[str, Any]] = []
    slot_by_id = template.slot_by_id

    for slot in template.slots:
        if slot.placement != "anchored":
            continue
        measurement = deepcopy(measurements[slot.id])
        slot_results.append(
            _slot_result(
                slot,
                box=slot.initial_box,
                measurement=measurement,
                runtime_value=runtime_assignments.get(slot.id),
                allocation_events=[
                    {"phase": "anchored_preserved", "delta": 0.0}
                ],
            )
        )

    for group in template.flow_groups:
        values: list[dict[str, Any]] = []
        for slot_id in group.slot_ids:
            slot = slot_by_id[slot_id]
            measurement = deepcopy(measurements[slot_id])
            required = float(measurement["required_height"])
            collapsed = bool(
                not measurement.get("assigned")
                and slot.collapse_when_empty
            )
            floor = (
                slot.empty_height
                if collapsed
                else max(slot.height_policy.min_height, required)
            )
            fit_to_content = (
                template.content_policy.fit_assigned_slots_to_content
                and measurement.get("assigned")
            )
            preferred = (
                floor
                if fit_to_content or collapsed
                else max(slot.initial_box.height, floor)
            )
            if not collapsed and required > slot.height_policy.max_height + EPSILON:
                issues.append(
                    {
                        "code": "CONTENT_EXCEEDS_SLOT_MAX",
                        "path": f"$.slots[{slot.id}]",
                        "message": (
                            f"required height {required:.4f} exceeds slot max "
                            f"{slot.height_policy.max_height:.4f}"
                        ),
                        "severity": "error",
                        "context": {
                            "required_height": round(required, 4),
                            "max_height": slot.height_policy.max_height,
                        },
                    }
                )
            height = (
                slot.empty_height
                if collapsed
                else min(preferred, slot.height_policy.max_height)
            )
            values.append(
                {
                    "slot": slot,
                    "measurement": measurement,
                    "floor": floor,
                    "height": height,
                    "collapsed": collapsed,
                    "allocation_events": [
                        {
                            "phase": (
                                "collapse_empty_optional_slot"
                                if collapsed
                                else "fit_assigned_slot_to_content"
                                if fit_to_content
                                else "content_measurement"
                            ),
                            "delta": round(height - slot.initial_box.height, 4),
                        }
                    ],
                }
            )

        active_count = sum(not value["collapsed"] for value in values)
        gap_count = max(0, active_count - 1)
        actual_gap = group.gap
        preferred_total = sum(value["height"] for value in values)
        preferred_total += gap_count * actual_gap
        available = group.box.height
        repair_log: list[dict[str, Any]] = []
        overflow = max(0.0, preferred_total - available)

        if overflow > EPSILON and gap_count:
            capacity = gap_count * (actual_gap - group.min_gap)
            reduction = min(capacity, overflow)
            actual_gap -= reduction / gap_count
            overflow -= reduction
            repair_log.append(
                {
                    "phase": "compress_gaps",
                    "recovered": round(reduction, 4),
                    "actual_gap": round(actual_gap, 4),
                }
            )
        if overflow > EPSILON:
            before = overflow
            overflow = _shrink_slots(values, overflow)
            repair_log.append(
                {
                    "phase": "compress_slots_to_content_floor",
                    "recovered": round(before - overflow, 4),
                }
            )
        if overflow > EPSILON:
            before = overflow
            overflow = _reclaim_low_growth(values, overflow)
            repair_log.append(
                {
                    "phase": "reclaim_low_grow_priority",
                    "recovered": round(before - overflow, 4),
                }
            )
        if overflow > EPSILON:
            before = overflow
            overflow = _shrink_supporting_figures(values, overflow)
            repair_log.append(
                {
                    "phase": "shrink_supporting_figures",
                    "recovered": round(before - overflow, 4),
                    "crop": False,
                }
            )

        used = sum(value["height"] for value in values) + gap_count * actual_gap
        remaining = max(0.0, available - used)
        if overflow <= EPSILON and remaining > EPSILON:
            if not template.content_policy.fit_assigned_slots_to_content:
                before = remaining
                remaining = _weighted_grow(values, remaining)
                repair_log.append(
                    {
                        "phase": "distribute_remaining_to_slots",
                        "distributed": round(before - remaining, 4),
                    }
                )
            if remaining > EPSILON and gap_count and actual_gap < group.max_gap:
                capacity = gap_count * (group.max_gap - actual_gap)
                distributed = min(capacity, remaining)
                actual_gap += distributed / gap_count
                remaining -= distributed
                repair_log.append(
                    {
                        "phase": "distribute_remaining_to_gaps",
                        "distributed": round(distributed, 4),
                        "actual_gap": round(actual_gap, 4),
                    }
                )

        cursor = group.box.y
        active_seen = 0
        for value in values:
            slot = value["slot"]
            if not value["collapsed"] and active_seen:
                cursor += actual_gap
            box = Box(
                x=slot.initial_box.x,
                y=cursor,
                width=slot.initial_box.width,
                height=value["height"],
            )
            slot_results.append(
                _slot_result(
                    slot,
                    box=box,
                    measurement=value["measurement"],
                    runtime_value=runtime_assignments.get(slot.id),
                    allocation_events=value["allocation_events"],
                )
            )
            if not value["collapsed"]:
                cursor = box.bottom
                active_seen += 1
        final_used = cursor - group.box.y
        final_overflow = max(0.0, final_used - group.box.height)
        if overflow > EPSILON or final_overflow > EPSILON:
            unresolved = max(overflow, final_overflow)
            issues.append(
                {
                    "code": "FLOW_GROUP_INFEASIBLE",
                    "path": f"$.flow_groups[{group.id}]",
                    "message": (
                        f"flow group exceeds available height by "
                        f"{unresolved:.4f} {template.unit}"
                    ),
                    "severity": "error",
                    "context": {
                        "overflow": round(unresolved, 4),
                        "repair_order": [
                            "compress_gaps",
                            "compress_slots_to_content_floor",
                            "reclaim_low_grow_priority",
                            "shrink_supporting_figures",
                        ],
                    },
                }
            )
        group_results.append(
            {
                "flow_group_id": group.id,
                "column_id": group.column_id,
                "bbox": group.box.as_dict(),
                "slot_ids": list(group.slot_ids),
                "gap": {
                    "preferred": group.gap,
                    "min": group.min_gap,
                    "max": group.max_gap,
                    "actual": round(actual_gap, 4),
                },
                "available_height": group.box.height,
                "used_height": round(final_used, 4),
                "remaining_space": round(
                    max(0.0, group.box.height - final_used), 4
                ),
                "overflow": round(final_overflow, 4),
                "repair_log": repair_log,
            }
        )

    ordered_slots = sorted(
        slot_results,
        key=lambda value: (
            0 if value["placement"] == "anchored" else 1,
            value["column_id"] or "",
            value["order"] or 0,
            value["slot_id"],
        ),
    )
    columns = []
    for column in template.columns:
        columns.append(
            {
                **column.as_dict(),
                "flow_group_ids": [
                    group.id
                    for group in template.flow_groups
                    if group.column_id == column.id
                ],
            }
        )
    return {
        "artifact_type": "paper2poster.experimental.svg_flow.flow_layout",
        "schema_version": (
            RICH_SCHEMA_VERSION
            if template.manifest_schema_version == "1.5.0"
            else SCHEMA_VERSION
        ),
        "document_id": resolved_assignment["document_id"],
        "template": {
            "template_id": template.template_id,
            "template_version": template.template_version,
            "template_svg_sha256": template.svg_sha256,
            "template_manifest_sha256": template.manifest_sha256,
        },
        "inputs": resolved_assignment["inputs"],
        "coordinate_system": {
            "origin": "top_left",
            "x_direction": "right",
            "y_direction": "down",
            "unit": template.unit,
        },
        "canvas": {
            "width": template.canvas.width,
            "height": template.canvas.height,
        },
        "status": "feasible" if not issues else "infeasible",
        "font_policy": {
            "source": "module4.design_system",
            "font_size_reduction_used": False,
            "below_minimum_font_size_used": False,
        },
        "columns": columns,
        "flow_groups": group_results,
        "slots": ordered_slots,
        "issues": issues,
        "warnings": warnings,
    }
