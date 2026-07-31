#!/usr/bin/env python3
"""Regenerate the four checked-in A0 Flow-rich template pairs."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

from module3.common import write_json_atomic, write_text_atomic


ROOT = Path(__file__).resolve().parent / "templates"
ALL_ROLES = [
    "paper_overview",
    "core_contribution",
    "why_it_works",
    "design_rationale",
    "evidence_interpretation",
    "practical_implication",
    "limitation",
    "takeaway",
]


def slot(
    slot_id: str,
    column: str,
    roles: list[str],
    *,
    base: float,
    minimum: float,
    maximum: float,
    policy: str = "optional",
    priority: str = "secondary",
    visuals: int = 0,
    content: list[str] | None = None,
    preferred: list[str] | None = None,
    words: tuple[int, int, int] = (15, 55, 150),
    lines: int = 24,
) -> dict[str, Any]:
    return {
        "id": slot_id,
        "column_id": column,
        "allowed_content_roles": roles,
        "preferred_content_roles": preferred or roles[:1],
        "requirement_policy": policy,
        "priority": priority,
        "max_visuals": visuals,
        "allowed_content": content or (["text"] if not visuals else ["text", "figure", "figure_text", "result_highlight"]),
        "base": base,
        "height": {
            "min_height": minimum,
            "max_height": maximum,
            "grow_weight": 0,
            "shrink_weight": 1,
        },
        "text_budget": {
            "min_words": words[0],
            "target_words": words[1],
            "max_words": words[2],
            "max_lines": lines,
            "max_bullets": 12,
            "required": policy == "required",
        },
        "figure": {
            "min_readable_height": 40,
            "max_height": min(300, maximum - 30),
            "allow_supporting_shrink": priority in {"supporting", "secondary"},
        },
        "padding": 8,
        "internal_gap": 5,
        "collapse_when_empty": policy != "required",
        "empty_height": 0,
    }


TEMPLATES: dict[str, dict[str, Any]] = {
    "central_hero_v2": {
        "family": "central-hero",
        "widths": [300, 520, 309],
        "slots": [
            slot("overview-slot", "column-left", ["paper_overview"], base=230, minimum=95, maximum=280, policy="required", priority="primary", words=(45, 65, 100), lines=14),
            slot("limitation-slot", "column-left", ["practical_implication", "limitation", "takeaway"], base=125, minimum=65, maximum=470, visuals=1, preferred=["limitation", "takeaway"], words=(15, 65, 135), lines=24),
            slot("method-hero-slot", "column-center", ["core_contribution", "why_it_works", "design_rationale"], base=345, minimum=170, maximum=650, policy="required", priority="hero", visuals=1, preferred=["core_contribution"], words=(35, 95, 210), lines=30),
            slot("analysis-slot", "column-center", ["why_it_works", "design_rationale"], base=165, minimum=70, maximum=235, policy="if_grounded", words=(0, 45, 100), lines=14),
            slot("evidence-interpretation-slot", "column-right", ["evidence_interpretation"], base=280, minimum=120, maximum=410, policy="if_grounded", priority="primary", visuals=2, preferred=["evidence_interpretation"], words=(25, 75, 170), lines=25),
            slot("implication-slot", "column-right", ["practical_implication"], base=120, minimum=60, maximum=175, policy="if_grounded", words=(0, 32, 55), lines=8),
            slot("takeaway-slot", "column-right", ["practical_implication", "limitation", "takeaway"], base=130, minimum=65, maximum=230, policy="if_grounded", priority="supporting", visuals=1, preferred=["takeaway"], words=(15, 65, 135), lines=18),
        ],
    },
    "method_heavy_v2": {
        "family": "method-heavy",
        "widths": [330, 490, 309],
        "slots": [
            slot("overview-slot", "column-left", ["paper_overview"], base=225, minimum=95, maximum=275, policy="required", priority="primary", words=(45, 65, 100), lines=14),
            slot("problem-slot", "column-left", ["why_it_works", "design_rationale"], base=190, minimum=80, maximum=280, policy="optional", visuals=1, words=(0, 45, 105), lines=16),
            slot("limitation-slot", "column-left", ["practical_implication", "limitation", "takeaway"], base=105, minimum=55, maximum=500, visuals=1, preferred=["limitation", "takeaway"], words=(15, 60, 130), lines=24),
            slot("method-hero-slot", "column-center", ["core_contribution", "why_it_works", "design_rationale"], base=360, minimum=180, maximum=690, policy="required", priority="hero", visuals=1, preferred=["core_contribution", "design_rationale"], words=(35, 105, 220), lines=32),
            slot("analysis-slot", "column-center", ["why_it_works", "design_rationale"], base=165, minimum=70, maximum=230, policy="if_grounded", visuals=1, words=(0, 45, 105), lines=16),
            slot("evidence-interpretation-slot", "column-right", ["evidence_interpretation"], base=315, minimum=130, maximum=690, policy="if_grounded", priority="primary", visuals=2, words=(25, 80, 180), lines=27),
            slot("implication-slot", "column-right", ["practical_implication"], base=105, minimum=55, maximum=160, policy="if_grounded", words=(0, 32, 55), lines=8),
            slot("takeaway-slot", "column-right", ["practical_implication", "limitation", "takeaway"], base=110, minimum=55, maximum=205, policy="if_grounded", visuals=1, words=(15, 60, 130), lines=18),
        ],
    },
    "result_heavy_v2": {
        "family": "result-heavy",
        "widths": [335, 475, 319],
        "slots": [
            slot("overview-slot", "column-left", ["paper_overview"], base=225, minimum=95, maximum=275, policy="required", priority="primary", words=(45, 65, 100), lines=14),
            slot("method-slot", "column-left", ["core_contribution", "design_rationale", "why_it_works"], base=215, minimum=90, maximum=600, policy="optional", visuals=1, words=(0, 65, 150), lines=30),
            slot("result-hero-slot", "column-center", ["evidence_interpretation"], base=350, minimum=180, maximum=690, policy="required", priority="hero", visuals=2, words=(25, 80, 180), lines=27),
            slot("evidence-interpretation-slot", "column-center", ["evidence_interpretation"], base=175, minimum=75, maximum=245, policy="if_grounded", visuals=1, words=(0, 45, 105), lines=16),
            slot("comparison-slot", "column-right", ["evidence_interpretation"], base=210, minimum=90, maximum=310, policy="optional", priority="primary", visuals=2, words=(0, 55, 130), lines=20),
            slot("limitation-slot", "column-right", ["limitation"], base=95, minimum=50, maximum=145, words=(0, 28, 55), lines=8),
            slot("implication-slot", "column-right", ["practical_implication"], base=95, minimum=50, maximum=145, policy="if_grounded", words=(0, 32, 55), lines=8),
            slot("takeaway-slot", "column-right", ["practical_implication", "limitation", "takeaway"], base=110, minimum=55, maximum=420, policy="if_grounded", words=(15, 60, 130), lines=24),
        ],
    },
    "story_flow_v2": {
        "family": "story-flow",
        "widths": [363, 363, 363],
        "slots": [
            slot("overview-slot", "column-left", ["paper_overview"], base=230, minimum=95, maximum=280, policy="required", priority="primary", words=(45, 65, 100), lines=14),
            slot("opening-slot", "column-left", ["core_contribution", "design_rationale"], base=205, minimum=85, maximum=300, policy="optional", visuals=1, words=(0, 55, 130), lines=20),
            slot("method-slot", "column-center", ["core_contribution", "why_it_works", "design_rationale"], base=310, minimum=150, maximum=450, policy="required", priority="hero", visuals=1, words=(35, 95, 210), lines=30),
            slot("analysis-slot", "column-center", ["why_it_works", "design_rationale"], base=185, minimum=75, maximum=260, policy="if_grounded", visuals=1, words=(0, 45, 105), lines=16),
            slot("results-slot", "column-right", ["evidence_interpretation"], base=270, minimum=115, maximum=400, policy="if_grounded", priority="primary", visuals=2, words=(25, 75, 170), lines=25),
            slot("evidence-interpretation-slot", "column-right", ["evidence_interpretation"], base=125, minimum=60, maximum=185, policy="if_grounded", visuals=1, words=(0, 40, 90), lines=14),
            slot("implication-slot", "column-right", ["practical_implication"], base=90, minimum=50, maximum=140, policy="optional", words=(0, 32, 55), lines=8),
            slot("takeaway-slot", "column-right", ["practical_implication", "limitation", "takeaway"], base=105, minimum=55, maximum=190, policy="if_grounded", words=(15, 60, 130), lines=18),
        ],
    },
}


def _columns(widths: list[float]) -> list[dict[str, Any]]:
    values = []
    x = 20.0
    for name, width in zip(("column-left", "column-center", "column-right"), widths):
        values.append({"id": name, "x": x, "width": float(width)})
        x += float(width) + 10.0
    return values


def build_pair(template_id: str, definition: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    columns = _columns(definition["widths"])
    column_by_id = {item["id"]: item for item in columns}
    slots = deepcopy(definition["slots"])
    groups = []
    svg_slots = []
    for column in columns:
        values = [item for item in slots if item["column_id"] == column["id"]]
        group_id = column["id"].replace("column-", "") + "-flow"
        y = 150.0
        for order, item in enumerate(values, start=1):
            item["placement"] = "flow"
            item["flow_group_id"] = group_id
            item["order"] = order
            item["span"] = 1
            svg_slots.append((item, column["x"], y, column["width"], item.pop("base")))
            y += svg_slots[-1][4] + 8.0
        groups.append(
            {
                "id": group_id,
                "column_id": column["id"],
                "slot_ids": [item["id"] for item in values],
                "gap": 8,
                "min_gap": 4,
                "max_gap": 8,
            }
        )
    header = {
        "id": "header-slot", "placement": "anchored", "column_id": None,
        "flow_group_id": None, "order": None, "span": 3, "priority": "hero",
        "allowed_content": ["text"], "allowed_content_roles": ALL_ROLES,
        "preferred_content_roles": ["paper_overview"],
        "requirement_policy": "optional", "collapse_when_empty": False,
        "empty_height": 0, "max_visuals": 0,
        "text_budget": {"min_words": 0, "target_words": 24, "max_words": 36, "max_lines": 3, "max_bullets": 0, "required": False},
        "height": {"min_height": 132, "max_height": 132, "grow_weight": 0, "shrink_weight": 0},
        "figure": {"min_readable_height": 24, "max_height": 60, "allow_supporting_shrink": False},
        "padding": 12, "internal_gap": 6,
    }
    manifest = {
        "artifact_type": "paper2poster.experimental.svg_flow.template_manifest",
        "schema_version": "1.5.0",
        "protocol_version": "1.0.0",
        "template_id": template_id,
        "template_version": "2.0.0",
        "canvas": {"unit": "mm"},
        "surface_policy": {"content_slot_fill": "#ffffff", "require_opaque_content_surface": True},
        "content_policy": {"require_exact_module3_text": False, "allow_compression": True, "fit_assigned_slots_to_content": True, "max_internal_blank_height": 16, "max_internal_blank_ratio": 0.18},
        "typography": {"font_family": "Arial Unicode MS", "section_title_size_pt": 48, "section_title_font_weight": 800, "section_title_alignment": "center", "body_size_pt": 36, "caption_size_pt": 28, "header_title_size_pt": 96, "header_title_font_weight": 800, "header_author_min_size_pt": 52, "header_author_max_size_pt": 72, "header_affiliation_size_pt": 30, "header_max_title_lines": 2, "header_vertical_fill_min_ratio": 0.6},
        "flow_groups": groups,
        "slots": [header, *slots],
    }
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1189mm" height="841mm" viewBox="0 0 1189 841" role="img" aria-label="{definition["family"]} Flow-rich A0 template" data-p2p-template-id="{template_id}" data-p2p-template-version="2.0.0" data-p2p-protocol-version="1.0.0">',
        '  <rect x="0" y="0" width="1189" height="841" fill="#eef3f9"/>',
        '  <rect x="0" y="0" width="1189" height="132" fill="#244f88"/>',
        '  <g id="header-slot-marker" data-p2p-slot="true" data-p2p-slot-id="header-slot" data-p2p-placement="anchored"><rect data-p2p-slot-box="true" x="0" y="0" width="1189" height="132" fill="#244f88"/></g>',
    ]
    for column in columns:
        group_id = column["id"].replace("column-", "") + "-flow"
        lines.append(f'  <rect data-p2p-column-id="{column["id"]}" data-p2p-column-box="true" x="{column["x"]}" y="145" width="{column["width"]}" height="696" fill="#ffffff" stroke="#244f88" stroke-width="1.5"/>')
        lines.append(f'  <rect data-p2p-flow-group-id="{group_id}" data-p2p-flow-group-box="true" x="{column["x"]}" y="150" width="{column["width"]}" height="690" fill="none" stroke="none"/>')
    for item, x, y, width, height in svg_slots:
        lines.append(f'  <g id="{item["id"]}-marker" data-p2p-slot="true" data-p2p-slot-id="{item["id"]}" data-p2p-placement="flow"><rect data-p2p-slot-box="true" x="{x}" y="{y}" width="{width}" height="{height}" fill="#ffffff" stroke="#244f88" stroke-width="1.2" rx="3"/></g>')
    lines.append('</svg>')
    return "\n".join(lines) + "\n", manifest


def main() -> int:
    catalog = {
        "artifact_type": "paper2poster.experimental.svg_flow.template_catalog",
        "schema_version": "1.1.0",
        "templates": [],
    }
    for template_id, definition in TEMPLATES.items():
        svg, manifest = build_pair(template_id, definition)
        target = ROOT / template_id
        write_text_atomic(target / "template.svg", svg)
        write_json_atomic(target / "template_manifest.json", manifest)
        catalog["templates"].append(
            {
                "template_id": template_id,
                "template_version": "2.0.0",
                "family": definition["family"],
                "directory": template_id,
            }
        )
    write_json_atomic(ROOT / "template_catalog.rich.json", catalog)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
