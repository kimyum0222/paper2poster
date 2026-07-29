#!/usr/bin/env python3
"""Validate the deterministic Module 3 visual-asset handoff.

Validation covers the closed JSON contract, the poster_spec/content/narrative/
semantic hash chain, exact selected-visual coverage, byte-for-byte copied
asset metadata, safe local paths, file hashes, and decoded image dimensions.
No Agent or model participates in this stage.
"""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
import json
from pathlib import Path
import sys
from typing import Any, cast


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module2.common import safe_local_path  # noqa: E402
from module3.common import (  # noqa: E402
    DEFAULT_CONTENT_SCHEMA,
    DEFAULT_NARRATIVE_SCHEMA,
    DEFAULT_SPEC_SCHEMA,
    Module3Error,
    file_sha256,
    load_json_object,
    load_validated_semantic,
    spec_schema,
    validation_errors,
    write_json_atomic,
)
from module3.validate_spec import (  # noqa: E402
    load_layout_inputs,
    validate_poster_spec,
)


MODULE3_ROOT = Path(__file__).resolve().parent
DEFAULT_POSTER_ASSETS_SCHEMA = (
    MODULE3_ROOT / "schemas" / "poster-assets.schema.json"
)
POSTER_ASSETS_SCHEMA_VERSION = "1.0.0"
ASPECT_RATIO_DECIMALS = 6


class PosterAssetsError(Module3Error):
    """Raised when the asset handoff cannot be resolved or validated."""


def poster_assets_schema(
    path: str | Path = DEFAULT_POSTER_ASSETS_SCHEMA,
) -> dict[str, Any]:
    return load_json_object(path)


def _error(
    errors: list[dict[str, str]],
    code: str,
    path: str,
    message: str,
) -> None:
    errors.append({"code": code, "path": path, "message": message})


def _format_errors(
    label: str,
    errors: Sequence[Mapping[str, Any]],
) -> str:
    details = "\n".join(
        f"- {error.get('path', '$')}: {error.get('message', 'invalid')}"
        for error in errors[:20]
    )
    if len(errors) > 20:
        details += f"\n- ... {len(errors) - 20} more error(s)"
    return f"{label}:\n{details}"


def _duplicates(values: Iterable[str]) -> tuple[str, ...]:
    counts = Counter(values)
    return tuple(sorted(value for value, count in counts.items() if count > 1))


def _linked_local_path(
    declaring_path: Path,
    declaration: Mapping[str, Any],
    field: str,
) -> Path:
    declared = declaration.get(field)
    if not isinstance(declared, str):
        raise PosterAssetsError(
            f"{declaring_path.name} does not declare {field}"
        )
    resolved = safe_local_path(declared, base_dir=declaring_path.parent)
    if resolved is None:
        raise PosterAssetsError(
            f"{declaring_path.name} declares an unsafe {field}"
        )
    return resolved


def _require_matching_file(
    *,
    declared_path: Any,
    declared_sha256: Any,
    resolved_path: Path,
    label: str,
) -> None:
    if declared_path != resolved_path.name:
        raise PosterAssetsError(
            f"{label} path mismatch: expected {resolved_path.name!r}, "
            f"got {declared_path!r}"
        )
    actual_hash = file_sha256(resolved_path)
    if declared_sha256 != actual_hash:
        raise PosterAssetsError(
            f"{label} hash mismatch: expected {actual_hash}"
        )


def load_poster_asset_inputs(
    poster_spec: str | Path,
    *,
    spec_schema_path: str | Path = DEFAULT_SPEC_SCHEMA,
    content_schema_path: str | Path = DEFAULT_CONTENT_SCHEMA,
    narrative_schema_path: str | Path = DEFAULT_NARRATIVE_SCHEMA,
    check_source: bool = True,
    check_assets: bool = True,
) -> tuple[
    dict[str, Any],
    dict[str, Any],
    dict[str, Any],
    dict[str, Any],
    dict[str, Path],
]:
    """Resolve and validate the complete local lineage for poster assets."""
    spec_path = Path(poster_spec).expanduser().resolve()
    spec = load_json_object(spec_path)
    schema_errors = validation_errors(spec, spec_schema(spec_schema_path))
    if schema_errors:
        raise PosterAssetsError(
            _format_errors("Invalid poster_spec.json", schema_errors)
        )

    spec_source = cast(Mapping[str, Any], spec["source"])
    content_path = _linked_local_path(
        spec_path,
        spec_source,
        "poster_content_path",
    )
    content, narrative, input_report = load_layout_inputs(
        content_path,
        content_schema_path=content_schema_path,
        narrative_schema_path=narrative_schema_path,
    )
    narrative_path = Path(
        cast(str, input_report["poster_narrative_path"])
    ).expanduser().resolve()
    spec_report = validate_poster_spec(
        spec,
        content=content,
        narrative=narrative,
        content_path=content_path,
        narrative_path=narrative_path,
        schema=spec_schema(spec_schema_path),
    )
    if not spec_report["valid"]:
        raise PosterAssetsError(
            _format_errors(
                "Invalid poster specification linkage",
                spec_report["errors"],
            )
        )

    content_source = cast(Mapping[str, Any], content["source"])
    semantic_path = _linked_local_path(
        content_path,
        content_source,
        "semantic_representation_path",
    )
    semantic, _ = load_validated_semantic(
        semantic_path,
        check_source=check_source,
        # Selected asset files are checked below against poster_spec. Avoid
        # making unrelated, unselected semantic visuals part of this gate.
        check_assets=False,
    )
    _require_matching_file(
        declared_path=content_source["semantic_representation_path"],
        declared_sha256=content_source["semantic_representation_sha256"],
        resolved_path=semantic_path,
        label="semantic representation",
    )
    if content_source["semantic_schema_version"] != semantic["schema_version"]:
        raise PosterAssetsError(
            "semantic representation schema version mismatch"
        )

    document_ids = {
        cast(str, artifact["document_id"])
        for artifact in (spec, content, narrative, semantic)
    }
    if len(document_ids) != 1:
        raise PosterAssetsError(
            "poster_spec, poster_content, poster_narrative, and "
            "semantic_representation document_id values differ"
        )
    if semantic_path.parent != spec_path.parent:
        raise PosterAssetsError(
            "poster_spec.json and semantic_representation.json must share "
            "one directory so copied asset paths preserve their meaning"
        )
    return spec, content, narrative, semantic, {
        "poster_spec": spec_path,
        "poster_content": content_path,
        "poster_narrative": narrative_path,
        "semantic_representation": semantic_path,
    }


def selected_visual_ids(poster_spec: Mapping[str, Any]) -> list[str]:
    """Return the final selected visual IDs in poster_spec order."""
    return [
        cast(str, visual["source_id"])
        for visual in cast(
            list[Mapping[str, Any]],
            poster_spec["visual_elements"],
        )
    ]


def semantic_visual_index(
    semantic: Mapping[str, Any],
) -> dict[str, Mapping[str, Any]]:
    return {
        cast(str, element["source_id"]): element
        for element in cast(
            list[Mapping[str, Any]],
            semantic["content_elements"],
        )
        if element["source_type"] in {"figure", "table"}
    }


def expected_asset_record(
    element: Mapping[str, Any],
) -> dict[str, Any] | None:
    payload = cast(Mapping[str, Any], element["source_payload"])
    raw_asset = payload.get("asset")
    if not isinstance(raw_asset, Mapping):
        return None
    width = int(raw_asset["width_px"])
    height = int(raw_asset["height_px"])
    return {
        "source_id": element["source_id"],
        "asset_type": element["source_type"],
        "path": raw_asset["path"],
        "media_type": raw_asset["media_type"],
        "sha256": raw_asset["sha256"],
        "width_px": width,
        "height_px": height,
        "aspect_ratio": round(
            width / height,
            ASPECT_RATIO_DECIMALS,
        ),
    }


def _decoded_dimensions(path: Path) -> tuple[int, int]:
    try:
        import fitz

        pixmap = fitz.Pixmap(str(path))
    except Exception as exc:
        raise PosterAssetsError(
            f"Cannot decode image asset {path}: {exc}"
        ) from exc
    return pixmap.width, pixmap.height


def validate_poster_assets(
    poster_assets: Any,
    *,
    poster_spec: Mapping[str, Any],
    semantic: Mapping[str, Any],
    base_dir: str | Path,
    poster_spec_path: str | Path | None = None,
    semantic_path: str | Path | None = None,
    check_assets: bool = True,
    schema_path: str | Path = DEFAULT_POSTER_ASSETS_SCHEMA,
) -> dict[str, Any]:
    """Validate schema, lineage, exact metadata copy, and local asset files."""
    errors = validation_errors(
        poster_assets,
        poster_assets_schema(schema_path),
    )
    warnings: list[dict[str, Any]] = []
    if errors or not isinstance(poster_assets, Mapping):
        return {
            "valid": False,
            "schema_version": (
                poster_assets.get("schema_version")
                if isinstance(poster_assets, Mapping)
                else None
            ),
            "document_id": (
                poster_assets.get("document_id")
                if isinstance(poster_assets, Mapping)
                else None
            ),
            "source_hashes_checked": False,
            "asset_files_checked": False,
            "errors": errors,
            "warnings": warnings,
        }

    registry = cast(Mapping[str, Any], poster_assets)
    if registry["document_id"] != poster_spec["document_id"]:
        _error(
            errors,
            "DOCUMENT_ID_MISMATCH",
            "$.document_id",
            f"expected {poster_spec['document_id']}",
        )
    if registry["document_id"] != semantic["document_id"]:
        _error(
            errors,
            "SEMANTIC_DOCUMENT_ID_MISMATCH",
            "$.document_id",
            f"expected {semantic['document_id']}",
        )

    source_hashes_checked = False
    source = cast(Mapping[str, Any], registry["source"])
    if poster_spec_path is not None and semantic_path is not None:
        resolved_spec = Path(poster_spec_path).expanduser().resolve()
        resolved_semantic = Path(semantic_path).expanduser().resolve()
        source_hashes_checked = True
        for path, path_field, hash_field, version_field, artifact in (
            (
                resolved_spec,
                "poster_spec_path",
                "poster_spec_sha256",
                "poster_spec_schema_version",
                poster_spec,
            ),
            (
                resolved_semantic,
                "semantic_representation_path",
                "semantic_representation_sha256",
                "semantic_schema_version",
                semantic,
            ),
        ):
            if source[path_field] != path.name:
                _error(
                    errors,
                    "SOURCE_PATH_MISMATCH",
                    f"$.source.{path_field}",
                    f"expected {path.name}",
                )
            expected_hash = file_sha256(path)
            if source[hash_field] != expected_hash:
                _error(
                    errors,
                    "SOURCE_HASH_MISMATCH",
                    f"$.source.{hash_field}",
                    f"expected {expected_hash}",
                )
            if source[version_field] != artifact["schema_version"]:
                _error(
                    errors,
                    "SOURCE_SCHEMA_VERSION_MISMATCH",
                    f"$.source.{version_field}",
                    f"expected {artifact['schema_version']}",
                )

    selected_ids = selected_visual_ids(poster_spec)
    for duplicate in _duplicates(selected_ids):
        _error(
            errors,
            "DUPLICATE_SELECTED_VISUAL",
            "$.poster_spec.visual_elements",
            duplicate,
        )
    assets = cast(list[Mapping[str, Any]], registry["assets"])
    registered_ids = [cast(str, asset["source_id"]) for asset in assets]
    for duplicate in _duplicates(registered_ids):
        _error(
            errors,
            "DUPLICATE_REGISTERED_ASSET",
            "$.assets",
            duplicate,
        )
    if registered_ids != selected_ids:
        _error(
            errors,
            "SELECTED_ASSET_COVERAGE_MISMATCH",
            "$.assets",
            f"expected {selected_ids}, got {registered_ids}",
        )

    visual_index = semantic_visual_index(semantic)
    resolved_base = Path(base_dir).expanduser().resolve()
    checked_file_count = 0
    for index, asset in enumerate(assets):
        source_id = cast(str, asset["source_id"])
        element = visual_index.get(source_id)
        if element is None:
            _error(
                errors,
                "UNKNOWN_SEMANTIC_VISUAL",
                f"$.assets[{index}].source_id",
                source_id,
            )
            continue
        expected = expected_asset_record(element)
        if expected is None:
            _error(
                errors,
                "MISSING_SEMANTIC_ASSET",
                f"$.assets[{index}]",
                f"{source_id} has no reusable local asset",
            )
            continue
        for field, expected_value in expected.items():
            actual = asset[field]
            if actual != expected_value:
                _error(
                    errors,
                    "ASSET_METADATA_MISMATCH",
                    f"$.assets[{index}].{field}",
                    f"expected {expected_value!r}, got {actual!r}",
                )

        expected_type = (
            "figure" if source_id.startswith("fig-") else "table"
        )
        if asset["asset_type"] != expected_type:
            _error(
                errors,
                "ASSET_TYPE_MISMATCH",
                f"$.assets[{index}].asset_type",
                f"expected {expected_type}",
            )
        local_path = safe_local_path(
            cast(str, asset["path"]),
            base_dir=resolved_base,
        )
        if local_path is None:
            _error(
                errors,
                "UNSAFE_ASSET_PATH",
                f"$.assets[{index}].path",
                cast(str, asset["path"]),
            )
            continue
        if not check_assets:
            continue
        if not local_path.is_file():
            _error(
                errors,
                "MISSING_ASSET_FILE",
                f"$.assets[{index}].path",
                cast(str, asset["path"]),
            )
            continue
        checked_file_count += 1
        actual_hash = file_sha256(local_path)
        if actual_hash != asset["sha256"]:
            _error(
                errors,
                "ASSET_FILE_HASH_MISMATCH",
                f"$.assets[{index}].sha256",
                f"expected {actual_hash}",
            )
        try:
            dimensions = _decoded_dimensions(local_path)
        except PosterAssetsError as exc:
            _error(
                errors,
                "ASSET_IMAGE_INVALID",
                f"$.assets[{index}]",
                str(exc),
            )
        else:
            declared_dimensions = (
                int(asset["width_px"]),
                int(asset["height_px"]),
            )
            if dimensions != declared_dimensions:
                _error(
                    errors,
                    "ASSET_FILE_DIMENSION_MISMATCH",
                    f"$.assets[{index}]",
                    f"decoded {dimensions}, declared {declared_dimensions}",
                )

    expected_ratio = (
        1.0
        if not selected_ids
        else round(len(registered_ids) / len(selected_ids), 6)
    )
    quality = cast(Mapping[str, Any], registry["quality"])
    coverage = cast(Mapping[str, Any], quality["coverage"])
    expected_coverage = {
        "selected_visual_count": len(selected_ids),
        "registered_asset_count": len(registered_ids),
        "registered_visual_ratio": expected_ratio,
    }
    for field, expected_value in expected_coverage.items():
        if coverage[field] != expected_value:
            _error(
                errors,
                "COVERAGE_MISMATCH",
                f"$.quality.coverage.{field}",
                f"expected {expected_value}",
            )
    expected_status = (
        "degraded" if quality["warnings"] else "complete"
    )
    if quality["status"] != expected_status:
        _error(
            errors,
            "QUALITY_STATUS_MISMATCH",
            "$.quality.status",
            f"expected {expected_status}",
        )
    warnings.extend(cast(list[dict[str, Any]], quality["warnings"]))
    return {
        "valid": not errors,
        "schema_version": registry["schema_version"],
        "document_id": registry["document_id"],
        "source_hashes_checked": source_hashes_checked,
        "asset_files_checked": check_assets,
        "checked_asset_file_count": checked_file_count,
        "selected_visual_count": len(selected_ids),
        "registered_asset_count": len(registered_ids),
        "errors": errors,
        "warnings": warnings,
    }


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Validate poster_assets.json against its declared poster_spec and "
            "semantic source without calling a model or renderer."
        )
    )
    parser.add_argument("poster_assets", type=Path)
    parser.add_argument("--poster-spec", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument(
        "--schema",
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
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_argument_parser().parse_args(argv)
    assets_path = args.poster_assets.expanduser().resolve()
    report_path = (
        args.output.expanduser().resolve()
        if args.output is not None
        else assets_path.with_name("poster_assets_validation_report.json")
    )
    try:
        registry = load_json_object(assets_path)
        schema_errors = validation_errors(
            registry,
            poster_assets_schema(args.schema),
        )
        if schema_errors:
            report = {
                "valid": False,
                "schema_version": registry.get("schema_version"),
                "document_id": registry.get("document_id"),
                "source_hashes_checked": False,
                "asset_files_checked": False,
                "errors": schema_errors,
                "warnings": [],
            }
            write_json_atomic(report_path, report)
            print(str(report_path))
            return 1
        declared_spec = _linked_local_path(
            assets_path,
            cast(Mapping[str, Any], registry["source"]),
            "poster_spec_path",
        )
        spec_path = (
            args.poster_spec.expanduser().resolve()
            if args.poster_spec is not None
            else declared_spec
        )
        if spec_path != declared_spec:
            raise PosterAssetsError(
                f"poster spec path mismatch: declared {declared_spec}, "
                f"received {spec_path}"
            )
        spec, _, _, semantic, paths = load_poster_asset_inputs(
            spec_path,
            spec_schema_path=args.spec_schema,
            content_schema_path=args.content_schema,
            narrative_schema_path=args.narrative_schema,
            check_source=not args.skip_source,
            check_assets=not args.skip_assets,
        )
        report = validate_poster_assets(
            registry,
            poster_spec=spec,
            semantic=semantic,
            base_dir=assets_path.parent,
            poster_spec_path=paths["poster_spec"],
            semantic_path=paths["semantic_representation"],
            check_assets=not args.skip_assets,
            schema_path=args.schema,
        )
        write_json_atomic(report_path, report)
    except (KeyError, Module3Error, OSError, ValueError) as exc:
        print(f"paper2poster poster assets validation: {exc}", file=sys.stderr)
        return 2
    print(str(report_path))
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
