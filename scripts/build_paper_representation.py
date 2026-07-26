#!/usr/bin/env python3
"""Run the complete deterministic Paper2Poster parsing pipeline."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from paper2poster_common import file_sha256
from paper2poster_common.validation import (
    RepresentationValidationError,
    load_json_object,
    validate_representation,
)
from paper2poster_fusion import FusionError, fuse_representation
from paper2poster_layout import LayoutExtractionError, extract_layout
from paper2poster_parser import ParserError, available_backends, parse_pdf
from paper2poster_visuals import (
    VisualExtractionError,
    extract_visual_assets,
)
from paper2poster_visuals.io import relative_posix, write_json_atomic


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = (
    PROJECT_ROOT / "references" / "paper-representation.schema.json"
)


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Build paper_representation.json, figures/, tables/, preserved "
            "intermediate JSON, debug evidence, and a validation report."
        )
    )
    parser.add_argument("pdf", type=Path, help="Input research paper PDF")
    parser.add_argument(
        "-o",
        "--output-dir",
        type=Path,
        default=Path("paper2poster-output"),
        help="Output directory (default: paper2poster-output)",
    )
    parser.add_argument(
        "--backend",
        default="pymupdf",
        choices=available_backends(),
        help="Registered text backend",
    )
    parser.add_argument(
        "--dpi",
        type=int,
        default=200,
        help="Figure and table crop DPI",
    )
    parser.add_argument(
        "--debug-dpi",
        type=int,
        default=110,
        help="Full-page debug render DPI",
    )
    parser.add_argument(
        "--include-uncaptioned-tables",
        action="store_true",
        help="Opt in to lower-precision captionless table promotion",
    )
    return parser


def _artifact_source(path: Path, base: Path) -> dict[str, str]:
    return {
        "path": relative_posix(path, base),
        "sha256": file_sha256(path),
    }


def main(argv: list[str] | None = None) -> int:
    args = build_argument_parser().parse_args(argv)
    pdf_path = args.pdf.expanduser().resolve()
    output_dir = args.output_dir.expanduser().resolve()
    intermediate_dir = output_dir / "intermediate"
    debug_dir = output_dir / "debug"
    text_path = intermediate_dir / "text_structure.json"
    visual_path = intermediate_dir / "visual_assets.json"
    layout_path = intermediate_dir / "layout.json"
    final_path = output_dir / "paper_representation.json"
    report_path = output_dir / "validation_report.json"

    try:
        output_dir.mkdir(parents=True, exist_ok=True)
        intermediate_dir.mkdir(parents=True, exist_ok=True)

        text_result = parse_pdf(
            pdf_path,
            backend_name=args.backend,
        ).to_dict()
        write_json_atomic(text_path, text_result)

        visual_result = extract_visual_assets(
            pdf_path,
            assets_dir=output_dir,
            debug_dir=debug_dir / "visual",
            path_base=output_dir,
            dpi=args.dpi,
            debug_dpi=args.debug_dpi,
            include_uncaptioned_tables=args.include_uncaptioned_tables,
        ).to_dict()
        write_json_atomic(visual_path, visual_result)

        layout_result = extract_layout(
            pdf_path,
            visual_assets=visual_result,
            debug_dir=debug_dir / "layout",
            backend_name=args.backend,
        ).to_dict()
        write_json_atomic(layout_path, layout_result)

        sources = {
            "text": _artifact_source(text_path, output_dir),
            "visuals": _artifact_source(visual_path, output_dir),
            "layout": _artifact_source(layout_path, output_dir),
        }
        representation, fusion_debug = fuse_representation(
            text_result=text_result,
            visual_result=visual_result,
            layout_result=layout_result,
            sources=sources,
        )
        write_json_atomic(final_path, representation)
        write_json_atomic(
            debug_dir / "fusion" / "matches.json",
            fusion_debug["text_layout_matches"],
        )
        write_json_atomic(
            debug_dir / "fusion" / "warnings.json",
            fusion_debug["warnings"],
        )

        report = validate_representation(
            representation,
            schema=load_json_object(SCHEMA_PATH),
            base_dir=output_dir,
            check_assets=True,
        )
        write_json_atomic(report_path, report)
        write_json_atomic(
            output_dir / "build_manifest.json",
            {
                "valid": report["valid"],
                "document_id": representation["document_id"],
                "output": "paper_representation.json",
                "validation_report": "validation_report.json",
                "figures_dir": "figures",
                "tables_dir": "tables",
                "intermediate_dir": "intermediate",
                "debug_dir": "debug",
                "counts": representation["fusion"]["counts"],
            },
        )
    except (
        ParserError,
        VisualExtractionError,
        LayoutExtractionError,
        FusionError,
        RepresentationValidationError,
        OSError,
        ValueError,
    ) as exc:
        print(f"paper2poster build: {exc}", file=sys.stderr)
        return 2

    print(str(final_path))
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
