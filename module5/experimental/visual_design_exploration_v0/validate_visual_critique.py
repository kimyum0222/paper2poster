"""Validate an authored V0 visual critique against the protected source bundle."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Mapping

from module3.common import load_json_object

from .common import (
    CRITIQUE_DIMENSIONS,
    PROFILE_ID,
    SCHEMA_VERSION,
    VisualDesignV0Error,
    assert_known_components,
    file_sha256,
    reject_direct_patches,
    validate_schema,
    verify_bundle_manifest,
    write_artifact,
)


def validate_critique(
    critique: Mapping[str, Any],
    manifest: Mapping[str, Any],
    protected: Mapping[str, Any],
    *,
    protected_path: Path,
) -> dict[str, Any]:
    validate_schema(critique, "visual-critique.schema.json")
    verify_bundle_manifest(manifest)
    if critique.get("source_bundle_sha256") != manifest.get("source_bundle_sha256"):
        raise VisualDesignV0Error("Critique source bundle hash mismatch")
    if critique.get("protected_regions_sha256") != file_sha256(protected_path):
        raise VisualDesignV0Error("Critique protected-regions hash mismatch")
    if protected.get("source_bundle_sha256") != manifest.get("source_bundle_sha256"):
        raise VisualDesignV0Error("Protected regions are not from this bundle")
    dimensions = [entry["dimension"] for entry in critique["dimensions"]]
    if tuple(dimensions) != CRITIQUE_DIMENSIONS:
        raise VisualDesignV0Error("Critique dimensions must use the canonical order")
    issue_ids = [issue["issue_id"] for issue in critique["issues"]]
    if issue_ids != [f"VD-{index:03d}" for index in range(1, len(issue_ids) + 1)]:
        raise VisualDesignV0Error("Issue IDs must be contiguous and ordered")
    for issue in critique["issues"]:
        assert_known_components(issue["references"], protected)
    reject_direct_patches(critique)
    return {
        "artifact_type": "paper2poster.experimental.visual_critique_validation_report",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE_ID,
        "document_id": critique["document_id"],
        "status": "passed",
        "valid": True,
        "checks": {
            "schema": True, "input_hashes": True, "dimension_taxonomy": True,
            "component_references": True, "phase_boundary": True,
            "no_direct_svg_or_coordinate_patch": True,
        },
        "errors": [],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--critique", required=True, type=Path)
    parser.add_argument("--bundle-manifest", required=True, type=Path)
    parser.add_argument("--protected-regions", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        critique = load_json_object(args.critique)
        manifest = load_json_object(args.bundle_manifest)
        protected = load_json_object(args.protected_regions)
        report = validate_critique(critique, manifest, protected, protected_path=args.protected_regions)
        write_artifact(args.output, report)
        print(args.output.resolve())
        return 0
    except VisualDesignV0Error as exc:
        print(f"Visual Design V0 validation error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
