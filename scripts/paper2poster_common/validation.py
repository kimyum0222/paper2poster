"""Schema and cross-reference validation for final representations."""

from __future__ import annotations

import json
from pathlib import Path, PurePosixPath
from typing import Any

from .identity import file_sha256


class RepresentationValidationError(RuntimeError):
    """Raised when the validator itself cannot load its inputs."""


def _json_path(error) -> str:
    return "$" + "".join(
        f"[{part}]" if isinstance(part, int) else f".{part}"
        for part in error.absolute_path
    )


def _valid_bbox(
    bbox: Any,
    *,
    width: float,
    height: float,
) -> bool:
    return (
        isinstance(bbox, list)
        and len(bbox) == 4
        and all(isinstance(value, (int, float)) for value in bbox)
        and 0 <= bbox[0] < bbox[2] <= width + 0.01
        and 0 <= bbox[1] < bbox[3] <= height + 0.01
    )


def _asset_path(
    value: str,
    *,
    base_dir: Path,
) -> Path | None:
    portable = PurePosixPath(value)
    if portable.is_absolute() or ".." in portable.parts:
        return None
    candidate = (base_dir / Path(*portable.parts)).resolve()
    try:
        candidate.relative_to(base_dir.resolve())
    except ValueError:
        return None
    return candidate


def validate_representation(
    representation: dict[str, Any],
    *,
    schema: dict[str, Any],
    base_dir: str | Path,
    check_assets: bool = True,
) -> dict[str, Any]:
    """Return a machine-readable validation report."""
    try:
        from jsonschema import Draft202012Validator
    except ImportError as exc:
        raise RepresentationValidationError(
            "jsonschema is not installed. Install requirements.txt."
        ) from exc

    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    validator = Draft202012Validator(schema)
    for error in sorted(
        validator.iter_errors(representation),
        key=lambda item: list(item.absolute_path),
    ):
        errors.append(
            {
                "code": "JSON_SCHEMA",
                "path": _json_path(error),
                "message": error.message,
            }
        )

    if errors:
        return {
            "valid": False,
            "schema_version": representation.get("schema_version"),
            "errors": errors,
            "warnings": warnings,
        }

    source = representation["source"]
    if representation["document_id"] != f"sha256:{source['sha256']}":
        errors.append(
            {
                "code": "DOCUMENT_ID_MISMATCH",
                "path": "$.document_id",
                "message": "document_id must be derived from source.sha256",
            }
        )

    pages = representation["layout"]["pages"]
    expected_pages = list(range(len(pages)))
    actual_pages = [page["page"] for page in pages]
    if actual_pages != expected_pages:
        errors.append(
            {
                "code": "PAGE_SEQUENCE",
                "path": "$.layout.pages",
                "message": "page indexes must be contiguous and zero-based",
            }
        )
    if not (
        source["page_count"]
        == representation["metadata"]["page_count"]
        == len(pages)
    ):
        errors.append(
            {
                "code": "PAGE_COUNT_MISMATCH",
                "path": "$.source.page_count",
                "message": "source, metadata, and layout page counts differ",
            }
        )

    element_ids: set[str] = set()
    element_by_id: dict[str, dict[str, Any]] = {}
    for page in pages:
        page_orders = [
            element["reading_order"] for element in page["elements"]
        ]
        if sorted(page_orders) != list(range(len(page_orders))):
            errors.append(
                {
                    "code": "READING_ORDER",
                    "path": f"$.layout.pages[{page['page']}].elements",
                    "message": "reading_order values must be contiguous",
                }
            )
        for element in page["elements"]:
            if element["id"] in element_ids:
                errors.append(
                    {
                        "code": "DUPLICATE_LAYOUT_ID",
                        "path": f"$.layout.pages[{page['page']}].elements",
                        "message": f"duplicate element id {element['id']}",
                    }
                )
            element_ids.add(element["id"])
            element_by_id[element["id"]] = element
            if not _valid_bbox(
                element["bbox"],
                width=page["width"],
                height=page["height"],
            ):
                errors.append(
                    {
                        "code": "BBOX_OUT_OF_PAGE",
                        "path": f"$.layout.pages[{page['page']}].elements",
                        "message": f"invalid bbox for {element['id']}",
                    }
                )

    section_ids: set[str] = set()
    paragraph_ids: set[str] = set()
    for section in representation["sections"]:
        if section["id"] in section_ids:
            errors.append(
                {
                    "code": "DUPLICATE_SECTION_ID",
                    "path": "$.sections",
                    "message": section["id"],
                }
            )
        if (
            section["parent_id"] is not None
            and section["parent_id"] not in section_ids
        ):
            errors.append(
                {
                    "code": "INVALID_SECTION_PARENT",
                    "path": f"$.sections[{section['id']}].parent_id",
                    "message": "parent must refer to an earlier section",
                }
            )
        section_ids.add(section["id"])
        heading_id = section.get("heading_layout_element_id")
        if isinstance(heading_id, str) and heading_id not in element_ids:
            errors.append(
                {
                    "code": "MISSING_HEADING_LAYOUT_REF",
                    "path": f"$.sections[{section['id']}]",
                    "message": heading_id,
                }
            )
        for paragraph in section["paragraphs"]:
            if paragraph["id"] in paragraph_ids:
                errors.append(
                    {
                        "code": "DUPLICATE_PARAGRAPH_ID",
                        "path": "$.sections",
                        "message": paragraph["id"],
                    }
                )
            paragraph_ids.add(paragraph["id"])
            for element_id in paragraph["layout_element_ids"]:
                if element_id not in element_ids:
                    errors.append(
                        {
                            "code": "MISSING_PARAGRAPH_LAYOUT_REF",
                            "path": f"$.sections[{section['id']}]",
                            "message": element_id,
                        }
                    )

    base_path = Path(base_dir).expanduser().resolve()
    asset_ids: set[str] = set()
    for kind, values, expected_type in (
        ("figures", representation["figures"], "figure"),
        ("tables", representation["tables"], "table"),
    ):
        for index, value in enumerate(values):
            asset_id = value["asset_id"]
            if asset_id in asset_ids:
                errors.append(
                    {
                        "code": "DUPLICATE_ASSET_ID",
                        "path": f"$.{kind}[{index}]",
                        "message": asset_id,
                    }
                )
            asset_ids.add(asset_id)
            layout_id = value["layout_element_id"]
            layout_element = element_by_id.get(layout_id)
            if (
                layout_element is None
                or layout_element.get("type") != expected_type
                or layout_element.get("ref_id") != asset_id
            ):
                errors.append(
                    {
                        "code": "INVALID_ASSET_LAYOUT_REF",
                        "path": f"$.{kind}[{index}].layout_element_id",
                        "message": layout_id,
                    }
                )

            asset = value["asset"]
            path = _asset_path(asset["path"], base_dir=base_path)
            if path is None:
                errors.append(
                    {
                        "code": "UNSAFE_ASSET_PATH",
                        "path": f"$.{kind}[{index}].asset.path",
                        "message": asset["path"],
                    }
                )
                continue
            if not check_assets:
                continue
            if not path.is_file():
                errors.append(
                    {
                        "code": "MISSING_ASSET",
                        "path": f"$.{kind}[{index}].asset.path",
                        "message": asset["path"],
                    }
                )
                continue
            if file_sha256(path) != asset["sha256"]:
                errors.append(
                    {
                        "code": "ASSET_HASH_MISMATCH",
                        "path": f"$.{kind}[{index}].asset.sha256",
                        "message": asset["path"],
                    }
                )
            try:
                import fitz

                pixmap = fitz.Pixmap(str(path))
                dimensions = (pixmap.width, pixmap.height)
            except Exception as exc:
                errors.append(
                    {
                        "code": "ASSET_IMAGE_INVALID",
                        "path": f"$.{kind}[{index}].asset",
                        "message": str(exc),
                    }
                )
            else:
                if dimensions != (
                    asset["width_px"],
                    asset["height_px"],
                ):
                    errors.append(
                        {
                            "code": "ASSET_DIMENSION_MISMATCH",
                            "path": f"$.{kind}[{index}].asset",
                            "message": asset["path"],
                        }
                    )

    counts = representation["fusion"]["counts"]
    expected_counts = {
        "pages": len(pages),
        "sections": len(representation["sections"]),
        "figures": len(representation["figures"]),
        "tables": len(representation["tables"]),
    }
    if counts != expected_counts:
        errors.append(
            {
                "code": "FUSION_COUNT_MISMATCH",
                "path": "$.fusion.counts",
                "message": f"expected {expected_counts}",
            }
        )

    if representation["metadata"]["pdf_type"] != "digital":
        warnings.append(
            {
                "code": "NON_DIGITAL_PDF",
                "message": representation["metadata"]["pdf_type"],
            }
        )
    warnings.extend(representation["fusion"]["warnings"])
    return {
        "valid": not errors,
        "schema_version": representation["schema_version"],
        "document_id": representation["document_id"],
        "counts": expected_counts,
        "assets_checked": check_assets,
        "errors": errors,
        "warnings": warnings,
    }


def load_json_object(path: str | Path) -> dict[str, Any]:
    source = Path(path).expanduser().resolve()
    try:
        value = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RepresentationValidationError(
            f"Cannot read JSON '{source}': {exc}"
        ) from exc
    if not isinstance(value, dict):
        raise RepresentationValidationError(
            f"JSON root must be an object: {source}"
        )
    return value
