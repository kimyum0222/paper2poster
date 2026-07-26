"""Small PDF-coordinate geometry helpers."""

from __future__ import annotations

from collections.abc import Iterable

from .models import BBox


def area(box: BBox) -> float:
    return max(0.0, box[2] - box[0]) * max(0.0, box[3] - box[1])


def width(box: BBox) -> float:
    return max(0.0, box[2] - box[0])


def height(box: BBox) -> float:
    return max(0.0, box[3] - box[1])


def union(boxes: Iterable[BBox]) -> BBox:
    values = list(boxes)
    if not values:
        raise ValueError("At least one bounding box is required.")
    return (
        min(box[0] for box in values),
        min(box[1] for box in values),
        max(box[2] for box in values),
        max(box[3] for box in values),
    )


def expand(box: BBox, amount: float) -> BBox:
    return (
        box[0] - amount,
        box[1] - amount,
        box[2] + amount,
        box[3] + amount,
    )


def clamp(box: BBox, page_width: float, page_height: float) -> BBox:
    x0 = min(max(0.0, box[0]), page_width)
    y0 = min(max(0.0, box[1]), page_height)
    x1 = min(max(x0, box[2]), page_width)
    y1 = min(max(y0, box[3]), page_height)
    return tuple(round(value, 3) for value in (x0, y0, x1, y1))


def intersection_area(left: BBox, right: BBox) -> float:
    x0 = max(left[0], right[0])
    y0 = max(left[1], right[1])
    x1 = min(left[2], right[2])
    y1 = min(left[3], right[3])
    if x1 <= x0 or y1 <= y0:
        return 0.0
    return (x1 - x0) * (y1 - y0)


def intersects(left: BBox, right: BBox) -> bool:
    return intersection_area(left, right) > 0.0


def horizontal_overlap_ratio(left: BBox, right: BBox) -> float:
    overlap = max(0.0, min(left[2], right[2]) - max(left[0], right[0]))
    denominator = max(1.0, min(width(left), width(right)))
    return overlap / denominator


def vertical_overlap_ratio(left: BBox, right: BBox) -> float:
    overlap = max(0.0, min(left[3], right[3]) - max(left[1], right[1]))
    denominator = max(1.0, min(height(left), height(right)))
    return overlap / denominator


def horizontal_gap(left: BBox, right: BBox) -> float:
    if left[2] < right[0]:
        return right[0] - left[2]
    if right[2] < left[0]:
        return left[0] - right[2]
    return 0.0


def overlap_fraction(candidate: BBox, container: BBox) -> float:
    candidate_area = area(candidate)
    if candidate_area <= 0:
        return 0.0
    return intersection_area(candidate, container) / candidate_area
