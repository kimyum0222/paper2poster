"""Grounding, ownership, and richness validation for Flow-rich Module 3."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from pathlib import Path
import re
from typing import Any

from module3.common import file_sha256
from module3.validate_content import (
    _ungrounded_numbers,
    content_coverage as legacy_content_coverage,
    validate_content_payload as validate_legacy_content_payload,
)
from module3.validate_narrative import (
    narrative_coverage as legacy_narrative_coverage,
    validate_narrative_payload as validate_legacy_narrative_payload,
)

from .common import (
    CONTENT_ROLES,
    CONTENT_SCHEMA,
    NARRATIVE_SCHEMA,
    ROLE_BUDGETS,
    response_schema,
    schema,
    validation_errors,
)


WORD_RE = re.compile(r"[A-Za-z0-9]+(?:[-'][A-Za-z0-9]+)*")
BULLET_RE = re.compile(r"(?m)^\s*(?:[-*•]|\d+[.)])\s+")
QUALIFIER_RE = re.compile(
    r"\b(?:hypothes(?:is|ize|ized)|may|might|could|suggests?|supports?|"
    r"consistent\s+with|tends?|appears?)\b",
    re.IGNORECASE,
)

# The current LLaMA semantic artifact names these implementation choices, but
# does not establish an evidence-linked causal explanation for benchmark
# performance.  This narrow guardrail protects the reviewed regression
# boundary; it is not intended to be a general semantic entailment engine.
ARCHITECTURE_MECHANISM_RE = re.compile(r"\b(?:RMSNorm|RoPE|SwiGLU)\b", re.IGNORECASE)
CAUSAL_ASSERTION_RE = re.compile(
    r"\b(?:cause[ds]?|causal|drive[ns]?|driven|explain[eds]?|responsible\s+for|"
    r"lead[ds]?\s+to|because\s+of|due\s+to|attribut(?:e|es|ed)\s+to)\b",
    re.IGNORECASE,
)
CAUSAL_NEGATION_RE = re.compile(
    r"\b(?:not|never|cannot|can't|doesn't|does\s+not|do\s+not|did\s+not|"
    r"without|no\s+(?:causal|evidence))\b",
    re.IGNORECASE,
)


def _error(
    errors: list[dict[str, str]], code: str, path: str, message: str
) -> None:
    errors.append({"code": code, "path": path, "message": message})


def _warning(
    warnings: list[dict[str, Any]],
    code: str,
    path: str,
    message: str,
    *,
    source_ids: Iterable[str] = (),
) -> None:
    warnings.append(
        {
            "code": code,
            "path": path,
            "message": message,
            "source_ids": list(source_ids),
        }
    )


def _known(semantic: Mapping[str, Any]) -> dict[str, set[str]]:
    return {
        "source": {item["source_id"] for item in semantic["content_elements"]},
        "claim": {
            item["claim_id"] for item in semantic["evidence_map"]["claims"]
        },
        "evidence": {
            item["evidence_id"]
            for item in semantic["evidence_map"]["evidence"]
        },
        "contribution": {
            item["contribution_id"] for item in semantic["contributions"]
        },
    }


def _check_refs(
    values: Iterable[str],
    known: set[str],
    *,
    kind: str,
    path: str,
    errors: list[dict[str, str]],
) -> None:
    for value in sorted(set(values) - known):
        _error(errors, f"UNKNOWN_{kind.upper()}_REF", path, value)


def _refs_of(value: Mapping[str, Any]) -> tuple[set[str], ...]:
    return (
        set(value["source_ids"]),
        set(value["claim_ids"]),
        set(value["evidence_ids"]),
        set(value["contribution_ids"]),
    )


def _check_all_refs(
    value: Mapping[str, Any],
    *,
    path: str,
    known: Mapping[str, set[str]],
    errors: list[dict[str, str]],
) -> None:
    for field, kind in (
        ("source_ids", "source"),
        ("claim_ids", "claim"),
        ("evidence_ids", "evidence"),
        ("contribution_ids", "contribution"),
    ):
        _check_refs(
            value[field],
            known[kind],
            kind=kind,
            path=f"{path}.{field}",
            errors=errors,
        )


def _semantic_pointer_exists(semantic: Any, lineage: str) -> bool:
    prefix = "semantic_representation#"
    if not lineage.startswith(prefix):
        return False
    pointer = lineage[len(prefix) :]
    if not pointer.startswith("/"):
        return False
    current = semantic
    for raw in pointer[1:].split("/"):
        token = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(current, Mapping):
            if token not in current:
                return False
            current = current[token]
        elif isinstance(current, list) and token.isdigit():
            index = int(token)
            if index >= len(current):
                return False
            current = current[index]
        else:
            return False
    return True


def _normalized_text(value: str) -> str:
    return " ".join(WORD_RE.findall(value.lower()))


def _token_set(value: str) -> set[str]:
    return set(WORD_RE.findall(value.lower()))


def _similarity(left: str, right: str) -> float:
    a = _token_set(left)
    b = _token_set(right)
    if len(a) < 6 or len(b) < 6:
        return 0.0
    return len(a & b) / len(a | b)


def _unsupported_architecture_causality(value: str) -> bool:
    """Return true for an unqualified architecture-level causal assertion."""
    for sentence in re.split(r"(?<=[.!?;])\s+", value):
        if (
            ARCHITECTURE_MECHANISM_RE.search(sentence)
            and CAUSAL_ASSERTION_RE.search(sentence)
            and not CAUSAL_NEGATION_RE.search(sentence)
        ):
            return True
    return False


def validate_narrative_payload(
    payload: dict[str, Any], *, semantic: dict[str, Any]
) -> dict[str, Any]:
    errors = validation_errors(
        payload, response_schema(NARRATIVE_SCHEMA, "narrativePlanningOutput")
    )
    warnings: list[dict[str, Any]] = []
    if errors:
        return {"valid": False, "errors": errors, "warnings": warnings}

    legacy = {
        "poster_story": payload["poster_story"],
        "sections": [
            {key: value for key, value in section.items() if key != "content_intents"}
            for section in payload["sections"]
        ],
        "visual_story": payload["visual_story"],
    }
    legacy_report = validate_legacy_narrative_payload(
        legacy, semantic=semantic, validate_schema=False
    )
    errors.extend(legacy_report["errors"])
    warnings.extend(legacy_report["warnings"])

    known = _known(semantic)
    capabilities = payload["content_capabilities"]
    roles = [item["content_role"] for item in capabilities]
    if set(roles) != set(CONTENT_ROLES) or len(roles) != len(set(roles)):
        _error(
            errors,
            "CONTENT_CAPABILITY_COVERAGE",
            "$.content_capabilities",
            "exactly one capability is required for every Flow-rich content role",
        )
    capability_by_role = {item["content_role"]: item for item in capabilities}
    for index, capability in enumerate(capabilities):
        _check_all_refs(
            capability,
            path=f"$.content_capabilities[{index}]",
            known=known,
            errors=errors,
        )
        if (
            capability["content_role"] in {"why_it_works", "evidence_interpretation"}
            and capability["availability"] != "unavailable"
            and not (capability["claim_ids"] or capability["evidence_ids"])
        ):
            _error(
                errors,
                "ANALYTIC_CAPABILITY_UNGROUNDED",
                f"$.content_capabilities[{index}]",
                "why_it_works/evidence_interpretation needs a claim or evidence",
            )

    intent_ids: list[str] = []
    overview_intents: list[tuple[int, Mapping[str, Any]]] = []
    for section_index, section in enumerate(payload["sections"]):
        section_refs = _refs_of(section)
        for intent_index, intent in enumerate(section["content_intents"]):
            path = (
                f"$.sections[{section_index}].content_intents[{intent_index}]"
            )
            intent_ids.append(intent["intent_id"])
            _check_all_refs(intent, path=path, known=known, errors=errors)
            capability = capability_by_role.get(intent["content_role"])
            if capability and capability["availability"] == "unavailable":
                _error(
                    errors,
                    "INTENT_FOR_UNAVAILABLE_ROLE",
                    path,
                    intent["content_role"],
                )
            for actual, allowed, kind in zip(
                _refs_of(intent), section_refs, ("source", "claim", "evidence", "contribution")
            ):
                if not actual <= allowed:
                    _error(
                        errors,
                        f"INTENT_{kind.upper()}_OUTSIDE_SECTION",
                        path,
                        repr(sorted(actual - allowed)),
                    )
            if intent["content_role"] == "paper_overview":
                overview_intents.append((section_index, intent))

    for intent_id, count in Counter(intent_ids).items():
        if count > 1:
            _error(
                errors,
                "DUPLICATE_INTENT_ID",
                "$.sections[*].content_intents",
                intent_id,
            )
    if len(overview_intents) != 1:
        _error(
            errors,
            "OVERVIEW_INTENT_COUNT",
            "$.sections[*].content_intents",
            "exactly one paper_overview intent is required",
        )
    elif overview_intents[0][0] != 0:
        _error(
            errors,
            "OVERVIEW_NOT_FIRST",
            "$.sections",
            "paper_overview must be in the first narrative section",
        )
    elif not overview_intents[0][1]["required"]:
        _error(
            errors,
            "OVERVIEW_NOT_REQUIRED",
            "$.sections[0].content_intents",
            "paper_overview must be required",
        )

    return {"valid": not errors, "errors": errors, "warnings": warnings}


def validate_narrative_artifact(
    narrative: dict[str, Any],
    *,
    semantic: dict[str, Any],
    semantic_path: str | Path,
) -> dict[str, Any]:
    errors = validation_errors(narrative, schema(NARRATIVE_SCHEMA))
    warnings: list[dict[str, Any]] = []
    if errors:
        return {
            "valid": False,
            "schema_version": narrative.get("schema_version"),
            "document_id": narrative.get("document_id"),
            "input_hash_checked": False,
            "errors": errors,
            "warnings": warnings,
        }
    semantic_path = Path(semantic_path).resolve()
    if narrative["document_id"] != semantic["document_id"]:
        _error(errors, "DOCUMENT_ID_MISMATCH", "$.document_id", semantic["document_id"])
    source = narrative["source"]
    for field, expected in (
        ("semantic_representation_path", semantic_path.name),
        ("semantic_representation_sha256", file_sha256(semantic_path)),
        ("semantic_schema_version", semantic["schema_version"]),
        ("document_id", semantic["document_id"]),
    ):
        if source[field] != expected:
            _error(errors, "SEMANTIC_SOURCE_MISMATCH", f"$.source.{field}", f"expected {expected}")
    payload = {
        "poster_story": narrative["poster_story"],
        "sections": narrative["sections"],
        "visual_story": narrative["visual_story"],
        "content_capabilities": narrative["content_capabilities"],
    }
    report = validate_narrative_payload(payload, semantic=semantic)
    errors.extend(report["errors"])
    warnings.extend(report["warnings"])
    return {
        "valid": not errors,
        "schema_version": narrative["schema_version"],
        "document_id": narrative["document_id"],
        "input_hash_checked": True,
        "errors": errors,
        "warnings": warnings,
    }


def validate_content_payload(
    payload: dict[str, Any],
    *,
    semantic: dict[str, Any],
    narrative: dict[str, Any],
) -> dict[str, Any]:
    errors = validation_errors(
        payload, response_schema(CONTENT_SCHEMA, "contentGenerationOutput")
    )
    warnings: list[dict[str, Any]] = []
    if errors:
        return {"valid": False, "errors": errors, "warnings": warnings}

    legacy_report = validate_legacy_content_payload(
        {"language": payload["language"], "sections": payload["sections"]},
        semantic=semantic,
        narrative=narrative,
        validate_schema=False,
    )
    errors.extend(legacy_report["errors"])
    warnings.extend(legacy_report["warnings"])

    known = _known(semantic)
    content_by_id = {
        value["source_id"]: value for value in semantic["content_elements"]
    }
    claims_by_id = {
        value["claim_id"]: value for value in semantic["evidence_map"]["claims"]
    }
    evidence_by_id = {
        value["evidence_id"]: value
        for value in semantic["evidence_map"]["evidence"]
    }
    links = {
        (value["claim_id"], value["evidence_id"])
        for value in semantic["evidence_map"]["links"]
    }
    intents: dict[str, tuple[str, Mapping[str, Any]]] = {}
    required_intents: set[str] = set()
    for section in narrative["sections"]:
        for intent in section["content_intents"]:
            intents[intent["intent_id"]] = (section["id"], intent)
            if intent["required"]:
                required_intents.add(intent["intent_id"])

    primary_owner: dict[str, str] = {}
    primary_ref_owner: dict[tuple[tuple[str, ...], tuple[str, ...]], str] = {}
    normalized_owner: dict[str, str] = {}
    all_blocks: list[tuple[str, Mapping[str, Any], str]] = []
    overview_blocks: list[tuple[int, Mapping[str, Any]]] = []
    captioned_visuals: list[str] = []
    for section_index, section in enumerate(payload["sections"]):
        for block_index, block in enumerate(section["content_blocks"]):
            path = f"$.sections[{section_index}].content_blocks[{block_index}]"
            all_blocks.append((path, block, section["id"]))
            _check_all_refs(block, path=path, known=known, errors=errors)
            for lineage in block["semantic_field_lineage"]:
                if not _semantic_pointer_exists(semantic, lineage):
                    _error(errors, "UNKNOWN_SEMANTIC_LINEAGE", f"{path}.semantic_field_lineage", lineage)
            for intent_id in block["intent_ids"]:
                record = intents.get(intent_id)
                if record is None:
                    _error(errors, "UNKNOWN_INTENT", f"{path}.intent_ids", intent_id)
                    continue
                intent_section, intent = record
                if intent_section != section["id"]:
                    _error(errors, "INTENT_SECTION_MISMATCH", f"{path}.intent_ids", intent_id)
                if intent["content_role"] != block["content_role"]:
                    _error(errors, "INTENT_ROLE_MISMATCH", f"{path}.content_role", intent_id)
                for actual, allowed, kind in zip(
                    _refs_of(block), _refs_of(intent), ("source", "claim", "evidence", "contribution")
                ):
                    if not actual <= allowed:
                        _error(errors, f"BLOCK_{kind.upper()}_OUTSIDE_INTENT", path, repr(sorted(actual - allowed)))
                if block["coverage_mode"] == "primary":
                    previous = primary_owner.get(intent_id)
                    if previous is not None:
                        _error(errors, "DUPLICATE_PRIMARY_INTENT", path, f"{intent_id} already owned by {previous}")
                    else:
                        primary_owner[intent_id] = block["block_id"]

            if block["coverage_mode"] == "primary" and block["type"] not in {"figure_caption", "figure_annotation"}:
                key = (tuple(sorted(block["claim_ids"])), tuple(sorted(block["evidence_ids"])))
                if key != ((), ()):
                    previous = primary_ref_owner.get(key)
                    if previous is not None:
                        _error(errors, "DUPLICATE_PRIMARY_CLAIM_EVIDENCE", path, f"same claim/evidence bundle already owned by {previous}")
                    else:
                        primary_ref_owner[key] = block["block_id"]

            normalized = _normalized_text(block["text"])
            previous = normalized_owner.get(normalized)
            if previous is not None:
                _error(errors, "DUPLICATE_BLOCK_TEXT", f"{path}.text", f"duplicates {previous}")
            else:
                normalized_owner[normalized] = block["block_id"]

            role = block["content_role"]
            budget = ROLE_BUDGETS[role]
            words = len(WORD_RE.findall(block["text"]))
            bullets = len(BULLET_RE.findall(block["text"]))
            if words > budget["max_words"]:
                _error(errors, "CONTENT_ROLE_MAX_WORDS", f"{path}.text", f"{words} > {budget['max_words']}")
            if bullets > budget["max_bullets"]:
                _error(errors, "CONTENT_ROLE_MAX_BULLETS", f"{path}.text", f"{bullets} > {budget['max_bullets']}")
            status = block["budget_status"]
            if words < budget["min_words"] and status["status"] != "insufficient_grounded_content":
                _error(errors, "BELOW_MIN_WITHOUT_REASON", f"{path}.budget_status", f"{words} < {budget['min_words']}")
            if words >= budget["min_words"] and status["status"] == "insufficient_grounded_content":
                _warning(warnings, "UNNECESSARY_INSUFFICIENT_STATUS", f"{path}.budget_status", "block meets the advisory minimum", source_ids=block["source_ids"])

            if role in {"why_it_works", "evidence_interpretation"} and not (block["claim_ids"] or block["evidence_ids"]):
                _error(errors, "ANALYTIC_BLOCK_UNGROUNDED", path, role)
            if _unsupported_architecture_causality(block["text"]):
                _error(
                    errors,
                    "UNSUPPORTED_MECHANISM_CAUSALITY",
                    f"{path}.text",
                    "RMSNorm/RoPE/SwiGLU cannot be asserted as a causal explanation from the current semantic artifact",
                )
            if block["grounding_mode"] == "qualified_hypothesis" and not QUALIFIER_RE.search(block["text"]):
                _error(errors, "HYPOTHESIS_QUALIFIER_MISSING", f"{path}.text", "qualified_hypothesis text must preserve uncertainty")
            if role == "evidence_interpretation":
                if not block["claim_ids"] or not block["evidence_ids"]:
                    _error(errors, "EVIDENCE_INTERPRETATION_LINK_REQUIRED", path, "both claim_ids and evidence_ids are required")
                elif not any((claim, evidence) in links for claim in block["claim_ids"] for evidence in block["evidence_ids"]):
                    _error(errors, "EVIDENCE_INTERPRETATION_DISCONNECTED", path, "no selected claim/evidence link exists")
            if role == "limitation" and not (block["claim_ids"] or block["evidence_ids"]):
                if block["grounding_mode"] != "direct_source":
                    _error(errors, "DIRECT_LIMITATION_MODE_REQUIRED", f"{path}.grounding_mode", "source-only limitation must use direct_source")
            for token in sorted(
                _ungrounded_numbers(
                    block["text"],
                    source_ids=block["source_ids"],
                    claim_ids=block["claim_ids"],
                    evidence_ids=block["evidence_ids"],
                    content_by_id=content_by_id,
                    claims_by_id=claims_by_id,
                    evidence_by_id=evidence_by_id,
                )
            ):
                _error(errors, "UNGROUNDED_NUMERIC_TOKEN", f"{path}.text", token)
            if role == "paper_overview":
                overview_blocks.append((section_index, block))
            elif block["type"] == "problem_statement":
                _error(
                    errors,
                    "OVERVIEW_PROBLEM_DUPLICATION",
                    path,
                    "paper_overview owns the compact problem facet; do not add a second problem_statement Block",
                )
            if block["type"] == "figure_caption":
                captioned_visuals.append(block["visual_source_id"])

    for intent_id in sorted(required_intents - set(primary_owner)):
        _error(errors, "REQUIRED_INTENT_UNCOVERED", "$.sections", intent_id)

    if len(overview_blocks) != 1:
        _error(errors, "OVERVIEW_BLOCK_COUNT", "$.sections", "exactly one paper_overview block is required")
    else:
        section_index, overview = overview_blocks[0]
        if section_index != 0:
            _error(errors, "OVERVIEW_BLOCK_NOT_FIRST", "$.sections", overview["block_id"])
        lineage = overview["semantic_field_lineage"]
        facets = {
            "problem": any("/paper_story/problem" in item for item in lineage),
            "approach": any("/paper_story/solution" in item or "/paper_story/key_insight" in item for item in lineage),
            "finding_or_impact": any("/paper_story/evidence" in item or "/paper_story/impact" in item or "/evidence_map/" in item for item in lineage),
        }
        for facet, present in facets.items():
            if not present:
                _error(errors, "OVERVIEW_FACET_MISSING", "$.sections[0]", facet)

    selected_visuals = [item["source_id"] for item in narrative["visual_story"]]
    if Counter(captioned_visuals) != Counter(selected_visuals):
        _error(errors, "VISUAL_CAPTION_COVERAGE", "$.sections", f"expected {selected_visuals}, got {captioned_visuals}")

    capability_by_role = {
        item["content_role"]: item for item in narrative["content_capabilities"]
    }
    covered_roles = {block["content_role"] for _, block, _ in all_blocks}
    omission_roles: list[str] = []
    for index, omission in enumerate(payload["omissions"]):
        path = f"$.omissions[{index}]"
        role = omission["content_role"]
        omission_roles.append(role)
        _check_refs(
            omission["source_ids"],
            known["source"],
            kind="source",
            path=f"{path}.source_ids",
            errors=errors,
        )
        if role in covered_roles:
            _error(errors, "OMITTED_ROLE_HAS_BLOCK", path, role)
        capability = capability_by_role.get(role)
        if capability is not None and not set(omission["source_ids"]) <= set(capability["source_ids"]):
            _error(errors, "OMISSION_SOURCE_OUTSIDE_CAPABILITY", path, role)
    for role, count in Counter(omission_roles).items():
        if count > 1:
            _error(errors, "DUPLICATE_OMISSION", "$.omissions", role)
    for role in CONTENT_ROLES:
        capability = capability_by_role.get(role)
        if capability is None:
            continue
        covered = role in covered_roles
        omitted = role in omission_roles
        if capability["availability"] == "unavailable" and covered:
            _error(errors, "UNAVAILABLE_ROLE_HAS_BLOCK", "$.sections", role)
        if not covered and not omitted:
            _error(errors, "UNCOVERED_ROLE_NOT_DECLARED", "$.omissions", role)

    for index, (left_path, left, _) in enumerate(all_blocks):
        for right_path, right, _ in all_blocks[index + 1 :]:
            score = _similarity(left["text"], right["text"])
            if score >= 0.8:
                _warning(warnings, "HIGH_TEXT_SIMILARITY", right_path, f"Jaccard similarity {score:.3f} with {left['block_id']}", source_ids=right["source_ids"])

    return {
        "valid": not errors,
        "errors": errors,
        "warnings": warnings,
        "primary_owners": primary_owner,
    }


def validate_content_artifact(
    content: dict[str, Any],
    *,
    semantic: dict[str, Any],
    narrative: dict[str, Any],
    semantic_path: str | Path,
    narrative_path: str | Path,
) -> dict[str, Any]:
    errors = validation_errors(content, schema(CONTENT_SCHEMA))
    warnings: list[dict[str, Any]] = []
    if errors:
        return {
            "valid": False,
            "schema_version": content.get("schema_version"),
            "document_id": content.get("document_id"),
            "input_hashes_checked": False,
            "errors": errors,
            "warnings": warnings,
        }
    semantic_path = Path(semantic_path).resolve()
    narrative_path = Path(narrative_path).resolve()
    if content["document_id"] != semantic["document_id"] or content["document_id"] != narrative["document_id"]:
        _error(errors, "DOCUMENT_ID_MISMATCH", "$.document_id", content["document_id"])
    source = content["source"]
    expectations = {
        "semantic_representation_path": semantic_path.name,
        "semantic_representation_sha256": file_sha256(semantic_path),
        "semantic_schema_version": semantic["schema_version"],
        "poster_narrative_path": narrative_path.name,
        "poster_narrative_sha256": file_sha256(narrative_path),
        "poster_narrative_schema_version": narrative["schema_version"],
        "document_id": semantic["document_id"],
    }
    for field, expected in expectations.items():
        if source[field] != expected:
            _error(errors, "CONTENT_SOURCE_MISMATCH", f"$.source.{field}", f"expected {expected}")
    payload = {
        "language": content["language"],
        "sections": [
            {
                **section,
                "content_blocks": [
                    {key: value for key, value in block.items() if key != "budget"}
                    for block in section["content_blocks"]
                ],
            }
            for section in content["sections"]
        ],
        "omissions": content["omissions"],
    }
    report = validate_content_payload(payload, semantic=semantic, narrative=narrative)
    errors.extend(report["errors"])
    warnings.extend(report["warnings"])
    for section in content["sections"]:
        for block in section["content_blocks"]:
            if block["budget"] != ROLE_BUDGETS[block["content_role"]]:
                _error(errors, "ROLE_BUDGET_MISMATCH", "$.sections", block["block_id"])
    return {
        "valid": not errors,
        "schema_version": content["schema_version"],
        "document_id": content["document_id"],
        "input_hashes_checked": True,
        "errors": errors,
        "warnings": warnings,
        "primary_owners": report.get("primary_owners", {}),
    }


__all__ = [
    "legacy_content_coverage",
    "legacy_narrative_coverage",
    "validate_content_artifact",
    "validate_content_payload",
    "validate_narrative_artifact",
    "validate_narrative_payload",
]
