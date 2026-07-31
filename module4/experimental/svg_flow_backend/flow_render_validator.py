"""Independent full validator for an experimental SVG Flow render."""

from __future__ import annotations

import base64
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any, Mapping
import xml.etree.ElementTree as ET

from module3.common import (
    file_sha256,
    load_json_object,
    validation_errors,
    write_json_atomic,
)
from module4.text_measurement import points_to_unit

from .agent_common import SCHEMA_ROOT
from .flow_renderer import FLOW_BACKEND_ID, FLOW_BACKEND_VERSION
from .models import Box, ParsedTemplate
from .template_parser import SVG_NS


FLOW_RENDER_REPORT_VERSION = "1.0.0"
FLOW_RENDER_REPORT_SCHEMA_PATH = (
    SCHEMA_ROOT / "flow-render-report.schema.json"
)
EPSILON = 0.02
CHECK_NAMES = (
    "svg_xml",
    "canvas_viewbox",
    "slot_coverage",
    "section_slot_consistency",
    "selected_visuals",
    "asset_hashes",
    "text_overflow",
    "minimum_font_size",
    "flow_order",
    "anchored_geometry",
    "column_bounds",
    "slot_overlap",
    "figure_coverage",
    "figure_readability",
    "captions",
    "header",
    "required_slots",
    "fitted_content_coverage",
    "slot_content_fit",
    "input_artifact_hashes",
    "layout_geometry",
)


class FlowRenderValidationError(RuntimeError):
    """Raised when the validation process itself cannot run."""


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


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _close(first: float, second: float) -> bool:
    return abs(float(first) - float(second)) <= EPSILON


def _bbox_close(
    first: Mapping[str, Any],
    second: Mapping[str, Any],
) -> bool:
    return all(_close(first[key], second[key]) for key in Box.__dataclass_fields__)


def _area(box: Mapping[str, Any]) -> float:
    return float(box["width"]) * float(box["height"])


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


def _overlap(
    first: Mapping[str, Any],
    second: Mapping[str, Any],
) -> bool:
    return (
        float(first["x"]) < float(second["x"]) + float(second["width"]) - EPSILON
        and float(second["x"]) < float(first["x"]) + float(first["width"]) - EPSILON
        and float(first["y"]) < float(second["y"]) + float(second["height"]) - EPSILON
        and float(second["y"]) < float(first["y"]) + float(first["height"]) - EPSILON
    )


def _svg_bbox(
    element: ET.Element,
    *,
    prefix: str = "data-bbox-",
) -> dict[str, float] | None:
    try:
        return {
            key: float(element.attrib[f"{prefix}{key}"])
            for key in Box.__dataclass_fields__
        }
    except (KeyError, ValueError):
        return None


def _element_bbox(element: ET.Element) -> dict[str, float] | None:
    try:
        return {
            key: float(element.attrib[key])
            for key in Box.__dataclass_fields__
        }
    except (KeyError, ValueError):
        return None


def _safe_asset_path(registry_path: Path, relative_value: str) -> Path | None:
    relative = Path(relative_value)
    if relative.is_absolute() or ".." in relative.parts:
        return None
    root = registry_path.parent.resolve()
    resolved = (root / relative).resolve()
    try:
        resolved.relative_to(root)
    except ValueError:
        return None
    return resolved


def _normalize_text(value: str) -> str:
    return " ".join(value.split())


class _Checks:
    def __init__(self) -> None:
        self.issues: list[dict[str, Any]] = []

    def add(
        self,
        check: str,
        code: str,
        message: str,
        *,
        path: str = "$",
        severity: str = "error",
        context: Mapping[str, Any] | None = None,
    ) -> None:
        issue: dict[str, Any] = {
            "check": check,
            "code": code,
            "severity": severity,
            "path": path,
            "message": message,
        }
        if context:
            issue["context"] = dict(context)
        self.issues.append(issue)

    def status(self) -> dict[str, dict[str, Any]]:
        result: dict[str, dict[str, Any]] = {}
        for name in CHECK_NAMES:
            relevant = [
                issue
                for issue in self.issues
                if issue["check"] == name
                and issue["severity"] == "error"
            ]
            result[name] = {
                "status": "passed" if not relevant else "failed",
                "issue_count": len(relevant),
            }
        return result


def validate_flow_render(
    *,
    template: ParsedTemplate,
    assignment: Mapping[str, Any],
    flow_layout: Mapping[str, Any],
    fitted_content: Mapping[str, Any],
    flow_text_layout: Mapping[str, Any],
    poster_assets: Mapping[str, Any],
    poster_content: Mapping[str, Any],
    manifest: Mapping[str, Any],
    svg_path: str | Path,
    poster_assets_path: str | Path,
    input_paths: Mapping[str, str | Path],
) -> dict[str, Any]:
    """Validate final SVG independently against all geometry and content truth."""
    checks = _Checks()
    resolved_svg_path = Path(svg_path).expanduser().resolve()
    resolved_assets_path = Path(poster_assets_path).expanduser().resolve()
    raw = resolved_svg_path.read_bytes()
    lowered = raw.lower()
    root: ET.Element | None = None
    if b"<!doctype" in lowered or b"<!entity" in lowered:
        checks.add(
            "svg_xml",
            "UNSAFE_XML_DECLARATION",
            "DOCTYPE and entity declarations are forbidden",
        )
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        checks.add("svg_xml", "INVALID_XML", str(exc))

    if root is None:
        check_status = checks.status()
        return _report(
            document_id=assignment.get("document_id", ""),
            input_paths=input_paths,
            svg_path=resolved_svg_path,
            checks=checks,
            check_status=check_status,
            metrics={},
        )

    if _local_name(root.tag) != "svg":
        checks.add("svg_xml", "SVG_ROOT", "root element is not svg")
    forbidden = {"script", "foreignObject", "iframe", "object"}
    for element in root.iter():
        if _local_name(element.tag) in forbidden:
            checks.add(
                "svg_xml",
                "UNSAFE_SVG_ELEMENT",
                f"forbidden SVG element {_local_name(element.tag)!r}",
            )
        for key, value in element.attrib.items():
            name = _local_name(key).lower()
            if name.startswith("on"):
                checks.add(
                    "svg_xml",
                    "UNSAFE_SVG_ATTRIBUTE",
                    f"forbidden event attribute {name!r}",
                )
            if name == "href" and value.startswith(
                ("http:", "https:", "//", "file:")
            ):
                checks.add(
                    "svg_xml",
                    "EXTERNAL_RESOURCE",
                    "external SVG resources are forbidden",
                )

    expected_viewbox = (
        0.0,
        0.0,
        float(template.canvas.width),
        float(template.canvas.height),
    )
    try:
        actual_viewbox = tuple(float(value) for value in root.attrib["viewBox"].split())
    except (KeyError, ValueError):
        actual_viewbox = ()
    if (
        len(actual_viewbox) != 4
        or any(
            not _close(actual, expected)
            for actual, expected in zip(actual_viewbox, expected_viewbox)
        )
    ):
        checks.add(
            "canvas_viewbox",
            "VIEWBOX_MISMATCH",
            "SVG viewBox differs from the Template canvas",
        )
    expected_width = f"{template.canvas.width:g}{template.unit}"
    expected_height = f"{template.canvas.height:g}{template.unit}"
    if root.get("width") != expected_width or root.get("height") != expected_height:
        checks.add(
            "canvas_viewbox",
            "CANVAS_SIZE_MISMATCH",
            "SVG width/height differ from the Template canvas",
            context={
                "expected_width": expected_width,
                "expected_height": expected_height,
            },
        )
    if (
        root.get("data-p2p-flow-backend-id") != FLOW_BACKEND_ID
        or root.get("data-p2p-flow-backend-version")
        != FLOW_BACKEND_VERSION
        or root.get("data-p2p-template-id") != template.template_id
    ):
        checks.add(
            "canvas_viewbox",
            "ROOT_PROVENANCE_MISMATCH",
            "SVG root backend/template provenance is incomplete",
        )

    svg_slots_list = [
        element
        for element in root.iter()
        if element.get("data-p2p-slot") == "true"
    ]
    svg_slots: dict[str, ET.Element] = {}
    for element in svg_slots_list:
        slot_id = element.get("data-p2p-slot-id", "")
        if slot_id in svg_slots:
            checks.add(
                "slot_coverage",
                "DUPLICATE_SLOT",
                f"Slot {slot_id!r} occurs more than once",
            )
        svg_slots[slot_id] = element
    template_slot_ids = {slot.id for slot in template.slots}
    if set(svg_slots) != template_slot_ids:
        checks.add(
            "slot_coverage",
            "SLOT_SET_MISMATCH",
            "final SVG Slot IDs do not exactly cover the Template",
            context={
                "missing": sorted(template_slot_ids - set(svg_slots)),
                "extra": sorted(set(svg_slots) - template_slot_ids),
            },
        )

    layout_slots = {slot["slot_id"]: slot for slot in flow_layout["slots"]}
    assignment_by_slot = {
        item["slot_id"]: item for item in assignment["assignments"]
    }
    for slot in template.slots:
        layout_slot = layout_slots.get(slot.id)
        svg_slot = svg_slots.get(slot.id)
        if layout_slot is None or svg_slot is None:
            continue
        assigned = assignment_by_slot.get(slot.id)
        expected_section = assigned["section_id"] if assigned else ""
        expected_type = assigned["content_type"] if assigned else ""
        if (
            (layout_slot.get("section_id") or "") != expected_section
            or (layout_slot.get("content_type") or "") != expected_type
            or svg_slot.get("data-section-id", "") != expected_section
            or svg_slot.get("data-content-type", "") != expected_type
            or svg_slot.get("data-placement") != slot.placement
        ):
            checks.add(
                "section_slot_consistency",
                "SLOT_ASSIGNMENT_MISMATCH",
                f"Slot {slot.id!r} assignment metadata differs",
                path=f"$.slots.{slot.id}",
            )

    svg_visual_list = [
        element
        for element in root.iter()
        if element.get("data-p2p-role") == "visual"
    ]
    svg_visuals = {
        element.get("data-source-id", ""): element
        for element in svg_visual_list
    }
    selected_visuals = [
        source_id
        for item in assignment["assignments"]
        for source_id in item["visual_source_ids"]
    ]
    if (
        len(svg_visual_list) != len(svg_visuals)
        or set(svg_visuals) != set(selected_visuals)
    ):
        checks.add(
            "selected_visuals",
            "VISUAL_SET_MISMATCH",
            "rendered visuals do not exactly match selected visuals",
        )
    manifest_visuals = {
        item["source_id"]: item for item in manifest.get("visuals", [])
    }
    if set(manifest_visuals) != set(selected_visuals):
        checks.add(
            "selected_visuals",
            "MANIFEST_VISUAL_SET_MISMATCH",
            "manifest visuals do not exactly match selected visuals",
        )

    asset_registry = {
        item["source_id"]: item for item in poster_assets["assets"]
    }
    images = {
        element.get("data-source-id", ""): element
        for element in root.iter()
        if _local_name(element.tag) == "image"
        and element.get("data-source-id")
    }
    for source_id in selected_visuals:
        asset = asset_registry.get(source_id)
        image = images.get(source_id)
        visual = svg_visuals.get(source_id)
        if asset is None or image is None or visual is None:
            checks.add(
                "asset_hashes",
                "ASSET_RENDER_RECORD_MISSING",
                f"selected asset {source_id!r} lacks registry/image metadata",
            )
            continue
        asset_path = _safe_asset_path(resolved_assets_path, asset["path"])
        if asset_path is None or not asset_path.is_file():
            checks.add(
                "asset_hashes",
                "ASSET_PATH_INVALID",
                f"asset path for {source_id!r} is invalid",
            )
            continue
        actual_sha = file_sha256(asset_path)
        if (
            actual_sha != asset["sha256"]
            or image.get("data-asset-sha256") != actual_sha
            or visual.get("data-asset-sha256") != actual_sha
            or manifest_visuals.get(source_id, {}).get("asset_sha256")
            != actual_sha
        ):
            checks.add(
                "asset_hashes",
                "ASSET_HASH_MISMATCH",
                f"asset hash metadata differs for {source_id!r}",
            )
        href = image.get("href") or image.get(
            "{http://www.w3.org/1999/xlink}href"
        )
        prefix = f"data:{asset['media_type']};base64,"
        if not href or not href.startswith(prefix):
            checks.add(
                "asset_hashes",
                "ASSET_NOT_EMBEDDED",
                f"asset {source_id!r} is not a matching data URI",
            )
        else:
            try:
                embedded = base64.b64decode(
                    href[len(prefix) :], validate=True
                )
            except (ValueError, base64.binascii.Error):
                embedded = b""
            if hashlib.sha256(embedded).hexdigest() != actual_sha:
                checks.add(
                    "asset_hashes",
                    "EMBEDDED_ASSET_HASH_MISMATCH",
                    f"embedded bytes differ for {source_id!r}",
                )

    svg_text_list = [
        element
        for element in root.iter()
        if element.get("data-p2p-role") == "text-block"
    ]
    svg_texts = {
        element.get("data-text-block-id", ""): element
        for element in svg_text_list
    }
    text_layout_blocks = {
        block["id"]: block for block in flow_text_layout["text_blocks"]
    }
    if len(svg_text_list) != len(svg_texts):
        checks.add(
            "fitted_content_coverage",
            "DUPLICATE_TEXT_BLOCK",
            "one or more rendered text block IDs are duplicated",
        )
    for block_id, block in text_layout_blocks.items():
        element = svg_texts.get(block_id)
        if block["overflow"] or (
            element is not None
            and element.get("data-overflow") != "false"
        ):
            checks.add(
                "text_overflow",
                "TEXT_OVERFLOW",
                f"text block {block_id!r} reports overflow",
            )
        size = float(block["typography"]["font_size_pt"])
        minimum = float(block["typography"]["minimum_size_pt"])
        if size + EPSILON < minimum:
            checks.add(
                "minimum_font_size",
                "FONT_BELOW_MINIMUM",
                f"text block {block_id!r} is below its minimum font size",
            )
        if element is None:
            checks.add(
                "fitted_content_coverage",
                "TEXT_BLOCK_NOT_RENDERED",
                f"text block {block_id!r} is absent from SVG",
            )
        else:
            try:
                svg_size = float(element.get("data-font-size-pt", "nan"))
                svg_minimum = float(
                    element.get("data-minimum-font-size-pt", "nan")
                )
            except ValueError:
                svg_size = svg_minimum = float("nan")
            if not _close(svg_size, size) or not _close(
                svg_minimum, minimum
            ):
                checks.add(
                    "minimum_font_size",
                    "FONT_METADATA_MISMATCH",
                    f"SVG font metadata differs for {block_id!r}",
                )
            rendered_text = _normalize_text(
                " ".join(
                    child.text or ""
                    for child in element
                    if _local_name(child.tag) == "text"
                )
            )
            if rendered_text != _normalize_text(block["text"]):
                checks.add(
                    "fitted_content_coverage",
                    "TEXT_LAYOUT_CONTENT_MISMATCH",
                    f"rendered text differs from flow_text_layout for {block_id!r}",
                )
            expected_attrs = {
                "data-source-ids": block["source_ids"],
                "data-claim-ids": block["claim_ids"],
                "data-evidence-ids": block["evidence_ids"],
                "data-lineage-block-ids": (
                    (block.get("lineage") or {}).get(
                        "original_content_block_ids", []
                    )
                ),
            }
            for attr, expected_values in expected_attrs.items():
                if element.get(attr, "").split() != expected_values:
                    checks.add(
                        "fitted_content_coverage",
                        "TEXT_LAYOUT_LINEAGE_MISMATCH",
                        f"{attr} differs for {block_id!r}",
                    )
            rendered_lines = [
                child
                for child in element
                if _local_name(child.tag) == "text"
            ]
            if len(rendered_lines) != len(block["line_boxes"]):
                checks.add(
                    "layout_geometry",
                    "TEXT_LINE_COUNT_MISMATCH",
                    f"rendered line count differs for {block_id!r}",
                )
            expected_svg_font_size = points_to_unit(
                size,
                flow_text_layout["coordinate_system"]["geometry_unit"],
            )
            for line, line_box in zip(
                rendered_lines, block["line_boxes"]
            ):
                try:
                    line_x = float(line.get("x", "nan"))
                    line_y = float(line.get("y", "nan"))
                    line_font_size = float(
                        line.get("font-size", "nan")
                    )
                except ValueError:
                    line_x = line_y = line_font_size = float("nan")
                expected_y = (
                    float(line_box["y"])
                    + float(line_box["height"]) * 0.82
                )
                if (
                    line.text != line_box["text"]
                    or not _close(line_x, line_box["x"])
                    or not _close(line_y, expected_y)
                    or not _close(line_font_size, expected_svg_font_size)
                ):
                    checks.add(
                        "layout_geometry",
                        "TEXT_LINE_GEOMETRY_MISMATCH",
                        f"rendered line geometry differs for {block_id!r}",
                    )

    for group in flow_layout["flow_groups"]:
        slots = [layout_slots[slot_id] for slot_id in group["slot_ids"]]
        for previous, current in zip(slots, slots[1:]):
            expected_y = (
                float(previous["bbox"]["y"])
                + float(previous["bbox"]["height"])
                + float(group["gap"]["actual"])
            )
            if not _close(current["bbox"]["y"], expected_y):
                checks.add(
                    "flow_order",
                    "FLOW_POSITION_MISMATCH",
                    f"{current['slot_id']!r} does not follow previous Slot",
                    context={"expected_y": expected_y},
                )
            if int(current["order"]) <= int(previous["order"]):
                checks.add(
                    "flow_order",
                    "FLOW_ORDER_CONFLICT",
                    "flow order is not strictly increasing",
                )

    for slot in template.slots:
        if slot.placement != "anchored":
            continue
        layout_slot = layout_slots.get(slot.id)
        svg_slot = svg_slots.get(slot.id)
        if (
            layout_slot is None
            or svg_slot is None
            or not _bbox_close(
                layout_slot["bbox"], slot.initial_box.as_dict()
            )
            or (_svg_bbox(svg_slot) is None)
            or not _bbox_close(
                _svg_bbox(svg_slot) or {}, slot.initial_box.as_dict()
            )
        ):
            checks.add(
                "anchored_geometry",
                "ANCHORED_ELEMENT_MOVED",
                f"anchored Slot {slot.id!r} moved",
            )

    columns = {column.id: column.box.as_dict() for column in template.columns}
    for slot in template.slots:
        if slot.placement != "flow":
            continue
        layout_slot = layout_slots.get(slot.id)
        column = columns.get(slot.column_id or "")
        if (
            layout_slot is None
            or column is None
            or not _contains(column, layout_slot["bbox"])
        ):
            checks.add(
                "column_bounds",
                "SLOT_OUT_OF_COLUMN",
                f"Slot {slot.id!r} exceeds its Column",
            )
    for group in flow_layout["flow_groups"]:
        group_slots = [
            layout_slots[slot_id]["bbox"] for slot_id in group["slot_ids"]
        ]
        for index, first in enumerate(group_slots):
            for second in group_slots[index + 1 :]:
                if _overlap(first, second):
                    checks.add(
                        "slot_overlap",
                        "FLOW_SLOT_OVERLAP",
                        f"Slots overlap in Flow Group {group['flow_group_id']!r}",
                    )
    all_layout_slots = list(layout_slots.values())
    for index, first in enumerate(all_layout_slots):
        for second in all_layout_slots[index + 1 :]:
            if _overlap(first["bbox"], second["bbox"]):
                checks.add(
                    "slot_overlap",
                    "SLOT_OVERLAP",
                    (
                        f"Slots {first['slot_id']!r} and "
                        f"{second['slot_id']!r} overlap"
                    ),
                )

    text_visuals = {
        item["source_id"]: item for item in flow_text_layout["visuals"]
    }
    for source_id, visual in text_visuals.items():
        svg_visual = svg_visuals.get(source_id)
        slot_box = layout_slots[visual["slot_id"]]["bbox"]
        if (
            not _contains(slot_box, visual["viewport_bbox"])
            or not _contains(visual["viewport_bbox"], visual["fitted_bbox"])
            or not 0 < float(visual["effective_coverage_ratio"]) <= 1.0
        ):
            checks.add(
                "figure_coverage",
                "FIGURE_COVERAGE_INVALID",
                f"figure coverage is invalid for {source_id!r}",
            )
        viewport_area = _area(visual["viewport_bbox"])
        expected_coverage = (
            _area(visual["fitted_bbox"]) / viewport_area
            if viewport_area
            else 0.0
        )
        if not _close(
            visual["effective_coverage_ratio"], expected_coverage
        ):
            checks.add(
                "figure_coverage",
                "FIGURE_COVERAGE_RATIO_MISMATCH",
                f"figure coverage ratio differs for {source_id!r}",
            )
        if svg_visual is not None:
            svg_viewport = _svg_bbox(svg_visual)
            svg_fitted = _svg_bbox(
                svg_visual, prefix="data-fitted-bbox-"
            )
            if (
                svg_viewport is None
                or svg_fitted is None
                or not _bbox_close(svg_viewport, visual["viewport_bbox"])
                or not _bbox_close(svg_fitted, visual["fitted_bbox"])
            ):
                checks.add(
                    "figure_coverage",
                    "FIGURE_SVG_GEOMETRY_MISMATCH",
                    f"figure SVG geometry differs for {source_id!r}",
                )
            image = images.get(source_id)
            image_box = _element_bbox(image) if image is not None else None
            if image_box is None or not _bbox_close(
                image_box, visual["fitted_bbox"]
            ):
                checks.add(
                    "layout_geometry",
                    "FIGURE_IMAGE_GEOMETRY_MISMATCH",
                    f"image geometry differs for {source_id!r}",
                )
        if (
            not visual["readable"]
            or float(visual["fitted_bbox"]["height"]) + EPSILON
            < float(visual["min_readable_height"])
        ):
            checks.add(
                "figure_readability",
                "FIGURE_BELOW_MINIMUM",
                f"figure {source_id!r} is below minimum readable height",
            )

    fitted_blocks = {
        block["block_id"]: block
        for section in fitted_content["sections"]
        for block in section["content_blocks"]
    }
    if template.content_policy.require_exact_module3_text:
        original_sections = {
            section["id"]: section for section in poster_content["sections"]
        }
        for fitted_section in fitted_content["sections"]:
            original_section = original_sections.get(fitted_section["id"])
            if original_section is None:
                checks.add(
                    "fitted_content_coverage",
                    "EXACT_CONTENT_SECTION_MISSING",
                    f"unknown fitted Section {fitted_section['id']!r}",
                )
                continue
            original_by_id = {
                block["block_id"]: block
                for block in original_section["content_blocks"]
            }
            fitted_by_id = {
                block["block_id"]: block
                for block in fitted_section["content_blocks"]
            }
            if (
                set(original_by_id) != set(fitted_by_id)
                or fitted_section["omitted_content_block_ids"]
            ):
                checks.add(
                    "fitted_content_coverage",
                    "EXACT_CONTENT_COVERAGE_MISMATCH",
                    f"Section {fitted_section['id']!r} does not preserve "
                    "every Module 3 content block one-to-one",
                )
            for block_id, original in original_by_id.items():
                fitted = fitted_by_id.get(block_id)
                if fitted is None:
                    continue
                exact_fields = (
                    "text",
                    "type",
                    "source_ids",
                    "claim_ids",
                    "evidence_ids",
                )
                if any(
                    fitted.get(field) != original.get(field)
                    for field in exact_fields
                ) or fitted["lineage"]["compressed"]:
                    checks.add(
                        "fitted_content_coverage",
                        "EXACT_MODULE3_TEXT_MISMATCH",
                        f"fitted block {block_id!r} differs from Module 3",
                    )
    rendered_content: dict[str, ET.Element] = {}
    for element in svg_text_list:
        block_id = element.get("data-content-block-id")
        if block_id:
            if block_id in rendered_content:
                checks.add(
                    "fitted_content_coverage",
                    "CONTENT_BLOCK_RENDERED_TWICE",
                    f"content block {block_id!r} is rendered twice",
                )
            rendered_content[block_id] = element
    if set(rendered_content) != set(fitted_blocks):
        checks.add(
            "fitted_content_coverage",
            "FITTED_CONTENT_SET_MISMATCH",
            "rendered content IDs do not exactly cover fitted content",
            context={
                "missing": sorted(set(fitted_blocks) - set(rendered_content)),
                "extra": sorted(set(rendered_content) - set(fitted_blocks)),
            },
        )
    for block_id, expected in fitted_blocks.items():
        element = rendered_content.get(block_id)
        if element is None:
            continue
        rendered_text = _normalize_text(
            " ".join(
                child.text or ""
                for child in element
                if _local_name(child.tag) == "text"
            )
        )
        if rendered_text != _normalize_text(expected["text"]):
            checks.add(
                "fitted_content_coverage",
                "FITTED_TEXT_MUTATED",
                f"rendered text differs for {block_id!r}",
            )
        expected_attrs = {
            "data-source-ids": expected["source_ids"],
            "data-claim-ids": expected["claim_ids"],
            "data-evidence-ids": expected["evidence_ids"],
            "data-lineage-block-ids": expected["lineage"][
                "original_content_block_ids"
            ],
        }
        for attr, expected_values in expected_attrs.items():
            if element.get(attr, "").split() != expected_values:
                checks.add(
                    "fitted_content_coverage",
                    "LINEAGE_METADATA_MISMATCH",
                    f"{attr} differs for {block_id!r}",
                )

    for source_id, visual in text_visuals.items():
        caption_id = visual["caption_content_block_id"]
        caption = fitted_blocks.get(caption_id)
        if (
            caption is None
            or caption.get("type") != "figure_caption"
            or caption.get("visual_source_id") != source_id
            or caption_id not in rendered_content
        ):
            checks.add(
                "captions",
                "CAPTION_MISSING",
                f"figure {source_id!r} lacks its grounded caption",
            )

    identity = poster_content["poster_identity"]
    if flow_text_layout["header"].get("identity_sha256") != _canonical_sha256(
        identity
    ):
        checks.add(
            "header",
            "HEADER_IDENTITY_HASH_MISMATCH",
            "Header identity hash differs from poster_content",
        )
    expected_header_text = {
        "flow-header-title": identity["display_title"],
        "flow-header-authors": " · ".join(
            item["name"] for item in identity["authors"]
        ),
        "flow-header-affiliations": " · ".join(
            item["name"] for item in identity["affiliations"]
        ),
    }
    for block_id, expected in expected_header_text.items():
        if not expected:
            continue
        element = svg_texts.get(block_id)
        rendered = (
            _normalize_text(
                " ".join(
                    child.text or ""
                    for child in element
                    if _local_name(child.tag) == "text"
                )
            )
            if element is not None
            else ""
        )
        if rendered != _normalize_text(expected):
            checks.add(
                "header",
                "HEADER_TEXT_MISMATCH",
                f"Header block {block_id!r} differs from poster_content",
            )
    if flow_text_layout["header"].get("alignment") != "center":
        checks.add(
            "header",
            "HEADER_NOT_CENTERED",
            "Header title and author group must be centered",
        )
    header_fill = float(
        flow_text_layout["header"].get("vertical_fill_ratio", 0.0)
    )
    if (
        header_fill + EPSILON
        < template.typography_policy.header_vertical_fill_min_ratio
    ):
        checks.add(
            "header",
            "HEADER_VERTICAL_FILL_TOO_LOW",
            "Header identity group does not vertically fill its band",
            context={
                "actual": header_fill,
                "minimum": (
                    template.typography_policy.header_vertical_fill_min_ratio
                ),
            },
        )
    expected_logos = identity["logos"]
    layout_logos = flow_text_layout["header"].get("logos", [])
    svg_logos = [
        element
        for element in root.iter()
        if element.get("data-p2p-role") == "identity-logo"
    ]
    if layout_logos != expected_logos:
        checks.add(
            "header",
            "HEADER_LOGO_METADATA_MISMATCH",
            "flow_text_layout logos differ from poster_content",
        )
    if len(svg_logos) != len(expected_logos):
        checks.add(
            "header",
            "HEADER_LOGO_COVERAGE_MISMATCH",
            "rendered identity logo count differs from source metadata",
        )
    svg_logos_by_id = {
        element.get("data-logo-id", ""): element for element in svg_logos
    }
    for logo in expected_logos:
        element = svg_logos_by_id.get(logo["id"])
        path = _safe_asset_path(resolved_assets_path, logo["path"])
        if element is None or path is None or not path.is_file():
            checks.add(
                "header",
                "HEADER_LOGO_MISSING",
                f"identity logo {logo['id']!r} is not safely rendered",
            )
            continue
        actual = file_sha256(path)
        href = element.get("href") or element.get(
            "{http://www.w3.org/1999/xlink}href"
        )
        prefix = f"data:{logo['media_type']};base64,"
        if (
            actual != logo["sha256"]
            or element.get("data-asset-sha256") != actual
            or not href
            or not href.startswith(prefix)
        ):
            checks.add(
                "header",
                "HEADER_LOGO_HASH_MISMATCH",
                f"identity logo {logo['id']!r} hash/embed metadata differs",
            )
            continue
        try:
            embedded = base64.b64decode(
                href[len(prefix) :],
                validate=True,
            )
        except (ValueError, base64.binascii.Error):
            embedded = b""
        if hashlib.sha256(embedded).hexdigest() != actual:
            checks.add(
                "header",
                "HEADER_LOGO_EMBED_MISMATCH",
                f"identity logo {logo['id']!r} embedded bytes differ",
            )

    for slot in template.slots:
        if (
            slot.placement == "flow"
            and slot.budget.required
            and slot.id not in assignment_by_slot
        ):
            checks.add(
                "required_slots",
                "REQUIRED_SLOT_EMPTY",
                f"required Slot {slot.id!r} is empty",
            )

    assigned_slot_slack: dict[str, float] = {}
    if template.content_policy.fit_assigned_slots_to_content:
        for slot_id in assignment_by_slot:
            layout_slot = layout_slots[slot_id]
            required = float(
                layout_slot["measurement"]["required_height"]
            )
            slack = max(
                0.0,
                float(layout_slot["bbox"]["height"]) - required,
            )
            assigned_slot_slack[slot_id] = round(slack, 4)
            allowed = max(
                template.content_policy.max_internal_blank_height,
                required
                * template.content_policy.max_internal_blank_ratio,
            )
            if slack > allowed + EPSILON:
                checks.add(
                    "slot_content_fit",
                    "EXCESSIVE_INTERNAL_BLANK_SPACE",
                    f"assigned Slot {slot_id!r} retains too much blank height",
                    context={
                        "slack": round(slack, 4),
                        "allowed": round(allowed, 4),
                    },
                )
            events = layout_slot.get("allocation", {}).get("events", [])
            if any(
                item.get("phase") == "distribute_remaining_space"
                for item in events
            ):
                checks.add(
                    "slot_content_fit",
                    "ASSIGNED_SLOT_STRETCHED",
                    f"assigned Slot {slot_id!r} was stretched after fitting",
                )

    manifest_sources = manifest.get("source", {})
    expected_manifest_inputs = {
        "template_svg": template.svg_path,
        "template_manifest": template.manifest_path,
        **{
            key: Path(value).expanduser().resolve()
            for key, value in input_paths.items()
            if key
            in {
                "slot_assignment",
                "flow_layout",
                "fitted_content",
                "flow_text_layout",
                "poster_assets",
            }
        },
        "svg": resolved_svg_path,
    }
    for name, path in expected_manifest_inputs.items():
        entry = manifest_sources.get(name)
        if (
            entry is None
            or entry.get("sha256") != file_sha256(path)
            or entry.get("path") != path.name
        ):
            checks.add(
                "input_artifact_hashes",
                "INPUT_HASH_MISMATCH",
                f"manifest hash/path differs for {name!r}",
            )

    manifest_schema_errors = validation_errors(
        manifest,
        load_json_object(
            SCHEMA_ROOT / "flow-render-manifest.schema.json"
        ),
    )
    for error in manifest_schema_errors:
        checks.add(
            "input_artifact_hashes",
            "MANIFEST_SCHEMA",
            error["message"],
            path=error["path"],
        )

    for slot_id, expected in layout_slots.items():
        element = svg_slots.get(slot_id)
        svg_box = _svg_bbox(element) if element is not None else None
        slot_box_element = next(
            (
                child
                for child in element.iter()
                if child.get("data-p2p-slot-box") == "true"
            ),
            None,
        ) if element is not None else None
        surface_box = (
            _element_bbox(slot_box_element)
            if slot_box_element is not None
            else None
        )
        if (
            svg_box is None
            or surface_box is None
            or not _bbox_close(svg_box, expected["bbox"])
            or not _bbox_close(surface_box, expected["bbox"])
        ):
            checks.add(
                "layout_geometry",
                "SLOT_GEOMETRY_MISMATCH",
                f"final geometry differs for Slot {slot_id!r}",
            )
    for block_id, expected in text_layout_blocks.items():
        element = svg_texts.get(block_id)
        svg_box = _svg_bbox(element) if element is not None else None
        if svg_box is None or not _bbox_close(svg_box, expected["bbox"]):
            checks.add(
                "layout_geometry",
                "TEXT_GEOMETRY_MISMATCH",
                f"final text geometry differs for {block_id!r}",
            )

    slot_area = sum(
        float(slot["bbox"]["width"]) * float(slot["bbox"]["height"])
        for slot in flow_layout["slots"]
        if slot["placement"] == "flow"
        and slot.get("section_id") is not None
    )
    visual_area = sum(
        float(item["fitted_bbox"]["width"])
        * float(item["fitted_bbox"]["height"])
        for item in flow_text_layout["visuals"]
    )
    text_area = sum(
        float(item["bbox"]["width"]) * float(item["bbox"]["height"])
        for item in flow_text_layout["text_blocks"]
        if item.get("section_id") is not None
    )
    hero_sources = {
        source_id
        for item in assignment["assignments"]
        if item["display_role"] == "hero"
        for source_id in item["visual_source_ids"]
    }
    hero_slot_ids = {
        item["slot_id"]
        for item in assignment["assignments"]
        if item["display_role"] == "hero"
    }
    hero_area = sum(
        float(item["fitted_bbox"]["width"])
        * float(item["fitted_bbox"]["height"])
        for item in flow_text_layout["visuals"]
        if item["source_id"] in hero_sources
    )
    hero_slot_area = sum(
        float(item["bbox"]["width"]) * float(item["bbox"]["height"])
        for item in flow_layout["slots"]
        if item["slot_id"] in hero_slot_ids
    )
    metrics = {
        "canvas_area": round(
            float(template.canvas.width) * float(template.canvas.height), 4
        ),
        "slot_count": len(layout_slots),
        "assigned_section_count": len(assignment["assignments"]),
        "rendered_text_block_count": len(svg_text_list),
        "rendered_content_block_count": len(rendered_content),
        "rendered_visual_count": len(svg_visual_list),
        "selected_visual_count": len(selected_visuals),
        "visual_area": round(visual_area, 4),
        "hero_visual_area": round(hero_area, 4),
        "hero_focal_ratio": round(hero_area / hero_slot_area, 6)
        if hero_slot_area
        else 0.0,
        "effective_image_coverage_mean": round(
            sum(
                float(item["effective_coverage_ratio"])
                for item in flow_text_layout["visuals"]
            )
            / max(1, len(flow_text_layout["visuals"])),
            6,
        ),
        "assigned_slot_area": round(slot_area, 4),
        "content_area": round(text_area + visual_area, 4),
        "geometric_whitespace_ratio": round(
            max(0.0, 1.0 - (text_area + visual_area) / slot_area), 6
        )
        if slot_area
        else 1.0,
        "minimum_font_size_pt": min(
            (
                float(item["typography"]["font_size_pt"])
                for item in flow_text_layout["text_blocks"]
            ),
            default=0.0,
        ),
        "overflow_count": sum(
            1 for item in flow_text_layout["text_blocks"] if item["overflow"]
        ),
        "section_occupancy": {
            item["section_id"]: item["content_occupancy_ratio"]
            for item in flow_text_layout["slots"]
            if item["section_id"] is not None
        },
        "assigned_slot_internal_blank_height": assigned_slot_slack,
        "max_assigned_slot_internal_blank_height": max(
            assigned_slot_slack.values(),
            default=0.0,
        ),
        "visual_areas": {
            item["source_id"]: round(
                float(item["fitted_bbox"]["width"])
                * float(item["fitted_bbox"]["height"]),
                4,
            )
            for item in flow_text_layout["visuals"]
        },
    }
    check_status = checks.status()
    return _report(
        document_id=assignment["document_id"],
        input_paths=input_paths,
        svg_path=resolved_svg_path,
        checks=checks,
        check_status=check_status,
        metrics=metrics,
    )


def _report(
    *,
    document_id: str,
    input_paths: Mapping[str, str | Path],
    svg_path: Path,
    checks: _Checks,
    check_status: Mapping[str, Any],
    metrics: Mapping[str, Any],
) -> dict[str, Any]:
    errors = [
        issue for issue in checks.issues if issue["severity"] == "error"
    ]
    warnings = [
        issue for issue in checks.issues if issue["severity"] == "warning"
    ]
    failed = sum(
        1 for value in check_status.values() if value["status"] == "failed"
    )
    source = {
        name: {
            "path": Path(path).expanduser().resolve().name,
            "sha256": file_sha256(Path(path).expanduser().resolve()),
        }
        for name, path in input_paths.items()
    }
    source["svg"] = {
        "path": svg_path.name,
        "sha256": file_sha256(svg_path),
    }
    result = {
        "artifact_type": (
            "paper2poster.experimental.svg_flow.flow_render_report"
        ),
        "schema_version": FLOW_RENDER_REPORT_VERSION,
        "document_id": document_id,
        "validation_mode": "full",
        "source": source,
        "provenance": {
            "method": "independent_full_validation",
            "module": "experimental_svg_flow_render_validator",
            "flow_backend_version": FLOW_BACKEND_VERSION,
            "generated_at": _utc_now(),
        },
        "valid": not errors,
        "status": "passed" if not errors else "failed",
        "checks": dict(check_status),
        "metrics": dict(metrics),
        "issues": checks.issues,
        "summary": {
            "error_count": len(errors),
            "warning_count": len(warnings),
            "failed_check_count": failed,
        },
    }
    schema_errors = validation_errors(
        result,
        load_json_object(FLOW_RENDER_REPORT_SCHEMA_PATH),
    )
    if schema_errors:
        details = "; ".join(
            f"{item['path']}: {item['message']}"
            for item in schema_errors[:20]
        )
        raise FlowRenderValidationError(
            f"flow_render_report violates schema: {details}"
        )
    return result


def build_flow_render_report(
    *,
    template: ParsedTemplate,
    assignment_path: str | Path,
    flow_layout_path: str | Path,
    fitted_content_path: str | Path,
    flow_text_layout_path: str | Path,
    poster_assets_path: str | Path,
    poster_content_path: str | Path,
    manifest_path: str | Path,
    svg_path: str | Path,
    output_path: str | Path,
    extra_input_paths: Mapping[str, str | Path] | None = None,
) -> dict[str, Any]:
    paths: dict[str, Path] = {
        "slot_assignment": Path(assignment_path).expanduser().resolve(),
        "flow_layout": Path(flow_layout_path).expanduser().resolve(),
        "fitted_content": Path(fitted_content_path).expanduser().resolve(),
        "flow_text_layout": Path(flow_text_layout_path).expanduser().resolve(),
        "poster_assets": Path(poster_assets_path).expanduser().resolve(),
        "poster_content": Path(poster_content_path).expanduser().resolve(),
        "flow_render_manifest": Path(manifest_path).expanduser().resolve(),
    }
    for name, value in (extra_input_paths or {}).items():
        paths[name] = Path(value).expanduser().resolve()
    report = validate_flow_render(
        template=template,
        assignment=load_json_object(paths["slot_assignment"]),
        flow_layout=load_json_object(paths["flow_layout"]),
        fitted_content=load_json_object(paths["fitted_content"]),
        flow_text_layout=load_json_object(paths["flow_text_layout"]),
        poster_assets=load_json_object(paths["poster_assets"]),
        poster_content=load_json_object(paths["poster_content"]),
        manifest=load_json_object(paths["flow_render_manifest"]),
        svg_path=svg_path,
        poster_assets_path=paths["poster_assets"],
        input_paths=paths,
    )
    write_json_atomic(output_path, report)
    return report


__all__ = [
    "CHECK_NAMES",
    "FLOW_RENDER_REPORT_SCHEMA_PATH",
    "FlowRenderValidationError",
    "build_flow_render_report",
    "validate_flow_render",
]
