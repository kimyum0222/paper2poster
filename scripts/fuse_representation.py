#!/usr/bin/env python3
"""Fuse text, visual, and layout JSON into paper_representation.json."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

from paper2poster_fusion import FusionError, fuse_representation
from paper2poster_visuals.io import relative_posix, write_json_atomic


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Fuse independent text, visual, and layout outputs without "
            "calling an LLM."
        )
    )
    parser.add_argument(
        "--text",
        type=Path,
        required=True,
        help="Independent text extraction JSON",
    )
    parser.add_argument(
        "--visuals",
        type=Path,
        required=True,
        help="Independent figure and table extraction JSON",
    )
    parser.add_argument(
        "--layout",
        type=Path,
        required=True,
        help="Independent layout extraction JSON",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("paper_representation.json"),
        help="Final fused paper representation",
    )
    parser.add_argument(
        "--debug-dir",
        type=Path,
        help="Debug directory (default: <output-dir>/.paper2poster-fusion-debug)",
    )
    return parser


def _load_json(path: Path, label: str) -> dict[str, Any]:
    source = path.expanduser().resolve()
    try:
        value = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise FusionError(f"Cannot read {label} input '{source}': {exc}") from exc
    if not isinstance(value, dict):
        raise FusionError(f"The {label} input must be a JSON object.")
    return value


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _source_descriptor(path: Path, base: Path) -> dict[str, str]:
    source = path.expanduser().resolve()
    return {
        "path": relative_posix(source, base),
        "sha256": _sha256(source),
    }


def main(argv: list[str] | None = None) -> int:
    args = build_argument_parser().parse_args(argv)
    output_path = args.output.expanduser().resolve()
    output_dir = output_path.parent
    debug_dir = (
        args.debug_dir.expanduser().resolve()
        if args.debug_dir
        else output_dir / ".paper2poster-fusion-debug"
    )
    try:
        text_path = args.text.expanduser().resolve()
        visual_path = args.visuals.expanduser().resolve()
        layout_path = args.layout.expanduser().resolve()
        sources = {
            "text": _source_descriptor(text_path, output_dir),
            "visuals": _source_descriptor(visual_path, output_dir),
            "layout": _source_descriptor(layout_path, output_dir),
        }
        result, debug = fuse_representation(
            text_result=_load_json(text_path, "text"),
            visual_result=_load_json(visual_path, "visual"),
            layout_result=_load_json(layout_path, "layout"),
            sources=sources,
        )
        write_json_atomic(output_path, result)
        write_json_atomic(debug_dir / "matches.json", debug["text_layout_matches"])
        write_json_atomic(debug_dir / "warnings.json", debug["warnings"])
        write_json_atomic(
            debug_dir / "manifest.json",
            {
                "sources": sources,
                "counts": debug["counts"],
                "confidence": debug["confidence"],
                "output": relative_posix(output_path, debug_dir),
            },
        )
    except (FusionError, OSError, ValueError) as exc:
        print(f"paper2poster fusion: {exc}", file=sys.stderr)
        return 1
    print(str(output_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
