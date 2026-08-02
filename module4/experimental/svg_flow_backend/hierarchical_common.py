"""Shared deterministic contracts for hierarchical SVG Flow Phase 2."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Mapping

from .models import SVGFlowError
from .template_parser import parse_template


PACKAGE_ROOT = Path(__file__).resolve().parent
SCHEMA_ROOT = PACKAGE_ROOT / "schemas"
PROFILE = "svg_flow_hierarchical"
SELECTION_VERSION = "2.0.0"
ASSIGNMENT_VERSION = "4.0.0"
FITTED_VERSION = "3.0.0"
TOKEN_VERSION = "2.0.0"
MEASUREMENT_VERSION = "2.0.0"
LAYOUT_VERSION = "3.0.0"
TEXT_LAYOUT_VERSION = "3.0.0"
REPORT_VERSION = "1.0.0"
EPSILON = 0.01


class HierarchicalPhase2Error(SVGFlowError):
    """Raised when the Phase 2 immutable input or feasibility gate fails."""


def load_json(path: str | Path) -> dict[str, Any]:
    resolved = Path(path).expanduser().resolve()
    try:
        value = json.loads(resolved.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise HierarchicalPhase2Error(f"Cannot load JSON {resolved}: {exc}") from exc
    if not isinstance(value, dict):
        raise HierarchicalPhase2Error(f"Expected a JSON object: {resolved}")
    return value


def write_json(path: str | Path, value: Any) -> None:
    target = Path(path).expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f".{target.name}.tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(target)


def file_sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).expanduser().resolve().open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_sha256(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def relative_path(path: Path, base: Path) -> str:
    return Path(os.path.relpath(path.resolve(), base.resolve())).as_posix()


def source_record(path: Path, value: Mapping[str, Any], *, base: Path) -> dict[str, Any]:
    return {"path": relative_path(path, base), "sha256": file_sha256(path), "schema_version": value.get("schema_version"), "document_id": value.get("document_id"), "artifact_type": value.get("artifact_type")}


def schema_errors(value: Any, schema_name: str) -> list[dict[str, Any]]:
    try:
        from jsonschema import Draft202012Validator
    except ImportError as exc:  # pragma: no cover
        raise HierarchicalPhase2Error("jsonschema is required") from exc
    schema = load_json(SCHEMA_ROOT / schema_name)
    errors = []
    for item in sorted(Draft202012Validator(schema).iter_errors(value), key=lambda error: list(error.absolute_path)):
        path = "$" + "".join(f"[{part}]" if isinstance(part, int) else f".{part}" for part in item.absolute_path)
        errors.append({"code": "JSON_SCHEMA", "path": path, "message": item.message, "severity": "error"})
    return errors


def issue(code: str, path: str, message: str, *, context: Mapping[str, Any] | None = None) -> dict[str, Any]:
    value: dict[str, Any] = {"code": code, "path": path, "message": message, "severity": "error"}
    if context:
        value["context"] = dict(context)
    return value


def load_phase1_inputs(module3_dir: str | Path) -> tuple[dict[str, Path], dict[str, dict[str, Any]]]:
    root = Path(module3_dir).expanduser().resolve()
    names = {"poster_narrative": "poster_narrative.flow.json", "poster_content": "poster_content.flow.json", "poster_spec": "poster_spec.flow.json", "poster_assets": "poster_assets.flow.json"}
    paths = {key: root / name for key, name in names.items()}
    values = {key: load_json(path) for key, path in paths.items()}
    expected = {"poster_narrative": ("paper2poster.poster_narrative", "4.0.0"), "poster_content": ("paper2poster.poster_content", "5.0.0"), "poster_spec": ("paper2poster.poster_spec", "3.0.0"), "poster_assets": ("paper2poster.poster_assets", "1.1.0")}
    errors = []
    document_ids = {value.get("document_id") for value in values.values()}
    if len(document_ids) != 1:
        errors.append("Module 3 document IDs differ")
    for key, (artifact_type, version) in expected.items():
        value = values[key]
        if value.get("artifact_type") != artifact_type or value.get("schema_version") != version or value.get("profile") != PROFILE:
            errors.append(f"{key} is not the required hierarchical {version} artifact")
    content_source = values["poster_content"].get("source", {})
    spec_source = values["poster_spec"].get("source", {})
    assets_source = values["poster_assets"].get("source", {})
    checks = (
        (content_source.get("poster_narrative_sha256"), file_sha256(paths["poster_narrative"]), "content→narrative"),
        (spec_source.get("poster_content_sha256"), file_sha256(paths["poster_content"]), "spec→content"),
        (spec_source.get("poster_narrative_sha256"), file_sha256(paths["poster_narrative"]), "spec→narrative"),
        (assets_source.get("poster_spec_sha256"), file_sha256(paths["poster_spec"]), "assets→spec"),
        (assets_source.get("poster_content_sha256"), file_sha256(paths["poster_content"]), "assets→content"),
    )
    for actual, expected_hash, label in checks:
        if actual != expected_hash:
            errors.append(f"Hash-chain mismatch: {label}")
    if not values["poster_spec"].get("selected_template_id"):
        errors.append("Phase 1 Spec does not lock a source template")
    if errors:
        raise HierarchicalPhase2Error("Invalid Phase 1 input:\n- " + "\n- ".join(errors))
    return paths, values


def load_hierarchical_template(
    svg_path: str | Path,
    manifest_path: str | Path,
    *,
    expected_template_id: str | None = None,
):
    template = parse_template(svg_path, manifest_path)
    if expected_template_id and template.template_id != expected_template_id:
        raise HierarchicalPhase2Error(
            f"Phase 2 template {template.template_id!r} does not match locked "
            f"selection {expected_template_id!r}"
        )
    if not template.hierarchical_capabilities or not template.hierarchical_geometry or not template.design_tokens:
        raise HierarchicalPhase2Error("Template manifest lacks hierarchical Phase 2 declarations")
    return template


def png_dimensions(path: str | Path) -> tuple[int, int]:
    raw = Path(path).expanduser().resolve().read_bytes()[:24]
    if len(raw) < 24 or raw[:8] != b"\x89PNG\r\n\x1a\n" or raw[12:16] != b"IHDR":
        raise HierarchicalPhase2Error(f"Expected PNG asset: {path}")
    return int.from_bytes(raw[16:20], "big"), int.from_bytes(raw[20:24], "big")


__all__ = ["ASSIGNMENT_VERSION", "EPSILON", "FITTED_VERSION", "HierarchicalPhase2Error", "LAYOUT_VERSION", "MEASUREMENT_VERSION", "PROFILE", "REPORT_VERSION", "SCHEMA_ROOT", "SELECTION_VERSION", "TEXT_LAYOUT_VERSION", "TOKEN_VERSION", "canonical_sha256", "file_sha256", "issue", "load_hierarchical_template", "load_json", "load_phase1_inputs", "png_dimensions", "relative_path", "schema_errors", "source_record", "write_json"]
