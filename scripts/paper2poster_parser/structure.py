"""Build title, author, sections, and paragraphs from positioned text."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
import math
import re
from typing import Iterable

from paper2poster_common import build_source_descriptor

from .models import (
    PaperRepresentation,
    Paragraph,
    RawDocument,
    Section,
    TextBlock,
)


COMMON_LEVEL_ONE_HEADINGS = {
    "abstract",
    "introduction",
    "background",
    "related work",
    "literature review",
    "materials and methods",
    "methods",
    "methodology",
    "experimental setup",
    "experiments",
    "results",
    "results and discussion",
    "discussion",
    "conclusion",
    "conclusions",
    "acknowledgments",
    "acknowledgements",
    "references",
    "bibliography",
    "appendix",
}

AUTHOR_REJECT_TERMS = {
    "abstract",
    "department",
    "university",
    "institute",
    "laboratory",
    "laboratories",
    "school of",
    "college of",
    "received",
    "accepted",
    "published",
    "copyright",
    "doi",
    "http",
    "www.",
    "@",
}

GENERIC_METADATA_VALUES = {
    "",
    "untitled",
    "unknown",
    "anonymous",
    "author",
    "none",
}

CAPTION_RE = re.compile(
    r"^\s*(?:figure|fig\.?|table)\s+[A-Za-z]?\d+",
    flags=re.IGNORECASE,
)


@dataclass(frozen=True)
class Heading:
    title: str
    level: int
    confidence: float
    inline_text: str = ""


def _normalized_key(text: str) -> str:
    text = re.sub(r"\d+", "#", text.casefold())
    text = re.sub(r"\s+", " ", text)
    return text.strip(" \t\r\n-–—|")


def _metadata_value(value: str | None) -> str:
    if not value:
        return ""
    value = re.sub(r"\s+", " ", value).strip()
    if value.casefold() in GENERIC_METADATA_VALUES:
        return ""
    return value


def _weighted_median_font(blocks: Iterable[TextBlock]) -> float:
    weighted: list[tuple[float, int]] = []
    total_weight = 0
    for block in blocks:
        weight = max(1, len(re.sub(r"\s+", "", block.text)))
        weighted.append((block.font_size, weight))
        total_weight += weight
    if not weighted:
        return 10.0
    midpoint = total_weight / 2
    cumulative = 0
    for size, weight in sorted(weighted):
        cumulative += weight
        if cumulative >= midpoint:
            return max(size, 1.0)
    return max(weighted[-1][0], 1.0)


def _detect_repeated_margins(document: RawDocument) -> set[tuple[int, int]]:
    if document.page_count < 2:
        return set()

    occurrences: dict[tuple[str, str], set[int]] = defaultdict(set)
    block_keys: dict[tuple[str, str], list[tuple[int, int]]] = defaultdict(list)
    for page in document.pages:
        for block in page.blocks:
            position = ""
            if block.bbox[1] <= page.height * 0.08:
                position = "header"
            elif block.bbox[3] >= page.height * 0.92:
                position = "footer"
            if not position or len(block.text) > 180:
                continue
            key = (position, _normalized_key(block.text))
            if not key[1]:
                continue
            occurrences[key].add(page.index)
            block_keys[key].append(block.key)

    threshold = max(2, math.ceil(document.page_count * 0.5))
    repeated: set[tuple[int, int]] = set()
    for key, pages in occurrences.items():
        if len(pages) >= threshold:
            repeated.update(block_keys[key])
    return repeated


def _detect_title(
    document: RawDocument, body_font: float
) -> tuple[str, set[tuple[int, int]], float]:
    first_page = document.pages[0]
    candidates = [
        block
        for block in first_page.blocks
        if block.bbox[1] <= first_page.height * 0.48
        and 4 <= len(block.text) <= 400
        and _normalized_key(block.text) not in COMMON_LEVEL_ONE_HEADINGS
    ]
    if not candidates:
        return "", set(), 0.0

    largest_font = max(block.max_font_size for block in candidates)
    threshold = max(body_font * 1.25, largest_font * 0.82)
    large_blocks = [
        block for block in candidates if block.max_font_size >= threshold
    ]
    if not large_blocks:
        return "", set(), 0.0

    def score(block: TextBlock) -> tuple[float, float, int]:
        vertical_preference = -abs(
            block.bbox[1] - first_page.height * 0.18
        )
        return (
            block.max_font_size,
            vertical_preference,
            len(block.text),
        )

    anchor = max(large_blocks, key=score)
    ordered = sorted(large_blocks, key=lambda item: (item.bbox[1], item.bbox[0]))
    selected = [anchor]

    for block in ordered:
        if block.key == anchor.key:
            continue
        same_style = abs(block.max_font_size - anchor.max_font_size) <= 1.5
        vertical_gap = min(
            abs(block.bbox[1] - anchor.bbox[3]),
            abs(anchor.bbox[1] - block.bbox[3]),
        )
        if same_style and vertical_gap <= max(24.0, anchor.max_font_size * 2.2):
            selected.append(block)

    selected.sort(key=lambda item: (item.bbox[1], item.bbox[0]))
    title = " ".join(block.text for block in selected).strip()
    return (
        title,
        {block.key for block in selected},
        max(block.bbox[3] for block in selected),
    )


def _looks_like_author(text: str) -> bool:
    lowered = text.casefold()
    if any(term in lowered for term in AUTHOR_REJECT_TERMS):
        return False
    if len(text) > 240 or text.endswith((".", "?", "!")):
        return False

    words = re.findall(r"[^\W\d_][\w'’-]*", text, flags=re.UNICODE)
    if not 2 <= len(words) <= 24:
        return False
    capitalized = sum(1 for word in words if word[0].isupper())
    has_separator = bool(re.search(r",|;|\band\b|&", text, re.IGNORECASE))
    return has_separator or capitalized / len(words) >= 0.75


def _author_prefix(text: str) -> str:
    """Remove common affiliation/email suffixes from a first-page line."""
    value = re.sub(r"\{[^{}]*@[^{}]*\}", "", text)
    value = re.sub(r"\S+@\S+", "", value)
    affiliation = re.search(
        r"\b(?:department|university|institute|laborator(?:y|ies)|"
        r"school|college|microsoft\s+research|google\s+research|"
        r"meta\s+ai)\b",
        value,
        flags=re.IGNORECASE,
    )
    if affiliation is not None:
        value = value[: affiliation.start()]
    value = re.sub(r"\s+", " ", value)
    return value.strip(" ,;:–—-")


def _detect_author_blocks(
    document: RawDocument,
    *,
    title_keys: set[tuple[int, int]],
    title_bottom: float,
    body_font: float,
) -> tuple[str, set[tuple[int, int]]]:
    first_page = document.pages[0]
    candidates = [
        (block, _author_prefix(block.text))
        for block in first_page.blocks
        if block.key not in title_keys
        and block.bbox[1] >= title_bottom
        and block.bbox[1] <= first_page.height * 0.58
        and block.max_font_size >= body_font * 0.8
        and _looks_like_author(_author_prefix(block.text))
    ]
    if not candidates:
        return "", set()

    candidates.sort(key=lambda item: (item[0].bbox[1], item[0].bbox[0]))
    first = candidates[0]
    selected = [first]
    for block in candidates[1:]:
        gap = block[0].bbox[1] - selected[-1][0].bbox[3]
        if gap <= max(10.0, body_font * 1.5):
            selected.append(block)
        else:
            break
    return (
        " ".join(author_text for _, author_text in selected),
        {block.key for block, _ in selected},
    )


def _explicit_heading(block: TextBlock) -> Heading | None:
    text = block.text.strip()
    if not text or len(text) > 180 or block.line_count > 3:
        return None

    inline_abstract = re.match(
        r"^abstract\s*[:.\-–—]\s*(.+)$",
        text,
        flags=re.IGNORECASE,
    )
    if inline_abstract:
        return Heading(
            title="Abstract",
            level=1,
            confidence=0.98,
            inline_text=inline_abstract.group(1).strip(),
        )

    normalized = re.sub(r"\s+", " ", text.casefold()).strip(" .:")
    if normalized in COMMON_LEVEL_ONE_HEADINGS:
        return Heading(
            title=text.strip(" :"),
            level=1,
            confidence=0.96,
        )

    numbered = re.match(
        r"^\s*(\d+(?:\.\d+)*)(?:[.)]|\s+)\s*(\S.+?)\s*$",
        text,
    )
    if numbered:
        tail = numbered.group(2).strip()
        top_level_number = int(numbered.group(1).split(".", 1)[0])
        if tail[0].isdigit() or (
            text.endswith((".", ";")) and len(text) <= 80
        ) or top_level_number > 30:
            return None
        level = min(4, numbered.group(1).count(".") + 1)
        return Heading(title=text, level=level, confidence=0.97)

    appendix = re.match(
        r"^\s*([A-Z])(?:\.(\d+(?:\.\d+)*))?[.)]?\s+(\S.+?)\s*$",
        text,
    )
    if appendix and (
        "." in text[:5]
        or appendix.group(3).upper() == appendix.group(3)
    ):
        level = 2 if appendix.group(2) else 1
        return Heading(title=text, level=level, confidence=0.94)

    roman = re.match(
        r"^\s*([IVXLC]+)[.)]\s+(\S.+?)\s*$",
        text,
    )
    if roman:
        return Heading(title=text, level=1, confidence=0.94)
    return None


def _is_typographic_heading(block: TextBlock, body_font: float) -> bool:
    text = block.text.strip()
    if not text or len(text) > 160 or block.line_count > 3:
        return False
    if text.startswith(("$", "\\", "\u00a4")):
        return False
    lowered = text.casefold()
    if any(term in lowered for term in ("@", "http://", "https://", "doi:")):
        return False
    if text.endswith((".", "?", "!", ";")) and len(text) > 45:
        return False
    if text.count(",") >= 3:
        return False
    numeric_tokens = re.findall(r"(?<!\w)\d+(?:\.\d+)?(?!\w)", text)
    if len(numeric_tokens) >= 2 and len(text.split()) <= 10:
        return False
    alphabetic = sum(character.isalpha() for character in text)
    if alphabetic / max(1, len(text)) < 0.45:
        return False

    larger = block.max_font_size >= body_font * 1.18
    bold = block.bold_ratio >= 0.55 and block.font_size >= body_font * 0.98
    letters = [character for character in text if character.isalpha()]
    uppercase = bool(letters) and all(
        not character.islower() for character in letters
    )
    uppercase_heading = (
        uppercase
        and len(letters) >= 3
        and len(text) <= 100
        and block.font_size >= body_font * 0.95
    )
    return larger or bold or uppercase_heading


def _can_end_references(title: str) -> bool:
    value = title.strip()
    dotted_appendix = bool(
        re.match(r"^[A-H]\.\s+\S", value)
        and value.count(".") == 1
        and not re.search(r"\[\d+\]|\b(?:19|20)\d{2}\b", value)
        and len(value) <= 100
    )
    uppercase_appendix = bool(
        re.match(r"^[A-H]\s+[A-Z][A-Z0-9 :+\-/]+$", value)
    )
    return dotted_appendix or uppercase_appendix


def _find_headings(
    blocks: list[TextBlock],
    body_font: float,
) -> dict[tuple[int, int], Heading]:
    headings: dict[tuple[int, int], Heading] = {}
    typographic: list[TextBlock] = []
    explicit_font_levels: list[tuple[float, int]] = []

    for block in blocks:
        explicit = _explicit_heading(block)
        if explicit is not None:
            headings[block.key] = explicit
            explicit_font_levels.append((block.max_font_size, explicit.level))
        elif _is_typographic_heading(block, body_font):
            typographic.append(block)

    distinct_sizes = sorted(
        {round(block.max_font_size, 1) for block in typographic},
        reverse=True,
    )
    style_level = {
        size: min(index + 1, 4) for index, size in enumerate(distinct_sizes)
    }

    for block in typographic:
        if block.key in headings:
            continue
        nearest = min(
            explicit_font_levels,
            key=lambda item: abs(item[0] - block.max_font_size),
            default=None,
        )
        if nearest is not None and abs(nearest[0] - block.max_font_size) <= 1.0:
            level = nearest[1]
        else:
            level = style_level[round(block.max_font_size, 1)]
        size_signal = min(
            1.0,
            max(0.0, block.max_font_size / max(body_font, 1.0) - 1.0),
        )
        confidence = round(0.7 + size_signal * 0.18, 3)
        headings[block.key] = Heading(
            title=block.text,
            level=level,
            confidence=confidence,
        )
    return headings


def build_representation(document: RawDocument) -> PaperRepresentation:
    all_blocks = [
        block for page in document.pages for block in page.blocks
    ]
    body_font = _weighted_median_font(all_blocks)
    title, title_keys, title_bottom = _detect_title(document, body_font)
    visible_author, author_keys = _detect_author_blocks(
        document,
        title_keys=title_keys,
        title_bottom=title_bottom,
        body_font=body_font,
    )

    metadata_title = _metadata_value(document.pdf_metadata.get("title"))
    metadata_author = _metadata_value(document.pdf_metadata.get("author"))
    final_title = title or metadata_title or document.source_path.stem
    final_author = metadata_author or visible_author

    repeated_margin_keys = _detect_repeated_margins(document)
    excluded = title_keys | author_keys | repeated_margin_keys
    content_blocks = [
        block for block in all_blocks if block.key not in excluded
    ]
    headings = _find_headings(content_blocks, body_font)
    text_confidence = {
        "digital": 0.99,
        "hybrid": 0.84,
        "scanned": 0.25,
    }.get(document.pdf_type, 0.75)

    sections: list[Section] = []
    current: Section | None = None
    preamble: list[TextBlock] = []

    for block in content_blocks:
        heading = headings.get(block.key)
        if (
            heading is not None
            and current is not None
            and current.title.strip().casefold()
            in {"references", "bibliography"}
            and not _can_end_references(heading.title)
        ):
            heading = None
        if heading is not None:
            if current is not None:
                sections.append(current)
            current = Section(
                title=heading.title,
                level=heading.level,
                heading_page=block.page_index,
                heading_bbox=block.bbox,
                confidence={
                    "text_extraction": text_confidence,
                    "heading_detection": heading.confidence,
                    "reading_order": document.pages[
                        block.page_index
                    ].reading_order_confidence,
                },
            )
            if heading.inline_text:
                current.paragraphs.append(
                    Paragraph(
                        text=heading.inline_text,
                        page_start=block.page_index,
                        page_end=block.page_index,
                        bbox=block.bbox,
                        role="body",
                        confidence={"extraction": text_confidence},
                    )
                )
            continue

        if current is None:
            preamble.append(block)
            continue
        current.paragraphs.append(
            Paragraph(
                text=block.text,
                page_start=block.page_index,
                page_end=block.page_index,
                bbox=block.bbox,
                role=(
                    "caption"
                    if CAPTION_RE.match(block.text)
                    else "body"
                ),
                confidence={
                    "extraction": text_confidence,
                    "reading_order": document.pages[
                        block.page_index
                    ].reading_order_confidence,
                },
            )
        )

    if current is not None:
        sections.append(current)

    if not sections and preamble:
        sections.append(
            Section(
                title="",
                level=1,
                heading_page=preamble[0].page_index,
                heading_bbox=preamble[0].bbox,
                confidence={
                    "text_extraction": text_confidence,
                    "heading_detection": 0.35,
                },
                paragraphs=[
                    Paragraph(
                        text=block.text,
                        page_start=block.page_index,
                        page_end=block.page_index,
                        bbox=block.bbox,
                        role=(
                            "caption"
                            if CAPTION_RE.match(block.text)
                            else "body"
                        ),
                        confidence={
                            "extraction": text_confidence,
                            "reading_order": document.pages[
                                block.page_index
                            ].reading_order_confidence,
                        },
                    )
                    for block in preamble
                ],
            )
        )

    abstract = next(
        (
            "\n\n".join(
                paragraph.text for paragraph in section.paragraphs
            )
            for section in sections
            if section.title.strip().casefold() == "abstract"
        ),
        "",
    )
    author_names = [
        part.strip()
        for part in re.split(r"\s*(?:;|\band\b)\s*", final_author)
        if part.strip()
    ]
    quality_warnings: list[str] = []
    dropped_corrupt = int(
        document.diagnostics.get("dropped_corrupt_text_blocks", 0)
    )
    if document.pdf_type == "scanned":
        quality_warnings.append("NO_USABLE_TEXT_LAYER")
    if dropped_corrupt:
        quality_warnings.append("CORRUPT_TEXT_BLOCKS_DROPPED")
    metadata = {
        "title": final_title,
        "author": final_author,
        "authors": author_names,
        "abstract": abstract,
        "page_count": document.page_count,
        "pdf_type": document.pdf_type,
        "quality": {
            **document.diagnostics,
            "warnings": quality_warnings,
        },
    }
    document_id, source = build_source_descriptor(
        document.source_path,
        page_count=document.page_count,
    )
    return PaperRepresentation(
        document_id=document_id,
        source=source,
        metadata=metadata,
        sections=tuple(sections),
    )
