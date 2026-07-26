from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

import fitz


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from paper2poster_fusion import FusionError, fuse_representation  # noqa: E402
from paper2poster_layout import extract_layout  # noqa: E402
from paper2poster_parser import parse_pdf  # noqa: E402
from paper2poster_visuals import extract_visual_assets  # noqa: E402
from tests.test_visual_assets import create_visual_pdf  # noqa: E402


class LayoutAndFusionTest(unittest.TestCase):
    def test_detects_two_column_page_structure(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            pdf_path = root / "two-column.pdf"
            document = fitz.open()
            page = document.new_page(width=612, height=792)
            blocks = [
                (
                    fitz.Rect(54, 90, 280, 160),
                    "Left column first paragraph with enough text.",
                ),
                (
                    fitz.Rect(54, 190, 280, 260),
                    "Left column second paragraph with enough text.",
                ),
                (
                    fitz.Rect(332, 90, 558, 160),
                    "Right column first paragraph with enough text.",
                ),
                (
                    fitz.Rect(332, 190, 558, 260),
                    "Right column second paragraph with enough text.",
                ),
            ]
            for rectangle, text in blocks:
                page.insert_textbox(rectangle, text, fontsize=10)
            document.save(pdf_path)
            document.close()

            result = extract_layout(
                pdf_path,
                visual_assets=None,
                debug_dir=root / "layout-debug",
            ).to_dict()
            page_layout = result["layout"]["pages"][0]

            self.assertEqual(
                page_layout["structure"]["type"],
                "two_column",
            )
            self.assertEqual(
                len(page_layout["structure"]["columns"]),
                2,
            )
            self.assertGreater(
                page_layout["structure"]["confidence"],
                0.75,
            )
            self.assertEqual(
                [element["reading_order"] for element in page_layout["elements"]],
                list(range(len(page_layout["elements"]))),
            )

    def test_fuses_text_visual_and_layout_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            pdf_path = root / "visual-paper.pdf"
            create_visual_pdf(pdf_path)

            text_result = parse_pdf(pdf_path).to_dict()
            visual_result = extract_visual_assets(
                pdf_path,
                assets_dir=root / "assets",
                debug_dir=root / "visual-debug",
                path_base=root,
                dpi=144,
                debug_dpi=72,
            ).to_dict()
            layout_result = extract_layout(
                pdf_path,
                visual_assets=visual_result,
                debug_dir=root / "layout-debug",
            ).to_dict()
            fused, debug = fuse_representation(
                text_result=text_result,
                visual_result=visual_result,
                layout_result=layout_result,
                sources={
                    "text": {"path": "text.json", "sha256": "a"},
                    "visuals": {"path": "visuals.json", "sha256": "b"},
                    "layout": {"path": "layout.json", "sha256": "c"},
                },
            )

            self.assertEqual(fused["schema_version"], "1.0.0")
            self.assertEqual(len(fused["layout"]["pages"]), 3)
            self.assertEqual(fused["fusion"]["counts"]["figures"], 2)
            self.assertEqual(fused["fusion"]["counts"]["tables"], 1)
            self.assertGreater(
                fused["fusion"]["confidence"]["overall"],
                0.75,
            )

            figure = fused["figures"][0]
            self.assertIn("layout_element_id", figure)
            self.assertEqual(figure["confidence"]["layout_match"], 1.0)
            self.assertGreater(figure["confidence"]["extraction"], 0.8)

            table = fused["tables"][0]
            self.assertIn("layout_element_id", table)
            self.assertEqual(table["confidence"]["layout_match"], 1.0)
            self.assertGreater(table["confidence"]["caption_match"], 0.8)

            text_elements = [
                element
                for page in fused["layout"]["pages"]
                for element in page["elements"]
                if element["type"] == "text"
            ]
            self.assertTrue(text_elements)
            self.assertTrue(
                all(len(element["bbox"]) == 4 for element in text_elements)
            )
            self.assertTrue(
                (root / "layout-debug" / "manifest.json").is_file()
            )
            self.assertEqual(debug["warnings"], [])

    def test_rejects_fusion_inputs_from_different_pdfs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            first_pdf = root / "first.pdf"
            second_pdf = root / "second.pdf"
            create_visual_pdf(first_pdf)
            create_visual_pdf(second_pdf)
            second_document = fitz.open(second_pdf)
            second_document.set_metadata({"title": "Different source"})
            rewritten = root / "rewritten.pdf"
            second_document.save(rewritten)
            second_document.close()

            text_result = parse_pdf(first_pdf).to_dict()
            visual_result = extract_visual_assets(
                rewritten,
                assets_dir=root / "assets",
                debug_dir=root / "visual-debug",
                path_base=root,
                dpi=144,
                debug_dpi=72,
            ).to_dict()
            layout_result = extract_layout(
                first_pdf,
                visual_assets=None,
                debug_dir=root / "layout-debug",
            ).to_dict()
            with self.assertRaises(FusionError):
                fuse_representation(
                    text_result=text_result,
                    visual_result=visual_result,
                    layout_result=layout_result,
                    sources={},
                )


if __name__ == "__main__":
    unittest.main()
