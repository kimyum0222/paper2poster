"""Parse a safe, marked SVG plus a semantic template manifest."""

from __future__ import annotations

from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
from typing import Any
import xml.etree.ElementTree as ET

from .models import (
    ALLOWED_CONTENT_TYPES,
    PLACEMENT_MODES,
    PRIORITY_ORDER,
    PROTOCOL_VERSION,
    Box,
    Column,
    ContentPolicy,
    FigurePolicy,
    FlowGroup,
    HeightPolicy,
    ParsedTemplate,
    Slot,
    SurfacePolicy,
    TemplateProtocolError,
    TextBudget,
    TypographyPolicy,
    ValidationIssue,
)


PACKAGE_ROOT = Path(__file__).resolve().parent
MANIFEST_SCHEMA_PATH = PACKAGE_ROOT / "schemas" / "template-manifest.schema.json"
PARSED_SCHEMA_PATH = PACKAGE_ROOT / "schemas" / "svg-slot-template.schema.json"
RICH_MANIFEST_SCHEMA_PATH = (
    PACKAGE_ROOT / "schemas" / "template-manifest-rich.schema.json"
)
CAPACITY_MANIFEST_SCHEMA_PATH = (
    PACKAGE_ROOT / "schemas" / "template-manifest-capacity-v3.schema.json"
)
RICH_PARSED_SCHEMA_PATH = (
    PACKAGE_ROOT / "schemas" / "svg-slot-template-rich.schema.json"
)
BLUE_FAMILY_CONTRACT_SCHEMA_PATH = (
    PACKAGE_ROOT / "schemas" / "blue-v2-hierarchical-design-contract.schema.json"
)
SLOT_CAPACITY_POLICY_SCHEMA_PATH = (
    PACKAGE_ROOT / "schemas" / "slot-capacity-policy.schema.json"
)
SVG_NS = "http://www.w3.org/2000/svg"
NUMBER_PATTERN = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$")
SVG_LENGTH_PATTERN = re.compile(
    r"^([+-]?(?:\d+(?:\.\d*)?|\.\d+))(mm|cm|in|pt|px)?$"
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _json_schema_issues(
    value: dict[str, Any],
    schema_path: Path,
) -> list[ValidationIssue]:
    try:
        from jsonschema import Draft202012Validator
    except ImportError as exc:  # pragma: no cover - requirements contract
        raise RuntimeError("jsonschema is required") from exc
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    issues: list[ValidationIssue] = []
    for error in sorted(
        Draft202012Validator(schema).iter_errors(value),
        key=lambda item: list(item.absolute_path),
    ):
        path = "$" + "".join(
            f"[{part}]" if isinstance(part, int) else f".{part}"
            for part in error.absolute_path
        )
        issues.append(
            ValidationIssue("JSON_SCHEMA", path, error.message)
        )
    return issues


def _number(
    element: ET.Element,
    attribute: str,
    *,
    path: str,
    issues: list[ValidationIssue],
) -> float:
    raw = element.get(attribute)
    if raw is None or not NUMBER_PATTERN.match(raw.strip()):
        issues.append(
            ValidationIssue(
                "INVALID_SVG_GEOMETRY",
                f"{path}.@{attribute}",
                "geometry must be a unitless finite number",
            )
        )
        return 0.0
    value = float(raw)
    if not math.isfinite(value):
        issues.append(
            ValidationIssue(
                "INVALID_SVG_GEOMETRY",
                f"{path}.@{attribute}",
                "geometry must be finite",
            )
        )
        return 0.0
    return value


def _canvas_dimension(
    element: ET.Element,
    attribute: str,
    *,
    expected_unit: str,
    path: str,
    issues: list[ValidationIssue],
) -> float:
    raw = element.get(attribute)
    match = SVG_LENGTH_PATTERN.match(raw.strip()) if raw is not None else None
    if match is None:
        issues.append(
            ValidationIssue(
                "INVALID_SVG_CANVAS_DIMENSION",
                f"{path}.@{attribute}",
                "canvas dimensions must be finite numbers with an optional "
                "absolute SVG unit",
            )
        )
        return 0.0
    value = float(match.group(1))
    if not math.isfinite(value) or value <= 0:
        issues.append(
            ValidationIssue(
                "INVALID_SVG_CANVAS_DIMENSION",
                f"{path}.@{attribute}",
                "canvas dimensions must be positive and finite",
            )
        )
        return 0.0
    explicit_unit = match.group(2)
    if explicit_unit is not None and explicit_unit != expected_unit:
        issues.append(
            ValidationIssue(
                "SVG_CANVAS_UNIT_MISMATCH",
                f"{path}.@{attribute}",
                f"SVG unit {explicit_unit!r} does not match manifest unit "
                f"{expected_unit!r}",
            )
        )
    return value


def _box(
    element: ET.Element,
    *,
    path: str,
    issues: list[ValidationIssue],
) -> Box:
    value = Box(
        x=_number(element, "x", path=path, issues=issues),
        y=_number(element, "y", path=path, issues=issues),
        width=_number(element, "width", path=path, issues=issues),
        height=_number(element, "height", path=path, issues=issues),
    )
    if value.width <= 0 or value.height <= 0:
        issues.append(
            ValidationIssue(
                "INVALID_SVG_GEOMETRY",
                path,
                "width and height must be positive",
            )
        )
    return value


def _inside(inner: Box, outer: Box, tolerance: float = 0.01) -> bool:
    return (
        inner.x >= outer.x - tolerance
        and inner.y >= outer.y - tolerance
        and inner.right <= outer.right + tolerance
        and inner.bottom <= outer.bottom + tolerance
    )


def _slot_box(
    group: ET.Element,
    *,
    path: str,
    issues: list[ValidationIssue],
) -> tuple[ET.Element | None, Box]:
    marked = [
        child
        for child in group.iter()
        if child.get("data-p2p-slot-box") == "true"
    ]
    if len(marked) != 1:
        issues.append(
            ValidationIssue(
                "SLOT_BOX_COUNT",
                path,
                "each slot marker must contain exactly one "
                "data-p2p-slot-box='true' element",
            )
        )
        return None, Box(0, 0, 0, 0)
    element = marked[0]
    if element.tag != f"{{{SVG_NS}}}rect":
        issues.append(
            ValidationIssue(
                "SLOT_BOX_NOT_RECT",
                path,
                "the marked slot box must be an SVG rect",
            )
        )
    if group.get("transform") or element.get("transform"):
        issues.append(
            ValidationIssue(
                "MARKER_TRANSFORM_FORBIDDEN",
                path,
                "slot markers and their geometry rect cannot use transform",
            )
        )
    return element, _box(element, path=f"{path}.box", issues=issues)


def _load_svg(path: Path) -> ET.Element:
    raw = path.read_bytes()
    lowered = raw.lower()
    if b"<!doctype" in lowered or b"<!entity" in lowered:
        raise TemplateProtocolError(
            [
                ValidationIssue(
                    "UNSAFE_SVG",
                    "$.svg",
                    "DOCTYPE and entity declarations are forbidden",
                )
            ]
        )
    try:
        return ET.fromstring(raw)
    except ET.ParseError as exc:
        raise TemplateProtocolError(
            [ValidationIssue("INVALID_XML", "$.svg", str(exc))]
        ) from exc


def _svg_safety_issues(root: ET.Element) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    forbidden = {"script", "foreignObject", "iframe", "object"}
    for element in root.iter():
        local = element.tag.rsplit("}", 1)[-1]
        if local in forbidden:
            issues.append(
                ValidationIssue(
                    "UNSAFE_SVG_ELEMENT",
                    "$.svg",
                    f"SVG element {local!r} is forbidden",
                )
            )
        for name, value in element.attrib.items():
            attr = name.rsplit("}", 1)[-1].lower()
            if attr.startswith("on"):
                issues.append(
                    ValidationIssue(
                        "UNSAFE_SVG_ATTRIBUTE",
                        "$.svg",
                        f"event attribute {attr!r} is forbidden",
                    )
                )
            if attr == "href" and (
                value.startswith(("http:", "https:", "//", "file:"))
            ):
                issues.append(
                    ValidationIssue(
                        "EXTERNAL_SVG_REFERENCE",
                        "$.svg",
                        f"external reference {value!r} is forbidden",
                    )
                )
    return issues


def _manifest_slot_by_id(
    manifest: dict[str, Any],
) -> tuple[dict[str, dict[str, Any]], list[ValidationIssue]]:
    values = manifest.get("slots", [])
    ids = [value.get("id") for value in values if isinstance(value, dict)]
    issues = [
        ValidationIssue(
            "DUPLICATE_MANIFEST_SLOT_ID",
            "$.manifest.slots",
            f"duplicate slot id {slot_id!r}",
        )
        for slot_id, count in Counter(ids).items()
        if slot_id is not None and count > 1
    ]
    return {value["id"]: value for value in values if "id" in value}, issues


def parse_template(
    svg_path: str | Path,
    manifest_path: str | Path,
) -> ParsedTemplate:
    """Return one validated immutable template.

    Initial x/y/width/height and all visible styles come from SVG. Semantic
    flow policy, budgets, and min/max constraints come from the manifest.
    """
    resolved_svg = Path(svg_path).expanduser().resolve()
    resolved_manifest = Path(manifest_path).expanduser().resolve()
    try:
        manifest = json.loads(resolved_manifest.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise TemplateProtocolError(
            [ValidationIssue("MANIFEST_LOAD", "$.manifest", str(exc))]
        ) from exc

    manifest_schema_version = manifest.get("schema_version")
    manifest_schema_path = (
        CAPACITY_MANIFEST_SCHEMA_PATH if manifest_schema_version == "3.0.0"
        else RICH_MANIFEST_SCHEMA_PATH if manifest_schema_version == "1.5.0"
        else MANIFEST_SCHEMA_PATH
    )
    parsed_schema_path = (
        RICH_PARSED_SCHEMA_PATH
        if manifest_schema_version in {"1.5.0", "3.0.0"}
        else PARSED_SCHEMA_PATH
    )
    issues = _json_schema_issues(manifest, manifest_schema_path)
    if issues:
        raise TemplateProtocolError(issues)
    capacity_policy_record = manifest.get("slot_capacity_policy")
    capacity_policy = None
    if capacity_policy_record is not None:
        capacity_policy_path = (resolved_manifest.parent / capacity_policy_record["path"]).resolve()
        templates_root = resolved_manifest.parent.parent.resolve()
        try:
            capacity_policy_path.relative_to(templates_root)
        except ValueError:
            issues.append(ValidationIssue("CAPACITY_POLICY_PATH", "$.manifest.slot_capacity_policy.path", "Slot Capacity Policy must remain inside the template catalog"))
        else:
            try:
                capacity_policy = json.loads(capacity_policy_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                issues.append(ValidationIssue("CAPACITY_POLICY_LOAD", "$.manifest.slot_capacity_policy", str(exc)))
            else:
                if _sha256(capacity_policy_path) != capacity_policy_record["sha256"]:
                    issues.append(ValidationIssue("CAPACITY_POLICY_HASH", "$.manifest.slot_capacity_policy.sha256", "Slot Capacity Policy hash mismatch"))
                issues.extend(_json_schema_issues(capacity_policy, SLOT_CAPACITY_POLICY_SCHEMA_PATH))
                if capacity_policy.get("policy_id") != capacity_policy_record["policy_id"] or capacity_policy.get("policy_version") != capacity_policy_record["policy_version"]:
                    issues.append(ValidationIssue("CAPACITY_POLICY_VERSION", "$.manifest.slot_capacity_policy", "Manifest and Slot Capacity Policy identity differ"))
    if issues:
        raise TemplateProtocolError(issues)
    design_contract_record = manifest.get("blue_family_design_contract")
    design_contract = None
    design_contract_path = None
    if design_contract_record is not None:
        design_contract_path = (resolved_manifest.parent / design_contract_record["path"]).resolve()
        templates_root = resolved_manifest.parent.parent.resolve()
        design_contract_inside_catalog = True
        try:
            design_contract_path.relative_to(templates_root)
        except ValueError:
            design_contract_inside_catalog = False
            issues.append(ValidationIssue("DESIGN_CONTRACT_PATH", "$.manifest.blue_family_design_contract.path", "Blue-family design contract must remain inside the template catalog"))
        if design_contract_inside_catalog:
            try:
                design_contract = json.loads(design_contract_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                issues.append(ValidationIssue("DESIGN_CONTRACT_LOAD", "$.manifest.blue_family_design_contract", str(exc)))
            else:
                if _sha256(design_contract_path) != design_contract_record["sha256"]:
                    issues.append(ValidationIssue("DESIGN_CONTRACT_HASH", "$.manifest.blue_family_design_contract.sha256", "Blue-family design contract hash mismatch"))
                issues.extend(_json_schema_issues(design_contract, BLUE_FAMILY_CONTRACT_SCHEMA_PATH))
                if design_contract.get("contract_version") != design_contract_record["contract_version"]:
                    issues.append(ValidationIssue("DESIGN_CONTRACT_VERSION", "$.manifest.blue_family_design_contract.contract_version", "Manifest and blue-family contract versions differ"))
    if issues:
        raise TemplateProtocolError(issues)
    if manifest["protocol_version"] != PROTOCOL_VERSION:
        issues.append(
            ValidationIssue(
                "PROTOCOL_VERSION",
                "$.manifest.protocol_version",
                f"expected {PROTOCOL_VERSION}",
            )
        )

    try:
        root = _load_svg(resolved_svg)
    except OSError as exc:
        raise TemplateProtocolError(
            [ValidationIssue("SVG_LOAD", "$.svg", str(exc))]
        ) from exc
    issues.extend(_svg_safety_issues(root))
    if root.tag != f"{{{SVG_NS}}}svg":
        issues.append(
            ValidationIssue("SVG_ROOT", "$.svg", "root must be an SVG element")
        )
    svg_template_id = root.get("data-p2p-template-id")
    svg_template_version = root.get("data-p2p-template-version")
    svg_protocol_version = root.get("data-p2p-protocol-version")
    for svg_value, manifest_value, name in (
        (svg_template_id, manifest["template_id"], "template_id"),
        (svg_template_version, manifest["template_version"], "template_version"),
        (svg_protocol_version, manifest["protocol_version"], "protocol_version"),
    ):
        if svg_value != manifest_value:
            issues.append(
                ValidationIssue(
                    "SVG_MANIFEST_MISMATCH",
                    f"$.svg.@data-p2p-{name.replace('_', '-')}",
                    f"SVG value {svg_value!r} does not match manifest "
                    f"value {manifest_value!r}",
                )
            )

    canvas = Box(
        0,
        0,
        _canvas_dimension(
            root,
            "width",
            expected_unit=manifest["canvas"]["unit"],
            path="$.svg",
            issues=issues,
        ),
        _canvas_dimension(
            root,
            "height",
            expected_unit=manifest["canvas"]["unit"],
            path="$.svg",
            issues=issues,
        ),
    )
    view_box = root.get("viewBox", "").split()
    if len(view_box) != 4:
        issues.append(
            ValidationIssue(
                "SVG_VIEWBOX",
                "$.svg.@viewBox",
                "viewBox must contain four unitless numbers",
            )
        )
    else:
        try:
            parsed_view_box = tuple(float(value) for value in view_box)
        except ValueError:
            parsed_view_box = ()
        if parsed_view_box != (0.0, 0.0, canvas.width, canvas.height):
            issues.append(
                ValidationIssue(
                    "SVG_VIEWBOX",
                    "$.svg.@viewBox",
                    "viewBox must be 0 0 width height",
                )
            )

    column_elements = [
        element
        for element in root.iter()
        if element.get("data-p2p-column-id") is not None
        and element.get("data-p2p-column-box") == "true"
    ]
    column_ids = [
        element.get("data-p2p-column-id") for element in column_elements
    ]
    for duplicate, count in Counter(column_ids).items():
        if duplicate is not None and count > 1:
            issues.append(
                ValidationIssue(
                    "DUPLICATE_COLUMN_ID",
                    "$.svg",
                    f"duplicate column id {duplicate!r}",
                )
            )
    columns = tuple(
        Column(
            id=str(element.get("data-p2p-column-id")),
            box=_box(
                element,
                path=f"$.svg.columns[{index}]",
                issues=issues,
            ),
        )
        for index, element in enumerate(column_elements)
    )
    column_by_id = {column.id: column for column in columns}

    flow_elements = [
        element
        for element in root.iter()
        if element.get("data-p2p-flow-group-id") is not None
        and element.get("data-p2p-flow-group-box") == "true"
    ]
    flow_boxes: dict[str, Box] = {}
    for index, element in enumerate(flow_elements):
        group_id = str(element.get("data-p2p-flow-group-id"))
        if group_id in flow_boxes:
            issues.append(
                ValidationIssue(
                    "DUPLICATE_FLOW_GROUP_ID",
                    "$.svg",
                    f"duplicate flow group id {group_id!r}",
                )
            )
            continue
        flow_boxes[group_id] = _box(
            element,
            path=f"$.svg.flow_groups[{index}]",
            issues=issues,
        )

    marked_slot_groups = [
        element
        for element in root.iter()
        if element.get("data-p2p-slot") == "true"
    ]
    svg_slot_ids = [group.get("data-p2p-slot-id") for group in marked_slot_groups]
    for index, slot_id in enumerate(svg_slot_ids):
        if not slot_id:
            issues.append(
                ValidationIssue(
                    "MISSING_SLOT_ID",
                    f"$.svg.slots[{index}]",
                    "data-p2p-slot-id is required",
                )
            )
    for duplicate, count in Counter(svg_slot_ids).items():
        if duplicate is not None and count > 1:
            issues.append(
                ValidationIssue(
                    "DUPLICATE_SLOT_ID",
                    "$.svg.slots",
                    f"duplicate slot id {duplicate!r}",
                )
            )

    manifest_slot_by_id, duplicate_issues = _manifest_slot_by_id(manifest)
    issues.extend(duplicate_issues)
    actual_svg_ids = {value for value in svg_slot_ids if value}
    manifest_ids = set(manifest_slot_by_id)
    if actual_svg_ids != manifest_ids:
        issues.append(
            ValidationIssue(
                "SLOT_SET_MISMATCH",
                "$.manifest.slots",
                "SVG and manifest slot ids differ",
                context={
                    "svg_only": sorted(actual_svg_ids - manifest_ids),
                    "manifest_only": sorted(manifest_ids - actual_svg_ids),
                },
            )
        )

    svg_slots: dict[str, tuple[ET.Element, ET.Element | None, Box]] = {}
    for index, group in enumerate(marked_slot_groups):
        slot_id = group.get("data-p2p-slot-id")
        box_element, box = _slot_box(
            group,
            path=f"$.svg.slots[{index}]",
            issues=issues,
        )
        if slot_id and slot_id not in svg_slots:
            svg_slots[slot_id] = (group, box_element, box)

    slots: list[Slot] = []
    surface_policy = SurfacePolicy(**manifest["surface_policy"])
    content_policy = ContentPolicy(**manifest["content_policy"])
    typography_policy = TypographyPolicy(**manifest["typography"])
    if (
        content_policy.require_exact_module3_text
        and content_policy.allow_compression
    ):
        issues.append(
            ValidationIssue(
                "CONTENT_POLICY_CONFLICT",
                "$.manifest.content_policy",
                "exact Module 3 text and compression cannot both be enabled",
            )
        )
    if (
        typography_policy.header_author_min_size_pt
        > typography_policy.header_author_max_size_pt
    ):
        issues.append(
            ValidationIssue(
                "HEADER_AUTHOR_SIZE_RANGE",
                "$.manifest.typography",
                "header author min size cannot exceed max size",
            )
        )
    for index, slot_value in enumerate(manifest["slots"]):
        slot_id = slot_value["id"]
        if slot_id not in svg_slots:
            continue
        group, box_element, box = svg_slots[slot_id]
        placement = slot_value["placement"]
        svg_placement = group.get("data-p2p-placement")
        if svg_placement != placement:
            issues.append(
                ValidationIssue(
                    "SVG_MANIFEST_MISMATCH",
                    f"$.svg.slots[{slot_id}].@data-p2p-placement",
                    f"expected {placement!r}, got {svg_placement!r}",
                )
            )
        column_id = slot_value.get("column_id")
        flow_group_id = slot_value.get("flow_group_id")
        if placement not in PLACEMENT_MODES:
            issues.append(
                ValidationIssue(
                    "INVALID_PLACEMENT",
                    f"$.manifest.slots[{index}].placement",
                    f"unsupported placement {placement!r}",
                )
            )
        if placement == "flow":
            if column_id not in column_by_id:
                issues.append(
                    ValidationIssue(
                        "INVALID_COLUMN",
                        f"$.manifest.slots[{index}].column_id",
                        f"unknown column {column_id!r}",
                    )
                )
            if box_element is not None:
                fill = box_element.get("fill", "").strip().lower()
                opacity = box_element.get("fill-opacity", "1").strip()
                overall_opacity = box_element.get("opacity", "1").strip()
                if (
                    fill != surface_policy.content_slot_fill
                    or box_element.get("style") is not None
                ):
                    issues.append(
                        ValidationIssue(
                            "CONTENT_SURFACE_NOT_WHITE",
                            f"$.svg.slots[{slot_id}].box",
                            "flow slot surface must use the manifest's "
                            "opaque white fill directly on its slot box",
                            context={
                                "expected_fill": (
                                    surface_policy.content_slot_fill
                                ),
                                "actual_fill": fill,
                            },
                        )
                    )
                if surface_policy.require_opaque_content_surface:
                    try:
                        is_opaque = (
                            float(opacity) == 1.0
                            and float(overall_opacity) == 1.0
                        )
                    except ValueError:
                        is_opaque = False
                    if not is_opaque:
                        issues.append(
                            ValidationIssue(
                                "CONTENT_SURFACE_NOT_OPAQUE",
                                f"$.svg.slots[{slot_id}].box",
                                "flow slot white surface must be fully opaque",
                            )
                        )
            if flow_group_id not in flow_boxes:
                issues.append(
                    ValidationIssue(
                        "INVALID_FLOW_GROUP",
                        f"$.manifest.slots[{index}].flow_group_id",
                        f"unknown flow group {flow_group_id!r}",
                    )
                )
        allowed_content = frozenset(slot_value["allowed_content"])
        unknown_content = allowed_content - ALLOWED_CONTENT_TYPES
        if unknown_content:
            issues.append(
                ValidationIssue(
                    "INVALID_ALLOWED_CONTENT",
                    f"$.manifest.slots[{index}].allowed_content",
                    f"unsupported content types: {sorted(unknown_content)}",
                )
            )
        min_height = float(slot_value["height"]["min_height"])
        max_height = float(slot_value["height"]["max_height"])
        if min_height > max_height:
            issues.append(
                ValidationIssue(
                    "HEIGHT_RANGE",
                    f"$.manifest.slots[{index}].height",
                    "min_height cannot exceed max_height",
                )
            )
        budget = slot_value["text_budget"]
        if not (
            budget["min_words"]
            <= budget["target_words"]
            <= budget["max_words"]
        ):
            issues.append(
                ValidationIssue(
                    "WORD_BUDGET_RANGE",
                    f"$.manifest.slots[{index}].text_budget",
                    "word budget must satisfy min <= target <= max",
                )
            )
        allowed_roles = set(slot_value.get("allowed_content_roles", ()))
        preferred_roles = set(slot_value.get("preferred_content_roles", ()))
        if not preferred_roles <= allowed_roles:
            issues.append(
                ValidationIssue(
                    "PREFERRED_ROLE_NOT_ALLOWED",
                    f"$.manifest.slots[{index}].preferred_content_roles",
                    "preferred content roles must be allowed by the Slot",
                )
            )
        requirement_policy = slot_value.get(
            "requirement_policy",
            "required" if budget["required"] else "optional",
        )
        if (requirement_policy == "required") != bool(budget["required"]):
            issues.append(
                ValidationIssue(
                    "REQUIREMENT_BUDGET_MISMATCH",
                    f"$.manifest.slots[{index}]",
                    "required policy and text_budget.required must agree",
                )
            )
        if (
            slot_value.get("collapse_when_empty", False)
            and requirement_policy == "required"
        ):
            issues.append(
                ValidationIssue(
                    "REQUIRED_SLOT_COLLAPSIBLE",
                    f"$.manifest.slots[{index}].collapse_when_empty",
                    "a required Slot cannot collapse when empty",
                )
            )
        figure = slot_value["figure"]
        if figure["min_readable_height"] > figure["max_height"]:
            issues.append(
                ValidationIssue(
                    "FIGURE_HEIGHT_RANGE",
                    f"$.manifest.slots[{index}].figure",
                    "min_readable_height cannot exceed max_height",
                )
            )
        if not min_height <= box.height <= max_height:
            issues.append(
                ValidationIssue(
                    "BASE_HEIGHT_RANGE",
                    f"$.svg.slots[{slot_id}].box.height",
                    "SVG base height must be within manifest min/max height",
                )
            )
        slots.append(
            Slot(
                id=slot_id,
                placement=placement,
                initial_box=box,
                column_id=column_id,
                flow_group_id=flow_group_id,
                order=slot_value.get("order"),
                span=int(slot_value["span"]),
                priority=slot_value["priority"],
                allowed_content=allowed_content,
                allowed_content_roles=frozenset(
                    slot_value.get("allowed_content_roles", ())
                ),
                preferred_content_roles=tuple(
                    slot_value.get("preferred_content_roles", ())
                ),
                requirement_policy=slot_value.get(
                    "requirement_policy",
                    "required" if budget["required"] else "optional",
                ),
                collapse_when_empty=bool(
                    slot_value.get("collapse_when_empty", False)
                ),
                empty_height=float(
                    slot_value.get("empty_height", min_height)
                ),
                max_visuals=int(slot_value.get("max_visuals", 1)),
                budget=TextBudget(**slot_value["text_budget"]),
                height_policy=HeightPolicy(**slot_value["height"]),
                height_policy_v2=slot_value.get("height_v2"),
                figure_policy=FigurePolicy(**slot_value["figure"]),
                padding=float(slot_value["padding"]),
                internal_gap=float(slot_value["internal_gap"]),
                svg_element_id=group.get("id", slot_id),
            )
        )

    flow_groups: list[FlowGroup] = []
    slot_by_id = {slot.id: slot for slot in slots}
    for index, value in enumerate(manifest["flow_groups"]):
        group_id = value["id"]
        column_id = value["column_id"]
        box = flow_boxes.get(group_id)
        if box is None:
            continue
        if column_id not in column_by_id:
            issues.append(
                ValidationIssue(
                    "INVALID_COLUMN",
                    f"$.manifest.flow_groups[{index}].column_id",
                    f"unknown column {column_id!r}",
                )
            )
        elif not _inside(box, column_by_id[column_id].box):
            issues.append(
                ValidationIssue(
                    "FLOW_GROUP_OUT_OF_COLUMN",
                    f"$.svg.flow_groups[{group_id}]",
                    "flow group bbox must be inside its declared column",
                )
            )
        slot_ids = tuple(value["slot_ids"])
        expected = tuple(
            slot.id
            for slot in sorted(
                (
                    slot
                    for slot in slots
                    if slot.flow_group_id == group_id
                ),
                key=lambda slot: (
                    slot.order if slot.order is not None else 10**9
                ),
            )
        )
        if slot_ids != expected:
            issues.append(
                ValidationIssue(
                    "FLOW_ORDER_CONFLICT",
                    f"$.manifest.flow_groups[{index}].slot_ids",
                    f"declared order {slot_ids!r} differs from slot order "
                    f"{expected!r}",
                )
            )
        svg_order = tuple(
            slot.id
            for slot in sorted(
                (slot_by_id[slot_id] for slot_id in slot_ids if slot_id in slot_by_id),
                key=lambda slot: slot.initial_box.y,
            )
        )
        if svg_order != slot_ids:
            issues.append(
                ValidationIssue(
                    "FLOW_ORDER_CONFLICT",
                    f"$.svg.flow_groups[{group_id}]",
                    f"SVG y order {svg_order!r} differs from manifest "
                    f"order {slot_ids!r}",
                )
            )
        gap = float(value["gap"])
        min_gap = float(value["min_gap"])
        max_gap = float(value["max_gap"])
        if not min_gap <= gap <= max_gap:
            issues.append(
                ValidationIssue(
                    "GAP_RANGE",
                    f"$.manifest.flow_groups[{index}]",
                    "gap must be within min_gap and max_gap",
                )
            )
        flow_groups.append(
            FlowGroup(
                id=group_id,
                column_id=column_id,
                box=box,
                slot_ids=slot_ids,
                gap=gap,
                min_gap=min_gap,
                max_gap=max_gap,
            )
        )

    for slot in slots:
        if slot.placement == "flow":
            group_box = flow_boxes.get(slot.flow_group_id or "")
            if group_box and not _inside(slot.initial_box, group_box):
                issues.append(
                    ValidationIssue(
                        "SLOT_OUT_OF_FLOW_GROUP",
                        f"$.svg.slots[{slot.id}]",
                        "initial slot bbox must be inside its flow group",
                    )
                )
        elif not _inside(slot.initial_box, canvas):
            issues.append(
                ValidationIssue(
                    "SLOT_OUT_OF_CANVAS",
                    f"$.svg.slots[{slot.id}]",
                    "anchored slot bbox must be inside the canvas",
                )
            )
        if slot.priority not in PRIORITY_ORDER:
            issues.append(
                ValidationIssue(
                    "INVALID_PRIORITY",
                    f"$.manifest.slots[{slot.id}].priority",
                    f"unsupported priority {slot.priority!r}",
                )
            )

    if issues:
        raise TemplateProtocolError(issues)
    parsed = ParsedTemplate(
        manifest_schema_version=str(manifest_schema_version),
        template_id=manifest["template_id"],
        template_version=manifest["template_version"],
        canvas=canvas,
        unit=manifest["canvas"]["unit"],
        columns=columns,
        flow_groups=tuple(flow_groups),
        slots=tuple(slots),
        surface_policy=surface_policy,
        content_policy=content_policy,
        typography_policy=typography_policy,
        hierarchical_capabilities=manifest.get("hierarchical_capabilities"),
        hierarchical_geometry=(design_contract or {}).get("hierarchical_geometry", manifest.get("hierarchical_geometry")),
        design_tokens=(design_contract or {}).get("design_tokens", manifest.get("design_tokens")),
        blue_family_design_contract=(
            {
                **design_contract_record,
                "artifact_type": design_contract["artifact_type"],
                "schema_version": design_contract["schema_version"],
                "template_family": design_contract["template_family"],
            }
            if design_contract_record is not None and design_contract is not None
            else None
        ),
        slot_capacity_policy=(
            {
                **capacity_policy,
                "source": {
                    "path": capacity_policy_record["path"],
                    "sha256": capacity_policy_record["sha256"]
                }
            }
            if capacity_policy_record is not None and capacity_policy is not None
            else None
        ),
        svg_path=resolved_svg,
        manifest_path=resolved_manifest,
        svg_sha256=_sha256(resolved_svg),
        manifest_sha256=_sha256(resolved_manifest),
    )
    output_issues = _json_schema_issues(parsed.as_dict(), parsed_schema_path)
    if output_issues:
        raise TemplateProtocolError(output_issues)
    return parsed
