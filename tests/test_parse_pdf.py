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

from paper2poster_parser import parse_pdf  # noqa: E402
from parse_pdf import write_json_atomic  # noqa: E402


class PDFParsingPipelineTest(unittest.TestCase):
    def test_extracts_metadata_and_section_hierarchy(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            temporary_path = Path(temporary_directory)
            pdf_path = temporary_path / "paper.pdf"
            output_path = temporary_path / "paper_representation.json"
            self._create_sample_pdf(pdf_path)

            representation = parse_pdf(pdf_path)
            write_json_atomic(
                output_path,
                representation.to_dict(),
                compact=False,
            )
            result = json.loads(output_path.read_text(encoding="utf-8"))

            self.assertEqual(
                result["metadata"]["title"],
                "Reliable PDF Parsing for Research Papers",
            )
            self.assertEqual(
                result["metadata"]["author"],
                "Alice Example; Bob Researcher",
            )
            self.assertEqual(result["metadata"]["page_count"], 2)
            self.assertEqual(result["metadata"]["pdf_type"], "digital")

            sections = {
                section["title"]: section for section in result["sections"]
            }
            self.assertIn("Abstract", sections)
            self.assertIn("1. Introduction", sections)
            self.assertIn("1.1 Motivation", sections)
            self.assertIn("2. Methods", sections)
            self.assertEqual(sections["1.1 Motivation"]["level"], 2)
            self.assertIn(
                "structured representation",
                sections["Abstract"]["text"],
            )
            self.assertGreaterEqual(
                len(sections["1. Introduction"]["paragraphs"]),
                1,
            )
            self.assertEqual(sections["2. Methods"]["page_start"], 1)

    def test_classifies_pdf_without_text_layer_as_scanned(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            pdf_path = Path(temporary_directory) / "scanned.pdf"
            document = fitz.open()
            document.new_page(width=612, height=792)
            document.save(pdf_path)
            document.close()

            result = parse_pdf(pdf_path).to_dict()

            self.assertEqual(result["metadata"]["pdf_type"], "scanned")
            self.assertEqual(result["metadata"]["page_count"], 1)
            self.assertEqual(result["sections"], [])

    def test_uses_column_reading_order_for_section_text(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            pdf_path = Path(temporary_directory) / "columns.pdf"
            document = fitz.open()
            page = document.new_page(width=612, height=792)
            page.insert_text(
                (100, 60),
                "Two Column Parsing",
                fontsize=18,
                fontname="hebo",
            )
            page.insert_text(
                (54, 110),
                "1 Introduction",
                fontsize=13,
                fontname="hebo",
            )
            page.insert_textbox(
                fitz.Rect(54, 130, 280, 220),
                "LEFT_COLUMN_BODY must remain in the introduction section.",
                fontsize=10,
            )
            page.insert_text(
                (332, 110),
                "2 Methods",
                fontsize=13,
                fontname="hebo",
            )
            page.insert_textbox(
                fitz.Rect(332, 130, 558, 220),
                "RIGHT_COLUMN_BODY belongs to methods after the left column.",
                fontsize=10,
            )
            page.insert_textbox(
                fitz.Rect(54, 250, 280, 330),
                "A second left paragraph provides enough column evidence.",
                fontsize=10,
            )
            page.insert_textbox(
                fitz.Rect(332, 250, 558, 330),
                "A second right paragraph provides enough column evidence.",
                fontsize=10,
            )
            document.save(pdf_path)
            document.close()

            result = parse_pdf(pdf_path).to_dict()
            titles = [section["title"] for section in result["sections"]]
            self.assertLess(
                titles.index("1 Introduction"),
                titles.index("2 Methods"),
            )
            introduction = next(
                section
                for section in result["sections"]
                if section["title"] == "1 Introduction"
            )
            methods = next(
                section
                for section in result["sections"]
                if section["title"] == "2 Methods"
            )
            self.assertIn("LEFT_COLUMN_BODY", introduction["text"])
            self.assertNotIn("RIGHT_COLUMN_BODY", introduction["text"])
            self.assertIn("RIGHT_COLUMN_BODY", methods["text"])
            self.assertEqual(
                result["metadata"]["quality"]["two_column_page_count"],
                1,
            )

    def test_ignores_rotated_repository_header_as_title(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            pdf_path = Path(temporary_directory) / "header.pdf"
            document = fitz.open()
            page = document.new_page(width=612, height=792)
            page.insert_text(
                (25, 620),
                "arXiv:0000.00000v1",
                fontsize=20,
                rotate=90,
            )
            page.insert_text(
                (90, 90),
                "The Actual Research Paper Title",
                fontsize=18,
                fontname="hebo",
            )
            page.insert_text(
                (90, 125),
                "Alice Example and Bob Example",
                fontsize=11,
            )
            page.insert_text(
                (90, 180),
                "Abstract",
                fontsize=13,
                fontname="hebo",
            )
            page.insert_textbox(
                fitz.Rect(90, 195, 520, 260),
                "This abstract supplies a valid digital text layer.",
                fontsize=10,
            )
            document.save(pdf_path)
            document.close()

            metadata = parse_pdf(pdf_path).to_dict()["metadata"]
            self.assertEqual(
                metadata["title"],
                "The Actual Research Paper Title",
            )

    @staticmethod
    def _create_sample_pdf(pdf_path: Path) -> None:
        document = fitz.open()
        document.set_metadata(
            {
                "title": "Reliable PDF Parsing for Research Papers",
                "author": "Alice Example; Bob Researcher",
            }
        )

        first_page = document.new_page(width=612, height=792)
        first_page.insert_text(
            (72, 82),
            "Reliable PDF Parsing for Research Papers",
            fontsize=20,
            fontname="hebo",
        )
        first_page.insert_text(
            (72, 112),
            "Alice Example and Bob Researcher",
            fontsize=11,
        )
        first_page.insert_text(
            (72, 158),
            "Abstract",
            fontsize=14,
            fontname="hebo",
        )
        first_page.insert_textbox(
            fitz.Rect(72, 174, 540, 228),
            (
                "This paper presents a structured representation for "
                "reliable local PDF parsing."
            ),
            fontsize=10,
        )
        first_page.insert_text(
            (72, 268),
            "1. Introduction",
            fontsize=14,
            fontname="hebo",
        )
        first_page.insert_textbox(
            fitz.Rect(72, 284, 540, 345),
            (
                "Research papers contain metadata, headings, and paragraphs "
                "that should remain connected."
            ),
            fontsize=10,
        )
        first_page.insert_text(
            (72, 385),
            "1.1 Motivation",
            fontsize=12,
            fontname="hebo",
        )
        first_page.insert_textbox(
            fitz.Rect(72, 401, 540, 462),
            (
                "Plain text extraction loses the hierarchy needed by "
                "downstream agents."
            ),
            fontsize=10,
        )

        second_page = document.new_page(width=612, height=792)
        second_page.insert_text(
            (72, 82),
            "2. Methods",
            fontsize=14,
            fontname="hebo",
        )
        second_page.insert_textbox(
            fitz.Rect(72, 98, 540, 170),
            (
                "The parser uses font and numbering signals while preserving "
                "paragraph order and page indexes."
            ),
            fontsize=10,
        )
        document.save(pdf_path)
        document.close()


if __name__ == "__main__":
    unittest.main()
