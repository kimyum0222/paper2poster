#!/usr/bin/env python3
"""Build poster_assets.json by deterministic metadata copy.

The final visual source IDs come only from poster_spec.json. For those IDs,
asset metadata is copied exactly from semantic_representation.json and then
validated. No Agent-authored response is accepted by this builder.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module3.common import (  # noqa: E402
    DEFAULT_CONTENT_SCHEMA,
    DEFAULT_NARRATIVE_SCHEMA,
    DEFAULT_SPEC_SCHEMA,
    Module3Error,
    file_sha256,
    write_json_atomic,
)
from module3.validate_poster_assets import (  # noqa: E402
    DEFAULT_POSTER_ASSETS_SCHEMA,
    POSTER_ASSETS_SCHEMA_VERSION,
    PosterAssetsError,
    expected_asset_record,
    load_poster_asset_inputs,
    selected_visual_ids,
    semantic_visual_index,
    validate_poster_assets,
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def assemble(
    poster_spec: str | Path,
    *,
    output_path: str | Path | None = None,
    assets_schema_path: str | Path = DEFAULT_POSTER_ASSETS_SCHEMA,
    spec_schema_path: str | Path = DEFAULT_SPEC_SCHEMA,
    content_schema_path: str | Path = DEFAULT_CONTENT_SCHEMA,
    narrative_schema_path: str | Path = DEFAULT_NARRATIVE_SCHEMA,
    check_source: bool = True,
    check_assets: bool = True,
    generated_at: str | None = None,
    skill_version: str = "1.0.0",
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Assemble an immutable selected-asset registry and validation report."""
    spec_path = Path(poster_spec).expanduser().resolve()
    resolved_output = (
        Path(output_path).expanduser().resolve()
        if output_path is not None
        else spec_path.with_name("poster_assets.json")
    )
    if resolved_output.parent != spec_path.parent:
        raise PosterAssetsError(
            "poster_assets.json and poster_spec.json must share one directory"
        )
    spec, _, _, semantic, paths = load_poster_asset_inputs(
        spec_path,
        spec_schema_path=spec_schema_path,
        content_schema_path=content_schema_path,
        narrative_schema_path=narrative_schema_path,
        check_source=check_source,
        check_assets=check_assets,
    )
    selected_ids = selected_visual_ids(spec)
    visual_index = semantic_visual_index(semantic)
    assets: list[dict[str, Any]] = []
    for source_id in selected_ids:
        element = visual_index.get(source_id)
        if element is None:
            raise PosterAssetsError(
                f"Selected visual {source_id!r} is not a semantic "
                "Figure/Table source"
            )
        asset = expected_asset_record(element)
        if asset is None:
            raise PosterAssetsError(
                f"Selected visual {source_id!r} has no reusable local asset"
            )
        assets.append(asset)

    warnings: list[dict[str, Any]] = []
    if not check_source:
        warnings.append(
            {
                "code": "UPSTREAM_SOURCE_NOT_CHECKED",
                "message": (
                    "The semantic representation's Module 1 source files "
                    "were not revalidated"
                ),
                "source_ids": [],
            }
        )
    if not check_assets:
        warnings.append(
            {
                "code": "ASSET_FILES_NOT_CHECKED",
                "message": (
                    "Asset metadata was copied but local files, hashes, and "
                    "decoded dimensions were not revalidated"
                ),
                "source_ids": list(selected_ids),
            }
        )
    registry: dict[str, Any] = {
        "artifact_type": "paper2poster.poster_assets",
        "schema_version": POSTER_ASSETS_SCHEMA_VERSION,
        "document_id": spec["document_id"],
        "source": {
            "poster_spec_path": spec_path.name,
            "poster_spec_sha256": file_sha256(spec_path),
            "poster_spec_schema_version": spec["schema_version"],
            "semantic_representation_path": (
                paths["semantic_representation"].name
            ),
            "semantic_representation_sha256": file_sha256(
                paths["semantic_representation"]
            ),
            "semantic_schema_version": semantic["schema_version"],
        },
        "provenance": {
            "method": "deterministic_metadata_copy",
            "module": "poster_asset_handoff",
            "skill": "paper2poster",
            "skill_version": skill_version,
            "generated_at": generated_at or _utc_now(),
        },
        "assets": assets,
        "quality": {
            "status": "degraded" if warnings else "complete",
            "input_validation": {
                "poster_spec_valid": True,
                "semantic_valid": True,
                "source_hashes_checked": True,
                "asset_files_checked": bool(check_assets),
            },
            "coverage": {
                "selected_visual_count": len(selected_ids),
                "registered_asset_count": len(assets),
                "registered_visual_ratio": 1.0,
            },
            "warnings": warnings,
        },
    }
    report = validate_poster_assets(
        registry,
        poster_spec=spec,
        semantic=semantic,
        base_dir=resolved_output.parent,
        poster_spec_path=paths["poster_spec"],
        semantic_path=paths["semantic_representation"],
        check_assets=check_assets,
        schema_path=assets_schema_path,
    )
    if not report["valid"]:
        details = "\n".join(
            f"- {error['path']}: {error['message']}"
            for error in report["errors"][:20]
        )
        raise PosterAssetsError(
            f"Generated poster_assets.json is invalid:\n{details}"
        )
    return registry, report


def build_poster_assets(
    poster_spec: str | Path,
    *,
    output_path: str | Path | None = None,
    validation_report_path: str | Path | None = None,
    assets_schema_path: str | Path = DEFAULT_POSTER_ASSETS_SCHEMA,
    spec_schema_path: str | Path = DEFAULT_SPEC_SCHEMA,
    content_schema_path: str | Path = DEFAULT_CONTENT_SCHEMA,
    narrative_schema_path: str | Path = DEFAULT_NARRATIVE_SCHEMA,
    check_source: bool = True,
    check_assets: bool = True,
    skill_version: str = "1.0.0",
) -> tuple[dict[str, Any], dict[str, Any]]:
    spec_path = Path(poster_spec).expanduser().resolve()
    resolved_output = (
        Path(output_path).expanduser().resolve()
        if output_path is not None
        else spec_path.with_name("poster_assets.json")
    )
    report_path = (
        Path(validation_report_path).expanduser().resolve()
        if validation_report_path is not None
        else resolved_output.with_name(
            "poster_assets_validation_report.json"
        )
    )
    registry, report = assemble(
        spec_path,
        output_path=resolved_output,
        assets_schema_path=assets_schema_path,
        spec_schema_path=spec_schema_path,
        content_schema_path=content_schema_path,
        narrative_schema_path=narrative_schema_path,
        check_source=check_source,
        check_assets=check_assets,
        skill_version=skill_version,
    )
    write_json_atomic(resolved_output, registry)
    write_json_atomic(report_path, report)
    return registry, report


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Deterministically copy metadata for poster_spec-selected "
            "Figure/Table assets into poster_assets.json."
        )
    )
    parser.add_argument("poster_spec", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--validation-report", type=Path)
    parser.add_argument(
        "--assets-schema",
        type=Path,
        default=DEFAULT_POSTER_ASSETS_SCHEMA,
    )
    parser.add_argument(
        "--spec-schema",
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
    parser.add_argument("--skip-source", action="store_true")
    parser.add_argument("--skip-assets", action="store_true")
    parser.add_argument("--skill-version", default="1.0.0")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_argument_parser().parse_args(argv)
    spec_path = args.poster_spec.expanduser().resolve()
    output_path = (
        args.output.expanduser().resolve()
        if args.output is not None
        else spec_path.with_name("poster_assets.json")
    )
    report_path = (
        args.validation_report.expanduser().resolve()
        if args.validation_report is not None
        else output_path.with_name("poster_assets_validation_report.json")
    )
    try:
        registry, report = build_poster_assets(
            spec_path,
            output_path=output_path,
            validation_report_path=report_path,
            assets_schema_path=args.assets_schema,
            spec_schema_path=args.spec_schema,
            content_schema_path=args.content_schema,
            narrative_schema_path=args.narrative_schema,
            check_source=not args.skip_source,
            check_assets=not args.skip_assets,
            skill_version=args.skill_version,
        )
    except (Module3Error, OSError, ValueError) as exc:
        print(f"paper2poster poster assets build: {exc}", file=sys.stderr)
        return 2
    print(
        json.dumps(
            {
                "valid": report["valid"],
                "poster_assets_path": str(output_path),
                "selected_visual_count": len(registry["assets"]),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
