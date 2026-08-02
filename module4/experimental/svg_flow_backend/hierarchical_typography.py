"""Deterministic hierarchical typography measurement and placement passes."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import re
import shutil
import subprocess
from typing import Any, Mapping

from module4.text_measurement import UnicodeTextMeasurer, points_to_unit, unit_to_points, wrap_text

from .hierarchical_common import (
    EPSILON,
    MEASUREMENT_VERSION,
    PROFILE,
    TEXT_LAYOUT_VERSION,
    TOKEN_VERSION,
    file_sha256,
    issue,
    png_dimensions,
    relative_path,
    schema_errors,
    source_record,
)
from .models import ParsedTemplate


ALIGNMENT_SOURCE_BY_ROLE = {
    "macro_section_title": "template_manifest",
}

LEGACY_COLOR_BY_ROLE = {
    "poster_title": "#ffffff",
    "authors": "#ffffff",
    "macro_section_title": "#ffffff",
    "subsection_title": "#244f88",
}


def _text_fill(role_id: str, role: Mapping[str, Any]) -> str:
    if role.get("design_contract_version") == "2.0.0" and not role.get("resolved_color"):
        raise ValueError(f"Design Contract 2.0 text role has no resolved color: {role_id}")
    return str(role.get("resolved_color", LEGACY_COLOR_BY_ROLE.get(role_id, "#244f88"))).lower()


def _normalized_font_name(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.lower())


def _fontconfig_match(candidate: str) -> str | None:
    executable = shutil.which("fc-match")
    if executable is None:
        return None
    try:
        completed = subprocess.run(
            [executable, "-f", "%{family}\n", candidate],
            check=True,
            capture_output=True,
            text=True,
            timeout=3,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return completed.stdout.splitlines()[0].split(",", 1)[0].strip() if completed.stdout.strip() else None


def _resolve_font_family(role_id: str, policy: Mapping[str, Any]) -> dict[str, Any]:
    candidates = list(policy["candidates"])
    requested = str(policy["requested_family"])
    resolved = None
    resolved_index = len(candidates) - 1
    resolver_state = "generic_fallback"
    fontconfig_available = shutil.which("fc-match") is not None
    for index, candidate in enumerate(candidates):
        if candidate == "sans-serif":
            resolved = candidate
            resolved_index = index
            break
        match = _fontconfig_match(candidate)
        if match and _normalized_font_name(match) == _normalized_font_name(candidate):
            resolved = match
            resolved_index = index
            resolver_state = "requested_match" if index == 0 else "fallback_match"
            break
    if resolved is None:
        resolved = "sans-serif"
    css_candidates = [resolved, *[item for item in candidates if item != resolved]]
    css_family = ", ".join(item if item == "sans-serif" else f"'{item}'" for item in css_candidates)
    return {
        "font_family_role": role_id,
        "requested_font_family": requested,
        "font_family_candidates": candidates,
        "resolved_font_family": resolved,
        "resolved_candidate_index": resolved_index,
        "font_fallback": resolved_index != 0,
        "font_fallback_state": resolver_state,
        "font_resolution_method": "fontconfig_exact_family_v1" if fontconfig_available else "declared_generic_fallback_v1",
        "font_family_css": css_family,
    }


def _legacy_inset(value: float) -> dict[str, Any]:
    return {
        "padding_top": value, "padding_right": value, "padding_bottom": value, "padding_left": value,
        "item_gap": 0.0, "label_body_gap": 0.0, "column_gap": 0.0,
        "border_inset_policy": "legacy_bbox_edge", "stroke_width": 0.0,
    }


def _primitive_insets(geometry: Mapping[str, Any], primitive_type: str) -> dict[str, Any]:
    contract = geometry.get("primitive_insets")
    if not contract:
        return _legacy_inset(float(geometry.get("primitive_padding", 0.0)))
    value = contract.get("by_primitive", {}).get(primitive_type, contract["default"])
    return {key: (str(raw) if key == "border_inset_policy" else float(raw)) for key, raw in value.items()}


def _comparison_cell_insets(geometry: Mapping[str, Any]) -> dict[str, Any]:
    contract = geometry.get("primitive_insets")
    if not contract:
        return _legacy_inset(0.0)
    value = contract["comparison_cell"]
    return {key: (str(raw) if key == "border_inset_policy" else float(raw)) for key, raw in value.items()}


def _table_cell_insets(geometry: Mapping[str, Any]) -> dict[str, Any]:
    contract = geometry.get("primitive_insets")
    if not contract:
        return _legacy_inset(0.0)
    value = contract["table_cell"]
    return {key: (str(raw) if key == "border_inset_policy" else float(raw)) for key, raw in value.items()}


def _content_width(width: float, insets: Mapping[str, Any]) -> float:
    return width - float(insets["stroke_width"]) - float(insets["padding_left"]) - float(insets["padding_right"])


def _content_height_overhead(insets: Mapping[str, Any]) -> float:
    return float(insets["stroke_width"]) + float(insets["padding_top"]) + float(insets["padding_bottom"])


def _alignment_source(role_id: str) -> str:
    return ALIGNMENT_SOURCE_BY_ROLE.get(role_id, "resolved_design_token")


def resolve_design_tokens(*, template: ParsedTemplate, document_id: str, output_dir: Path) -> dict[str, Any]:
    assert template.design_tokens is not None and template.hierarchical_geometry is not None
    raw = template.design_tokens
    family_roles = raw["font_family_roles"]
    weight_roles = raw["font_weight_roles"]
    color_roles = raw.get("color_roles", {})
    text_color_roles = raw.get("text_color_roles", {})
    font_resolution = {role_id: _resolve_font_family(role_id, policy) for role_id, policy in family_roles.items()}
    roles = {}
    for role_id, value in raw["text_roles"].items():
        resolved = deepcopy(value)
        resolved.update(deepcopy(font_resolution[value["font_family_role"]]))
        resolved["resolved_font_weight"] = weight_roles[value["font_weight_role"]]
        resolved["design_contract_version"] = raw.get("contract_version", "1.0.0")
        color_role = text_color_roles.get(role_id)
        if color_role:
            resolved["color_role"] = color_role
            resolved["resolved_color"] = color_roles[color_role].lower()
        resolved["line_height_pt"] = round(value["font_size_pt"] * value["line_height_ratio"], 4)
        resolved["compact_variant"] = {"font_size_pt": value["font_size_pt"], "minimum_font_size_pt": value["minimum_font_size_pt"], "padding": max(0.0, float(value["padding"]) - 2.0), "font_reduction": False}
        roles[role_id] = resolved
    alignment_roles = {}
    for role_id, value in raw["alignment_roles"].items():
        resolved = deepcopy(value)
        resolved["alignment_source"] = _alignment_source(role_id)
        alignment_roles[role_id] = resolved
    macro_alignment = alignment_roles["macro_section_title"]
    if macro_alignment["alignment"] != template.typography_policy.section_title_alignment:
        raise ValueError("Macro Section alignment differs from template manifest typography")
    design_contract_source = None
    if template.blue_family_design_contract:
        contract_path = (template.manifest_path.parent / template.blue_family_design_contract["path"]).resolve()
        design_contract_source = {
            "path": relative_path(contract_path, output_dir),
            "sha256": template.blue_family_design_contract["sha256"],
            "schema_version": template.blue_family_design_contract["schema_version"],
            "artifact_type": template.blue_family_design_contract["artifact_type"],
            "document_id": document_id,
        }
    artifact = {
        "artifact_type": "paper2poster.experimental.svg_flow.resolved_design_tokens", "schema_version": TOKEN_VERSION, "profile": PROFILE, "document_id": document_id,
        "source": {
            "template_manifest": {"path": str(template.manifest_path), "sha256": template.manifest_sha256, "schema_version": template.manifest_schema_version, "document_id": document_id},
            **({"blue_family_design_contract": design_contract_source} if design_contract_source else {}),
        },
        "design_contract_version": raw.get("contract_version", "1.0.0"), "theme_id": raw["theme_id"], "font_families": deepcopy(font_resolution), "font_weights": deepcopy(weight_roles), "color_roles": deepcopy(color_roles), "text_color_roles": deepcopy(text_color_roles), "text_roles": roles, "alignment_roles": alignment_roles,
        "geometry_variants": {"standard": deepcopy(template.hierarchical_geometry), "compact": {**deepcopy(template.hierarchical_geometry), "subsection_gap": template.hierarchical_geometry["minimum_subsection_gap"], "primitive_gap": template.hierarchical_geometry["primitive_gap"], "font_reduction": False}},
        "quality": {"status": "complete", "source_svg_unchanged": True, "svg_generated": False, "warnings": []},
    }
    errors = schema_errors(artifact, "resolved-design-tokens.schema.json")
    if errors:
        raise ValueError(errors[0])
    return artifact


def _resolved_role(tokens: Mapping[str, Any], role_id: str, *, size_override: float | None = None) -> dict[str, Any]:
    role = deepcopy(tokens["text_roles"][role_id])
    if size_override is not None:
        role["font_size_pt"] = float(size_override)
        role["line_height_pt"] = round(float(size_override) * float(role["line_height_ratio"]), 4)
    return role


def _measure(text: str, *, measurement_id: str, role_id: str, width_mm: float, tokens: Mapping[str, Any], parent_id: str, source_field: str, order: int, alignment_role: str | None = None, size_override: float | None = None) -> dict[str, Any]:
    role = _resolved_role(tokens, role_id, size_override=size_override)
    resolved_alignment_role = alignment_role or role_id
    alignment = deepcopy(tokens["alignment_roles"][resolved_alignment_role])
    wrapped = wrap_text(text, max_width=unit_to_points(width_mm, "mm"), font_size=role["font_size_pt"], font_weight=role["resolved_font_weight"], measurer=UnicodeTextMeasurer())
    line_height_mm = points_to_unit(role["line_height_pt"], "mm")
    line_widths_mm = [points_to_unit(value, "mm") for value in wrapped.line_widths]
    return {
        "measurement_id": measurement_id, "parent_id": parent_id, "source_field": source_field, "order": order, "text_role": role_id, "text": text,
        "alignment_role": resolved_alignment_role, "resolved_alignment": alignment["alignment"], "text_anchor": alignment["text_anchor"], "padding_policy": alignment["padding_policy"], "padding_left": float(alignment["padding_left"]), "padding_right": float(alignment["padding_right"]), "design_token_id": role_id, "alignment_source": alignment["alignment_source"],
        "requested_font_role": role_id,
        "font_family_role": role.get("font_family_role"),
        "requested_font_family": role.get("requested_font_family", role.get("resolved_font_family")),
        "font_family_candidates": deepcopy(role.get("font_family_candidates", [role["resolved_font_family"]])),
        "resolved_font_family": role["resolved_font_family"],
        "font_family_css": role.get("font_family_css", role["resolved_font_family"]),
        "font_fallback": bool(role.get("font_fallback", False)),
        "font_fallback_state": role.get("font_fallback_state", "legacy_single_family"),
        "font_resolution_method": role.get("font_resolution_method", "legacy_manifest_value"),
        "design_contract_version": role.get("design_contract_version", "1.0.0"),
        "font_size_pt": role["font_size_pt"], "minimum_font_size_pt": role["minimum_font_size_pt"], "font_weight": role["resolved_font_weight"], "line_height_pt": role["line_height_pt"], "color_role": role.get("color_role", "legacy_blue"), "resolved_color": _text_fill(role_id, role),
        "available_width": round(width_mm, 4), "wrapped_lines": list(wrapped.lines), "line_widths": [round(value, 4) for value in line_widths_mm], "line_count": len(wrapped.lines),
        "intrinsic_width": round(max(line_widths_mm, default=0.0), 4), "intrinsic_height": round(len(wrapped.lines) * line_height_mm, 4), "glyph_overflow": wrapped.glyph_overflow,
    }


def _primitive_text_specs(primitive: Mapping[str, Any]) -> list[tuple[str, str, str, str]]:
    kind = primitive["primitive_type"]; payload = primitive["payload"]
    if kind == "short_lede": return [("text", "short_lede", "short_lede", payload["text"])]
    if kind == "bullet_list": return [(f"items/{index}/text", "bullet", "bullet", item["text"]) for index, item in enumerate(payload["items"])]
    if kind == "numbered_steps": return [(f"steps/{index}", "numbered_step", "numbered_step", f"{item['order']}. {item['title']} — {item['description']}") for index, item in enumerate(payload["steps"])]
    if kind == "equation_callout": return [("equation", "body", "equation", payload["equation"]), ("interpretation", "body", "equation_interpretation", payload["interpretation"])]
    if kind == "key_number": return [("value", "takeaway", "key_number_value", f"{payload['exact_value']} {payload['unit']}".strip()), ("label", "body", "key_number_context", payload["label"])]
    if kind == "comparison":
        values = []
        for index, item in enumerate(payload["items"]): values.extend([(f"items/{index}/label", "comparison_label", "comparison_label", item["label"]), (f"items/{index}/statement", "comparison_body", "comparison_body", item["statement"])])
        return values
    if kind == "compact_table":
        values = [
            (f"columns/{index}", "comparison_label", "table_header", column)
            for index, column in enumerate(payload["columns"])
        ]
        for row_index, row in enumerate(payload["rows"]):
            for cell_index, cell in enumerate(row["cells"]):
                alignment_role = "table_label_column" if int(cell["column_index"]) == 0 else "table_numeric_cell"
                values.append((f"rows/{row_index}/cells/{cell_index}/value", "comparison_body", alignment_role, cell["value"]))
        return values
    if kind == "example_box": return [("title", "inline_label", "inline_label", payload["title"]), ("setup/text", "example_box_body", "example_box_body", payload["setup"]["text"]), ("observation/text", "example_box_body", "example_box_body", payload["observation"]["text"])]
    if kind == "figure": return []
    if kind == "figure_caption": return [("text", "caption", "caption", payload["text"])]
    if kind == "figure_annotation": return [(f"annotations/{index}", "annotation", "annotation", f"{item['target_label']}: {item['text']}") for index, item in enumerate(payload["annotations"])]
    if kind == "evidence_interpretation": return [("statement", "evidence_interpretation", "evidence_interpretation", payload["statement"]), *[(f"conditions/{index}", "body", "body", value) for index, value in enumerate(payload.get("conditions", []))]]
    if kind == "limitation_callout": return [("statement", "evidence_interpretation", "evidence_interpretation", payload["statement"]), ("scope", "body", "body", payload["scope"])]
    if kind == "takeaway": return [("text", "takeaway", "takeaway", payload["text"])]
    return []


def _asset_records(fitted: Mapping[str, Any], assets: Mapping[str, Any], assets_path: Path) -> dict[str, dict[str, Any]]:
    result = {}
    for asset in assets["assets"]:
        path = Path(asset["asset_path"])
        if not path.is_absolute(): path = (assets_path.parent / path).resolve()
        if file_sha256(path) != asset["asset_sha256"]:
            raise ValueError(f"Asset hash mismatch: {asset['source_id']}")
        width, height = png_dimensions(path)
        result[asset["source_id"]] = {**deepcopy(asset), "resolved_path": str(path), "width_px": width, "height_px": height, "aspect_ratio": round(width / height, 8)}
    return result


def _anchor_x(container_bbox: Mapping[str, Any], alignment: str, padding_left: float, padding_right: float) -> float:
    if alignment == "center":
        return round(float(container_bbox["x"]) + float(container_bbox["width"]) / 2.0, 4)
    if alignment == "right":
        return round(float(container_bbox["x"]) + float(container_bbox["width"]) - padding_right, 4)
    return round(float(container_bbox["x"]) + padding_left, 4)


def _line_x(anchor_x: float, width: float, alignment: str) -> float:
    if alignment == "center":
        return round(anchor_x - width / 2.0, 4)
    if alignment == "right":
        return round(anchor_x - width, 4)
    return round(anchor_x, 4)


def measure_hierarchical_typography(*, template: ParsedTemplate, fitted: Mapping[str, Any], fitted_path: Path, tokens: Mapping[str, Any], tokens_path: Path, assets: Mapping[str, Any], assets_path: Path, output_dir: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    geometry = template.hierarchical_geometry or {}
    text_units: list[dict[str, Any]] = []; macro_records = []; subsection_records = []; primitive_records = []; issues = []
    asset_by_id = _asset_records(fitted, assets, assets_path)
    # Header measurement uses a generic descending-size strategy, never a paper-specific branch.
    header_slot = template.slot_by_id["header-slot"]; header_width = header_slot.initial_box.width - 80.0
    title_token = tokens["text_roles"]["poster_title"]; author_token = tokens["text_roles"]["authors"]
    chosen_header = None
    for title_size in range(int(title_token["font_size_pt"]), int(title_token["minimum_font_size_pt"]) - 1, -2):
        title_measure = _measure(fitted["poster_identity"]["display_title"], measurement_id="measure-header-title", role_id="poster_title", width_mm=header_width, tokens=tokens, parent_id="header-slot", source_field="poster_identity/display_title", order=1, size_override=title_size)
        if title_measure["line_count"] > 2: continue
        author_text = " · ".join(item["name"] for item in fitted["poster_identity"]["authors"])
        for author_size in range(int(author_token["font_size_pt"]), int(author_token["minimum_font_size_pt"]) - 1, -2):
            author_measure = _measure(author_text, measurement_id="measure-header-authors", role_id="authors", width_mm=header_width, tokens=tokens, parent_id="header-slot", source_field="poster_identity/authors", order=2, size_override=author_size) if author_text else None
            total = title_measure["intrinsic_height"] + (5.0 + author_measure["intrinsic_height"] if author_measure else 0.0) + 20.0
            if total <= header_slot.initial_box.height + EPSILON:
                chosen_header = (title_measure, author_measure, total); break
        if chosen_header: break
    if chosen_header is None:
        issues.append(issue("HEADER_MEASUREMENT_INFEASIBLE", "$.header", "Title and authors cannot fit at minimum token sizes"))
        title_measure = _measure(fitted["poster_identity"]["display_title"], measurement_id="measure-header-title", role_id="poster_title", width_mm=header_width, tokens=tokens, parent_id="header-slot", source_field="poster_identity/display_title", order=1, size_override=title_token["minimum_font_size_pt"])
        author_measure = None; total = title_measure["intrinsic_height"] + 20
    else: title_measure, author_measure, total = chosen_header
    text_units.append(title_measure)
    if author_measure: text_units.append(author_measure)
    header_record = {"slot_id": "header-slot", "title_measurement_id": title_measure["measurement_id"], "author_measurement_id": author_measure["measurement_id"] if author_measure else None, "resolved_title_size_pt": title_measure["font_size_pt"], "resolved_author_size_pt": author_measure["font_size_pt"] if author_measure else None, "intrinsic_height": round(total, 4), "adaptive_strategy": {"paper_specific_branch": False, "largest_fitting_size": True, "step_pt": 2}}
    for projection in fitted["slot_projections"]:
        section = projection["macro_section"]; macro_id = section["section_id"]; slot_id = projection["target_slot_id"]; slot = template.slot_by_id[slot_id]
        inner_width = min(slot.initial_box.width - 2 * slot.padding, float(geometry["maximum_text_measure_width"]))
        macro_text = _measure(section["display_title"], measurement_id=f"measure-macro-{macro_id}", role_id="macro_section_title", width_mm=inner_width - 2 * geometry["macro_header_policy"]["horizontal_padding"], tokens=tokens, parent_id=macro_id, source_field="display_title", order=1)
        macro_header_height = max(float(geometry["macro_header_policy"]["minimum_height"]), macro_text["intrinsic_height"] + 2 * geometry["macro_header_policy"]["vertical_padding"])
        compact_macro_header_height = max(float(geometry["macro_header_policy"]["minimum_height"]), macro_text["intrinsic_height"] + 2 * geometry["macro_header_policy"]["compact_vertical_padding"])
        if macro_text["line_count"] > geometry["macro_header_policy"]["maximum_lines"]: issues.append(issue("MACRO_HEADER_LINES", f"$.macro_sections[{macro_id}]", "Macro title exceeds maximum lines"))
        text_units.append(macro_text); macro_records.append({"macro_section_id": macro_id, "slot_id": slot_id, "measurement_id": macro_text["measurement_id"], "line_count": macro_text["line_count"], "intrinsic_header_height": round(macro_header_height, 4), "compact_intrinsic_header_height": round(compact_macro_header_height, 4)})
        for subsection in section["subsections"]:
            sub_id = subsection["subsection_id"]
            sub_text = _measure(subsection["display_title"], measurement_id=f"measure-subsection-{sub_id}", role_id="subsection_title", width_mm=inner_width - 2 * geometry["subsection_header_policy"]["horizontal_padding"], tokens=tokens, parent_id=sub_id, source_field="display_title", order=1)
            sub_header_height = max(float(geometry["subsection_header_policy"]["minimum_height"]), sub_text["intrinsic_height"] + 2 * geometry["subsection_header_policy"]["vertical_padding"])
            compact_sub_header_height = max(float(geometry["subsection_header_policy"]["minimum_height"]), sub_text["intrinsic_height"] + 2 * geometry["subsection_header_policy"]["compact_vertical_padding"])
            if sub_text["line_count"] > geometry["subsection_header_policy"]["maximum_lines"]: issues.append(issue("SUBSECTION_HEADER_LINES", f"$.subsections[{sub_id}]", "Subsection title exceeds maximum lines"))
            text_units.append(sub_text); subsection_records.append({"subsection_id": sub_id, "macro_section_id": macro_id, "slot_id": slot_id, "measurement_id": sub_text["measurement_id"], "line_count": sub_text["line_count"], "intrinsic_header_height": round(sub_header_height, 4), "compact_intrinsic_header_height": round(compact_sub_header_height, 4)})
            for primitive in subsection["primitives"]:
                primitive_id = primitive["primitive_id"]; kind = primitive["primitive_type"]
                specs = _primitive_text_specs(primitive); unit_ids = []; measured_role_ids = []; measured_height = 0.0; compact_height = 0.0
                insets = _primitive_insets(geometry, kind)
                comparison_cell_insets = _comparison_cell_insets(geometry) if kind == "comparison" else None
                table_cell_insets = _table_cell_insets(geometry) if kind == "compact_table" else None
                role_padding = max(float(insets[f"padding_{edge}"]) for edge in ("top", "right", "bottom", "left"))
                compact_padding = role_padding
                comparison_gap = float(insets["column_gap"])
                comparison_columns = max(1, len(specs) // 2)
                for order, (field, role_id, alignment_role, text) in enumerate(specs, start=1):
                    if role_id not in tokens["text_roles"] and role_id == "example_box_body" and "example_box" in tokens["text_roles"]:
                        role_id = alignment_role = "example_box"
                    measurement_id = f"measure-{primitive_id}-{order:02d}"
                    if kind == "comparison":
                        available = _content_width(inner_width, insets) - comparison_gap * max(0, comparison_columns - 1)
                        column_width = available / comparison_columns
                        measure_width = _content_width(column_width, comparison_cell_insets)
                    elif kind == "compact_table":
                        table_column_count = len(primitive["payload"]["columns"])
                        table_column_width = _content_width(inner_width, insets) / table_column_count
                        measure_width = _content_width(table_column_width, table_cell_insets)
                    else:
                        measure_width = _content_width(inner_width, insets)
                    measured = _measure(text, measurement_id=measurement_id, role_id=role_id, width_mm=measure_width, tokens=tokens, parent_id=primitive_id, source_field=f"payload/{field}", order=order, alignment_role=alignment_role)
                    text_units.append(measured); unit_ids.append(measurement_id); measured_role_ids.append(role_id); measured_height += measured["intrinsic_height"]; compact_height += measured["intrinsic_height"]
                    if measured["glyph_overflow"]: issues.append(issue("MEASUREMENT_GLYPH_OVERFLOW", f"$.text_units[{measurement_id}]", "Text cannot fit width even at its fixed token size"))
                if kind == "comparison":
                    pairs = [[text_units[-len(specs) + index], text_units[-len(specs) + index + 1]] for index in range(0, len(specs), 2)]
                    label_band_height = max((float(pair[0]["intrinsic_height"]) for pair in pairs), default=0.0)
                    body_band_height = max((float(pair[1]["intrinsic_height"]) for pair in pairs), default=0.0)
                    item_height = _content_height_overhead(comparison_cell_insets) + label_band_height + float(comparison_cell_insets["label_body_gap"]) + body_band_height
                    measured_height = compact_height = _content_height_overhead(insets) + item_height
                elif kind == "compact_table":
                    column_count = len(primitive["payload"]["columns"])
                    header_units = text_units[-len(specs):-len(specs) + column_count]
                    body_units = text_units[-len(specs) + column_count:]
                    header_height = _content_height_overhead(table_cell_insets) + max((float(unit["intrinsic_height"]) for unit in header_units), default=0.0)
                    row_heights = []
                    for row_index in range(len(primitive["payload"]["rows"])):
                        row_units = body_units[row_index * column_count:(row_index + 1) * column_count]
                        row_heights.append(_content_height_overhead(table_cell_insets) + max((float(unit["intrinsic_height"]) for unit in row_units), default=0.0))
                    measured_height = compact_height = _content_height_overhead(insets) + header_height + sum(row_heights)
                elif specs:
                    gaps = []
                    for previous_role_id in measured_role_ids[:-1]:
                        role_token = tokens["text_roles"][previous_role_id]
                        token_gap = max(float(role_token["item_spacing"]), float(role_token["paragraph_spacing"]))
                        gaps.append(float(insets["item_gap"]) if float(insets["item_gap"]) > 0 else token_gap)
                    if kind == "example_box" and gaps:
                        gaps[0] = float(insets["label_body_gap"])
                    measured_height += sum(gaps) + _content_height_overhead(insets)
                    compact_height = measured_height
                visual = None
                if kind == "figure":
                    source_id = primitive["payload"]["source_id"]; asset = asset_by_id[source_id]
                    figure_width = _content_width(inner_width, insets)
                    figure_height = figure_width / asset["aspect_ratio"]
                    visual = {"source_id": source_id, "width_px": asset["width_px"], "height_px": asset["height_px"], "source_aspect_ratio": asset["aspect_ratio"], "intrinsic_width": round(figure_width, 4), "intrinsic_height": round(figure_height, 4), "minimum_readable_height": max(float(geometry["figure_bundle"]["minimum_readable_figure_height"]), slot.figure_policy.min_readable_height), "fit": "contain", "crop": False}
                    measured_height = compact_height = figure_height + _content_height_overhead(insets)
                measured_height = max(float(geometry["minimum_primitive_height"]), measured_height); compact_height = max(float(geometry["minimum_primitive_height"]), compact_height)
                comparison_geometry = None
                table_geometry = None
                if kind == "comparison":
                    comparison_geometry = {"column_count": comparison_columns, "column_gap": comparison_gap, "cell_width": round(column_width, 4), "cell_height": round(item_height, 4), "label_band_height": round(label_band_height, 4), "body_band_height": round(body_band_height, 4)}
                elif kind == "compact_table":
                    table_geometry = {"column_count": column_count, "column_width": round(table_column_width, 4), "header_height": round(header_height, 4), "row_heights": [round(value, 4) for value in row_heights]}
                primitive_records.append({"primitive_id": primitive_id, "primitive_type": kind, "subsection_id": sub_id, "macro_section_id": macro_id, "slot_id": slot_id, "emphasis": primitive["emphasis"], "coverage_mode": primitive["coverage_mode"], "text_measurement_ids": unit_ids, "text_gaps": [round(value, 4) for value in gaps] if specs and kind not in {"comparison", "compact_table"} else [], "standard_intrinsic_height": round(measured_height, 4), "compact_intrinsic_height": round(compact_height, 4), "standard_padding": role_padding, "compact_padding": compact_padding, "standard_insets": insets, "compact_insets": deepcopy(insets), "comparison_cell_insets": comparison_cell_insets, "comparison_geometry": comparison_geometry, "table_cell_insets": table_cell_insets, "table_geometry": table_geometry, "content_inset_contract_version": geometry.get("primitive_insets", {}).get("contract_version", "legacy"), "visual": visual, "optional_collapse_eligible": False})
    artifact = {"artifact_type": "paper2poster.experimental.svg_flow.typography_measurement", "schema_version": MEASUREMENT_VERSION, "profile": PROFILE, "document_id": fitted["document_id"], "source": {"fitted_content": source_record(fitted_path, fitted, base=output_dir), "resolved_design_tokens": source_record(tokens_path, tokens, base=output_dir), "poster_assets": source_record(assets_path, assets, base=output_dir)}, "geometry_unit": "mm", "header": header_record, "macro_sections": macro_records, "subsections": subsection_records, "primitives": primitive_records, "text_units": text_units, "status": "infeasible" if issues else "measured", "issues": issues, "quality": {"status": "failed" if issues else "complete", "text_unit_count": len(text_units), "primitive_count": len(primitive_records), "font_reduction_below_minimum": False, "coordinates_generated": False, "content_changed": False}}
    report = validate_typography_measurement(artifact, fitted=fitted, tokens=tokens)
    return artifact, report


def validate_typography_measurement(value: Mapping[str, Any], *, fitted: Mapping[str, Any], tokens: Mapping[str, Any]) -> dict[str, Any]:
    errors = schema_errors(value, "hierarchical-typography-measurement.schema.json") + list(value.get("issues", []))
    units_by_parent: dict[str, list[Mapping[str, Any]]] = {}
    for index, unit in enumerate(value.get("text_units", [])):
        units_by_parent.setdefault(unit.get("parent_id", ""), []).append(unit)
        token = tokens["text_roles"].get(unit.get("text_role"), {})
        if float(unit.get("font_size_pt", 0)) + EPSILON < float(token.get("minimum_font_size_pt", 1e9)):
            errors.append(issue("MINIMUM_FONT_VIOLATION", f"$.text_units[{index}]", "Measured font is below its token minimum"))
        if unit.get("line_count") != len(unit.get("wrapped_lines", [])):
            errors.append(issue("WRAPPED_LINE_COUNT", f"$.text_units[{index}]", "Line count differs from wrapped lines"))
        alignment_role = unit.get("alignment_role")
        alignment_token = tokens.get("alignment_roles", {}).get(alignment_role)
        if not alignment_token:
            errors.append(issue("ALIGNMENT_ROLE_UNKNOWN", f"$.text_units[{index}].alignment_role", "Text unit alignment role is not resolved by the Design Token artifact"))
        else:
            expected = {
                "resolved_alignment": alignment_token["alignment"],
                "text_anchor": alignment_token["text_anchor"],
                "padding_policy": alignment_token["padding_policy"],
                "padding_left": float(alignment_token["padding_left"]),
                "padding_right": float(alignment_token["padding_right"]),
                "alignment_source": alignment_token["alignment_source"],
            }
            if any(unit.get(key) != expected_value for key, expected_value in expected.items()):
                errors.append(issue("ALIGNMENT_CONTRACT_NOT_CONSUMED", f"$.text_units[{index}]", "Typography Measurement differs from the resolved role-level alignment contract"))
        if unit.get("design_token_id") != unit.get("text_role"):
            errors.append(issue("ALIGNMENT_DESIGN_TOKEN", f"$.text_units[{index}].design_token_id", "Text unit must retain its typography Design Token ID"))
        expected_color = token.get("resolved_color")
        if expected_color is not None and (unit.get("color_role"), unit.get("resolved_color")) != (token.get("color_role"), expected_color):
            errors.append(issue("COLOR_CONTRACT_NOT_CONSUMED", f"$.text_units[{index}]", "Typography Measurement differs from the resolved role-level color contract"))
        if tokens.get("design_contract_version") == "2.0.0":
            font_fields = ("font_family_role", "requested_font_family", "font_family_candidates", "resolved_font_family", "font_family_css", "font_fallback", "font_fallback_state", "font_resolution_method")
            if any(unit.get(field) != token.get(field) for field in font_fields):
                errors.append(issue("FONT_CONTRACT_NOT_CONSUMED", f"$.text_units[{index}]", "Typography Measurement differs from the resolved font-family fallback contract"))
            if not unit.get("color_role") or not unit.get("resolved_color"):
                errors.append(issue("COLOR_CONTRACT_INCOMPLETE", f"$.text_units[{index}]", "Design Contract 2.0 requires color_role and resolved_color for every visible text unit"))
        if unit.get("text_role") in {"poster_title", "authors", "macro_section_title"} and (unit.get("resolved_alignment"), unit.get("text_anchor")) != ("center", "middle"):
            errors.append(issue("TITLE_ALIGNMENT", f"$.text_units[{index}]", "Poster Title, Authors, and Macro Section titles must resolve to center/middle"))
        if unit.get("text_role") == "macro_section_title" and unit.get("alignment_source") != "template_manifest":
            errors.append(issue("MANIFEST_ALIGNMENT_NOT_CONSUMED", f"$.text_units[{index}]", "Macro Section alignment must consume the template manifest contract"))
        if unit.get("text_role") == "subsection_title" and (unit.get("resolved_alignment"), unit.get("text_anchor")) != ("left", "start"):
            errors.append(issue("SUBSECTION_ALIGNMENT", f"$.text_units[{index}]", "Subsection titles must remain left/start"))
    expected_primitives = {primitive["primitive_id"] for projection in fitted.get("slot_projections", []) for subsection in projection["macro_section"]["subsections"] for primitive in subsection["primitives"]}
    measured = [item.get("primitive_id") for item in value.get("primitives", [])]
    if set(measured) != expected_primitives or len(measured) != len(set(measured)):
        errors.append(issue("MEASUREMENT_PRIMITIVE_COVERAGE", "$.primitives", "Every fitted Primitive must be measured exactly once"))
    for projection in fitted.get("slot_projections", []):
        for subsection in projection["macro_section"]["subsections"]:
            for primitive in subsection["primitives"]:
                expected = [text for _, _, _, text in _primitive_text_specs(primitive)]
                actual = [unit["text"] for unit in sorted(units_by_parent.get(primitive["primitive_id"], []), key=lambda unit: unit["order"])]
                if actual != expected:
                    errors.append(issue("MEASUREMENT_ATOMIC_TEXT_COVERAGE", f"$.primitives[{primitive['primitive_id']}]", "Bullet, step, comparison, example, caption, annotation, and interpretation text units must be measured atomically and exactly"))
    return {"artifact_type": "paper2poster.experimental.svg_flow.typography_measurement_validation_report", "schema_version": "1.0.0", "document_id": value.get("document_id"), "valid": not errors, "feasible": value.get("status") == "measured" and not errors, "checks": {"schema": not any(item["code"] == "JSON_SCHEMA" for item in errors), "primitive_coverage": not any(item["code"] == "MEASUREMENT_PRIMITIVE_COVERAGE" for item in errors), "atomic_text_coverage": not any(item["code"] == "MEASUREMENT_ATOMIC_TEXT_COVERAGE" for item in errors), "minimum_fonts": not any(item["code"] == "MINIMUM_FONT_VIOLATION" for item in errors), "wrapped_lines": not any(item["code"] == "WRAPPED_LINE_COUNT" for item in errors), "alignment_roles_resolved": not any(item["code"] in {"ALIGNMENT_ROLE_UNKNOWN", "ALIGNMENT_CONTRACT_NOT_CONSUMED", "ALIGNMENT_DESIGN_TOKEN"} for item in errors), "color_roles_resolved": not any(item["code"] in {"COLOR_CONTRACT_NOT_CONSUMED", "COLOR_CONTRACT_INCOMPLETE"} for item in errors), "font_roles_resolved": not any(item["code"] == "FONT_CONTRACT_NOT_CONSUMED" for item in errors), "template_manifest_alignment_consumed": not any(item["code"] == "MANIFEST_ALIGNMENT_NOT_CONSUMED" for item in errors), "title_alignment": not any(item["code"] == "TITLE_ALIGNMENT" for item in errors), "subsection_alignment": not any(item["code"] == "SUBSECTION_ALIGNMENT" for item in errors), "no_coordinates": all("bbox" not in item and "x" not in item and "y" not in item for item in value.get("text_units", [])), "content_immutable": True}, "errors": errors, "warnings": []}


def place_hierarchical_text(*, layout: Mapping[str, Any], layout_path: Path, measurement: Mapping[str, Any], measurement_path: Path, output_dir: Path, schema_version: str = TEXT_LAYOUT_VERSION) -> tuple[dict[str, Any], dict[str, Any]]:
    object_by_measurement = {item.get("measurement_id"): item for item in layout["objects"] if item.get("measurement_id")}
    blocks = []; issues = []
    for unit in measurement["text_units"]:
        geometry = object_by_measurement.get(unit["measurement_id"])
        if geometry is None:
            issues.append(issue("MISSING_TEXT_GEOMETRY", f"$.text_units[{unit['measurement_id']}]", "No final Flow Layout bbox exists")); continue
        bbox = geometry["bbox"]; line_height_mm = points_to_unit(unit["line_height_pt"], "mm")
        alignment = unit["resolved_alignment"]
        anchor_x = _anchor_x(bbox, alignment, float(unit["padding_left"]), float(unit["padding_right"]))
        line_boxes = []
        for index, (line, width) in enumerate(zip(unit["wrapped_lines"], unit["line_widths"]), start=1):
            line_boxes.append({"line_index": index, "text": line, "bbox": {"x": _line_x(anchor_x, float(width), alignment), "y": round(bbox["y"] + (index - 1) * line_height_mm, 4), "width": round(width, 4), "height": round(line_height_mm, 4)}, "anchor_x": anchor_x, "baseline_y": round(bbox["y"] + (index - 1) * line_height_mm + line_height_mm * 0.8, 4), "text_anchor": unit["text_anchor"]})
        overflow = unit["intrinsic_height"] > bbox["height"] + EPSILON or unit["intrinsic_width"] > bbox["width"] + EPSILON
        if overflow: issues.append(issue("TEXT_PLACEMENT_OVERFLOW", f"$.text_blocks[{unit['measurement_id']}]", "Frozen measurement does not fit final bbox"))
        if unit.get("design_contract_version") == "2.0.0" and (not unit.get("color_role") or not unit.get("resolved_color")):
            issues.append(issue("TEXT_COLOR_CONTRACT_INCOMPLETE", f"$.text_blocks[{unit['measurement_id']}]", "Design Contract 2.0 text cannot be placed without color_role and resolved fill"))
        typography = {
            "font_family": unit["resolved_font_family"],
            "font_size_pt": unit["font_size_pt"], "minimum_font_size_pt": unit["minimum_font_size_pt"], "font_weight": unit["font_weight"], "line_height_pt": unit["line_height_pt"],
            "color_role": unit.get("color_role", "legacy_blue"), "fill": unit.get("resolved_color", LEGACY_COLOR_BY_ROLE.get(unit["text_role"], "#244f88")), "measurement_source": unit["measurement_id"],
            "design_contract_version": unit.get("design_contract_version", "1.0.0"),
        }
        if unit.get("design_contract_version") == "2.0.0":
            typography.update({
                "font_family_role": unit["font_family_role"], "requested_font_family": unit["requested_font_family"],
                "font_family_candidates": deepcopy(unit["font_family_candidates"]), "resolved_font_family": unit["resolved_font_family"],
                "font_family_css": unit["font_family_css"], "font_fallback": unit["font_fallback"],
                "font_fallback_state": unit["font_fallback_state"], "font_resolution_method": unit["font_resolution_method"],
            })
        blocks.append({"id": f"text-{unit['measurement_id']}", "measurement_id": unit["measurement_id"], "layout_object_id": geometry["id"], "parent_id": unit["parent_id"], "text_role": unit["text_role"], "alignment_role": unit["alignment_role"], "text": unit["text"], "bbox": deepcopy(bbox), "container_bbox": deepcopy(bbox), "alignment": alignment, "text_anchor": unit["text_anchor"], "anchor_x": anchor_x, "anchor_y": line_boxes[0]["baseline_y"] if line_boxes else round(float(bbox["y"]), 4), "padding_policy": unit["padding_policy"], "padding_left": unit["padding_left"], "padding_right": unit["padding_right"], "design_token_id": unit["design_token_id"], "alignment_source": unit["alignment_source"], "typography": typography, "lines": deepcopy(unit["wrapped_lines"]), "line_boxes": line_boxes, "overflow": overflow})
    artifact = {"artifact_type": "paper2poster.experimental.svg_flow.hierarchical_text_layout", "schema_version": schema_version, "profile": PROFILE, "document_id": layout["document_id"], "source": {"flow_layout": source_record(layout_path, layout, base=output_dir), "typography_measurement": source_record(measurement_path, measurement, base=output_dir)}, "geometry_unit": "mm", "text_blocks": blocks, "status": "infeasible" if issues or layout.get("status") != "feasible" else "placed", "issues": issues, "quality": {"status": "failed" if issues else "complete", "measurement_line_breaks_preserved": True, "font_sizes_preserved": True, "layout_bbox_changed": False, "text_block_count": len(blocks), "overflow_count": sum(item["overflow"] for item in blocks)}}
    return artifact, validate_text_layout(artifact, layout=layout, measurement=measurement)


def validate_text_layout(value: Mapping[str, Any], *, layout: Mapping[str, Any], measurement: Mapping[str, Any]) -> dict[str, Any]:
    errors = schema_errors(value, "hierarchical-flow-text-layout.schema.json") + list(value.get("issues", []))
    unit_by_id = {item["measurement_id"]: item for item in measurement.get("text_units", [])}; seen = []
    object_by_id = {item["id"]: item for item in layout.get("objects", [])}
    for index, block in enumerate(value.get("text_blocks", [])):
        mid = block.get("measurement_id"); seen.append(mid); unit = unit_by_id.get(mid); geometry = object_by_id.get(block.get("layout_object_id"))
        if unit is None or geometry is None:
            errors.append(issue("TEXT_LINKAGE", f"$.text_blocks[{index}]", "Text block lacks measurement or final geometry")); continue
        if block.get("lines") != unit.get("wrapped_lines") or block.get("text") != unit.get("text"):
            errors.append(issue("MEASUREMENT_PLACEMENT_CHANGED", f"$.text_blocks[{index}]", "Placement changed text or wrapping"))
        if block.get("bbox") != geometry.get("bbox"):
            errors.append(issue("TEXT_BBOX_MISMATCH", f"$.text_blocks[{index}]", "Text bbox differs from Flow Layout truth"))
        if block.get("container_bbox") != geometry.get("bbox"):
            errors.append(issue("TEXT_CONTAINER_BBOX_MISMATCH", f"$.text_blocks[{index}]", "Alignment container bbox differs from the final Flow Layout Text Region"))
        if block.get("typography", {}).get("font_size_pt") != unit.get("font_size_pt"):
            errors.append(issue("TEXT_FONT_CHANGED", f"$.text_blocks[{index}]", "Placement changed measured font size"))
        if unit.get("resolved_color") is not None and (block.get("typography", {}).get("color_role"), block.get("typography", {}).get("fill")) != (unit.get("color_role"), unit.get("resolved_color")):
            errors.append(issue("TEXT_COLOR_CHANGED", f"$.text_blocks[{index}]", "Placement changed the measured text color role"))
        if unit.get("design_contract_version") == "2.0.0":
            typography = block.get("typography", {})
            expected_font = {
                "font_family_role": unit.get("font_family_role"), "requested_font_family": unit.get("requested_font_family"),
                "font_family_candidates": unit.get("font_family_candidates"), "font_family": unit.get("resolved_font_family"),
                "resolved_font_family": unit.get("resolved_font_family"), "font_family_css": unit.get("font_family_css"),
                "font_fallback": unit.get("font_fallback"), "font_fallback_state": unit.get("font_fallback_state"), "font_resolution_method": unit.get("font_resolution_method"),
            }
            if any(typography.get(key) != expected for key, expected in expected_font.items()):
                errors.append(issue("TEXT_FONT_RESOLUTION_CHANGED", f"$.text_blocks[{index}]", "Placement changed the measured font fallback resolution"))
            if not typography.get("color_role") or not typography.get("fill"):
                errors.append(issue("TEXT_COLOR_CONTRACT_INCOMPLETE", f"$.text_blocks[{index}]", "Design Contract 2.0 requires color_role and fill in Flow Text Layout"))
        alignment_fields = {"alignment": "resolved_alignment", "text_anchor": "text_anchor", "padding_policy": "padding_policy", "padding_left": "padding_left", "padding_right": "padding_right", "design_token_id": "design_token_id", "alignment_source": "alignment_source", "alignment_role": "alignment_role"}
        if any(block.get(block_key) != unit.get(unit_key) for block_key, unit_key in alignment_fields.items()):
            errors.append(issue("TEXT_ALIGNMENT_CHANGED", f"$.text_blocks[{index}]", "Placement changed the measured alignment contract"))
        expected_anchor = _anchor_x(block["container_bbox"], block["alignment"], float(block["padding_left"]), float(block["padding_right"]))
        if abs(float(block.get("anchor_x", -1e9)) - expected_anchor) > EPSILON:
            errors.append(issue("TEXT_ANCHOR_GEOMETRY", f"$.text_blocks[{index}].anchor_x", "anchor_x does not match container bbox and alignment"))
        if block.get("alignment") == "center" and abs(float(block.get("anchor_x", 0)) - float(block["container_bbox"]["x"])) <= EPSILON:
            errors.append(issue("CENTER_ANCHOR_AT_LEFT_EDGE", f"$.text_blocks[{index}].anchor_x", "Centered text may not use the container left edge as its anchor"))
        for line_index, (line_box, line_width) in enumerate(zip(block.get("line_boxes", []), unit.get("line_widths", []))):
            expected_line_x = _line_x(expected_anchor, float(line_width), block["alignment"])
            if abs(float(line_box.get("anchor_x", -1e9)) - expected_anchor) > EPSILON or line_box.get("text_anchor") != block.get("text_anchor") or abs(float(line_box.get("bbox", {}).get("x", -1e9)) - expected_line_x) > EPSILON:
                errors.append(issue("TEXT_LINE_ALIGNMENT", f"$.text_blocks[{index}].line_boxes[{line_index}]", "Line geometry or anchor differs from the resolved block alignment"))
        if block.get("text_role") in {"poster_title", "authors", "macro_section_title"} and (block.get("alignment"), block.get("text_anchor")) != ("center", "middle"):
            errors.append(issue("TITLE_ALIGNMENT", f"$.text_blocks[{index}]", "Poster Title, Authors, and Macro Section titles must be center/middle"))
        if block.get("text_role") == "subsection_title" and (block.get("alignment"), block.get("text_anchor")) != ("left", "start"):
            errors.append(issue("SUBSECTION_ALIGNMENT", f"$.text_blocks[{index}]", "Subsection title must remain left/start"))
    if set(seen) != set(unit_by_id) or len(seen) != len(set(seen)):
        errors.append(issue("TEXT_UNIT_COVERAGE", "$.text_blocks", "Every measured text unit must be placed exactly once"))
    return {"artifact_type": "paper2poster.experimental.svg_flow.hierarchical_text_layout_validation_report", "schema_version": "1.0.0", "document_id": value.get("document_id"), "valid": not errors, "feasible": value.get("status") == "placed" and not errors, "checks": {"schema": not any(item["code"] == "JSON_SCHEMA" for item in errors), "measurement_placement_consistency": not any(item["code"] == "MEASUREMENT_PLACEMENT_CHANGED" for item in errors), "font_consistency": not any(item["code"] in {"TEXT_FONT_CHANGED", "TEXT_FONT_RESOLUTION_CHANGED"} for item in errors), "color_contract": not any(item["code"] in {"TEXT_COLOR_CHANGED", "TEXT_COLOR_CONTRACT_INCOMPLETE"} for item in errors), "bbox_consistency": not any(item["code"] in {"TEXT_BBOX_MISMATCH", "TEXT_CONTAINER_BBOX_MISMATCH"} for item in errors), "alignment_contract": not any(item["code"] in {"TEXT_ALIGNMENT_CHANGED", "TEXT_ANCHOR_GEOMETRY", "CENTER_ANCHOR_AT_LEFT_EDGE", "TEXT_LINE_ALIGNMENT", "TITLE_ALIGNMENT", "SUBSECTION_ALIGNMENT"} for item in errors), "line_baselines": all(all("baseline_y" in line for line in block.get("line_boxes", [])) for block in value.get("text_blocks", [])), "coverage": not any(item["code"] == "TEXT_UNIT_COVERAGE" for item in errors), "overflow_free": not any(block.get("overflow") for block in value.get("text_blocks", []))}, "errors": errors, "warnings": []}


__all__ = ["measure_hierarchical_typography", "place_hierarchical_text", "resolve_design_tokens", "validate_text_layout", "validate_typography_measurement"]
