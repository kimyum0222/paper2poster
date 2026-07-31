#!/usr/bin/env python3
"""Prepare, save, build, and validate Flow-rich Module 3.3 artifacts.

The payload contract stays at the formal poster-spec v2 contract.  Isolation
comes from the ``.flow.json`` filenames and from validating the linked rich
Narrative/Content schemas before the existing deterministic builders run.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from module3.build_poster_assets import build_poster_assets
from module3.build_poster_spec import assemble as assemble_spec
from module3.common import (
    DEFAULT_SPEC_SCHEMA,
    Module3Error,
    load_json_object,
    workspace_path,
    write_json_atomic,
)
from module3.plan_layout import prepare as prepare_legacy
from module3.plan_layout import save as save_legacy
from module3.validate_poster_assets import DEFAULT_POSTER_ASSETS_SCHEMA
from module3.validate_spec import load_layout_inputs, validate_poster_spec

from .common import CONTENT_SCHEMA, NARRATIVE_SCHEMA, PROFILE


def _require_rich_inputs(content_path: Path) -> tuple[dict, dict, dict]:
    content, narrative, report = load_layout_inputs(
        content_path,
        content_schema_path=CONTENT_SCHEMA,
        narrative_schema_path=NARRATIVE_SCHEMA,
    )
    if content.get("profile") != PROFILE or narrative.get("profile") != PROFILE:
        raise Module3Error("Flow-rich layout requires svg_flow_rich inputs")
    return content, narrative, report


def prepare(poster_content: str | Path, *, workspace: str | Path) -> Path:
    path = Path(poster_content).expanduser().resolve()
    _require_rich_inputs(path)
    return prepare_legacy(
        path,
        workspace=workspace_path(workspace),
        spec_schema_path=DEFAULT_SPEC_SCHEMA,
        content_schema_path=CONTENT_SCHEMA,
        narrative_schema_path=NARRATIVE_SCHEMA,
    )


def save(
    poster_content: str | Path,
    *,
    workspace: str | Path,
    response: str | Path,
) -> Path:
    path = Path(poster_content).expanduser().resolve()
    _require_rich_inputs(path)
    return save_legacy(
        path,
        workspace=workspace_path(workspace),
        response=Path(response).expanduser().resolve(),
        spec_schema_path=DEFAULT_SPEC_SCHEMA,
        content_schema_path=CONTENT_SCHEMA,
        narrative_schema_path=NARRATIVE_SCHEMA,
    )


def build(
    poster_content: str | Path,
    *,
    workspace: str | Path,
    output: str | Path | None = None,
    validation_report: str | Path | None = None,
    assets_output: str | Path | None = None,
    assets_validation_report: str | Path | None = None,
    check_source: bool = True,
    check_assets: bool = True,
    skill_version: str = "1.0.0",
) -> tuple[Path, Path, Path, Path, dict, dict]:
    content_path = Path(poster_content).expanduser().resolve()
    _require_rich_inputs(content_path)
    output_path = (
        Path(output).expanduser().resolve()
        if output is not None
        else content_path.with_name("poster_spec.flow.json")
    )
    report_path = (
        Path(validation_report).expanduser().resolve()
        if validation_report is not None
        else content_path.with_name("poster_spec.flow.validation_report.json")
    )
    assets_path = (
        Path(assets_output).expanduser().resolve()
        if assets_output is not None
        else content_path.with_name("poster_assets.flow.json")
    )
    assets_report_path = (
        Path(assets_validation_report).expanduser().resolve()
        if assets_validation_report is not None
        else content_path.with_name("poster_assets.flow.validation_report.json")
    )
    spec, spec_report = assemble_spec(
        content_path,
        workspace=workspace_path(workspace),
        spec_schema_path=DEFAULT_SPEC_SCHEMA,
        content_schema_path=CONTENT_SCHEMA,
        narrative_schema_path=NARRATIVE_SCHEMA,
        output_path=output_path,
        skill_version=skill_version,
    )
    write_json_atomic(output_path, spec)
    write_json_atomic(report_path, spec_report)
    _, assets_report = build_poster_assets(
        output_path,
        output_path=assets_path,
        validation_report_path=assets_report_path,
        assets_schema_path=DEFAULT_POSTER_ASSETS_SCHEMA,
        spec_schema_path=DEFAULT_SPEC_SCHEMA,
        content_schema_path=CONTENT_SCHEMA,
        narrative_schema_path=NARRATIVE_SCHEMA,
        check_source=check_source,
        check_assets=check_assets,
        skill_version=skill_version,
    )
    return (
        output_path,
        report_path,
        assets_path,
        assets_report_path,
        spec_report,
        assets_report,
    )


def validate(
    poster_spec: str | Path,
    *,
    content: str | Path | None = None,
    output: str | Path | None = None,
) -> tuple[Path, dict]:
    spec_path = Path(poster_spec).expanduser().resolve()
    spec = load_json_object(spec_path)
    content_path = (
        Path(content).expanduser().resolve()
        if content is not None
        else spec_path.parent / spec["source"]["poster_content_path"]
    )
    content_value, narrative, linkage = _require_rich_inputs(content_path)
    narrative_path = Path(linkage["poster_narrative_path"])
    report = validate_poster_spec(
        spec,
        content=content_value,
        narrative=narrative,
        content_path=content_path,
        narrative_path=narrative_path,
    )
    report_path = (
        Path(output).expanduser().resolve()
        if output is not None
        else spec_path.with_name("poster_spec.flow.validation_report.json")
    )
    write_json_atomic(report_path, report)
    return report_path, report


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "save", "build"):
        child = commands.add_parser(name)
        child.add_argument("poster_content", type=Path)
        child.add_argument("--workspace", type=Path, required=True)
        if name == "save":
            child.add_argument("--response", type=Path, required=True)
        if name == "build":
            child.add_argument("-o", "--output", type=Path)
            child.add_argument("--validation-report", type=Path)
            child.add_argument("--assets-output", type=Path)
            child.add_argument("--assets-validation-report", type=Path)
            child.add_argument("--skip-source", action="store_true")
            child.add_argument("--skip-assets", action="store_true")
            child.add_argument("--skill-version", default="1.0.0")
    child = commands.add_parser("validate")
    child.add_argument("poster_spec", type=Path)
    child.add_argument("--content", type=Path)
    child.add_argument("-o", "--output", type=Path)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "prepare":
            print(prepare(args.poster_content, workspace=args.workspace))
            return 0
        if args.command == "save":
            print(save(args.poster_content, workspace=args.workspace, response=args.response))
            return 0
        if args.command == "build":
            paths = build(
                args.poster_content,
                workspace=args.workspace,
                output=args.output,
                validation_report=args.validation_report,
                assets_output=args.assets_output,
                assets_validation_report=args.assets_validation_report,
                check_source=not args.skip_source,
                check_assets=not args.skip_assets,
                skill_version=args.skill_version,
            )
            for path in paths[:4]:
                print(path)
            return 0 if paths[4]["valid"] and paths[5]["valid"] else 1
        report_path, report = validate(
            args.poster_spec, content=args.content, output=args.output
        )
        print(report_path)
        return 0 if report["valid"] else 1
    except (KeyError, Module3Error, OSError, ValueError) as exc:
        print(f"paper2poster flow-rich layout: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
