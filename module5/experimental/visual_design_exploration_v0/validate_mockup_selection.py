"""Validate human mockup selection without promoting any mockup to a poster."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Mapping

from module3.common import load_json_object

from .common import (
    PROFILE_ID,
    SCHEMA_VERSION,
    VisualDesignV0Error,
    component_catalog,
    file_sha256,
    read_png,
    relative_path,
    reject_direct_patches,
    validate_schema,
    verify_bundle_manifest,
    write_artifact,
)


def validate_selection(
    selection: Mapping[str, Any],
    request: Mapping[str, Any],
    manifest: Mapping[str, Any],
    protected: Mapping[str, Any],
    *,
    selection_path: Path,
    request_path: Path,
) -> dict[str, Any]:
    validate_schema(selection, "mockup-selection.schema.json")
    validate_schema(request, "mockup-request.schema.json")
    verify_bundle_manifest(manifest)
    if selection["source_bundle_sha256"] != manifest["source_bundle_sha256"]:
        raise VisualDesignV0Error("Mockup selection source bundle mismatch")
    if selection["mockup_request_sha256"] != file_sha256(request_path):
        raise VisualDesignV0Error("Mockup request hash mismatch")
    if selection["final_artifact_eligible"] is not False:
        raise VisualDesignV0Error("A mockup cannot become a final artifact")
    request_ids = {item["request_id"] for item in request["requests"]}
    candidate_ids = set()
    for candidate in selection["candidates"]:
        if candidate["request_id"] not in request_ids:
            raise VisualDesignV0Error(f"Unknown mockup request: {candidate['request_id']}")
        candidate_path = (selection_path.parent / candidate["path"]).resolve()
        relative_path(candidate_path)
        if not candidate_path.is_file():
            raise VisualDesignV0Error(f"Mockup candidate is missing: {candidate_path}")
        if file_sha256(candidate_path) != candidate["sha256"]:
            raise VisualDesignV0Error(f"Mockup candidate hash mismatch: {candidate['candidate_id']}")
        dimensions = read_png(candidate_path)
        if (dimensions["width_px"], dimensions["height_px"]) != (candidate["width_px"], candidate["height_px"]):
            raise VisualDesignV0Error(f"Mockup candidate dimensions mismatch: {candidate['candidate_id']}")
        candidate_ids.add(candidate["candidate_id"])
    chosen = selection["selection"]
    if chosen["selected_candidate_id"] is not None:
        if chosen["selected_candidate_id"] not in candidate_ids:
            raise VisualDesignV0Error("Selected candidate is unknown")
        if chosen["selected_by"] != "human" or chosen["human_reviewed"] is not True:
            raise VisualDesignV0Error("Mockup selection must be explicitly human-reviewed")
    elif chosen["selected_by"] != "none" or chosen["human_reviewed"] is not False:
        raise VisualDesignV0Error("An empty selection must use selected_by=none")
    catalog = component_catalog(protected)
    for feature in chosen["adopted_features"] + chosen["rejected_features"]:
        unknown = [identifier for identifier in feature["component_references"] if identifier not in catalog]
        if unknown:
            raise VisualDesignV0Error(f"Unknown feature component references: {unknown}")
    reject_direct_patches(selection)
    return {
        "artifact_type": "paper2poster.experimental.mockup_selection_validation_report",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE_ID,
        "document_id": selection["document_id"],
        "status": "passed", "valid": True,
        "checks": {"schema": True, "hash_lineage": True, "candidate_files": True, "human_selection": True, "component_references": True, "mockup_not_final": True, "no_direct_patch": True},
        "errors": [],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selection", required=True, type=Path)
    parser.add_argument("--mockup-request", required=True, type=Path)
    parser.add_argument("--bundle-manifest", required=True, type=Path)
    parser.add_argument("--protected-regions", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        report = validate_selection(
            load_json_object(args.selection), load_json_object(args.mockup_request),
            load_json_object(args.bundle_manifest), load_json_object(args.protected_regions),
            selection_path=args.selection, request_path=args.mockup_request,
        )
        write_artifact(args.output, report)
        print(args.output.resolve())
        return 0
    except VisualDesignV0Error as exc:
        print(f"Visual Design V0 validation error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
