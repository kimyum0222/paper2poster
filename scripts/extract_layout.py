#!/usr/bin/env python3
"""Extract PDF page structure and positioned text and visual elements."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from paper2poster_layout import LayoutExtractionError, extract_layout
from paper2poster_parser import available_backends
from paper2poster_visuals.io import write_json_atomic


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Extract text-block, figure, and table geometry plus page "
            "column structure without an LLM."
        )
    )
    parser.add_argument("pdf", type=Path, help="Input research paper PDF")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("layout.json"),
        help="Independent layout JSON output",
    )
    parser.add_argument(
        "--visual-assets",
        type=Path,
        help="visual_assets.json or representation containing figures/tables",
    )
    parser.add_argument(
        "--debug-dir",
        type=Path,
        help="Debug directory (default: <output-dir>/.paper2poster-layout-debug)",
    )
    parser.add_argument(
        "--backend",
        default="pymupdf",
        choices=available_backends(),
        help="Registered text-layout backend (default: pymupdf)",
    )
    return parser


def _load_visual_assets(path: Path | None) -> dict | None:
    if path is None:
        return None
    source = path.expanduser().resolve()
    try:
        value = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise LayoutExtractionError(
            f"Cannot read visual assets '{source}': {exc}"
        ) from exc
    if not isinstance(value, dict):
        raise LayoutExtractionError(
            "Visual assets input must be a JSON object."
        )
    return value


def main(argv: list[str] | None = None) -> int:
    args = build_argument_parser().parse_args(argv)
    output_path = args.output.expanduser().resolve()
    debug_dir = (
        args.debug_dir.expanduser().resolve()
        if args.debug_dir
        else output_path.parent / ".paper2poster-layout-debug"
    )
    try:
        result = extract_layout(
            args.pdf,
            visual_assets=_load_visual_assets(args.visual_assets),
            debug_dir=debug_dir,
            backend_name=args.backend,
        )
        write_json_atomic(output_path, result.to_dict())
    except (LayoutExtractionError, OSError, ValueError) as exc:
        print(f"paper2poster layout: {exc}", file=sys.stderr)
        return 1
    print(str(output_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
