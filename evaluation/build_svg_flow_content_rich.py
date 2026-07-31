#!/usr/bin/env python3
"""Build the three offline Content-rich SVG Flow evaluation bundles.

This is evaluation orchestration only.  It does not call an Agent, Module 5,
the network, or any external API, and it never writes into a sparse baseline.
"""

from __future__ import annotations

import argparse
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
from typing import Any, Mapping
import xml.etree.ElementTree as ET

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from module3.common import file_sha256, load_json_object, write_json_atomic
from module3.flow_rich.validation import (
    validate_content_artifact,
    validate_narrative_artifact,
)
from module4.experimental.svg_flow_backend.flow_render_validator import (
    build_flow_render_report,
)
from module4.experimental.svg_flow_backend.flow_renderer import (
    build_flow_render_outputs,
)
from module4.experimental.svg_flow_backend.flow_typography import (
    build_flow_text_layout,
)
from module4.experimental.svg_flow_backend.rich_pipeline import (
    _assignment_report,
    _fitted_report,
    _load_assignment,
    _load_rich_inputs,
    _load_selection,
    _require_assignment_inputs,
    _require_selection_inputs,
    _selection_report,
)
from module4.experimental.svg_flow_backend.scaffold_renderer import (
    render_scaffold,
)
from module4.experimental.svg_flow_backend.template_parser import parse_template
from module4.experimental.svg_flow_backend.validators import (
    validate_flow_layout,
    validate_parsed_template,
    validate_scaffold,
)
from module4.svg_preview_renderer import render_svg_preview


RICH_SOURCE = ROOT / "evaluation" / "flow-rich-profile"
MODULE3_SOURCE = ROOT / "evaluation" / "full-pipeline"
SPARSE_SOURCE = ROOT / "evaluation" / "svg-flow-multitemplate"
DEFAULT_OUTPUT = ROOT / "evaluation" / "svg-flow-content-rich"
PAPERS = ("react", "resnet", "llama")
WORD_RE = re.compile(r"[A-Za-z0-9]+(?:[-'][A-Za-z0-9]+)*")
CAPTION_TYPES = {"figure_caption"}
ANNOTATION_TYPES = {"figure_annotation"}
SIMILARITY_THRESHOLD = 0.72
SVG_NS = "http://www.w3.org/2000/svg"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _copy(source: Path, destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)
    return destination


def _tree_hashes(directory: Path) -> dict[str, str]:
    return {
        str(path.relative_to(directory)): file_sha256(path)
        for path in sorted(directory.rglob("*"))
        if path.is_file()
    }


def _word_count(text: str) -> int:
    return len(WORD_RE.findall(text))


def _normalized_text(text: str) -> str:
    return " ".join(WORD_RE.findall(text.lower()))


def _tokens(text: str) -> set[str]:
    return set(WORD_RE.findall(text.lower()))


def _similarity(left: str, right: str) -> float:
    a, b = _tokens(left), _tokens(right)
    return len(a & b) / len(a | b) if a or b else 1.0


def _content_metrics(
    fitted: Mapping[str, Any],
    *,
    narrative: Mapping[str, Any] | None = None,
    coverage: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    blocks = [
        (section, block)
        for section in fitted["sections"]
        for block in section["content_blocks"]
    ]
    body = [
        (section, block)
        for section, block in blocks
        if block["type"] not in CAPTION_TYPES | ANNOTATION_TYPES
    ]
    captions = [block for _, block in blocks if block["type"] in CAPTION_TYPES]
    annotations = [
        block for _, block in blocks if block["type"] in ANNOTATION_TYPES
    ]
    per_section: dict[str, Any] = {}
    for section in fitted["sections"]:
        section_body = [
            block
            for block in section["content_blocks"]
            if block["type"] not in CAPTION_TYPES | ANNOTATION_TYPES
        ]
        section_captions = [
            block
            for block in section["content_blocks"]
            if block["type"] in CAPTION_TYPES
        ]
        per_section[section["id"]] = {
            "title": section["title"],
            "body_block_count": len(section_body),
            "caption_count": len(section_captions),
            "body_word_count": sum(_word_count(block["text"]) for block in section_body),
            "caption_word_count": sum(
                _word_count(block["text"]) for block in section_captions
            ),
        }
    roles = sorted(
        {
            block["content_role"]
            for _, block in blocks
            if block.get("content_role")
        }
    )
    grounded = [
        block
        for _, block in blocks
        if any(
            block.get(field)
            for field in ("source_ids", "claim_ids", "evidence_ids", "contribution_ids")
        )
    ]
    required_intents: list[Mapping[str, Any]] = []
    if narrative is not None:
        required_intents = [
            intent
            for section in narrative["sections"]
            for intent in section["content_intents"]
            if intent["required"]
        ]
    expected_claims = {item for intent in required_intents for item in intent["claim_ids"]}
    expected_evidence = {
        item for intent in required_intents for item in intent["evidence_ids"]
    }
    primary = [block for _, block in blocks if block.get("coverage_mode") == "primary"]
    covered_claims = {item for block in primary for item in block.get("claim_ids", [])}
    covered_evidence = {
        item for block in primary for item in block.get("evidence_ids", [])
    }
    overview_blocks = [
        block for _, block in blocks if block.get("content_role") == "paper_overview"
    ]
    overview_facets: dict[str, str] = {}
    if overview_blocks:
        sentences = [
            value.strip()
            for value in re.split(r"(?<=[.!?])\s+", overview_blocks[0]["text"])
            if value.strip()
        ]
        if sentences:
            overview_facets["problem"] = sentences[0]
        if len(sentences) > 1:
            overview_facets["approach"] = sentences[1]
        if len(sentences) > 2:
            overview_facets["finding_or_impact"] = " ".join(sentences[2:])
    return {
        "section_count": len(fitted["sections"]),
        "body_block_count": len(body),
        "caption_count": len(captions),
        "annotation_count": len(annotations),
        "body_word_count": sum(_word_count(block["text"]) for _, block in body),
        "caption_word_count": sum(_word_count(block["text"]) for block in captions),
        "annotation_word_count": sum(
            _word_count(block["text"]) for block in annotations
        ),
        "per_section": per_section,
        "content_roles": roles,
        "content_role_count": len(roles),
        "content_role_metadata_available": bool(roles),
        "overview_present": "paper_overview" in roles,
        "overview_facets": overview_facets,
        "core_contribution_present": "core_contribution" in roles,
        "why_it_works_or_rationale_present": bool(
            {"why_it_works", "design_rationale"} & set(roles)
        ),
        "evidence_interpretation_present": "evidence_interpretation" in roles,
        "implication_or_limitation_present": bool(
            {"practical_implication", "limitation"} & set(roles)
        ),
        "primary_claim_coverage": (
            round(len(covered_claims & expected_claims) / len(expected_claims), 6)
            if expected_claims
            else None
        ),
        "evidence_coverage": (
            round(
                len(covered_evidence & expected_evidence) / len(expected_evidence),
                6,
            )
            if expected_evidence
            else None
        ),
        "grounded_block_ratio": round(len(grounded) / len(blocks), 6) if blocks else 1.0,
        "omitted_roles": list((coverage or {}).get("omitted_content_roles", [])),
    }


def _deduplication_report(
    fitted: Mapping[str, Any],
    content_validation: Mapping[str, Any],
) -> dict[str, Any]:
    blocks = [
        block
        for section in fitted["sections"]
        for block in section["content_blocks"]
    ]
    exact: list[dict[str, Any]] = []
    seen: dict[str, str] = {}
    for block in blocks:
        normalized = _normalized_text(block["text"])
        if normalized in seen:
            exact.append(
                {
                    "block_id": block["block_id"],
                    "duplicates": seen[normalized],
                }
            )
        else:
            seen[normalized] = block["block_id"]
    primary_owners: dict[str, list[str]] = {}
    for block in blocks:
        if block.get("coverage_mode") != "primary":
            continue
        for intent_id in block.get("intent_ids", []):
            primary_owners.setdefault(intent_id, []).append(block["block_id"])
    duplicate_primary = {
        intent_id: owners
        for intent_id, owners in primary_owners.items()
        if len(owners) != 1
    }
    comparable = [
        block
        for block in blocks
        if block["type"] not in CAPTION_TYPES | ANNOTATION_TYPES
    ]
    similarity: list[dict[str, Any]] = []
    for index, left in enumerate(comparable):
        for right in comparable[index + 1 :]:
            score = _similarity(left["text"], right["text"])
            if score >= SIMILARITY_THRESHOLD:
                similarity.append(
                    {
                        "left_block_id": left["block_id"],
                        "right_block_id": right["block_id"],
                        "jaccard_similarity": round(score, 6),
                    }
                )
    validator_similarity = [
        item
        for item in content_validation.get("warnings", [])
        if item.get("code") == "HIGH_TEXT_SIMILARITY"
    ]
    return {
        "artifact_type": "paper2poster.evaluation.deduplication_report",
        "schema_version": "1.0.0",
        "document_id": fitted["document_id"],
        "valid": not exact and not duplicate_primary,
        "primary_intent_metadata_available": any(
            "intent_ids" in block for block in blocks
        ),
        "duplicate_primary_intent": duplicate_primary,
        "exact_duplicate_text": exact,
        "high_similarity_threshold": SIMILARITY_THRESHOLD,
        "high_similarity_warnings": similarity,
        "content_validator_high_similarity_warnings": validator_similarity,
    }


def _active_flow_layout(
    upstream: Mapping[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Remove collapsed, unassigned Slots from the active order list only."""
    value = copy.deepcopy(upstream)
    by_id = {slot["slot_id"]: slot for slot in value["slots"]}
    removed: dict[str, list[str]] = {}
    before_geometry = {
        slot_id: dict(slot["bbox"]) for slot_id, slot in by_id.items()
    }
    for group in value["flow_groups"]:
        original = list(group["slot_ids"])
        active = [
            slot_id
            for slot_id in original
            if not (
                float(by_id[slot_id]["bbox"]["height"]) <= 1e-6
                and not by_id[slot_id].get("measurement", {}).get("assigned")
            )
        ]
        group["slot_ids"] = active
        removed[group["flow_group_id"]] = [
            slot_id for slot_id in original if slot_id not in active
        ]
    after_geometry = {
        slot["slot_id"]: dict(slot["bbox"]) for slot in value["slots"]
    }
    record = {
        "artifact_type": "paper2poster.evaluation.flow_order_canonicalization",
        "schema_version": "1.0.0",
        "rule": "omit collapsed unassigned Slots from active flow order",
        "geometry_changed": before_geometry != after_geometry,
        "removed_slot_ids_by_flow_group": removed,
        "reason": (
            "Layout validation already treats collapsed unassigned Slots as "
            "non-participating; this output-only canonicalization gives the "
            "full render validator the same active order without changing bbox."
        ),
    }
    return value, record


def _add_runtime_title_bars(
    svg_path: Path,
    *,
    assigned_slot_ids: set[str],
    hero_slot_id: str,
) -> None:
    """Add the title surface that the v2 SVGs omitted, without touching core."""
    ET.register_namespace("", SVG_NS)
    tree = ET.parse(svg_path)
    root = tree.getroot()
    found: set[str] = set()
    for group in root.iter():
        slot_id = group.get("data-p2p-slot-id")
        if slot_id not in assigned_slot_ids:
            continue
        if any(
            child.get("data-p2p-slot-decoration") == "top-bar"
            for child in list(group)
        ):
            found.add(slot_id)
            continue
        slot_box = next(
            (
                child
                for child in group.iter()
                if child.get("data-p2p-slot-box") == "true"
            ),
            None,
        )
        if slot_box is None:
            raise RuntimeError(f"Slot {slot_id!r} has no SVG box")
        ET.SubElement(
            group,
            f"{{{SVG_NS}}}rect",
            {
                "data-p2p-slot-decoration": "top-bar",
                "x": slot_box.get("x", "0"),
                "y": slot_box.get("y", "0"),
                "width": slot_box.get("width", "0"),
                "height": "27" if slot_id == hero_slot_id else "24",
                "fill": "#244f88",
                "rx": "3",
            },
        )
        found.add(slot_id)
    missing = assigned_slot_ids - found
    if missing:
        raise RuntimeError(f"assigned Slots missing from runtime SVG: {sorted(missing)}")
    ET.indent(tree, space="  ")
    tree.write(svg_path, encoding="utf-8", xml_declaration=True)


def _resize_runtime_title_bars(
    svg_path: Path,
    *,
    title_height_by_slot: Mapping[str, float],
    hero_slot_id: str,
) -> list[dict[str, Any]]:
    """Extend only bars whose validated Section title wraps to two lines."""
    ET.register_namespace("", SVG_NS)
    tree = ET.parse(svg_path)
    root = tree.getroot()
    changes: list[dict[str, Any]] = []
    for group in root.iter():
        slot_id = group.get("data-p2p-slot-id")
        if slot_id not in title_height_by_slot:
            continue
        bar = next(
            (
                child
                for child in list(group)
                if child.get("data-p2p-slot-decoration") == "top-bar"
            ),
            None,
        )
        if bar is None:
            raise RuntimeError(f"runtime title bar missing for {slot_id!r}")
        before = float(bar.get("height", "0"))
        base = 27.0 if slot_id == hero_slot_id else 24.0
        after = max(base, float(title_height_by_slot[slot_id]) + 4.0)
        if after > before + 1e-6:
            bar.set("height", f"{after:.4f}")
            changes.append(
                {
                    "slot_id": slot_id,
                    "before": before,
                    "after": round(after, 4),
                }
            )
    if changes:
        ET.indent(tree, space="  ")
        tree.write(svg_path, encoding="utf-8", xml_declaration=True)
    return changes


def _render_metrics(
    report: Mapping[str, Any],
    layout: Mapping[str, Any],
    text_layout: Mapping[str, Any],
) -> dict[str, Any]:
    metrics = dict(report["metrics"])
    assigned_slots = [slot for slot in layout["slots"] if slot.get("section_id")]
    metrics["slot_heights"] = {
        slot["slot_id"]: slot["bbox"]["height"] for slot in assigned_slots
    }
    metrics["column_overflow"] = {
        group["flow_group_id"]: group["overflow"] for group in layout["flow_groups"]
    }
    metrics["canvas_whitespace_ratio"] = round(
        1.0 - metrics["assigned_slot_area"] / metrics["canvas_area"], 6
    )
    metrics["panel_internal_ineffective_whitespace_ratio"] = metrics[
        "geometric_whitespace_ratio"
    ]
    metrics["visual_canvas_area_ratio"] = round(
        metrics["visual_area"] / metrics["canvas_area"], 6
    )
    metrics["visual_geometry"] = {
        visual["source_id"]: {
            "width": visual["fitted_bbox"]["width"],
            "height": visual["fitted_bbox"]["height"],
            "area": round(
                visual["fitted_bbox"]["width"]
                * visual["fitted_bbox"]["height"],
                4,
            ),
            "effective_coverage_ratio": visual["effective_coverage_ratio"],
            "readable": visual["readable"],
        }
        for visual in text_layout["visuals"]
    }
    return metrics


def _fitting_metrics(
    original: Mapping[str, Any], fitted: Mapping[str, Any]
) -> dict[str, Any]:
    original_blocks = [
        block for section in original["sections"] for block in section["content_blocks"]
    ]
    fitted_blocks = [
        block for section in fitted["sections"] for block in section["content_blocks"]
    ]
    original_words = sum(_word_count(block["text"]) for block in original_blocks)
    fitted_words = sum(_word_count(block["text"]) for block in fitted_blocks)
    compressed = [
        block["block_id"]
        for block in fitted_blocks
        if block["lineage"]["compressed"]
    ]
    return {
        "rounds_used": int(fitted["fitting_round"]),
        "original_word_count": original_words,
        "fitted_word_count": fitted_words,
        "compression_ratio": round(
            max(0.0, (original_words - fitted_words) / original_words), 6
        )
        if original_words
        else 0.0,
        "compressed_block_ids": compressed,
        "compressed_block_count": len(compressed),
    }


def _paper_checks(
    paper: str,
    fitted: Mapping[str, Any],
    assignment: Mapping[str, Any],
    text_layout: Mapping[str, Any],
) -> dict[str, Any]:
    blocks = {
        block["content_role"]: block
        for section in fitted["sections"]
        for block in section["content_blocks"]
        if block.get("coverage_mode") == "primary"
    }
    visual_ids = [visual["source_id"] for visual in text_layout["visuals"]]
    checks: dict[str, Any]
    if paper == "react":
        overview = blocks["paper_overview"]["text"]
        why = blocks["why_it_works"]["text"]
        limitation = blocks["limitation"]["text"]
        checks = {
            "overview_problem_approach_finding_or_impact": {
                "passed": len([part for part in overview.split(".") if part.strip()]) >= 3,
                "evidence_text": overview,
            },
            "grounded_loop_claim_is_bounded": {
                "passed": "does not show" in why.lower(),
                "evidence_text": why,
            },
            "limitation_is_explicit": {
                "passed": "not the elimination" in limitation.lower(),
                "evidence_text": limitation,
            },
            "does_not_claim_hallucination_eliminated": {
                "passed": not bool(
                    re.search(r"\b(?:eliminates?|eliminated) hallucinations?\b", " ".join(block["text"] for block in blocks.values()), re.I)
                )
            },
            "three_visuals_preserved": {
                "passed": len(visual_ids) == 3,
                "source_ids": visual_ids,
            },
        }
    elif paper == "resnet":
        why = blocks["why_it_works"]
        rationale = blocks["design_rationale"]["text"]
        limitation = blocks["limitation"]["text"]
        result_assignment = next(
            item
            for item in assignment["assignments"]
            if "evidence_interpretation" in item["content_roles"]
        )
        all_text = " ".join(block["text"] for block in blocks.values())
        checks = {
            "near_zero_residual_is_qualified": {
                "passed": why["grounding_mode"] == "qualified_hypothesis"
                and "hypothesize" in why["text"].lower()
                and "consistent with" in why["text"].lower(),
                "evidence_text": why["text"],
            },
            "bottleneck_rationale_not_overclaimed": {
                "passed": "bottleneck" in rationale.lower()
                and not re.search(r"\b(?:proves?|guarantees?|always)\b", rationale, re.I),
                "evidence_text": rationale,
            },
            "1202_layer_claim_is_narrow_or_omitted": {
                "passed": "1202" not in all_text or "narrow" in limitation.lower(),
                "mention_count": all_text.count("1202"),
                "limitation_text": limitation,
            },
            "four_visuals_preserved": {
                "passed": len(visual_ids) == 4,
                "source_ids": visual_ids,
            },
            "multi_visual_result_slot": {
                "passed": len(result_assignment["visual_source_ids"]) >= 2,
                "slot_id": result_assignment["slot_id"],
                "source_ids": result_assignment["visual_source_ids"],
            },
        }
    else:
        why = blocks["why_it_works"]["text"]
        limitation = blocks["limitation"]
        overview_assignment = next(
            item
            for item in assignment["assignments"]
            if "paper_overview" in item["content_roles"]
        )
        checks = {
            "architecture_mechanisms_not_asserted": {
                "passed": "does not establish that rmsnorm, rope, swiglu" in why.lower(),
                "evidence_text": why,
            },
            "longer_training_is_empirical_not_causal": {
                "passed": "empirical explanation" in why.lower()
                and "does not establish" in why.lower(),
                "evidence_text": why,
            },
            "toxicity_and_bias_are_grounded": {
                "passed": "toxicity and bias" in limitation["text"].lower()
                and bool(limitation["source_ids"]),
                "source_ids": limitation["source_ids"],
            },
            "overview_does_not_occupy_hero_slot": {
                "passed": overview_assignment["slot_id"] != assignment["hero_slot_id"],
                "overview_slot_id": overview_assignment["slot_id"],
                "hero_slot_id": assignment["hero_slot_id"],
            },
            "two_visuals_preserved": {
                "passed": len(visual_ids) == 2,
                "source_ids": visual_ids,
            },
            "no_font_size_reduction": {
                "passed": not text_layout["measurement"]["font_size_reduction_used"]
            },
        }
    return {
        "paper": paper,
        "valid": all(value["passed"] for value in checks.values()),
        "checks": checks,
    }


def _side_by_side(left_path: Path, right_path: Path, output: Path) -> None:
    left = Image.open(left_path).convert("RGB")
    right = Image.open(right_path).convert("RGB")
    target_width = 1400

    def resized(image: Image.Image) -> Image.Image:
        height = round(image.height * target_width / image.width)
        return image.resize((target_width, height), Image.Resampling.LANCZOS)

    left, right = resized(left), resized(right)
    body_height = max(left.height, right.height)
    label_height = 54
    canvas = Image.new("RGB", (target_width * 2, body_height + label_height), "white")
    draw = ImageDraw.Draw(canvas)
    draw.text((20, 16), "Sparse SVG Flow baseline", fill="#12213A")
    draw.text((target_width + 20, 16), "Content-rich SVG Flow", fill="#12213A")
    canvas.paste(left, (0, label_height))
    canvas.paste(right, (target_width, label_height))
    output.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output)


def _comparison_markdown(paper: str, comparison: Mapping[str, Any]) -> str:
    sparse_c = comparison["content"]["sparse"]
    rich_c = comparison["content"]["content_rich"]
    sparse_r = comparison["render"]["sparse"]
    rich_r = comparison["render"]["content_rich"]
    rows = [
        ("Sections", sparse_c["section_count"], rich_c["section_count"]),
        ("Body Blocks", sparse_c["body_block_count"], rich_c["body_block_count"]),
        ("Captions", sparse_c["caption_count"], rich_c["caption_count"]),
        ("Annotations", sparse_c["annotation_count"], rich_c["annotation_count"]),
        ("Body words", sparse_c["body_word_count"], rich_c["body_word_count"]),
        ("Caption words", sparse_c["caption_word_count"], rich_c["caption_word_count"]),
        ("Content roles", sparse_c["content_role_count"], rich_c["content_role_count"]),
        ("Visuals", sparse_r["rendered_visual_count"], rich_r["rendered_visual_count"]),
        ("Visual area", sparse_r["visual_area"], rich_r["visual_area"]),
        ("Hero focal ratio", sparse_r["hero_focal_ratio"], rich_r["hero_focal_ratio"]),
        ("Effective image coverage", sparse_r["effective_image_coverage_mean"], rich_r["effective_image_coverage_mean"]),
        ("Panel ineffective whitespace", sparse_r["geometric_whitespace_ratio"], rich_r["geometric_whitespace_ratio"]),
        ("Canvas whitespace", sparse_r["canvas_whitespace_ratio"], rich_r["canvas_whitespace_ratio"]),
        ("Minimum font (pt)", sparse_r["minimum_font_size_pt"], rich_r["minimum_font_size_pt"]),
        ("Overflow", sparse_r["overflow_count"], rich_r["overflow_count"]),
        ("Full Validation", comparison["validation"]["sparse_full_render"], comparison["validation"]["content_rich_full_render"]),
    ]
    lines = [
        f"# {paper.upper()} sparse vs Content-rich SVG Flow",
        "",
        "This report compares deterministic measurements and visible artifact differences. It does not claim that either poster is more beautiful.",
        "",
        "## Input identity",
        "",
        f"- Same document identity: `{comparison['input_identity']['document_id_same']}`",
        f"- Same selected Visual set: `{comparison['input_identity']['selected_visual_ids_same']}`",
        f"- Same header identity: `{comparison['input_identity']['header_identity_same']}`",
        "- The Module 3 content hashes intentionally differ: the right poster uses the Flow-rich profile, while the left poster is the frozen sparse SVG Flow baseline.",
        "",
        "## Deterministic metrics",
        "",
        "| Metric | Sparse | Content-rich |",
        "|---|---:|---:|",
    ]
    lines.extend(f"| {name} | {left} | {right} |" for name, left, right in rows)
    lines.extend(
        [
            "",
            "Word growth is reported only as a quantity; it is not treated as a quality score.",
            "",
            "## Content roles and fitting",
            "",
            f"- Sparse role metadata: `{', '.join(sparse_c['content_roles']) or 'not represented by the legacy schema'}`",
            f"- Content-rich roles: `{', '.join(rich_c['content_roles'])}`",
            f"- Overview facets: `{json.dumps(rich_c['overview_facets'], sort_keys=True)}`",
            f"- Required primary claim coverage: `{rich_c['primary_claim_coverage']}`",
            f"- Required evidence coverage: `{rich_c['evidence_coverage']}`",
            f"- Grounded Block ratio: `{rich_c['grounded_block_ratio']}`",
            f"- Fitting rounds: `{comparison['fitting']['rounds_used']}`",
            f"- Fitting compression ratio: `{comparison['fitting']['compression_ratio']}`",
            f"- Omitted roles: `{rich_c['omitted_roles']}`",
            "",
            "## Section words, deduplication, and geometry",
            "",
            f"- Sparse per-Section words: `{json.dumps(sparse_c['per_section'], sort_keys=True)}`",
            f"- Content-rich per-Section words: `{json.dumps(rich_c['per_section'], sort_keys=True)}`",
            f"- Sparse deduplication: `{json.dumps(comparison['deduplication']['sparse'], sort_keys=True)}`",
            f"- Content-rich deduplication: `{json.dumps(comparison['deduplication']['content_rich'], sort_keys=True)}`",
            f"- Sparse Slot heights: `{json.dumps(sparse_r['slot_heights'], sort_keys=True)}`",
            f"- Content-rich Slot heights: `{json.dumps(rich_r['slot_heights'], sort_keys=True)}`",
            f"- Content-rich Figure geometry: `{json.dumps(rich_r['visual_geometry'], sort_keys=True)}`",
            f"- Column overflow: `{json.dumps(rich_r['column_overflow'], sort_keys=True)}`",
            f"- Runtime template adjustments: `{json.dumps(comparison['runtime_template_adjustments'], sort_keys=True)}`",
            "",
            "## Validation and differences requiring human review",
            "",
            f"- Rich Narrative / Content / grounding / dedup / assignment / fitting / layout / typography / full render: `{comparison['validation']['content_rich_all_required_valid']}`",
            f"- Sparse full render remains valid: `{comparison['validation']['sparse_full_render']}`",
            f"- Content validator advisory warnings: `{json.dumps(comparison['validation']['content_rich_advisory_warnings'], sort_keys=True)}`",
            "- Inspect whether the added explanation is appropriately concise and whether semantic emphasis matches the paper.",
            "- Inspect Figure legibility at physical A0 viewing distance, especially tables and wide figures.",
            "- Inspect title/author balance, column rhythm, panel whitespace, and whether the Hero remains the intended focal point.",
            "- Metrics can expose overflow, area, coverage, font size, and whitespace; they cannot decide aesthetic quality.",
            "",
            "## Artifact hashes",
            "",
            "```json",
            json.dumps(comparison["artifact_hashes"], indent=2, sort_keys=True),
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def _build_paper(
    paper: str,
    output: Path,
    sparse_before: Mapping[str, str],
    *,
    dpi: float,
) -> dict[str, Any]:
    source_output = MODULE3_SOURCE / paper / "output"
    rich_profile = RICH_SOURCE / paper
    sparse = SPARSE_SOURCE / paper / "flow-backend"
    target = output / paper
    comparison_dir = target / "comparison"
    target.mkdir(parents=True)

    canonical = {
        "poster_narrative": target / "poster_narrative.flow.json",
        "poster_content": target / "poster_content.flow.json",
        "poster_spec": target / "poster_spec.flow.json",
        "poster_assets": target / "poster_assets.flow.json",
        "semantic": target / "semantic_representation.eval.json",
        "paper_representation": target / "paper_representation.json",
        "selection": target / "template_selection.flow.json",
        "assignment": target / "slot_assignment.flow.json",
        "fitted": target / "fitted_poster_content.flow.json",
    }
    for name in ("poster_narrative", "poster_content", "poster_spec", "poster_assets"):
        _copy(source_output / f"{name}.flow.json", canonical[name])
    _copy(source_output / "semantic_representation.eval.json", canonical["semantic"])
    _copy(source_output / "paper_representation.json", canonical["paper_representation"])
    _copy(
        rich_profile / "artifacts" / "template_selection.flow.json",
        canonical["selection"],
    )
    _copy(
        rich_profile / "artifacts" / "slot_assignment.flow.json",
        canonical["assignment"],
    )
    _copy(
        rich_profile / "artifacts" / "fitted_poster_content.flow.json",
        canonical["fitted"],
    )
    _copy(canonical["selection"], target / "template_selection.json")
    _copy(canonical["assignment"], target / "slot_assignment.json")
    _copy(canonical["fitted"], target / "fitted_poster_content.json")

    assets = load_json_object(canonical["poster_assets"])
    for asset in assets["assets"]:
        relative = Path(asset["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise RuntimeError(f"unsafe asset path: {relative}")
        copied = _copy(source_output / relative, target / relative)
        if file_sha256(copied) != asset["sha256"]:
            raise RuntimeError(f"asset hash mismatch after copy: {relative}")

    narrative = load_json_object(canonical["poster_narrative"])
    content = load_json_object(canonical["poster_content"])
    semantic = load_json_object(canonical["semantic"])
    narrative_report = validate_narrative_artifact(
        narrative,
        semantic=semantic,
        semantic_path=canonical["semantic"],
    )
    content_report = validate_content_artifact(
        content,
        semantic=semantic,
        narrative=narrative,
        semantic_path=canonical["semantic"],
        narrative_path=canonical["poster_narrative"],
    )
    write_json_atomic(target / "poster_narrative.flow.validation_report.json", narrative_report)
    write_json_atomic(target / "poster_content.flow.validation_report.json", content_report)
    if not narrative_report["valid"] or not content_report["valid"]:
        raise RuntimeError(f"{paper}: rich Narrative or Content invalid")

    loaded_narrative, loaded_content, loaded_spec, loaded_assets = _load_rich_inputs(
        narrative_path=canonical["poster_narrative"],
        content_path=canonical["poster_content"],
        spec_path=canonical["poster_spec"],
        assets_path=canonical["poster_assets"],
    )
    selection, selected_template = _load_selection(canonical["selection"])
    _require_selection_inputs(
        selection,
        narrative_path=canonical["poster_narrative"],
        narrative=loaded_narrative,
        content_path=canonical["poster_content"],
        content=loaded_content,
        spec_path=canonical["poster_spec"],
        spec=loaded_spec,
        assets_path=canonical["poster_assets"],
        assets=loaded_assets,
    )
    selection_payload = {
        key: selection[key]
        for key in (
            "selected_template_id",
            "matched_content_roles",
            "rationale",
            "warnings",
        )
    }
    selection_report = _selection_report(
        selection_payload,
        narrative=loaded_narrative,
        content=loaded_content,
    )
    selection_report.pop("selected", None)
    write_json_atomic(target / "template_selection_validation_report.json", selection_report)

    assignment = _load_assignment(
        canonical["assignment"],
        selected_template,
        loaded_narrative,
        loaded_content,
        loaded_assets,
    )
    _require_assignment_inputs(
        assignment,
        selection_path=canonical["selection"],
        selection=selection,
        narrative_path=canonical["poster_narrative"],
        narrative=loaded_narrative,
        content_path=canonical["poster_content"],
        content=loaded_content,
        assets_path=canonical["poster_assets"],
        assets=loaded_assets,
        template=selected_template,
    )
    assignment_payload = {
        key: assignment[key] for key in ("hero_slot_id", "assignments", "empty_slot_ids")
    }
    assignment_report = _assignment_report(
        assignment_payload,
        template=selected_template,
        narrative=loaded_narrative,
        content=loaded_content,
        assets=loaded_assets,
    )
    write_json_atomic(target / "slot_assignment_validation_report.json", assignment_report)
    if not assignment_report["valid"]:
        raise RuntimeError(f"{paper}: Slot Assignment invalid")

    fitted = load_json_object(canonical["fitted"])
    fitted_report = _fitted_report(
        fitted,
        template=selected_template,
        content=loaded_content,
        assignment=assignment,
        expected_round=int(fitted["fitting_round"]),
    )
    write_json_atomic(target / "fitted_content_validation_report.json", fitted_report)
    if not fitted_report["valid"]:
        raise RuntimeError(f"{paper}: fitted content invalid")

    selected_template_dir = selected_template.manifest_path.parent
    runtime_template_dir = target / "runtime_template"
    runtime_svg = _copy(
        selected_template_dir / "template.svg",
        runtime_template_dir / "template.svg",
    )
    _add_runtime_title_bars(
        runtime_svg,
        assigned_slot_ids={item["slot_id"] for item in assignment["assignments"]},
        hero_slot_id=assignment["hero_slot_id"],
    )
    runtime_manifest_value = load_json_object(
        selected_template_dir / "template_manifest.json"
    )
    runtime_adjustments: list[dict[str, Any]] = [
        {
            "field": "template.svg.assigned_flow_slot_title_bars",
            "before": "absent in v2 source SVG",
            "after": "24 mm bars; 27 mm for the Hero Slot",
            "reason": (
                "The renderer's fixed white section-title text requires the "
                "blue title surface represented by the template style. Only "
                "assigned runtime Slots receive a bar, so collapsed optional "
                "Slots stay invisible."
            ),
        }
    ]
    if paper == "resnet":
        previous_max = runtime_manifest_value["typography"][
            "header_author_max_size_pt"
        ]
        runtime_manifest_value["typography"][
            "header_author_max_size_pt"
        ] = 88
        runtime_adjustments.append(
            {
                "field": "typography.header_author_max_size_pt",
                "before": previous_max,
                "after": 88,
                "reason": (
                    "The one-line title and one-line author list filled only "
                    "55.55% of the anchored Header at the selected template's "
                    "72 pt cap; the existing deterministic author-size search "
                    "needs an 88 pt upper bound to satisfy the unchanged 60% "
                    "vertical-fill constraint."
                ),
            }
        )
    runtime_manifest = runtime_template_dir / "template_manifest.json"
    write_json_atomic(runtime_manifest, runtime_manifest_value)
    template = parse_template(runtime_svg, runtime_manifest)
    runtime_record = {
        "artifact_type": "paper2poster.evaluation.runtime_template_record",
        "schema_version": "1.0.0",
        "template_id": template.template_id,
        "template_version": template.template_version,
        "core_template_modified": False,
        "source_template_svg_sha256": selected_template.svg_sha256,
        "source_template_manifest_sha256": selected_template.manifest_sha256,
        "runtime_template_svg_sha256": template.svg_sha256,
        "runtime_template_manifest_sha256": template.manifest_sha256,
        "adjustments": runtime_adjustments,
    }
    write_json_atomic(target / "runtime_template_record.json", runtime_record)

    coverage_source = source_output / "poster_content.flow.coverage_report.json"
    coverage_path = _copy(coverage_source, target / "rich_content_coverage_report.json")
    coverage = load_json_object(coverage_path)
    dedup = _deduplication_report(fitted, content_report)
    write_json_atomic(target / "deduplication_report.json", dedup)
    required_intents = [
        intent["intent_id"]
        for section in narrative["sections"]
        for intent in section["content_intents"]
        if intent["required"]
    ]
    primary_owners = content_report.get("primary_owners", {})
    grounding = {
        "artifact_type": "paper2poster.evaluation.grounding_validation_report",
        "schema_version": "1.0.0",
        "document_id": narrative["document_id"],
        "valid": bool(
            narrative_report["valid"]
            and content_report["valid"]
            and fitted_report["grounding_valid"]
            and set(primary_owners) == set(required_intents)
        ),
        "checks": {
            "narrative_valid": narrative_report["valid"],
            "content_valid": content_report["valid"],
            "fitted_grounding_valid": fitted_report["grounding_valid"],
            "required_intent_coverage_complete": set(primary_owners)
            == set(required_intents),
            "primary_owner_unique": len(set(primary_owners.values()))
            == len(primary_owners),
            "unknown_reference_errors": [
                item
                for item in content_report["errors"] + fitted_report["errors"]
                if "UNKNOWN" in item.get("code", "")
            ],
            "new_number_errors": [
                item
                for item in fitted_report["errors"]
                if item.get("code") == "UNGROUNDED_NUMBER"
            ],
        },
        "required_intent_ids": required_intents,
        "primary_owners": primary_owners,
    }
    write_json_atomic(target / "grounding_validation_report.json", grounding)
    if not grounding["valid"] or not dedup["valid"]:
        raise RuntimeError(f"{paper}: grounding or dedup validation invalid")

    parsed = template.as_dict()
    parsed_report = validate_parsed_template(parsed)
    write_json_atomic(target / "parsed_template.json", parsed)
    write_json_atomic(target / "parsed_template_validation_report.json", parsed_report)
    if not parsed_report["valid"]:
        raise RuntimeError(f"{paper}: parsed template invalid")

    upstream_path = rich_profile / "reflow" / "round_1" / "flow_layout.json"
    upstream_copy = _copy(upstream_path, target / "flow_layout.upstream.json")
    upstream_layout = load_json_object(upstream_copy)
    flow_layout, canonicalization = _active_flow_layout(upstream_layout)
    canonicalization.update(
        {
            "upstream_path": upstream_path.name,
            "upstream_sha256": file_sha256(upstream_path),
        }
    )
    flow_layout_path = target / "flow_layout.json"
    write_json_atomic(flow_layout_path, flow_layout)
    canonicalization["output_path"] = flow_layout_path.name
    canonicalization["output_sha256"] = file_sha256(flow_layout_path)
    write_json_atomic(target / "flow_order_canonicalization.json", canonicalization)
    layout_report = validate_flow_layout(flow_layout, template)
    write_json_atomic(target / "flow_layout_validation_report.json", layout_report)
    if not layout_report["valid"] or canonicalization["geometry_changed"]:
        raise RuntimeError(f"{paper}: Flow Layout invalid or geometry changed")

    scaffold_path = render_scaffold(
        template,
        flow_layout,
        target / "scaffold_instance.svg",
        mode="debug",
    )
    scaffold_report = validate_scaffold(scaffold_path, flow_layout)
    write_json_atomic(target / "scaffold_validation_report.json", scaffold_report)
    if not scaffold_report["valid"]:
        raise RuntimeError(f"{paper}: scaffold invalid")

    text_layout_path = target / "flow_text_layout.json"
    _, text_report = build_flow_text_layout(
        template=template,
        assignment_path=canonical["assignment"],
        flow_layout_path=flow_layout_path,
        fitted_content_path=canonical["fitted"],
        poster_content_path=canonical["poster_content"],
        output_path=text_layout_path,
        validation_report_path=target / "flow_text_layout_validation_report.json",
    )
    if not text_report["valid"]:
        raise RuntimeError(f"{paper}: Typography invalid")
    text_layout = load_json_object(text_layout_path)
    bar_height_changes = _resize_runtime_title_bars(
        runtime_svg,
        title_height_by_slot={
            block["slot_id"]: float(block["bbox"]["height"])
            for block in text_layout["text_blocks"]
            if block["content_kind"] == "section_title"
        },
        hero_slot_id=assignment["hero_slot_id"],
    )
    if bar_height_changes:
        runtime_adjustments.append(
            {
                "field": "template.svg.wrapped_section_title_bar_heights",
                "before": "single-line bar height",
                "after": bar_height_changes,
                "reason": (
                    "A wrapped Section title must remain fully inside its blue "
                    "surface; text content, font size, and layout bbox are unchanged."
                ),
            }
        )
    template = parse_template(runtime_svg, runtime_manifest)
    runtime_record["runtime_template_svg_sha256"] = template.svg_sha256
    runtime_record["runtime_template_manifest_sha256"] = template.manifest_sha256
    runtime_record["adjustments"] = runtime_adjustments
    write_json_atomic(target / "runtime_template_record.json", runtime_record)
    parsed = template.as_dict()
    parsed_report = validate_parsed_template(parsed)
    write_json_atomic(target / "parsed_template.json", parsed)
    write_json_atomic(target / "parsed_template_validation_report.json", parsed_report)
    layout_report = validate_flow_layout(flow_layout, template)
    write_json_atomic(target / "flow_layout_validation_report.json", layout_report)
    scaffold_path = render_scaffold(
        template,
        flow_layout,
        target / "scaffold_instance.svg",
        mode="debug",
    )
    scaffold_report = validate_scaffold(scaffold_path, flow_layout)
    write_json_atomic(target / "scaffold_validation_report.json", scaffold_report)
    if not parsed_report["valid"] or not layout_report["valid"] or not scaffold_report["valid"]:
        raise RuntimeError(f"{paper}: runtime template refresh invalid")

    svg_path = target / "poster_flow.svg"
    manifest_path = target / "flow_render_manifest.json"
    build_flow_render_outputs(
        template=template,
        assignment_path=canonical["assignment"],
        flow_layout_path=flow_layout_path,
        fitted_content_path=canonical["fitted"],
        flow_text_layout_path=text_layout_path,
        poster_assets_path=canonical["poster_assets"],
        svg_output_path=svg_path,
        manifest_output_path=manifest_path,
    )
    render_report_path = target / "flow_render_report.json"
    render_report = build_flow_render_report(
        template=template,
        assignment_path=canonical["assignment"],
        flow_layout_path=flow_layout_path,
        fitted_content_path=canonical["fitted"],
        flow_text_layout_path=text_layout_path,
        poster_assets_path=canonical["poster_assets"],
        poster_content_path=canonical["poster_content"],
        manifest_path=manifest_path,
        svg_path=svg_path,
        output_path=render_report_path,
        extra_input_paths={
            "poster_narrative": canonical["poster_narrative"],
            "poster_spec": canonical["poster_spec"],
            "template_selection": canonical["selection"],
            "semantic_representation": canonical["semantic"],
        },
    )
    if not render_report["valid"]:
        raise RuntimeError(f"{paper}: full render validation failed")
    preview_path = target / "poster_flow_preview.png"
    render_svg_preview(
        svg_path,
        output_path=preview_path,
        manifest_path=target / "flow_preview_manifest.json",
        dpi=dpi,
    )

    paper_checks = _paper_checks(paper, fitted, assignment, text_layout)
    write_json_atomic(target / "paper_specific_checks.json", paper_checks)
    if not paper_checks["valid"]:
        raise RuntimeError(f"{paper}: paper-specific checks failed")

    sparse_preview = _copy(
        sparse / "poster_flow_preview.png", comparison_dir / "sparse_preview.png"
    )
    rich_preview = _copy(
        preview_path, comparison_dir / "content_rich_preview.png"
    )
    _side_by_side(
        sparse_preview,
        rich_preview,
        comparison_dir / "side_by_side.png",
    )
    sparse_fitted = load_json_object(sparse / "fitted_poster_content.json")
    sparse_layout = load_json_object(sparse / "flow_layout.json")
    sparse_text = load_json_object(sparse / "flow_text_layout.json")
    sparse_report = load_json_object(sparse / "flow_render_report.json")
    sparse_content = _content_metrics(sparse_fitted)
    rich_content = _content_metrics(
        fitted, narrative=narrative, coverage=coverage
    )
    sparse_render = _render_metrics(sparse_report, sparse_layout, sparse_text)
    rich_render = _render_metrics(render_report, flow_layout, text_layout)
    fitting = _fitting_metrics(content, fitted)
    sparse_dedup = _deduplication_report(sparse_fitted, {"warnings": []})
    selected_sparse = sorted(
        visual["source_id"] for visual in sparse_text["visuals"]
    )
    selected_rich = sorted(visual["source_id"] for visual in text_layout["visuals"])
    hash_paths = {
        "sparse_fitted_content": sparse / "fitted_poster_content.json",
        "sparse_flow_layout": sparse / "flow_layout.json",
        "sparse_poster_svg": sparse / "poster_flow.svg",
        "sparse_preview": sparse / "poster_flow_preview.png",
        "content_rich_narrative": canonical["poster_narrative"],
        "content_rich_content": canonical["poster_content"],
        "content_rich_assignment": canonical["assignment"],
        "content_rich_fitted_content": canonical["fitted"],
        "content_rich_flow_layout_upstream": upstream_copy,
        "content_rich_flow_layout_rendered": flow_layout_path,
        "content_rich_text_layout": text_layout_path,
        "content_rich_poster_svg": svg_path,
        "content_rich_preview": preview_path,
        "content_rich_manifest": manifest_path,
        "content_rich_render_report": render_report_path,
    }
    comparison = {
        "artifact_type": "paper2poster.evaluation.svg_flow_content_comparison",
        "schema_version": "1.0.0",
        "paper": paper,
        "document_id": narrative["document_id"],
        "input_identity": {
            "document_id_same": sparse_fitted["document_id"] == fitted["document_id"],
            "selected_visual_ids_same": selected_sparse == selected_rich,
            "selected_visual_ids": selected_rich,
            "header_identity_same": sparse_text["header"]["identity_sha256"]
            == text_layout["header"]["identity_sha256"],
            "module3_content_hash_same": file_sha256(
                sparse / "fitted_poster_content.json"
            )
            == file_sha256(canonical["fitted"]),
        },
        "content": {"sparse": sparse_content, "content_rich": rich_content},
        "fitting": fitting,
        "deduplication": {
            "sparse": {
                "primary_intent_metadata_available": sparse_dedup[
                    "primary_intent_metadata_available"
                ],
                "duplicate_primary_intent_count": len(
                    sparse_dedup["duplicate_primary_intent"]
                ),
                "exact_duplicate_text_count": len(
                    sparse_dedup["exact_duplicate_text"]
                ),
                "high_similarity_warning_count": len(
                    sparse_dedup["high_similarity_warnings"]
                ),
            },
            "content_rich": {
                "primary_intent_metadata_available": dedup[
                    "primary_intent_metadata_available"
                ],
                "duplicate_primary_intent_count": len(
                    dedup["duplicate_primary_intent"]
                ),
                "exact_duplicate_text_count": len(dedup["exact_duplicate_text"]),
                "high_similarity_warning_count": len(
                    dedup["high_similarity_warnings"]
                ),
            },
        },
        "render": {"sparse": sparse_render, "content_rich": rich_render},
        "validation": {
            "sparse_full_render": sparse_report["valid"],
            "content_rich_full_render": render_report["valid"],
            "content_rich_all_required_valid": all(
                (
                    narrative_report["valid"],
                    content_report["valid"],
                    grounding["valid"],
                    dedup["valid"],
                    selection_report["valid"],
                    assignment_report["valid"],
                    fitted_report["valid"],
                    layout_report["valid"],
                    scaffold_report["valid"],
                    text_report["valid"],
                    render_report["valid"],
                    paper_checks["valid"],
                )
            ),
            "content_rich_advisory_warnings": content_report["warnings"],
        },
        "paper_specific_checks": paper_checks,
        "runtime_template_adjustments": runtime_record["adjustments"],
        "artifact_hashes": {
            name: file_sha256(path) for name, path in hash_paths.items()
        },
        "baseline_snapshot_sha256": hashlib.sha256(
            json.dumps(sparse_before, sort_keys=True).encode("utf-8")
        ).hexdigest(),
        "notes": [
            "Word count is not a quality score.",
            "No aesthetic preference is inferred from deterministic metrics.",
            "Collapsed optional Slot order was canonicalized without changing geometry.",
        ],
    }
    write_json_atomic(comparison_dir / "content_comparison.json", comparison)
    (comparison_dir / "comparison_report.md").write_text(
        _comparison_markdown(paper, comparison), encoding="utf-8"
    )

    paper_hashes = _tree_hashes(target)
    write_json_atomic(
        target / "artifact_hashes.json",
        {
            "artifact_type": "paper2poster.evaluation.artifact_hashes",
            "schema_version": "1.0.0",
            "paper": paper,
            "files": paper_hashes,
        },
    )
    return {
        "paper": paper,
        "template_id": template.template_id,
        "rich_body_blocks": rich_content["body_block_count"],
        "rich_body_words": rich_content["body_word_count"],
        "rich_caption_count": rich_content["caption_count"],
        "content_roles": rich_content["content_roles"],
        "visual_count": rich_render["rendered_visual_count"],
        "fitting": fitting,
        "flow_feasible": layout_report["feasible"],
        "full_validation": render_report["valid"],
        "preview": str(preview_path.relative_to(ROOT)),
        "side_by_side": str(
            (comparison_dir / "side_by_side.png").relative_to(ROOT)
        ),
    }


def build(output: Path, *, dpi: float) -> dict[str, Any]:
    output = output.expanduser().resolve()
    if output.exists():
        raise RuntimeError(f"output already exists; refusing to overwrite: {output}")
    sparse_before = {
        paper: _tree_hashes(SPARSE_SOURCE / paper / "flow-backend")
        for paper in PAPERS
    }
    output.mkdir(parents=True)
    summaries = [
        _build_paper(
            paper,
            output,
            sparse_before[paper],
            dpi=dpi,
        )
        for paper in PAPERS
    ]
    sparse_after = {
        paper: _tree_hashes(SPARSE_SOURCE / paper / "flow-backend")
        for paper in PAPERS
    }
    unchanged = sparse_before == sparse_after
    integrity = {
        "artifact_type": "paper2poster.evaluation.sparse_baseline_integrity",
        "schema_version": "1.0.0",
        "generated_at": _utc_now(),
        "baseline_root": str(SPARSE_SOURCE.relative_to(ROOT)),
        "unchanged": unchanged,
        "before": sparse_before,
        "after": sparse_after,
    }
    write_json_atomic(output / "sparse_baseline_integrity.json", integrity)
    if not unchanged:
        raise RuntimeError("a frozen sparse baseline changed during the run")
    run_summary = {
        "artifact_type": "paper2poster.evaluation.svg_flow_content_rich_run",
        "schema_version": "1.0.0",
        "generated_at": _utc_now(),
        "offline": True,
        "module5_used": False,
        "sparse_baselines_unchanged": unchanged,
        "papers": summaries,
    }
    write_json_atomic(output / "run_summary.json", run_summary)
    return run_summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--dpi", type=float, default=150.0)
    args = parser.parse_args()
    print(json.dumps(build(args.output, dpi=args.dpi), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
