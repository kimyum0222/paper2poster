#!/usr/bin/env python3
"""Validate paper_representation.json and its local image assets."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from paper2poster_common.validation import (
    RepresentationValidationError,
    load_json_object,
    validate_representation,
)
from paper2poster_visuals.io import write_json_atomic


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCHEMA = (
    PROJECT_ROOT / "references" / "paper-representation.schema.json"
)


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Validate the JSON Schema, references, bboxes, image hashes, "
            "dimensions, and counts of a final paper representation."
        )
    )
    parser.add_argument(
        "representation",
        type=Path,
        help="Final paper_representation.json",
    )
    parser.add_argument(
        "--schema",
        type=Path,
        default=DEFAULT_SCHEMA,
        help="JSON Schema path",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="Validation report (default: next to the representation)",
    )
    parser.add_argument(
        "--skip-assets",
        action="store_true",
        help="Skip local image existence, hash, and dimension checks",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_argument_parser().parse_args(argv)
    representation_path = args.representation.expanduser().resolve()
    output_path = (
        args.output.expanduser().resolve()
        if args.output
        else representation_path.parent / "validation_report.json"
    )
    try:
        representation = load_json_object(representation_path)
        schema = load_json_object(args.schema)
        report = validate_representation(
            representation,
            schema=schema,
            base_dir=representation_path.parent,
            check_assets=not args.skip_assets,
        )
        write_json_atomic(output_path, report)
    except (RepresentationValidationError, OSError, ValueError) as exc:
        print(f"paper2poster validation: {exc}", file=sys.stderr)
        return 2
    print(str(output_path))
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
