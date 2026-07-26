"""Deterministic reading order for common one- and two-column papers."""

from __future__ import annotations

from dataclasses import replace

from .models import TextBlock


def _center_x(block: TextBlock) -> float:
    return (block.bbox[0] + block.bbox[2]) / 2


def _center_y(block: TextBlock) -> float:
    return (block.bbox[1] + block.bbox[3]) / 2


def order_page_blocks(
    blocks: list[TextBlock],
    *,
    page_width: float,
) -> tuple[list[TextBlock], str, float]:
    """Order a page top-to-bottom or by left column then right column."""
    geometric = sorted(
        blocks,
        key=lambda block: (
            round(block.bbox[1], 1),
            round(block.bbox[0], 1),
            block.order,
        ),
    )
    body = [
        block
        for block in blocks
        if len(block.text.strip()) >= 18
        and (block.bbox[2] - block.bbox[0]) <= page_width * 0.62
    ]
    midpoint = page_width / 2
    left = [
        block
        for block in body
        if _center_x(block) < midpoint
        and block.bbox[2] <= page_width * 0.64
    ]
    right = [
        block
        for block in body
        if _center_x(block) >= midpoint
        and block.bbox[0] >= page_width * 0.36
    ]
    if len(left) < 2 or len(right) < 2:
        return (
            [replace(block, order=index) for index, block in enumerate(geometric)],
            "single_column",
            0.92 if len(body) >= 3 else 0.72,
        )

    spanning: list[TextBlock] = []
    left_column: list[TextBlock] = []
    right_column: list[TextBlock] = []
    for block in blocks:
        crosses_columns = (
            block.bbox[0] < page_width * 0.42
            and block.bbox[2] > page_width * 0.58
        )
        if crosses_columns or (
            block.bbox[2] - block.bbox[0] >= page_width * 0.68
        ):
            spanning.append(block)
        elif _center_x(block) < midpoint:
            left_column.append(block)
        else:
            right_column.append(block)

    spanners = sorted(
        spanning,
        key=lambda block: (block.bbox[1], block.bbox[0]),
    )
    remaining_left = list(left_column)
    remaining_right = list(right_column)
    ordered: list[TextBlock] = []
    top = 0.0

    for spanner in spanners:
        band_bottom = spanner.bbox[1]
        left_band = [
            block
            for block in remaining_left
            if top <= _center_y(block) < band_bottom
        ]
        right_band = [
            block
            for block in remaining_right
            if top <= _center_y(block) < band_bottom
        ]
        ordered.extend(
            sorted(left_band, key=lambda block: (block.bbox[1], block.bbox[0]))
        )
        ordered.extend(
            sorted(right_band, key=lambda block: (block.bbox[1], block.bbox[0]))
        )
        ordered.append(spanner)
        remaining_left = [
            block for block in remaining_left if block not in left_band
        ]
        remaining_right = [
            block for block in remaining_right if block not in right_band
        ]
        top = max(top, spanner.bbox[3])

    ordered.extend(
        sorted(remaining_left, key=lambda block: (block.bbox[1], block.bbox[0]))
    )
    ordered.extend(
        sorted(remaining_right, key=lambda block: (block.bbox[1], block.bbox[0]))
    )

    missing = [block for block in blocks if block not in ordered]
    ordered.extend(
        sorted(missing, key=lambda block: (block.bbox[1], block.bbox[0]))
    )
    confidence = min(0.94, 0.78 + min(len(left), len(right)) * 0.02)
    return (
        [replace(block, order=index) for index, block in enumerate(ordered)],
        "two_column",
        round(confidence, 3),
    )
