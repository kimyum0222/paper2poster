"""Shared deterministic helpers for the Module 2 Agent workflow.

This module deliberately contains no model client.  It prepares prompt
artifacts, validates Agent-authored JSON, and performs filesystem operations.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
from string import Template
import tempfile
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODULE2_ROOT = Path(__file__).resolve().parent
PROMPTS_ROOT = MODULE2_ROOT / "prompts"
DEFAULT_SEMANTIC_SCHEMA = (
    MODULE2_ROOT / "schemas" / "semantic-representation.schema.json"
)
DEFAULT_PAPER_SCHEMA = (
    PROJECT_ROOT / "references" / "paper-representation.schema.json"
)
MODULE2_SCHEMA_VERSION = "4.0.0"

STAGE_DEFINITIONS = {
    "story": "storyAnalysisOutput",
    "contributions": "contributionAnalysisOutput",
    "evidence": "evidenceMapOutput",
    "figure": "figureAnalysisOutput",
    "table": "tableAnalysisOutput",
}


class Module2Error(RuntimeError):
    """Raised when Module 2 cannot safely prepare or consume an artifact."""


def file_sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json_object(path: str | Path) -> dict[str, Any]:
    source = Path(path).expanduser().resolve()
    try:
        value = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise Module2Error(f"Cannot read JSON '{source}': {exc}") from exc
    if not isinstance(value, dict):
        raise Module2Error(f"JSON root must be an object: {source}")
    return value


def write_json_atomic(path: str | Path, value: Any) -> None:
    target = Path(path).expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=target.parent,
            prefix=f".{target.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary_path = Path(handle.name)
            json.dump(value, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_path, target)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def write_text_atomic(path: str | Path, value: str) -> None:
    target = Path(path).expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=target.parent,
            prefix=f".{target.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary_path = Path(handle.name)
            handle.write(value)
            if not value.endswith("\n"):
                handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_path, target)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def json_text(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2)


def _json_path(error: Any) -> str:
    return "$" + "".join(
        f"[{part}]" if isinstance(part, int) else f".{part}"
        for part in error.absolute_path
    )


def validation_errors(
    instance: Any,
    schema: dict[str, Any],
) -> list[dict[str, str]]:
    try:
        from jsonschema import Draft202012Validator, FormatChecker
    except ImportError as exc:
        raise Module2Error(
            "jsonschema is not installed. Install requirements.txt."
        ) from exc

    validator = Draft202012Validator(
        schema,
        format_checker=FormatChecker(),
    )
    return [
        {
            "code": "JSON_SCHEMA",
            "path": _json_path(error),
            "message": error.message,
        }
        for error in sorted(
            validator.iter_errors(instance),
            key=lambda item: list(item.absolute_path),
        )
    ]


def semantic_schema(path: str | Path = DEFAULT_SEMANTIC_SCHEMA) -> dict[str, Any]:
    return load_json_object(path)


def stage_schema(
    stage: str,
    *,
    schema_path: str | Path = DEFAULT_SEMANTIC_SCHEMA,
) -> dict[str, Any]:
    definition = STAGE_DEFINITIONS.get(stage)
    if definition is None:
        raise Module2Error(f"Unknown Module 2 stage: {stage}")
    schema = semantic_schema(schema_path)
    if definition not in schema.get("$defs", {}):
        raise Module2Error(
            f"Semantic schema does not define stage output '{definition}'"
        )
    all_definitions = schema["$defs"]
    required_definitions: set[str] = set()

    def collect_references(value: Any) -> None:
        if isinstance(value, Mapping):
            reference = value.get("$ref")
            prefix = "#/$defs/"
            if isinstance(reference, str) and reference.startswith(prefix):
                name = reference[len(prefix) :]
                if name not in all_definitions:
                    raise Module2Error(
                        f"Semantic schema has an unknown local ref: {reference}"
                    )
                if name not in required_definitions:
                    required_definitions.add(name)
                    collect_references(all_definitions[name])
            for child in value.values():
                collect_references(child)
        elif isinstance(value, list):
            for child in value:
                collect_references(child)

    required_definitions.add(definition)
    collect_references(all_definitions[definition])
    return {
        "$schema": schema["$schema"],
        "$defs": {
            name: all_definitions[name]
            for name in sorted(required_definitions)
        },
        "$ref": f"#/$defs/{definition}",
    }


def require_valid(
    instance: Any,
    schema: dict[str, Any],
    *,
    label: str,
) -> None:
    errors = validation_errors(instance, schema)
    if errors:
        details = "\n".join(
            f"- {error['path']}: {error['message']}" for error in errors[:20]
        )
        if len(errors) > 20:
            details += f"\n- ... {len(errors) - 20} more error(s)"
        raise Module2Error(f"Invalid {label}:\n{details}")


def load_validated_paper(
    path: str | Path,
    *,
    schema_path: str | Path = DEFAULT_PAPER_SCHEMA,
    check_assets: bool = True,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Load and fully validate a Module 1 representation."""
    paper_path = Path(path).expanduser().resolve()
    paper = load_json_object(paper_path)
    schema = load_json_object(schema_path)

    # Import through the repository namespace so direct script execution works
    # without installing Paper2Poster as a package.
    from scripts.paper2poster_common.validation import validate_representation

    report = validate_representation(
        paper,
        schema=schema,
        base_dir=paper_path.parent,
        check_assets=check_assets,
    )
    if not report["valid"]:
        details = "\n".join(
            f"- {error['path']}: {error['message']}"
            for error in report["errors"][:20]
        )
        raise Module2Error(
            f"Input paper representation is invalid:\n{details}"
        )
    return paper, report


def workspace_path(value: str | Path) -> Path:
    return Path(value).expanduser().resolve()


def response_path(workspace: str | Path, stage: str) -> Path:
    root = workspace_path(workspace) / "responses"
    names = {
        "story": "paper_story.json",
        "contributions": "contributions.json",
        "evidence": "evidence_map.json",
    }
    if stage not in names:
        raise Module2Error(f"No singleton response path for stage '{stage}'")
    return root / names[stage]


def visual_response_path(
    workspace: str | Path,
    source_type: str,
    source_id: str,
) -> Path:
    if source_type not in {"figures", "tables"}:
        raise Module2Error(f"Unsupported visual response type: {source_type}")
    return workspace_path(workspace) / "responses" / source_type / f"{source_id}.json"


def load_saved_stage(
    workspace: str | Path,
    stage: str,
    *,
    schema_path: str | Path = DEFAULT_SEMANTIC_SCHEMA,
) -> dict[str, Any]:
    path = response_path(workspace, stage)
    if not path.is_file():
        raise Module2Error(
            f"Missing saved {stage} response: {path}. "
            "Run the matching prepare step, let the Agent answer it, then save."
        )
    value = load_json_object(path)
    require_valid(
        value,
        stage_schema(stage, schema_path=schema_path),
        label=f"{stage} response",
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
        raise Module2Error(
            f"Cannot read prompt template '{template_path}': {exc}"
        ) from exc
    try:
        return Template(template_text).substitute(values)
    except KeyError as exc:
        raise Module2Error(
            f"Prompt template '{template_name}' requires ${exc.args[0]}"
        ) from exc


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def relative_posix(path: Path, base: Path) -> str:
    return Path(os.path.relpath(path.resolve(), base.resolve())).as_posix()


def safe_local_path(value: str, *, base_dir: Path) -> Path | None:
    portable = PurePosixPath(value)
    if portable.is_absolute() or ".." in portable.parts:
        return None
    candidate = (base_dir / Path(*portable.parts)).resolve()
    try:
        candidate.relative_to(base_dir.resolve())
    except ValueError:
        return None
    return candidate


def paragraph_records(paper: Mapping[str, Any]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for section in paper["sections"]:
        for paragraph in section["paragraphs"]:
            records.append(
                {
                    "source_id": paragraph["id"],
                    "source_type": "paragraph",
                    "source_payload": {
                        "text": paragraph["text"],
                        "section_id": section["id"],
                        "section_title": section["title"],
                        "page_start": paragraph["page_start"],
                        "page_end": paragraph["page_end"],
                    },
                    "source_quality": paragraph["confidence"],
                    "source_role": paragraph["role"],
                }
            )
    return records


def equation_records(paper: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Read the optional forward-compatible extensions.equations list."""
    extensions = paper.get("extensions")
    if not isinstance(extensions, Mapping):
        return []
    values = extensions.get("equations")
    if not isinstance(values, list):
        return []

    records: list[dict[str, Any]] = []
    for value in values:
        if not isinstance(value, Mapping):
            continue
        source_id = value.get("source_id", value.get("equation_id"))
        if not isinstance(source_id, str):
            continue
        records.append(
            {
                "source_id": source_id,
                "source_type": "equation",
                "source_payload": {
                    "label": str(value.get("label", "")),
                    "latex": str(value.get("latex", "")),
                    "plain_text": str(value.get("plain_text", "")),
                    "page": value.get("page", 0),
                    "asset": value.get("asset"),
                },
                "source_quality": value.get("confidence", {}),
            }
        )
    return records


def figure_records(
    paper: Mapping[str, Any],
    *,
    paper_dir: Path,
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for figure in paper["figures"]:
        asset = dict(figure["asset"])
        asset_path = safe_local_path(asset["path"], base_dir=paper_dir)
        records.append(
            {
                "source_id": figure["asset_id"],
                "source_type": "figure",
                "source_payload": {
                    "label": figure["id"],
                    "caption": figure["caption"],
                    "context": figure["context"],
                    "section_id": None,
                    "page": figure["page"],
                    "asset": asset,
                },
                "inspection_path": (
                    str(asset_path) if asset_path is not None else None
                ),
                "source_quality": figure["confidence"],
            }
        )
    return records


def table_records(
    paper: Mapping[str, Any],
    *,
    paper_dir: Path,
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for table in paper["tables"]:
        asset = dict(table["asset"])
        asset_path = safe_local_path(asset["path"], base_dir=paper_dir)
        records.append(
            {
                "source_id": table["asset_id"],
                "source_type": "table",
                "source_payload": {
                    "label": table["id"],
                    "caption": table["caption"],
                    "content": table["content"],
                    "section_id": None,
                    "page": table["page"],
                    "asset": asset,
                },
                "inspection_path": (
                    str(asset_path) if asset_path is not None else None
                ),
                "source_quality": table["confidence"],
            }
        )
    return records


def source_records(
    paper: Mapping[str, Any],
    *,
    paper_dir: Path,
) -> list[dict[str, Any]]:
    return [
        *paragraph_records(paper),
        *figure_records(paper, paper_dir=paper_dir),
        *table_records(paper, paper_dir=paper_dir),
        *equation_records(paper),
    ]


def source_index(
    paper: Mapping[str, Any],
    *,
    paper_dir: Path,
) -> dict[str, dict[str, Any]]:
    records = source_records(paper, paper_dir=paper_dir)
    index = {record["source_id"]: record for record in records}
    if len(index) != len(records):
        raise Module2Error("Duplicate source IDs in paper representation")
    return index


def referenced_source_ids(value: Any) -> set[str]:
    """Collect source IDs from stage output without interpreting semantics."""
    found: set[str] = set()
    if isinstance(value, Mapping):
        for key, child in value.items():
            if key == "source_id" and isinstance(child, str):
                found.add(child)
            elif key == "source_ids" and isinstance(child, list):
                found.update(item for item in child if isinstance(item, str))
            else:
                found.update(referenced_source_ids(child))
    elif isinstance(value, list):
        for child in value:
            found.update(referenced_source_ids(child))
    return found


def require_known_sources(
    value: Any,
    known_source_ids: Iterable[str],
    *,
    label: str,
) -> None:
    known = set(known_source_ids)
    unknown = sorted(referenced_source_ids(value) - known)
    if unknown:
        raise Module2Error(
            f"{label} refers to unknown source ID(s): {', '.join(unknown)}"
        )


def prompt_artifact_paths(
    workspace: str | Path,
    name: str,
) -> tuple[Path, Path]:
    root = workspace_path(workspace)
    return (
        root / "contexts" / f"{name}.json",
        root / "prompts" / f"{name}.md",
    )
