#!/usr/bin/env python3
"""Validate poster_spec.json and its content/narrative allocations."""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Iterable, Mapping
from pathlib import Path
import sys
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module2.common import safe_local_path  # noqa: E402
from module3.common import (  # noqa: E402
    DEFAULT_CONTENT_SCHEMA,
    DEFAULT_NARRATIVE_SCHEMA,
    DEFAULT_SPEC_SCHEMA,
    Module3Error,
    content_schema,
    file_sha256,
    load_json_object,
    narrative_schema,
    spec_response_schema,
    spec_schema,
    validation_errors,
    write_json_atomic,
)


LAYOUT_POSITIONS = {
    "three_column": {"column_1", "column_2", "column_3"},
    "two_column": {"column_1", "column_2"},
    "central_method": {
        "left_support",
        "center_focus",
        "right_support",
        "bottom_evidence",
    },
    "story_flow": {"flow_start", "flow_middle", "flow_end"},
}

REQUIRED_LAYOUT_POSITIONS = {
    "three_column": {"column_1", "column_2", "column_3"},
    "two_column": {"column_1", "column_2"},
    "central_method": {"center_focus", "bottom_evidence"},
    "story_flow": {"flow_start", "flow_middle", "flow_end"},
}

NARRATIVE_VISUAL_DISPLAY_ROLES = {
    "establish_context": {"context"},
    "establish_problem": {"context"},
    "explain_concept": {"focal_insight", "context"},
    "explain_method": {"focal_method"},
    "illustrate_pipeline": {"focal_method"},
    "show_system": {"focal_method"},
    "support_argument": {
        "focal_insight",
        "primary_evidence",
        "supporting_evidence",
    },
    "show_evidence": {"primary_evidence", "supporting_evidence"},
    "highlight_result": {"primary_evidence"},
    "compare_results": {"comparison", "primary_evidence"},
    "illustrate_example": {"context", "supporting_evidence"},
}

HERO_DISPLAY_ROLES = {
    "focal_insight",
    "focal_method",
    "primary_evidence",
}


def _error(
    errors: list[dict[str, str]],
    code: str,
    path: str,
    message: str,
) -> None:
    errors.append({"code": code, "path": path, "message": message})


def _warning(
    warnings: list[dict[str, Any]],
    code: str,
    path: str,
    message: str,
    *,
    source_ids: Iterable[str] = (),
) -> None:
    warnings.append(
        {
            "code": code,
            "path": path,
            "message": message,
            "source_ids": list(source_ids),
        }
    )


def _duplicates(values: Iterable[str]) -> list[str]:
    counts = Counter(values)
    return sorted(value for value, count in counts.items() if count > 1)


def _ratio(values: Iterable[bool]) -> float:
    items = list(values)
    if not items:
        return 1.0
    return round(sum(items) / len(items), 6)


def linked_narrative_path(
    poster_content: str | Path,
    content: Mapping[str, Any],
) -> Path:
    """Resolve the narrative declared by poster_content inside its directory."""
    content_path = Path(poster_content).expanduser().resolve()
    declared = content.get("source", {}).get("poster_narrative_path")
    if not isinstance(declared, str):
        raise Module3Error(
            "poster_content.json does not declare poster_narrative_path"
        )
    narrative_path = safe_local_path(
        declared,
        base_dir=content_path.parent,
    )
    if narrative_path is None:
        raise Module3Error(
            "poster_content.json declares an unsafe poster_narrative_path"
        )
    return narrative_path


def load_layout_inputs(
    poster_content: str | Path,
    poster_narrative: str | Path | None = None,
    *,
    content_schema_path: str | Path = DEFAULT_CONTENT_SCHEMA,
    narrative_schema_path: str | Path = DEFAULT_NARRATIVE_SCHEMA,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Load content and its linked narrative, then validate their hash chain."""
    content_path = Path(poster_content).expanduser().resolve()
    content = load_json_object(content_path)
    errors = validation_errors(
        content,
        content_schema(content_schema_path),
    )
    if errors:
        details = "\n".join(
            f"- {error['path']}: {error['message']}"
            for error in errors[:20]
        )
        raise Module3Error(f"Invalid Module 3.3 content schema:\n{details}")

    declared_narrative_path = linked_narrative_path(content_path, content)
    narrative_path = (
        Path(poster_narrative).expanduser().resolve()
        if poster_narrative is not None
        else declared_narrative_path
    )
    narrative = load_json_object(narrative_path)
    errors = []
    errors.extend(
        validation_errors(
            narrative,
            narrative_schema(narrative_schema_path),
        )
    )
    if errors:
        details = "\n".join(
            f"- {error['path']}: {error['message']}"
            for error in errors[:20]
        )
        raise Module3Error(f"Invalid Module 3.3 input schema:\n{details}")

    if content["document_id"] != narrative["document_id"]:
        _error(
            errors,
            "DOCUMENT_ID_MISMATCH",
            "$.document_id",
            "poster content and narrative document IDs differ",
        )
    content_source = content["source"]
    if narrative_path != declared_narrative_path:
        _error(
            errors,
            "NARRATIVE_PATH_MISMATCH",
            "$.source.poster_narrative_path",
            (
                f"declared {declared_narrative_path}, received "
                f"{narrative_path}"
            ),
        )
    expected_narrative_hash = file_sha256(narrative_path)
    if (
        content_source["poster_narrative_sha256"]
        != expected_narrative_hash
    ):
        _error(
            errors,
            "NARRATIVE_HASH_MISMATCH",
            "$.source.poster_narrative_sha256",
            f"expected {expected_narrative_hash}",
        )
    if (
        content_source["poster_narrative_schema_version"]
        != narrative["schema_version"]
    ):
        _error(
            errors,
            "NARRATIVE_SCHEMA_VERSION_MISMATCH",
            "$.source.poster_narrative_schema_version",
            f"expected {narrative['schema_version']}",
        )

    semantic_pairs = {
        "semantic_representation_path": (
            narrative["source"]["semantic_representation_path"]
        ),
        "semantic_representation_sha256": (
            narrative["source"]["semantic_representation_sha256"]
        ),
        "semantic_schema_version": (
            narrative["source"]["semantic_schema_version"]
        ),
    }
    for field, expected in semantic_pairs.items():
        if content_source[field] != expected:
            _error(
                errors,
                "SEMANTIC_LINEAGE_MISMATCH",
                f"$.source.{field}",
                f"expected {expected}",
            )

    content_section_ids = [
        section["id"] for section in content["sections"]
    ]
    narrative_section_ids = [
        section["id"] for section in narrative["sections"]
    ]
    if content_section_ids != narrative_section_ids:
        _error(
            errors,
            "CONTENT_NARRATIVE_SECTION_MISMATCH",
            "$.sections",
            f"expected {narrative_section_ids}",
        )

    selected_visuals = {
        value["source_id"] for value in narrative["visual_story"]
    }
    captioned_visuals = [
        block["visual_source_id"]
        for section in content["sections"]
        for block in section["content_blocks"]
        if block["type"] == "figure_caption"
    ]
    if set(captioned_visuals) != selected_visuals:
        _error(
            errors,
            "CONTENT_VISUAL_CAPTION_MISMATCH",
            "$.sections[*].content_blocks",
            (
                f"expected captions for {sorted(selected_visuals)}, got "
                f"{sorted(set(captioned_visuals))}"
            ),
        )
    for duplicate in _duplicates(captioned_visuals):
        _error(
            errors,
            "DUPLICATE_CONTENT_VISUAL_CAPTION",
            "$.sections[*].content_blocks",
            duplicate,
        )

    if errors:
        details = "\n".join(
            f"- {error['path']}: {error['message']}"
            for error in errors[:20]
        )
        raise Module3Error(f"Invalid Module 3.3 input linkage:\n{details}")
    return content, narrative, {
        "valid": True,
        "document_id": content["document_id"],
        "content_schema_checked": True,
        "narrative_hash_checked": True,
        "poster_narrative_path": str(narrative_path),
        "errors": [],
        "warnings": [],
    }


def _payload_from_artifact(spec: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "layout": spec["layout"],
        "visual_elements": spec["visual_elements"],
        "rendering_hints": spec["rendering_hints"],
    }


def _caption_index(
    content: Mapping[str, Any],
) -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {}
    for section in content["sections"]:
        for block in section["content_blocks"]:
            if block["type"] != "figure_caption":
                continue
            result[block["visual_source_id"]] = {
                "section_id": section["id"],
                "block_id": block["block_id"],
            }
    return result


def validate_spec_payload(
    payload: dict[str, Any],
    *,
    content: dict[str, Any],
    narrative: dict[str, Any],
    schema_path: str | Path = DEFAULT_SPEC_SCHEMA,
    validate_schema: bool = True,
) -> dict[str, Any]:
    """Validate template-level spatial decisions and artifact references."""
    errors = (
        validation_errors(payload, spec_response_schema(schema_path))
        if validate_schema
        else []
    )
    warnings: list[dict[str, Any]] = []
    if errors:
        return {
            "valid": False,
            "errors": errors,
            "warnings": warnings,
        }

    layout = payload["layout"]
    sections = layout["sections"]
    visuals = payload["visual_elements"]
    layout_type = layout["type"]
    content_section_ids = [
        section["id"] for section in content["sections"]
    ]
    allocated_section_ids = [section["id"] for section in sections]

    if layout["reading_order"] != content_section_ids:
        _error(
            errors,
            "READING_ORDER_MISMATCH",
            "$.layout.reading_order",
            f"expected {content_section_ids}",
        )
    if set(allocated_section_ids) != set(content_section_ids):
        _error(
            errors,
            "SECTION_ALLOCATION_MISMATCH",
            "$.layout.sections",
            (
                f"expected {sorted(content_section_ids)}, got "
                f"{sorted(set(allocated_section_ids))}"
            ),
        )
    for duplicate in _duplicates(allocated_section_ids):
        _error(
            errors,
            "DUPLICATE_SECTION_ALLOCATION",
            "$.layout.sections",
            duplicate,
        )

    narrative_sections = {
        section["id"]: section for section in narrative["sections"]
    }
    content_sections = {
        section["id"]: section for section in content["sections"]
    }
    visuals_by_section: dict[str, list[dict[str, Any]]] = {}
    for visual in visuals:
        visuals_by_section.setdefault(visual["section_id"], []).append(visual)
    allowed_positions = LAYOUT_POSITIONS[layout_type]
    used_positions: set[str] = set()
    positions_to_orders: dict[str, list[int]] = {}
    primary_count = 0
    allocation_by_section: dict[str, dict[str, Any]] = {}
    for index, section in enumerate(sections):
        base = f"$.layout.sections[{index}]"
        allocation_by_section[section["id"]] = section
        position = section["position"]
        used_positions.add(position)
        positions_to_orders.setdefault(position, []).append(
            section["order_in_position"]
        )
        if position not in allowed_positions:
            _error(
                errors,
                "POSITION_LAYOUT_MISMATCH",
                f"{base}.position",
                f"{position} is invalid for {layout_type}",
            )
        if section["priority"] == "primary":
            primary_count += 1
        narrative_section = narrative_sections.get(section["id"])
        if narrative_section is None:
            continue
        importance = narrative_section["importance"]
        if importance == "essential":
            if section["priority"] == "supporting":
                _error(
                    errors,
                    "ESSENTIAL_SECTION_PRIORITY",
                    f"{base}.priority",
                    "essential narrative section cannot be supporting",
                )
            if section["space_weight"] < 2:
                _error(
                    errors,
                    "ESSENTIAL_SECTION_SPACE",
                    f"{base}.space_weight",
                    "essential narrative section requires weight 2 or 3",
                )
        elif importance == "high":
            if section["space_weight"] < 2:
                _error(
                    errors,
                    "HIGH_IMPORTANCE_SECTION_SPACE",
                    f"{base}.space_weight",
                    "high-importance section requires weight 2 or 3",
                )
        elif importance == "low" and section["priority"] != "supporting":
            _error(
                errors,
                "LOW_IMPORTANCE_SECTION_PRIORITY",
                f"{base}.priority",
                "low-importance narrative section must be supporting",
            )

        section_visuals = visuals_by_section.get(section["id"], [])
        section_visual_ids = {
            visual["source_id"] for visual in section_visuals
        }
        content_section = content_sections.get(section["id"])
        content_block_ids = (
            {
                block["block_id"]
                for block in content_section["content_blocks"]
            }
            if content_section is not None
            else set()
        )
        expected_order_ids = content_block_ids | section_visual_ids
        actual_order_ids = set(section["content_order"])
        if actual_order_ids != expected_order_ids:
            _error(
                errors,
                "SECTION_CONTENT_ORDER_MISMATCH",
                f"{base}.content_order",
                (
                    f"expected IDs {sorted(expected_order_ids)}, got "
                    f"{sorted(actual_order_ids)}"
                ),
            )

        if section_visuals:
            if section["composition"] == "text_only":
                _error(
                    errors,
                    "TEXT_ONLY_SECTION_HAS_VISUAL",
                    f"{base}.composition",
                    sorted(section_visual_ids).__repr__(),
                )
            if section["target_visual_share"] == "none":
                _error(
                    errors,
                    "VISUAL_SECTION_SHARE_NONE",
                    f"{base}.target_visual_share",
                    sorted(section_visual_ids).__repr__(),
                )
        else:
            if section["target_visual_share"] != "none":
                _error(
                    errors,
                    "TEXT_SECTION_VISUAL_SHARE",
                    f"{base}.target_visual_share",
                    "section without visuals must use none",
                )
            if section["visual_text_relation"] != "stacked":
                _error(
                    errors,
                    "TEXT_SECTION_RELATION",
                    f"{base}.visual_text_relation",
                    "section without visuals must use stacked",
                )

        if (
            section["composition"] in {"comparison_pair", "result_grid"}
            and len(section_visuals) < 2
        ):
            _warning(
                warnings,
                "COMPOSITION_HAS_FEW_VISUALS",
                f"{base}.composition",
                (
                    f"{section['composition']} normally benefits from "
                    "multiple selected visuals"
                ),
                source_ids=section_visual_ids,
            )
        has_annotation = (
            content_section is not None
            and any(
                block["type"] == "figure_annotation"
                for block in content_section["content_blocks"]
            )
        )
        if (
            section["visual_text_relation"] == "overlay_callout"
            and not has_annotation
        ):
            _warning(
                warnings,
                "OVERLAY_CALLOUT_WITHOUT_ANNOTATION",
                f"{base}.visual_text_relation",
                "overlay_callout has no grounded figure_annotation block",
                source_ids=section_visual_ids,
            )
        if (
            section["composition"]
            != narrative_section["preferred_composition"]
        ):
            _warning(
                warnings,
                "PREFERRED_COMPOSITION_OVERRIDDEN",
                f"{base}.composition",
                (
                    f"narrative preferred "
                    f"{narrative_section['preferred_composition']}"
                ),
                source_ids=section_visual_ids,
            )

    if primary_count == 0:
        _error(
            errors,
            "PRIMARY_SECTION_REQUIRED",
            "$.layout.sections",
            "At least one section must have primary priority",
        )
    for position in sorted(
        REQUIRED_LAYOUT_POSITIONS[layout_type] - used_positions
    ):
        _error(
            errors,
            "REQUIRED_POSITION_UNUSED",
            "$.layout.sections",
            position,
        )
    for position, orders in positions_to_orders.items():
        expected = list(range(1, len(orders) + 1))
        if sorted(orders) != expected:
            _error(
                errors,
                "POSITION_ORDER_NOT_CONTIGUOUS",
                "$.layout.sections",
                f"{position}: expected {expected}, got {sorted(orders)}",
            )
        if len(orders) > 3:
            _warning(
                warnings,
                "POSITION_OVERLOADED",
                "$.layout.sections",
                f"{position} contains {len(orders)} sections",
            )

    narrative_visuals = {
        value["source_id"]: value for value in narrative["visual_story"]
    }
    caption_by_visual = _caption_index(content)
    visual_ids = [value["source_id"] for value in visuals]
    if set(visual_ids) != set(narrative_visuals):
        _error(
            errors,
            "VISUAL_ALLOCATION_MISMATCH",
            "$.visual_elements",
            (
                f"expected {sorted(narrative_visuals)}, got "
                f"{sorted(set(visual_ids))}"
            ),
        )
    for duplicate in _duplicates(visual_ids):
        _error(
            errors,
            "DUPLICATE_VISUAL_ALLOCATION",
            "$.visual_elements",
            duplicate,
        )

    hero_count = 0
    visual_orders: dict[str, list[int]] = {}
    for index, visual in enumerate(visuals):
        base = f"$.visual_elements[{index}]"
        source_id = visual["source_id"]
        narrative_visual = narrative_visuals.get(source_id)
        allocation = allocation_by_section.get(visual["section_id"])
        caption = caption_by_visual.get(source_id)
        visual_orders.setdefault(visual["section_id"], []).append(
            visual["order_in_section"]
        )
        if allocation is None:
            _error(
                errors,
                "UNKNOWN_VISUAL_SECTION",
                f"{base}.section_id",
                visual["section_id"],
            )
        if caption is None:
            _error(
                errors,
                "MISSING_CONTENT_CAPTION",
                f"{base}.caption_block_id",
                source_id,
            )
        else:
            if visual["caption_block_id"] != caption["block_id"]:
                _error(
                    errors,
                    "CAPTION_BLOCK_MISMATCH",
                    f"{base}.caption_block_id",
                    f"expected {caption['block_id']}",
                )
            if visual["section_id"] != caption["section_id"]:
                _error(
                    errors,
                    "VISUAL_SECTION_MISMATCH",
                    f"{base}.section_id",
                    f"expected {caption['section_id']}",
                )
        if narrative_visual is None:
            continue
        allowed_roles = NARRATIVE_VISUAL_DISPLAY_ROLES[
            narrative_visual["role"]
        ]
        if visual["display_role"] not in allowed_roles:
            _error(
                errors,
                "DISPLAY_ROLE_MISMATCH",
                f"{base}.display_role",
                (
                    f"{visual['display_role']} is incompatible with "
                    f"{narrative_visual['role']}"
                ),
            )
        importance = narrative_visual["importance"]
        size_level = visual["size_level"]
        if importance == "essential" and size_level == "small":
            _error(
                errors,
                "ESSENTIAL_VISUAL_TOO_SMALL",
                f"{base}.size_level",
                source_id,
            )
        if importance == "low" and size_level in {"large", "hero"}:
            _error(
                errors,
                "LOW_IMPORTANCE_VISUAL_TOO_LARGE",
                f"{base}.size_level",
                source_id,
            )
        if size_level == "hero":
            hero_count += 1
            if visual["display_role"] not in HERO_DISPLAY_ROLES:
                _error(
                    errors,
                    "HERO_ROLE_MISMATCH",
                    f"{base}.display_role",
                    visual["display_role"],
                )
        if (
            layout_type == "central_method"
            and visual["display_role"] == "focal_method"
            and allocation is not None
            and allocation["position"] != "center_focus"
        ):
            _error(
                errors,
                "FOCAL_METHOD_POSITION",
                f"{base}.section_id",
                "focal method must use center_focus",
            )

    if hero_count > 1:
        _error(
            errors,
            "MULTIPLE_HERO_VISUALS",
            "$.visual_elements",
            str(hero_count),
        )
    for section_id, orders in visual_orders.items():
        expected = list(range(1, len(orders) + 1))
        if sorted(orders) != expected:
            _error(
                errors,
                "VISUAL_ORDER_NOT_CONTIGUOUS",
                "$.visual_elements",
                f"{section_id}: expected {expected}, got {sorted(orders)}",
            )
    if not visuals:
        _warning(
            warnings,
            "NO_VISUAL_ELEMENTS",
            "$.visual_elements",
            "The poster narrative contains no selected Figure/Table",
        )

    return {
        "valid": not errors,
        "counts": {
            "sections": len(content_section_ids),
            "allocated_sections": len(set(allocated_section_ids)),
            "visuals": len(narrative_visuals),
            "allocated_visuals": len(set(visual_ids)),
        },
        "errors": errors,
        "warnings": warnings,
    }


def spec_coverage(
    payload: Mapping[str, Any],
    *,
    content: Mapping[str, Any],
    narrative: Mapping[str, Any],
) -> dict[str, Any]:
    sections = payload["layout"]["sections"]
    visuals = payload["visual_elements"]
    expected_sections = {
        section["id"] for section in content["sections"]
    }
    expected_visuals = {
        visual["source_id"] for visual in narrative["visual_story"]
    }
    allocated_sections = {
        section["id"] for section in sections
    }
    allocated_visuals = {
        visual["source_id"] for visual in visuals
    }
    visuals_per_section = Counter(
        visual["section_id"] for visual in visuals
    )
    content_sections = {
        section["id"]: section for section in content["sections"]
    }

    def content_order_complete(section: Mapping[str, Any]) -> bool:
        section_id = section["id"]
        expected = {
            block["block_id"]
            for block in content_sections[section_id]["content_blocks"]
        } | {
            visual["source_id"]
            for visual in visuals
            if visual["section_id"] == section_id
        }
        return set(section["content_order"]) == expected

    return {
        "section_count": len(expected_sections),
        "allocated_section_count": len(allocated_sections),
        "visual_count": len(expected_visuals),
        "allocated_visual_count": len(allocated_visuals),
        "positions_used": sorted(
            {section["position"] for section in sections}
        ),
        "hero_visual_count": sum(
            visual["size_level"] == "hero" for visual in visuals
        ),
        "multi_visual_section_count": sum(
            count > 1 for count in visuals_per_section.values()
        ),
        "content_order_complete_ratio": _ratio(
            content_order_complete(section) for section in sections
        ),
        "allocated_section_ratio": _ratio(
            section_id in allocated_sections
            for section_id in expected_sections
        ),
        "allocated_visual_ratio": _ratio(
            visual_id in allocated_visuals
            for visual_id in expected_visuals
        ),
    }


def validate_poster_spec(
    spec: dict[str, Any],
    *,
    content: dict[str, Any],
    narrative: dict[str, Any],
    content_path: str | Path | None,
    narrative_path: str | Path | None,
    schema: dict[str, Any],
) -> dict[str, Any]:
    """Validate the final poster specification and both input hashes."""
    errors = validation_errors(spec, schema)
    warnings: list[dict[str, Any]] = []
    if errors:
        return {
            "valid": False,
            "schema_version": spec.get("schema_version"),
            "document_id": spec.get("document_id"),
            "input_hashes_checked": False,
            "errors": errors,
            "warnings": warnings,
        }

    for label, value in (
        ("content", content),
        ("narrative", narrative),
    ):
        if spec["document_id"] != value["document_id"]:
            _error(
                errors,
                "DOCUMENT_ID_MISMATCH",
                "$.document_id",
                f"{label}: expected {value['document_id']}",
            )

    source = spec["source"]
    version_pairs = {
        "poster_content_schema_version": content["schema_version"],
        "poster_narrative_schema_version": narrative["schema_version"],
    }
    for field, expected in version_pairs.items():
        if source[field] != expected:
            _error(
                errors,
                "INPUT_SCHEMA_VERSION_MISMATCH",
                f"$.source.{field}",
                f"expected {expected}",
            )

    checked_input_count = 0
    for path, path_field, hash_field, label in (
        (
            content_path,
            "poster_content_path",
            "poster_content_sha256",
            "CONTENT",
        ),
        (
            narrative_path,
            "poster_narrative_path",
            "poster_narrative_sha256",
            "NARRATIVE",
        ),
    ):
        if path is None:
            continue
        checked_input_count += 1
        resolved = Path(path).expanduser().resolve()
        expected_hash = file_sha256(resolved)
        if source[hash_field] != expected_hash:
            _error(
                errors,
                f"{label}_HASH_MISMATCH",
                f"$.source.{hash_field}",
                f"expected {expected_hash}",
            )
        if source[path_field] != resolved.name:
            _error(
                errors,
                f"{label}_PATH_MISMATCH",
                f"$.source.{path_field}",
                f"expected {resolved.name}",
            )

    payload = _payload_from_artifact(spec)
    payload_report = validate_spec_payload(
        payload,
        content=content,
        narrative=narrative,
        validate_schema=False,
    )
    errors.extend(payload_report["errors"])
    warnings.extend(payload_report["warnings"])

    expected_coverage = spec_coverage(
        payload,
        content=content,
        narrative=narrative,
    )
    if spec["quality"]["coverage"] != expected_coverage:
        _error(
            errors,
            "COVERAGE_MISMATCH",
            "$.quality.coverage",
            f"expected {expected_coverage}",
        )

    artifact_warning_codes = {
        value["code"] for value in spec["quality"]["warnings"]
    }
    for warning in payload_report["warnings"]:
        if warning["code"] not in artifact_warning_codes:
            _error(
                errors,
                "MISSING_QUALITY_WARNING",
                "$.quality.warnings",
                warning["code"],
            )

    expected_status = (
        "degraded" if spec["quality"]["warnings"] else "complete"
    )
    if spec["quality"]["status"] != expected_status:
        _error(
            errors,
            "QUALITY_STATUS_MISMATCH",
            "$.quality.status",
            f"expected {expected_status}",
        )

    return {
        "valid": not errors,
        "schema_version": spec["schema_version"],
        "document_id": spec["document_id"],
        "counts": payload_report.get("counts", {}),
        "input_hashes_checked": checked_input_count == 2,
        "errors": errors,
        "warnings": warnings,
    }


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Validate poster_spec.json, input hashes, layout positions, "
            "section allocation, visual sizing, and caption linkage."
        )
    )
    parser.add_argument("poster_spec", type=Path)
    parser.add_argument("--content", type=Path)
    parser.add_argument("--narrative", type=Path)
    parser.add_argument(
        "--schema",
        type=Path,
        default=DEFAULT_SPEC_SCHEMA,
    )
    parser.add_argument(
        "--content-schema",
        type=Path,
        default=DEFAULT_CONTENT_SCHEMA,
    )
    parser.add_argument(
        "--narrative-schema",
        type=Path,
        default=DEFAULT_NARRATIVE_SCHEMA,
    )
    parser.add_argument("-o", "--output", type=Path)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_argument_parser().parse_args(argv)
    spec_path = args.poster_spec.expanduser().resolve()
    report_path = (
        args.output.expanduser().resolve()
        if args.output
        else spec_path.parent / "poster_spec_validation_report.json"
    )
    try:
        spec = load_json_object(spec_path)
        schema = spec_schema(args.schema)
        structural_errors = validation_errors(spec, schema)
        if structural_errors:
            report = {
                "valid": False,
                "schema_version": spec.get("schema_version"),
                "document_id": spec.get("document_id"),
                "input_hashes_checked": False,
                "errors": structural_errors,
                "warnings": [],
            }
            write_json_atomic(report_path, report)
            print(str(report_path))
            return 1
        content_path = (
            args.content.expanduser().resolve()
            if args.content
            else safe_local_path(
                spec["source"]["poster_content_path"],
                base_dir=spec_path.parent,
            )
        )
        narrative_path = (
            args.narrative.expanduser().resolve()
            if args.narrative
            else safe_local_path(
                spec["source"]["poster_narrative_path"],
                base_dir=spec_path.parent,
            )
        )
        if content_path is None or narrative_path is None:
            raise Module3Error("Unsafe upstream artifact path")
        content, narrative, _ = load_layout_inputs(
            content_path,
            narrative_path,
            content_schema_path=args.content_schema,
            narrative_schema_path=args.narrative_schema,
        )
        report = validate_poster_spec(
            spec,
            content=content,
            narrative=narrative,
            content_path=content_path,
            narrative_path=narrative_path,
            schema=schema,
        )
        write_json_atomic(report_path, report)
    except (KeyError, Module3Error, OSError, ValueError) as exc:
        print(f"paper2poster spec validation: {exc}", file=sys.stderr)
        return 2
    print(str(report_path))
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
