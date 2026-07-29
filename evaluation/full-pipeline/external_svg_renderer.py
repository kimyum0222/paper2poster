#!/usr/bin/env python3
"""Regression driver for the formal Module 4 template-aware SVG Renderer.

This file intentionally contains no rendering or semantic-asset fallback.
It maps each evaluation paper to its selected template, then supplies exactly
the five formal Renderer inputs.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module4.svg_renderer import build_render_outputs  # noqa: E402


CASES = {
    "react": "story_flow",
    "resnet": "central_method",
    "llama": "three_column",
}


def main() -> int:
    results: dict[str, object] = {}
    evaluation_root = PROJECT_ROOT / "evaluation" / "full-pipeline"
    for case_name, layout_type in CASES.items():
        output = evaluation_root / case_name / "output"
        template = (
            PROJECT_ROOT
            / "module4"
            / "templates"
            / layout_type
            / "template.json"
        )
        svg_path, manifest, report, preview_path = build_render_outputs(
            template,
            output / "layout.json",
            output / "text_layout.json",
            output / "poster_content.json",
            output / "poster_assets.json",
            svg_output_path=output / "poster.svg",
            manifest_output_path=output / "render_manifest.json",
            report_output_path=output / "render_report.json",
            preview_output_path=output / "preview.png",
            preview_dpi=96.0,
        )
        results[case_name] = {
            "template_id": manifest["template"]["template_id"],
            "topology_kind": manifest["template"]["topology_kind"],
            "visual_count": manifest["quality"]["visual_count"],
            "text_count": manifest["quality"]["text_count"],
            "valid": report["valid"],
            "svg": svg_path.relative_to(PROJECT_ROOT).as_posix(),
            "preview": preview_path.relative_to(PROJECT_ROOT).as_posix(),
        }
    print(json.dumps(results, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
