"""Resolve fixed assignments and estimate source-grounded content extents."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import re
from typing import Any

from module4.text_measurement import points_to_unit, wrap_text

from .models import (
    SCHEMA_VERSION,
    AssignmentError,
    ParsedTemplate,
    Slot,
    ValidationIssue,
)
from .template_parser import _json_schema_issues
from .typography_policy import (
    DEFAULT_FLOW_TYPOGRAPHY_POLICY,
    style_for_content,
)


PACKAGE_ROOT = Path(__file__).resolve().parent
ASSIGNMENT_SCHEMA_PATH = (
    PACKAGE_ROOT / "schemas" / "fixed-slot-assignment.schema.json"
)
WORD_PATTERN = re.compile(r"\b[\w’'-]+\b", re.UNICODE)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise AssignmentError(
            [ValidationIssue("INPUT_LOAD", str(path), str(exc))]
        ) from exc


def _input_path(
    assignment_path: Path,
    value: str,
) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = assignment_path.parent / path
    return path.resolve()


def load_and_resolve_assignment(
    template: ParsedTemplate,
    assignment_path: str | Path,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Resolve a human-written mapping against immutable Module 3 artifacts."""
    resolved_assignment_path = Path(assignment_path).expanduser().resolve()
    assignment = _load_json(resolved_assignment_path)
    issues = _json_schema_issues(assignment, ASSIGNMENT_SCHEMA_PATH)
    if issues:
        raise AssignmentError(issues)

    paths = {
        name: _input_path(resolved_assignment_path, raw_path)
        for name, raw_path in assignment["inputs"].items()
    }
    inputs = {name: _load_json(path) for name, path in paths.items()}
    document_ids = {
        assignment["document_id"],
        *(value.get("document_id") for value in inputs.values()),
    }
    if len(document_ids) != 1:
        issues.append(
            ValidationIssue(
                "DOCUMENT_ID_MISMATCH",
                "$.document_id",
                "assignment and all Module 3 inputs must have one document_id",
                context={"document_ids": sorted(str(value) for value in document_ids)},
            )
        )

    content = inputs["poster_content"]
    assets = inputs["poster_assets"]
    spec = inputs["poster_spec"]
    section_by_id = {
        section["id"]: section for section in content.get("sections", [])
    }
    spec_section_by_id = {
        section["id"]: section
        for section in spec.get("layout", {}).get("sections", [])
    }
    visual_by_source = {
        visual["source_id"]: visual
        for visual in spec.get("visual_elements", [])
    }
    asset_by_source = {
        asset["source_id"]: asset for asset in assets.get("assets", [])
    }
    slot_by_id = template.slot_by_id
    seen_slots: set[str] = set()
    seen_sections: set[str] = set()
    resolved_values: list[dict[str, Any]] = []
    runtime: dict[str, Any] = {}

    for index, value in enumerate(assignment["slot_assignments"]):
        path = f"$.slot_assignments[{index}]"
        slot_id = value["slot_id"]
        section_id = value["section_id"]
        content_type = value["content_type"]
        slot = slot_by_id.get(slot_id)
        section = section_by_id.get(section_id)
        spec_section = spec_section_by_id.get(section_id)
        if slot_id in seen_slots:
            issues.append(
                ValidationIssue(
                    "DUPLICATE_SLOT_ASSIGNMENT",
                    f"{path}.slot_id",
                    f"slot {slot_id!r} is assigned more than once",
                )
            )
        seen_slots.add(slot_id)
        if section_id in seen_sections:
            issues.append(
                ValidationIssue(
                    "DUPLICATE_SECTION_ASSIGNMENT",
                    f"{path}.section_id",
                    f"section {section_id!r} is assigned more than once",
                )
            )
        seen_sections.add(section_id)
        if slot is None:
            issues.append(
                ValidationIssue(
                    "UNKNOWN_SLOT", f"{path}.slot_id", f"unknown slot {slot_id!r}"
                )
            )
        elif content_type not in slot.allowed_content:
            issues.append(
                ValidationIssue(
                    "CONTENT_TYPE_NOT_ALLOWED",
                    f"{path}.content_type",
                    f"slot {slot_id!r} does not allow {content_type!r}",
                )
            )
        if section is None or spec_section is None:
            issues.append(
                ValidationIssue(
                    "UNKNOWN_SECTION",
                    f"{path}.section_id",
                    f"section {section_id!r} is absent from Module 3 inputs",
                )
            )
            continue

        source_id = value.get("source_id")
        visual = visual_by_source.get(source_id) if source_id else None
        asset = asset_by_source.get(source_id) if source_id else None
        if content_type in {"figure", "figure_text"}:
            if visual is None or asset is None:
                issues.append(
                    ValidationIssue(
                        "UNKNOWN_VISUAL",
                        f"{path}.source_id",
                        f"visual {source_id!r} must exist in spec and assets",
                    )
                )
            elif visual["section_id"] != section_id:
                issues.append(
                    ValidationIssue(
                        "VISUAL_SECTION_MISMATCH",
                        f"{path}.source_id",
                        f"visual {source_id!r} belongs to "
                        f"{visual['section_id']!r}",
                    )
                )

        blocks = list(section["content_blocks"])
        resolved = {
            "slot_id": slot_id,
            "section_id": section_id,
            "content_type": content_type,
            "source_id": source_id,
            "section_title": section["title"],
            "content_block_ids": [block["block_id"] for block in blocks],
            "grounding": {
                "title_source_ids": list(section["title_source_ids"]),
                "content_blocks": [
                    {
                        "block_id": block["block_id"],
                        "source_ids": list(block["source_ids"]),
                        "claim_ids": list(block["claim_ids"]),
                        "evidence_ids": list(block["evidence_ids"]),
                    }
                    for block in blocks
                ],
            },
            "visual": (
                {
                    "source_id": source_id,
                    "aspect_ratio": asset["aspect_ratio"],
                    "width_px": asset["width_px"],
                    "height_px": asset["height_px"],
                    "display_role": visual["display_role"],
                    "size_level": visual["size_level"],
                    "caption_block_id": visual["caption_block_id"],
                }
                if visual is not None and asset is not None
                else None
            ),
        }
        resolved_values.append(resolved)
        runtime[slot_id] = {
            "assignment": resolved,
            "section": section,
            "spec_section": spec_section,
            "visual": visual,
            "asset": asset,
        }

    for slot in template.slots:
        if slot.budget.required and slot.id not in seen_slots:
            issues.append(
                ValidationIssue(
                    "REQUIRED_SLOT_UNASSIGNED",
                    f"$.slots[{slot.id}]",
                    "required slot has no fixed assignment",
                )
            )
    if issues:
        raise AssignmentError(issues)

    resolved_output = {
        "artifact_type": (
            "paper2poster.experimental.svg_flow.resolved_slot_assignment"
        ),
        "schema_version": SCHEMA_VERSION,
        "document_id": assignment["document_id"],
        "template": {
            "template_id": template.template_id,
            "template_version": template.template_version,
            "template_svg_sha256": template.svg_sha256,
            "template_manifest_sha256": template.manifest_sha256,
        },
        "inputs": {
            name: {
                "path": path.name,
                "sha256": _sha256(path),
                "artifact_type": inputs[name].get("artifact_type"),
                "schema_version": inputs[name].get("schema_version"),
            }
            for name, path in paths.items()
        },
        "assignment_source": {
            "path": resolved_assignment_path.name,
            "sha256": _sha256(resolved_assignment_path),
            "mode": "fixed_fixture",
            "agent_generated": False,
        },
        "slot_assignments": resolved_values,
        "unassigned_slot_ids": [
            slot.id for slot in template.slots if slot.id not in seen_slots
        ],
    }
    return resolved_output, runtime


def _unit_to_points(value: float, unit: str) -> float:
    if unit == "pt":
        return value
    if unit == "in":
        return value * 72.0
    if unit == "mm":
        return value / 25.4 * 72.0
    if unit == "cm":
        return value / 2.54 * 72.0
    if unit == "px":
        return value / 96.0 * 72.0
    raise ValueError(f"unsupported unit: {unit!r}")


def _text_extent(
    text: str,
    content_kind: str,
    *,
    width: float,
    unit: str,
    typography_policy: Any = None,
) -> dict[str, Any]:
    style = style_for_content(
        content_kind,
        typography_policy or DEFAULT_FLOW_TYPOGRAPHY_POLICY,
    )
    wrapped = wrap_text(
        text,
        max_width=_unit_to_points(width, unit),
        font_size=style.font_size_pt,
        font_weight=style.font_weight,
    )
    return {
        "content_kind": content_kind,
        "line_count": len(wrapped.lines),
        "height": round(
            points_to_unit(
                len(wrapped.lines) * style.line_height_pt,
                unit,
            ),
            4,
        ),
        "font_size_pt": style.font_size_pt,
        "minimum_font_size_pt": style.minimum_size_pt,
        "line_height_pt": style.line_height_pt,
        "glyph_overflow": wrapped.glyph_overflow,
    }


def _word_count(text: str) -> int:
    return len(WORD_PATTERN.findall(text))


def _bullet_count(blocks: list[dict[str, Any]]) -> int:
    count = 0
    for block in blocks:
        if block["type"] in {"bullet_list", "method_steps", "bullet"}:
            count += max(1, len([line for line in block["text"].splitlines() if line]))
    return count


def estimate_slot_content(
    slot: Slot,
    runtime_value: dict[str, Any] | None,
    *,
    unit: str,
    typography_policy: Any = None,
) -> tuple[dict[str, Any], list[ValidationIssue]]:
    """Estimate one slot without changing text or typography."""
    if runtime_value is None:
        return (
            {
                "assigned": False,
                "required_height": slot.height_policy.min_height,
                "content_min_height": slot.height_policy.min_height,
                "text": {
                    "word_count": 0,
                    "line_count": 0,
                    "bullet_count": 0,
                    "blocks": [],
                },
                "figure": None,
                "figures": [],
                "caption": None,
                "captions": [],
                "components": [],
            },
            [],
        )

    assignment = runtime_value["assignment"]
    section = runtime_value["section"]
    content_type = assignment["content_type"]
    inner_width = slot.initial_box.width - 2 * slot.padding
    issues: list[ValidationIssue] = []
    if inner_width <= 0:
        issues.append(
            ValidationIssue(
                "NO_INNER_WIDTH",
                f"$.slots[{slot.id}]",
                "slot padding leaves no usable width",
            )
        )
        inner_width = 0.01

    components: list[dict[str, Any]] = []
    header = _text_extent(
        section["title"],
        "section_title",
        width=inner_width,
        unit=unit,
        typography_policy=typography_policy,
    )
    components.append({"role": "section_header", **header})

    visual_values = list(runtime_value.get("visuals", []))
    if not visual_values and runtime_value.get("visual"):
        visual_values = [runtime_value["visual"]]
    asset_values = list(runtime_value.get("assets", []))
    if not asset_values and runtime_value.get("asset"):
        asset_values = [runtime_value["asset"]]
    all_blocks = list(section["content_blocks"])
    block_by_id = {block["block_id"]: block for block in all_blocks}
    body_blocks = [
        block
        for block in all_blocks
        if block["type"] != "figure_caption"
        and content_type != "figure"
    ]
    body_measurements: list[dict[str, Any]] = []
    for block in body_blocks:
        extent = _text_extent(
            block["text"],
            block["type"],
            width=inner_width,
            unit=unit,
            typography_policy=typography_policy,
        )
        measured = {"block_id": block["block_id"], **extent}
        body_measurements.append(measured)
        components.append({"role": "body", **measured})

    figure_values: list[dict[str, Any]] = []
    caption_values: list[dict[str, Any]] = []
    if content_type in {"figure", "figure_text"}:
        for visual_index, (visual, asset) in enumerate(
            zip(visual_values, asset_values)
        ):
            aspect_ratio = float(asset["aspect_ratio"])
            if not math.isfinite(aspect_ratio) or aspect_ratio <= 0:
                issues.append(
                    ValidationIssue(
                        "INVALID_ASPECT_RATIO",
                        f"$.slots[{slot.id}].figures[{visual_index}]",
                        f"invalid aspect ratio {aspect_ratio!r}",
                    )
                )
                aspect_ratio = 1.0
            natural_width = inner_width
            natural_height = natural_width / aspect_ratio
            fitted_width = natural_width
            fitted_height = natural_height
            limited_by_max = False
            if fitted_height > slot.figure_policy.max_height:
                fitted_height = slot.figure_policy.max_height
                fitted_width = fitted_height * aspect_ratio
                limited_by_max = True
            readable = (
                fitted_height + 0.01
                >= slot.figure_policy.min_readable_height
            )
            if not readable:
                issues.append(
                    ValidationIssue(
                        "FIGURE_BELOW_MIN_READABLE",
                        f"$.slots[{slot.id}].figures[{visual_index}]",
                        "full-width aspect fit is below minimum readable "
                        "height",
                        context={
                            "source_id": asset["source_id"],
                            "fitted_height": round(fitted_height, 4),
                            "minimum": (
                                slot.figure_policy.min_readable_height
                            ),
                        },
                    )
                )
            figure_value = {
                "source_id": asset["source_id"],
                "source_aspect_ratio": aspect_ratio,
                "fit": "contain",
                "crop": False,
                "available_width": round(inner_width, 4),
                "natural_width": round(natural_width, 4),
                "natural_height": round(natural_height, 4),
                "fitted_width": round(fitted_width, 4),
                "fitted_height": round(fitted_height, 4),
                "min_readable_height": (
                    slot.figure_policy.min_readable_height
                ),
                "max_height": slot.figure_policy.max_height,
                "limited_by_max_height": limited_by_max,
                "readable": readable,
                "display_role": visual["display_role"],
                "size_level": visual["size_level"],
            }
            figure_values.append(figure_value)
            components.append(
                {
                    "role": "figure",
                    "source_id": asset["source_id"],
                    "height": round(fitted_height, 4),
                    "width": round(fitted_width, 4),
                }
            )
            caption_block = block_by_id.get(visual["caption_block_id"])
            if caption_block is not None:
                caption_value = {
                    "block_id": caption_block["block_id"],
                    "visual_source_id": asset["source_id"],
                    **_text_extent(
                        caption_block["text"],
                        "figure_caption",
                        width=inner_width,
                        unit=unit,
                        typography_policy=typography_policy,
                    ),
                }
                caption_values.append(caption_value)
                components.append({"role": "caption", **caption_value})

    word_count = sum(_word_count(block["text"]) for block in body_blocks)
    line_count = sum(value["line_count"] for value in body_measurements)
    bullet_count = _bullet_count(body_blocks)
    if word_count > slot.budget.max_words:
        issues.append(
            ValidationIssue(
                "TEXT_WORD_BUDGET_EXCEEDED",
                f"$.slots[{slot.id}].text",
                f"{word_count} words exceed max {slot.budget.max_words}",
            )
        )
    if line_count > slot.budget.max_lines:
        issues.append(
            ValidationIssue(
                "TEXT_LINE_BUDGET_EXCEEDED",
                f"$.slots[{slot.id}].text",
                f"{line_count} lines exceed max {slot.budget.max_lines}",
            )
        )
    if bullet_count > slot.budget.max_bullets:
        issues.append(
            ValidationIssue(
                "TEXT_BULLET_BUDGET_EXCEEDED",
                f"$.slots[{slot.id}].text",
                f"{bullet_count} bullets exceed max {slot.budget.max_bullets}",
            )
        )
    if word_count < slot.budget.min_words:
        issues.append(
            ValidationIssue(
                "TEXT_BELOW_TARGET_RANGE",
                f"$.slots[{slot.id}].text",
                f"{word_count} words are below target {slot.budget.min_words}; "
                "content is preserved and no filler is generated",
                severity="warning",
            )
        )

    component_height = sum(float(value["height"]) for value in components)
    inter_component_count = max(0, len(components) - 1)
    required_height = (
        2 * slot.padding
        + component_height
        + inter_component_count * slot.internal_gap
    )
    return (
        {
            "assigned": True,
            "required_height": round(required_height, 4),
            "content_min_height": round(
                max(slot.height_policy.min_height, required_height), 4
            ),
            "text": {
                "word_count": word_count,
                "line_count": line_count,
                "bullet_count": bullet_count,
                "budget": slot.budget.as_dict(),
                "blocks": body_measurements,
                "below_target_range": word_count < slot.budget.min_words,
            },
            "figure": figure_values[0] if figure_values else None,
            "figures": figure_values,
            "caption": caption_values[0] if caption_values else None,
            "captions": caption_values,
            "components": components,
        },
        issues,
    )
