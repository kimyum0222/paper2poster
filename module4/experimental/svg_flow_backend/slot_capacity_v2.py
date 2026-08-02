"""Deterministic Slot Capacity Policy v2 for the blue hierarchical family.

This module is deliberately content-agnostic.  It consumes manifest-declared
capacity roles and support routes, measures every finite destination candidate,
and moves only complete Subsections.  It never authors copy or final geometry.
"""

from __future__ import annotations

from copy import deepcopy
from itertools import product
from pathlib import Path
from typing import Any, Mapping

from .hierarchical_common import (
    EPSILON,
    PROFILE,
    canonical_sha256,
    file_sha256,
    issue,
    schema_errors,
    source_record,
)
from .hierarchical_flow_layout import (
    CONTAINER_TYPES,
    _add_text_geometry,
    _bbox,
    _contains,
    _intersects,
    _object,
    _place_section,
)
from .hierarchical_typography import measure_hierarchical_typography, validate_typography_measurement
from .models import ParsedTemplate


POLICY_ID = "blue_v2_slot_capacity_v2"
CANDIDATE_VERSION = "2.0.0"
PLAN_VERSION = "2.0.0"
FRAGMENT_ASSIGNMENT_VERSION = "3.0.0"
FITTED_FRAGMENT_VERSION = "4.0.0"
MEASUREMENT_VERSION = "3.0.0"
LAYOUT_VERSION = "4.0.0"
VALIDATION_REPORT_VERSION = "2.0.0"
SUPPORT_PLACEMENT_ROLES = frozenset({"supporting", "evidence", "closing"})


def _subsections(content: Mapping[str, Any]) -> list[tuple[Mapping[str, Any], Mapping[str, Any]]]:
    return [(section, subsection) for section in content["macro_sections"] for subsection in section["subsections"]]


def _primitive_ids(subsection: Mapping[str, Any]) -> list[str]:
    return [item["primitive_id"] for item in subsection["primitives"]]


def _visual_ids(subsection: Mapping[str, Any]) -> list[str]:
    return [
        item["payload"]["source_id"]
        for item in subsection["primitives"]
        if item["primitive_type"] == "figure"
    ]


def _subsection_hashes(subsection: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "subsection_sha256": canonical_sha256(subsection),
        "primitive_hashes": {
            item["primitive_id"]: canonical_sha256(item) for item in subsection["primitives"]
        },
        "grounding_sha256": canonical_sha256(
            [
                {
                    "primitive_id": item["primitive_id"],
                    "grounding": item.get("grounding"),
                    "payload": item.get("payload"),
                }
                for item in subsection["primitives"]
            ]
        ),
        "visual_source_ids_sha256": canonical_sha256(_visual_ids(subsection)),
    }


def _home_slot_map(home_assignment: Mapping[str, Any]) -> dict[str, str]:
    return {
        item["macro_section_id"]: item["target_slot_id"]
        for item in home_assignment["assignments"]
    }


def _routes(template: ParsedTemplate) -> list[Mapping[str, Any]]:
    config = (template.hierarchical_capabilities or {}).get("slot_capacity_v2", {})
    return sorted(config.get("support_routes", []), key=lambda item: str(item.get("route_id", "")))


def support_route_contract_issues(routes: list[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Return explicit breaking-contract errors without inventing a default role."""

    errors: list[dict[str, Any]] = []
    for index, route in enumerate(routes):
        path = f"$.hierarchical_capabilities.slot_capacity_v2.support_routes[{index}]"
        if "destination_placement_role" not in route:
            errors.append(issue("ROUTE_DESTINATION_ROLE_MISSING", f"{path}.destination_placement_role", "Support Route must declare destination_placement_role; no default is permitted"))
            continue
        role = route.get("destination_placement_role")
        if role not in SUPPORT_PLACEMENT_ROLES:
            errors.append(issue("ROUTE_DESTINATION_ROLE_INVALID", f"{path}.destination_placement_role", f"Unsupported destination placement role {role!r}"))
    return errors


def _route_contract_record(template: ParsedTemplate) -> dict[str, Any]:
    routes = _routes(template)
    route_hashes = {
        str(route["route_id"]): canonical_sha256(route)
        for route in routes
        if route.get("route_id") is not None
    }
    return {
        "sha256": canonical_sha256(routes),
        "route_hashes": route_hashes,
        "derivation_source": "manifest_route.destination_placement_role",
    }


def _candidate_destinations(
    *,
    template: ParsedTemplate,
    content: Mapping[str, Any],
    home_assignment: Mapping[str, Any],
) -> dict[str, list[dict[str, Any]]]:
    home_by_macro = _home_slot_map(home_assignment)
    result: dict[str, list[dict[str, Any]]] = {}
    for section, subsection in _subsections(content):
        home_slot = home_by_macro[section["section_id"]]
        values = [{
            "slot_id": home_slot,
            "route_id": None,
            "move_cost": 0,
            "cross_flow": False,
            "route_contract_sha256": None,
            "destination_placement_role": None,
            "target_slot_capacity_role": _height_model(template, home_slot)["capacity_role"],
            "placement_role_derivation_source": "home_assignment_capacity_policy",
        }]
        primitive_types = {item["primitive_type"] for item in subsection["primitives"]}
        visual_ids = _visual_ids(subsection)
        for route in _routes(template):
            if home_slot not in route["from_slot_ids"]:
                continue
            if subsection["semantic_role"] not in route["eligible_subsection_roles"]:
                continue
            if not primitive_types.issubset(set(route["allowed_primitives"])):
                continue
            if visual_ids and route["visual_mobility"] == "forbidden":
                continue
            for slot_id in sorted(route["to_slot_ids"]):
                values.append(
                    {
                        "slot_id": slot_id,
                        "route_id": route["route_id"],
                        "move_cost": int(route["move_cost"]),
                        "cross_flow": bool(route["cross_flow_allowed"]),
                        "route_contract_sha256": canonical_sha256(route),
                        "destination_placement_role": route["destination_placement_role"],
                        "target_slot_capacity_role": _height_model(template, slot_id)["capacity_role"],
                        "placement_role_derivation_source": "manifest_route.destination_placement_role",
                    }
                )
        result[subsection["subsection_id"]] = values
    return result


def build_candidate_typography_measurement(
    *,
    template: ParsedTemplate,
    content: Mapping[str, Any],
    content_path: Path,
    spec: Mapping[str, Any],
    assets: Mapping[str, Any],
    assets_path: Path,
    home_assignment: Mapping[str, Any],
    home_assignment_path: Path,
    tokens: Mapping[str, Any],
    tokens_path: Path,
    output_dir: Path,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Measure each Subsection at every manifest-eligible destination width."""

    destinations = _candidate_destinations(
        template=template, content=content, home_assignment=home_assignment
    )
    candidates: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []
    geometry = template.hierarchical_geometry or {}
    primitive_gap = float(geometry["primitive_gap"])
    first_gap = float(geometry["subsection_header_policy"]["header_to_first_primitive_gap"])
    for section, subsection in _subsections(content):
        for destination in destinations[subsection["subsection_id"]]:
            slot_id = destination["slot_id"]
            synthetic_section = deepcopy(section)
            synthetic_section["subsections"] = [deepcopy(subsection)]
            synthetic = {
                "document_id": content["document_id"],
                "poster_identity": deepcopy(content["poster_identity"]),
                "visual_assignments": deepcopy(spec["visual_assignments"]),
                "slot_projections": [
                    {
                        "macro_section_id": section["section_id"],
                        "target_slot_id": slot_id,
                        "macro_section": synthetic_section,
                    }
                ],
            }
            measured, report = measure_hierarchical_typography(
                template=template,
                fitted=synthetic,
                fitted_path=content_path,
                tokens=tokens,
                tokens_path=tokens_path,
                assets=assets,
                assets_path=assets_path,
                output_dir=output_dir,
            )
            sub_record = measured["subsections"][0]
            primitive_records = measured["primitives"]
            unit_ids = {
                sub_record["measurement_id"],
                *[mid for item in primitive_records for mid in item["text_measurement_ids"]],
            }
            text_units = [item for item in measured["text_units"] if item["measurement_id"] in unit_ids]
            standard = float(sub_record["intrinsic_header_height"])
            compact = float(sub_record["compact_intrinsic_header_height"])
            if primitive_records:
                standard += first_gap + sum(float(item["standard_intrinsic_height"]) for item in primitive_records)
                compact += first_gap + sum(float(item["compact_intrinsic_height"]) for item in primitive_records)
                standard += primitive_gap * max(0, len(primitive_records) - 1)
                compact += primitive_gap * max(0, len(primitive_records) - 1)
            payload = {
                "macro_section": deepcopy(measured["macro_sections"][0]),
                "subsection": deepcopy(sub_record),
                "primitives": deepcopy(primitive_records),
                "text_units": deepcopy(text_units),
            }
            measurement_hash = canonical_sha256(payload)
            slot = template.slot_by_id[slot_id]
            available_width = min(
                slot.initial_box.width - 2 * slot.padding,
                float(geometry["maximum_text_measure_width"]),
            )
            candidate_issues = list(measured.get("issues", [])) + list(report.get("errors", []))
            candidates.append(
                {
                    "candidate_id": f"candidate-{subsection['subsection_id']}-{slot_id}",
                    "subsection_id": subsection["subsection_id"],
                    "parent_macro_section_id": section["section_id"],
                    "home_slot_id": _home_slot_map(home_assignment)[section["section_id"]],
                    "destination_slot_id": slot_id,
                    "route_id": destination["route_id"],
                    "route_contract_sha256": destination["route_contract_sha256"],
                    "destination_placement_role": destination["destination_placement_role"],
                    "target_slot_capacity_role": destination["target_slot_capacity_role"],
                    "placement_role_derivation_source": destination["placement_role_derivation_source"],
                    "move_cost": destination["move_cost"],
                    "cross_flow": destination["cross_flow"],
                    "available_width": round(available_width, 4),
                    "standard_intrinsic_height": round(standard, 4),
                    "compact_intrinsic_height": round(compact, 4),
                    "wrapped_line_count": sum(int(item["line_count"]) for item in text_units),
                    "font_token_sha256": canonical_sha256(tokens["text_roles"]),
                    "inset_contract_sha256": canonical_sha256(geometry.get("primitive_insets", {})),
                    "measurement_hash": measurement_hash,
                    "measurement_payload": payload,
                    "status": "measured" if not candidate_issues else "infeasible",
                    "issues": candidate_issues,
                }
            )
            issues.extend(candidate_issues)
    candidates.sort(key=lambda item: (item["subsection_id"], item["destination_slot_id"]))
    artifact = {
        "artifact_type": "paper2poster.experimental.svg_flow.candidate_typography_measurement",
        "schema_version": CANDIDATE_VERSION,
        "profile": PROFILE,
        "document_id": content["document_id"],
        "source": {
            "poster_content": source_record(content_path, content, base=output_dir),
            "home_slot_assignment": source_record(home_assignment_path, home_assignment, base=output_dir),
            "resolved_design_tokens": source_record(tokens_path, tokens, base=output_dir),
            "poster_assets": source_record(assets_path, assets, base=output_dir),
            "template_manifest": {"path": str(template.manifest_path), "sha256": template.manifest_sha256},
        },
        "policy_id": POLICY_ID,
        "support_route_contract": _route_contract_record(template),
        "candidates": candidates,
        "status": "measured" if not issues else "infeasible",
        "issues": issues,
        "quality": {
            "status": "complete" if not issues else "failed",
            "candidate_count": len(candidates),
            "destination_width_remeasured": True,
            "late_measurement_allowed": False,
            "font_or_inset_changed": False,
        },
    }
    schema = schema_errors(artifact, "candidate-typography-measurement.schema.json")
    report = {
        "artifact_type": "paper2poster.experimental.svg_flow.candidate_typography_measurement_validation_report",
        "schema_version": "1.0.0",
        "document_id": content["document_id"],
        "valid": not schema and not issues,
        "feasible": not schema and not issues,
        "checks": {
            "schema": not schema,
            "finite_candidate_matrix": bool(candidates),
            "destination_width_measured": all(item["available_width"] > 0 for item in candidates),
            "measurement_hashes_present": all(item["measurement_hash"] for item in candidates),
        },
        "errors": schema + issues,
        "warnings": [],
    }
    return artifact, report


def _candidate_lookup(matrix: Mapping[str, Any]) -> dict[tuple[str, str], Mapping[str, Any]]:
    return {
        (item["subsection_id"], item["destination_slot_id"]): item
        for item in matrix["candidates"]
        if item["status"] == "measured"
    }


def _height_model(template: ParsedTemplate, slot_id: str) -> Mapping[str, Any]:
    value = template.slot_by_id[slot_id].height_policy_v2
    if value is None:
        raise ValueError(f"Slot {slot_id} has no height_v2 declaration")
    return value


def _evaluate_choice(
    *,
    template: ParsedTemplate,
    content: Mapping[str, Any],
    home_assignment: Mapping[str, Any],
    candidate_lookup: Mapping[tuple[str, str], Mapping[str, Any]],
    choice: Mapping[str, Mapping[str, Any]],
    policy: Mapping[str, Any],
) -> dict[str, Any]:
    home_by_macro = _home_slot_map(home_assignment)
    section_by_id = {item["section_id"]: item for item in content["macro_sections"]}
    macro_order = {item["section_id"]: index for index, item in enumerate(content["macro_sections"], start=1)}
    sub_order = {sub["subsection_id"]: index for index, (_, sub) in enumerate(_subsections(content), start=1)}
    route_by_id = {item["route_id"]: item for item in _routes(template)}
    fragments_by_key: dict[tuple[str, str, str | None], list[str]] = {}
    for section, subsection in _subsections(content):
        selected = choice[subsection["subsection_id"]]
        key = (section["section_id"], selected["slot_id"], selected["route_id"])
        fragments_by_key.setdefault(key, []).append(subsection["subsection_id"])

    rejected: list[dict[str, Any]] = []
    # Home fragments must remain and destination Slots can host only one Fragment.
    home_keys = {(section["section_id"], home_by_macro[section["section_id"]], None) for section in content["macro_sections"]}
    if not home_keys.issubset(fragments_by_key):
        rejected.append({"code": "HOME_FRAGMENT_EMPTY", "message": "A logical Macro lost its Home Fragment"})
    destination_owners: dict[str, set[tuple[str, str | None]]] = {}
    route_fragment_counts: dict[str, int] = {}
    for (macro_id, slot_id, route_id), subsection_ids in fragments_by_key.items():
        destination_owners.setdefault(slot_id, set()).add((macro_id, route_id))
        if route_id:
            route_fragment_counts[route_id] = route_fragment_counts.get(route_id, 0) + 1
            route = route_by_id[route_id]
            if route_fragment_counts[route_id] > int(route["maximum_fragments"]):
                rejected.append({"code": "ROUTE_FRAGMENT_LIMIT", "route_id": route_id})
            for sub_id in subsection_ids:
                subsection = next(sub for _, sub in _subsections(content) if sub["subsection_id"] == sub_id)
                if _visual_ids(subsection) and route["visual_mobility"] == "forbidden":
                    rejected.append({"code": "HERO_READABILITY_LIMIT", "subsection_id": sub_id})
    for slot_id, owners in destination_owners.items():
        if len(owners) > 1:
            rejected.append({"code": "MULTIPLE_FRAGMENTS_PER_SLOT", "slot_id": slot_id})

    macro_candidate: dict[str, Mapping[str, Any]] = {}
    # Macro Header height is destination-invariant for all current family widths;
    # take it from the first home candidate payload and retain its exact measure.
    for section in content["macro_sections"]:
        first_sub = section["subsections"][0]["subsection_id"]
        home = home_by_macro[section["section_id"]]
        candidate = candidate_lookup.get((first_sub, home))
        if candidate is None:
            rejected.append({"code": "DESTINATION_MEASUREMENT_MISSING", "subsection_id": first_sub, "slot_id": home})
        else:
            macro_candidate[section["section_id"]] = candidate

    slot_records: list[dict[str, Any]] = []
    slot_by_id: dict[str, dict[str, Any]] = {}
    geometry = template.hierarchical_geometry or {}
    for (macro_id, slot_id, route_id), subsection_ids in sorted(fragments_by_key.items(), key=lambda item: (item[0][1], item[0][0], item[0][2] or "")):
        candidates = [candidate_lookup.get((sub_id, slot_id)) for sub_id in subsection_ids]
        if any(item is None for item in candidates):
            rejected.append({"code": "DESTINATION_MEASUREMENT_MISSING", "slot_id": slot_id, "subsection_ids": subsection_ids})
            continue
        assert all(item is not None for item in candidates)
        is_home = route_id is None
        if is_home:
            macro_payload = macro_candidate.get(macro_id, {}).get("measurement_payload", {})
            standard_macro_header_height = float(macro_payload["macro_section"]["intrinsic_header_height"])
            compact_macro_header_height = float(macro_payload["macro_section"]["compact_intrinsic_header_height"])
        else:
            standard_macro_header_height = compact_macro_header_height = 0.0
        standard_content_height = standard_macro_header_height + sum(float(item["standard_intrinsic_height"]) for item in candidates if item is not None)
        compact_content_height = compact_macro_header_height + sum(float(item["compact_intrinsic_height"]) for item in candidates if item is not None)
        standard_content_height += float(geometry["subsection_gap"]) * max(0, len(subsection_ids) - 1)
        compact_content_height += float(geometry["minimum_subsection_gap"]) * max(0, len(subsection_ids) - 1)
        slot = template.slot_by_id[slot_id]
        model = _height_model(template, slot_id)
        standard_intrinsic = round(standard_content_height + 2 * slot.padding, 4)
        compact_intrinsic = round(compact_content_height + 2 * slot.padding, 4)
        record = {
            "slot_id": slot_id,
            "parent_macro_section_id": macro_id,
            "route_id": route_id,
            "subsection_ids": subsection_ids,
            "variant": None,
            "min_height": float(model["min_height"]),
            "preferred_height": float(model["preferred_height"]),
            "soft_max_height": float(model["soft_max_height"]),
            "declared_hard_max_height": model["declared_hard_max_height"],
            "hard_max_mode": model["hard_max_mode"],
            "standard_intrinsic_height": standard_intrinsic,
            "compact_intrinsic_height": compact_intrinsic,
            "intrinsic_height": None,
            "allocated_height": None,
            "grow_priority": int(model["grow_priority"]),
            "grow_weight": float(model["grow_weight"]),
            "shrink_priority": int(model["shrink_priority"]),
            "can_absorb_flow_space": bool(model["can_absorb_flow_space"]),
            "can_yield_flow_space": bool(model["can_yield_flow_space"]),
            "capacity_role": model["capacity_role"],
        }
        slot_records.append(record)
        slot_by_id[slot_id] = record

    flow_records: list[dict[str, Any]] = []
    min_remaining = float("inf")
    soft_excess = 0.0
    for group in template.flow_groups:
        active = [slot_id for slot_id in group.slot_ids if slot_id in slot_by_id]
        reserve_policy = policy["safety_reserve"]
        reserve = max(float(reserve_policy["absolute_minimum"]), group.box.height * float(reserve_policy["flow_group_fraction"]))
        usable = group.box.height - reserve
        standard_used = sum(max(slot_by_id[slot_id]["min_height"], slot_by_id[slot_id]["standard_intrinsic_height"]) for slot_id in active) + float(group.gap) * max(0, len(active) - 1)
        use_standard = standard_used <= usable + EPSILON
        gap = float(group.gap if use_standard else group.min_gap)
        variant = "standard" if use_standard else "compact"
        intrinsic_key = f"{variant}_intrinsic_height"
        for slot_id in active:
            record = slot_by_id[slot_id]
            record["variant"] = variant
            record["intrinsic_height"] = record[intrinsic_key]
            record["allocated_height"] = round(max(record["min_height"], record["intrinsic_height"]), 4)
        gap_total = gap * max(0, len(active) - 1)
        used = sum(slot_by_id[slot_id]["allocated_height"] for slot_id in active) + gap_total
        remaining = usable - used
        min_remaining = min(min_remaining, remaining)
        for slot_id in active:
            record = slot_by_id[slot_id]
            other = used - record["allocated_height"]
            derived = usable - other
            declared = record["declared_hard_max_height"]
            effective = min(float(declared) if declared is not None else float("inf"), derived)
            record["effective_hard_max_height"] = round(effective, 4)
            record["soft_overflow"] = round(max(0.0, record["allocated_height"] - record["soft_max_height"]), 4)
            soft_excess += record["soft_overflow"]
            if record["allocated_height"] > record["soft_max_height"] + EPSILON and not record["can_absorb_flow_space"]:
                rejected.append({"code": "HARD_CAPACITY_EXCEEDED", "slot_id": slot_id, "reason": "soft max cannot be absorbed"})
            if record["allocated_height"] > effective + EPSILON:
                rejected.append({"code": "HARD_CAPACITY_EXCEEDED", "slot_id": slot_id, "allocated": record["allocated_height"], "effective_hard_max": effective})
        if remaining < -EPSILON:
            rejected.append({"code": "FLOW_GROUP_CAPACITY_EXCEEDED", "flow_group_id": group.id, "residual_overflow": round(-remaining, 4)})
        flow_records.append(
            {
                "flow_group_id": group.id,
                "available_height": group.box.height,
                "safety_reserve": round(reserve, 4),
                "usable_height": round(usable, 4),
                "active_slot_ids": active,
                "resolved_gap": gap,
                "used_height": round(used, 4),
                "remaining_height": round(remaining, 4),
            }
        )

    moved = [
        (sub_id, value)
        for sub_id, value in choice.items()
        if value["route_id"] is not None
    ]
    objective = (
        len(moved),
        sum(int(value["move_cost"]) for _, value in moved),
        round(soft_excess, 4),
        round(-min_remaining, 4),
        sum(bool(value["cross_flow"]) for _, value in moved),
        sum(sub_order[sub_id] for sub_id, _ in moved),
        tuple(sorted(str(value["route_id"]) for _, value in moved)),
        tuple(sorted(sub_order[sub_id] for sub_id, _ in moved)),
        tuple(sorted(value["slot_id"] for _, value in moved)),
    )
    summary = {
        "candidate_id": canonical_sha256({key: value["slot_id"] for key, value in sorted(choice.items())})[:16],
        "choice": {key: value["slot_id"] for key, value in sorted(choice.items())},
        "moves": [{"subsection_id": key, **deepcopy(value)} for key, value in moved],
        "objective": list(objective[:-3]) + [list(objective[-3]), list(objective[-2]), list(objective[-1])],
        "slot_records": slot_records,
        "flow_groups": flow_records,
        "rejection_reasons": rejected,
        "legal": not rejected,
    }
    summary["allocation_hash"] = canonical_sha256({
        "choice": summary["choice"],
        "slots": slot_records,
        "flow_groups": flow_records,
        "support_route_contract_sha256": _route_contract_record(template)["sha256"],
    })
    summary["_objective_sort"] = objective
    return summary


def allocate_slot_capacity(
    *,
    template: ParsedTemplate,
    content: Mapping[str, Any],
    home_assignment: Mapping[str, Any],
    home_assignment_path: Path,
    candidates: Mapping[str, Any],
    candidates_path: Path,
    policy: Mapping[str, Any],
    policy_path: Path,
    output_dir: Path,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Exhaustively choose a stable legal whole-Subsection allocation."""

    lookup = _candidate_lookup(candidates)
    destinations = _candidate_destinations(template=template, content=content, home_assignment=home_assignment)
    sub_ids = [sub["subsection_id"] for _, sub in _subsections(content)]
    evaluations: list[dict[str, Any]] = []
    for values in product(*(destinations[sub_id] for sub_id in sub_ids)):
        choice = dict(zip(sub_ids, values))
        evaluations.append(
            _evaluate_choice(
                template=template,
                content=content,
                home_assignment=home_assignment,
                candidate_lookup=lookup,
                choice=choice,
                policy=policy,
            )
        )
    legal = [item for item in evaluations if item["legal"]]
    legal.sort(key=lambda item: item["_objective_sort"])
    selected = legal[0] if legal else None
    rejected = [item for item in evaluations if not item["legal"]]
    rejected.sort(key=lambda item: item["_objective_sort"])
    warnings: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    if selected:
        for slot in selected["slot_records"]:
            if slot["soft_overflow"] > EPSILON:
                warnings.append({"code": "SLOT_SOFT_MAX_EXCEEDED", "slot_id": slot["slot_id"], "soft_overflow": slot["soft_overflow"]})
            if slot["allocated_height"] > slot["preferred_height"] + EPSILON:
                warnings.append({"code": "SLOT_GROWTH_ALLOCATED", "slot_id": slot["slot_id"], "growth": round(slot["allocated_height"] - slot["preferred_height"], 4)})
        for move in selected["moves"]:
            warnings.append({"code": "SUPPORT_FRAGMENT_ALLOCATED", **deepcopy(move)})
        near_threshold = float(policy["safety_reserve"]["absolute_minimum"])
        for group in selected["flow_groups"]:
            if group["remaining_height"] <= near_threshold + EPSILON:
                warnings.append({"code": "FLOW_GROUP_NEAR_CAPACITY", "flow_group_id": group["flow_group_id"], "remaining_height": group["remaining_height"]})
    else:
        failures = [
            {"code": "NO_VALID_SUPPORT_ROUTE", "message": "No manifest-declared whole-Subsection route yields a legal allocation."},
            {"code": "TEMPLATE_CAPACITY_INFEASIBLE", "message": "All finite deterministic capacity candidates were rejected."},
        ]

    def public(item: Mapping[str, Any]) -> dict[str, Any]:
        return {key: deepcopy(value) for key, value in item.items() if key != "_objective_sort"}

    selected_public = public(selected) if selected else None
    allocation_hash = selected["allocation_hash"] if selected else canonical_sha256([public(item) for item in rejected])
    plan = {
        "artifact_type": "paper2poster.experimental.svg_flow.slot_capacity_plan",
        "schema_version": PLAN_VERSION,
        "profile": PROFILE,
        "document_id": content["document_id"],
        "source": {
            "home_slot_assignment": source_record(home_assignment_path, home_assignment, base=output_dir),
            "candidate_typography_measurement": source_record(candidates_path, candidates, base=output_dir),
            "slot_capacity_policy": source_record(policy_path, policy, base=output_dir),
            "template_manifest": {"path": str(template.manifest_path), "sha256": template.manifest_sha256},
        },
        "policy_id": POLICY_ID,
        "support_route_contract": _route_contract_record(template),
        "allocator": {
            "algorithm": "finite_exhaustive_whole_subsection_lexicographic_v2",
            "stages": ["measure", "direct_absorb", "legal_compact", "support_reallocation", "fail"],
            "randomness": False,
            "candidate_count": len(evaluations),
            "objective_order": policy["deterministic_objective"],
        },
        "selected_candidate": selected_public,
        "legal_candidates": [public(item) for item in legal],
        "rejected_candidates": [public(item) for item in rejected],
        "flow_groups": deepcopy(selected["flow_groups"] if selected else []),
        "slots": deepcopy(selected["slot_records"] if selected else []),
        "support_fragments": deepcopy(selected["moves"] if selected else []),
        "warnings": warnings,
        "failures": failures,
        "allocation_hash": allocation_hash,
        "status": "allocated" if selected else "infeasible",
        "runtime_allowed": False,
    }
    errors = schema_errors(plan, "slot-capacity-plan.schema.json")
    validation = validate_capacity_plan(plan=plan, template=template, content=content, candidates=candidates)
    validation["errors"] = errors + validation["errors"]
    validation["valid"] = validation["valid"] and not errors
    validation["feasible"] = validation["feasible"] and not errors
    assignment = build_resolved_fragment_assignment(
        template=template,
        content=content,
        home_assignment=home_assignment,
        home_assignment_path=home_assignment_path,
        candidates=candidates,
        candidates_path=candidates_path,
        plan=plan,
        output_dir=output_dir,
    )
    return plan, validation, assignment


def validate_capacity_plan(
    *, plan: Mapping[str, Any], template: ParsedTemplate, content: Mapping[str, Any], candidates: Mapping[str, Any]
) -> dict[str, Any]:
    routes = _routes(template)
    errors: list[dict[str, Any]] = support_route_contract_issues(routes)
    route_by_id = {item["route_id"]: item for item in routes if item.get("route_id")}
    expected_contract = _route_contract_record(template)
    if plan.get("support_route_contract") != expected_contract:
        errors.append(issue("ROUTE_CONTRACT_HASH_MISMATCH", "$.support_route_contract", "Capacity Plan route contract does not match the current Template Manifest"))
    for index, slot in enumerate(plan.get("slots", [])):
        declared = slot.get("declared_hard_max_height")
        ordered = slot["min_height"] <= slot["preferred_height"] <= slot["soft_max_height"]
        if declared is not None:
            ordered = ordered and slot["soft_max_height"] <= declared
        if not ordered:
            errors.append(issue("HEIGHT_MODEL_ORDER", f"$.slots[{index}]", "min ≤ preferred ≤ soft ≤ declared hard is required"))
        if slot["allocated_height"] + EPSILON < max(slot["min_height"], slot["intrinsic_height"]):
            errors.append(issue("ALLOCATED_BELOW_INTRINSIC", f"$.slots[{index}]", "Allocated height is below intrinsic/minimum height"))
        if slot["allocated_height"] > slot["effective_hard_max_height"] + EPSILON:
            errors.append(issue("HARD_CAPACITY_EXCEEDED", f"$.slots[{index}]", "Allocated height exceeds effective hard max"))
        if slot["soft_overflow"] > EPSILON and not slot["can_absorb_flow_space"]:
            errors.append(issue("SOFT_MAX_NOT_ABSORBABLE", f"$.slots[{index}]", "Slot exceeded soft max without absorb permission"))
    for index, group in enumerate(plan.get("flow_groups", [])):
        if group["used_height"] > group["usable_height"] + EPSILON or group["remaining_height"] < -EPSILON:
            errors.append(issue("FLOW_GROUP_CAPACITY_EXCEEDED", f"$.flow_groups[{index}]", "Safety reserve was consumed"))
    candidate_hashes = {item["measurement_hash"] for item in candidates.get("candidates", [])}
    selected = plan.get("selected_candidate") or {}
    choice = selected.get("choice", {})
    for sub_id, slot_id in choice.items():
        record = next((item for item in candidates["candidates"] if item["subsection_id"] == sub_id and item["destination_slot_id"] == slot_id), None)
        if record is None or record["measurement_hash"] not in candidate_hashes:
            errors.append(issue("DESTINATION_MEASUREMENT_MISSING", "$.selected_candidate.choice", f"Missing destination measure for {sub_id} → {slot_id}"))
    for index, move in enumerate(plan.get("support_fragments", [])):
        path = f"$.support_fragments[{index}]"
        route = route_by_id.get(move.get("route_id"))
        if route is None:
            errors.append(issue("NO_VALID_SUPPORT_ROUTE", f"{path}.route_id", "Selected Support Fragment route is not declared"))
            continue
        expected_role = route["destination_placement_role"]
        if move.get("destination_placement_role") != expected_role:
            errors.append(issue("FRAGMENT_PLACEMENT_ROLE_MISMATCH", f"{path}.destination_placement_role", "Selected move role differs from its Route Contract"))
        expected_route_hash = canonical_sha256(route)
        if move.get("route_contract_sha256") != expected_route_hash:
            errors.append(issue("ROUTE_CONTRACT_HASH_MISMATCH", f"{path}.route_contract_sha256", "Selected move Route hash differs from the manifest declaration"))
        expected_capacity_role = _height_model(template, move["slot_id"])["capacity_role"]
        if move.get("target_slot_capacity_role") != expected_capacity_role:
            errors.append(issue("TARGET_SLOT_CAPACITY_ROLE_MISMATCH", f"{path}.target_slot_capacity_role", "Target Slot capacity role differs from the Manifest height contract"))
    return {
        "artifact_type": "paper2poster.experimental.svg_flow.slot_capacity_validation_report",
        "schema_version": VALIDATION_REPORT_VERSION,
        "document_id": content["document_id"],
        "valid": not errors and plan.get("status") == "allocated",
        "feasible": not errors and plan.get("status") == "allocated",
        "checks": {
            "height_model_order": not any(item["code"] == "HEIGHT_MODEL_ORDER" for item in errors),
            "allocated_at_least_intrinsic": not any(item["code"] == "ALLOCATED_BELOW_INTRINSIC" for item in errors),
            "effective_hard_max": not any(item["code"] == "HARD_CAPACITY_EXCEEDED" for item in errors),
            "safety_reserve_preserved": not any(item["code"] == "FLOW_GROUP_CAPACITY_EXCEEDED" for item in errors),
            "destination_measurement_hash": not any(item["code"] == "DESTINATION_MEASUREMENT_MISSING" for item in errors),
            "route_destination_roles_declared": not any(item["code"] in {"ROUTE_DESTINATION_ROLE_MISSING", "ROUTE_DESTINATION_ROLE_INVALID"} for item in errors),
            "route_contract_hash": not any(item["code"] == "ROUTE_CONTRACT_HASH_MISMATCH" for item in errors),
            "placement_roles_derive_from_routes": not any(item["code"] == "FRAGMENT_PLACEMENT_ROLE_MISMATCH" for item in errors),
            "slot_capacity_roles_independent": not any(item["code"] == "TARGET_SLOT_CAPACITY_ROLE_MISMATCH" for item in errors),
            "deterministic_allocation_hash": plan.get("allocation_hash") == (selected.get("allocation_hash") if selected else plan.get("allocation_hash")),
            "runtime_gate_closed_at_phase2": plan.get("runtime_allowed") is False,
        },
        "errors": errors,
        "warnings": deepcopy(plan.get("warnings", [])),
        "runtime_allowed": False,
    }


def build_resolved_fragment_assignment(
    *,
    template: ParsedTemplate,
    content: Mapping[str, Any],
    home_assignment: Mapping[str, Any],
    home_assignment_path: Path,
    candidates: Mapping[str, Any],
    candidates_path: Path,
    plan: Mapping[str, Any],
    output_dir: Path,
) -> dict[str, Any]:
    selected = plan.get("selected_candidate") or {}
    choice = selected.get("choice", {})
    home_by_macro = _home_slot_map(home_assignment)
    candidate_by_key = _candidate_lookup(candidates)
    route_by_id = {item["route_id"]: item for item in _routes(template)}
    route_contract = _route_contract_record(template)
    fragments: list[dict[str, Any]] = []
    flow_order = 0
    for section in content["macro_sections"]:
        groups: dict[tuple[str, str | None], list[Mapping[str, Any]]] = {}
        for subsection in section["subsections"]:
            slot_id = choice.get(subsection["subsection_id"], home_by_macro[section["section_id"]])
            candidate = candidate_by_key[(subsection["subsection_id"], slot_id)]
            groups.setdefault((slot_id, candidate["route_id"]), []).append(subsection)
        ordered_groups = sorted(groups.items(), key=lambda item: (item[0][1] is not None, min(sub["hierarchy_level"] if isinstance(sub.get("hierarchy_level"), int) else 2 for sub in item[1]), item[0][0]))
        for (slot_id, route_id), subsections in ordered_groups:
            flow_order += 1
            target_capacity_role = _height_model(template, slot_id)["capacity_role"]
            if route_id is None:
                role = target_capacity_role if target_capacity_role in {"hero", "evidence"} else "home"
                route_hash = None
                derivation_source = "home_assignment_capacity_policy"
            else:
                route = route_by_id[route_id]
                role = route["destination_placement_role"]
                route_hash = canonical_sha256(route)
                derivation_source = "manifest_route.destination_placement_role"
            sub_ids = [item["subsection_id"] for item in subsections]
            primitive_ids = [pid for item in subsections for pid in _primitive_ids(item)]
            visual_ids = [vid for item in subsections for vid in _visual_ids(item)]
            hashes = [_subsection_hashes(item) for item in subsections]
            destination_hash = canonical_sha256([candidate_by_key[(sub_id, slot_id)]["measurement_hash"] for sub_id in sub_ids])
            fragments.append(
                {
                    "fragment_id": f"fragment-{section['section_id']}-{role}-{slot_id}",
                    "parent_macro_section_id": section["section_id"],
                    "placement_role": role,
                    "destination_placement_role": role,
                    "target_slot_id": slot_id,
                    "target_slot_capacity_role": target_capacity_role,
                    "subsection_ids": sub_ids,
                    "primitive_ids": primitive_ids,
                    "visual_source_ids": visual_ids,
                    "route_id": route_id,
                    "route_contract_sha256": route_hash,
                    "placement_role_derivation_source": derivation_source,
                    "flow_order": flow_order,
                    "destination_measurement_hash": destination_hash,
                    "content_hashes": {
                        "subsections": {sub_id: value["subsection_sha256"] for sub_id, value in zip(sub_ids, hashes)},
                        "primitives": {key: value for data in hashes for key, value in data["primitive_hashes"].items()},
                        "grounding": {sub_id: value["grounding_sha256"] for sub_id, value in zip(sub_ids, hashes)},
                        "visuals": {sub_id: value["visual_source_ids_sha256"] for sub_id, value in zip(sub_ids, hashes)},
                    },
                    "macro_header_mode": "home" if route_id is None else "suppressed_support_fragment",
                }
            )
    integrity = {
        "poster_content_canonical_sha256": canonical_sha256(content),
        "primitive_hashes": {item["primitive_id"]: canonical_sha256(item) for _, sub in _subsections(content) for item in sub["primitives"]},
        "subsection_hashes": {sub["subsection_id"]: canonical_sha256(sub) for _, sub in _subsections(content)},
        "visual_source_ids_sha256": canonical_sha256([item for _, sub in _subsections(content) for item in _visual_ids(sub)]),
        "primitive_count": sum(len(sub["primitives"]) for _, sub in _subsections(content)),
        "subsection_count": len(_subsections(content)),
        "logical_macro_section_count": len(content["macro_sections"]),
    }
    allocation_hash = canonical_sha256({
        "fragments": fragments,
        "capacity_allocation_hash": plan["allocation_hash"],
        "support_route_contract_sha256": route_contract["sha256"],
    })
    artifact = {
        "artifact_type": "paper2poster.experimental.svg_flow.resolved_fragment_assignment",
        "schema_version": FRAGMENT_ASSIGNMENT_VERSION,
        "profile": PROFILE,
        "document_id": content["document_id"],
        "source": {
            "home_slot_assignment": source_record(home_assignment_path, home_assignment, base=output_dir),
            "candidate_typography_measurement": source_record(candidates_path, candidates, base=output_dir),
            "slot_capacity_plan": {"sha256": canonical_sha256(plan), "schema_version": plan["schema_version"]},
            "support_route_contract": route_contract,
        },
        "template_id": template.template_id,
        "policy_id": POLICY_ID,
        "assignment_policy": {
            "whole_subsection_only": True,
            "macro_header_home_only": True,
            "primitive_split_allowed": False,
            "content_copy_allowed": False,
            "hero_visual_move_allowed": False,
            "renderer_reflow_allowed": False,
            "placement_role_derivation_source": "manifest_route.destination_placement_role",
            "slot_capacity_role_is_placement_role": False,
        },
        "fragments": fragments,
        "integrity": integrity,
        "allocation_hash": allocation_hash,
        "status": "assigned" if plan["status"] == "allocated" else "infeasible",
        "issues": deepcopy(plan["failures"]),
    }
    errors = schema_errors(artifact, "resolved-fragment-assignment.schema.json")
    if errors:
        artifact["status"] = "infeasible"
        artifact["issues"] = errors + artifact["issues"]
    return artifact


def validate_resolved_fragment_assignment(
    *,
    value: Mapping[str, Any],
    template: ParsedTemplate,
    content: Mapping[str, Any],
    home_assignment: Mapping[str, Any],
    candidates: Mapping[str, Any],
    capacity_plan: Mapping[str, Any],
) -> dict[str, Any]:
    """Validate whole-Subsection routing, bundles, lineage, and determinism."""

    routes = _routes(template)
    errors = schema_errors(value, "resolved-fragment-assignment.schema.json") + support_route_contract_issues(routes) + list(value.get("issues", []))
    home_by_macro = _home_slot_map(home_assignment)
    route_by_id = {item["route_id"]: item for item in routes if item.get("route_id")}
    route_contract = _route_contract_record(template)
    source_contract = value.get("source", {}).get("support_route_contract")
    if source_contract != route_contract:
        errors.append(issue("ROUTE_CONTRACT_HASH_MISMATCH", "$.source.support_route_contract", "Resolved Assignment Route Contract differs from the Template Manifest"))
    candidate_by_key = _candidate_lookup(candidates)
    subsection_by_id = {sub["subsection_id"]: (section, sub) for section, sub in _subsections(content)}
    actual_subsections: list[str] = []
    actual_primitives: list[str] = []
    actual_visuals: list[str] = []
    home_headers: dict[str, int] = {}
    for index, fragment in enumerate(value.get("fragments", [])):
        path = f"$.fragments[{index}]"
        macro_id = fragment["parent_macro_section_id"]
        route_id = fragment["route_id"]
        target_slot_id = fragment["target_slot_id"]
        if target_slot_id not in template.slot_by_id:
            errors.append(issue("UNKNOWN_TARGET_SLOT", f"{path}.target_slot_id", f"Unknown target Slot {target_slot_id}"))
            continue
        expected_capacity_role = _height_model(template, target_slot_id)["capacity_role"]
        if fragment.get("target_slot_capacity_role") != expected_capacity_role:
            errors.append(issue("TARGET_SLOT_CAPACITY_ROLE_MISMATCH", f"{path}.target_slot_capacity_role", "Fragment target capacity role differs from the Slot contract"))
        if route_id is None:
            home_headers[macro_id] = home_headers.get(macro_id, 0) + 1
            if fragment["target_slot_id"] != home_by_macro.get(macro_id) or fragment["macro_header_mode"] != "home":
                errors.append(issue("HOME_FRAGMENT_CONTRACT", path, "Home Fragment must retain its Home Slot and sole Macro Header"))
            expected_home_role = expected_capacity_role if expected_capacity_role in {"hero", "evidence"} else "home"
            if fragment.get("placement_role") != expected_home_role or fragment.get("destination_placement_role") != expected_home_role:
                errors.append(issue("FRAGMENT_PLACEMENT_ROLE_MISMATCH", f"{path}.placement_role", "Home Fragment role differs from Home Assignment/Slot capacity policy"))
            if fragment.get("placement_role_derivation_source") != "home_assignment_capacity_policy" or fragment.get("route_contract_sha256") is not None:
                errors.append(issue("HOME_FRAGMENT_CONTRACT", path, "Home Fragment role lineage may not claim a Support Route"))
        else:
            route = route_by_id.get(route_id)
            if route is None:
                errors.append(issue("NO_VALID_SUPPORT_ROUTE", f"{path}.route_id", "Support route is not declared by the template"))
                continue
            if home_by_macro.get(macro_id) not in route["from_slot_ids"] or fragment["target_slot_id"] not in route["to_slot_ids"]:
                errors.append(issue("SUPPORT_ROUTE_ILLEGAL", path, "Fragment source/destination violates the declared route"))
            if fragment["macro_header_mode"] != "suppressed_support_fragment":
                errors.append(issue("MACRO_HEADER_DUPLICATED", path, "Support Fragment may not repeat the Macro Header"))
            expected_role = route["destination_placement_role"]
            if fragment.get("placement_role") != expected_role or fragment.get("destination_placement_role") != expected_role:
                errors.append(issue("FRAGMENT_PLACEMENT_ROLE_MISMATCH", f"{path}.placement_role", "Resolved Fragment role must equal the selected Route destination_placement_role"))
            if fragment.get("placement_role") == "closing" and expected_role != "closing":
                errors.append(issue("CLOSING_ROUTE_REQUIRED", f"{path}.route_id", "A closing Fragment requires a Route that explicitly produces closing"))
            if fragment.get("placement_role_derivation_source") != "manifest_route.destination_placement_role":
                errors.append(issue("FRAGMENT_PLACEMENT_ROLE_MISMATCH", f"{path}.placement_role_derivation_source", "Support Fragment role lineage must name the Manifest Route field"))
            if fragment.get("route_contract_sha256") != canonical_sha256(route):
                errors.append(issue("ROUTE_CONTRACT_HASH_MISMATCH", f"{path}.route_contract_sha256", "Fragment Route Contract hash differs from the selected Manifest Route"))
        expected_candidate_hashes = []
        for sub_id in fragment["subsection_ids"]:
            pair = subsection_by_id.get(sub_id)
            if pair is None:
                errors.append(issue("UNKNOWN_SUBSECTION", path, f"Unknown Subsection {sub_id}"))
                continue
            _, subsection = pair
            actual_subsections.append(sub_id)
            expected_primitives = _primitive_ids(subsection)
            actual_primitives.extend(expected_primitives)
            actual_visuals.extend(_visual_ids(subsection))
            if route_id is not None:
                route = route_by_id[route_id]
                primitive_types = {item["primitive_type"] for item in subsection["primitives"]}
                if subsection["semantic_role"] not in route["eligible_subsection_roles"] or not primitive_types.issubset(set(route["allowed_primitives"])):
                    errors.append(issue("SUPPORT_ROUTE_SEMANTIC_INCOMPATIBLE", path, f"Subsection {sub_id} is not eligible for route {route_id}"))
                if _visual_ids(subsection) and route["visual_mobility"] == "forbidden":
                    errors.append(issue("HERO_READABILITY_LIMIT", path, "A visual-bearing Subsection was moved through a text-only route"))
            candidate = candidate_by_key.get((sub_id, fragment["target_slot_id"]))
            if candidate is None:
                errors.append(issue("DESTINATION_MEASUREMENT_MISSING", path, f"No destination measurement for {sub_id}"))
            else:
                expected_candidate_hashes.append(candidate["measurement_hash"])
            expected_hashes = _subsection_hashes(subsection)
            if fragment["content_hashes"]["subsections"].get(sub_id) != expected_hashes["subsection_sha256"]:
                errors.append(issue("CONTENT_HASH_MISMATCH", path, f"Subsection hash changed for {sub_id}"))
            if fragment["content_hashes"]["grounding"].get(sub_id) != expected_hashes["grounding_sha256"]:
                errors.append(issue("GROUNDING_HASH_MISMATCH", path, f"Grounding hash changed for {sub_id}"))
            # A Figure, Caption, and Annotation remain inseparable because the
            # entire ordered Primitive list of their Subsection is required.
            if any(item["primitive_type"] == "figure" for item in subsection["primitives"]):
                if not set(expected_primitives).issubset(set(fragment["primitive_ids"])):
                    errors.append(issue("FIGURE_BUNDLE_SPLIT", path, f"Figure bundle Subsection {sub_id} was split"))
        expected_fragment_primitives = [pid for sub_id in fragment["subsection_ids"] for pid in _primitive_ids(subsection_by_id[sub_id][1])] if all(sub_id in subsection_by_id for sub_id in fragment["subsection_ids"]) else []
        if fragment["primitive_ids"] != expected_fragment_primitives:
            errors.append(issue("PRIMITIVE_SPLIT_OR_ORDER", f"{path}.primitive_ids", "Fragment must retain all Primitive IDs in Subsection order"))
        expected_fragment_visuals = [vid for sub_id in fragment["subsection_ids"] for vid in _visual_ids(subsection_by_id[sub_id][1])] if all(sub_id in subsection_by_id for sub_id in fragment["subsection_ids"]) else []
        if fragment["visual_source_ids"] != expected_fragment_visuals:
            errors.append(issue("VISUAL_BUNDLE_SPLIT", f"{path}.visual_source_ids", "Visual source coverage differs from complete Subsections"))
        if fragment["destination_measurement_hash"] != canonical_sha256(expected_candidate_hashes):
            errors.append(issue("DESTINATION_MEASUREMENT_HASH", f"{path}.destination_measurement_hash", "Fragment destination measurement lineage differs"))
    expected_subsections = [sub["subsection_id"] for _, sub in _subsections(content)]
    expected_primitives = [item["primitive_id"] for _, sub in _subsections(content) for item in sub["primitives"]]
    expected_visuals = [vid for _, sub in _subsections(content) for vid in _visual_ids(sub)]
    if sorted(actual_subsections) != sorted(expected_subsections) or len(actual_subsections) != len(set(actual_subsections)):
        errors.append(issue("SUBSECTION_COVERAGE", "$.fragments", "Subsections must occur exactly once"))
    if sorted(actual_primitives) != sorted(expected_primitives):
        errors.append(issue("PRIMITIVE_COVERAGE", "$.fragments", "Primitive coverage differs"))
    if sorted(actual_visuals) != sorted(expected_visuals):
        errors.append(issue("VISUAL_COVERAGE", "$.fragments", "Visual coverage differs"))
    expected_macros = {item["section_id"] for item in content["macro_sections"]}
    if set(home_headers) != expected_macros or any(count != 1 for count in home_headers.values()):
        errors.append(issue("MACRO_HEADER_COUNT", "$.fragments", "Each logical Macro must have exactly one Home Header"))
    expected_allocation_hash = canonical_sha256({
        "fragments": value.get("fragments", []),
        "capacity_allocation_hash": capacity_plan["allocation_hash"],
        "support_route_contract_sha256": route_contract["sha256"],
    })
    if value.get("allocation_hash") != expected_allocation_hash:
        errors.append(issue("ALLOCATION_HASH_MISMATCH", "$.allocation_hash", "Resolved allocation hash is not deterministic"))
    return {
        "artifact_type": "paper2poster.experimental.svg_flow.resolved_fragment_assignment_validation_report",
        "schema_version": VALIDATION_REPORT_VERSION,
        "document_id": value.get("document_id"),
        "valid": not errors,
        "feasible": not errors,
        "checks": {
            "schema": not any(item["code"] == "JSON_SCHEMA" for item in errors),
            "whole_subsection_migration": not any(item["code"] in {"SUBSECTION_COVERAGE", "PRIMITIVE_SPLIT_OR_ORDER"} for item in errors),
            "primitive_exactly_once": not any(item["code"] == "PRIMITIVE_COVERAGE" for item in errors),
            "figure_bundle_atomic": not any("BUNDLE_SPLIT" in item["code"] for item in errors),
            "hero_anchor_not_moved": not any(item["code"] == "HERO_READABILITY_LIMIT" for item in errors),
            "support_routes_legal": not any("ROUTE" in item["code"] for item in errors),
            "route_destination_roles_declared": not any(item["code"] in {"ROUTE_DESTINATION_ROLE_MISSING", "ROUTE_DESTINATION_ROLE_INVALID"} for item in errors),
            "fragment_placement_roles_match_routes": not any(item["code"] in {"FRAGMENT_PLACEMENT_ROLE_MISMATCH", "CLOSING_ROUTE_REQUIRED"} for item in errors),
            "slot_capacity_roles_validated_independently": not any(item["code"] == "TARGET_SLOT_CAPACITY_ROLE_MISMATCH" for item in errors),
            "route_contract_hash": not any(item["code"] == "ROUTE_CONTRACT_HASH_MISMATCH" for item in errors),
            "destination_measurement_hash": not any("DESTINATION_MEASUREMENT" in item["code"] for item in errors),
            "macro_header_exactly_once": not any("MACRO_HEADER" in item["code"] for item in errors),
            "content_grounding_visual_hashes": not any("HASH_MISMATCH" in item["code"] and item["code"] != "ALLOCATION_HASH_MISMATCH" for item in errors),
            "deterministic_allocation_hash": not any(item["code"] == "ALLOCATION_HASH_MISMATCH" for item in errors),
        },
        "errors": errors,
        "warnings": [],
    }


def build_fitted_fragment_projection(
    *,
    template: ParsedTemplate,
    content: Mapping[str, Any],
    content_path: Path,
    spec: Mapping[str, Any],
    assignment: Mapping[str, Any],
    assignment_path: Path,
    output_dir: Path,
) -> tuple[dict[str, Any], dict[str, Any]]:
    sections = {item["section_id"]: item for item in content["macro_sections"]}
    subsections = {sub["subsection_id"]: sub for _, sub in _subsections(content)}
    fragments = []
    for record in assignment["fragments"]:
        section = deepcopy(sections[record["parent_macro_section_id"]])
        section["subsections"] = [deepcopy(subsections[sub_id]) for sub_id in record["subsection_ids"]]
        fragments.append(
            {
                **deepcopy(record),
                "macro_section_id": section["section_id"],
                "available_width": round(template.slot_by_id[record["target_slot_id"]].initial_box.width - 2 * template.slot_by_id[record["target_slot_id"]].padding, 4),
                "projection_status": "projected",
                "macro_section": section,
            }
        )
    primitive_hashes = {item["primitive_id"]: canonical_sha256(item) for _, sub in _subsections(content) for item in sub["primitives"]}
    artifact = {
        "artifact_type": "paper2poster.experimental.svg_flow.fitted_fragment_projection",
        "schema_version": FITTED_FRAGMENT_VERSION,
        "profile": PROFILE,
        "document_id": content["document_id"],
        "source": {
            "resolved_fragment_assignment": source_record(assignment_path, assignment, base=output_dir),
            "poster_content": source_record(content_path, content, base=output_dir),
        },
        "template_id": template.template_id,
        "projection_policy": {
            "authoring_allowed": False,
            "lossless_only": True,
            "whole_subsection_only": True,
            "macro_header_home_only": True,
            "may_change_visual_assignment": False,
        },
        "poster_identity": deepcopy(content["poster_identity"]),
        "visual_assignments": deepcopy(spec["visual_assignments"]),
        "fragments": fragments,
        "integrity": {
            "poster_content_canonical_sha256": canonical_sha256(content),
            "primitive_hashes": primitive_hashes,
            "primitive_count": len(primitive_hashes),
            "subsection_hashes": {sub["subsection_id"]: canonical_sha256(sub) for _, sub in _subsections(content)},
        },
        "status": "projected" if assignment["status"] == "assigned" else "infeasible",
        "issues": deepcopy(assignment["issues"]),
    }
    errors = schema_errors(artifact, "fitted-fragment-projection.schema.json")
    actual_subs = [sub["subsection_id"] for fragment in fragments for sub in fragment["macro_section"]["subsections"]]
    expected_subs = [sub["subsection_id"] for _, sub in _subsections(content)]
    actual_primitives = [item["primitive_id"] for fragment in fragments for sub in fragment["macro_section"]["subsections"] for item in sub["primitives"]]
    expected_primitives = [item["primitive_id"] for _, sub in _subsections(content) for item in sub["primitives"]]
    if sorted(actual_subs) != sorted(expected_subs) or len(actual_subs) != len(set(actual_subs)):
        errors.append(issue("SUBSECTION_COVERAGE", "$.fragments", "Subsections must occur exactly once"))
    if sorted(actual_primitives) != sorted(expected_primitives) or len(actual_primitives) != len(set(actual_primitives)):
        errors.append(issue("PRIMITIVE_COVERAGE", "$.fragments", "Primitives must occur exactly once"))
    if artifact["visual_assignments"] != spec["visual_assignments"]:
        errors.append(issue("VISUAL_ASSIGNMENT_CHANGED", "$.visual_assignments", "Visual assignment changed"))
    report = {
        "artifact_type": "paper2poster.experimental.svg_flow.fitted_fragment_projection_validation_report",
        "schema_version": "1.0.0",
        "document_id": content["document_id"],
        "valid": not errors,
        "feasible": not errors,
        "checks": {
            "schema": not any(item["code"] == "JSON_SCHEMA" for item in errors),
            "subsection_exactly_once": not any(item["code"] == "SUBSECTION_COVERAGE" for item in errors),
            "primitive_exactly_once": not any(item["code"] == "PRIMITIVE_COVERAGE" for item in errors),
            "visual_assignment_preserved": not any(item["code"] == "VISUAL_ASSIGNMENT_CHANGED" for item in errors),
            "macro_header_home_only": all(item["macro_header_mode"] == ("home" if item["route_id"] is None else "suppressed_support_fragment") for item in fragments),
        },
        "errors": errors,
        "warnings": [],
    }
    return artifact, report


def build_final_typography_measurement(
    *,
    fitted: Mapping[str, Any],
    fitted_path: Path,
    candidates: Mapping[str, Any],
    candidates_path: Path,
    home_measurement: Mapping[str, Any],
    tokens: Mapping[str, Any],
    tokens_path: Path,
    assets: Mapping[str, Any],
    assets_path: Path,
    output_dir: Path,
) -> tuple[dict[str, Any], dict[str, Any]]:
    lookup = _candidate_lookup(candidates)
    subsections = []
    primitives = []
    text_units = [item for item in home_measurement["text_units"] if item["parent_id"] in {"header-slot", *[macro["macro_section_id"] for macro in home_measurement["macro_sections"]]}]
    for fragment in fitted["fragments"]:
        slot_id = fragment["target_slot_id"]
        for subsection in fragment["macro_section"]["subsections"]:
            candidate = lookup.get((subsection["subsection_id"], slot_id))
            if candidate is None:
                raise ValueError(f"DESTINATION_MEASUREMENT_MISSING: {subsection['subsection_id']} → {slot_id}")
            payload = deepcopy(candidate["measurement_payload"])
            payload["subsection"]["slot_id"] = slot_id
            for primitive in payload["primitives"]:
                primitive["slot_id"] = slot_id
            subsections.append(payload["subsection"])
            primitives.extend(payload["primitives"])
            text_units.extend(payload["text_units"])
    macro_slots = {fragment["parent_macro_section_id"]: fragment["target_slot_id"] for fragment in fitted["fragments"] if fragment["route_id"] is None}
    macros = deepcopy(home_measurement["macro_sections"])
    for record in macros:
        record["slot_id"] = macro_slots[record["macro_section_id"]]
    artifact = {
        "artifact_type": "paper2poster.experimental.svg_flow.typography_measurement",
        "schema_version": MEASUREMENT_VERSION,
        "profile": PROFILE,
        "document_id": fitted["document_id"],
        "source": {
            "fitted_content": source_record(fitted_path, fitted, base=output_dir),
            "candidate_typography_measurement": source_record(candidates_path, candidates, base=output_dir),
            "resolved_design_tokens": source_record(tokens_path, tokens, base=output_dir),
            "poster_assets": source_record(assets_path, assets, base=output_dir),
        },
        "geometry_unit": "mm",
        "header": deepcopy(home_measurement["header"]),
        "macro_sections": macros,
        "subsections": subsections,
        "primitives": primitives,
        "text_units": text_units,
        "status": "measured",
        "issues": [],
        "quality": {
            "status": "complete",
            "candidate_width_measurements_consumed_verbatim": True,
            "late_remeasurement": False,
            "text_unit_count": len(text_units),
            "primitive_count": len(primitives),
            "font_reduction_below_minimum": False,
            "coordinates_generated": False,
            "content_changed": False,
        },
    }
    adapter = {"slot_projections": [{"macro_section": fragment["macro_section"]} for fragment in fitted["fragments"]]}
    report = validate_typography_measurement(artifact, fitted=adapter, tokens=tokens)
    return artifact, report


def build_fragment_flow_layout(
    *,
    template: ParsedTemplate,
    fitted: Mapping[str, Any],
    fitted_path: Path,
    measurement: Mapping[str, Any],
    measurement_path: Path,
    tokens: Mapping[str, Any],
    tokens_path: Path,
    capacity_plan: Mapping[str, Any],
    capacity_plan_path: Path,
    output_dir: Path,
) -> tuple[dict[str, Any], dict[str, Any]]:
    hashes = {
        "fitted_content_sha256": file_sha256(fitted_path),
        "typography_measurement_sha256": file_sha256(measurement_path),
        "resolved_design_tokens_sha256": file_sha256(tokens_path),
        "slot_capacity_plan_sha256": file_sha256(capacity_plan_path),
        "template_svg_sha256": template.svg_sha256,
        "template_manifest_sha256": template.manifest_sha256,
    }
    objects: list[dict[str, Any]] = [_object("canvas", None, "Canvas", template.canvas.as_dict(), 0, source="template_svg", hashes=hashes)]
    for order, column in enumerate(template.columns, start=1):
        objects.append(_object(column.id, "canvas", "Column", column.box.as_dict(), order, source="template_svg", hashes=hashes))
    header_slot = template.slot_by_id["header-slot"]
    objects.append(_object("header-slot", "canvas", "TemplateSlot", header_slot.initial_box.as_dict(), 0, source="template_svg", hashes=hashes, placement="anchored", assigned=True))
    objects.append(_object("header", "header-slot", "Header", header_slot.initial_box.as_dict(), 0, source="template_svg", hashes=hashes))
    text_by_id = {item["measurement_id"]: item for item in measurement["text_units"]}
    header_x = header_slot.initial_box.x + 40.0
    header_width = header_slot.initial_box.width - 80.0
    header_y = header_slot.initial_box.y + 10.0
    title = text_by_id[measurement["header"]["title_measurement_id"]]
    title_height = _add_text_geometry(objects, object_id=f"text-region-{title['measurement_id']}", parent_id="header", object_type="TextRegion", measurement=title, x=header_x, y=header_y, width=header_width, flow_order=1, hashes=hashes)
    if measurement["header"]["author_measurement_id"]:
        authors = text_by_id[measurement["header"]["author_measurement_id"]]
        _add_text_geometry(objects, object_id=f"text-region-{authors['measurement_id']}", parent_id="header", object_type="TextRegion", measurement=authors, x=header_x, y=header_y + title_height + 5.0, width=header_width, flow_order=2, hashes=hashes)
    fragment_by_slot = {item["target_slot_id"]: item for item in fitted["fragments"]}
    slot_plan = {item["slot_id"]: item for item in capacity_plan["slots"]}
    group_plan = {item["flow_group_id"]: item for item in capacity_plan["flow_groups"]}
    flow_records = []
    for group in template.flow_groups:
        cursor_y = group.box.y
        active = group_plan[group.id]["active_slot_ids"]
        gap = float(group_plan[group.id]["resolved_gap"])
        slots = []
        for slot_order, slot_id in enumerate(group.slot_ids, start=1):
            slot = template.slot_by_id[slot_id]
            if slot_id not in fragment_by_slot:
                collapsed = _bbox(group.box.x, cursor_y, group.box.width, 0.0)
                objects.append(_object(slot_id, group.column_id, "TemplateSlot", collapsed, slot_order, source="slot_capacity_allocator_v2", hashes=hashes, placement="flow", assigned=False, collapse_when_empty=True, collapsed=True))
                slots.append({"slot_id": slot_id, "bbox": collapsed, "assigned": False, "variant": "collapsed"})
                continue
            height = float(slot_plan[slot_id]["allocated_height"])
            variant = str(slot_plan[slot_id]["variant"])
            slot_box = _bbox(group.box.x, cursor_y, group.box.width, height)
            objects.append(_object(slot_id, group.column_id, "TemplateSlot", slot_box, slot_order, source="slot_capacity_allocator_v2", hashes=hashes, placement="flow", assigned=True, collapsed=False, token_variant=variant, capacity_role=slot_plan[slot_id]["capacity_role"], effective_hard_max_height=slot_plan[slot_id]["effective_hard_max_height"]))
            slots.append({"slot_id": slot_id, "bbox": slot_box, "assigned": True, "variant": variant})
            _place_section(objects=objects, projection=fragment_by_slot[slot_id], slot_box=slot_box, slot=slot, measurement=measurement, variant=variant, geometry=template.hierarchical_geometry or {}, hashes=hashes)
            cursor_y += height + (gap if slot_id != active[-1] else 0.0)
        plan_group = group_plan[group.id]
        flow_records.append({"flow_group_id": group.id, "column_id": group.column_id, "bbox": group.box.as_dict(), "slot_ids": list(group.slot_ids), "active_slot_ids": active, "resolved_gap": gap, "slots": slots, "used_height": plan_group["used_height"], "available_height": plan_group["available_height"], "usable_height": plan_group["usable_height"], "safety_reserve": plan_group["safety_reserve"], "remaining_height": plan_group["remaining_height"]})
    artifact = {
        "artifact_type": "paper2poster.experimental.svg_flow.hierarchical_layout",
        "schema_version": LAYOUT_VERSION,
        "profile": PROFILE,
        "document_id": fitted["document_id"],
        "source": {
            "fitted_content": source_record(fitted_path, fitted, base=output_dir),
            "typography_measurement": source_record(measurement_path, measurement, base=output_dir),
            "resolved_design_tokens": source_record(tokens_path, tokens, base=output_dir),
            "slot_capacity_plan": source_record(capacity_plan_path, capacity_plan, base=output_dir),
            "template_svg": {"path": str(template.svg_path), "sha256": template.svg_sha256},
            "template_manifest": {"path": str(template.manifest_path), "sha256": template.manifest_sha256},
        },
        "coordinate_system": {"origin": "top_left", "x_direction": "right", "y_direction": "down", "unit": template.unit},
        "canvas": {"width": template.canvas.width, "height": template.canvas.height},
        "objects": objects,
        "flow_groups": flow_records,
        "repair_log": [{"repair": "slot_capacity_policy_v2", "font_reduction": False, "content_changed": False, "support_fragment_count": len(capacity_plan["support_fragments"])}],
        "status": "feasible",
        "issues": [],
        "quality": {"status": "complete", "final_geometry_truth": True, "content_changed": False, "font_sizes_changed": False, "visual_assignment_changed": False, "object_count": len(objects), "collapsed_primitive_count": 0, "compact_slot_count": sum(item["variant"] == "compact" for item in slot_plan.values()), "safety_reserve_preserved": True},
    }
    report = validate_fragment_flow_layout(value=artifact, template=template, fitted=fitted, measurement=measurement, capacity_plan=capacity_plan)
    return artifact, report


def validate_fragment_flow_layout(
    *, value: Mapping[str, Any], template: ParsedTemplate, fitted: Mapping[str, Any], measurement: Mapping[str, Any], capacity_plan: Mapping[str, Any]
) -> dict[str, Any]:
    errors = schema_errors(value, "hierarchical-flow-layout.schema.json") + list(value.get("issues", []))
    objects = value.get("objects", [])
    by_id = {item["id"]: item for item in objects}
    if len(by_id) != len(objects):
        errors.append(issue("DUPLICATE_LAYOUT_ID", "$.objects", "Layout IDs must be unique"))
    canvas = {"x": 0.0, "y": 0.0, "width": value["canvas"]["width"], "height": value["canvas"]["height"]}
    for index, obj in enumerate(objects):
        parent = by_id.get(obj.get("parent_id")) if obj.get("parent_id") is not None else None
        if obj.get("parent_id") is not None and parent is None:
            errors.append(issue("UNKNOWN_LAYOUT_PARENT", f"$.objects[{index}]", "Parent missing"))
        elif parent is not None and not _contains(parent["bbox"], obj["bbox"]):
            errors.append(issue("CHILD_OUT_OF_BOUNDS", f"$.objects[{index}]", "Child exceeds parent"))
        if not _contains(canvas, obj["bbox"]):
            errors.append(issue("CANVAS_OVERFLOW", f"$.objects[{index}]", "Object exceeds canvas"))
    for parent_id in by_id:
        children = [item for item in objects if item.get("parent_id") == parent_id and item.get("visibility") == "visible" and item.get("bbox", {}).get("height", 0) > EPSILON and item.get("object_type") not in CONTAINER_TYPES]
        ordered = sorted(children, key=lambda item: (item["bbox"]["y"], item["bbox"]["x"], item["flow_order"]))
        for left, right in zip(ordered, ordered[1:]):
            if _intersects(left["bbox"], right["bbox"]):
                errors.append(issue("SIBLING_OVERLAP", f"$.objects[{right['id']}]", f"{left['id']} overlaps {right['id']}"))
    expected_primitives = [item["primitive_id"] for fragment in fitted["fragments"] for subsection in fragment["macro_section"]["subsections"] for item in subsection["primitives"]]
    actual_primitives = [item["id"] for item in objects if item["object_type"] == "Primitive"]
    if sorted(expected_primitives) != sorted(actual_primitives) or len(actual_primitives) != len(set(actual_primitives)):
        errors.append(issue("LAYOUT_PRIMITIVE_COVERAGE", "$.objects", "Primitive coverage differs"))
    expected_visuals = sorted(item["source_id"] for item in fitted["visual_assignments"])
    actual_visuals = sorted(item["source_id"] for item in objects if item["object_type"] == "Visual")
    if actual_visuals != expected_visuals:
        errors.append(issue("LAYOUT_VISUAL_COVERAGE", "$.objects", "Visual coverage differs"))
    macro_headers = [item for item in objects if item["object_type"] == "MacroHeader"]
    expected_macros = {fragment["parent_macro_section_id"] for fragment in fitted["fragments"]}
    if {item["id"].removeprefix("macro-header-") for item in macro_headers} != expected_macros or len(macro_headers) != len(expected_macros):
        errors.append(issue("MACRO_HEADER_COUNT", "$.objects", "Each logical Macro must have exactly one Header"))
    visual_records = [item for item in objects if item["object_type"] == "Visual"]
    for visual in visual_records:
        if visual["bbox"]["height"] + EPSILON < float(visual["minimum_readable_height"]):
            errors.append(issue("HERO_READABILITY_LIMIT", f"$.objects[{visual['id']}]", "Visual is below minimum readable height"))
        if visual.get("crop") is not False or visual.get("fit") != "contain":
            errors.append(issue("FIGURE_FIT_POLICY", f"$.objects[{visual['id']}]", "Visual must use contain without crop"))
    if any(group["used_height"] > group["usable_height"] + EPSILON for group in value["flow_groups"]):
        errors.append(issue("FLOW_GROUP_CAPACITY_EXCEEDED", "$.flow_groups", "Safety reserve consumed"))
    return {
        "artifact_type": "paper2poster.experimental.svg_flow.fragment_layout_validation_report",
        "schema_version": "1.0.0",
        "document_id": value["document_id"],
        "valid": not errors,
        "feasible": not errors,
        "checks": {
            "schema": not any(item["code"] == "JSON_SCHEMA" for item in errors),
            "bounds": not any("BOUNDS" in item["code"] or "OVERFLOW" in item["code"] for item in errors),
            "overlap": not any(item["code"] == "SIBLING_OVERLAP" for item in errors),
            "primitive_exactly_once": not any(item["code"] == "LAYOUT_PRIMITIVE_COVERAGE" for item in errors),
            "visual_exactly_once": not any(item["code"] == "LAYOUT_VISUAL_COVERAGE" for item in errors),
            "macro_header_exactly_once": not any(item["code"] == "MACRO_HEADER_COUNT" for item in errors),
            "visual_readability": not any("READABILITY_LIMIT" in item["code"] for item in errors),
            "flow_layout_final_geometry_truth": bool(value["quality"]["final_geometry_truth"]),
            "safety_reserve_preserved": not any(item["code"] == "FLOW_GROUP_CAPACITY_EXCEEDED" for item in errors),
        },
        "errors": errors,
        "warnings": deepcopy(capacity_plan["warnings"]),
    }


__all__ = [
    "POLICY_ID",
    "allocate_slot_capacity",
    "build_candidate_typography_measurement",
    "build_final_typography_measurement",
    "build_fitted_fragment_projection",
    "build_fragment_flow_layout",
    "build_resolved_fragment_assignment",
    "validate_capacity_plan",
    "validate_fragment_flow_layout",
    "validate_resolved_fragment_assignment",
]
