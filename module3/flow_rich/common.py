"""Shared contracts for the additive Module 3 Flow-rich profile."""

from __future__ import annotations

from pathlib import Path
from string import Template
from typing import Any, Mapping

from module3.common import (
    Module3Error,
    file_sha256,
    json_text,
    load_json_object,
    require_valid,
    validation_errors,
    workspace_path,
    write_json_atomic,
    write_text_atomic,
)


ROOT = Path(__file__).resolve().parent
SCHEMA_ROOT = ROOT / "schemas"
PROMPT_ROOT = ROOT / "prompts"
NARRATIVE_SCHEMA = SCHEMA_ROOT / "poster-narrative-rich.schema.json"
CONTENT_SCHEMA = SCHEMA_ROOT / "poster-content-rich.schema.json"
COVERAGE_SCHEMA = SCHEMA_ROOT / "rich-content-coverage-report.schema.json"
PROFILE = "svg_flow_rich"
NARRATIVE_SCHEMA_VERSION = "3.0.0"
CONTENT_SCHEMA_VERSION = "4.0.0"
COVERAGE_SCHEMA_VERSION = "1.0.0"

CONTENT_ROLES = (
    "paper_overview",
    "core_contribution",
    "why_it_works",
    "design_rationale",
    "evidence_interpretation",
    "practical_implication",
    "limitation",
    "takeaway",
)

ROLE_BUDGETS: dict[str, dict[str, int]] = {
    "paper_overview": {
        "min_words": 45,
        "target_words": 65,
        "max_words": 90,
        "max_bullets": 3,
        "max_lines_hint": 8,
    },
    "core_contribution": {
        "min_words": 25,
        "target_words": 40,
        "max_words": 60,
        "max_bullets": 3,
        "max_lines_hint": 6,
    },
    "why_it_works": {
        "min_words": 30,
        "target_words": 50,
        "max_words": 70,
        "max_bullets": 3,
        "max_lines_hint": 7,
    },
    "design_rationale": {
        "min_words": 20,
        "target_words": 35,
        "max_words": 55,
        "max_bullets": 3,
        "max_lines_hint": 6,
    },
    "evidence_interpretation": {
        "min_words": 25,
        "target_words": 40,
        "max_words": 60,
        "max_bullets": 3,
        "max_lines_hint": 6,
    },
    "practical_implication": {
        "min_words": 20,
        "target_words": 32,
        "max_words": 45,
        "max_bullets": 2,
        "max_lines_hint": 5,
    },
    "limitation": {
        "min_words": 15,
        "target_words": 28,
        "max_words": 45,
        "max_bullets": 2,
        "max_lines_hint": 5,
    },
    "takeaway": {
        "min_words": 15,
        "target_words": 25,
        "max_words": 35,
        "max_bullets": 2,
        "max_lines_hint": 4,
    },
}


def schema(path: str | Path) -> dict[str, Any]:
    return load_json_object(path)


def response_schema(path: str | Path, definition: str) -> dict[str, Any]:
    value = schema(path)
    definitions = value.get("$defs", {})
    if definition not in definitions:
        raise Module3Error(f"Rich schema does not define {definition!r}")
    required: set[str] = {definition}

    def collect(node: Any) -> None:
        if isinstance(node, Mapping):
            ref = node.get("$ref")
            prefix = "#/$defs/"
            if isinstance(ref, str) and ref.startswith(prefix):
                name = ref[len(prefix) :]
                if name not in definitions:
                    raise Module3Error(f"Unknown rich schema ref {ref}")
                if name not in required:
                    required.add(name)
                    collect(definitions[name])
            for child in node.values():
                collect(child)
        elif isinstance(node, list):
            for child in node:
                collect(child)

    collect(definitions[definition])
    return {
        "$schema": value["$schema"],
        "$defs": {name: definitions[name] for name in sorted(required)},
        "$ref": f"#/$defs/{definition}",
    }


def render_prompt(name: str, values: Mapping[str, str]) -> str:
    path = PROMPT_ROOT / name
    try:
        source = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise Module3Error(f"Cannot read Flow-rich prompt {path}: {exc}") from exc
    try:
        return Template(source).substitute(values)
    except KeyError as exc:
        raise Module3Error(
            f"Flow-rich prompt {name!r} requires ${exc.args[0]}"
        ) from exc


def prompt_paths(workspace: str | Path, stem: str) -> tuple[Path, Path, Path]:
    root = workspace_path(workspace)
    return (
        root / "contexts" / f"{stem}.json",
        root / "prompts" / f"{stem}.md",
        root / "responses" / f"{stem}.response.json",
    )


def load_saved_response(
    workspace: str | Path,
    stem: str,
    *,
    schema_path: Path,
    definition: str,
) -> dict[str, Any]:
    path = prompt_paths(workspace, stem)[2]
    if not path.is_file():
        raise Module3Error(f"Missing saved Flow-rich response: {path}")
    value = load_json_object(path)
    require_valid(
        value,
        response_schema(schema_path, definition),
        label=f"Flow-rich {stem} response",
    )
    return value


def add_role_budgets(payload: Mapping[str, Any]) -> dict[str, Any]:
    value = {**payload, "sections": []}
    for section in payload["sections"]:
        copied = {**section, "content_blocks": []}
        for block in section["content_blocks"]:
            copied["content_blocks"].append(
                {**block, "budget": dict(ROLE_BUDGETS[block["content_role"]])}
            )
        value["sections"].append(copied)
    return value


__all__ = [
    "CONTENT_ROLES",
    "CONTENT_SCHEMA",
    "CONTENT_SCHEMA_VERSION",
    "COVERAGE_SCHEMA",
    "COVERAGE_SCHEMA_VERSION",
    "NARRATIVE_SCHEMA",
    "NARRATIVE_SCHEMA_VERSION",
    "PROFILE",
    "ROLE_BUDGETS",
    "Module3Error",
    "add_role_budgets",
    "file_sha256",
    "json_text",
    "load_json_object",
    "load_saved_response",
    "prompt_paths",
    "render_prompt",
    "require_valid",
    "response_schema",
    "schema",
    "validation_errors",
    "workspace_path",
    "write_json_atomic",
    "write_text_atomic",
]
