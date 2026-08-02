"""Deterministic validators for the isolated hierarchical Module 3 profile."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
import re
from typing import Any

from .hierarchical_common import (
    CANONICAL_MACRO_TITLES,
    CONTENT_SCHEMA,
    MACRO_TYPES,
    NARRATIVE_SCHEMA,
    PRIMITIVE_TYPES,
    PROHIBITED_MACRO_TITLES,
    require_schema,
    schema_definition,
    validation_errors,
)


QUALIFIERS = ("may", "might", "could", "suggest", "hypothesis", "consistent with")
ACCEPTED_SINGLE_WORD_SUBSECTION_TITLES = frozenset({"Optimization", "Transferability", "Takeaway"})
WORD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9'×%-]*")
SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")


def _issue(code: str, path: str, message: str, **extra: Any) -> dict[str, Any]:
    return {"code": code, "path": path, "message": message, **extra}


def _words(text: str) -> list[str]:
    return WORD_RE.findall(text)


def _sentences(text: str) -> list[str]:
    return [item for item in SENTENCE_RE.split(text.strip()) if item]


def _content_elements(semantic: Mapping[str, Any]) -> dict[str, tuple[int, Mapping[str, Any]]]:
    return {
        str(item["source_id"]): (index, item)
        for index, item in enumerate(semantic.get("content_elements", []))
        if isinstance(item, Mapping) and item.get("source_id")
    }


def _semantic_ids(semantic: Mapping[str, Any]) -> dict[str, set[str]]:
    elements = _content_elements(semantic)
    return {
        "source_ids": set(elements) | {
            str(value)
            for group in semantic.get("paper_story", {}).values()
            for item in group.get("items", [])
            for value in item.get("source_ids", [])
        },
        "claim_ids": {str(item["claim_id"]) for item in semantic.get("evidence_map", {}).get("claims", [])},
        "evidence_ids": {str(item["evidence_id"]) for item in semantic.get("evidence_map", {}).get("evidence", [])},
        "contribution_ids": {str(item["contribution_id"]) for item in semantic.get("contributions", [])},
    }


def _check_refs(value: Mapping[str, Any], semantic: Mapping[str, Any], path: str) -> list[dict[str, Any]]:
    known = _semantic_ids(semantic)
    errors: list[dict[str, Any]] = []
    for field in ("source_ids", "claim_ids", "evidence_ids", "contribution_ids"):
        unknown = sorted(set(value.get(field, [])) - known[field])
        if unknown:
            errors.append(_issue("UNKNOWN_GROUNDING_ID", f"{path}/{field}", f"Unknown IDs: {unknown}"))
    return errors


def _pointer_value(document: Any, pointer: str) -> Any:
    prefix = "semantic_representation#"
    if not pointer.startswith(prefix):
        raise KeyError(pointer)
    current = document
    for token in pointer[len(prefix):].split("/")[1:]:
        token = token.replace("~1", "/").replace("~0", "~")
        current = current[int(token)] if isinstance(current, list) else current[token]
    return current


def _check_lineage(value: Mapping[str, Any], semantic: Mapping[str, Any], path: str) -> list[dict[str, Any]]:
    errors: list[dict[str, Any]] = []
    for index, pointer in enumerate(value.get("semantic_field_lineage", [])):
        try:
            _pointer_value(semantic, pointer)
        except (KeyError, IndexError, TypeError, ValueError):
            errors.append(_issue("INVALID_SEMANTIC_LINEAGE", f"{path}/semantic_field_lineage/{index}", f"Cannot resolve {pointer}"))
    return errors


def _macro_title(macro: Mapping[str, Any], *, field: str) -> str | None:
    key = tuple([str(macro["macro_type"]), *sorted(str(v) for v in macro.get("merged_types", []))])
    return CANONICAL_MACRO_TITLES.get(key)


def validate_narrative_payload(payload: Mapping[str, Any], *, semantic: Mapping[str, Any]) -> dict[str, Any]:
    errors = validation_errors(dict(payload), schema_definition(NARRATIVE_SCHEMA, "hierarchicalNarrativeResponse"))
    warnings: list[dict[str, Any]] = []
    sections = list(payload.get("macro_sections", []))
    subsections = list(payload.get("subsections", []))
    section_ids = [item.get("section_id") for item in sections]
    subsection_ids = [item.get("subsection_id") for item in subsections]
    if len(set(section_ids)) != len(section_ids):
        errors.append(_issue("DUPLICATE_SECTION_ID", "/macro_sections", "Macro section IDs must be unique"))
    if len(set(subsection_ids)) != len(subsection_ids):
        errors.append(_issue("DUPLICATE_SUBSECTION_ID", "/subsections", "Subsection IDs must be unique"))
    if [item.get("reading_order") for item in sections] != list(range(1, len(sections) + 1)):
        errors.append(_issue("INVALID_READING_ORDER", "/macro_sections", "Reading order must be contiguous"))
    for index, section in enumerate(sections):
        path = f"/macro_sections/{index}"
        if section.get("macro_type") not in MACRO_TYPES:
            errors.append(_issue("INVALID_MACRO_TAXONOMY", path, "Unsupported macro type"))
        title = str(section.get("title_intent", ""))
        if title.casefold() in PROHIBITED_MACRO_TITLES:
            errors.append(_issue("PROHIBITED_MACRO_TITLE", f"{path}/title_intent", f"{title!r} is a subsection-level title"))
        expected = _macro_title(section, field="title_intent")
        if expected and title != expected:
            errors.append(_issue("NONCANONICAL_MACRO_TITLE", f"{path}/title_intent", f"Expected {expected!r}"))
        if section.get("macro_type") == "conclusion" and semantic.get("paper_story", {}).get("conclusion", {}).get("status") != "present":
            errors.append(_issue("UNSUPPORTED_CONCLUSION", path, "A Conclusion macro requires an explicit conclusion in the semantic paper story"))
        errors.extend(_check_refs(section, semantic, path))
        child_ids = [item.get("subsection_id") for item in subsections if item.get("parent_section_id") == section.get("section_id")]
        if child_ids != section.get("subsection_ids", []):
            errors.append(_issue("HIERARCHY_MISMATCH", f"{path}/subsection_ids", "Declared children do not match subsection order"))
    intent_ids: list[str] = []
    for index, subsection in enumerate(subsections):
        path = f"/subsections/{index}"
        if subsection.get("parent_section_id") not in section_ids:
            errors.append(_issue("UNKNOWN_PARENT", f"{path}/parent_section_id", "Unknown macro section"))
        count = len(_words(str(subsection.get("title_intent", ""))))
        if count > 6 or (count < 2 and str(subsection.get("title_intent", "")) not in ACCEPTED_SINGLE_WORD_SUBSECTION_TITLES):
            warnings.append(_issue("SUBSECTION_TITLE_LENGTH", f"{path}/title_intent", "Subsection titles should contain 2–6 English words", word_count=count))
        errors.extend(_check_refs(subsection, semantic, path))
        for intent_index, intent in enumerate(subsection.get("primitive_intents", [])):
            intent_ids.append(str(intent.get("intent_id")))
            errors.extend(_check_refs(intent, semantic, f"{path}/primitive_intents/{intent_index}"))
    duplicates = [value for value, count in Counter(intent_ids).items() if count > 1]
    if duplicates:
        errors.append(_issue("DUPLICATE_INTENT_ID", "/subsections", f"Duplicate intent IDs: {duplicates}"))
    beat_roles = [item.get("beat_role") for item in payload.get("narrative_mappings", [])]
    if sorted(beat_roles) != sorted(["problem", "gap", "insight", "solution", "evidence", "impact"]):
        errors.append(_issue("NARRATIVE_MAPPING_INCOMPLETE", "/narrative_mappings", "Each narrative beat must have exactly one mapping"))
    selected = list(payload.get("selected_visual_source_ids", []))
    assignments = list(payload.get("visual_assignments", []))
    assigned = [item.get("source_id") for item in assignments]
    if Counter(selected) != Counter(assigned):
        errors.append(_issue("VISUAL_ASSIGNMENT_SET_MISMATCH", "/visual_assignments", "Every selected visual requires exactly one assignment"))
    elements = _content_elements(semantic)
    for index, assignment in enumerate(assignments):
        path = f"/visual_assignments/{index}"
        source_id = assignment.get("source_id")
        if source_id not in elements:
            errors.append(_issue("UNKNOWN_VISUAL", f"{path}/source_id", f"Unknown visual {source_id}"))
            continue
        if assignment.get("subsection_id") not in subsection_ids:
            errors.append(_issue("UNKNOWN_VISUAL_SUBSECTION", f"{path}/subsection_id", "Unknown assigned subsection"))
        parent = next((s.get("parent_section_id") for s in subsections if s.get("subsection_id") == assignment.get("subsection_id")), None)
        if parent != assignment.get("section_id"):
            errors.append(_issue("VISUAL_HIERARCHY_MISMATCH", path, "Visual macro/subsection assignment is inconsistent"))
        _, element = elements[source_id]
        semantic_roles = element.get("semantic_role", {})
        expected_scientific = semantic_roles.get("primary")
        if expected_scientific and assignment.get("scientific_role") != expected_scientific:
            errors.append(_issue("VISUAL_SCIENTIFIC_ROLE_MISMATCH", f"{path}/scientific_role", f"Expected {expected_scientific!r}"))
        if assignment.get("communication_role") != element.get("communication_role"):
            errors.append(_issue("VISUAL_COMMUNICATION_ROLE_MISMATCH", f"{path}/communication_role", "Communication role differs from semantic source"))
        errors.extend(_check_refs(assignment, semantic, path))
        errors.extend(_check_lineage(assignment, semantic, path))
    return {"valid": not errors, "errors": errors, "warnings": warnings, "counts": {"macro_sections": len(sections), "subsections": len(subsections), "primitive_intents": len(intent_ids), "visual_assignments": len(assignments)}}


def _atomic_units(primitive: Mapping[str, Any]) -> Iterable[tuple[str, Mapping[str, Any], str]]:
    kind = primitive.get("primitive_type")
    payload = primitive.get("payload", {})
    base = primitive.get("grounding", {})
    if kind in {"short_lede", "takeaway"}:
        yield str(payload.get("text", "")), base, "/payload/text"
    elif kind == "bullet_list":
        for index, item in enumerate(payload.get("items", [])):
            yield str(item.get("text", "")), item.get("grounding", {}), f"/payload/items/{index}/text"
    elif kind == "numbered_steps":
        for index, item in enumerate(payload.get("steps", [])):
            yield f"{item.get('title', '')} {item.get('description', '')}".strip(), item.get("grounding", {}), f"/payload/steps/{index}"
    elif kind == "comparison":
        for index, item in enumerate(payload.get("items", [])):
            yield str(item.get("statement", "")), item.get("grounding", {}), f"/payload/items/{index}/statement"
    elif kind == "example_box":
        for name in ("setup", "observation"):
            item = payload.get(name, {})
            yield str(item.get("text", "")), item.get("grounding", {}), f"/payload/{name}/text"
    elif kind == "figure_caption":
        yield str(payload.get("text", "")), base, "/payload/text"
    elif kind == "figure_annotation":
        for index, item in enumerate(payload.get("annotations", [])):
            yield str(item.get("text", "")), item.get("grounding", {}), f"/payload/annotations/{index}/text"
    elif kind == "evidence_interpretation":
        yield str(payload.get("statement", "")), base, "/payload/statement"
    elif kind == "limitation_callout":
        yield str(payload.get("statement", "")), base, "/payload/statement"
    elif kind == "equation_callout":
        yield str(payload.get("interpretation", "")), base, "/payload/interpretation"


def _semantic_text_for_grounding(grounding: Mapping[str, Any], semantic: Mapping[str, Any]) -> str:
    parts: list[str] = []
    ids = set(grounding.get("claim_ids", []))
    for item in semantic.get("evidence_map", {}).get("claims", []):
        if item.get("claim_id") in ids:
            parts.append(str(item.get("statement", "")))
    ids = set(grounding.get("evidence_ids", []))
    for item in semantic.get("evidence_map", {}).get("evidence", []):
        if item.get("evidence_id") in ids:
            parts.extend([str(item.get("description", "")), str(item.get("key_result", ""))])
    for pointer in grounding.get("semantic_field_lineage", []):
        try:
            value = _pointer_value(semantic, pointer)
            if isinstance(value, str):
                parts.append(value)
        except (KeyError, IndexError, TypeError, ValueError):
            pass
    return " ".join(parts)


def validate_content_payload(payload: Mapping[str, Any], *, semantic: Mapping[str, Any], narrative: Mapping[str, Any]) -> dict[str, Any]:
    errors = validation_errors(dict(payload), schema_definition(CONTENT_SCHEMA, "hierarchicalContentResponse"))
    warnings: list[dict[str, Any]] = []
    narrative_sections = narrative.get("macro_sections", [])
    narrative_subsections = {item["subsection_id"]: item for item in narrative.get("subsections", [])}
    sections = list(payload.get("macro_sections", []))
    if [s.get("section_id") for s in sections] != [s.get("section_id") for s in narrative_sections]:
        errors.append(_issue("CONTENT_NARRATIVE_SECTION_MISMATCH", "/macro_sections", "Content must preserve Narrative section order and IDs"))
    intents = {intent["intent_id"]: intent for sub in narrative.get("subsections", []) for intent in sub.get("primitive_intents", [])}
    primary_owners: defaultdict[str, list[str]] = defaultdict(list)
    primitive_ids: list[str] = []
    visual_refs: defaultdict[str, set[str]] = defaultdict(set)
    text_units: list[tuple[str, str]] = []
    grounded_atoms = 0
    total_atoms = 0
    primitive_counts: Counter[str] = Counter()
    for si, section in enumerate(sections):
        path = f"/macro_sections/{si}"
        expected_section = narrative_sections[si] if si < len(narrative_sections) else {}
        if section.get("display_title") != expected_section.get("title_intent"):
            errors.append(_issue("MACRO_TITLE_MISMATCH", f"{path}/display_title", "Display title must realize Narrative title intent unchanged"))
        actual_sub_ids = [s.get("subsection_id") for s in section.get("subsections", [])]
        if actual_sub_ids != expected_section.get("subsection_ids", []):
            errors.append(_issue("CONTENT_SUBSECTION_ORDER_MISMATCH", f"{path}/subsections", "Subsections must preserve Narrative hierarchy"))
        for sj, subsection in enumerate(section.get("subsections", [])):
            sub_path = f"{path}/subsections/{sj}"
            expected_sub = narrative_subsections.get(subsection.get("subsection_id"), {})
            if subsection.get("parent_section_id") != section.get("section_id"):
                errors.append(_issue("CONTENT_PARENT_MISMATCH", f"{sub_path}/parent_section_id", "Subsection parent is inconsistent"))
            if subsection.get("display_title") != expected_sub.get("title_intent"):
                errors.append(_issue("SUBSECTION_TITLE_MISMATCH", f"{sub_path}/display_title", "Display title must realize Narrative title intent"))
            title = str(subsection.get("display_title", ""))
            title_word_count = len(_words(title))
            if title_word_count > 6 or (title_word_count < 2 and title not in ACCEPTED_SINGLE_WORD_SUBSECTION_TITLES):
                warnings.append(_issue("SUBSECTION_TITLE_LENGTH", f"{sub_path}/display_title", "Subsection titles should contain 2–6 English words"))
            primitives = subsection.get("primitives", [])
            if len(primitives) == 1 and primitives[0].get("primitive_type") == "short_lede":
                errors.append(_issue("PROSE_ONLY_SUBSECTION", f"{sub_path}/primitives", "A subsection cannot contain only one prose lede"))
            for pi, primitive in enumerate(primitives):
                ppath = f"{sub_path}/primitives/{pi}"
                primitive_id = str(primitive.get("primitive_id"))
                primitive_ids.append(primitive_id)
                kind = str(primitive.get("primitive_type"))
                primitive_counts[kind] += 1
                if kind not in PRIMITIVE_TYPES or primitive.get("presentation_type") != kind:
                    errors.append(_issue("INVALID_PRIMITIVE_DISCRIMINATOR", ppath, "Primitive type and presentation type must agree"))
                errors.extend(_check_refs(primitive.get("grounding", {}), semantic, f"{ppath}/grounding"))
                errors.extend(_check_lineage(primitive.get("grounding", {}), semantic, f"{ppath}/grounding"))
                for intent_id in primitive.get("intent_ids", []):
                    if intent_id not in intents:
                        errors.append(_issue("UNKNOWN_INTENT", f"{ppath}/intent_ids", f"Unknown intent {intent_id}"))
                    elif primitive.get("coverage_mode") == "primary":
                        primary_owners[intent_id].append(primitive_id)
                payload_value = primitive.get("payload", {})
                if kind == "bullet_list":
                    items = payload_value.get("items", [])
                    if not 2 <= len(items) <= 4:
                        errors.append(_issue("BULLET_COUNT", f"{ppath}/payload/items", "Bullet lists require 2–4 items"))
                    labels = [item.get("label") for item in items]
                    if subsection.get("display_title") == "At a Glance" and not ({"Challenge", "Core Idea"} <= set(labels) and ({"Evidence", "Impact"} & set(labels))):
                        errors.append(_issue("AT_A_GLANCE_STRUCTURE", f"{ppath}/payload/items", "At a Glance requires Challenge, Core Idea, and Evidence or Impact"))
                if kind == "equation_callout":
                    pointer = payload_value.get("equation_source_lineage", "")
                    try:
                        source_value = _pointer_value(semantic, pointer)
                    except (KeyError, IndexError, TypeError, ValueError):
                        source_value = None
                    if not isinstance(source_value, str) or payload_value.get("equation") not in source_value:
                        errors.append(_issue("UNSUPPORTED_EQUATION", f"{ppath}/payload/equation", "Equation must occur verbatim at its semantic lineage"))
                if kind == "key_number":
                    if payload_value.get("evidence_id") not in _semantic_ids(semantic)["evidence_ids"] or not primitive.get("grounding", {}).get("evidence_ids"):
                        errors.append(_issue("UNSUPPORTED_KEY_NUMBER", f"{ppath}/payload", "Key Number requires valid evidence lineage"))
                if kind == "compact_table":
                    elements = _content_elements(semantic)
                    source_id = payload_value.get("table_source_id")
                    content = elements.get(source_id, (None, {}))[1].get("source_payload", {}).get("content")
                    if not isinstance(content, list):
                        errors.append(_issue("UNSUPPORTED_COMPACT_TABLE", f"{ppath}/payload", "Compact Table requires structured source cells"))
                    for ri, row in enumerate(payload_value.get("rows", [])):
                        for ci, cell in enumerate(row.get("cells", [])):
                            pointer = cell.get("source_cell_pointer", "")
                            try:
                                exact = _pointer_value(semantic, pointer)
                            except (KeyError, IndexError, TypeError, ValueError):
                                exact = object()
                            if exact != cell.get("value"):
                                errors.append(_issue("TABLE_CELL_MISMATCH", f"{ppath}/payload/rows/{ri}/cells/{ci}", "Cell value must exactly match its source pointer"))
                if kind == "limitation_callout":
                    if not primitive.get("grounding", {}).get("source_ids"):
                        errors.append(_issue("UNSUPPORTED_LIMITATION", ppath, "Limitation requires direct source grounding"))
                if kind in {"figure", "figure_caption", "figure_annotation"}:
                    source_id = payload_value.get("source_id") or payload_value.get("visual_source_id")
                    if source_id:
                        visual_refs[str(source_id)].add(kind)
                for text, grounding, suffix in _atomic_units(primitive):
                    total_atoms += 1
                    if grounding.get("source_ids") and grounding.get("semantic_field_lineage"):
                        grounded_atoms += 1
                    else:
                        errors.append(_issue("ATOMIC_GROUNDING_MISSING", f"{ppath}{suffix}", "Every atomic copy unit needs source IDs and semantic lineage"))
                    errors.extend(_check_refs(grounding, semantic, f"{ppath}{suffix}/grounding"))
                    errors.extend(_check_lineage(grounding, semantic, f"{ppath}{suffix}/grounding"))
                    wc = len(_words(text))
                    if kind == "bullet_list" and not 8 <= wc <= 22:
                        errors.append(_issue("BULLET_LENGTH", f"{ppath}{suffix}", "Bullet items require 8–22 English words", word_count=wc))
                    if kind not in {"figure_caption", "figure_annotation"} and wc > 70:
                        errors.append(_issue("PROSE_WORD_BUDGET", f"{ppath}{suffix}", "Ordinary copy primitive exceeds 70 English words", word_count=wc))
                    if len(_sentences(text)) >= 3:
                        errors.append(_issue("ABSTRACT_STYLE_PROSE", f"{ppath}{suffix}", "Three or more consecutive prose sentences are not allowed"))
                    source_text = _semantic_text_for_grounding(grounding, semantic).casefold()
                    required_qualifiers = {q for q in QUALIFIERS if q in source_text}
                    if required_qualifiers and not any(q in text.casefold() for q in required_qualifiers):
                        errors.append(_issue("QUALIFIER_DROPPED", f"{ppath}{suffix}", f"Grounded source qualifier must be preserved: {sorted(required_qualifiers)}"))
                    normalized = " ".join(_words(text.casefold()))
                    if normalized:
                        text_units.append((normalized, f"{ppath}{suffix}"))
    duplicates = [text for text, count in Counter(text for text, _ in text_units).items() if count > 1]
    if duplicates:
        errors.append(_issue("DUPLICATE_TEXT", "/macro_sections", f"Exactly duplicated copy units: {duplicates[:3]}"))
    for i, (left, left_path) in enumerate(text_units):
        left_tokens = set(left.split())
        for right, right_path in text_units[i + 1:]:
            right_tokens = set(right.split())
            similarity = len(left_tokens & right_tokens) / max(1, len(left_tokens | right_tokens))
            if similarity >= 0.75 and left != right:
                warnings.append(_issue("HIGH_TEXT_SIMILARITY", left_path, f"High similarity with {right_path}", similarity=round(similarity, 4)))
    for intent_id, intent in intents.items():
        owners = primary_owners.get(intent_id, [])
        if intent.get("required") and len(owners) != 1:
            errors.append(_issue("PRIMARY_INTENT_OWNER", "/macro_sections", f"Required intent {intent_id} has {len(owners)} primary owners"))
        elif len(owners) > 1:
            errors.append(_issue("DUPLICATE_PRIMARY_INTENT", "/macro_sections", f"Intent {intent_id} has multiple primary owners"))
    assignments = narrative.get("visual_assignments", [])
    for assignment in assignments:
        source_id = assignment["source_id"]
        roles = visual_refs.get(source_id, set())
        if "figure" not in roles or "figure_caption" not in roles:
            errors.append(_issue("VISUAL_PRIMITIVE_INCOMPLETE", "/macro_sections", f"{source_id} requires figure and caption primitives"))
    return {
        "valid": not errors,
        "errors": errors,
        "warnings": warnings,
        "primary_owners": dict(primary_owners),
        "counts": {"macro_sections": len(sections), "subsections": sum(len(s.get("subsections", [])) for s in sections), "primitives": len(primitive_ids), "primitive_types": dict(sorted(primitive_counts.items())), "atomic_units": total_atoms, "grounded_atomic_units": grounded_atoms},
    }


def validate_narrative_artifact(artifact: Mapping[str, Any], *, semantic: Mapping[str, Any], semantic_sha256: str) -> dict[str, Any]:
    errors = validation_errors(dict(artifact), __import__("module3.flow_rich.hierarchical_common", fromlist=["load_schema"]).load_schema(NARRATIVE_SCHEMA))
    payload = {key: artifact[key] for key in ("story_archetype", "main_message", "selected_visual_source_ids", "macro_sections", "subsections", "narrative_mappings", "visual_assignments") if key in artifact}
    report = validate_narrative_payload(payload, semantic=semantic)
    errors.extend(report["errors"])
    if artifact.get("document_id") != semantic.get("document_id"):
        errors.append(_issue("DOCUMENT_ID_MISMATCH", "/document_id", "Narrative and semantic document IDs differ"))
    if artifact.get("source", {}).get("semantic_representation_sha256") != semantic_sha256:
        errors.append(_issue("HASH_CHAIN_MISMATCH", "/source/semantic_representation_sha256", "Semantic hash mismatch"))
    return {**report, "valid": not errors, "errors": errors}


def validate_content_artifact(artifact: Mapping[str, Any], *, semantic: Mapping[str, Any], narrative: Mapping[str, Any], semantic_sha256: str, narrative_sha256: str) -> dict[str, Any]:
    errors = validation_errors(dict(artifact), __import__("module3.flow_rich.hierarchical_common", fromlist=["load_schema"]).load_schema(CONTENT_SCHEMA))
    payload = {key: artifact[key] for key in ("language", "macro_sections", "omissions") if key in artifact}
    report = validate_content_payload(payload, semantic=semantic, narrative=narrative)
    errors.extend(report["errors"])
    source = artifact.get("source", {})
    if source.get("semantic_representation_sha256") != semantic_sha256 or source.get("poster_narrative_sha256") != narrative_sha256:
        errors.append(_issue("HASH_CHAIN_MISMATCH", "/source", "Content input hash mismatch"))
    return {**report, "valid": not errors, "errors": errors}


__all__ = ["validate_content_artifact", "validate_content_payload", "validate_narrative_artifact", "validate_narrative_payload"]
