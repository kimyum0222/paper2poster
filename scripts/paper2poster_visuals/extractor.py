"""Extract captioned figures and structured tables from research PDFs."""

from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass
import io
import re
from pathlib import Path
from typing import Any
import unicodedata

from paper2poster_common import build_source_descriptor, file_sha256

from .geometry import (
    area,
    clamp,
    expand,
    height,
    horizontal_gap,
    horizontal_overlap_ratio,
    intersection_area,
    intersects,
    overlap_fraction,
    union,
    vertical_overlap_ratio,
    width,
)
from .io import relative_posix, write_json_atomic
from .models import (
    BBox,
    CaptionCandidate,
    FigureAsset,
    PageTextBlock,
    TableAsset,
    VisualExtractionResult,
    VisualPrimitive,
)


FIGURE_PATTERN = re.compile(
    r"^\s*(?:figure|fig\.?)\s*"
    r"(?P<label>[A-Za-z]?\d+(?:[.-]\d+)?[A-Za-z]?)"
    r"(?P<separator>\s*[:.\-–—]?\s*)"
    r"(?P<rest>.*)$",
    flags=re.IGNORECASE,
)
TABLE_PATTERN = re.compile(
    r"^\s*table\s*"
    r"(?P<label>[A-Za-z]?\d+(?:[.-]\d+)?[A-Za-z]?)"
    r"(?P<separator>\s*[:.\-–—]?\s*)"
    r"(?P<rest>.*)$",
    flags=re.IGNORECASE,
)
FALSE_CONTEXT_STARTS = (
    "shows ",
    "show ",
    "illustrates ",
    "illustrate ",
    "depicts ",
    "presents ",
    "demonstrates ",
    "is ",
    "was ",
)


class VisualExtractionError(RuntimeError):
    """Raised when visual extraction cannot process the input PDF."""


@dataclass(frozen=True)
class FigureDecision:
    bbox: BBox
    method: str
    primitive_indexes: tuple[int, ...]


@dataclass(frozen=True)
class TableDecision:
    bbox: BBox
    content: tuple[tuple[str, ...], ...]
    method: str


def _normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFC", value)
    value = "".join(
        " "
        if unicodedata.category(character) == "Cc"
        and character not in "\t\n\r"
        else character
        for character in value
    )
    return re.sub(r"\s+", " ", value).strip()


def _has_corrupt_controls(value: str) -> bool:
    return any(
        unicodedata.category(character) == "Cc"
        and character not in "\t\n\r"
        for character in value
    )


def _join_lines(lines: list[str]) -> str:
    result = ""
    for line in lines:
        line = _normalize_text(line)
        if not line:
            continue
        if result.endswith("-") and line[0].islower():
            result = f"{result[:-1]}{line}"
        elif result:
            result = f"{result} {line}"
        else:
            result = line
    return result


def _rect_tuple(value: Any) -> BBox:
    return tuple(round(float(item), 3) for item in value)


def _extract_text_blocks(page, page_index: int) -> list[PageTextBlock]:
    page_dict = page.get_text("dict", sort=True)
    blocks: list[PageTextBlock] = []
    for raw_block in page_dict.get("blocks", []):
        if raw_block.get("type") != 0:
            continue
        lines: list[str] = []
        weighted_font = 0.0
        weighted_characters = 0
        for raw_line in raw_block.get("lines", []):
            line_parts: list[str] = []
            for span in raw_line.get("spans", []):
                text = str(span.get("text", ""))
                line_parts.append(text)
                visible = len(re.sub(r"\s+", "", text))
                weighted_font += float(span.get("size", 0.0)) * visible
                weighted_characters += visible
            line = "".join(line_parts)
            if line.strip():
                lines.append(line)
        text = _join_lines(lines)
        if not text:
            continue
        if _has_corrupt_controls(text):
            continue
        font_size = (
            weighted_font / weighted_characters
            if weighted_characters
            else 0.0
        )
        blocks.append(
            PageTextBlock(
                page=page_index,
                index=len(blocks),
                bbox=_rect_tuple(raw_block.get("bbox", (0, 0, 0, 0))),
                text=text,
                font_size=round(font_size, 3),
                line_count=len(lines),
            )
        )
    return blocks


def _match_caption(
    block: PageTextBlock,
    *,
    kind: str,
) -> tuple[str, str, float] | None:
    pattern = FIGURE_PATTERN if kind == "figure" else TABLE_PATTERN
    match = pattern.match(block.text)
    if match is None:
        return None
    rest = match.group("rest").strip()
    separator = match.group("separator")
    separator_has_punctuation = bool(
        re.search(r"[:.\-–—]", separator)
    )
    if (
        not separator_has_punctuation
        and (
            rest.casefold().startswith(FALSE_CONTEXT_STARTS)
            or (
                rest.startswith("(")
                and re.sub(
                    r"^\([^)]*\)\s*",
                    "",
                    rest,
                ).casefold().startswith(FALSE_CONTEXT_STARTS)
            )
        )
    ):
        return None
    prefix = "Figure" if kind == "figure" else "Table"
    label = match.group("label")
    confidence = 0.97 if separator_has_punctuation else 0.88
    return f"{prefix} {label}", label, confidence


def _find_caption_candidates(
    blocks: list[PageTextBlock],
    *,
    kind: str,
) -> list[CaptionCandidate]:
    candidates: list[CaptionCandidate] = []
    consumed: set[int] = set()

    for index, block in enumerate(blocks):
        if index in consumed:
            continue
        matched = _match_caption(block, kind=kind)
        if matched is None:
            continue
        asset_id, label, confidence = matched
        caption_blocks = [block]

        for next_block in blocks[index + 1 : index + 3]:
            if next_block.index in consumed:
                continue
            if _match_caption(next_block, kind="figure") is not None:
                break
            if _match_caption(next_block, kind="table") is not None:
                break
            vertical_gap = next_block.bbox[1] - caption_blocks[-1].bbox[3]
            same_line_style = (
                abs(next_block.font_size - block.font_size) <= 1.5
            )
            aligned = horizontal_overlap_ratio(
                next_block.bbox, block.bbox
            ) >= 0.5
            if (
                -1.0 <= vertical_gap <= 7.0
                and same_line_style
                and aligned
                and sum(len(item.text) for item in caption_blocks) < 1200
            ):
                caption_blocks.append(next_block)
                consumed.add(next_block.index)
            else:
                break

        candidates.append(
            CaptionCandidate(
                kind=kind,
                asset_id=asset_id,
                label_token=label,
                caption=" ".join(item.text for item in caption_blocks),
                bbox=union(item.bbox for item in caption_blocks),
                page=block.page,
                block_keys=tuple(item.key for item in caption_blocks),
                confidence=confidence,
            )
        )
    return candidates


def _extract_primitives(page) -> list[VisualPrimitive]:
    primitives: list[VisualPrimitive] = []
    page_area = max(1.0, float(page.rect.width * page.rect.height))

    for info in page.get_image_info(xrefs=True):
        bbox = _rect_tuple(info.get("bbox", (0, 0, 0, 0)))
        if area(bbox) <= 4.0 or area(bbox) >= page_area * 0.92:
            continue
        xref = int(info.get("xref", 0)) or None
        primitives.append(
            VisualPrimitive(kind="image", bbox=bbox, xref=xref)
        )

    seen_drawings: set[BBox] = set()
    for drawing in page.get_drawings():
        bbox = _rect_tuple(drawing.get("rect", (0, 0, 0, 0)))
        if bbox in seen_drawings or (
            area(bbox) <= 1.0
            and max(width(bbox), height(bbox)) < 20.0
        ):
            continue
        seen_drawings.add(bbox)
        primitives.append(VisualPrimitive(kind="drawing", bbox=bbox))
    return primitives


def _column_bounds(
    caption_bbox: BBox,
    page_width: float,
) -> tuple[float, float]:
    center = (caption_bbox[0] + caption_bbox[2]) / 2
    if caption_bbox[2] <= page_width * 0.62 and center < page_width * 0.5:
        return (page_width * 0.035, page_width * 0.515)
    if caption_bbox[0] >= page_width * 0.38 and center > page_width * 0.5:
        return (page_width * 0.485, page_width * 0.965)
    return (page_width * 0.035, page_width * 0.965)


def _primitive_distance(
    primitive: VisualPrimitive,
    caption_bbox: BBox,
    direction: str,
) -> float:
    if direction == "above":
        return max(0.0, caption_bbox[1] - primitive.bbox[3])
    return max(0.0, primitive.bbox[1] - caption_bbox[3])


def _connected_primitive_group(
    candidates: list[tuple[int, VisualPrimitive]],
    caption_bbox: BBox,
    direction: str,
    page_width: float,
) -> tuple[BBox, tuple[int, ...], float] | None:
    if not candidates:
        return None
    ordered = sorted(
        candidates,
        key=lambda item: _primitive_distance(
            item[1], caption_bbox, direction
        ),
    )
    selected = [ordered[0]]
    selected_bbox = ordered[0][1].bbox
    changed = True

    while changed:
        changed = False
        for item in ordered:
            if item in selected:
                continue
            candidate_bbox = item[1].bbox
            nearby = intersects(expand(selected_bbox, 24.0), candidate_bbox)
            same_row = (
                vertical_overlap_ratio(selected_bbox, candidate_bbox) >= 0.2
                and horizontal_gap(selected_bbox, candidate_bbox)
                <= page_width * 0.12
            )
            if nearby or same_row:
                selected.append(item)
                selected_bbox = union(
                    primitive.bbox for _, primitive in selected
                )
                changed = True

    closest_distance = min(
        _primitive_distance(primitive, caption_bbox, direction)
        for _, primitive in selected
    )
    return (
        selected_bbox,
        tuple(index for index, _ in selected),
        closest_distance,
    )


def _infer_figure_bbox(
    *,
    page_width: float,
    page_height: float,
    caption: CaptionCandidate,
    primitives: list[VisualPrimitive],
    text_blocks: list[PageTextBlock],
) -> FigureDecision:
    x0, x1 = _column_bounds(caption.bbox, page_width)
    max_distance = page_height * 0.48
    indexed = list(enumerate(primitives))

    def horizontally_relevant(box: BBox) -> bool:
        window = (x0, 0.0, x1, page_height)
        return (
            intersection_area(box, window) / max(1.0, area(box))
            >= 0.5
        )

    above = [
        item
        for item in indexed
        if item[1].bbox[3] <= caption.bbox[1] + 2.0
        and caption.bbox[1] - item[1].bbox[3] <= max_distance
        and horizontally_relevant(item[1].bbox)
    ]
    below = [
        item
        for item in indexed
        if item[1].bbox[1] >= caption.bbox[3] - 2.0
        and item[1].bbox[1] - caption.bbox[3] <= max_distance
        and horizontally_relevant(item[1].bbox)
    ]
    above_group = _connected_primitive_group(
        above, caption.bbox, "above", page_width
    )
    below_group = _connected_primitive_group(
        below, caption.bbox, "below", page_width
    )

    chosen: tuple[BBox, tuple[int, ...], float] | None = None
    method = ""
    if above_group is not None and below_group is not None:
        if above_group[2] <= below_group[2] + 36.0:
            chosen = above_group
            method = "render_crop_from_primitives_above_caption"
        else:
            chosen = below_group
            method = "render_crop_from_primitives_below_caption"
    elif above_group is not None:
        chosen = above_group
        method = "render_crop_from_primitives_above_caption"
    elif below_group is not None:
        chosen = below_group
        method = "render_crop_from_primitives_below_caption"

    if chosen is None or width(chosen[0]) < 35 or height(chosen[0]) < 25:
        fallback = (
            x0,
            max(0.0, caption.bbox[1] - page_height * 0.38),
            x1,
            max(0.0, caption.bbox[1] - 4.0),
        )
        return FigureDecision(
            bbox=clamp(fallback, page_width, page_height),
            method="render_crop_fallback_above_caption",
            primitive_indexes=(),
        )

    selected_bbox, primitive_indexes, _ = chosen
    selected_bbox = expand(selected_bbox, 5.0)
    full_width_bounds = (
        page_width * 0.035,
        page_width * 0.965,
    )
    if (
        abs(x0 - full_width_bounds[0]) > 2.0
        or abs(x1 - full_width_bounds[1]) > 2.0
    ):
        selected_bbox = (
            max(selected_bbox[0], x0 - 12.0),
            selected_bbox[1],
            min(selected_bbox[2], x1 + 12.0),
            selected_bbox[3],
        )
    caption_keys = set(caption.block_keys)
    nearby_labels = [
        block.bbox
        for block in text_blocks
        if block.key not in caption_keys
        and len(block.text) <= 100
        and intersects(expand(selected_bbox, 10.0), block.bbox)
    ]
    if nearby_labels:
        selected_bbox = union([selected_bbox, *nearby_labels])
    return FigureDecision(
        bbox=clamp(expand(selected_bbox, 4.0), page_width, page_height),
        method=method,
        primitive_indexes=primitive_indexes,
    )


def _render_crop(
    page,
    bbox: BBox,
    path: Path,
    dpi: int,
) -> tuple[int, int]:
    import fitz

    path.parent.mkdir(parents=True, exist_ok=True)
    pixmap = page.get_pixmap(
        matrix=fitz.Matrix(dpi / 72.0, dpi / 72.0),
        clip=fitz.Rect(bbox),
        alpha=False,
        annots=False,
    )
    pixmap.save(path)
    return pixmap.width, pixmap.height


def _render_debug_page(page, path: Path, dpi: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pixmap = page.get_pixmap(dpi=dpi, alpha=False, annots=False)
    pixmap.save(path)


def _save_embedded_images(
    document,
    page_index: int,
    primitives: list[VisualPrimitive],
    debug_dir: Path,
) -> list[dict[str, Any]]:
    saved: list[dict[str, Any]] = []
    seen_xrefs: set[int] = set()
    destination = debug_dir / "embedded-images"
    destination.mkdir(parents=True, exist_ok=True)

    for primitive in primitives:
        if primitive.kind != "image" or primitive.xref is None:
            continue
        if primitive.xref in seen_xrefs:
            continue
        seen_xrefs.add(primitive.xref)
        try:
            extracted = document.extract_image(primitive.xref)
        except Exception as exc:
            saved.append(
                {
                    "xref": primitive.xref,
                    "bbox": list(primitive.bbox),
                    "error": str(exc),
                }
            )
            continue
        image_bytes = extracted.get("image")
        if not image_bytes:
            continue
        extension = str(extracted.get("ext", "bin")).lower()
        file_path = destination / (
            f"page-{page_index + 1:04d}-xref-{primitive.xref}.{extension}"
        )
        file_path.write_bytes(image_bytes)
        saved.append(
            {
                "xref": primitive.xref,
                "bbox": list(primitive.bbox),
                "path": relative_posix(file_path, debug_dir),
                "extension": extension,
                "width": extracted.get("width"),
                "height": extracted.get("height"),
            }
        )
    return saved


def _safe_asset_stem(asset_id: str, page: int, sequence: int) -> str:
    normalized = re.sub(r"[^a-z0-9]+", "-", asset_id.casefold()).strip("-")
    normalized = normalized or f"asset-{sequence}"
    return f"{normalized}-p{page + 1:04d}-{sequence:03d}"


def _figure_extraction_confidence(
    decision: FigureDecision,
    primitives: list[VisualPrimitive],
) -> float:
    if not decision.primitive_indexes:
        return 0.58
    kinds = {
        primitives[index].kind for index in decision.primitive_indexes
    }
    if kinds == {"image"}:
        return 0.96
    if kinds == {"drawing"}:
        return 0.9
    return 0.94


def _find_figure_context(
    all_page_blocks: dict[int, list[PageTextBlock]],
    caption: CaptionCandidate,
    figure_bbox: BBox,
) -> str:
    label = re.escape(caption.label_token)
    reference_pattern = re.compile(
        rf"\b(?:figure|fig\.?)\s*{label}\b",
        flags=re.IGNORECASE,
    )
    caption_keys = set(caption.block_keys)
    references: list[tuple[int, int, str]] = []

    for page_index, blocks in all_page_blocks.items():
        if abs(page_index - caption.page) > 1:
            continue
        for block in blocks:
            if block.key in caption_keys:
                continue
            if reference_pattern.search(block.text):
                references.append(
                    (
                        abs(page_index - caption.page),
                        block.index,
                        block.text,
                    )
                )
    if references:
        references.sort(key=lambda item: (item[0], item[1]))
        return " ".join(item[2] for item in references[:2])[:1200]

    nearby: list[tuple[float, str]] = []
    for block in all_page_blocks.get(caption.page, []):
        if block.key in caption_keys:
            continue
        if overlap_fraction(block.bbox, figure_bbox) > 0.2:
            continue
        if block.bbox[3] <= figure_bbox[1]:
            distance = figure_bbox[1] - block.bbox[3]
        elif block.bbox[1] >= caption.bbox[3]:
            distance = block.bbox[1] - caption.bbox[3]
        else:
            continue
        if distance <= 180.0 and len(block.text) >= 30:
            nearby.append((distance, block.text))
    nearby.sort(key=lambda item: item[0])
    return " ".join(item[1] for item in nearby[:2])[:1200]


def _clean_table_content(raw_rows: Any) -> tuple[tuple[str, ...], ...]:
    content, _ = _clean_table_content_with_indices(raw_rows)
    return content


def _clean_table_content_with_indices(
    raw_rows: Any,
) -> tuple[tuple[tuple[str, ...], ...], tuple[int, ...]]:
    cleaned: list[tuple[int, list[str]]] = []
    for row_index, raw_row in enumerate(raw_rows or []):
        row = [
            _normalize_text("" if cell is None else str(cell))
            for cell in raw_row
        ]
        if any(row):
            cleaned.append((row_index, row))
    if not cleaned:
        return (), ()
    column_count = max(len(row) for _, row in cleaned)
    normalized_rows = [
        row + [""] * (column_count - len(row)) for _, row in cleaned
    ]
    populated_columns = [
        index
        for index in range(column_count)
        if any(row[index] for row in normalized_rows)
    ]
    return (
        tuple(
            tuple(row[index] for index in populated_columns)
            for row in normalized_rows
        ),
        tuple(row_index for row_index, _ in cleaned),
    )


def _looks_numeric_cell(value: str) -> bool:
    compact = re.sub(r"\s+", "", value)
    if not re.search(r"\d", compact):
        return False
    remainder = re.sub(r"[\d.,%±+\-−–—/()†*×]", "", compact)
    return remainder.casefold() in {
        "",
        "b",
        "m",
        "k",
        "t",
        "ms",
        "gb",
        "tb",
        "h",
        "s",
    }


def _caption_table_core(
    content: tuple[tuple[str, ...], ...],
) -> tuple[tuple[tuple[str, ...], ...], int, int] | None:
    dense_rows = [
        index
        for index, row in enumerate(content)
        if sum(_looks_numeric_cell(cell) for cell in row) >= 2
    ]
    if len(dense_rows) < 2:
        return None
    groups: list[list[int]] = [[dense_rows[0]]]
    for index in dense_rows[1:]:
        if index - groups[-1][-1] <= 2:
            groups[-1].append(index)
        else:
            groups.append([index])
    groups = [group for group in groups if len(group) >= 2]
    if not groups:
        return None
    selected = max(
        groups,
        key=lambda group: (
            len(group),
            sum(
                _looks_numeric_cell(cell)
                for index in group
                for cell in content[index]
            ),
        ),
    )
    start = max(0, selected[0] - 1)
    end = selected[-1] + 1
    return content[start:end], start, end


def _semantic_asset_order(value: FigureAsset | TableAsset) -> tuple[Any, ...]:
    label = re.search(r"\d+(?:\.\d+)*", value.id)
    if label is None:
        return (1, value.page, value.bbox[1], value.bbox[0])
    numeric = tuple(int(part) for part in label.group(0).split("."))
    return (0, numeric, value.page, value.bbox[1], value.bbox[0])


def _usable_table_content(
    content: tuple[tuple[str, ...], ...],
) -> bool:
    if len(content) < 2:
        return False
    column_count = max((len(row) for row in content), default=0)
    if column_count < 2:
        return False
    nonempty = sum(bool(cell) for row in content for cell in row)
    density = nonempty / max(1, len(content) * column_count)
    multi_cell_rows = sum(
        sum(bool(cell) for cell in row) >= 2 for row in content
    )
    return (
        nonempty >= 4
        and density >= 0.22
        and multi_cell_rows / len(content) >= 0.5
    )


def _match_table_caption(
    table_bbox: BBox,
    captions: list[CaptionCandidate],
    used_keys: set[tuple[int, int]],
) -> CaptionCandidate | None:
    scored: list[tuple[float, CaptionCandidate]] = []
    for caption in captions:
        primary_key = caption.block_keys[0]
        if primary_key in used_keys:
            continue
        overlap = horizontal_overlap_ratio(table_bbox, caption.bbox)
        if overlap < 0.15:
            continue
        if caption.bbox[3] <= table_bbox[1] + 2.0:
            distance = max(0.0, table_bbox[1] - caption.bbox[3])
            preference = 0.0
        elif caption.bbox[1] >= table_bbox[3] - 2.0:
            distance = max(0.0, caption.bbox[1] - table_bbox[3])
            preference = 25.0
        else:
            continue
        if distance <= 130.0:
            scored.append((distance + preference, caption))
    if not scored:
        return None
    scored.sort(key=lambda item: item[0])
    return scored[0][1]


def _extract_page_tables(
    page,
) -> tuple[list[TableDecision], str | None, tuple[str, ...]]:
    messages = io.StringIO()
    try:
        with redirect_stdout(messages), redirect_stderr(messages):
            finder = page.find_tables()
        captured = tuple(
            line.strip()
            for line in messages.getvalue().splitlines()
            if line.strip()
        )
        return [
            TableDecision(
                bbox=_rect_tuple(table.bbox),
                content=_clean_table_content(table.extract()),
                method="pymupdf_find_tables",
            )
            for table in finder.tables
        ], None, captured
    except Exception as exc:
        captured = tuple(
            line.strip()
            for line in messages.getvalue().splitlines()
            if line.strip()
        )
        return [], str(exc), captured


def _extract_caption_guided_tables(
    page,
    captions: list[CaptionCandidate],
    *,
    boundary_captions: list[CaptionCandidate],
) -> tuple[list[TableDecision], tuple[str, ...]]:
    """Recover borderless tables from bounded regions around captions."""
    import fitz

    candidates: list[TableDecision] = []
    messages: list[str] = []
    page_width = float(page.rect.width)
    page_height = float(page.rect.height)
    seen_boxes: list[BBox] = []

    for caption in captions:
        x0, x1 = _column_bounds(caption.bbox, page_width)
        overlapping_captions = [
            other
            for other in boundary_captions
            if other is not caption
            and horizontal_overlap_ratio(caption.bbox, other.bbox) >= 0.25
        ]
        previous_bottom = max(
            (
                other.bbox[3]
                for other in overlapping_captions
                if other.bbox[3] <= caption.bbox[1]
            ),
            default=0.0,
        )
        next_top = min(
            (
                other.bbox[1]
                for other in overlapping_captions
                if other.bbox[1] >= caption.bbox[3]
            ),
            default=page_height,
        )
        max_search_distance = min(260.0, page_height * 0.36)
        directional_clips = (
            (
                x0,
                max(
                    previous_bottom + 2.0,
                    caption.bbox[1] - max_search_distance,
                ),
                x1,
                max(0.0, caption.bbox[1] - 1.0),
            ),
            (
                x0,
                min(page_height, caption.bbox[3] + 1.0),
                x1,
                min(
                    next_top - 2.0,
                    caption.bbox[3] + max_search_distance,
                ),
            ),
        )
        for clip in directional_clips:
            if width(clip) < 60.0 or height(clip) < 30.0:
                continue
            captured = io.StringIO()
            try:
                with redirect_stdout(captured), redirect_stderr(captured):
                    finder = page.find_tables(
                        clip=fitz.Rect(clip),
                        strategy="text",
                        min_words_vertical=2,
                        min_words_horizontal=1,
                    )
            except Exception as exc:
                messages.append(
                    f"{caption.asset_id}: caption-guided table error: {exc}"
                )
                continue
            messages.extend(
                line.strip()
                for line in captured.getvalue().splitlines()
                if line.strip()
            )
            for raw_table in finder.tables:
                content, row_indices = _clean_table_content_with_indices(
                    raw_table.extract()
                )
                core = _caption_table_core(content)
                if core is None:
                    continue
                content, core_start, core_end = core
                content = _clean_table_content(content)
                selected_row_indices = row_indices[core_start:core_end]
                row_boxes = [
                    _rect_tuple(raw_table.rows[index].bbox)
                    for index in selected_row_indices
                    if index < len(raw_table.rows)
                ]
                bbox = (
                    union(row_boxes)
                    if row_boxes
                    else _rect_tuple(raw_table.bbox)
                )
                if not _usable_table_content(content):
                    continue
                populated = [
                    cell for row in content for cell in row if cell
                ]
                numeric_ratio = sum(
                    bool(re.search(r"\d", cell)) for cell in populated
                ) / max(1, len(populated))
                if numeric_ratio < 0.1:
                    continue
                duplicate = any(
                    intersection_area(bbox, existing)
                    / max(1.0, min(area(bbox), area(existing)))
                    >= 0.88
                    for existing in seen_boxes
                )
                if duplicate:
                    continue
                seen_boxes.append(bbox)
                candidates.append(
                    TableDecision(
                        bbox=bbox,
                        content=content,
                        method="caption_guided_text_table",
                    )
                )
    return candidates, tuple(messages)


def _extract_captioned_ruled_regions(
    page,
    captions: list[CaptionCandidate],
    primitives: list[VisualPrimitive],
) -> list[TableDecision]:
    """Preserve captioned prompt/trajectory tables with only outer rules."""
    horizontal_rules = [
        primitive.bbox
        for primitive in primitives
        if primitive.kind == "drawing"
        and height(primitive.bbox) <= 4.0
        and width(primitive.bbox) >= float(page.rect.width) * 0.35
    ]
    decisions: list[TableDecision] = []
    seen: list[BBox] = []

    for caption in captions:
        pairs: list[tuple[float, BBox, BBox]] = []
        rules_above = [
            rule
            for rule in horizontal_rules
            if rule[3] <= caption.bbox[1] + 2.0
            and caption.bbox[1] - rule[3] <= 140.0
        ]
        rules_below = [
            rule
            for rule in horizontal_rules
            if rule[1] >= caption.bbox[3] - 2.0
            and rule[1] - caption.bbox[3] <= 140.0
        ]
        for bottom in rules_above:
            for top in horizontal_rules:
                if (
                    top[1] < bottom[1] - 35.0
                    and bottom[1] - top[1] <= float(page.rect.height) * 0.68
                    and horizontal_overlap_ratio(top, bottom) >= 0.75
                ):
                    pairs.append(
                        (
                            caption.bbox[1] - bottom[3],
                            top,
                            bottom,
                        )
                    )
        for top in rules_below:
            for bottom in horizontal_rules:
                if (
                    bottom[1] > top[1] + 35.0
                    and bottom[1] - top[1] <= float(page.rect.height) * 0.68
                    and horizontal_overlap_ratio(top, bottom) >= 0.75
                ):
                    pairs.append(
                        (
                            top[1] - caption.bbox[3],
                            top,
                            bottom,
                        )
                    )
        if not pairs:
            continue
        pairs.sort(
            key=lambda item: (
                item[0],
                -(item[2][1] - item[1][1]),
            )
        )
        _, top_rule, bottom_rule = pairs[0]
        region = (
            max(top_rule[0], bottom_rule[0]),
            min(top_rule[1], top_rule[3]),
            min(top_rule[2], bottom_rule[2]),
            max(bottom_rule[1], bottom_rule[3]),
        )
        if width(region) < 100.0 or height(region) < 35.0:
            continue
        if any(
            intersection_area(region, existing)
            / max(1.0, min(area(region), area(existing)))
            >= 0.88
            for existing in seen
        ):
            continue

        vertical_rules = sorted(
            {
                round((primitive.bbox[0] + primitive.bbox[2]) / 2, 3)
                for primitive in primitives
                if primitive.kind == "drawing"
                and width(primitive.bbox) <= 4.0
                and height(primitive.bbox) >= height(region) * 0.55
                and region[0] < primitive.bbox[0] < region[2]
                and vertical_overlap_ratio(
                    primitive.bbox, region
                ) >= 0.55
            }
        )
        boundaries = [region[0], *vertical_rules, region[2]]
        words = page.get_text(
            "words",
            clip=region,
            sort=True,
        )
        cells: list[str] = []
        for left, right in zip(boundaries, boundaries[1:]):
            column_words = [
                word
                for word in words
                if left
                <= (float(word[0]) + float(word[2])) / 2
                < right
            ]
            column_words.sort(
                key=lambda word: (
                    round(float(word[1]), 1),
                    float(word[0]),
                )
            )
            cells.append(
                _normalize_text(
                    " ".join(str(word[4]) for word in column_words)
                )
            )
        content = (tuple(cells),)
        if sum(len(cell) for cell in cells) < 120:
            continue
        seen.append(region)
        decisions.append(
            TableDecision(
                bbox=tuple(round(value, 3) for value in region),
                content=content,
                method="captioned_ruled_text_region",
            )
        )
    return decisions


def _table_decision_priority(
    decision: TableDecision,
    captions: list[CaptionCandidate],
) -> int:
    if decision.method == "pymupdf_find_tables":
        return 0
    caption = _match_table_caption(decision.bbox, captions, set())
    prompt_like = bool(
        caption is not None
        and re.search(
            r"\b(?:prompt|trajectory|example)\b",
            caption.caption,
            flags=re.IGNORECASE,
        )
    )
    if prompt_like:
        return (
            1
            if decision.method == "captioned_ruled_text_region"
            else 2
        )
    return (
        1
        if decision.method == "caption_guided_text_table"
        else 2
    )


def extract_visual_assets(
    pdf_path: str | Path,
    *,
    assets_dir: str | Path,
    debug_dir: str | Path,
    path_base: str | Path,
    dpi: int = 200,
    debug_dpi: int = 110,
    include_uncaptioned_tables: bool = False,
) -> VisualExtractionResult:
    """Extract visual assets and save all detection evidence for debugging."""
    try:
        import fitz
    except ImportError as exc:
        raise VisualExtractionError(
            "PyMuPDF is not installed. Run "
            "'python -m pip install -r requirements.txt'."
        ) from exc

    if not 72 <= dpi <= 600:
        raise ValueError("dpi must be between 72 and 600.")
    if not 72 <= debug_dpi <= 300:
        raise ValueError("debug_dpi must be between 72 and 300.")

    source_path = Path(pdf_path).expanduser().resolve()
    assets_path = Path(assets_dir).expanduser().resolve()
    debug_path = Path(debug_dir).expanduser().resolve()
    base_path = Path(path_base).expanduser().resolve()
    if not source_path.is_file():
        raise VisualExtractionError(f"Input PDF does not exist: {source_path}")

    assets_path.mkdir(parents=True, exist_ok=True)
    debug_path.mkdir(parents=True, exist_ok=True)

    try:
        document = fitz.open(source_path)
    except Exception as exc:
        raise VisualExtractionError(
            f"Cannot open PDF '{source_path}': {exc}"
        ) from exc

    try:
        if not document.is_pdf:
            raise VisualExtractionError(f"Input is not a PDF: {source_path}")
        if document.needs_pass:
            raise VisualExtractionError(
                "Password-protected PDFs are not supported yet."
            )

        all_page_blocks = {
            page_index: _extract_text_blocks(page, page_index)
            for page_index, page in enumerate(document)
        }
        figures: list[FigureAsset] = []
        tables: list[TableAsset] = []
        debug_pages: list[dict[str, Any]] = []
        figure_sequence = 0
        table_sequence = 0

        for page_index, page in enumerate(document):
            blocks = all_page_blocks[page_index]
            figure_captions = _find_caption_candidates(
                blocks, kind="figure"
            )
            table_captions = _find_caption_candidates(blocks, kind="table")
            primitives = _extract_primitives(page)
            _render_debug_page(
                page,
                debug_path / "pages" / f"page-{page_index + 1:04d}.png",
                debug_dpi,
            )
            embedded_images = _save_embedded_images(
                document, page_index, primitives, debug_path
            )

            page_figure_debug: list[dict[str, Any]] = []
            page_figure_boxes: list[BBox] = []
            for caption in figure_captions:
                figure_sequence += 1
                decision = _infer_figure_bbox(
                    page_width=float(page.rect.width),
                    page_height=float(page.rect.height),
                    caption=caption,
                    primitives=primitives,
                    text_blocks=blocks,
                )
                if width(decision.bbox) < 20 or height(decision.bbox) < 20:
                    continue
                stem = _safe_asset_stem(
                    caption.asset_id, page_index, figure_sequence
                )
                image_path = assets_path / "figures" / f"{stem}.png"
                width_px, height_px = _render_crop(
                    page,
                    decision.bbox,
                    image_path,
                    dpi,
                )
                context = _find_figure_context(
                    all_page_blocks, caption, decision.bbox
                )
                figures.append(
                    FigureAsset(
                        asset_id=f"fig-{figure_sequence:04d}",
                        id=caption.asset_id,
                        image_path=relative_posix(image_path, base_path),
                        caption=caption.caption,
                        caption_bbox=caption.bbox,
                        page=page_index,
                        bbox=decision.bbox,
                        context=context,
                        extraction_method=decision.method,
                        image_sha256=file_sha256(image_path),
                        width_px=width_px,
                        height_px=height_px,
                        confidence={
                            "extraction": _figure_extraction_confidence(
                                decision, primitives
                            ),
                            "caption_match": caption.confidence,
                        },
                    )
                )
                page_figure_boxes.append(decision.bbox)
                page_figure_debug.append(
                    {
                        **caption.to_debug_dict(),
                        "crop_bbox": list(decision.bbox),
                        "method": decision.method,
                        "primitive_indexes": list(
                            decision.primitive_indexes
                        ),
                        "output": relative_posix(image_path, debug_path),
                    }
                )

            raw_tables, table_error, table_messages = _extract_page_tables(
                page
            )
            caption_tables, caption_table_messages = (
                _extract_caption_guided_tables(
                    page,
                    table_captions,
                    boundary_captions=[
                        *figure_captions,
                        *table_captions,
                    ],
                )
            )
            raw_tables.extend(caption_tables)
            raw_tables.extend(
                _extract_captioned_ruled_regions(
                    page,
                    table_captions,
                    primitives,
                )
            )
            raw_tables.sort(
                key=lambda decision: _table_decision_priority(
                    decision,
                    table_captions,
                )
            )
            table_messages = (
                *table_messages,
                *caption_table_messages,
            )
            used_table_caption_keys: set[tuple[int, int]] = set()
            page_table_debug: list[dict[str, Any]] = []
            for table_decision in raw_tables:
                table_bbox = clamp(
                    table_decision.bbox,
                    float(page.rect.width),
                    float(page.rect.height),
                )
                content = table_decision.content
                caption = _match_table_caption(
                    table_bbox,
                    table_captions,
                    used_table_caption_keys,
                )
                regular_content = _usable_table_content(content)
                text_region_content = (
                    caption is not None
                    and bool(content)
                    and sum(
                        len(cell) for row in content for cell in row
                    )
                    >= 120
                )
                if not regular_content and not text_region_content:
                    continue
                overlaps_figure = any(
                    intersection_area(table_bbox, figure_bbox)
                    / max(1.0, area(table_bbox))
                    >= 0.65
                    for figure_bbox in page_figure_boxes
                )
                if caption is None and not include_uncaptioned_tables:
                    continue
                if caption is None and overlaps_figure:
                    continue
                if (
                    overlaps_figure
                    and table_decision.method != "pymupdf_find_tables"
                ):
                    continue

                table_sequence += 1
                if caption is None:
                    table_id = f"Table {table_sequence}"
                    caption_text = ""
                else:
                    table_id = caption.asset_id
                    caption_text = caption.caption
                    used_table_caption_keys.add(caption.block_keys[0])

                crop_bbox = clamp(
                    expand(table_bbox, 4.0),
                    float(page.rect.width),
                    float(page.rect.height),
                )
                stem = _safe_asset_stem(
                    table_id, page_index, table_sequence
                )
                image_path = assets_path / "tables" / f"{stem}.png"
                width_px, height_px = _render_crop(
                    page,
                    crop_bbox,
                    image_path,
                    dpi,
                )
                extraction_method = table_decision.method
                tables.append(
                    TableAsset(
                        asset_id=f"tbl-{table_sequence:04d}",
                        id=table_id,
                        caption=caption_text,
                        caption_bbox=(
                            caption.bbox
                            if caption is not None
                            else table_bbox
                        ),
                        content=content,
                        page=page_index,
                        bbox=table_bbox,
                        image_path=relative_posix(image_path, base_path),
                        extraction_method=extraction_method,
                        image_sha256=file_sha256(image_path),
                        width_px=width_px,
                        height_px=height_px,
                        confidence={
                            "extraction": (
                                0.68
                                if not regular_content
                                else 0.94
                                if extraction_method
                                == "pymupdf_find_tables"
                                else 0.82
                                if extraction_method
                                == "caption_guided_text_table"
                                else 0.68
                            ),
                            "caption_match": (
                                caption.confidence
                                if caption is not None
                                else 0.0
                            ),
                        },
                    )
                )
                page_table_debug.append(
                    {
                        "id": table_id,
                        "caption": caption_text,
                        "bbox": list(table_bbox),
                        "row_count": len(content),
                        "column_count": max(
                            (len(row) for row in content), default=0
                        ),
                        "content": [list(row) for row in content],
                        "output": relative_posix(image_path, debug_path),
                        "method": extraction_method,
                    }
                )

            page_debug = {
                "page": page_index,
                "width": float(page.rect.width),
                "height": float(page.rect.height),
                "page_render": (
                    f"pages/page-{page_index + 1:04d}.png"
                ),
                "text_blocks": [
                    block.to_debug_dict() for block in blocks
                ],
                "primitives": [
                    primitive.to_debug_dict() for primitive in primitives
                ],
                "embedded_images": embedded_images,
                "figure_caption_candidates": [
                    caption.to_debug_dict()
                    for caption in figure_captions
                ],
                "table_caption_candidates": [
                    caption.to_debug_dict()
                    for caption in table_captions
                ],
                "figures": page_figure_debug,
                "tables": page_table_debug,
                "table_detection_error": table_error,
                "table_detection_messages": list(table_messages),
            }
            write_json_atomic(
                debug_path / f"page-{page_index + 1:04d}.json",
                page_debug,
            )
            debug_pages.append(
                {
                    "page": page_index,
                    "debug_json": f"page-{page_index + 1:04d}.json",
                    "page_render": (
                        f"pages/page-{page_index + 1:04d}.png"
                    ),
                    "figure_count": len(page_figure_debug),
                    "table_count": len(page_table_debug),
                }
            )

        document_id, source = build_source_descriptor(
            source_path,
            page_count=document.page_count,
        )
        figures.sort(key=_semantic_asset_order)
        tables.sort(key=_semantic_asset_order)
        result = VisualExtractionResult(
            document_id=document_id,
            source=source,
            figures=tuple(figures),
            tables=tuple(tables),
        )
        write_json_atomic(
            debug_path / "visual-assets.json",
            result.to_dict(),
        )
        write_json_atomic(
            debug_path / "manifest.json",
            {
                "source_file": source_path.name,
                "page_count": document.page_count,
                "strategy": {
                    "figures": (
                        "caption-guided page rendering and crop; embedded "
                        "images retained as debug evidence"
                    ),
                    "tables": (
                        "PyMuPDF find_tables structured extraction plus "
                        "page-rendered crop"
                    ),
                    "crop_dpi": dpi,
                    "debug_page_dpi": debug_dpi,
                },
                "pages": debug_pages,
                "figure_count": len(figures),
                "table_count": len(tables),
            },
        )
        return result
    finally:
        document.close()
