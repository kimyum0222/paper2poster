#!/usr/bin/env python3
"""Parse a research PDF into a basic structured paper representation."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

from paper2poster_parser import ParserError, available_backends, parse_pdf


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Extract PDF metadata, title, abstract, sections, subsections, "
            "and paragraphs without using an LLM."
        )
    )
    parser.add_argument("pdf", type=Path, help="Input research paper PDF")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("paper_representation.json"),
        help="Output JSON path (default: paper_representation.json)",
    )
    parser.add_argument(
        "--backend",
        default="pymupdf",
        choices=available_backends(),
        help="Registered PDF parsing backend (default: pymupdf)",
    )
    parser.add_argument(
        "--compact",
        action="store_true",
        help="Write compact JSON instead of indented JSON",
    )
    return parser


def write_json_atomic(output_path: Path, data: dict, *, compact: bool) -> None:
    output_path = output_path.expanduser().resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=output_path.parent,
            prefix=f".{output_path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary_path = Path(handle.name)
            json.dump(
                data,
                handle,
                ensure_ascii=False,
                indent=None if compact else 2,
                separators=(",", ":") if compact else None,
            )
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_path, output_path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def main(argv: list[str] | None = None) -> int:
    args = build_argument_parser().parse_args(argv)
    try:
        representation = parse_pdf(args.pdf, backend_name=args.backend)
        write_json_atomic(
            args.output,
            representation.to_dict(),
            compact=args.compact,
        )
    except (ParserError, OSError, ValueError) as exc:
        print(f"paper2poster: {exc}", file=sys.stderr)
        return 1

    print(str(args.output.expanduser().resolve()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
