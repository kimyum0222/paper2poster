"""Build a complete hash-locked protected-region map from accepted artifacts."""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path
from typing import Any, Mapping

from .common import (
    PROFILE_ID,
    SCHEMA_VERSION,
    VisualDesignV0Error,
    canonical_sha256,
    default_react_paths,
    load_react_bundle,
    numeric_tokens,
    validate_schema,
    write_artifact,
)


REGION_TYPES = {
    "poster_title": "title_region",
    "authors": "authors_region",
    "macro_section_title": "macro_header",
    "subsection_title": "subsection_header",
}


def _hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build_protected_regions(bundle: Mapping[str, Any]) -> dict[str, Any]:
    documents = bundle["documents"]
    text_layout = documents["text_layout"]
    render_manifest = documents["render_manifest"]
    content = documents["content"]
    rendered_by_id = {
        item["text_block_id"]: item for item in render_manifest.get("rendered_text", [])
    }
    blocks = text_layout.get("text_blocks", [])
    if len(rendered_by_id) != len(blocks):
        raise VisualDesignV0Error("Every text-layout block must be rendered exactly once")

    text_regions = []
    all_numeric = []
    visible_hashes = []
    for index, block in enumerate(blocks, 1):
        block_id = block["id"]
        rendered = rendered_by_id.get(block_id)
        if rendered is None:
            raise VisualDesignV0Error(f"Missing rendered text block: {block_id}")
        actual_hash = canonical_sha256(block["text"])
        if rendered.get("visible_text_sha256") != actual_hash:
            raise VisualDesignV0Error(f"Visible text hash mismatch: {block_id}")
        tokens = []
        for token_index, value in enumerate(numeric_tokens(block["text"]), 1):
            record = {
                "token_id": f"number-{index:03d}-{token_index:02d}",
                "value": value,
                "value_sha256": _hash_text(value),
            }
            tokens.append(record)
            all_numeric.append(record)
        lineage = rendered.get("lineage", {})
        content_ids = [
            identifier for identifier in (
                rendered.get("content_item_id"), lineage.get("macro_section_id"),
                lineage.get("parent_macro_section_id"), lineage.get("subsection_id"),
                lineage.get("primitive_id"), lineage.get("fragment_id"),
            ) if isinstance(identifier, str) and identifier
        ]
        region_type = REGION_TYPES.get(block["text_role"], "text_region")
        text_regions.append({
            "region_id": f"protected-text-{index:03d}",
            "region_type": region_type,
            "text_block_id": block_id,
            "layout_object_id": block["layout_object_id"],
            "text_role": block["text_role"],
            "bbox": block["bbox"],
            "visible_text_sha256": actual_hash,
            "line_count": len(block["line_boxes"]),
            "numeric_tokens": tokens,
            "content_ids": list(dict.fromkeys(content_ids)),
            "protection": "verbatim_identity" if region_type in {"title_region", "authors_region", "macro_header", "subsection_header"} else "semantic_and_numeric_identity",
        })
        visible_hashes.append(actual_hash)

    scientific_assets = []
    locked_assets = {asset["source_id"]: asset for asset in bundle["locked_identity"]["asset_hashes"]}
    for rendered in render_manifest.get("embedded_assets", []):
        source_id = rendered["source_id"]
        locked = locked_assets[source_id]
        scientific_assets.append({
            "source_id": source_id,
            "asset_type": locked["asset_type"],
            "asset_sha256": locked["sha256"],
            "payload_sha256": rendered["payload_sha256"],
            "layout_object_id": rendered["layout_object_id"],
            "bbox": rendered["bbox"],
            "pixel_width": rendered["pixel_width"],
            "pixel_height": rendered["pixel_height"],
            "aspect_ratio": rendered["source_aspect_ratio"],
            "scientific_role": rendered["scientific_role"],
            "communication_role": rendered["communication_role"],
            "section_id": rendered["parent_macro_section_id"],
            "subsection_id": rendered["subsection_id"],
            "fragment_id": rendered["fragment_id"],
            "protection": "hash_dimensions_aspect_and_assignment",
        })

    hierarchy = {"macro_sections": []}
    for section in content.get("macro_sections", []):
        section_record = {
            "section_id": section["section_id"],
            "title_sha256": _hash_text(section["display_title"]),
            "reading_order": section["reading_order"],
            "subsections": [],
        }
        for subsection in section.get("subsections", []):
            section_record["subsections"].append({
                "subsection_id": subsection["subsection_id"],
                "title_sha256": _hash_text(subsection["display_title"]),
                "semantic_role": subsection["semantic_role"],
                "primitive_ids": [primitive["primitive_id"] for primitive in subsection.get("primitives", [])],
            })
        hierarchy["macro_sections"].append(section_record)

    fragments = [{
        "fragment_id": fragment["fragment_id"],
        "parent_macro_section_id": fragment["parent_macro_section_id"],
        "placement_role": fragment["placement_role"],
        "target_slot_id": fragment["target_slot_id"],
        "subsection_ids": fragment["subsection_ids"],
        "visual_source_ids": fragment["visual_source_ids"],
    } for fragment in documents["assignment"].get("fragments", [])]

    result = {
        "artifact_type": "paper2poster.experimental.protected_regions",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE_ID,
        "document_id": bundle["document_id"],
        "source_bundle_sha256": bundle["source_bundle_sha256"],
        "canvas": {"x": 0.0, "y": 0.0, **documents["layout"]["canvas"]},
        "text_regions": text_regions,
        "scientific_assets": scientific_assets,
        "hierarchy": hierarchy,
        "fragments": fragments,
        "content_hashes": {
            "poster_content_sha256": bundle["locked_identity"]["content_sha256"],
            "poster_narrative_sha256": bundle["locked_identity"]["narrative_sha256"],
            "visible_text_set_sha256": canonical_sha256(visible_hashes),
            "numeric_token_set_sha256": canonical_sha256(all_numeric),
            "asset_set_sha256": canonical_sha256(scientific_assets),
        },
        "coverage": {
            "expected_text_blocks": len(blocks),
            "protected_text_blocks": len(text_regions),
            "expected_numeric_tokens": len(all_numeric),
            "protected_numeric_tokens": sum(len(region["numeric_tokens"]) for region in text_regions),
            "expected_assets": len(render_manifest.get("embedded_assets", [])),
            "protected_assets": len(scientific_assets),
            "complete": True,
        },
        "policy": {
            "text_semantics_immutable": True,
            "numbers_immutable": True,
            "assets_immutable": True,
            "figure_aspect_ratios_immutable": True,
            "a0_canvas_immutable": True,
            "mockup_final_artifact_eligible": False,
        },
    }
    if result["coverage"]["expected_text_blocks"] != result["coverage"]["protected_text_blocks"]:
        raise VisualDesignV0Error("Protected text coverage is incomplete")
    if result["coverage"]["expected_numeric_tokens"] != result["coverage"]["protected_numeric_tokens"]:
        raise VisualDesignV0Error("Protected numeric coverage is incomplete")
    if result["coverage"]["expected_assets"] != result["coverage"]["protected_assets"]:
        raise VisualDesignV0Error("Protected asset coverage is incomplete")
    validate_schema(result, "protected-regions.schema.json")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        bundle = load_react_bundle(default_react_paths())
        write_artifact(args.output, build_protected_regions(bundle))
        print(args.output.resolve())
        return 0
    except VisualDesignV0Error as exc:
        print(f"Visual Design V0 error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
