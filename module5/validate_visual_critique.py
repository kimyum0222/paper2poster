"""Independent deterministic validator for Module 5 visual critiques."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from module3.common import load_json_object, write_json_atomic
from module5.common import (
    BundlePaths,
    Module5Error,
    load_bundle,
    validation_report,
)
from module5.visual_critic import _add_bundle_arguments, _bundle_from_args
from module5.visual_critic import _assert_safe_destinations


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate a visual_critique.json against its locked input bundle"
    )
    parser.add_argument("--critique", required=True, type=Path)
    _add_bundle_arguments(parser)
    parser.add_argument("--output", required=True, type=Path)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        critique_path = args.critique.expanduser().resolve()
        bundle_paths = _bundle_from_args(args)
        output_path = args.output.expanduser().resolve()
        _assert_safe_destinations(
            bundle_paths,
            {"validation report": output_path},
        )
        if output_path == critique_path:
            raise Module5Error(
                "Refusing to overwrite visual_critique.json with its validation report"
            )
        critique = load_json_object(critique_path)
        bundle = load_bundle(bundle_paths)
        report = validation_report(
            critique,
            bundle,
            critique_path=critique_path,
        )
        write_json_atomic(output_path, report)
        print(output_path)
        return 0 if report["valid"] else 1
    except Module5Error as exc:
        print(f"Module 5 validation error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
