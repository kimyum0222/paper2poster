"""Deterministic rich-content coverage reporting."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .common import COVERAGE_SCHEMA_VERSION, file_sha256


def build_coverage_report(
    content: Mapping[str, Any],
    narrative: Mapping[str, Any],
    *,
    content_path: str | Path,
    validation_report: Mapping[str, Any],
) -> dict[str, Any]:
    blocks = [
        block
        for section in content["sections"]
        for block in section["content_blocks"]
    ]
    available = [
        item["content_role"]
        for item in narrative["content_capabilities"]
        if item["availability"] != "unavailable"
    ]
    covered = sorted({block["content_role"] for block in blocks})
    omissions_by_role = {
        item["content_role"]: item for item in content["omissions"]
    }
    omitted: list[dict[str, Any]] = []
    for capability in narrative["content_capabilities"]:
        role = capability["content_role"]
        if role in covered:
            continue
        declared = omissions_by_role.get(role)
        omitted.append(
            {
                "content_role": role,
                "availability": capability["availability"],
                "reason": (
                    declared["reason"] if declared else capability["reason"]
                ),
                "source_ids": (
                    declared["source_ids"]
                    if declared
                    else capability["source_ids"]
                ),
            }
        )
    warnings = [
        warning
        for warning in validation_report.get("warnings", [])
        if warning.get("code") == "HIGH_TEXT_SIMILARITY"
    ]
    grounded = sum(bool(block["source_ids"]) for block in blocks)
    path = Path(content_path).resolve()
    return {
        "artifact_type": "paper2poster.flow_rich_content_coverage_report",
        "schema_version": COVERAGE_SCHEMA_VERSION,
        "document_id": content["document_id"],
        "source": {
            "poster_content_path": path.name,
            "poster_content_sha256": file_sha256(path),
            "poster_content_schema_version": content["schema_version"],
        },
        "available_content_roles": sorted(available),
        "covered_content_roles": covered,
        "omitted_content_roles": omitted,
        "primary_owners": dict(validation_report.get("primary_owners", {})),
        "duplicate_warnings": warnings,
        "grounded_block_ratio": round(grounded / len(blocks), 6) if blocks else 1.0,
        "valid": bool(validation_report.get("valid")),
    }


__all__ = ["build_coverage_report"]
