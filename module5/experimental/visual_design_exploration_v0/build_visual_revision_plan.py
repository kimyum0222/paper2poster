"""Translate human-selected supported mockup features into finite contract actions."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Mapping

from module3.common import load_json_object

from .common import (
    ACTION_ROUTES,
    PROFILE_ID,
    SCHEMA_VERSION,
    VisualDesignV0Error,
    component_catalog,
    file_sha256,
    reject_direct_patches,
    validate_schema,
    verify_bundle_manifest,
    write_artifact,
)
from .validate_mockup_selection import validate_selection


def build_revision_plan(
    selection: Mapping[str, Any],
    request: Mapping[str, Any],
    brief: Mapping[str, Any],
    manifest: Mapping[str, Any],
    protected: Mapping[str, Any],
    *,
    selection_path: Path,
    request_path: Path,
    protected_path: Path,
) -> dict[str, Any]:
    validate_schema(selection, "mockup-selection.schema.json")
    validate_schema(brief, "visual-design-brief.schema.json")
    verify_bundle_manifest(manifest)
    validate_selection(
        selection, request, manifest, protected,
        selection_path=selection_path, request_path=request_path,
    )
    if selection["source_bundle_sha256"] != manifest["source_bundle_sha256"] or brief["source_bundle_sha256"] != manifest["source_bundle_sha256"]:
        raise VisualDesignV0Error("Revision-plan input source bundle mismatch")
    chosen = selection["selection"]
    if chosen["selected_candidate_id"] is None or chosen["selected_by"] != "human" or not chosen["human_reviewed"]:
        raise VisualDesignV0Error("A human-selected mockup candidate is required")
    catalog = component_catalog(protected)
    actions = []
    unsupported = []
    for feature in chosen["adopted_features"]:
        reject_direct_patches(feature)
        if any(identifier not in catalog for identifier in feature["component_references"]):
            raise VisualDesignV0Error(f"Unknown component in adopted feature {feature['feature_id']}")
        if not feature["supported_by_contract"]:
            unsupported.append(feature["feature_id"])
            continue
        action = feature["action"]
        actions.append({
            "action_id": f"action-{len(actions) + 1:03d}",
            "action": action,
            "route_to": ACTION_ROUTES[action],
            "target_components": feature["component_references"],
            "parameter_intent": feature["description"],
            "supported": True,
            "requires_regeneration": True,
        })
    unsupported.extend(
        feature["feature_id"] for feature in chosen["rejected_features"] if not feature["supported_by_contract"]
    )
    result = {
        "artifact_type": "paper2poster.experimental.visual_revision_plan",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE_ID,
        "document_id": manifest["document_id"],
        "source_bundle_sha256": manifest["source_bundle_sha256"],
        "mockup_selection_sha256": file_sha256(selection_path),
        "protected_regions_sha256": file_sha256(protected_path),
        "actions": actions,
        "unsupported_mockup_features": list(dict.fromkeys(unsupported)),
        "protected_hashes": {
            "content_sha256": manifest["locked_inputs"]["content_sha256"],
            "asset_hashes": [item["sha256"] for item in manifest["locked_inputs"]["asset_hashes"]],
            "source_bundle_sha256": manifest["source_bundle_sha256"],
        },
        "execution": {
            "authorized": False, "svg_direct_edit_allowed": False,
            "requires_contract_regeneration": True, "refinement_loop_started": False,
        },
        "rollback": {
            "baseline_id": "react-visual-design-baseline-v0",
            "restore_by_hash_locked_regeneration": True,
        },
    }
    reject_direct_patches(result)
    validate_schema(result, "visual-revision-plan.schema.json")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selection", required=True, type=Path)
    parser.add_argument("--mockup-request", required=True, type=Path)
    parser.add_argument("--design-brief", required=True, type=Path)
    parser.add_argument("--bundle-manifest", required=True, type=Path)
    parser.add_argument("--protected-regions", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        result = build_revision_plan(
            load_json_object(args.selection), load_json_object(args.mockup_request),
            load_json_object(args.design_brief),
            load_json_object(args.bundle_manifest), load_json_object(args.protected_regions),
            selection_path=args.selection, request_path=args.mockup_request,
            protected_path=args.protected_regions,
        )
        write_artifact(args.output, result)
        print(args.output.resolve())
        return 0
    except VisualDesignV0Error as exc:
        print(f"Visual Design V0 error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
