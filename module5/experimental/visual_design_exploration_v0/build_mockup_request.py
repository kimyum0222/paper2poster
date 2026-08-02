"""Build a content-safe three-level mockup request from an accepted design brief."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Mapping

from module3.common import load_json_object, write_text_atomic

from .common import (
    EXPLORATION_LEVELS,
    PROFILE_ID,
    SCHEMA_VERSION,
    VisualDesignV0Error,
    assert_v0_output_path,
    file_sha256,
    read_png,
    reject_direct_patches,
    relative_path,
    validate_schema,
    verify_bundle_manifest,
    write_artifact,
)


LEVEL_RULES = {
    "conservative": "Keep the accepted central-hero layout and every region position; explore only hierarchy, whitespace rhythm, surfaces, and emphasis.",
    "editorial": "Keep every protected region and scientific placeholder; explore local section proportions and editorial rhythm without inventing content.",
    "exploratory": "Explore a bolder visual direction for inspiration while preserving the A0 canvas, hierarchy, protected regions, and scientific placeholders.",
}


def build_request(
    brief: Mapping[str, Any],
    manifest: Mapping[str, Any],
    protected: Mapping[str, Any],
    *,
    brief_path: Path,
    protected_path: Path,
    scaffold_path: Path,
) -> dict[str, Any]:
    validate_schema(brief, "visual-design-brief.schema.json")
    verify_bundle_manifest(manifest)
    protected_hash = file_sha256(protected_path)
    if brief.get("source_bundle_sha256") != manifest.get("source_bundle_sha256") or brief.get("protected_regions_sha256") != protected_hash:
        raise VisualDesignV0Error("Design brief hash lineage mismatch")
    if protected.get("source_bundle_sha256") != manifest.get("source_bundle_sha256"):
        raise VisualDesignV0Error("Protected-regions source bundle mismatch")
    directions = {direction["exploration_level"]: direction for direction in brief["directions"]}
    if tuple(direction["exploration_level"] for direction in brief["directions"]) != EXPLORATION_LEVELS:
        raise VisualDesignV0Error("Design directions must be conservative/editorial/exploratory in order")
    dimensions = read_png(scaffold_path)
    requests = []
    for level in EXPLORATION_LEVELS:
        direction = directions[level]
        prompt = (
            "Create one academic-poster visual design mockup from the supplied content-safe style scaffold. "
            + LEVEL_RULES[level] + " Preserve all neutral text bars as unreadable placeholders; do not add, infer, transcribe, or redraw scientific text, numbers, figures, or tables. "
            + direction["objective"] + " Return a visual reference only, never a final poster artifact."
        )
        requests.append({
            "request_id": f"mockup-{level}",
            "exploration_level": level,
            "prompt": prompt,
            "protected_regions_sha256": protected_hash,
            "required_preservations": direction["preserve"],
            "allowed_explorations": [mapping["intent"] for mapping in direction["capability_mappings"]],
            "forbidden_interpretations": [
                "Do not read or reconstruct scientific copy from placeholder bars.",
                "Do not replace source_id visual placeholders with invented science.",
                "Do not alter numbers, asset identity, hierarchy, or canvas.",
            ],
        })
    result = {
        "artifact_type": "paper2poster.experimental.mockup_request",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE_ID,
        "document_id": manifest["document_id"],
        "source_bundle_sha256": manifest["source_bundle_sha256"],
        "protected_regions_sha256": protected_hash,
        "visual_design_brief_sha256": file_sha256(brief_path),
        "style_scaffold": {
            "path": relative_path(scaffold_path), "sha256": file_sha256(scaffold_path),
            "width_px": dimensions["width_px"], "height_px": dimensions["height_px"],
        },
        "requests": requests,
        "content_safety": {
            "body_text_exposed": False, "scientific_pixels_exposed": False,
            "numbers_may_be_rewritten": False, "source_ids_visible_on_placeholders": True,
        },
        "output_policy": {
            "mockup_is_design_reference_only": True, "final_artifact_eligible": False,
            "scientific_text_may_be_read_from_mockup": False,
            "scientific_assets_may_be_reused_from_mockup": False,
        },
    }
    reject_direct_patches(result)
    validate_schema(result, "mockup-request.schema.json")
    return result


def prompt_package(request: Mapping[str, Any]) -> str:
    lines = ["# Mockup Prompt Package", "", "This package is design exploration only. Mockups are never final poster artifacts.", ""]
    for item in request["requests"]:
        lines.extend([f"## {item['exploration_level']}", "", item["prompt"], "", "Required preservations:", ""])
        lines.extend(f"- {value}" for value in item["required_preservations"])
        lines.extend(["", "Forbidden:", ""])
        lines.extend(f"- {value}" for value in item["forbidden_interpretations"])
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--brief", required=True, type=Path)
    parser.add_argument("--bundle-manifest", required=True, type=Path)
    parser.add_argument("--protected-regions", required=True, type=Path)
    parser.add_argument("--scaffold", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--prompt-package", type=Path)
    args = parser.parse_args(argv)
    try:
        result = build_request(
            load_json_object(args.brief), load_json_object(args.bundle_manifest),
            load_json_object(args.protected_regions), brief_path=args.brief,
            protected_path=args.protected_regions, scaffold_path=args.scaffold,
        )
        write_artifact(args.output, result)
        if args.prompt_package:
            assert_v0_output_path(args.prompt_package)
            write_text_atomic(args.prompt_package, prompt_package(result))
        print(args.output.resolve())
        return 0
    except VisualDesignV0Error as exc:
        print(f"Visual Design V0 error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
