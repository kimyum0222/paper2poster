"""Offline CLI for the experimental SVG flow prototype."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from .content_estimator import load_and_resolve_assignment
from .flow_engine import build_flow_layout
from .scaffold_renderer import render_scaffold
from .template_parser import parse_template
from .validators import (
    validate_flow_layout,
    validate_parsed_template,
    validate_scaffold,
)


def _write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _parse_command(args: argparse.Namespace) -> int:
    template = parse_template(args.template_svg, args.template_manifest)
    output = Path(args.output).expanduser().resolve()
    parsed = template.as_dict()
    _write_json(output, parsed)
    report = validate_parsed_template(parsed)
    if args.report:
        _write_json(Path(args.report).expanduser().resolve(), report)
    return 0 if report["valid"] else 2


def _build_command(args: argparse.Namespace) -> int:
    output_dir = Path(args.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    template = parse_template(args.template_svg, args.template_manifest)
    parsed = template.as_dict()
    resolved, runtime = load_and_resolve_assignment(
        template, args.assignment
    )
    layout = build_flow_layout(template, resolved, runtime)
    layout_report = validate_flow_layout(layout, template)
    scaffold_path = render_scaffold(
        template,
        layout,
        output_dir / "scaffold_instance.svg",
        mode=args.scaffold_mode,
    )
    scaffold_report = validate_scaffold(scaffold_path, layout)
    _write_json(output_dir / "parsed_template.json", parsed)
    _write_json(output_dir / "resolved_slot_assignment.json", resolved)
    _write_json(output_dir / "flow_layout.json", layout)
    _write_json(
        output_dir / "flow_layout_validation_report.json", layout_report
    )
    _write_json(
        output_dir / "scaffold_validation_report.json", scaffold_report
    )
    return 0 if layout_report["valid"] and scaffold_report["valid"] else 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Parse marked SVG slots, estimate fixed content, vertically "
            "reflow, and emit a scaffold. No Agent or final rendering."
        )
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    parse = subparsers.add_parser("parse", help="parse and validate a template")
    parse.add_argument("--template-svg", required=True)
    parse.add_argument("--template-manifest", required=True)
    parse.add_argument("--output", required=True)
    parse.add_argument("--report")
    parse.set_defaults(handler=_parse_command)

    build = subparsers.add_parser(
        "build", help="run the phase-one fixed-fixture pipeline"
    )
    build.add_argument("--template-svg", required=True)
    build.add_argument("--template-manifest", required=True)
    build.add_argument("--assignment", required=True)
    build.add_argument("--output-dir", required=True)
    build.add_argument(
        "--scaffold-mode",
        choices=("debug", "clean"),
        default="debug",
    )
    build.set_defaults(handler=_build_command)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.handler(args))


if __name__ == "__main__":
    raise SystemExit(main())
