#!/usr/bin/env python3
"""Extract figures and tables and merge them into a paper representation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from paper2poster_visuals import (
    VisualExtractionError,
    extract_visual_assets,
)
from paper2poster_visuals.io import write_json_atomic


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Extract captioned figures and structured tables without an LLM. "
            "Save page renders and detector evidence for debugging."
        )
    )
    parser.add_argument("pdf", type=Path, help="Input research paper PDF")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("paper_representation.json"),
        help="Output or merged paper representation JSON",
    )
    parser.add_argument(
        "--representation",
        type=Path,
        help="Existing paper_representation.json to augment",
    )
    parser.add_argument(
        "--assets-dir",
        type=Path,
        help="Asset directory (default: <output-dir>/paper_assets)",
    )
    parser.add_argument(
        "--debug-dir",
        type=Path,
        help="Debug directory (default: <output-dir>/.paper2poster-debug)",
    )
    parser.add_argument(
        "--dpi",
        type=int,
        default=200,
        help="Figure and table crop resolution (default: 200)",
    )
    parser.add_argument(
        "--debug-dpi",
        type=int,
        default=110,
        help="Full-page debug render resolution (default: 110)",
    )
    parser.add_argument(
        "--include-uncaptioned-tables",
        action="store_true",
        help=(
            "Promote structurally detected tables without a Table N caption; "
            "disabled by default to reduce chart/diagram false positives"
        ),
    )
    return parser


def _load_representation(path: Path | None) -> dict:
    if path is None:
        return {}
    source = path.expanduser().resolve()
    try:
        value = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise VisualExtractionError(
            f"Cannot read representation '{source}': {exc}"
        ) from exc
    if not isinstance(value, dict):
        raise VisualExtractionError(
            "The existing representation must be a JSON object."
        )
    return value


def main(argv: list[str] | None = None) -> int:
    args = build_argument_parser().parse_args(argv)
    output_path = args.output.expanduser().resolve()
    output_dir = output_path.parent
    assets_dir = (
        args.assets_dir.expanduser().resolve()
        if args.assets_dir
        else output_dir / "paper_assets"
    )
    debug_dir = (
        args.debug_dir.expanduser().resolve()
        if args.debug_dir
        else output_dir / ".paper2poster-debug"
    )

    try:
        representation = _load_representation(args.representation)
        visual_assets = extract_visual_assets(
            args.pdf,
            assets_dir=assets_dir,
            debug_dir=debug_dir,
            path_base=output_dir,
            dpi=args.dpi,
            debug_dpi=args.debug_dpi,
            include_uncaptioned_tables=args.include_uncaptioned_tables,
        )
        representation.update(visual_assets.to_dict())
        write_json_atomic(output_path, representation)
    except (VisualExtractionError, OSError, ValueError) as exc:
        print(f"paper2poster visuals: {exc}", file=sys.stderr)
        return 1

    print(str(output_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
