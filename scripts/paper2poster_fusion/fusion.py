"""Fuse text, visual, and layout outputs into one representation."""

from __future__ import annotations

from copy import deepcopy
from difflib import SequenceMatcher
import re
from typing import Any

from paper2poster_common import SCHEMA_VERSION


class FusionError(RuntimeError):
    """Raised when independent parsing artifacts cannot be fused."""


def _normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().casefold()


def _numeric_confidence(value: Any) -> dict[str, float]:
    if not isinstance(value, dict):
        return {}
    return {
        str(key): round(float(item), 3)
        for key, item in value.items()
        if isinstance(item, (int, float))
    }


def _require_list(source: dict[str, Any], key: str) -> list[Any]:
    value = source.get(key, [])
    if not isinstance(value, list):
        raise FusionError(f"'{key}' must be a JSON array.")
    return value


def _layout_pages(layout_source: dict[str, Any]) -> list[dict[str, Any]]:
    layout = layout_source.get("layout")
    if not isinstance(layout, dict):
        raise FusionError("Layout input must contain a 'layout' object.")
    pages = layout.get("pages")
    if not isinstance(pages, list):
        raise FusionError("Layout input must contain 'layout.pages'.")
    return [page for page in pages if isinstance(page, dict)]


def _text_elements(
    pages: list[dict[str, Any]],
) -> tuple[
    dict[tuple[int, str], list[dict[str, Any]]],
    dict[int, list[dict[str, Any]]],
]:
    exact: dict[tuple[int, str], list[dict[str, Any]]] = {}
    by_page: dict[int, list[dict[str, Any]]] = {}
    for page in pages:
        page_number = page.get("page")
        if not isinstance(page_number, int):
            continue
        elements = page.get("elements", [])
        if not isinstance(elements, list):
            continue
        for element in elements:
            if (
                not isinstance(element, dict)
                or element.get("type") != "text"
                or not isinstance(element.get("text"), str)
                or not isinstance(element.get("id"), str)
            ):
                continue
            by_page.setdefault(page_number, []).append(element)
            key = (page_number, _normalize_text(element["text"]))
            exact.setdefault(key, []).append(element)
    for values in exact.values():
        values.sort(key=lambda item: item.get("reading_order", 0))
    for values in by_page.values():
        values.sort(key=lambda item: item.get("reading_order", 0))
    return exact, by_page


def _match_text(
    *,
    text: str,
    page_start: int,
    page_end: int,
    exact_index: dict[tuple[int, str], list[dict[str, Any]]],
    page_index: dict[int, list[dict[str, Any]]],
    used_ids: set[str],
) -> tuple[list[str], float, str]:
    normalized = _normalize_text(text)
    for page in range(page_start, page_end + 1):
        exact = [
            element
            for element in exact_index.get((page, normalized), [])
            if element["id"] not in used_ids
        ]
        if exact:
            used_ids.add(exact[0]["id"])
            return [exact[0]["id"]], 1.0, "exact"

    best: tuple[float, dict[str, Any]] | None = None
    for page in range(page_start, page_end + 1):
        for element in page_index.get(page, []):
            if element["id"] in used_ids:
                continue
            score = SequenceMatcher(
                None,
                normalized,
                _normalize_text(element["text"]),
                autojunk=False,
            ).ratio()
            if best is None or score > best[0]:
                best = (score, element)
    if best is not None and best[0] >= 0.72:
        used_ids.add(best[1]["id"])
        return [best[1]["id"]], round(best[0], 3), "fuzzy"
    return [], 0.0, "unmatched"


def _fuse_sections(
    raw_sections: list[Any],
    pages: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    exact_index, page_index = _text_elements(pages)
    used_ids: set[str] = set()
    fused: list[dict[str, Any]] = []
    matches: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []

    for section_index, raw_section in enumerate(raw_sections):
        if not isinstance(raw_section, dict):
            continue
        section = deepcopy(raw_section)
        page_start = section.get("page_start", 0)
        page_end = section.get("page_end", page_start)
        if not isinstance(page_start, int) or not isinstance(page_end, int):
            page_start = 0
            page_end = 0

        heading_title = section.get("title")
        if isinstance(heading_title, str) and heading_title:
            heading_ids, heading_score, heading_method = _match_text(
                text=heading_title,
                page_start=page_start,
                page_end=page_start,
                exact_index=exact_index,
                page_index=page_index,
                used_ids=used_ids,
            )
            if heading_ids:
                section["heading_layout_element_id"] = heading_ids[0]
            matches.append(
                {
                    "kind": "section_heading",
                    "section_index": section_index,
                    "text": heading_title,
                    "layout_element_ids": heading_ids,
                    "score": heading_score,
                    "method": heading_method,
                }
            )

        paragraph_scores: list[float] = []
        paragraphs = section.get("paragraphs", [])
        if not isinstance(paragraphs, list):
            paragraphs = []
        fused_paragraphs: list[dict[str, Any]] = []
        for paragraph_index, raw_paragraph in enumerate(paragraphs):
            if not isinstance(raw_paragraph, dict):
                continue
            paragraph = deepcopy(raw_paragraph)
            paragraph_text = paragraph.get("text", "")
            paragraph_start = paragraph.get("page_start", page_start)
            paragraph_end = paragraph.get("page_end", paragraph_start)
            if (
                not isinstance(paragraph_text, str)
                or not isinstance(paragraph_start, int)
                or not isinstance(paragraph_end, int)
            ):
                fused_paragraphs.append(paragraph)
                continue
            element_ids, score, method = _match_text(
                text=paragraph_text,
                page_start=paragraph_start,
                page_end=paragraph_end,
                exact_index=exact_index,
                page_index=page_index,
                used_ids=used_ids,
            )
            paragraph["layout_element_ids"] = element_ids
            confidence = _numeric_confidence(paragraph.get("confidence"))
            confidence["layout_match"] = score
            paragraph["confidence"] = confidence
            paragraph_scores.append(score)
            matches.append(
                {
                    "kind": "paragraph",
                    "section_index": section_index,
                    "paragraph_index": paragraph_index,
                    "layout_element_ids": element_ids,
                    "score": score,
                    "method": method,
                }
            )
            if not element_ids:
                warnings.append(
                    {
                        "code": "PARAGRAPH_LAYOUT_UNMATCHED",
                        "section_index": section_index,
                        "paragraph_index": paragraph_index,
                        "page_start": paragraph_start,
                    }
                )
            fused_paragraphs.append(paragraph)

        section["paragraphs"] = fused_paragraphs
        confidence = _numeric_confidence(section.get("confidence"))
        confidence["layout_match"] = (
            round(sum(paragraph_scores) / len(paragraph_scores), 3)
            if paragraph_scores
            else 0.0
        )
        section["confidence"] = confidence
        fused.append(section)
    return fused, matches, warnings


def _visual_layout_index(
    pages: list[dict[str, Any]],
) -> dict[tuple[str, int, str], dict[str, Any]]:
    result: dict[tuple[str, int, str], dict[str, Any]] = {}
    for page in pages:
        page_number = page.get("page")
        if not isinstance(page_number, int):
            continue
        elements = page.get("elements", [])
        if not isinstance(elements, list):
            continue
        for element in elements:
            if not isinstance(element, dict):
                continue
            kind = element.get("type")
            ref_id = element.get("ref_id")
            if (
                kind in {"figure", "table"}
                and isinstance(ref_id, str)
                and isinstance(element.get("id"), str)
            ):
                result[(kind, page_number, ref_id)] = element
    return result


def _annotate_paragraph_roles(
    sections: list[dict[str, Any]],
    pages: list[dict[str, Any]],
) -> None:
    elements: dict[str, dict[str, Any]] = {}
    for page in pages:
        for element in page.get("elements", []):
            if (
                isinstance(element, dict)
                and isinstance(element.get("id"), str)
            ):
                elements[element["id"]] = element

    for section in sections:
        for paragraph in section.get("paragraphs", []):
            if not isinstance(paragraph, dict):
                continue
            element_ids = paragraph.get("layout_element_ids", [])
            if not isinstance(element_ids, list):
                continue
            container_types = {
                elements[container_id].get("type")
                for element_id in element_ids
                if element_id in elements
                for container_id in [elements[element_id].get("container_id")]
                if isinstance(container_id, str)
                and container_id in elements
            }
            if container_types == {"figure"}:
                paragraph["role"] = "figure_text"
            elif container_types == {"table"}:
                paragraph["role"] = "table_text"


def _verify_document_identity(
    *artifacts: dict[str, Any],
) -> tuple[str, dict[str, Any]]:
    identities = {
        artifact.get("document_id")
        for artifact in artifacts
        if isinstance(artifact.get("document_id"), str)
    }
    if len(identities) != 1:
        raise FusionError(
            "Fusion inputs do not identify the same source PDF. "
            "Re-run all stages on one document."
        )
    document_id = identities.pop()
    sources = [
        artifact.get("source")
        for artifact in artifacts
        if isinstance(artifact.get("source"), dict)
    ]
    if len(sources) != len(artifacts):
        raise FusionError("Every fusion input must contain a 'source' object.")
    source_hashes = {source.get("sha256") for source in sources}
    if len(source_hashes) != 1:
        raise FusionError("Fusion input source hashes do not match.")
    return document_id, deepcopy(sources[0])


def _fuse_visuals(
    raw_values: list[Any],
    *,
    kind: str,
    layout_index: dict[tuple[str, int, str], dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    fused: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    for index, raw_value in enumerate(raw_values):
        if not isinstance(raw_value, dict):
            continue
        value = deepcopy(raw_value)
        ref_id = value.get("asset_id", value.get("id"))
        page = value.get("page")
        confidence = _numeric_confidence(value.get("confidence"))
        layout_element = (
            layout_index.get((kind, page, ref_id))
            if isinstance(page, int) and isinstance(ref_id, str)
            else None
        )
        if layout_element is not None:
            value["layout_element_id"] = layout_element["id"]
            confidence["layout_match"] = 1.0
        else:
            confidence["layout_match"] = 0.0
            warnings.append(
                {
                    "code": f"{kind.upper()}_LAYOUT_UNMATCHED",
                    "index": index,
                    "id": ref_id,
                    "page": page,
                }
            )
        value["confidence"] = confidence
        fused.append(value)
    return fused, warnings


def _mean(values: list[float], default: float = 0.0) -> float:
    if not values:
        return default
    return round(sum(values) / len(values), 3)


def _component_confidence(
    *,
    sections: list[dict[str, Any]],
    figures: list[dict[str, Any]],
    tables: list[dict[str, Any]],
    pages: list[dict[str, Any]],
    warning_count: int,
) -> dict[str, float]:
    text_values: list[float] = []
    for section in sections:
        text_values.extend(_numeric_confidence(section.get("confidence")).values())
        for paragraph in section.get("paragraphs", []):
            if isinstance(paragraph, dict):
                text_values.extend(
                    _numeric_confidence(
                        paragraph.get("confidence")
                    ).values()
                )
    figure_values = [
        score
        for figure in figures
        for score in _numeric_confidence(
            figure.get("confidence")
        ).values()
    ]
    table_values = [
        score
        for table in tables
        for score in _numeric_confidence(
            table.get("confidence")
        ).values()
    ]
    layout_values = [
        float(page.get("structure", {}).get("confidence", 0.0))
        for page in pages
        if isinstance(page.get("structure"), dict)
    ]
    consistency = max(0.0, 1.0 - warning_count * 0.03)
    components = {
        "text": _mean(text_values, 0.0),
        "layout": _mean(layout_values, 0.0),
        "consistency": round(consistency, 3),
    }
    if figures:
        components["figures"] = _mean(figure_values, 0.0)
    if tables:
        components["tables"] = _mean(table_values, 0.0)

    weights = {
        "text": 0.4,
        "layout": 0.25,
        "figures": 0.15,
        "tables": 0.15,
        "consistency": 0.05,
    }
    active_weight = sum(weights[key] for key in components)
    overall = sum(
        components[key] * weights[key] for key in components
    ) / max(active_weight, 0.001)
    return {"overall": round(overall, 3), **components}


def fuse_representation(
    *,
    text_result: dict[str, Any],
    visual_result: dict[str, Any],
    layout_result: dict[str, Any],
    sources: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Fuse independent artifacts and return final data plus debug details."""
    if not all(
        isinstance(value, dict)
        for value in (text_result, visual_result, layout_result)
    ):
        raise FusionError("All fusion inputs must be JSON objects.")

    pages = _layout_pages(layout_result)
    document_id, source = _verify_document_identity(
        text_result,
        visual_result,
        layout_result,
    )
    raw_sections = _require_list(text_result, "sections")
    raw_figures = _require_list(visual_result, "figures")
    raw_tables = _require_list(visual_result, "tables")

    sections, text_matches, warnings = _fuse_sections(
        raw_sections, pages
    )
    _annotate_paragraph_roles(sections, pages)
    visual_index = _visual_layout_index(pages)
    figures, figure_warnings = _fuse_visuals(
        raw_figures,
        kind="figure",
        layout_index=visual_index,
    )
    tables, table_warnings = _fuse_visuals(
        raw_tables,
        kind="table",
        layout_index=visual_index,
    )
    warnings.extend(figure_warnings)
    warnings.extend(table_warnings)

    metadata = deepcopy(text_result.get("metadata", {}))
    if not isinstance(metadata, dict):
        raise FusionError("'metadata' must be a JSON object.")
    page_count = metadata.get("page_count")
    if isinstance(page_count, int) and page_count != len(pages):
        warnings.append(
            {
                "code": "PAGE_COUNT_MISMATCH",
                "text_page_count": page_count,
                "layout_page_count": len(pages),
            }
        )
    quality = metadata.get("quality")
    if isinstance(quality, dict):
        for code in quality.get("warnings", []):
            if isinstance(code, str):
                warnings.append(
                    {
                        "code": code,
                        "component": "text",
                    }
                )

    confidence = _component_confidence(
        sections=sections,
        figures=figures,
        tables=tables,
        pages=pages,
        warning_count=len(warnings),
    )
    result = {
        "artifact_type": "paper2poster.representation",
        "schema_version": SCHEMA_VERSION,
        "document_id": document_id,
        "source": source,
        "metadata": metadata,
        "sections": sections,
        "figures": figures,
        "tables": tables,
        "layout": deepcopy(layout_result["layout"]),
        "fusion": {
            "sources": sources,
            "counts": {
                "pages": len(pages),
                "sections": len(sections),
                "figures": len(figures),
                "tables": len(tables),
            },
            "confidence": confidence,
            "warnings": warnings,
        },
    }
    debug = {
        "text_layout_matches": text_matches,
        "warnings": warnings,
        "confidence": confidence,
        "counts": result["fusion"]["counts"],
    }
    return result, debug
