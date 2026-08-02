"""Primitive-level deterministic vertical reflow for hierarchical posters."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any, Mapping

from .hierarchical_common import EPSILON, LAYOUT_VERSION, PROFILE, issue, schema_errors, source_record
from .models import ParsedTemplate


CONTAINER_TYPES = {
    "Canvas", "Header", "Column", "TemplateSlot", "MacroSection", "MacroBody",
    "MacroSectionFragment", "Subsection", "FigureBundle", "ExampleBox",
}


def _bbox(x: float, y: float, width: float, height: float) -> dict[str, float]:
    return {"x": round(x, 4), "y": round(y, 4), "width": round(width, 4), "height": round(height, 4)}


def _object(
    object_id: str,
    parent_id: str | None,
    object_type: str,
    box: Mapping[str, float],
    flow_order: int,
    *,
    source: str,
    hashes: Mapping[str, str],
    visibility: str = "visible",
    **extra: Any,
) -> dict[str, Any]:
    value = {
        "id": object_id,
        "parent_id": parent_id,
        "object_type": object_type,
        "bbox": {key: round(float(box[key]), 4) for key in ("x", "y", "width", "height")},
        "flow_order": flow_order,
        "visibility": visibility,
        "geometry_source": source,
        "input_hash_references": dict(hashes),
    }
    value.update(extra)
    return value


def _height_for_primitive(record: Mapping[str, Any], variant: str) -> float:
    key = "compact_intrinsic_height" if variant == "compact" else "standard_intrinsic_height"
    return float(record[key])


def _insets_for_record(record: Mapping[str, Any], variant: str) -> dict[str, Any]:
    key = "compact_insets" if variant == "compact" else "standard_insets"
    value = record.get(key)
    if value is None:
        padding_key = "compact_padding" if variant == "compact" else "standard_padding"
        padding = float(record[padding_key])
        return {"padding_top": padding, "padding_right": padding, "padding_bottom": padding, "padding_left": padding, "item_gap": 0.0, "label_body_gap": 0.0, "column_gap": 0.0, "border_inset_policy": "legacy_bbox_edge", "stroke_width": 0.0}
    return {key: (str(raw) if key == "border_inset_policy" else float(raw)) for key, raw in value.items()}


def _content_origin(box: Mapping[str, Any], insets: Mapping[str, Any]) -> tuple[float, float]:
    half_stroke = float(insets["stroke_width"]) / 2.0
    return float(box["x"]) + half_stroke + float(insets["padding_left"]), float(box["y"]) + half_stroke + float(insets["padding_top"])


def _content_width(box: Mapping[str, Any], insets: Mapping[str, Any]) -> float:
    return float(box["width"]) - float(insets["stroke_width"]) - float(insets["padding_left"]) - float(insets["padding_right"])


def _section_intrinsic_height(
    section: Mapping[str, Any],
    *,
    macro_measure: Mapping[str, Any],
    subsection_by_id: Mapping[str, Mapping[str, Any]],
    primitive_by_id: Mapping[str, Mapping[str, Any]],
    geometry: Mapping[str, Any],
    variant: str,
) -> float:
    subsection_gap = float(geometry["minimum_subsection_gap"] if variant == "compact" else geometry["subsection_gap"])
    primitive_gap = float(geometry["primitive_gap"])
    header_key = "compact_intrinsic_header_height" if variant == "compact" else "intrinsic_header_height"
    height = float(macro_measure[header_key])
    subsection_heights = []
    for subsection in section["subsections"]:
        current = float(subsection_by_id[subsection["subsection_id"]][header_key])
        primitives = subsection["primitives"]
        if primitives:
            current += float(geometry["subsection_header_policy"].get("header_to_first_primitive_gap", 0.0))
        current += sum(_height_for_primitive(primitive_by_id[item["primitive_id"]], variant) for item in primitives)
        current += primitive_gap * max(0, len(primitives) - 1)
        subsection_heights.append(current)
    height += sum(subsection_heights) + subsection_gap * max(0, len(subsection_heights) - 1)
    return round(height, 4)


def _slot_requirements(
    *,
    template: ParsedTemplate,
    fitted: Mapping[str, Any],
    measurement: Mapping[str, Any],
    variant: str,
) -> dict[str, float]:
    geometry = template.hierarchical_geometry or {}
    macro_by_id = {item["macro_section_id"]: item for item in measurement["macro_sections"]}
    subsection_by_id = {item["subsection_id"]: item for item in measurement["subsections"]}
    primitive_by_id = {item["primitive_id"]: item for item in measurement["primitives"]}
    result: dict[str, float] = {}
    for projection in fitted["slot_projections"]:
        slot = template.slot_by_id[projection["target_slot_id"]]
        content_height = _section_intrinsic_height(
            projection["macro_section"],
            macro_measure=macro_by_id[projection["macro_section_id"]],
            subsection_by_id=subsection_by_id,
            primitive_by_id=primitive_by_id,
            geometry=geometry,
            variant=variant,
        )
        result[slot.id] = round(max(slot.height_policy.min_height, content_height + 2 * slot.padding), 4)
    return result


def _select_variants(
    *, template: ParsedTemplate, fitted: Mapping[str, Any], measurement: Mapping[str, Any]
) -> tuple[dict[str, str], dict[str, float], list[dict[str, Any]], list[dict[str, Any]]]:
    standard = _slot_requirements(template=template, fitted=fitted, measurement=measurement, variant="standard")
    compact = _slot_requirements(template=template, fitted=fitted, measurement=measurement, variant="compact")
    assigned = set(standard)
    variants = {slot_id: "standard" for slot_id in assigned}
    heights = dict(standard)
    repair_log: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []
    slot_capabilities = {item["slot_id"]: item for item in (template.hierarchical_capabilities or {})["slot_capabilities"]}
    for group in template.flow_groups:
        active = [slot_id for slot_id in group.slot_ids if slot_id in assigned]
        standard_total = sum(standard[slot_id] for slot_id in active) + group.gap * max(0, len(active) - 1)
        max_violation = any(standard[slot_id] > float(slot_capabilities[slot_id].get("max_hierarchical_height", template.slot_by_id[slot_id].height_policy.max_height)) + EPSILON for slot_id in active)
        if standard_total > group.box.height + EPSILON or max_violation:
            for slot_id in active:
                variants[slot_id] = "compact"
                heights[slot_id] = compact[slot_id]
            repair_log.append({
                "repair": "compact_internal_spacing",
                "flow_group_id": group.id,
                "font_reduction": False,
                "content_changed": False,
                "before_height": round(standard_total, 4),
                "after_height": round(sum(compact[slot_id] for slot_id in active) + group.min_gap * max(0, len(active) - 1), 4),
            })
        gap = group.min_gap if any(variants[slot_id] == "compact" for slot_id in active) else group.gap
        total = sum(heights[slot_id] for slot_id in active) + gap * max(0, len(active) - 1)
        for slot_id in active:
            slot = template.slot_by_id[slot_id]
            maximum_height = float(slot_capabilities[slot_id].get("max_hierarchical_height", slot.height_policy.max_height))
            if heights[slot_id] > maximum_height + EPSILON:
                issues.append(issue("SLOT_MAX_HEIGHT_OVERFLOW", f"$.slots[{slot_id}]", "Intrinsic hierarchical content exceeds the manifest hierarchical Slot maximum", context={"required_height": heights[slot_id], "maximum_height": maximum_height}))
        if total > group.box.height + EPSILON:
            issues.append(issue("FLOW_GROUP_OVERFLOW", f"$.flow_groups[{group.id}]", "Required Slot heights exceed the fixed flow-group bounds after permitted repairs", context={"required_height": round(total, 4), "available_height": group.box.height}))
    return variants, heights, repair_log, issues


def _add_text_geometry(
    objects: list[dict[str, Any]],
    *,
    object_id: str,
    parent_id: str,
    object_type: str,
    measurement: Mapping[str, Any],
    x: float,
    y: float,
    width: float,
    flow_order: int,
    hashes: Mapping[str, str],
    height_override: float | None = None,
) -> float:
    height = float(height_override if height_override is not None else measurement["intrinsic_height"])
    objects.append(_object(object_id, parent_id, object_type, _bbox(x, y, width, height), flow_order, source="typography_measurement", hashes=hashes, measurement_id=measurement["measurement_id"]))
    return height


def _place_section(
    *,
    objects: list[dict[str, Any]],
    projection: Mapping[str, Any],
    slot_box: Mapping[str, float],
    slot: Any,
    measurement: Mapping[str, Any],
    variant: str,
    geometry: Mapping[str, Any],
    hashes: Mapping[str, str],
) -> None:
    section = projection["macro_section"]
    macro_id = section["section_id"]
    fragment_id = str(projection.get("fragment_id", macro_id))
    header_mode = str(projection.get("macro_header_mode", "home"))
    container_id = macro_id if header_mode == "home" else fragment_id
    macro_measure = next((item for item in measurement["macro_sections"] if item["macro_section_id"] == macro_id), None)
    subsection_by_id = {item["subsection_id"]: item for item in measurement["subsections"]}
    primitive_by_id = {item["primitive_id"]: item for item in measurement["primitives"]}
    text_by_id = {item["measurement_id"]: item for item in measurement["text_units"]}
    inset_x = float(slot_box["x"]) + slot.padding
    inset_width = float(slot_box["width"]) - 2 * slot.padding
    macro_height = float(slot_box["height"]) - 2 * slot.padding
    macro_y = float(slot_box["y"]) + slot.padding
    objects.append(_object(container_id, slot.id, "MacroSection" if header_mode == "home" else "MacroSectionFragment", _bbox(inset_x, macro_y, inset_width, macro_height), int(projection.get("flow_order", section["reading_order"])), source="vertical_reflow", hashes=hashes, macro_type=section["macro_type"], logical_macro_section_id=macro_id, fragment_id=fragment_id, macro_header_mode=header_mode))
    header_key = "compact_intrinsic_header_height" if variant == "compact" else "intrinsic_header_height"
    header_height = float(macro_measure[header_key]) if header_mode == "home" and macro_measure is not None else 0.0
    if header_mode == "home":
        if macro_measure is None:
            raise ValueError(f"Missing Macro Header measurement for {macro_id}")
        header_id = f"macro-header-{macro_id}"
        objects.append(_object(header_id, container_id, "MacroHeader", _bbox(inset_x, macro_y, inset_width, header_height), 1, source="typography_measurement", hashes=hashes, measurement_id=macro_measure["measurement_id"]))
        macro_text = text_by_id[macro_measure["measurement_id"]]
        macro_policy = geometry["macro_header_policy"]
        macro_vertical_padding = macro_policy["compact_vertical_padding"] if variant == "compact" else macro_policy["vertical_padding"]
        _add_text_geometry(objects, object_id=f"text-region-{macro_measure['measurement_id']}", parent_id=header_id, object_type="TextRegion", measurement=macro_text, x=inset_x + macro_policy["horizontal_padding"], y=macro_y + macro_vertical_padding, width=inset_width - 2 * macro_policy["horizontal_padding"], flow_order=1, hashes=hashes)
    body_y = macro_y + header_height
    body_height = macro_height - header_height
    body_id = f"macro-body-{container_id}"
    objects.append(_object(body_id, container_id, "MacroBody", _bbox(inset_x, body_y, inset_width, body_height), 2, source="vertical_reflow", hashes=hashes, logical_macro_section_id=macro_id, fragment_id=fragment_id))
    subsection_gap = float(geometry["minimum_subsection_gap"] if variant == "compact" else geometry["subsection_gap"])
    primitive_gap = float(geometry["primitive_gap"])
    cursor_y = body_y
    for subsection_order, subsection in enumerate(section["subsections"], start=1):
        sub_record = subsection_by_id[subsection["subsection_id"]]
        sub_header_height = float(sub_record[header_key])
        primitive_heights = [_height_for_primitive(primitive_by_id[item["primitive_id"]], variant) for item in subsection["primitives"]]
        header_content_gap = float(geometry["subsection_header_policy"].get("header_to_first_primitive_gap", 0.0)) if primitive_heights else 0.0
        sub_height = sub_header_height + header_content_gap + sum(primitive_heights) + primitive_gap * max(0, len(primitive_heights) - 1)
        sub_id = subsection["subsection_id"]
        objects.append(_object(sub_id, body_id, "Subsection", _bbox(inset_x, cursor_y, inset_width, sub_height), subsection_order, source="vertical_reflow", hashes=hashes, semantic_role=subsection["semantic_role"]))
        sub_header_id = f"subsection-header-{sub_id}"
        objects.append(_object(sub_header_id, sub_id, "SubsectionHeader", _bbox(inset_x, cursor_y, inset_width, sub_header_height), 1, source="typography_measurement", hashes=hashes, measurement_id=sub_record["measurement_id"]))
        sub_text = text_by_id[sub_record["measurement_id"]]
        sub_policy = geometry["subsection_header_policy"]
        sub_vertical_padding = sub_policy["compact_vertical_padding"] if variant == "compact" else sub_policy["vertical_padding"]
        _add_text_geometry(objects, object_id=f"text-region-{sub_record['measurement_id']}", parent_id=sub_header_id, object_type="TextRegion", measurement=sub_text, x=inset_x + sub_policy["horizontal_padding"], y=cursor_y + sub_vertical_padding, width=inset_width - 2 * sub_policy["horizontal_padding"], flow_order=1, hashes=hashes)
        primitive_y = cursor_y + sub_header_height + header_content_gap
        figure_bundle_members: list[str] = []
        figure_bundle_box: dict[str, float] | None = None
        figure_source: str | None = None
        for primitive_order, (primitive, primitive_height) in enumerate(zip(subsection["primitives"], primitive_heights), start=1):
            primitive_id = primitive["primitive_id"]
            record = primitive_by_id[primitive_id]
            primitive_box = _bbox(inset_x, primitive_y, inset_width, primitive_height)
            insets = _insets_for_record(record, variant)
            objects.append(_object(primitive_id, sub_id, "Primitive", primitive_box, primitive_order + 1, source="typography_measurement", hashes=hashes, primitive_type=primitive["primitive_type"], emphasis=primitive["emphasis"], collapsed=False, collapse_eligible=record["optional_collapse_eligible"], content_insets=insets, content_inset_contract_version=record.get("content_inset_contract_version", "legacy")))
            inner_x, inner_y = _content_origin(primitive_box, insets)
            inner_width = _content_width(primitive_box, insets)
            if primitive["primitive_type"] == "figure":
                visual = record["visual"]
                visual_height = float(visual["intrinsic_height"])
                objects.append(_object(f"visual-{primitive_id}", primitive_id, "Visual", _bbox(inner_x, inner_y, inner_width, visual_height), 1, source="source_aspect_ratio", hashes=hashes, source_id=visual["source_id"], fit="contain", crop=False, source_aspect_ratio=visual["source_aspect_ratio"], minimum_readable_height=visual["minimum_readable_height"]))
                figure_source = visual["source_id"]
                figure_bundle_members = [primitive_id]
                figure_bundle_box = deepcopy(primitive_box)
            elif primitive["primitive_type"] == "comparison":
                units = [text_by_id[mid] for mid in record["text_measurement_ids"]]
                columns = [units[index:index + 2] for index in range(0, len(units), 2)]
                comparison_geometry = record.get("comparison_geometry")
                if comparison_geometry is None:
                    label_band_height = max((float(column[0]["intrinsic_height"]) for column in columns), default=0.0)
                    body_band_height = max((float(column[1]["intrinsic_height"]) for column in columns), default=0.0)
                    comparison_geometry = {
                        "column_gap": 0.0, "cell_height": label_band_height + body_band_height,
                        "label_band_height": label_band_height,
                    }
                column_gap = float(comparison_geometry["column_gap"])
                column_width = (inner_width - column_gap * max(0, len(columns) - 1)) / max(1, len(columns))
                item_insets = record.get("comparison_cell_insets") or {
                    "padding_top": 0.0, "padding_right": 0.0, "padding_bottom": 0.0, "padding_left": 0.0,
                    "item_gap": 0.0, "label_body_gap": 0.0, "column_gap": 0.0,
                    "border_inset_policy": "legacy_bbox_edge", "stroke_width": 0.0,
                }
                cell_height = float(comparison_geometry["cell_height"])
                label_band_height = float(comparison_geometry["label_band_height"])
                label_body_gap = float(item_insets["label_body_gap"])
                for column_order, column_units in enumerate(columns, start=1):
                    column_x = inner_x + (column_order - 1) * (column_width + column_gap)
                    comparison_id = f"comparison-item-{primitive_id}-{column_order:02d}"
                    comparison_box = _bbox(column_x, inner_y, column_width, cell_height)
                    objects.append(_object(comparison_id, primitive_id, "ComparisonItem", comparison_box, column_order, source="typography_measurement", hashes=hashes, content_insets=item_insets, content_inset_contract_version=record.get("content_inset_contract_version", "legacy")))
                    text_x, text_y = _content_origin(comparison_box, item_insets)
                    text_width = _content_width(comparison_box, item_insets)
                    label, body = column_units
                    _add_text_geometry(objects, object_id=f"text-region-{label['measurement_id']}", parent_id=comparison_id, object_type="TextRegion", measurement=label, x=text_x, y=text_y, width=text_width, height_override=label_band_height, flow_order=1, hashes=hashes)
                    _add_text_geometry(objects, object_id=f"text-region-{body['measurement_id']}", parent_id=comparison_id, object_type="TextRegion", measurement=body, x=text_x, y=text_y + label_band_height + label_body_gap, width=text_width, flow_order=2, hashes=hashes)
            elif primitive["primitive_type"] == "compact_table":
                units = [text_by_id[mid] for mid in record["text_measurement_ids"]]
                table_geometry = record["table_geometry"]
                cell_insets = record["table_cell_insets"]
                column_count = int(table_geometry["column_count"])
                column_width = inner_width / column_count
                table_rows = [
                    ("header", units[:column_count], float(table_geometry["header_height"])),
                    *[
                        (f"row-{row_index + 1:02d}", units[column_count + row_index * column_count:column_count + (row_index + 1) * column_count], float(row_height))
                        for row_index, row_height in enumerate(table_geometry["row_heights"])
                    ],
                ]
                row_y = inner_y
                flow_order = 1
                for row_id, row_units, row_height in table_rows:
                    for column_index, unit in enumerate(row_units, start=1):
                        cell_id = f"table-cell-{primitive_id}-{row_id}-{column_index:02d}"
                        cell_box = _bbox(inner_x + (column_index - 1) * column_width, row_y, column_width, row_height)
                        objects.append(_object(cell_id, primitive_id, "TableCell", cell_box, flow_order, source="typography_measurement", hashes=hashes, row_id=row_id, column_index=column_index - 1, content_insets=cell_insets, content_inset_contract_version=record.get("content_inset_contract_version", "legacy")))
                        text_x, text_y = _content_origin(cell_box, cell_insets)
                        text_width = _content_width(cell_box, cell_insets)
                        _add_text_geometry(objects, object_id=f"text-region-{unit['measurement_id']}", parent_id=cell_id, object_type="TextRegion", measurement=unit, x=text_x, y=text_y, width=text_width, flow_order=1, hashes=hashes)
                        flow_order += 1
                    row_y += row_height
            else:
                unit_cursor = inner_y
                units = [text_by_id[mid] for mid in record["text_measurement_ids"]]
                text_gaps = record.get("text_gaps", [float(insets["item_gap"])] * max(0, len(units) - 1))
                for unit_order, unit in enumerate(units, start=1):
                    child_type = "TextRegion"
                    if primitive["primitive_type"] == "figure_caption": child_type = "Caption"
                    elif primitive["primitive_type"] == "figure_annotation": child_type = "Annotation"
                    _add_text_geometry(objects, object_id=f"text-region-{unit['measurement_id']}", parent_id=primitive_id, object_type=child_type, measurement=unit, x=inner_x, y=unit_cursor, width=inner_width, flow_order=unit_order, hashes=hashes)
                    gap_after = float(text_gaps[unit_order - 1]) if unit_order <= len(text_gaps) else 0.0
                    unit_cursor += float(unit["intrinsic_height"]) + gap_after
                if primitive["primitive_type"] == "example_box":
                    objects.append(_object(f"example-box-{primitive_id}", primitive_id, "ExampleBox", primitive_box, 1, source="typography_measurement", hashes=hashes, content_insets=insets, content_inset_contract_version=record.get("content_inset_contract_version", "legacy")))
                if primitive["primitive_type"] in {"figure_caption", "figure_annotation"} and figure_bundle_box is not None:
                    figure_bundle_members.append(primitive_id)
                    bundle_bottom = primitive_y + primitive_height
                    figure_bundle_box["height"] = round(bundle_bottom - figure_bundle_box["y"], 4)
            next_is_bundle = primitive_order < len(subsection["primitives"]) and subsection["primitives"][primitive_order]["primitive_type"] in {"figure_caption", "figure_annotation"}
            if figure_bundle_box is not None and figure_bundle_members and not next_is_bundle and primitive["primitive_type"] in {"figure", "figure_caption", "figure_annotation"}:
                bundle_id = f"figure-bundle-{figure_source}-{sub_id}"
                objects.append(_object(bundle_id, sub_id, "FigureBundle", figure_bundle_box, primitive_order + 1, source="vertical_reflow", hashes=hashes, source_id=figure_source, member_primitive_ids=list(figure_bundle_members), internal_gap=primitive_gap))
                for member_id in figure_bundle_members:
                    next(item for item in objects if item["id"] == member_id)["bundle_id"] = bundle_id
                figure_bundle_box = None; figure_bundle_members = []; figure_source = None
            primitive_y += primitive_height + (primitive_gap if primitive_order < len(primitive_heights) else 0.0)
        cursor_y += sub_height + (subsection_gap if subsection_order < len(section["subsections"]) else 0.0)


def build_hierarchical_flow_layout(
    *,
    template: ParsedTemplate,
    fitted: Mapping[str, Any],
    fitted_path: Path,
    measurement: Mapping[str, Any],
    measurement_path: Path,
    tokens: Mapping[str, Any],
    tokens_path: Path,
    output_dir: Path,
) -> tuple[dict[str, Any], dict[str, Any]]:
    variants, slot_heights, repair_log, issues = _select_variants(template=template, fitted=fitted, measurement=measurement)
    hashes = {
        "fitted_content_sha256": source_record(fitted_path, fitted, base=output_dir)["sha256"],
        "typography_measurement_sha256": source_record(measurement_path, measurement, base=output_dir)["sha256"],
        "resolved_design_tokens_sha256": source_record(tokens_path, tokens, base=output_dir)["sha256"],
        "template_svg_sha256": template.svg_sha256,
        "template_manifest_sha256": template.manifest_sha256,
    }
    objects: list[dict[str, Any]] = []
    objects.append(_object("canvas", None, "Canvas", template.canvas.as_dict(), 0, source="template_svg", hashes=hashes))
    for order, column in enumerate(template.columns, start=1):
        objects.append(_object(column.id, "canvas", "Column", column.box.as_dict(), order, source="template_svg", hashes=hashes))
    header_slot = template.slot_by_id["header-slot"]
    objects.append(_object("header-slot", "canvas", "TemplateSlot", header_slot.initial_box.as_dict(), 0, source="template_svg", hashes=hashes, placement="anchored", assigned=True))
    objects.append(_object("header", "header-slot", "Header", header_slot.initial_box.as_dict(), 0, source="template_svg", hashes=hashes))
    text_by_id = {item["measurement_id"]: item for item in measurement["text_units"]}
    header_x = header_slot.initial_box.x + 40.0
    header_width = header_slot.initial_box.width - 80.0
    header_y = header_slot.initial_box.y + 10.0
    title = text_by_id[measurement["header"]["title_measurement_id"]]
    title_height = _add_text_geometry(objects, object_id=f"text-region-{title['measurement_id']}", parent_id="header", object_type="TextRegion", measurement=title, x=header_x, y=header_y, width=header_width, flow_order=1, hashes=hashes)
    if measurement["header"]["author_measurement_id"]:
        authors = text_by_id[measurement["header"]["author_measurement_id"]]
        _add_text_geometry(objects, object_id=f"text-region-{authors['measurement_id']}", parent_id="header", object_type="TextRegion", measurement=authors, x=header_x, y=header_y + title_height + 5.0, width=header_width, flow_order=2, hashes=hashes)
    projection_by_slot = {item["target_slot_id"]: item for item in fitted["slot_projections"]}
    flow_records = []
    for group in template.flow_groups:
        active = [slot_id for slot_id in group.slot_ids if slot_id in projection_by_slot]
        gap = group.min_gap if any(variants[slot_id] == "compact" for slot_id in active) else group.gap
        cursor_y = group.box.y
        slot_boxes = []
        for slot_order, slot_id in enumerate(group.slot_ids, start=1):
            slot = template.slot_by_id[slot_id]
            if slot_id not in projection_by_slot:
                collapsed_box = _bbox(group.box.x, cursor_y, group.box.width, slot.empty_height if slot.collapse_when_empty else slot.height_policy.min_height)
                objects.append(_object(slot_id, group.column_id, "TemplateSlot", collapsed_box, slot_order, source="vertical_reflow", hashes=hashes, placement="flow", assigned=False, collapse_when_empty=slot.collapse_when_empty, collapsed=slot.collapse_when_empty))
                slot_boxes.append({"slot_id": slot_id, "bbox": collapsed_box, "assigned": False, "variant": "collapsed" if slot.collapse_when_empty else "standard"})
                if not slot.collapse_when_empty: cursor_y += collapsed_box["height"] + gap
                continue
            height = slot_heights[slot_id]
            slot_box = _bbox(group.box.x, cursor_y, group.box.width, height)
            objects.append(_object(slot_id, group.column_id, "TemplateSlot", slot_box, slot_order, source="vertical_reflow", hashes=hashes, placement="flow", assigned=True, collapsed=False, token_variant=variants[slot_id]))
            slot_boxes.append({"slot_id": slot_id, "bbox": slot_box, "assigned": True, "variant": variants[slot_id]})
            _place_section(objects=objects, projection=projection_by_slot[slot_id], slot_box=slot_box, slot=slot, measurement=measurement, variant=variants[slot_id], geometry=template.hierarchical_geometry or {}, hashes=hashes)
            cursor_y += height + (gap if slot_id != active[-1] else 0.0)
        flow_records.append({"flow_group_id": group.id, "column_id": group.column_id, "bbox": group.box.as_dict(), "slot_ids": list(group.slot_ids), "active_slot_ids": active, "resolved_gap": gap, "slots": slot_boxes, "used_height": round(max(0.0, cursor_y - group.box.y), 4), "available_height": group.box.height})
    artifact = {
        "artifact_type": "paper2poster.experimental.svg_flow.hierarchical_layout",
        "schema_version": LAYOUT_VERSION,
        "profile": PROFILE,
        "document_id": fitted["document_id"],
        "source": {"fitted_content": source_record(fitted_path, fitted, base=output_dir), "typography_measurement": source_record(measurement_path, measurement, base=output_dir), "resolved_design_tokens": source_record(tokens_path, tokens, base=output_dir), "template_svg": {"path": str(template.svg_path), "sha256": template.svg_sha256}, "template_manifest": {"path": str(template.manifest_path), "sha256": template.manifest_sha256}},
        "coordinate_system": {"origin": "top_left", "x_direction": "right", "y_direction": "down", "unit": template.unit},
        "canvas": {"width": template.canvas.width, "height": template.canvas.height},
        "objects": objects,
        "flow_groups": flow_records,
        "repair_log": repair_log,
        "status": "infeasible" if issues or measurement.get("status") != "measured" else "feasible",
        "issues": issues,
        "quality": {"status": "failed" if issues else "complete", "final_geometry_truth": True, "content_changed": False, "font_sizes_changed": False, "visual_assignment_changed": False, "object_count": len(objects), "collapsed_primitive_count": 0, "compact_slot_count": sum(value == "compact" for value in variants.values())},
    }
    return artifact, validate_hierarchical_flow_layout(artifact, template=template, fitted=fitted, measurement=measurement)


def _contains(parent: Mapping[str, float], child: Mapping[str, float]) -> bool:
    return child["x"] + EPSILON >= parent["x"] and child["y"] + EPSILON >= parent["y"] and child["x"] + child["width"] <= parent["x"] + parent["width"] + EPSILON and child["y"] + child["height"] <= parent["y"] + parent["height"] + EPSILON


def _intersects(a: Mapping[str, float], b: Mapping[str, float]) -> bool:
    return min(a["x"] + a["width"], b["x"] + b["width"]) - max(a["x"], b["x"]) > EPSILON and min(a["y"] + a["height"], b["y"] + b["height"]) - max(a["y"], b["y"]) > EPSILON


def validate_hierarchical_flow_layout(value: Mapping[str, Any], *, template: ParsedTemplate, fitted: Mapping[str, Any], measurement: Mapping[str, Any]) -> dict[str, Any]:
    errors = schema_errors(value, "hierarchical-flow-layout.schema.json") + list(value.get("issues", []))
    objects = value.get("objects", []); by_id = {item.get("id"): item for item in objects}
    if len(by_id) != len(objects): errors.append(issue("DUPLICATE_LAYOUT_ID", "$.objects", "Layout object IDs must be unique"))
    for index, obj in enumerate(objects):
        parent_id = obj.get("parent_id")
        if parent_id is not None and parent_id not in by_id:
            errors.append(issue("UNKNOWN_LAYOUT_PARENT", f"$.objects[{index}].parent_id", "Parent object does not exist")); continue
        if parent_id is not None and not _contains(by_id[parent_id]["bbox"], obj["bbox"]):
            errors.append(issue("CHILD_OUT_OF_BOUNDS", f"$.objects[{index}].bbox", "Child geometry exceeds parent bounds"))
        if not _contains({"x": 0.0, "y": 0.0, "width": value["canvas"]["width"], "height": value["canvas"]["height"]}, obj["bbox"]):
            errors.append(issue("CANVAS_OVERFLOW", f"$.objects[{index}].bbox", "Object exceeds canvas bounds"))
    for parent_id in by_id:
        children = [item for item in objects if item.get("parent_id") == parent_id and item.get("visibility") == "visible" and item.get("bbox", {}).get("height", 0) > EPSILON and item.get("object_type") not in CONTAINER_TYPES]
        ordered = sorted(children, key=lambda item: (item["bbox"]["y"], item["bbox"]["x"], item["flow_order"]))
        for left, right in zip(ordered, ordered[1:]):
            if _intersects(left["bbox"], right["bbox"]):
                errors.append(issue("SIBLING_OVERLAP", f"$.objects[{right['id']}]", f"Sibling objects {left['id']} and {right['id']} overlap"))
    expected_primitives = [primitive["primitive_id"] for projection in fitted["slot_projections"] for subsection in projection["macro_section"]["subsections"] for primitive in subsection["primitives"]]
    actual_primitives = [item["id"] for item in objects if item.get("object_type") == "Primitive"]
    if sorted(actual_primitives) != sorted(expected_primitives) or len(actual_primitives) != len(set(actual_primitives)):
        errors.append(issue("LAYOUT_PRIMITIVE_COVERAGE", "$.objects", "Every fitted Primitive must appear exactly once"))
    expected_macros = [projection["macro_section_id"] for projection in fitted["slot_projections"]]
    actual_macros = [item for item in objects if item.get("object_type") == "MacroSection"]
    if [item["id"] for item in sorted(actual_macros, key=lambda item: item["flow_order"])] != expected_macros:
        errors.append(issue("LAYOUT_MACRO_COVERAGE", "$.objects", "Macro Section coverage differs from fitted content"))
    for item in measurement.get("macro_sections", []):
        obj = by_id.get(f"macro-header-{item['macro_section_id']}")
        parent_slot = by_id.get(by_id.get(item["macro_section_id"], {}).get("parent_id"), {})
        expected_key = "compact_intrinsic_header_height" if parent_slot.get("token_variant") == "compact" else "intrinsic_header_height"
        if not obj or abs(obj["bbox"]["height"] - item[expected_key]) > EPSILON:
            errors.append(issue("MACRO_HEADER_HEIGHT", f"$.objects[macro-header-{item['macro_section_id']}]", "Macro Header height differs from Typography Measurement"))
    for item in measurement.get("subsections", []):
        obj = by_id.get(f"subsection-header-{item['subsection_id']}")
        subsection = by_id.get(item["subsection_id"], {})
        macro_body = by_id.get(subsection.get("parent_id"), {})
        macro = by_id.get(macro_body.get("parent_id"), {})
        parent_slot = by_id.get(macro.get("parent_id"), {})
        expected_key = "compact_intrinsic_header_height" if parent_slot.get("token_variant") == "compact" else "intrinsic_header_height"
        if not obj or abs(obj["bbox"]["height"] - item[expected_key]) > EPSILON:
            errors.append(issue("SUBSECTION_HEADER_HEIGHT", f"$.objects[subsection-header-{item['subsection_id']}]", "Subsection Header height differs from Typography Measurement"))
    subsection_policy = (template.hierarchical_geometry or {}).get("subsection_header_policy", {})
    contract_v2_geometry = any(item.get("content_inset_contract_version") == "2.0.0" for item in measurement.get("primitives", []))
    first_gap = float(subsection_policy.get("header_to_first_primitive_gap", 0.0))
    horizontal_padding = float(subsection_policy.get("horizontal_padding", 0.0))
    vertical_padding = float(subsection_policy.get("vertical_padding", 0.0))
    primitive_gap = float((template.hierarchical_geometry or {}).get("primitive_gap", 0.0))
    for subsection in [item for item in objects if contract_v2_geometry and item.get("object_type") == "Subsection"]:
        header = by_id.get(f"subsection-header-{subsection['id']}")
        primitives = sorted(
            [item for item in objects if item.get("parent_id") == subsection["id"] and item.get("object_type") == "Primitive"],
            key=lambda item: item["flow_order"],
        )
        if header and primitives:
            actual_first_gap = float(primitives[0]["bbox"]["y"]) - float(header["bbox"]["y"]) - float(header["bbox"]["height"])
            if abs(actual_first_gap - first_gap) > EPSILON:
                errors.append(issue("SUBSECTION_FIRST_PRIMITIVE_GAP", f"$.objects[{subsection['id']}]", "Header-to-first-Primitive gap differs from the fixed family contract"))
        for previous, current in zip(primitives, primitives[1:]):
            actual_gap = float(current["bbox"]["y"]) - float(previous["bbox"]["y"]) - float(previous["bbox"]["height"])
            if abs(actual_gap - primitive_gap) > EPSILON:
                errors.append(issue("COMPACT_PRIMITIVE_GAP_REDUCTION", f"$.objects[{subsection['id']}]", "Compact mode may not reduce Primitive safety gaps"))
        if header:
            title_regions = [item for item in objects if item.get("parent_id") == header["id"] and item.get("object_type") == "TextRegion"]
            if len(title_regions) == 1:
                title_box = title_regions[0]["bbox"]
                left = float(title_box["x"]) - float(header["bbox"]["x"])
                right = float(header["bbox"]["x"]) + float(header["bbox"]["width"]) - float(title_box["x"]) - float(title_box["width"])
                top = float(title_box["y"]) - float(header["bbox"]["y"])
                bottom = float(header["bbox"]["y"]) + float(header["bbox"]["height"]) - float(title_box["y"]) - float(title_box["height"])
                if abs(left - horizontal_padding) > EPSILON or abs(right - horizontal_padding) > EPSILON or abs(top - vertical_padding) > EPSILON or bottom + EPSILON < vertical_padding:
                    errors.append(issue("SUBSECTION_HEADER_PADDING", f"$.objects[{header['id']}]", "Subsection title region violates fixed horizontal/vertical padding"))
    for macro_body in [item for item in objects if contract_v2_geometry and item.get("object_type") == "MacroBody"]:
        macro = by_id.get(macro_body.get("parent_id"), {})
        slot = by_id.get(macro.get("parent_id"), {})
        expected_subsection_gap = float((template.hierarchical_geometry or {}).get("minimum_subsection_gap" if slot.get("token_variant") == "compact" else "subsection_gap", 0.0))
        subsections = sorted([item for item in objects if item.get("parent_id") == macro_body["id"] and item.get("object_type") == "Subsection"], key=lambda item: item["flow_order"])
        for previous, current in zip(subsections, subsections[1:]):
            actual_gap = float(current["bbox"]["y"]) - float(previous["bbox"]["y"]) - float(previous["bbox"]["height"])
            if abs(actual_gap - expected_subsection_gap) > EPSILON:
                errors.append(issue("SUBSECTION_GAP_CONTRACT", f"$.objects[{macro_body['id']}]", "Subsection gap differs from the standard/compact family contract"))
    expected_visuals = sorted(item["source_id"] for item in fitted.get("visual_assignments", []))
    actual_visuals = sorted(item.get("source_id") for item in objects if item.get("object_type") == "Visual")
    if actual_visuals != expected_visuals:
        errors.append(issue("LAYOUT_VISUAL_COVERAGE", "$.objects", "Visuals must appear exactly once"))
    primitive_parent = {primitive["primitive_id"]: (projection["macro_section_id"], subsection["subsection_id"]) for projection in fitted["slot_projections"] for subsection in projection["macro_section"]["subsections"] for primitive in subsection["primitives"]}
    visual_assignment_by_source = {item["source_id"]: item for item in fitted.get("visual_assignments", [])}
    for visual in [item for item in objects if item.get("object_type") == "Visual"]:
        semantic_parent = primitive_parent.get(visual.get("parent_id"))
        assignment = visual_assignment_by_source.get(visual.get("source_id"))
        if assignment is None or semantic_parent != (assignment["section_id"], assignment["subsection_id"]):
            errors.append(issue("LAYOUT_VISUAL_SEMANTIC_PARENT", f"$.objects[{visual['id']}]", "Visual geometry must remain under its Phase 1 Macro Section and Subsection"))
        if visual["bbox"]["height"] + EPSILON < float(visual.get("minimum_readable_height", 0.0)):
            errors.append(issue("FIGURE_MIN_READABLE_HEIGHT", f"$.objects[{visual['id']}].bbox", "Figure height is below the manifest readability floor"))
        if visual.get("fit") != "contain" or visual.get("crop") is not False:
            errors.append(issue("FIGURE_FIT_POLICY", f"$.objects[{visual['id']}]", "Figures must use contain without cropping"))
    for bundle in [item for item in objects if item.get("object_type") == "FigureBundle"]:
        members = [by_id.get(member_id) for member_id in bundle.get("member_primitive_ids", [])]
        if not members or any(member is None for member in members) or not all(_contains(bundle["bbox"], member["bbox"]) for member in members if member):
            errors.append(issue("FIGURE_BUNDLE_GEOMETRY", f"$.objects[{bundle['id']}]", "Figure bundle must contain its Figure/Caption/Annotation primitives"))
    for flow in value.get("flow_groups", []):
        if flow["used_height"] > flow["available_height"] + EPSILON:
            errors.append(issue("COLUMN_OVERFLOW", f"$.flow_groups[{flow['flow_group_id']}]", "Flow group exceeds its fixed column height"))
    collapsed = [item for item in objects if item.get("object_type") == "Primitive" and item.get("collapsed")]
    if collapsed: errors.append(issue("UNAUTHORIZED_PRIMITIVE_COLLAPSE", "$.objects", "Phase 1 hierarchical Primitives may not be silently collapsed"))
    for projection in fitted["slot_projections"]:
        section = projection["macro_section"]
        for expected_subsection_order, subsection in enumerate(section["subsections"], start=1):
            subsection_obj = by_id.get(subsection["subsection_id"])
            if not subsection_obj or subsection_obj.get("flow_order") != expected_subsection_order:
                errors.append(issue("SUBSECTION_FLOW_ORDER", f"$.objects[{subsection['subsection_id']}]", "Subsection flow order differs from Module 3"))
            for expected_primitive_order, primitive in enumerate(subsection["primitives"], start=2):
                primitive_obj = by_id.get(primitive["primitive_id"])
                if not primitive_obj or primitive_obj.get("flow_order") != expected_primitive_order:
                    errors.append(issue("PRIMITIVE_FLOW_ORDER", f"$.objects[{primitive['primitive_id']}]", "Primitive flow order differs from Module 3"))
    measurement_by_primitive = {item["primitive_id"]: item for item in measurement.get("primitives", [])}
    for primitive in [item for item in objects if item.get("object_type") == "Primitive"]:
        record = measurement_by_primitive.get(primitive["id"], {})
        if record.get("content_inset_contract_version") in {None, "legacy"}:
            continue
        subsection_object = by_id.get(primitive.get("parent_id"), {})
        macro_body = by_id.get(subsection_object.get("parent_id"), {})
        macro = by_id.get(macro_body.get("parent_id"), {})
        slot_object = by_id.get(macro.get("parent_id"), {})
        variant = slot_object.get("token_variant", "standard")
        expected_insets = record["compact_insets" if variant == "compact" else "standard_insets"]
        if primitive.get("content_insets") != expected_insets:
            errors.append(issue("PRIMITIVE_INSET_CONTRACT", f"$.objects[{primitive['id']}].content_insets", "Primitive did not consume the fixed family inset contract"))
        if expected_insets.get("border_inset_policy") != "inside_painted_border":
            errors.append(issue("PAINTED_BORDER_INSET_POLICY", f"$.objects[{primitive['id']}].content_insets", "Design Contract 2.0 must measure insets from the inside painted border edge"))
        direct_text = [
            item for item in objects
            if item.get("parent_id") == primitive["id"]
            and item.get("object_type") in {"TextRegion", "Caption", "Annotation"}
        ]
        for text_region in direct_text:
            left_gap = text_region["bbox"]["x"] - primitive["bbox"]["x"]
            right_gap = primitive["bbox"]["x"] + primitive["bbox"]["width"] - text_region["bbox"]["x"] - text_region["bbox"]["width"]
            expected_left = float(expected_insets["stroke_width"]) / 2.0 + float(expected_insets["padding_left"])
            expected_right = float(expected_insets["stroke_width"]) / 2.0 + float(expected_insets["padding_right"])
            if abs(left_gap - expected_left) > EPSILON or abs(right_gap - expected_right) > EPSILON:
                errors.append(issue("PRIMITIVE_TEXT_SAFE_INSET", f"$.objects[{text_region['id']}].bbox", "Primitive text must preserve the manifest-owned left and right content insets"))
        if primitive.get("primitive_type") == "comparison":
            item_insets = record.get("comparison_cell_insets")
            comparisons = [item for item in objects if item.get("parent_id") == primitive["id"] and item.get("object_type") == "ComparisonItem"]
            widths = {round(float(item["bbox"]["width"]), 4) for item in comparisons}
            heights = {round(float(item["bbox"]["height"]), 4) for item in comparisons}
            if len(widths) != 1 or len(heights) != 1:
                errors.append(issue("COMPARISON_CELL_SYMMETRY", f"$.objects[{primitive['id']}]", "Comparison cells must have identical widths and heights"))
            label_y = set(); body_y = set()
            for comparison in comparisons:
                if comparison.get("content_insets") != item_insets:
                    errors.append(issue("COMPARISON_ITEM_INSET_CONTRACT", f"$.objects[{comparison['id']}].content_insets", "Comparison Item did not consume its fixed cell inset"))
                text_regions = sorted([item for item in objects if item.get("parent_id") == comparison["id"] and item.get("object_type") == "TextRegion"], key=lambda item: item["flow_order"])
                if len(text_regions) == 2:
                    label_y.add(round(float(text_regions[0]["bbox"]["y"]), 4)); body_y.add(round(float(text_regions[1]["bbox"]["y"]), 4))
                for text_region in text_regions:
                    left_gap = text_region["bbox"]["x"] - comparison["bbox"]["x"]
                    right_gap = comparison["bbox"]["x"] + comparison["bbox"]["width"] - text_region["bbox"]["x"] - text_region["bbox"]["width"]
                    expected_left = float(item_insets["stroke_width"]) / 2.0 + float(item_insets["padding_left"])
                    expected_right = float(item_insets["stroke_width"]) / 2.0 + float(item_insets["padding_right"])
                    if abs(left_gap - expected_left) > EPSILON or abs(right_gap - expected_right) > EPSILON:
                        errors.append(issue("COMPARISON_TEXT_SAFE_INSET", f"$.objects[{text_region['id']}].bbox", "Comparison text must preserve equal manifest-owned border safety insets"))
            if len(label_y) != 1 or len(body_y) != 1:
                errors.append(issue("COMPARISON_TEXT_ROW_ALIGNMENT", f"$.objects[{primitive['id']}]", "Comparison labels and bodies must start on shared rows"))
        if primitive.get("primitive_type") == "compact_table":
            cell_insets = record.get("table_cell_insets")
            cells = [item for item in objects if item.get("parent_id") == primitive["id"] and item.get("object_type") == "TableCell"]
            expected_cell_count = int(record.get("table_geometry", {}).get("column_count", 0)) * (1 + len(record.get("table_geometry", {}).get("row_heights", [])))
            if len(cells) != expected_cell_count:
                errors.append(issue("TABLE_CELL_COVERAGE", f"$.objects[{primitive['id']}]", "Compact Table must create one header/body cell for every structured value"))
            for cell in cells:
                if cell.get("content_insets") != cell_insets:
                    errors.append(issue("TABLE_CELL_INSET_CONTRACT", f"$.objects[{cell['id']}].content_insets", "Table cell did not consume the fixed family inset contract"))
                text_regions = [item for item in objects if item.get("parent_id") == cell["id"] and item.get("object_type") == "TextRegion"]
                if len(text_regions) != 1:
                    errors.append(issue("TABLE_CELL_TEXT_COVERAGE", f"$.objects[{cell['id']}]", "Each Table cell must contain exactly one Text Region"))
                    continue
                text_region = text_regions[0]
                left_gap = text_region["bbox"]["x"] - cell["bbox"]["x"]
                right_gap = cell["bbox"]["x"] + cell["bbox"]["width"] - text_region["bbox"]["x"] - text_region["bbox"]["width"]
                expected_left = float(cell_insets["stroke_width"]) / 2.0 + float(cell_insets["padding_left"])
                expected_right = float(cell_insets["stroke_width"]) / 2.0 + float(cell_insets["padding_right"])
                if abs(left_gap - expected_left) > EPSILON or abs(right_gap - expected_right) > EPSILON:
                    errors.append(issue("TABLE_TEXT_SAFE_INSET", f"$.objects[{text_region['id']}].bbox", "Table text must preserve fixed left/right painted-border insets"))
    checks = {
        "schema": not any(item["code"] == "JSON_SCHEMA" for item in errors),
        "hierarchy": not any(item["code"] in {"UNKNOWN_LAYOUT_PARENT", "CHILD_OUT_OF_BOUNDS"} for item in errors),
        "macro_subsection_primitive_coverage": not any(item["code"] in {"LAYOUT_PRIMITIVE_COVERAGE", "LAYOUT_MACRO_COVERAGE"} for item in errors),
        "visual_coverage": not any(item["code"] == "LAYOUT_VISUAL_COVERAGE" for item in errors),
        "visual_semantics": not any(item["code"] == "LAYOUT_VISUAL_SEMANTIC_PARENT" for item in errors),
        "flow_order": not any(item["code"] in {"SUBSECTION_FLOW_ORDER", "PRIMITIVE_FLOW_ORDER"} for item in errors),
        "bounds": not any("OVERFLOW" in item["code"] or item["code"] == "CHILD_OUT_OF_BOUNDS" for item in errors),
        "overlap": not any(item["code"] == "SIBLING_OVERLAP" for item in errors),
        "header_heights": not any("HEADER_HEIGHT" in item["code"] for item in errors),
        "subsection_header_and_gaps": not any(item["code"] in {"SUBSECTION_FIRST_PRIMITIVE_GAP", "COMPACT_PRIMITIVE_GAP_REDUCTION", "SUBSECTION_HEADER_PADDING", "SUBSECTION_GAP_CONTRACT"} for item in errors),
        "figure_bundles": not any(item["code"] == "FIGURE_BUNDLE_GEOMETRY" for item in errors),
        "figure_readability": not any(item["code"] in {"FIGURE_MIN_READABLE_HEIGHT", "FIGURE_FIT_POLICY"} for item in errors),
        "optional_collapse": not any(item["code"] == "UNAUTHORIZED_PRIMITIVE_COLLAPSE" for item in errors),
        "primitive_insets": not any(item["code"] in {"PRIMITIVE_INSET_CONTRACT", "PAINTED_BORDER_INSET_POLICY", "PRIMITIVE_TEXT_SAFE_INSET", "COMPARISON_ITEM_INSET_CONTRACT", "COMPARISON_TEXT_SAFE_INSET", "COMPARISON_CELL_SYMMETRY", "COMPARISON_TEXT_ROW_ALIGNMENT", "TABLE_CELL_COVERAGE", "TABLE_CELL_INSET_CONTRACT", "TABLE_CELL_TEXT_COVERAGE", "TABLE_TEXT_SAFE_INSET"} for item in errors),
        "font_sizes_unchanged": value.get("quality", {}).get("font_sizes_changed") is False,
        "content_unchanged": value.get("quality", {}).get("content_changed") is False,
    }
    return {"artifact_type": "paper2poster.experimental.svg_flow.hierarchical_layout_validation_report", "schema_version": "1.0.0", "document_id": value.get("document_id"), "valid": not errors, "feasible": value.get("status") == "feasible" and not errors, "checks": checks, "errors": errors, "warnings": []}


__all__ = ["build_hierarchical_flow_layout", "validate_hierarchical_flow_layout"]
