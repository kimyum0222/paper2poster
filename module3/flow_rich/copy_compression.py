#!/usr/bin/env python3
"""Build a semantics-preserving compact projection of hierarchical poster copy.

The module is deliberately paper-independent.  Agent-authored replacements are
accepted only through a hash-locked plan; Python validates budgets, immutable
hierarchy/grounding, lexical safety signals, and the complete downstream hash
chain.  It never selects a template, changes a visual, or invokes Module 4.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from typing import Any, Iterable, Mapping

from module3.common import load_validated_semantic, utc_now

from .hierarchical import _build_assets, _build_reports, _build_spec
from .hierarchical_common import (
    COPY_DEDUPLICATION_REPORT_SCHEMA,
    COPY_GROUNDING_REPORT_SCHEMA,
    COPY_PLAN_SCHEMA,
    COPY_PROFILE_SCHEMA,
    COPY_REPORT_SCHEMA,
    COPY_SEMANTIC_REPORT_SCHEMA,
    Module3Error,
    file_sha256,
    load_json_object,
    require_schema,
    write_json_atomic,
)
from .hierarchical_validation import validate_content_artifact


ROOT = Path(__file__).resolve().parent
DEFAULT_PROFILE = ROOT / "profiles/a0_concise_copy_profile.json"
REPORT_VERSION = "1.0.0"
WORD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9'×%+.-]*")
NUMBER_RE = re.compile(r"(?<![A-Za-z])[-+]?\d+(?:\.\d+)?%?")
SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")
QUALIFIERS = ("may", "might", "could", "can", "consistent with", "hypothesis")
NEGATION_MARKERS = (" not ", " no ", "without", "lack", "limited", " only ", "never", "cannot", "doesn't", "don't")
DIRECTION_MARKERS = ("improve over", "outperform", "higher", "lower", "increase", "decrease", "more than", "less than")
LABEL_ROLES = frozenset({"numbered_step_title", "comparison_label", "example_box_title", "figure_annotation_label"})


def _words(text: str) -> list[str]:
    return WORD_RE.findall(text)


def _normalized(text: str) -> str:
    return " ".join(word.casefold() for word in _words(text))


def _sha(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _relative(path: Path, base: Path) -> str:
    return Path(os.path.relpath(path.resolve(), base.resolve())).as_posix()


def _issue(code: str, path: str, message: str, **context: Any) -> dict[str, Any]:
    value: dict[str, Any] = {"code": code, "path": path, "message": message}
    if context:
        value["context"] = context
    return value


def _unit(
    primitive: Mapping[str, Any], path: tuple[str | int, ...], role: str,
    text: str, grounding: Mapping[str, Any],
) -> dict[str, Any]:
    pointer = "/".join(str(part) for part in path)
    primitive_id = str(primitive["primitive_id"])
    return {
        "atomic_unit_id": f"{primitive_id}:{pointer}",
        "primitive_id": primitive_id,
        "presentation_type": primitive["presentation_type"],
        "role": role,
        "path": list(path),
        "json_pointer": pointer,
        "text": text,
        "grounding": deepcopy(dict(grounding)),
        "intent_ids": list(primitive["intent_ids"]),
        "coverage_mode": primitive["coverage_mode"],
    }


def visible_copy_units(content: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Return every renderer-visible primitive text field in stable order."""
    units: list[dict[str, Any]] = []
    for section in content.get("macro_sections", []):
        for subsection in section.get("subsections", []):
            for primitive in subsection.get("primitives", []):
                kind = primitive["primitive_type"]
                payload = primitive["payload"]
                base = primitive["grounding"]
                if kind == "short_lede":
                    units.append(_unit(primitive, ("payload", "text"), "short_lede", payload["text"], base))
                elif kind == "bullet_list":
                    for index, item in enumerate(payload["items"]):
                        units.append(_unit(primitive, ("payload", "items", index, "text"), "bullet_item", item["text"], item["grounding"]))
                elif kind == "numbered_steps":
                    for index, item in enumerate(payload["steps"]):
                        units.append(_unit(primitive, ("payload", "steps", index, "title"), "numbered_step_title", item["title"], item["grounding"]))
                        units.append(_unit(primitive, ("payload", "steps", index, "description"), "numbered_step_description", item["description"], item["grounding"]))
                elif kind == "comparison":
                    for index, item in enumerate(payload["items"]):
                        units.append(_unit(primitive, ("payload", "items", index, "label"), "comparison_label", item["label"], item["grounding"]))
                        units.append(_unit(primitive, ("payload", "items", index, "statement"), "comparison_body", item["statement"], item["grounding"]))
                elif kind == "example_box":
                    units.append(_unit(primitive, ("payload", "title"), "example_box_title", payload["title"], base))
                    for name in ("setup", "observation"):
                        units.append(_unit(primitive, ("payload", name, "text"), "example_box_body", payload[name]["text"], payload[name]["grounding"]))
                elif kind == "figure_caption":
                    units.append(_unit(primitive, ("payload", "text"), "figure_caption", payload["text"], base))
                elif kind == "figure_annotation":
                    for index, item in enumerate(payload["annotations"]):
                        units.append(_unit(primitive, ("payload", "annotations", index, "target_label"), "figure_annotation_label", item["target_label"], item["grounding"]))
                        units.append(_unit(primitive, ("payload", "annotations", index, "text"), "figure_annotation", item["text"], item["grounding"]))
                elif kind == "evidence_interpretation":
                    units.append(_unit(primitive, ("payload", "statement"), "evidence_interpretation", payload["statement"], base))
                    for index, condition in enumerate(payload.get("conditions", [])):
                        units.append(_unit(primitive, ("payload", "conditions", index), "evidence_condition", condition, base))
                elif kind == "limitation_callout":
                    units.append(_unit(primitive, ("payload", "statement"), "limitation_statement", payload["statement"], base))
                    units.append(_unit(primitive, ("payload", "scope"), "limitation_scope", payload["scope"], base))
                elif kind == "takeaway":
                    units.append(_unit(primitive, ("payload", "text"), "takeaway", payload["text"], base))
                elif kind == "equation_callout":
                    units.append(_unit(primitive, ("payload", "interpretation"), "short_lede", payload["interpretation"], base))
    return units


def _set_path(content: dict[str, Any], unit: Mapping[str, Any], value: str) -> None:
    primitive_id = unit["primitive_id"]
    primitive = next(
        primitive
        for section in content["macro_sections"]
        for subsection in section["subsections"]
        for primitive in subsection["primitives"]
        if primitive["primitive_id"] == primitive_id
    )
    current: Any = primitive
    for part in unit["path"][:-1]:
        current = current[part]
    current[unit["path"][-1]] = value


def _structure_fingerprint(content: Mapping[str, Any]) -> str:
    value = deepcopy({key: content[key] for key in ("language", "macro_sections", "omissions")})
    for unit in visible_copy_units(value):
        _set_path(value, unit, "<VISIBLE_COPY>")
    return _sha(value)


def _polarity_present(text: str) -> bool:
    padded = f" {text.casefold()} "
    return any(marker in padded for marker in NEGATION_MARKERS)


def _entity_tokens(text: str) -> set[str]:
    result = set()
    for word in _words(text):
        if any(character.isupper() for character in word[1:]) or (len(word) > 1 and word.isupper()):
            result.add(word.casefold())
    return result


def _semantic_checks(before: str, after: str, assertions: Mapping[str, Any] | None) -> tuple[dict[str, bool], list[str]]:
    before_lower = f" {before.casefold()} "
    after_lower = f" {after.casefold()} "
    required_qualifiers = [item for item in QUALIFIERS if item in before_lower]
    required_directions = [item for item in DIRECTION_MARKERS if item in before_lower]
    before_numbers = NUMBER_RE.findall(before)
    after_numbers = NUMBER_RE.findall(after)
    before_tokens = set(_normalized(before).split())
    after_tokens = set(_normalized(after).split())
    lexical_retention = len(before_tokens & after_tokens) / max(1, len(after_tokens))
    checks = {
        "numbers_preserved": before_numbers == after_numbers,
        "entities_preserved": _entity_tokens(after) <= {token.casefold() for token in _words(before)},
        "negation_preserved": not _polarity_present(before) or _polarity_present(after),
        "qualifiers_preserved": all(item in after_lower for item in required_qualifiers),
        "comparison_direction_preserved": all(item in after_lower for item in required_directions),
        "not_mechanical_truncation": not (before.startswith(after) and len(after) < len(before) and after[-1:] not in ".!?;:"),
        "lexical_lineage_signal": lexical_retention >= 0.35,
        "maximum_two_sentences": len([item for item in SENTENCE_RE.split(after.strip()) if item]) <= 2,
    }
    if assertions is not None:
        checks.update({f"agent_{key}": value is True for key, value in assertions.items()})
    return checks, [name for name, passed in checks.items() if not passed]


def _duplicates(units: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    values = [(unit["atomic_unit_id"], _normalized(str(unit["text"]))) for unit in units if _normalized(str(unit["text"]))]
    counts = Counter(text for _, text in values)
    exact = sorted(text for text, count in counts.items() if count > 1)
    similar = []
    for index, (left_id, left) in enumerate(values):
        left_tokens = set(left.split())
        for right_id, right in values[index + 1:]:
            right_tokens = set(right.split())
            score = len(left_tokens & right_tokens) / max(1, len(left_tokens | right_tokens))
            if score >= 0.75 and left != right:
                similar.append({"left": left_id, "right": right_id, "similarity": round(score, 4)})
    return {"exact_duplicates": exact, "exact_duplicate_count": len(exact), "high_similarity_pairs": similar, "high_similarity_count": len(similar)}


def _primary_owners(content: Mapping[str, Any]) -> dict[str, list[str]]:
    owners: defaultdict[str, list[str]] = defaultdict(list)
    for section in content["macro_sections"]:
        for subsection in section["subsections"]:
            for primitive in subsection["primitives"]:
                if primitive["coverage_mode"] == "primary":
                    for intent_id in primitive["intent_ids"]:
                        owners[intent_id].append(primitive["primitive_id"])
    return dict(sorted(owners.items()))


def validate_compression(
    *, original: Mapping[str, Any], compact: Mapping[str, Any], plan: Mapping[str, Any],
    profile: Mapping[str, Any], semantic: Mapping[str, Any], narrative: Mapping[str, Any],
    semantic_sha256: str, narrative_sha256: str,
) -> dict[str, dict[str, Any]]:
    original_units = {unit["atomic_unit_id"]: unit for unit in visible_copy_units(original)}
    compact_units = {unit["atomic_unit_id"]: unit for unit in visible_copy_units(compact)}
    replacements = {item["atomic_unit_id"]: item for item in plan["replacements"]}
    errors: list[dict[str, Any]] = []
    if len(replacements) != len(plan["replacements"]):
        errors.append(_issue("DUPLICATE_REPLACEMENT", "/replacements", "Atomic unit replacements must be unique"))
    unknown = sorted(set(replacements) - set(original_units))
    if unknown:
        errors.append(_issue("UNKNOWN_ATOMIC_UNIT", "/replacements", f"Unknown atomic units: {unknown}"))
    if set(original_units) != set(compact_units):
        errors.append(_issue("ATOMIC_UNIT_COVERAGE_CHANGED", "/macro_sections", "Visible atomic-copy unit set changed"))
    if _structure_fingerprint(original) != _structure_fingerprint(compact):
        errors.append(_issue("STRUCTURE_CHANGED", "/macro_sections", "Hierarchy, Primitive order/type, ownership, or non-copy payload changed"))

    categories = set(profile["deduplication_categories"])
    unit_records = []
    semantic_units = []
    grounding_units = []
    primitive_totals: defaultdict[str, list[int]] = defaultdict(lambda: [0, 0])
    blocked: list[str] = []
    for unit_id, before_unit in original_units.items():
        after_unit = compact_units.get(unit_id, before_unit)
        before = str(before_unit["text"])
        after = str(after_unit["text"])
        replacement = replacements.get(unit_id)
        status = replacement["compression_status"] if replacement else "unchanged"
        removed = list(replacement["removed_redundancy_categories"]) if replacement else ["none"]
        assertions = replacement.get("semantic_assertions") if replacement else None
        if not set(removed) <= categories:
            errors.append(_issue("UNKNOWN_REDUNDANCY_CATEGORY", unit_id, "Compression plan uses an undeclared redundancy category"))
        if replacement and status == "compressed" and after == before:
            errors.append(_issue("NO_OP_COMPRESSION", unit_id, "Compressed unit must change text"))
        if replacement and after != replacement["after_text"]:
            errors.append(_issue("PLAN_TEXT_MISMATCH", unit_id, "Compact text differs from the hash-locked compression plan"))
        if replacement and status == "compression_blocked_by_semantic_integrity":
            blocked.append(unit_id)
            if after != before:
                errors.append(_issue("BLOCKED_UNIT_CHANGED", unit_id, "Semantically blocked copy must remain unchanged"))
        if before_unit["grounding"] != after_unit["grounding"]:
            errors.append(_issue("GROUNDING_CHANGED", unit_id, "Atomic grounding changed during compression"))
        before_count = len(_words(before)); after_count = len(_words(after))
        primitive_totals[before_unit["primitive_id"]][0] += before_count
        primitive_totals[before_unit["primitive_id"]][1] += after_count
        budget = profile["budgets"].get(before_unit["role"])
        if budget and after_count > int(budget["hard_max_words"]):
            errors.append(_issue("COPY_BUDGET_EXCEEDED", unit_id, "Compact copy exceeds its hard word maximum", word_count=after_count, hard_max=budget["hard_max_words"]))
        checks, failed = _semantic_checks(before, after, assertions)
        if failed:
            errors.append(_issue("SEMANTIC_PRESERVATION_FAILED", unit_id, "One or more semantic-preservation checks failed", failed_checks=failed))
        qualifier_preserved = checks["qualifiers_preserved"]
        semantic_status = "preserved" if not failed else "failed"
        unit_records.append({
            "atomic_unit_id": unit_id,
            "primitive_id": before_unit["primitive_id"],
            "presentation_type": before_unit["presentation_type"],
            "copy_role": before_unit["role"],
            "before_text": before,
            "after_text": after,
            "before_word_count": before_count,
            "after_word_count": after_count,
            "reduction_ratio": round((before_count - after_count) / max(1, before_count), 6),
            "budget_status": (
                "within_recommended"
                if budget and int(budget["recommended_min_words"]) <= after_count <= int(budget["recommended_max_words"])
                else "below_recommended"
                if budget and after_count < int(budget["recommended_min_words"])
                else "above_recommended"
                if budget and after_count <= int(budget["hard_max_words"])
                else "hard_max_exceeded"
                if budget
                else "not_applicable"
            ),
            "removed_redundancy_categories": removed,
            "retained_source_ids": before_unit["grounding"].get("source_ids", []),
            "retained_claim_ids": before_unit["grounding"].get("claim_ids", []),
            "retained_evidence_ids": before_unit["grounding"].get("evidence_ids", []),
            "qualifier_preservation": qualifier_preserved,
            "semantic_status": semantic_status,
            "compression_status": status,
        })
        semantic_units.append({"atomic_unit_id": unit_id, "primitive_id": before_unit["primitive_id"], "checks": checks, "semantic_status": semantic_status})
        grounding_units.append({
            "atomic_unit_id": unit_id,
            "primitive_id": before_unit["primitive_id"],
            "source_ids": before_unit["grounding"].get("source_ids", []),
            "claim_ids": before_unit["grounding"].get("claim_ids", []),
            "evidence_ids": before_unit["grounding"].get("evidence_ids", []),
            "contribution_ids": before_unit["grounding"].get("contribution_ids", []),
            "semantic_field_lineage": before_unit["grounding"].get("semantic_field_lineage", []),
            "grounding_unchanged": before_unit["grounding"] == after_unit["grounding"],
        })

    example_counts: defaultdict[str, int] = defaultdict(int)
    for unit in compact_units.values():
        if unit["role"] == "example_box_body":
            example_counts[unit["primitive_id"]] += len(_words(unit["text"]))
    example_max = profile["budgets"]["example_box_body"]["primitive_total_hard_max_words"]
    for primitive_id, count in example_counts.items():
        if count > example_max:
            errors.append(_issue("EXAMPLE_BOX_TOTAL_BUDGET", primitive_id, "Example Box text exceeds its primitive total hard maximum", word_count=count, hard_max=example_max))

    content_report = validate_content_artifact(
        compact, semantic=semantic, narrative=narrative,
        semantic_sha256=semantic_sha256, narrative_sha256=narrative_sha256,
    )
    errors.extend(content_report["errors"])
    before_body = sum(len(_words(unit["text"])) for unit in original_units.values() if unit["role"] not in LABEL_ROLES)
    after_body = sum(len(_words(unit["text"])) for unit in compact_units.values() if unit["role"] not in LABEL_ROLES)
    before_all = sum(len(_words(unit["text"])) for unit in original_units.values())
    after_all = sum(len(_words(unit["text"])) for unit in compact_units.values())
    ratio = round((before_body - after_body) / max(1, before_body), 6)
    primitive_summary = [
        {"primitive_id": primitive_id, "before_word_count": counts[0], "after_word_count": counts[1], "reduction_ratio": round((counts[0] - counts[1]) / max(1, counts[0]), 6)}
        for primitive_id, counts in sorted(primitive_totals.items())
    ]
    source = {
        "source_content_sha256": plan["source_content_sha256"],
        "compact_content_sha256": None,
        "compression_plan_sha256": _sha(plan),
        "compression_profile_sha256": _sha(profile),
    }
    valid = not errors
    compression = {
        "artifact_type": "paper2poster.poster_copy_compression_report", "schema_version": REPORT_VERSION,
        "profile_id": profile["profile_id"], "document_id": compact["document_id"], "source": source,
        "summary": {
            "visible_words_before": before_all, "visible_words_after": after_all,
            "body_words_before": before_body, "body_words_after": after_body,
            "body_reduction_ratio": ratio,
            "target_min_ratio": profile["global_rules"]["target_total_reduction_min_ratio"],
            "target_max_ratio": profile["global_rules"]["target_total_reduction_max_ratio"],
            "target_range_met": profile["global_rules"]["target_total_reduction_min_ratio"] <= ratio <= profile["global_rules"]["target_total_reduction_max_ratio"],
            "changed_unit_count": sum(record["compression_status"] == "compressed" for record in unit_records),
            "unchanged_unit_count": sum(record["compression_status"] == "unchanged" for record in unit_records),
            "blocked_unit_count": len(blocked),
        },
        "units": unit_records, "primitive_summary": primitive_summary,
        "compression_blocked_units": blocked, "errors": errors, "valid": valid,
    }
    grounding_errors = [item for item in errors if item["code"] in {"GROUNDING_CHANGED", "UNKNOWN_GROUNDING_ID", "INVALID_SEMANTIC_LINEAGE", "ATOMIC_GROUNDING_MISSING"}]
    grounding = {
        "artifact_type": "paper2poster.poster_copy_grounding_report", "schema_version": REPORT_VERSION,
        "profile_id": profile["profile_id"], "document_id": compact["document_id"], "source": source,
        "atomic_units": len(grounding_units),
        "checks": {"atomic_unit_set_preserved": set(original_units) == set(compact_units), "grounding_identity_preserved": not any(item["code"] == "GROUNDING_CHANGED" for item in errors), "content_grounding_validator_passed": content_report["valid"]},
        "units": grounding_units, "errors": grounding_errors, "valid": not grounding_errors and content_report["valid"],
    }
    semantic = {
        "artifact_type": "paper2poster.poster_copy_semantic_preservation_report", "schema_version": REPORT_VERSION,
        "profile_id": profile["profile_id"], "document_id": compact["document_id"], "source": source,
        "checks": {
            "structure_fingerprint_preserved": _structure_fingerprint(original) == _structure_fingerprint(compact),
            "numeric_identity_preserved": not any(item["code"] == "SEMANTIC_PRESERVATION_FAILED" and "numbers_preserved" in item.get("context", {}).get("failed_checks", []) for item in errors),
            "qualifiers_preserved": not any(item["code"] == "SEMANTIC_PRESERVATION_FAILED" and "qualifiers_preserved" in item.get("context", {}).get("failed_checks", []) for item in errors),
            "negation_preserved": not any(item["code"] == "SEMANTIC_PRESERVATION_FAILED" and "negation_preserved" in item.get("context", {}).get("failed_checks", []) for item in errors),
            "comparison_direction_preserved": not any(item["code"] == "SEMANTIC_PRESERVATION_FAILED" and "comparison_direction_preserved" in item.get("context", {}).get("failed_checks", []) for item in errors),
            "content_validator_passed": content_report["valid"],
        },
        "units": semantic_units,
        "errors": [item for item in errors if item["code"] not in {"COPY_BUDGET_EXCEEDED"}],
        "valid": valid,
    }
    before_dup = _duplicates(original_units.values()); after_dup = _duplicates(compact_units.values())
    before_owners = _primary_owners(original); after_owners = _primary_owners(compact)
    dedup = {
        "artifact_type": "paper2poster.poster_copy_deduplication_report", "schema_version": REPORT_VERSION,
        "profile_id": profile["profile_id"], "document_id": compact["document_id"], "source": source,
        "before": before_dup, "after": after_dup,
        "intent_ownership": {"before": before_owners, "after": after_owners, "preserved": before_owners == after_owners},
        "cross_primitive_audit": [
            {"atomic_unit_id": record["atomic_unit_id"], "categories": record["removed_redundancy_categories"]}
            for record in unit_records if record["removed_redundancy_categories"] != ["none"]
        ],
        "valid": before_owners == after_owners and after_dup["exact_duplicate_count"] == 0,
    }
    if not dedup["valid"]:
        errors.append(_issue("DEDUPLICATION_FAILED", "/macro_sections", "Intent ownership or exact-duplicate contract failed"))
        compression["valid"] = semantic["valid"] = False
    compression["errors"] = errors
    return {"compression": compression, "grounding": grounding, "semantic": semantic, "deduplication": dedup, "errors": errors, "content_validation": content_report}


def _copy_bytes(source: Path, target: Path) -> None:
    temporary = target.with_name(f".{target.name}.tmp")
    temporary.write_bytes(source.read_bytes())
    temporary.replace(target)


def build_compact(
    *, source_dir: str | Path, compression_plan: str | Path, output_dir: str | Path,
    profile_path: str | Path = DEFAULT_PROFILE, skill_version: str = "1.0.0",
) -> dict[str, Any]:
    source_root = Path(source_dir).expanduser().resolve()
    target = Path(output_dir).expanduser().resolve()
    plan_path = Path(compression_plan).expanduser().resolve()
    profile_file = Path(profile_path).expanduser().resolve()
    if target.exists() and any(target.iterdir()):
        raise Module3Error(f"Refusing to overwrite compact output directory: {target}")
    profile = load_json_object(profile_file); require_schema(profile, COPY_PROFILE_SCHEMA, label="A0 concise copy profile")
    plan = load_json_object(plan_path); require_schema(plan, COPY_PLAN_SCHEMA, label="Poster Copy compression plan")
    paths = {name: source_root / name for name in ("poster_narrative.flow.json", "poster_content.flow.json", "poster_spec.flow.json", "poster_assets.flow.json", "visual_assignment_report.json")}
    if not all(path.is_file() for path in paths.values()):
        raise Module3Error("Source Module 3 directory is incomplete")
    narrative = load_json_object(paths["poster_narrative.flow.json"])
    original = load_json_object(paths["poster_content.flow.json"])
    original_spec = load_json_object(paths["poster_spec.flow.json"])
    original_assets = load_json_object(paths["poster_assets.flow.json"])
    visual_report = load_json_object(paths["visual_assignment_report.json"])
    if plan["source_content_sha256"] != file_sha256(paths["poster_content.flow.json"]):
        raise Module3Error("Compression plan does not hash-lock the source Content")
    selected_template_id = original_spec.get("selected_template_id")
    if not isinstance(selected_template_id, str) or not selected_template_id:
        raise Module3Error("Source Template Selection is missing")
    if visual_report.get("valid") is not True:
        raise Module3Error("Source Visual Assignment report is not valid")
    if original_spec.get("visual_assignments") != visual_report.get("assignments"):
        raise Module3Error("Source Spec and Visual Assignment report differ")
    if [item["source_id"] for item in original_assets["assets"]] != visual_report.get("selected_source_ids"):
        raise Module3Error("Source Assets and Visual Assignment selection differ")
    semantic_path = (source_root / original["source"]["semantic_representation_path"]).resolve()
    # The frozen semantic registry may intentionally omit non-selected legacy
    # crops.  Validate its source graph here; _build_assets independently
    # hash-checks every selected visual that crosses this boundary.
    semantic, _ = load_validated_semantic(semantic_path, check_source=True, check_assets=False)
    if file_sha256(paths["poster_narrative.flow.json"]) != original["source"]["poster_narrative_sha256"]:
        raise Module3Error("Source Content→Narrative hash chain is invalid")

    replacements = {item["atomic_unit_id"]: item for item in plan["replacements"]}
    if len(replacements) != len(plan["replacements"]):
        raise Module3Error("Compression plan contains duplicate atomic_unit_id values")
    compact_payload = deepcopy(original)
    for unit in visible_copy_units(original):
        replacement = replacements.get(unit["atomic_unit_id"])
        if replacement and replacement["compression_status"] == "compressed":
            _set_path(compact_payload, unit, replacement["after_text"])

    target.mkdir(parents=True, exist_ok=True)
    narrative_path = target / "poster_narrative.flow.json"
    _copy_bytes(paths["poster_narrative.flow.json"], narrative_path)
    generated_at = utc_now()
    compact_payload["source"] = {
        "semantic_representation_path": _relative(semantic_path, target),
        "semantic_representation_sha256": file_sha256(semantic_path),
        "semantic_schema_version": semantic["schema_version"],
        "poster_narrative_path": narrative_path.name,
        "poster_narrative_sha256": file_sha256(narrative_path),
        "poster_narrative_schema_version": narrative["schema_version"],
        "document_id": original["document_id"],
    }
    compact_payload["provenance"] = {"method": "agent_reasoning", "module": "poster_content_flow_hierarchical", "skill": "paper2poster", "skill_version": skill_version, "generated_at": generated_at}
    compact_payload["quality"] = deepcopy(original["quality"])
    compact_payload["quality"]["copy_compression"] = {"profile_id": profile["profile_id"], "profile_sha256": file_sha256(profile_file), "source_content_sha256": file_sha256(paths["poster_content.flow.json"]), "plan_sha256": file_sha256(plan_path)}
    compact_path = target / "poster_content.compact.flow.json"
    write_json_atomic(compact_path, compact_payload)

    validation = validate_compression(
        original=original, compact=compact_payload, plan=plan, profile=profile,
        semantic=semantic, narrative=narrative, semantic_sha256=file_sha256(semantic_path),
        narrative_sha256=file_sha256(narrative_path),
    )
    if not validation["compression"]["valid"] or not validation["grounding"]["valid"] or not validation["semantic"]["valid"] or not validation["deduplication"]["valid"]:
        for name, value in (
            ("poster_copy_compression_report.json", validation["compression"]),
            ("poster_copy_grounding_report.json", validation["grounding"]),
            ("poster_copy_deduplication_report.json", validation["deduplication"]),
            ("poster_copy_semantic_preservation_report.json", validation["semantic"]),
        ):
            write_json_atomic(target / name, value)
        raise Module3Error("Poster Copy Compression semantic gate failed")

    spec_path = target / "poster_spec.compact.flow.json"
    spec = _build_spec(compact_payload, narrative, content_path=compact_path, narrative_path=narrative_path, selected_template_id=original_spec["selected_template_id"], generated_at=generated_at, skill_version=skill_version)
    write_json_atomic(spec_path, spec)
    assets_path = target / "poster_assets.compact.flow.json"
    assets = _build_assets(spec, compact_payload, narrative, semantic, semantic_path=semantic_path, spec_path=spec_path, content_path=compact_path, output_dir=target, generated_at=generated_at, skill_version=skill_version)
    write_json_atomic(assets_path, assets)

    report_source = {
        "source_content_sha256": file_sha256(paths["poster_content.flow.json"]),
        "compact_content_sha256": file_sha256(compact_path),
        "compact_spec_sha256": file_sha256(spec_path),
        "compact_assets_sha256": file_sha256(assets_path),
        "compression_plan_sha256": file_sha256(plan_path),
        "compression_profile_sha256": file_sha256(profile_file),
    }
    for key in ("compression", "grounding", "semantic", "deduplication"):
        validation[key]["source"] = report_source
    require_schema(validation["compression"], COPY_REPORT_SCHEMA, label="Poster Copy compression report")
    require_schema(validation["grounding"], COPY_GROUNDING_REPORT_SCHEMA, label="Poster Copy grounding report")
    require_schema(validation["deduplication"], COPY_DEDUPLICATION_REPORT_SCHEMA, label="Poster Copy deduplication report")
    require_schema(validation["semantic"], COPY_SEMANTIC_REPORT_SCHEMA, label="Poster Copy semantic preservation report")
    for name, value in (
        ("poster_copy_compression_report.json", validation["compression"]),
        ("poster_copy_grounding_report.json", validation["grounding"]),
        ("poster_copy_deduplication_report.json", validation["deduplication"]),
        ("poster_copy_semantic_preservation_report.json", validation["semantic"]),
    ):
        write_json_atomic(target / name, value)

    standard_reports = _build_reports(compact_payload, narrative, validation["content_validation"], content_path=compact_path, narrative_path=narrative_path)
    for name, value in standard_reports.items():
        write_json_atomic(target / name, value)
    _copy_bytes(compact_path, target / "poster_content.flow.json")
    _copy_bytes(spec_path, target / "poster_spec.flow.json")
    _copy_bytes(assets_path, target / "poster_assets.flow.json")
    return {"output_dir": target, "content": compact_payload, "spec": spec, "assets": assets, "reports": validation, "standard_reports": standard_reports}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--compression-plan", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--profile", type=Path, default=DEFAULT_PROFILE)
    parser.add_argument("--skill-version", default="1.0.0")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        result = build_compact(source_dir=args.source_dir, compression_plan=args.compression_plan, output_dir=args.output_dir, profile_path=args.profile, skill_version=args.skill_version)
        print(result["output_dir"])
        return 0
    except (KeyError, Module3Error, OSError, TypeError, ValueError) as exc:
        print(f"paper2poster Poster Copy Compression: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = ["build_compact", "validate_compression", "visible_copy_units"]
