"""Deterministic Unicode-aware text measurement and wrapping.

The module estimates glyph advances without depending on host fonts. Font
sizes and measured widths are expressed in typographic points; callers convert
the results to the layout canvas unit.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
import unicodedata


POINTS_PER_INCH = 72.0
PIXELS_PER_INCH = 96.0
TOKEN_PATTERN = re.compile(r"\s+|\S+", re.UNICODE)


@dataclass(frozen=True, slots=True)
class TypographyStyle:
    """Resolved typography properties for one content role."""

    font_family: str
    font_size: float
    font_weight: int
    line_height: float
    alignment: str
    block_gap: float


@dataclass(frozen=True, slots=True)
class WrappedText:
    """One deterministic wrapping result measured in points."""

    lines: tuple[str, ...]
    line_widths: tuple[float, ...]
    max_line_width: float
    glyph_overflow: bool


class UnicodeTextMeasurer:
    """Estimate advances using Unicode categories and East Asian width."""

    name = "unicode_width_estimator"
    version = "1.0.0"
    mode = "estimated"

    def measure(
        self,
        text: str,
        *,
        font_size: float,
        font_weight: int = 400,
    ) -> float:
        """Return estimated text width in points."""
        if font_size <= 0:
            raise ValueError("font_size must be positive")
        weight_factor = (
            1.035
            if font_weight >= 700
            else 1.02
            if font_weight >= 600
            else 1.0
        )
        advance_em = sum(_advance_em(character) for character in text)
        return advance_em * font_size * weight_factor


def _advance_em(character: str) -> float:
    if character in {"\n", "\r", "\u200b", "\u200d"}:
        return 0.0
    category = unicodedata.category(character)
    if category.startswith("M") or category == "Cf":
        return 0.0
    if character.isspace():
        return 0.33
    if unicodedata.east_asian_width(character) in {"W", "F"}:
        return 1.0
    if category == "So":
        return 1.0
    if category.startswith("P"):
        return 0.35 if character in ".,:;!'`|iIl" else 0.5
    if character.isupper():
        return 0.66
    if character.islower():
        return 0.54
    if character.isdigit():
        return 0.56
    if category.startswith("S"):
        return 0.65
    return 0.6


def grapheme_clusters(text: str) -> tuple[str, ...]:
    """Return conservative grapheme-like clusters without external packages."""
    clusters: list[str] = []
    join_next = False
    for character in text:
        category = unicodedata.category(character)
        variation_selector = (
            "\ufe00" <= character <= "\ufe0f"
            or "\U000e0100" <= character <= "\U000e01ef"
        )
        if (
            clusters
            and (
                category.startswith("M")
                or variation_selector
                or character == "\u200d"
                or join_next
            )
        ):
            clusters[-1] += character
        else:
            clusters.append(character)
        join_next = character == "\u200d"
    return tuple(clusters)


def _split_oversized_token(
    token: str,
    *,
    max_width: float,
    font_size: float,
    font_weight: int,
    measurer: UnicodeTextMeasurer,
) -> tuple[tuple[str, ...], bool]:
    pieces: list[str] = []
    current = ""
    glyph_overflow = False
    for cluster in grapheme_clusters(token):
        candidate = current + cluster
        candidate_width = measurer.measure(
            candidate,
            font_size=font_size,
            font_weight=font_weight,
        )
        if current and candidate_width > max_width:
            pieces.append(current)
            current = cluster
        elif not current and candidate_width > max_width:
            pieces.append(cluster)
            glyph_overflow = True
            current = ""
        else:
            current = candidate
    if current:
        pieces.append(current)
    return tuple(pieces), glyph_overflow


def wrap_text(
    text: str,
    *,
    max_width: float,
    font_size: float,
    font_weight: int = 400,
    measurer: UnicodeTextMeasurer | None = None,
) -> WrappedText:
    """Greedily wrap text without inserting, deleting, or rewriting words."""
    if not text:
        raise ValueError("text must not be empty")
    if max_width <= 0:
        raise ValueError("max_width must be positive")
    resolved_measurer = measurer or UnicodeTextMeasurer()
    lines: list[str] = []
    glyph_overflow = False

    paragraphs = text.split("\n")
    for paragraph_index, paragraph in enumerate(paragraphs):
        if not paragraph:
            lines.append("")
            continue
        current = ""
        pending_space = ""
        for token in TOKEN_PATTERN.findall(paragraph):
            if token.isspace():
                pending_space += token
                continue

            candidate = current + pending_space + token
            if (
                current
                and resolved_measurer.measure(
                    candidate,
                    font_size=font_size,
                    font_weight=font_weight,
                )
                <= max_width
            ):
                current = candidate
                pending_space = ""
                continue

            if current:
                lines.append(current.rstrip())
                current = ""
                pending_space = ""

            token_width = resolved_measurer.measure(
                token,
                font_size=font_size,
                font_weight=font_weight,
            )
            if token_width <= max_width:
                current = token
                continue

            pieces, token_overflow = _split_oversized_token(
                token,
                max_width=max_width,
                font_size=font_size,
                font_weight=font_weight,
                measurer=resolved_measurer,
            )
            glyph_overflow = glyph_overflow or token_overflow
            if pieces:
                lines.extend(pieces[:-1])
                current = pieces[-1]

        if current:
            lines.append(current.rstrip())
        elif pending_space and not lines:
            lines.append("")
        if paragraph_index < len(paragraphs) - 1 and paragraph:
            continue

    if not lines:
        lines.append("")
    line_widths = tuple(
        resolved_measurer.measure(
            line,
            font_size=font_size,
            font_weight=font_weight,
        )
        for line in lines
    )
    return WrappedText(
        lines=tuple(lines),
        line_widths=line_widths,
        max_line_width=max(line_widths, default=0.0),
        glyph_overflow=glyph_overflow,
    )


def points_to_unit(value: float, unit: str) -> float:
    """Convert typographic points to a supported layout canvas unit."""
    if unit == "pt":
        return value
    inches = value / POINTS_PER_INCH
    if unit == "in":
        return inches
    if unit == "mm":
        return inches * 25.4
    if unit == "cm":
        return inches * 2.54
    if unit == "px":
        return inches * PIXELS_PER_INCH
    raise ValueError(f"Unsupported layout unit: {unit!r}")


def unit_to_points(value: float, unit: str) -> float:
    """Convert a supported layout canvas unit to typographic points."""
    if unit == "pt":
        return value
    if unit == "in":
        return value * POINTS_PER_INCH
    if unit == "mm":
        return value / 25.4 * POINTS_PER_INCH
    if unit == "cm":
        return value / 2.54 * POINTS_PER_INCH
    if unit == "px":
        return value / PIXELS_PER_INCH * POINTS_PER_INCH
    raise ValueError(f"Unsupported layout unit: {unit!r}")
