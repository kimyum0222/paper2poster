"""Shared contracts for the isolated hierarchical SVG Flow Module 3 profile."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from module3.common import (
    Module3Error,
    file_sha256,
    load_json_object,
    validation_errors,
    write_json_atomic,
)


ROOT = Path(__file__).resolve().parent
SCHEMA_ROOT = ROOT / "schemas"
EXAMPLE_ROOT = ROOT / "examples"

PROFILE = "svg_flow_hierarchical"
NARRATIVE_SCHEMA_VERSION = "4.0.0"
CONTENT_SCHEMA_VERSION = "5.0.0"
SPEC_SCHEMA_VERSION = "3.0.0"
ASSETS_SCHEMA_VERSION = "1.1.0"
COVERAGE_SCHEMA_VERSION = "2.0.0"
REPORT_SCHEMA_VERSION = "1.0.0"

NARRATIVE_SCHEMA = SCHEMA_ROOT / "poster-narrative-hierarchical.schema.json"
CONTENT_SCHEMA = SCHEMA_ROOT / "poster-content-hierarchical.schema.json"
SPEC_SCHEMA = SCHEMA_ROOT / "poster-spec-hierarchical.schema.json"
ASSETS_SCHEMA = SCHEMA_ROOT / "poster-assets-hierarchical.schema.json"
COVERAGE_SCHEMA = SCHEMA_ROOT / "hierarchical-content-coverage-report.schema.json"
COPY_PROFILE_SCHEMA = SCHEMA_ROOT / "poster-copy-compression-profile.schema.json"
COPY_PLAN_SCHEMA = SCHEMA_ROOT / "poster-copy-compression-plan.schema.json"
COPY_REPORT_SCHEMA = SCHEMA_ROOT / "poster-copy-compression-report.schema.json"
COPY_GROUNDING_REPORT_SCHEMA = SCHEMA_ROOT / "poster-copy-grounding-report.schema.json"
COPY_DEDUPLICATION_REPORT_SCHEMA = SCHEMA_ROOT / "poster-copy-deduplication-report.schema.json"
COPY_SEMANTIC_REPORT_SCHEMA = SCHEMA_ROOT / "poster-copy-semantic-preservation-report.schema.json"

MACRO_TYPES = (
    "overview",
    "background",
    "related_work",
    "problem",
    "method",
    "experiments",
    "benchmarks",
    "results",
    "analysis",
    "discussion",
    "limitations",
    "conclusion",
    "references",
)

PRIMITIVE_TYPES = (
    "short_lede",
    "bullet_list",
    "numbered_steps",
    "equation_callout",
    "key_number",
    "comparison",
    "compact_table",
    "example_box",
    "figure",
    "figure_caption",
    "figure_annotation",
    "evidence_interpretation",
    "limitation_callout",
    "takeaway",
)

PROHIBITED_MACRO_TITLES = frozenset(
    {
        "why it works",
        "design rationale",
        "evidence interpretation",
        "takeaway",
        "at a glance",
    }
)

CANONICAL_MACRO_TITLES: dict[tuple[str, ...], str] = {
    ("overview",): "Overview",
    ("background",): "Background",
    ("related_work",): "Related Work",
    ("problem",): "Problem",
    ("method",): "Method",
    ("experiments",): "Experiments",
    ("benchmarks",): "Benchmarks",
    ("results",): "Results",
    ("analysis",): "Analysis",
    ("discussion",): "Discussion",
    ("limitations",): "Limitations",
    ("conclusion",): "Conclusion",
    ("references",): "References",
    ("experiments", "results"): "Experiments & Results",
    ("benchmarks", "results"): "Benchmarks & Results",
    ("experiments", "benchmarks", "results"): "Experiments & Results",
}


def load_schema(path: str | Path) -> dict[str, Any]:
    return load_json_object(path)


def schema_definition(path: str | Path, name: str) -> dict[str, Any]:
    value = load_schema(path)
    definitions = value.get("$defs", {})
    if name not in definitions:
        raise Module3Error(f"Hierarchical schema does not define {name!r}")
    needed: set[str] = {name}

    def collect(node: Any) -> None:
        if isinstance(node, Mapping):
            ref = node.get("$ref")
            if isinstance(ref, str) and ref.startswith("#/$defs/"):
                target = ref.removeprefix("#/$defs/")
                if target not in definitions:
                    raise Module3Error(f"Unknown hierarchical schema ref {ref}")
                if target not in needed:
                    needed.add(target)
                    collect(definitions[target])
            for child in node.values():
                collect(child)
        elif isinstance(node, list):
            for child in node:
                collect(child)

    collect(definitions[name])
    return {
        "$schema": value["$schema"],
        "$defs": {key: definitions[key] for key in sorted(needed)},
        "$ref": f"#/$defs/{name}",
    }


def require_schema(value: Mapping[str, Any], path: str | Path, *, label: str) -> None:
    errors = validation_errors(dict(value), load_schema(path))
    if errors:
        details = "; ".join(
            f"{item['path']}: {item['message']}" for item in errors[:20]
        )
        raise Module3Error(f"{label} violates schema: {details}")


__all__ = [
    "ASSETS_SCHEMA",
    "ASSETS_SCHEMA_VERSION",
    "CANONICAL_MACRO_TITLES",
    "CONTENT_SCHEMA",
    "CONTENT_SCHEMA_VERSION",
    "COPY_DEDUPLICATION_REPORT_SCHEMA",
    "COPY_GROUNDING_REPORT_SCHEMA",
    "COPY_PLAN_SCHEMA",
    "COPY_PROFILE_SCHEMA",
    "COPY_REPORT_SCHEMA",
    "COPY_SEMANTIC_REPORT_SCHEMA",
    "COVERAGE_SCHEMA",
    "COVERAGE_SCHEMA_VERSION",
    "EXAMPLE_ROOT",
    "MACRO_TYPES",
    "NARRATIVE_SCHEMA",
    "NARRATIVE_SCHEMA_VERSION",
    "PRIMITIVE_TYPES",
    "PROFILE",
    "PROHIBITED_MACRO_TITLES",
    "REPORT_SCHEMA_VERSION",
    "SCHEMA_ROOT",
    "SPEC_SCHEMA",
    "SPEC_SCHEMA_VERSION",
    "Module3Error",
    "file_sha256",
    "load_json_object",
    "load_schema",
    "require_schema",
    "schema_definition",
    "validation_errors",
    "write_json_atomic",
]
