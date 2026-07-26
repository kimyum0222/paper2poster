"""PyMuPDF implementation of the PDF backend contract."""

from __future__ import annotations

from pathlib import Path
import re
import unicodedata

from .base import PDFBackend, ParserError
from ..models import RawDocument, RawPage, TextBlock
from ..reading_order import order_page_blocks


def _normalize_line(value: str) -> str:
    value = unicodedata.normalize("NFC", value)
    return re.sub(r"[ \t]+", " ", value).strip()


def _join_lines(lines: list[str]) -> str:
    result = ""
    for line in lines:
        line = _normalize_line(line)
        if not line:
            continue
        if not result:
            result = line
            continue
        if (
            result.endswith("-")
            and line[0].islower()
            and not result.endswith(" -")
        ):
            result = f"{result[:-1]}{line}"
        else:
            result = f"{result} {line}"
    return result.strip()


def _clean_metadata(metadata: dict) -> dict[str, str]:
    cleaned: dict[str, str] = {}
    for key, value in metadata.items():
        if value is None:
            continue
        normalized = _normalize_line(str(value))
        if normalized:
            cleaned[str(key)] = normalized
    return cleaned


def _has_corrupt_controls(value: str) -> bool:
    return any(
        unicodedata.category(character) == "Cc"
        and character not in "\t\n\r"
        for character in value
    )


class PyMuPDFBackend(PDFBackend):
    name = "pymupdf"

    def extract(self, pdf_path: Path) -> RawDocument:
        try:
            import fitz
        except ImportError as exc:
            raise ParserError(
                "PyMuPDF is not installed. Run "
                "'python -m pip install -r requirements.txt'."
            ) from exc

        source_path = pdf_path.expanduser().resolve()
        if not source_path.is_file():
            raise ParserError(f"Input PDF does not exist: {source_path}")

        try:
            document = fitz.open(source_path)
        except Exception as exc:
            raise ParserError(f"Cannot open PDF '{source_path}': {exc}") from exc

        try:
            if not document.is_pdf:
                raise ParserError(f"Input is not a PDF: {source_path}")
            if document.needs_pass:
                raise ParserError(
                    "Password-protected PDFs are not supported by this "
                    "pipeline yet."
                )
            if document.page_count == 0:
                raise ParserError("The PDF contains no pages.")

            pages: list[RawPage] = []
            pages_with_text = 0
            dropped_corrupt_blocks = 0
            for page_index, page in enumerate(document):
                raw_page, dropped_count = self._extract_page(page, page_index)
                dropped_corrupt_blocks += dropped_count
                pages.append(raw_page)
                character_count = sum(
                    len(re.sub(r"\s+", "", block.text))
                    for block in raw_page.blocks
                )
                if character_count >= 20:
                    pages_with_text += 1

            text_ratio = pages_with_text / document.page_count
            if pages_with_text == 0 or text_ratio <= 0.1:
                pdf_type = "scanned"
            elif text_ratio >= 0.8:
                pdf_type = "digital"
            else:
                pdf_type = "hybrid"

            return RawDocument(
                source_path=source_path,
                pdf_metadata=_clean_metadata(document.metadata or {}),
                pages=tuple(pages),
                pdf_type=pdf_type,
                diagnostics={
                    "text_layer_page_ratio": round(text_ratio, 3),
                    "dropped_corrupt_text_blocks": dropped_corrupt_blocks,
                    "two_column_page_count": sum(
                        page.structure_type == "two_column" for page in pages
                    ),
                },
            )
        finally:
            document.close()

    def _extract_page(self, page, page_index: int) -> tuple[RawPage, int]:
        page_dict = page.get_text("dict", sort=True)
        blocks: list[TextBlock] = []
        dropped_corrupt_blocks = 0

        for raw_block in page_dict.get("blocks", []):
            if raw_block.get("type") != 0:
                continue

            lines: list[str] = []
            weighted_font_total = 0.0
            weighted_character_count = 0
            max_font_size = 0.0
            bold_character_count = 0

            for raw_line in raw_block.get("lines", []):
                line_parts: list[str] = []
                for span in raw_line.get("spans", []):
                    span_text = str(span.get("text", ""))
                    line_parts.append(span_text)
                    visible_characters = len(re.sub(r"\s+", "", span_text))
                    font_size = float(span.get("size", 0.0))
                    weighted_font_total += font_size * visible_characters
                    weighted_character_count += visible_characters
                    max_font_size = max(max_font_size, font_size)
                    font_name = str(span.get("font", "")).lower()
                    if "bold" in font_name or "black" in font_name:
                        bold_character_count += visible_characters
                line_text = "".join(line_parts)
                if line_text.strip():
                    lines.append(line_text)

            text = _join_lines(lines)
            if not text:
                continue
            if _has_corrupt_controls(text):
                dropped_corrupt_blocks += 1
                continue

            bbox_values = raw_block.get("bbox", (0.0, 0.0, 0.0, 0.0))
            bbox = tuple(round(float(value), 3) for value in bbox_values)
            if (
                bbox[3] - bbox[1] > (bbox[2] - bbox[0]) * 1.5
                and bbox[3] - bbox[1] > 80.0
            ):
                continue
            font_size = (
                weighted_font_total / weighted_character_count
                if weighted_character_count
                else max_font_size
            )
            bold_ratio = (
                bold_character_count / weighted_character_count
                if weighted_character_count
                else 0.0
            )

            blocks.append(
                TextBlock(
                    page_index=page_index,
                    order=len(blocks),
                    bbox=bbox,
                    text=text,
                    font_size=round(font_size, 3),
                    max_font_size=round(max_font_size, 3),
                    bold_ratio=round(bold_ratio, 3),
                    line_count=len(lines),
                )
            )

        page_width = round(float(page.rect.width), 3)
        ordered, structure_type, reading_confidence = order_page_blocks(
            blocks,
            page_width=page_width,
        )
        return (
            RawPage(
                index=page_index,
                width=page_width,
                height=round(float(page.rect.height), 3),
                blocks=tuple(ordered),
                structure_type=structure_type,
                reading_order_confidence=reading_confidence,
            ),
            dropped_corrupt_blocks,
        )
