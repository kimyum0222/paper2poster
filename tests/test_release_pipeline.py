from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from build_paper_representation import main as build_main  # noqa: E402
from tests.test_visual_assets import create_visual_pdf  # noqa: E402


class ReleasePipelineTest(unittest.TestCase):
    def test_one_command_builds_and_validates_release_tree(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            pdf_path = root / "paper.pdf"
            output_dir = root / "output"
            create_visual_pdf(pdf_path)

            exit_code = build_main(
                [
                    str(pdf_path),
                    "--output-dir",
                    str(output_dir),
                    "--dpi",
                    "144",
                    "--debug-dpi",
                    "72",
                ]
            )
            self.assertEqual(exit_code, 0)
            self.assertTrue(
                (output_dir / "paper_representation.json").is_file()
            )
            self.assertTrue((output_dir / "figures").is_dir())
            self.assertTrue((output_dir / "tables").is_dir())
            self.assertTrue(
                (output_dir / "intermediate" / "text_structure.json").is_file()
            )
            self.assertTrue(
                (output_dir / "intermediate" / "visual_assets.json").is_file()
            )
            self.assertTrue(
                (output_dir / "intermediate" / "layout.json").is_file()
            )

            report = json.loads(
                (output_dir / "validation_report.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertTrue(report["valid"], report["errors"])
            representation = json.loads(
                (output_dir / "paper_representation.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(
                representation["artifact_type"],
                "paper2poster.representation",
            )
            self.assertTrue(
                representation["document_id"].startswith("sha256:")
            )
            self.assertEqual(
                representation["fusion"]["counts"]["figures"],
                2,
            )
            self.assertEqual(
                representation["fusion"]["counts"]["tables"],
                1,
            )


if __name__ == "__main__":
    unittest.main()
