from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

import fitz


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from paper2poster_visuals import extract_visual_assets  # noqa: E402


class VisualAssetExtractionTest(unittest.TestCase):
    def test_extracts_embedded_vector_figures_and_table(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            pdf_path = root / "visual-paper.pdf"
            assets_dir = root / "paper_assets"
            debug_dir = root / "debug"
            self._create_visual_pdf(pdf_path)

            result = extract_visual_assets(
                pdf_path,
                assets_dir=assets_dir,
                debug_dir=debug_dir,
                path_base=root,
                dpi=144,
                debug_dpi=72,
            ).to_dict()

            figures = {figure["id"]: figure for figure in result["figures"]}
            self.assertIn("Figure 1", figures)
            self.assertIn("Figure 2", figures)
            self.assertIn("embedded raster panel", figures["Figure 1"]["caption"])
            self.assertIn("Figure 1 shows", figures["Figure 1"]["context"])
            self.assertEqual(figures["Figure 2"]["page"], 1)

            for figure in figures.values():
                image_path = root / figure["image_path"]
                self.assertTrue(image_path.is_file())
                self.assertGreater(image_path.stat().st_size, 0)
                self.assertEqual(len(figure["bbox"]), 4)

            tables = {table["id"]: table for table in result["tables"]}
            self.assertIn("Table 1", tables)
            table = tables["Table 1"]
            flattened = " ".join(
                cell for row in table["content"] for cell in row
            )
            self.assertIn("Method", flattened)
            self.assertIn("Proposed", flattened)
            self.assertTrue((root / table["image_path"]).is_file())
            self.assertEqual(table["page"], 2)

            manifest = json.loads(
                (debug_dir / "manifest.json").read_text(encoding="utf-8")
            )
            self.assertEqual(manifest["figure_count"], 2)
            self.assertGreaterEqual(manifest["table_count"], 1)
            self.assertEqual(len(manifest["pages"]), 3)
            self.assertTrue(
                (debug_dir / "pages" / "page-0001.png").is_file()
            )
            self.assertTrue(
                any((debug_dir / "embedded-images").iterdir())
            )

    def test_does_not_promote_in_text_figure_reference(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            pdf_path = root / "figure-reference.pdf"
            document = fitz.open()
            page = document.new_page(width=612, height=792)
            page.insert_textbox(
                fitz.Rect(72, 60, 540, 100),
                "Fig. 6 (middle) shows the behavior discussed in the text.",
                fontsize=10,
            )
            page.draw_rect(fitz.Rect(100, 160, 500, 320))
            page.draw_line(
                fitz.Point(120, 290),
                fitz.Point(470, 190),
                width=2,
            )
            page.insert_text(
                (100, 345),
                "Figure 6. Training behavior across iterations.",
                fontsize=9,
            )
            document.save(pdf_path)
            document.close()

            result = extract_visual_assets(
                pdf_path,
                assets_dir=root / "assets",
                debug_dir=root / "debug",
                path_base=root,
                dpi=144,
                debug_dpi=72,
            ).to_dict()
            self.assertEqual(
                [figure["id"] for figure in result["figures"]],
                ["Figure 6"],
            )

    def test_preserves_captioned_single_column_text_table(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            pdf_path = root / "prompt-table.pdf"
            document = fitz.open()
            page = document.new_page(width=612, height=792)
            page.insert_text(
                (110, 80),
                "Table 9. A long prompt represented as a ruled table.",
                fontsize=9,
            )
            page.draw_line(
                fitz.Point(108, 100),
                fitz.Point(504, 100),
                width=0.8,
            )
            page.insert_textbox(
                fitz.Rect(112, 112, 500, 330),
                (
                    "Instruction: inspect the environment and find the "
                    "requested object. Observation: the object is not in the "
                    "first location. Action: search the second location. "
                    "Observation: the requested object is visible. Action: "
                    "select it and return the grounded result."
                ),
                fontsize=9,
            )
            page.draw_line(
                fitz.Point(108, 350),
                fitz.Point(504, 350),
                width=0.8,
            )
            document.save(pdf_path)
            document.close()

            result = extract_visual_assets(
                pdf_path,
                assets_dir=root / "assets",
                debug_dir=root / "debug",
                path_base=root,
                dpi=144,
                debug_dpi=72,
            ).to_dict()
            table = next(
                table
                for table in result["tables"]
                if table["id"] == "Table 9"
            )
            self.assertEqual(
                table["extraction_method"],
                "captioned_ruled_text_region",
            )
            self.assertEqual(len(table["content"]), 1)
            self.assertIn("Instruction", table["content"][0][0])
            self.assertLess(table["confidence"]["extraction"], 0.8)

    @staticmethod
    def _create_visual_pdf(pdf_path: Path) -> None:
        document = fitz.open()

        embedded_page = document.new_page(width=612, height=792)
        embedded_page.insert_textbox(
            fitz.Rect(72, 48, 540, 88),
            (
                "Figure 1 shows an embedded image used to test direct image "
                "evidence and rendered crops."
            ),
            fontsize=10,
        )
        pixmap = fitz.Pixmap(
            fitz.csRGB,
            fitz.IRect(0, 0, 120, 80),
            False,
        )
        pixmap.clear_with(160)
        embedded_page.insert_image(
            fitz.Rect(100, 105, 500, 245),
            pixmap=pixmap,
        )
        embedded_page.insert_text(
            (100, 270),
            "Figure 1. An embedded raster panel.",
            fontsize=9,
        )

        vector_page = document.new_page(width=612, height=792)
        vector_page.insert_textbox(
            fitz.Rect(72, 48, 540, 88),
            (
                "Figure 2 illustrates a vector chart assembled from paths "
                "and text labels."
            ),
            fontsize=10,
        )
        vector_page.draw_rect(
            fitz.Rect(90, 110, 520, 250),
            color=(0, 0, 0),
            width=1.2,
        )
        vector_page.draw_line(
            fitz.Point(120, 225),
            fitz.Point(480, 135),
            color=(0.1, 0.3, 0.8),
            width=3,
        )
        vector_page.draw_line(
            fitz.Point(120, 205),
            fitz.Point(480, 175),
            color=(0.8, 0.2, 0.2),
            width=3,
        )
        vector_page.insert_text((105, 238), "0", fontsize=8)
        vector_page.insert_text((470, 238), "100", fontsize=8)
        vector_page.insert_text(
            (90, 276),
            "Figure 2. A vector chart with text labels.",
            fontsize=9,
        )

        table_page = document.new_page(width=612, height=792)
        table_page.insert_text(
            (72, 86),
            "Table 1. Evaluation results.",
            fontsize=9,
        )
        x_positions = [72, 220, 368, 516]
        y_positions = [110, 145, 180, 215]
        for x_position in x_positions:
            table_page.draw_line(
                fitz.Point(x_position, y_positions[0]),
                fitz.Point(x_position, y_positions[-1]),
                color=(0, 0, 0),
                width=0.8,
            )
        for y_position in y_positions:
            table_page.draw_line(
                fitz.Point(x_positions[0], y_position),
                fitz.Point(x_positions[-1], y_position),
                color=(0, 0, 0),
                width=0.8,
            )
        rows = [
            ("Method", "Accuracy", "Time"),
            ("Baseline", "82.0", "14"),
            ("Proposed", "91.5", "9"),
        ]
        for row_index, row in enumerate(rows):
            baseline = y_positions[row_index] + 22
            for column_index, cell in enumerate(row):
                table_page.insert_text(
                    (x_positions[column_index] + 6, baseline),
                    cell,
                    fontsize=9,
                )

        document.save(pdf_path)
        document.close()


def create_visual_pdf(pdf_path: Path) -> None:
    """Create the shared synthetic visual-paper fixture."""
    VisualAssetExtractionTest._create_visual_pdf(pdf_path)


if __name__ == "__main__":
    unittest.main()
