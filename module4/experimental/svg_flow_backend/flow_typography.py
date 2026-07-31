"""Deterministic typography for validated SVG flow artifacts."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any, Mapping

from module3.common import (
    file_sha256,
    load_json_object,
    validation_errors,
    write_json_atomic,
)
from module4.design_system import (
    DESIGN_SYSTEM_ID,
    DESIGN_SYSTEM_VERSION,
    design_system_snapshot,
    font_role,
    font_role_for_content,
    typography_style,
)
from module4.text_measurement import (
    UnicodeTextMeasurer,
    points_to_unit,
    unit_to_points,
    wrap_text,
)

from .agent_common import SCHEMA_ROOT
from .models import ParsedTemplate
from .typography_policy import style_for_content


FLOW_TEXT_LAYOUT_SCHEMA_PATH = SCHEMA_ROOT / "flow-text-layout.schema.json"
FLOW_TEXT_LAYOUT_VERSION = "1.0.0"
EPSILON = 0.01


class FlowTypographyError(RuntimeError):
    """Raised when fitted flow content cannot be laid out safely."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _canonical_sha256(value: Any) -> str:
    payload = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _rounded(value: float) -> float:
    return round(float(value), 4)


def _bbox(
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


def _contains(
    outer: Mapping[str, Any],
    inner: Mapping[str, Any],
) -> bool:
    return (
        float(inner["x"]) >= float(outer["x"]) - EPSILON
        and float(inner["y"]) >= float(outer["y"]) - EPSILON
        and float(inner["x"]) + float(inner["width"])
        <= float(outer["x"]) + float(outer["width"]) + EPSILON
        and float(inner["y"]) + float(inner["height"])
        <= float(outer["y"]) + float(outer["height"]) + EPSILON
    )


def _layout_text(
    *,
    block_id: str,
    slot_id: str,
    section_id: str | None,
    content_kind: str,
    text: str,
    source_ids: list[str],
    claim_ids: list[str],
    evidence_ids: list[str],
    lineage: Mapping[str, Any] | None,
    x: float,
    y: float,
    available_width: float,
    containing_bbox: Mapping[str, Any],
    geometry_unit: str,
    font_family: str = "Noto Sans",
    font_role_name: str | None = None,
    font_size_pt: float | None = None,
    minimum_size_pt: float | None = None,
    font_weight: int | None = None,
    line_height_pt: float | None = None,
    alignment: str = "left",
    content_block_id: str | None = None,
    measurer: UnicodeTextMeasurer,
) -> dict[str, Any]:
    if font_role_name is None:
        style = typography_style(content_kind, font_family=font_family)
        font_role_name = font_role_for_content(content_kind)
        role = font_role(font_role_name)
        resolved_size = style.font_size
        resolved_minimum = role.minimum_size_pt
        resolved_weight = style.font_weight
        resolved_line_height = style.line_height
        alignment = style.alignment
    else:
        role = font_role(font_role_name)
        resolved_size = font_size_pt or role.default_size_pt
        resolved_minimum = minimum_size_pt or role.minimum_size_pt
        resolved_weight = font_weight or 400
        resolved_line_height = (
            line_height_pt
            or resolved_size * role.line_height_ratio
        )

    wrapped = wrap_text(
        text,
        max_width=unit_to_points(available_width, geometry_unit),
        font_size=resolved_size,
        font_weight=resolved_weight,
        measurer=measurer,
    )
    line_height = points_to_unit(resolved_line_height, geometry_unit)
    line_widths = [
        points_to_unit(width, geometry_unit)
        for width in wrapped.line_widths
    ]
    height = max(EPSILON, line_height * len(wrapped.lines))
    width = max(EPSILON, max(line_widths, default=EPSILON))
    if alignment == "center":
        block_x = x + (available_width - width) / 2
    elif alignment == "right":
        block_x = x + available_width - width
    else:
        block_x = x
    block_bbox = _bbox(block_x, y, width, height)
    line_boxes = []
    for index, (line, line_width) in enumerate(
        zip(wrapped.lines, line_widths),
        start=1,
    ):
        if alignment == "center":
            line_x = x + (available_width - line_width) / 2
        elif alignment == "right":
            line_x = x + available_width - line_width
        else:
            line_x = x
        line_boxes.append(
            {
                "line_index": index,
                "text": line,
                **_bbox(
                    line_x,
                    y + (index - 1) * line_height,
                    max(EPSILON, line_width),
                    line_height,
                ),
            }
        )
    overflow = (
        wrapped.glyph_overflow
        or width > available_width + EPSILON
        or not _contains(containing_bbox, block_bbox)
        or resolved_size + EPSILON < resolved_minimum
    )
    result: dict[str, Any] = {
        "id": block_id,
        "slot_id": slot_id,
        "section_id": section_id,
        "content_kind": content_kind,
        "text": text,
        "source_ids": list(source_ids),
        "claim_ids": list(claim_ids),
        "evidence_ids": list(evidence_ids),
        "lineage": dict(lineage) if lineage is not None else None,
        "bbox": block_bbox,
        "typography": {
            "font_family": font_family,
            "font_role": font_role_name,
            "font_size_pt": resolved_size,
            "default_size_pt": role.default_size_pt,
            "minimum_size_pt": resolved_minimum,
            "font_weight": resolved_weight,
            "line_height_pt": round(resolved_line_height, 3),
            "alignment": alignment,
            "size_source": "module4.design_system",
        },
        "lines": list(wrapped.lines),
        "line_boxes": line_boxes,
        "overflow": overflow,
    }
    if content_block_id is not None:
        result["content_block_id"] = content_block_id
    return result


def _header_layout(
    *,
    template: ParsedTemplate,
    poster_content: Mapping[str, Any],
    geometry_unit: str,
    measurer: UnicodeTextMeasurer,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    header_slot = next(
        slot for slot in template.slots if slot.id == "header-slot"
    )
    box = header_slot.initial_box.as_dict()
    identity = poster_content["poster_identity"]
    policy = template.typography_policy
    x = float(box["x"]) + 40.0
    width = float(box["width"]) - 80.0
    header_height = float(box["height"])
    outer_padding = 10.0
    gap = 5.0
    authors = [value["name"] for value in identity["authors"]]
    affiliations = [value["name"] for value in identity["affiliations"]]

    title_size = policy.header_title_size_pt
    title_candidate = _layout_text(
        block_id="flow-header-title",
        slot_id=header_slot.id,
        section_id=None,
        content_kind="poster_title",
        text=identity["display_title"],
        source_ids=list(identity["source_refs"]),
        claim_ids=[],
        evidence_ids=[],
        lineage=None,
        x=x,
        y=float(box["y"]) + outer_padding,
        available_width=width,
        containing_bbox=box,
        geometry_unit=geometry_unit,
        font_family=policy.font_family,
        font_role_name="poster_title",
        font_size_pt=title_size,
        minimum_size_pt=title_size,
        font_weight=policy.header_title_font_weight,
        line_height_pt=title_size * 1.08,
        alignment="center",
        measurer=measurer,
    )
    if len(title_candidate["lines"]) > policy.header_max_title_lines:
        raise FlowTypographyError(
            "fixed header title size exceeds configured maximum lines"
        )
    author_sizes = [
        float(value)
        for value in range(
            int(policy.header_author_max_size_pt),
            int(policy.header_author_min_size_pt) - 1,
            -2,
        )
    ]
    if policy.header_author_min_size_pt not in author_sizes:
        author_sizes.append(policy.header_author_min_size_pt)

    chosen: tuple[
        float,
        dict[str, Any],
        dict[str, Any] | None,
        dict[str, Any] | None,
    ] | None = None
    for author_size in author_sizes:
        author_candidate = None
        if authors:
            author_candidate = _layout_text(
                block_id="flow-header-authors",
                slot_id=header_slot.id,
                section_id=None,
                content_kind="authors",
                text=" · ".join(authors),
                source_ids=list(identity["source_refs"]),
                claim_ids=[],
                evidence_ids=[],
                lineage=None,
                x=x,
                y=float(box["y"]) + outer_padding,
                available_width=width,
                containing_bbox=box,
                geometry_unit=geometry_unit,
                font_family=policy.font_family,
                font_role_name="body",
                font_size_pt=author_size,
                minimum_size_pt=policy.header_author_min_size_pt,
                font_weight=600,
                line_height_pt=author_size * 1.25,
                alignment="center",
                measurer=measurer,
            )
        affiliation_candidate = None
        if affiliations:
            affiliation_candidate = _layout_text(
                block_id="flow-header-affiliations",
                slot_id=header_slot.id,
                section_id=None,
                content_kind="affiliations",
                text=" · ".join(affiliations),
                source_ids=list(identity["source_refs"]),
                claim_ids=[],
                evidence_ids=[],
                lineage=None,
                x=x,
                y=float(box["y"]) + outer_padding,
                available_width=width,
                containing_bbox=box,
                geometry_unit=geometry_unit,
                font_family=policy.font_family,
                font_role_name="body",
                font_size_pt=policy.header_affiliation_size_pt,
                minimum_size_pt=policy.header_affiliation_size_pt,
                font_weight=400,
                line_height_pt=(
                    policy.header_affiliation_size_pt * 1.22
                ),
                alignment="center",
                measurer=measurer,
            )
        candidates = [
            value
            for value in (
                title_candidate,
                author_candidate,
                affiliation_candidate,
            )
            if value is not None
        ]
        content_height = sum(
            float(value["bbox"]["height"]) for value in candidates
        ) + gap * max(0, len(candidates) - 1)
        if content_height <= header_height - 2 * outer_padding + EPSILON:
            chosen = (
                author_size,
                title_candidate,
                author_candidate,
                affiliation_candidate,
            )
            break
    if chosen is None:
        raise FlowTypographyError(
            "header title/authors cannot fit at configured minimum sizes"
        )

    _, title, author, affiliation = chosen
    blocks = [
        value
        for value in (title, author, affiliation)
        if value is not None
    ]
    content_height = sum(
        float(value["bbox"]["height"]) for value in blocks
    ) + gap * max(0, len(blocks) - 1)
    cursor = (
        float(box["y"]) + (header_height - content_height) / 2
    )
    for block in blocks:
        delta = cursor - float(block["bbox"]["y"])
        block["bbox"]["y"] = _rounded(cursor)
        for line_box in block["line_boxes"]:
            line_box["y"] = _rounded(float(line_box["y"]) + delta)
        block["typography"]["size_source"] = "svg_flow_template_policy"
        cursor += float(block["bbox"]["height"]) + gap

    header_records: list[dict[str, Any]] = [
        {
            "block_type": "TitleBlock",
            "source_field": "display_title",
            "values": [identity["display_title"]],
            "text_block_ids": [title["id"]],
            "render_status": "laid_out",
        }
    ]
    if authors:
        assert author is not None
        header_records.append(
            {
                "block_type": "AuthorBlock",
                "source_field": "authors",
                "values": authors,
                "text_block_ids": [author["id"]],
                "render_status": "laid_out",
            }
        )
    else:
        header_records.append(
            {
                "block_type": "AuthorBlock",
                "source_field": "authors",
                "values": [],
                "text_block_ids": [],
                "render_status": "omitted_missing",
            }
        )

    if affiliations:
        assert affiliation is not None
        header_records.append(
            {
                "block_type": "AffiliationBlock",
                "source_field": "affiliations",
                "values": affiliations,
                "text_block_ids": [affiliation["id"]],
                "render_status": "laid_out",
            }
        )
    else:
        header_records.append(
            {
                "block_type": "AffiliationBlock",
                "source_field": "affiliations",
                "values": [],
                "text_block_ids": [],
                "render_status": "omitted_missing",
            }
        )
    header_records.append(
        {
            "block_type": "LogoBlock",
            "source_field": "logos",
            "values": [value["id"] for value in identity["logos"]],
            "text_block_ids": [],
            "render_status": (
                "available_for_footer"
                if identity["logos"]
                else "omitted_missing"
            ),
        }
    )
    return (
        {
            "slot_id": header_slot.id,
            "bbox": box,
            "identity_sha256": _canonical_sha256(identity),
            "alignment": "center",
            "vertical_fill_ratio": _rounded(
                content_height / header_height
            ),
            "typography_policy": policy.as_dict(),
            "brand_slot_id": (
                "brand-footer-slot"
                if "brand-footer-slot" in template.slot_by_id
                else None
            ),
            "logos": [dict(value) for value in identity["logos"]],
            "blocks": header_records,
        },
        blocks,
    )


def compute_flow_text_layout(
    *,
    template: ParsedTemplate,
    assignment: Mapping[str, Any],
    flow_layout: Mapping[str, Any],
    fitted_content: Mapping[str, Any],
    poster_content: Mapping[str, Any],
    source: Mapping[str, Any] | None = None,
    generated_at: str | None = None,
) -> dict[str, Any]:
    """Position immutable fitted text and measured visuals inside final Slots."""
    if flow_layout.get("status") != "feasible":
        raise FlowTypographyError("flow_layout must be feasible")
    document_ids = {
        assignment.get("document_id"),
        flow_layout.get("document_id"),
        fitted_content.get("document_id"),
        poster_content.get("document_id"),
    }
    if len(document_ids) != 1:
        raise FlowTypographyError("Typography input document_id values differ")
    if (
        assignment.get("template_id") != template.template_id
        or fitted_content.get("template_id") != template.template_id
    ):
        raise FlowTypographyError("Typography template_id mismatch")

    geometry_unit = template.unit
    measurer = UnicodeTextMeasurer()
    fitted_by_section = {
        section["id"]: section for section in fitted_content["sections"]
    }
    assignment_by_slot = {
        item["slot_id"]: item for item in assignment["assignments"]
    }
    layout_slot_by_id = {
        slot["slot_id"]: slot for slot in flow_layout["slots"]
    }
    header, text_blocks = _header_layout(
        template=template,
        poster_content=poster_content,
        geometry_unit=geometry_unit,
        measurer=measurer,
    )
    visuals: list[dict[str, Any]] = []
    slot_records: list[dict[str, Any]] = []
    next_text_id = 1

    for template_slot in template.slots:
        layout_slot = layout_slot_by_id[template_slot.id]
        if template_slot.placement == "anchored":
            anchored_text_ids = (
                [block["id"] for block in text_blocks]
                if template_slot.id == header["slot_id"]
                else []
            )
            slot_records.append(
                {
                    "slot_id": template_slot.id,
                    "section_id": None,
                    "placement": "anchored",
                    "bbox": layout_slot["bbox"],
                    "text_block_ids": anchored_text_ids,
                    "visual_source_ids": [],
                    "content_occupancy_ratio": 0.0,
                }
            )
            continue

        assigned = assignment_by_slot.get(template_slot.id)
        if assigned is None:
            slot_records.append(
                {
                    "slot_id": template_slot.id,
                    "section_id": None,
                    "placement": "flow",
                    "bbox": layout_slot["bbox"],
                    "text_block_ids": [],
                    "visual_source_ids": [],
                    "content_occupancy_ratio": 0.0,
                }
            )
            continue

        section = fitted_by_section[assigned["section_id"]]
        slot_box = layout_slot["bbox"]
        inner_x = float(slot_box["x"]) + template_slot.padding
        inner_width = float(slot_box["width"]) - 2 * template_slot.padding
        cursor = float(slot_box["y"]) + template_slot.padding
        component_ids: list[str] = []
        occupied_area = 0.0

        title_style = style_for_content(
            "section_title",
            template.typography_policy,
        )
        title_preview = _layout_text(
            block_id=f"flow-text-{next_text_id:04d}",
            slot_id=template_slot.id,
            section_id=section["id"],
            content_kind="section_title",
            text=section["title"],
            source_ids=list(section["title_source_ids"]),
            claim_ids=[],
            evidence_ids=[],
            lineage=None,
            x=inner_x,
            y=cursor,
            available_width=inner_width,
            containing_bbox=slot_box,
            geometry_unit=geometry_unit,
            font_family=title_style.font_family,
            font_role_name=title_style.font_role,
            font_size_pt=title_style.font_size_pt,
            minimum_size_pt=title_style.minimum_size_pt,
            font_weight=title_style.font_weight,
            line_height_pt=title_style.line_height_pt,
            alignment=title_style.alignment,
            measurer=measurer,
        )
        title_preview["typography"]["size_source"] = (
            "svg_flow_template_policy"
        )
        bar_height = 27.0 if template_slot.priority == "hero" else 24.0
        title_preview["bbox"]["y"] = _rounded(
            float(slot_box["y"])
            + max(
                2.0,
                (bar_height - float(title_preview["bbox"]["height"])) / 2,
            )
        )
        y_delta = (
            float(title_preview["bbox"]["y"])
            - float(title_preview["line_boxes"][0]["y"])
        )
        for line_box in title_preview["line_boxes"]:
            line_box["y"] = _rounded(float(line_box["y"]) + y_delta)
        text_blocks.append(title_preview)
        component_ids.append(title_preview["id"])
        next_text_id += 1
        occupied_area += (
            float(title_preview["bbox"]["width"])
            * float(title_preview["bbox"]["height"])
        )
        cursor += (
            float(title_preview["bbox"]["height"])
            + template_slot.internal_gap
        )

        caption_blocks = [
            block
            for block in section["content_blocks"]
            if block["type"] == "figure_caption"
        ]
        body_blocks = [
            block
            for block in section["content_blocks"]
            if block["type"] != "figure_caption"
            and assigned["content_type"] != "figure"
        ]
        for block in body_blocks:
            body_style = style_for_content(
                block["type"],
                template.typography_policy,
            )
            laid_out = _layout_text(
                block_id=f"flow-text-{next_text_id:04d}",
                slot_id=template_slot.id,
                section_id=section["id"],
                content_kind=block["type"],
                text=block["text"],
                source_ids=list(block["source_ids"]),
                claim_ids=list(block["claim_ids"]),
                evidence_ids=list(block["evidence_ids"]),
                lineage=block["lineage"],
                content_block_id=block["block_id"],
                x=inner_x,
                y=cursor,
                available_width=inner_width,
                containing_bbox=slot_box,
                geometry_unit=geometry_unit,
                font_family=body_style.font_family,
                font_role_name=body_style.font_role,
                font_size_pt=body_style.font_size_pt,
                minimum_size_pt=body_style.minimum_size_pt,
                font_weight=body_style.font_weight,
                line_height_pt=body_style.line_height_pt,
                alignment=body_style.alignment,
                measurer=measurer,
            )
            laid_out["typography"]["size_source"] = (
                "svg_flow_template_policy"
            )
            text_blocks.append(laid_out)
            component_ids.append(laid_out["id"])
            next_text_id += 1
            occupied_area += (
                float(laid_out["bbox"]["width"])
                * float(laid_out["bbox"]["height"])
            )
            cursor += (
                float(laid_out["bbox"]["height"])
                + template_slot.internal_gap
            )

        visual_ids = list(assigned["visual_source_ids"])
        measured_figures = layout_slot["measurement"].get("figures") or []
        if not measured_figures and layout_slot["measurement"].get("figure"):
            measured_figures = [layout_slot["measurement"]["figure"]]
        measured_by_source = {
            measured.get("source_id"): measured
            for measured in measured_figures
        }
        caption_by_source = {
            block.get("visual_source_id"): block
            for block in caption_blocks
        }
        for source_id in visual_ids:
            measured = measured_by_source.get(source_id)
            if measured is None:
                raise FlowTypographyError(
                    f"visual {source_id!r} has no measured geometry"
                )
            fitted_width = float(measured["fitted_width"])
            fitted_height = float(measured["fitted_height"])
            viewport = _bbox(inner_x, cursor, inner_width, fitted_height)
            fitted_box = _bbox(
                inner_x + (inner_width - fitted_width) / 2,
                cursor,
                fitted_width,
                fitted_height,
            )
            caption = caption_by_source.get(source_id)
            if caption is None:
                raise FlowTypographyError(
                    f"visual {source_id!r} has no fitted caption"
                )
            coverage = (
                fitted_width * fitted_height
                / (inner_width * fitted_height)
            )
            visuals.append(
                {
                    "source_id": source_id,
                    "slot_id": template_slot.id,
                    "section_id": section["id"],
                    "display_role": assigned["display_role"],
                    "viewport_bbox": viewport,
                    "fitted_bbox": fitted_box,
                    "fit": "contain",
                    "crop": False,
                    "effective_coverage_ratio": _rounded(coverage),
                    "min_readable_height": measured["min_readable_height"],
                    "readable": (
                        fitted_height + EPSILON
                        >= float(measured["min_readable_height"])
                    ),
                    "caption_content_block_id": caption["block_id"],
                }
            )
            occupied_area += fitted_width * fitted_height
            cursor += fitted_height + template_slot.internal_gap

            block = caption
            caption_style = style_for_content(
                block["type"],
                template.typography_policy,
            )
            laid_out = _layout_text(
                block_id=f"flow-text-{next_text_id:04d}",
                slot_id=template_slot.id,
                section_id=section["id"],
                content_kind=block["type"],
                text=block["text"],
                source_ids=list(block["source_ids"]),
                claim_ids=list(block["claim_ids"]),
                evidence_ids=list(block["evidence_ids"]),
                lineage=block["lineage"],
                content_block_id=block["block_id"],
                x=inner_x,
                y=cursor,
                available_width=inner_width,
                containing_bbox=slot_box,
                geometry_unit=geometry_unit,
                font_family=caption_style.font_family,
                font_role_name=caption_style.font_role,
                font_size_pt=caption_style.font_size_pt,
                minimum_size_pt=caption_style.minimum_size_pt,
                font_weight=caption_style.font_weight,
                line_height_pt=caption_style.line_height_pt,
                alignment=caption_style.alignment,
                measurer=measurer,
            )
            laid_out["typography"]["size_source"] = (
                "svg_flow_template_policy"
            )
            text_blocks.append(laid_out)
            component_ids.append(laid_out["id"])
            next_text_id += 1
            occupied_area += (
                float(laid_out["bbox"]["width"])
                * float(laid_out["bbox"]["height"])
            )
            cursor += (
                float(laid_out["bbox"]["height"])
                + template_slot.internal_gap
            )

        slot_area = float(slot_box["width"]) * float(slot_box["height"])
        slot_records.append(
            {
                "slot_id": template_slot.id,
                "section_id": section["id"],
                "placement": "flow",
                "bbox": slot_box,
                "text_block_ids": component_ids,
                "visual_source_ids": visual_ids,
                "content_occupancy_ratio": _rounded(
                    min(1.0, occupied_area / slot_area)
                ),
            }
        )

    overflow_ids = [
        block["id"] for block in text_blocks if block["overflow"]
    ]
    unreadable_visuals = [
        visual["source_id"] for visual in visuals if not visual["readable"]
    ]
    expected_content_ids = {
        block["block_id"]
        for section in fitted_content["sections"]
        for block in section["content_blocks"]
    }
    laid_out_content_ids = {
        block["content_block_id"]
        for block in text_blocks
        if "content_block_id" in block
    }
    errors: list[dict[str, Any]] = []
    if expected_content_ids != laid_out_content_ids:
        errors.append(
            {
                "code": "FITTED_CONTENT_COVERAGE",
                "message": "not every fitted content block was laid out",
                "missing": sorted(
                    expected_content_ids - laid_out_content_ids
                ),
                "extra": sorted(
                    laid_out_content_ids - expected_content_ids
                ),
            }
        )
    if overflow_ids:
        errors.append(
            {
                "code": "TEXT_OVERFLOW",
                "message": "one or more text blocks overflow",
                "text_block_ids": overflow_ids,
            }
        )
    if unreadable_visuals:
        errors.append(
            {
                "code": "FIGURE_BELOW_MIN_READABLE",
                "message": "one or more visuals are below readable height",
                "source_ids": unreadable_visuals,
            }
        )
    if (
        float(header["vertical_fill_ratio"]) + EPSILON
        < template.typography_policy.header_vertical_fill_min_ratio
    ):
        errors.append(
            {
                "code": "HEADER_VERTICAL_FILL_TOO_LOW",
                "message": (
                    "header title/author group does not meet the configured "
                    "vertical fill ratio"
                ),
                "actual_ratio": header["vertical_fill_ratio"],
                "minimum_ratio": (
                    template.typography_policy.header_vertical_fill_min_ratio
                ),
            }
        )

    result = {
        "artifact_type": (
            "paper2poster.experimental.svg_flow.flow_text_layout"
        ),
        "schema_version": FLOW_TEXT_LAYOUT_VERSION,
        "document_id": assignment["document_id"],
        "source": dict(source or {}),
        "provenance": {
            "method": "deterministic_flow_typography",
            "module": "experimental_svg_flow_typography",
            "skill": "paper2poster",
            "skill_version": "1.0.0",
            "generated_at": generated_at or _utc_now(),
        },
        "template": {
            "template_id": template.template_id,
            "template_version": template.template_version,
        },
        "coordinate_system": {
            "origin": "top_left",
            "geometry_unit": geometry_unit,
            "font_unit": "pt",
        },
        "measurement": {
            "engine": measurer.name,
            "engine_version": measurer.version,
            "mode": measurer.mode,
            "font_dependency": "none",
            "design_system_id": DESIGN_SYSTEM_ID,
            "design_system_version": DESIGN_SYSTEM_VERSION,
            "font_roles": design_system_snapshot()["font_roles"],
            "flow_typography_policy": (
                template.typography_policy.as_dict()
            ),
            "font_size_reduction_used": False,
        },
        "header": header,
        "text_blocks": text_blocks,
        "visuals": visuals,
        "slots": slot_records,
        "quality": {
            "status": "complete" if not errors else "failed",
            "coverage": {
                "expected_section_count": len(fitted_content["sections"]),
                "laid_out_section_title_count": len(
                    [
                        block
                        for block in text_blocks
                        if block["content_kind"] == "section_title"
                    ]
                ),
                "expected_content_block_count": len(expected_content_ids),
                "laid_out_content_block_count": len(laid_out_content_ids),
                "expected_visual_count": len(
                    [
                        source_id
                        for item in assignment["assignments"]
                        for source_id in item["visual_source_ids"]
                    ]
                ),
                "laid_out_visual_count": len(visuals),
            },
            "overflow": {
                "any_overflow": bool(overflow_ids),
                "overflow_text_block_ids": overflow_ids,
            },
            "font_policy": {
                "font_size_reduction_used": False,
                "below_minimum_font_size_used": False,
            },
            "errors": errors,
            "warnings": [],
        },
    }
    schema_errors = validation_errors(
        result,
        load_json_object(FLOW_TEXT_LAYOUT_SCHEMA_PATH),
    )
    if schema_errors:
        details = "; ".join(
            f"{item['path']}: {item['message']}"
            for item in schema_errors[:20]
        )
        raise FlowTypographyError(
            f"flow_text_layout violates schema: {details}"
        )
    return result


def validate_flow_text_layout(
    value: Mapping[str, Any],
    *,
    assignment: Mapping[str, Any],
    flow_layout: Mapping[str, Any],
    fitted_content: Mapping[str, Any],
    poster_content: Mapping[str, Any],
) -> dict[str, Any]:
    """Validate exact content, identity, geometry, fonts, and coverage."""
    errors = list(
        validation_errors(
            value,
            load_json_object(FLOW_TEXT_LAYOUT_SCHEMA_PATH),
        )
    )
    if value.get("document_id") != assignment.get("document_id"):
        errors.append(
            {
                "code": "DOCUMENT_ID_MISMATCH",
                "path": "$.document_id",
                "message": "text layout and assignment document IDs differ",
            }
        )
    expected_blocks = {
        block["block_id"]: block
        for section in fitted_content["sections"]
        for block in section["content_blocks"]
    }
    actual_blocks = {
        block.get("content_block_id"): block
        for block in value.get("text_blocks", [])
        if block.get("content_block_id")
    }
    if set(actual_blocks) != set(expected_blocks):
        errors.append(
            {
                "code": "FITTED_CONTENT_COVERAGE",
                "path": "$.text_blocks",
                "message": "fitted content block coverage is incomplete",
            }
        )
    for block_id, expected in expected_blocks.items():
        actual = actual_blocks.get(block_id)
        if actual is None:
            continue
        for key in ("text", "source_ids", "claim_ids", "evidence_ids"):
            if actual[key] != expected[key]:
                errors.append(
                    {
                        "code": "FITTED_CONTENT_MUTATED",
                        "path": f"$.text_blocks[{block_id}].{key}",
                        "message": f"{key} differs from fitted content",
                    }
                )
        if actual["lineage"] != expected["lineage"]:
            errors.append(
                {
                    "code": "LINEAGE_MUTATED",
                    "path": f"$.text_blocks[{block_id}].lineage",
                    "message": "content lineage differs from fitted content",
                }
            )
    identity_hash = _canonical_sha256(poster_content["poster_identity"])
    if value.get("header", {}).get("identity_sha256") != identity_hash:
        errors.append(
            {
                "code": "HEADER_IDENTITY_MISMATCH",
                "path": "$.header.identity_sha256",
                "message": "Header identity hash differs from poster_content",
            }
        )
    layout_slots = {
        slot["slot_id"]: slot["bbox"] for slot in flow_layout["slots"]
    }
    for block in value.get("text_blocks", []):
        if block["overflow"]:
            errors.append(
                {
                    "code": "TEXT_OVERFLOW",
                    "path": f"$.text_blocks[{block['id']}]",
                    "message": "text block reports overflow",
                }
            )
        typography = block["typography"]
        if (
            float(typography["font_size_pt"]) + EPSILON
            < float(typography["minimum_size_pt"])
        ):
            errors.append(
                {
                    "code": "FONT_BELOW_MINIMUM",
                    "path": f"$.text_blocks[{block['id']}].typography",
                    "message": "font size is below design minimum",
                }
            )
        slot_box = layout_slots.get(block["slot_id"])
        if slot_box is None or not _contains(slot_box, block["bbox"]):
            errors.append(
                {
                    "code": "TEXT_OUT_OF_SLOT",
                    "path": f"$.text_blocks[{block['id']}].bbox",
                    "message": "text block is outside its final Slot",
                }
            )
    for visual in value.get("visuals", []):
        slot_box = layout_slots.get(visual["slot_id"])
        if (
            slot_box is None
            or not _contains(slot_box, visual["viewport_bbox"])
            or not _contains(visual["viewport_bbox"], visual["fitted_bbox"])
        ):
            errors.append(
                {
                    "code": "FIGURE_OUT_OF_SLOT",
                    "path": f"$.visuals[{visual['source_id']}]",
                    "message": "visual geometry is outside its Slot/viewport",
                }
            )
        if not visual["readable"]:
            errors.append(
                {
                    "code": "FIGURE_BELOW_MIN_READABLE",
                    "path": f"$.visuals[{visual['source_id']}]",
                    "message": "visual is below minimum readable height",
                }
            )
    return {
        "artifact_type": (
            "paper2poster.experimental.svg_flow."
            "flow_text_layout_validation_report"
        ),
        "schema_version": FLOW_TEXT_LAYOUT_VERSION,
        "document_id": value.get("document_id"),
        "valid": not errors,
        "checks": {
            "schema": not any(
                item["code"] == "JSON_SCHEMA" for item in errors
            ),
            "source_text_preserved": not any(
                item["code"] == "FITTED_CONTENT_MUTATED"
                for item in errors
            ),
            "lineage_preserved": not any(
                item["code"] == "LINEAGE_MUTATED" for item in errors
            ),
            "content_coverage_complete": not any(
                item["code"] == "FITTED_CONTENT_COVERAGE"
                for item in errors
            ),
            "header_identity_preserved": not any(
                item["code"] == "HEADER_IDENTITY_MISMATCH"
                for item in errors
            ),
            "no_text_overflow": not any(
                item["code"] == "TEXT_OVERFLOW" for item in errors
            ),
            "minimum_font_size": not any(
                item["code"] == "FONT_BELOW_MINIMUM"
                for item in errors
            ),
            "geometry_inside_slots": not any(
                item["code"] in {"TEXT_OUT_OF_SLOT", "FIGURE_OUT_OF_SLOT"}
                for item in errors
            ),
            "figure_readability": not any(
                item["code"] == "FIGURE_BELOW_MIN_READABLE"
                for item in errors
            ),
        },
        "errors": errors,
        "warnings": [],
    }


def build_flow_text_layout(
    *,
    template: ParsedTemplate,
    assignment_path: str | Path,
    flow_layout_path: str | Path,
    fitted_content_path: str | Path,
    poster_content_path: str | Path,
    output_path: str | Path,
    validation_report_path: str | Path,
) -> tuple[dict[str, Any], dict[str, Any]]:
    assignment = load_json_object(assignment_path)
    flow_layout = load_json_object(flow_layout_path)
    fitted_content = load_json_object(fitted_content_path)
    poster_content = load_json_object(poster_content_path)
    source_paths = {
        "slot_assignment": Path(assignment_path).expanduser().resolve(),
        "flow_layout": Path(flow_layout_path).expanduser().resolve(),
        "fitted_content": Path(fitted_content_path).expanduser().resolve(),
        "poster_content_identity": Path(
            poster_content_path
        ).expanduser().resolve(),
    }
    value = compute_flow_text_layout(
        template=template,
        assignment=assignment,
        flow_layout=flow_layout,
        fitted_content=fitted_content,
        poster_content=poster_content,
        source={
            name: {
                "path": path.name,
                "sha256": file_sha256(path),
            }
            for name, path in source_paths.items()
        },
    )
    report = validate_flow_text_layout(
        value,
        assignment=assignment,
        flow_layout=flow_layout,
        fitted_content=fitted_content,
        poster_content=poster_content,
    )
    write_json_atomic(output_path, value)
    write_json_atomic(validation_report_path, report)
    return value, report


__all__ = [
    "FLOW_TEXT_LAYOUT_SCHEMA_PATH",
    "FlowTypographyError",
    "build_flow_text_layout",
    "compute_flow_text_layout",
    "validate_flow_text_layout",
]
