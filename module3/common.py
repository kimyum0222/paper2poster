"""Deterministic helpers for Module 3 Agent workflows.

This module contains no model client. It validates upstream semantics, renders
prompt artifacts, validates Agent-authored JSON, and manages local files.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from string import Template
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODULE3_ROOT = Path(__file__).resolve().parent
PROMPTS_ROOT = MODULE3_ROOT / "prompts"
DEFAULT_NARRATIVE_SCHEMA = (
    MODULE3_ROOT / "schemas" / "poster-narrative.schema.json"
)
DEFAULT_CONTENT_SCHEMA = (
    MODULE3_ROOT / "schemas" / "poster-content.schema.json"
)
DEFAULT_SPEC_SCHEMA = (
    MODULE3_ROOT / "schemas" / "poster-spec.schema.json"
)
MODULE3_NARRATIVE_SCHEMA_VERSION = "2.0.0"
MODULE3_CONTENT_SCHEMA_VERSION = "3.0.0"
MODULE3_SPEC_SCHEMA_VERSION = "2.0.0"
NARRATIVE_OUTPUT_DEFINITION = "narrativePlanningOutput"
CONTENT_OUTPUT_DEFINITION = "contentGenerationOutput"
SPEC_OUTPUT_DEFINITION = "layoutPlanningOutput"


class Module3Error(RuntimeError):
    """Raised when Module 3 cannot safely prepare or consume an artifact."""


def poster_identity_from_semantic(
    semantic: Mapping[str, Any],
) -> dict[str, Any]:
    """Copy the immutable paper identity into the Module 3.2 handoff.

    Current Module 2 metadata exposes the source title and an ordered list of
    author strings, but not author-to-affiliation links or affiliations.
    Author strings are therefore copied one-for-one and are never parsed,
    normalized, split, or rewritten.
    """
    metadata = semantic["metadata"]
    source_title = metadata["title"]
    authors = [
        {
            "name": name,
            "affiliation_ids": [],
        }
        for name in metadata["authors"]
    ]
    return {
        "source_title": source_title,
        "display_title": source_title,
        "authors": authors,
        "affiliations": [],
        "logos": [],
        "source_refs": [
            "semantic_representation#/metadata/title",
            "semantic_representation#/metadata/authors",
        ],
    }


def poster_identity_warning_codes(
    identity: Mapping[str, Any],
) -> tuple[str, ...]:
    """Return deterministic degradation warnings for missing identity fields."""
    codes: list[str] = []
    if not identity["authors"]:
        codes.append("POSTER_IDENTITY_AUTHORS_MISSING")
    if not identity["affiliations"]:
        codes.append("POSTER_IDENTITY_AFFILIATIONS_MISSING")
    return tuple(codes)


def load_json_object(path: str | Path) -> dict[str, Any]:
    from module2.common import Module2Error, load_json_object as load_json

    try:
        return load_json(path)
    except Module2Error as exc:
        raise Module3Error(str(exc)) from exc


def write_json_atomic(path: str | Path, value: Any) -> None:
    from module2.common import write_json_atomic as write_json

    write_json(path, value)


def write_text_atomic(path: str | Path, value: str) -> None:
    from module2.common import write_text_atomic as write_text

    write_text(path, value)


def file_sha256(path: str | Path) -> str:
    from module2.common import file_sha256 as sha256

    return sha256(path)


def json_text(value: Any) -> str:
    from module2.common import json_text as to_json_text

    return to_json_text(value)


def validation_errors(
    instance: Any,
    schema: dict[str, Any],
) -> list[dict[str, str]]:
    from module2.common import validation_errors as errors

    return errors(instance, schema)


def narrative_schema(
    path: str | Path = DEFAULT_NARRATIVE_SCHEMA,
) -> dict[str, Any]:
    return load_json_object(path)


def narrative_response_schema(
    path: str | Path = DEFAULT_NARRATIVE_SCHEMA,
) -> dict[str, Any]:
    """Return a self-contained schema for the Agent-authored stage response."""
    schema = narrative_schema(path)
    return _definition_schema(
        schema,
        definition=NARRATIVE_OUTPUT_DEFINITION,
        label="Poster narrative",
    )


def _definition_schema(
    schema: dict[str, Any],
    *,
    definition: str,
    label: str,
) -> dict[str, Any]:
    definitions = schema.get("$defs", {})
    if definition not in definitions:
        raise Module3Error(
            f"{label} schema does not define {definition!r}"
        )

    required_definitions: set[str] = {definition}

    def collect_references(value: Any) -> None:
        if isinstance(value, Mapping):
            reference = value.get("$ref")
            prefix = "#/$defs/"
            if isinstance(reference, str) and reference.startswith(prefix):
                name = reference[len(prefix) :]
                if name not in definitions:
                    raise Module3Error(
                        f"{label} schema has unknown ref {reference}"
                    )
                if name not in required_definitions:
                    required_definitions.add(name)
                    collect_references(definitions[name])
            for child in value.values():
                collect_references(child)
        elif isinstance(value, list):
            for child in value:
                collect_references(child)

    collect_references(definitions[definition])
    return {
        "$schema": schema["$schema"],
        "$defs": {
            name: definitions[name]
            for name in sorted(required_definitions)
        },
        "$ref": f"#/$defs/{definition}",
    }


def content_schema(
    path: str | Path = DEFAULT_CONTENT_SCHEMA,
) -> dict[str, Any]:
    return load_json_object(path)


def content_response_schema(
    path: str | Path = DEFAULT_CONTENT_SCHEMA,
) -> dict[str, Any]:
    """Return a self-contained schema for the Agent-authored content."""
    return _definition_schema(
        content_schema(path),
        definition=CONTENT_OUTPUT_DEFINITION,
        label="Poster content",
    )


def spec_schema(
    path: str | Path = DEFAULT_SPEC_SCHEMA,
) -> dict[str, Any]:
    return load_json_object(path)


def spec_response_schema(
    path: str | Path = DEFAULT_SPEC_SCHEMA,
) -> dict[str, Any]:
    """Return a self-contained schema for the Agent-authored layout spec."""
    return _definition_schema(
        spec_schema(path),
        definition=SPEC_OUTPUT_DEFINITION,
        label="Poster specification",
    )


def require_valid(
    instance: Any,
    schema: dict[str, Any],
    *,
    label: str,
) -> None:
    errors = validation_errors(instance, schema)
    if not errors:
        return
    details = "\n".join(
        f"- {error['path']}: {error['message']}" for error in errors[:20]
    )
    if len(errors) > 20:
        details += f"\n- ... {len(errors) - 20} more error(s)"
    raise Module3Error(f"Invalid {label}:\n{details}")


def load_validated_semantic(
    path: str | Path,
    *,
    check_source: bool = True,
    check_assets: bool = True,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Load and fully validate a Module 2 semantic representation."""
    from module2.common import semantic_schema
    from module2.validate_semantic import validate_semantic_representation

    semantic_path = Path(path).expanduser().resolve()
    semantic = load_json_object(semantic_path)
    report = validate_semantic_representation(
        semantic,
        schema=semantic_schema(),
        base_dir=semantic_path.parent,
        check_source=check_source,
        check_assets=check_assets,
    )
    if not report["valid"]:
        details = "\n".join(
            f"- {error['path']}: {error['message']}"
            for error in report["errors"][:20]
        )
        if len(report["errors"]) > 20:
            details += (
                f"\n- ... {len(report['errors']) - 20} more error(s)"
            )
        raise Module3Error(
            f"Input semantic representation is invalid:\n{details}"
        )
    return semantic, report


def load_validated_narrative(
    path: str | Path,
    *,
    semantic: dict[str, Any],
    semantic_path: str | Path,
    schema_path: str | Path = DEFAULT_NARRATIVE_SCHEMA,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Load and validate a Module 3.1 artifact against its semantic input."""
    from module3.validate_narrative import validate_poster_narrative

    narrative_path = Path(path).expanduser().resolve()
    narrative = load_json_object(narrative_path)
    report = validate_poster_narrative(
        narrative,
        semantic=semantic,
        semantic_path=semantic_path,
        schema=narrative_schema(schema_path),
    )
    if not report["valid"]:
        details = "\n".join(
            f"- {error['path']}: {error['message']}"
            for error in report["errors"][:20]
        )
        if len(report["errors"]) > 20:
            details += (
                f"\n- ... {len(report['errors']) - 20} more error(s)"
            )
        raise Module3Error(f"Input poster narrative is invalid:\n{details}")
    return narrative, report


def workspace_path(value: str | Path) -> Path:
    return Path(value).expanduser().resolve()


def narrative_response_path(workspace: str | Path) -> Path:
    return (
        workspace_path(workspace)
        / "responses"
        / "poster_narrative.json"
    )


def narrative_prompt_paths(
    workspace: str | Path,
) -> tuple[Path, Path]:
    root = workspace_path(workspace)
    return (
        root / "contexts" / "poster_narrative.json",
        root / "prompts" / "poster_narrative.md",
    )


def load_saved_narrative_response(
    workspace: str | Path,
    *,
    schema_path: str | Path = DEFAULT_NARRATIVE_SCHEMA,
) -> dict[str, Any]:
    path = narrative_response_path(workspace)
    if not path.is_file():
        raise Module3Error(
            f"Missing saved narrative response: {path}. Run prepare, let "
            "the Agent answer the prompt, then run save."
        )
    value = load_json_object(path)
    require_valid(
        value,
        narrative_response_schema(schema_path),
        label="poster narrative response",
    )
    return value


def content_response_path(workspace: str | Path) -> Path:
    return (
        workspace_path(workspace)
        / "responses"
        / "poster_content.json"
    )


def content_prompt_paths(
    workspace: str | Path,
) -> tuple[Path, Path]:
    root = workspace_path(workspace)
    return (
        root / "contexts" / "poster_content.json",
        root / "prompts" / "poster_content.md",
    )


def load_saved_content_response(
    workspace: str | Path,
    *,
    schema_path: str | Path = DEFAULT_CONTENT_SCHEMA,
) -> dict[str, Any]:
    path = content_response_path(workspace)
    if not path.is_file():
        raise Module3Error(
            f"Missing saved content response: {path}. Run prepare, let "
            "the Agent answer the prompt, then run save."
        )
    value = load_json_object(path)
    require_valid(
        value,
        content_response_schema(schema_path),
        label="poster content response",
    )
    return value


def spec_response_path(workspace: str | Path) -> Path:
    return workspace_path(workspace) / "responses" / "poster_spec.json"


def spec_prompt_paths(
    workspace: str | Path,
) -> tuple[Path, Path]:
    root = workspace_path(workspace)
    return (
        root / "contexts" / "poster_spec.json",
        root / "prompts" / "poster_spec.md",
    )


def load_saved_spec_response(
    workspace: str | Path,
    *,
    schema_path: str | Path = DEFAULT_SPEC_SCHEMA,
) -> dict[str, Any]:
    path = spec_response_path(workspace)
    if not path.is_file():
        raise Module3Error(
            f"Missing saved layout response: {path}. Run prepare, let "
            "the Agent answer the prompt, then run save."
        )
    value = load_json_object(path)
    require_valid(
        value,
        spec_response_schema(schema_path),
        label="poster layout response",
    )
    return value


def render_prompt(
    template_name: str,
    values: Mapping[str, str],
) -> str:
    template_path = PROMPTS_ROOT / template_name
    try:
        template_text = template_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise Module3Error(
            f"Cannot read prompt template '{template_path}': {exc}"
        ) from exc
    try:
        return Template(template_text).substitute(values)
    except KeyError as exc:
        raise Module3Error(
            f"Prompt template '{template_name}' requires ${exc.args[0]}"
        ) from exc


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
