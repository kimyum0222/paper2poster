"""Deterministic contracts for Module 5 Visual Critic.

No visual or language model is called here.  This module only prepares a
grounded inspection context, validates Agent-authored JSON, locks source
hashes, and builds/validates the final artifact.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

from PIL import Image, UnidentifiedImageError

from module3.common import (
    file_sha256,
    json_text,
    load_json_object,
    validation_errors,
    write_json_atomic,
    write_text_atomic,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODULE5_ROOT = Path(__file__).resolve().parent
DEFAULT_SCHEMA = MODULE5_ROOT / "schemas" / "visual-critique.schema.json"
DEFAULT_REPORT_SCHEMA = (
    MODULE5_ROOT / "schemas" / "visual-critique-validation-report.schema.json"
)
DEFAULT_ACTION_CATALOG = MODULE5_ROOT / "action_catalog.json"
DEFAULT_PROMPT = MODULE5_ROOT / "prompts" / "visual_critic.md"
SCHEMA_VERSION = "1.0.0"
VALIDATOR_VERSION = "1.0.0"
CRITIC_RESPONSE_DEFINITION = "criticResponse"

CATEGORIES = (
    "visual_hierarchy",
    "reading_flow",
    "information_density",
    "spatial_balance",
    "typography_readability",
    "figure_usage",
    "result_salience",
    "professional_appearance",
)
SEVERITIES = ("critical", "high", "medium", "low")
SEVERITY_RANK = {name: index for index, name in enumerate(SEVERITIES)}
CATEGORY_RANK = {name: index for index, name in enumerate(CATEGORIES)}
CHECK_NAMES = (
    "schema",
    "input_bundle",
    "document_identity",
    "references",
    "routing",
    "boundaries",
    "ordering",
    "consistency",
)
ROUTES = (
    "module3.narrative",
    "module3.content",
    "module3.spec",
    "module4.layout",
    "module4.typography",
    "module4.renderer",
    "module4.validator",
)
ACTION_CAPABILITIES = (
    "upstream_regeneration_required",
    "developer_change_required",
)
ISSUE_CATEGORY_PREFIX = {
    "HIERARCHY_": "visual_hierarchy",
    "FLOW_": "reading_flow",
    "DENSITY_": "information_density",
    "BALANCE_": "spatial_balance",
    "TYPE_": "typography_readability",
    "FIGURE_": "figure_usage",
    "RESULT_": "result_salience",
    "PROFESSIONAL_": "professional_appearance",
}
SOURCE_ROLES = (
    "poster_spec",
    "poster_content",
    "layout",
    "text_layout",
    "render_manifest",
    "render_report",
)
INPUT_SCHEMAS = {
    "poster_spec": PROJECT_ROOT / "module3/schemas/poster-spec.schema.json",
    "poster_content": PROJECT_ROOT / "module3/schemas/poster-content.schema.json",
    "layout": PROJECT_ROOT / "module4/schemas/layout.schema.json",
    "text_layout": PROJECT_ROOT / "module4/schemas/text-layout.schema.json",
    "render_manifest": PROJECT_ROOT
    / "module4/schemas/render-manifest.schema.json",
    "render_report": PROJECT_ROOT / "module4/schemas/render-report.schema.json",
}
ARTIFACT_TYPES = {
    "poster_spec": "paper2poster.poster_spec",
    "poster_content": "paper2poster.poster_content",
    "layout": "paper2poster.layout",
    "text_layout": "paper2poster.text_layout",
    "render_manifest": "paper2poster.render_manifest",
    "render_report": "paper2poster.render_report",
}

_FORBIDDEN_TAG = re.compile(
    r"<\s*/?\s*(?:svg|xml|html|style|script|path|g|rect|circle|div|span)\b",
    re.IGNORECASE,
)
_FORBIDDEN_PATCH = re.compile(
    r"(?:\b(?:x|y|width|height|viewbox|transform|path\s+d)\s*[:=]"
    r"|\b(?:fill|stroke|font-size|font-family|margin|padding|position)\s*:"
    r"|(?:^|\s)/(?:x|y|width|height)\b"
    r"|\b(?:add|remove|replace)\s+operation\b)",
    re.IGNORECASE,
)
_FORBIDDEN_CONTENT_PROPOSAL = re.compile(
    r"(?:\b(?:add|create|invent|fabricate|generate|introduce|replace\s+with)"
    r"\b.{0,64}\b(?:new\s+)?(?:result|number|metric|author|affiliation|"
    r"institution|figure|table|image|asset|logo|experiment|claim|title|"
    r"caption|copy|text|paragraph)\b"
    r"|(?:新增|添加|编造|捏造|生成|引入|替换).{0,32}"
    r"(?:结果|数字|指标|作者|单位|机构|图片|图表|视觉资产|实验|结论|"
    r"标题|图注|文字|段落))",
    re.IGNORECASE,
)
_SCIENTIFIC_JUDGMENT = re.compile(
    r"(?:scientifically\s+(?:correct|incorrect|valid|invalid)|"
    r"(?:claim|conclusion|result|evidence)\s+(?:is|seems|appears)\s+"
    r"(?:true|false|correct|incorrect|accurate|inaccurate|valid|invalid)|"
    r"(?:科学|结论|结果|证据).{0,12}(?:正确|错误|真实|虚假|有效|无效))",
    re.IGNORECASE,
)
_VAGUE_RECOMMENDATION = re.compile(
    r"(?:make\s+it\s+(?:more\s+)?beautiful|make\s+it\s+better|"
    r"improve\s+(?:the\s+)?(?:visuals?|design)\s*$|更美观|更好看|优化一下)",
    re.IGNORECASE,
)
_NUMBER = re.compile(r"(?<![\w.-])[-+]?(?:\d+(?:\.\d+)?|\.\d+)%?(?![\w.-])")


class Module5Error(RuntimeError):
    """Raised when Module 5 cannot safely prepare, save, or validate."""

    def __init__(
        self,
        message: str,
        *,
        issues: Iterable[Mapping[str, Any]] = (),
    ) -> None:
        super().__init__(message)
        self.issues = tuple(dict(issue) for issue in issues)


@dataclass(frozen=True)
class BundlePaths:
    preview: Path
    poster_spec: Path
    poster_content: Path
    layout: Path
    text_layout: Path
    render_manifest: Path
    render_report: Path

    @classmethod
    def create(
        cls,
        *,
        preview: str | Path,
        poster_spec: str | Path,
        poster_content: str | Path,
        layout: str | Path,
        text_layout: str | Path,
        render_manifest: str | Path,
        render_report: str | Path,
    ) -> "BundlePaths":
        return cls(
            **{
                name: Path(value).expanduser().resolve()
                for name, value in locals().items()
                if name != "cls"
            }
        )


@dataclass
class Bundle:
    paths: BundlePaths
    documents: dict[str, dict[str, Any]]
    hashes: dict[str, str]
    preview: dict[str, Any]
    document_id: str
    template: dict[str, str]
    references: dict[str, Any]
    input_bundle_sha256: str


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def critique_schema(path: str | Path = DEFAULT_SCHEMA) -> dict[str, Any]:
    return load_json_object(path)


def report_schema(path: str | Path = DEFAULT_REPORT_SCHEMA) -> dict[str, Any]:
    return load_json_object(path)


def _definition_schema(
    schema: dict[str, Any],
    definition: str,
) -> dict[str, Any]:
    definitions = schema.get("$defs", {})
    required: set[str] = {definition}

    def collect(value: Any) -> None:
        if isinstance(value, Mapping):
            ref = value.get("$ref")
            if isinstance(ref, str) and ref.startswith("#/$defs/"):
                name = ref.removeprefix("#/$defs/")
                if name not in definitions:
                    raise Module5Error(f"Unknown schema reference {ref}")
                if name not in required:
                    required.add(name)
                    collect(definitions[name])
            for child in value.values():
                collect(child)
        elif isinstance(value, list):
            for child in value:
                collect(child)

    if definition not in definitions:
        raise Module5Error(f"Schema does not define {definition!r}")
    collect(definitions[definition])
    return {
        "$schema": schema["$schema"],
        "$defs": {name: definitions[name] for name in sorted(required)},
        "$ref": f"#/$defs/{definition}",
    }


def critic_response_schema() -> dict[str, Any]:
    return _definition_schema(critique_schema(), CRITIC_RESPONSE_DEFINITION)


def load_action_catalog() -> dict[str, Any]:
    catalog = load_json_object(DEFAULT_ACTION_CATALOG)
    if catalog.get("schema_version") != SCHEMA_VERSION:
        raise Module5Error("Action catalog schema_version must be 1.0.0")
    actions = catalog.get("actions")
    if not isinstance(actions, list) or not actions:
        raise Module5Error("Action catalog must contain a non-empty actions list")
    names: set[str] = set()
    for index, action in enumerate(actions):
        if not isinstance(action, Mapping):
            raise Module5Error(f"Action catalog entry {index} is not an object")
        if set(action) != {"action", "route_to", "execution_class"}:
            raise Module5Error(f"Action catalog entry {index} has unknown/missing fields")
        name = action.get("action")
        if not isinstance(name, str) or name in names:
            raise Module5Error(f"Action catalog entry {index} has invalid/duplicate action")
        if action.get("route_to") not in ROUTES:
            raise Module5Error(f"Action catalog entry {index} has an illegal route")
        if action.get("execution_class") not in ACTION_CAPABILITIES:
            raise Module5Error(
                f"Action catalog entry {index} has an illegal execution class"
            )
        names.add(name)
    schema_actions = set(
        critique_schema()["$defs"]["recommendedAction"]["enum"]
    )
    if names != schema_actions:
        raise Module5Error("Action catalog and visual critique Schema disagree")
    return catalog


def _problem(
    code: str,
    check: str,
    path: str,
    message: str,
    *,
    severity: str = "error",
) -> dict[str, str]:
    return {
        "code": code,
        "severity": severity,
        "check": check,
        "path": path,
        "message": message,
    }


def _raise_problems(label: str, problems: list[dict[str, str]]) -> None:
    if not problems:
        return
    detail = "\n".join(
        f"- {item['code']} {item['path']}: {item['message']}"
        for item in problems[:30]
    )
    if len(problems) > 30:
        detail += f"\n- ... {len(problems) - 30} more issue(s)"
    raise Module5Error(f"{label}:\n{detail}", issues=problems)


def _inspect_preview(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise Module5Error(
            f"Missing preview PNG: {path}",
            issues=[
                _problem(
                    "INPUT_ARTIFACT_MISSING",
                    "input_bundle",
                    "$.source.preview",
                    f"File does not exist: {path}",
                )
            ],
        )
    try:
        with path.open("rb") as handle:
            if handle.read(8) != b"\x89PNG\r\n\x1a\n":
                raise Module5Error(
                    "preview.png does not have a PNG signature",
                    issues=[
                        _problem(
                            "PREVIEW_FORMAT_INVALID",
                            "input_bundle",
                            "$.source.preview",
                            "Expected an eight-byte PNG signature",
                        )
                    ],
                )
        with Image.open(path) as image:
            image.load()
            if image.format != "PNG" or image.width < 1 or image.height < 1:
                raise Module5Error("preview.png is not a valid non-empty PNG")
            return {
                "path": path.name,
                "sha256": file_sha256(path),
                "format": "PNG",
                "width_px": image.width,
                "height_px": image.height,
                "color_mode": image.mode,
            }
    except (OSError, UnidentifiedImageError) as exc:
        raise Module5Error(
            f"Cannot decode preview PNG: {exc}",
            issues=[
                _problem(
                    "PREVIEW_FORMAT_INVALID",
                    "input_bundle",
                    "$.source.preview",
                    "Pillow could not decode the complete PNG",
                )
            ],
        ) from exc


def _expect_equal(
    problems: list[dict[str, str]],
    actual: Any,
    expected: Any,
    *,
    code: str,
    path: str,
    label: str,
    check: str = "input_bundle",
) -> None:
    if actual != expected:
        problems.append(
            _problem(
                code,
                check,
                path,
                f"{label}: expected {expected!r}, got {actual!r}",
            )
        )


def _unique_map(
    values: list[Mapping[str, Any]],
    key: str,
    *,
    label: str,
    problems: list[dict[str, str]],
) -> dict[str, Mapping[str, Any]]:
    result: dict[str, Mapping[str, Any]] = {}
    for index, value in enumerate(values):
        identifier = value.get(key)
        if not isinstance(identifier, str):
            continue
        if identifier in result:
            problems.append(
                _problem(
                    "INPUT_REFERENCE_DUPLICATE",
                    "input_bundle",
                    f"$.{label}[{index}].{key}",
                    f"Duplicate identifier {identifier!r}",
                )
            )
        result[identifier] = value
    return result


def _build_reference_catalog(
    documents: Mapping[str, Mapping[str, Any]],
    problems: list[dict[str, str]],
) -> dict[str, Any]:
    content = documents["poster_content"]
    spec = documents["poster_spec"]
    layout = documents["layout"]
    text_layout = documents["text_layout"]
    manifest = documents["render_manifest"]

    content_sections = _unique_map(
        content.get("sections", []), "id", label="poster_content.sections", problems=problems
    )
    spec_sections = _unique_map(
        spec.get("layout", {}).get("sections", []),
        "id",
        label="poster_spec.layout.sections",
        problems=problems,
    )
    layout_sections = _unique_map(
        layout.get("sections", []), "id", label="layout.sections", problems=problems
    )
    section_ids = set(content_sections)
    _expect_equal(
        problems,
        set(spec_sections),
        section_ids,
        code="INPUT_REFERENCE_SET_MISMATCH",
        path="$.poster_spec.layout.sections",
        label="Spec section IDs must equal content section IDs",
    )
    _expect_equal(
        problems,
        set(layout_sections),
        section_ids,
        code="INPUT_REFERENCE_SET_MISMATCH",
        path="$.layout.sections",
        label="Layout section IDs must equal content section IDs",
    )

    content_blocks: dict[str, Mapping[str, Any]] = {}
    component_section: dict[tuple[str, str], str | None] = {}
    for section_id, section in content_sections.items():
        component_section[("section", section_id)] = section_id
        for block in section.get("content_blocks", []):
            block_id = block.get("block_id")
            if isinstance(block_id, str):
                if block_id in content_blocks:
                    problems.append(
                        _problem(
                            "INPUT_REFERENCE_DUPLICATE",
                            "input_bundle",
                            "$.poster_content.sections",
                            f"Duplicate content block {block_id!r}",
                        )
                    )
                content_blocks[block_id] = block
                component_section[("content_block", block_id)] = section_id

    spec_visuals = _unique_map(
        spec.get("visual_elements", []),
        "source_id",
        label="poster_spec.visual_elements",
        problems=problems,
    )
    layout_visuals = _unique_map(
        layout.get("visual_elements", []),
        "source_id",
        label="layout.visual_elements",
        problems=problems,
    )
    manifest_visuals = _unique_map(
        manifest.get("visuals", []),
        "source_id",
        label="render_manifest.visuals",
        problems=problems,
    )
    visual_ids = set(spec_visuals)
    for label, values in (
        ("layout.visual_elements", set(layout_visuals)),
        ("render_manifest.visuals", set(manifest_visuals)),
    ):
        _expect_equal(
            problems,
            values,
            visual_ids,
            code="INPUT_REFERENCE_SET_MISMATCH",
            path=f"$.{label}",
            label="Visual IDs must match poster_spec",
        )
    for visual_id in visual_ids:
        section_id = spec_visuals[visual_id].get("section_id")
        component_section[("visual", visual_id)] = (
            section_id if isinstance(section_id, str) else None
        )
        if section_id not in section_ids:
            problems.append(
                _problem(
                    "INPUT_REFERENCE_UNKNOWN",
                    "input_bundle",
                    f"$.poster_spec.visual_elements[{visual_id}]",
                    f"Visual cites unknown section {section_id!r}",
                )
            )
        for label, item in (
            ("layout", layout_visuals.get(visual_id, {})),
            ("render_manifest", manifest_visuals.get(visual_id, {})),
        ):
            _expect_equal(
                problems,
                item.get("section_id"),
                section_id,
                code="INPUT_REFERENCE_RELATION_MISMATCH",
                path=f"$.{label}.visuals[{visual_id}].section_id",
                label="Visual section relationship",
            )

    layout_text_regions = _unique_map(
        layout.get("text_regions", []),
        "id",
        label="layout.text_regions",
        problems=problems,
    )
    for identifier, item in layout_text_regions.items():
        section_id = item.get("section_id")
        component_section[("layout_text_region", identifier)] = (
            section_id if isinstance(section_id, str) else None
        )

    text_blocks = _unique_map(
        text_layout.get("text_blocks", []),
        "id",
        label="text_layout.text_blocks",
        problems=problems,
    )
    manifest_texts = _unique_map(
        manifest.get("texts", []),
        "text_block_id",
        label="render_manifest.texts",
        problems=problems,
    )
    _expect_equal(
        problems,
        set(manifest_texts),
        set(text_blocks),
        code="INPUT_REFERENCE_SET_MISMATCH",
        path="$.render_manifest.texts",
        label="Manifest text block IDs must equal text_layout IDs",
    )
    for identifier, item in text_blocks.items():
        section_id = item.get("section_id")
        component_section[("text_block", identifier)] = (
            section_id if isinstance(section_id, str) else None
        )
        if section_id not in section_ids:
            problems.append(
                _problem(
                    "INPUT_REFERENCE_UNKNOWN",
                    "input_bundle",
                    f"$.text_layout.text_blocks[{identifier}].section_id",
                    f"Text block cites unknown section {section_id!r}",
                )
            )
        region_id = item.get("region_id")
        if region_id not in layout_text_regions:
            problems.append(
                _problem(
                    "INPUT_REFERENCE_UNKNOWN",
                    "input_bundle",
                    f"$.text_layout.text_blocks[{identifier}].region_id",
                    f"Text block cites unknown layout text region {region_id!r}",
                )
            )
        content_block_id = item.get("content_block_id")
        if content_block_id is not None and content_block_id not in content_blocks:
            problems.append(
                _problem(
                    "INPUT_REFERENCE_UNKNOWN",
                    "input_bundle",
                    f"$.text_layout.text_blocks[{identifier}].content_block_id",
                    f"Text block cites unknown content block {content_block_id!r}",
                )
            )
        manifest_item = manifest_texts.get(identifier, {})
        for field in ("section_id", "region_id", "content_block_id", "content_kind"):
            _expect_equal(
                problems,
                manifest_item.get(field),
                item.get(field),
                code="INPUT_REFERENCE_RELATION_MISMATCH",
                path=f"$.render_manifest.texts[{identifier}].{field}",
                label="Manifest/text-layout relationship",
            )

    regions = _unique_map(
        layout.get("regions", []), "id", label="layout.regions", problems=problems
    )
    for identifier in regions:
        component_section[("template_region", identifier)] = None

    header_blocks: dict[str, Mapping[str, Any]] = {}
    for block in manifest.get("header", {}).get("blocks", []):
        identifier = block.get("block_type")
        if isinstance(identifier, str):
            if identifier in header_blocks:
                problems.append(
                    _problem(
                        "INPUT_REFERENCE_DUPLICATE",
                        "input_bundle",
                        "$.render_manifest.header.blocks",
                        f"Duplicate header component {identifier!r}",
                    )
                )
            header_blocks[identifier] = block
            component_section[("header_block", identifier)] = None

    manifest_elements: set[str] = set()
    element_owners: dict[str, tuple[str, str]] = {}
    for identifier, item in manifest_texts.items():
        element = item.get("svg_element_id")
        if isinstance(element, str):
            if element in manifest_elements:
                problems.append(
                    _problem(
                        "INPUT_REFERENCE_DUPLICATE",
                        "input_bundle",
                        "$.render_manifest.texts",
                        f"Duplicate manifest element ID {element!r}",
                    )
                )
            manifest_elements.add(element)
            element_owners[element] = ("text_block", identifier)
    for identifier, item in manifest_visuals.items():
        element = item.get("svg_element_id")
        if isinstance(element, str):
            if element in manifest_elements:
                problems.append(
                    _problem(
                        "INPUT_REFERENCE_DUPLICATE",
                        "input_bundle",
                        "$.render_manifest.visuals",
                        f"Duplicate manifest element ID {element!r}",
                    )
                )
            manifest_elements.add(element)
            element_owners[element] = ("visual", identifier)
    for identifier, block in header_blocks.items():
        for element in block.get("svg_element_ids", []):
            if isinstance(element, str):
                if element in manifest_elements:
                    problems.append(
                        _problem(
                            "INPUT_REFERENCE_DUPLICATE",
                            "input_bundle",
                            "$.render_manifest.header.blocks",
                            f"Duplicate manifest element ID {element!r}",
                        )
                    )
                manifest_elements.add(element)
                element_owners[element] = ("header_block", identifier)

    known = {
        "section": set(content_sections),
        "visual": set(visual_ids),
        "layout_text_region": set(layout_text_regions),
        "text_block": set(text_blocks),
        "content_block": set(content_blocks),
        "header_block": set(header_blocks),
        "template_region": set(regions),
    }
    return {
        "known": known,
        "component_section": component_section,
        "manifest_elements": manifest_elements,
        "element_owners": element_owners,
        "sections": content_sections,
        "spec_sections": spec_sections,
        "layout_sections": layout_sections,
        "content_blocks": content_blocks,
        "visuals": layout_visuals,
        "layout_text_regions": layout_text_regions,
        "text_blocks": text_blocks,
        "header_blocks": header_blocks,
        "regions": regions,
    }


def load_bundle(paths: BundlePaths) -> Bundle:
    problems: list[dict[str, str]] = []
    documents: dict[str, dict[str, Any]] = {}
    hashes: dict[str, str] = {}
    for role in SOURCE_ROLES:
        path = getattr(paths, role)
        if not path.is_file():
            problems.append(
                _problem(
                    "INPUT_ARTIFACT_MISSING",
                    "input_bundle",
                    f"$.source.{role}",
                    f"File does not exist: {path}",
                )
            )
            continue
        try:
            document = load_json_object(path)
        except Exception as exc:
            problems.append(
                _problem(
                    "INPUT_JSON_INVALID",
                    "input_bundle",
                    f"$.source.{role}",
                    str(exc),
                )
            )
            continue
        documents[role] = document
        hashes[role] = file_sha256(path)
        for error in validation_errors(document, load_json_object(INPUT_SCHEMAS[role])):
            problems.append(
                _problem(
                    "INPUT_SCHEMA_INVALID",
                    "input_bundle",
                    f"$.source.{role}{error['path'].removeprefix('$')}",
                    error["message"],
                )
            )
        _expect_equal(
            problems,
            document.get("artifact_type"),
            ARTIFACT_TYPES[role],
            code="INPUT_ARTIFACT_TYPE_MISMATCH",
            path=f"$.source.{role}.artifact_type",
            label="Artifact type",
        )
    _raise_problems("Invalid Module 5 input bundle", problems)
    preview = _inspect_preview(paths.preview)
    hashes["preview"] = preview["sha256"]

    document_ids = {documents[role].get("document_id") for role in SOURCE_ROLES}
    if len(document_ids) != 1:
        problems.append(
            _problem(
                "DOCUMENT_ID_MISMATCH",
                "document_identity",
                "$.source",
                f"All input document_id values must match, got {sorted(map(str, document_ids))}",
            )
        )
        document_id = ""
    else:
        document_id = next(iter(document_ids))

    spec = documents["poster_spec"]
    content = documents["poster_content"]
    layout = documents["layout"]
    text_layout = documents["text_layout"]
    manifest = documents["render_manifest"]
    report = documents["render_report"]

    chain = (
        (spec.get("source", {}), "poster_content", hashes["poster_content"], content),
        (layout.get("source", {}), "poster_spec", hashes["poster_spec"], spec),
        (layout.get("source", {}), "poster_content", hashes["poster_content"], content),
        (text_layout.get("source", {}), "layout", hashes["layout"], layout),
        (text_layout.get("source", {}), "poster_content", hashes["poster_content"], content),
    )
    for source, name, expected_hash, expected_doc in chain:
        _expect_equal(
            problems,
            source.get(f"{name}_sha256"),
            expected_hash,
            code="INPUT_HASH_CHAIN_MISMATCH",
            path=f"$.{name}.source.{name}_sha256",
            label=f"Declared {name} hash",
        )
        _expect_equal(
            problems,
            source.get(f"{name}_schema_version"),
            expected_doc.get("schema_version"),
            code="INPUT_SCHEMA_VERSION_MISMATCH",
            path=f"$.{name}.source.{name}_schema_version",
            label=f"Declared {name} schema version",
        )

    manifest_source = manifest.get("source", {})
    for name, expected_hash, expected_doc in (
        ("layout", hashes["layout"], layout),
        ("text_layout", hashes["text_layout"], text_layout),
        ("poster_content", hashes["poster_content"], content),
    ):
        declared = manifest_source.get(name, {})
        _expect_equal(
            problems,
            declared.get("sha256"),
            expected_hash,
            code="INPUT_HASH_CHAIN_MISMATCH",
            path=f"$.render_manifest.source.{name}.sha256",
            label=f"Manifest {name} hash",
        )
        _expect_equal(
            problems,
            declared.get("schema_version"),
            expected_doc.get("schema_version"),
            code="INPUT_SCHEMA_VERSION_MISMATCH",
            path=f"$.render_manifest.source.{name}.schema_version",
            label=f"Manifest {name} schema version",
        )

    report_source = report.get("source", {})
    for name, expected_hash, expected_doc in (
        ("layout", hashes["layout"], layout),
        ("text_layout", hashes["text_layout"], text_layout),
        ("poster_content", hashes["poster_content"], content),
        ("render_manifest", hashes["render_manifest"], manifest),
    ):
        _expect_equal(
            problems,
            report_source.get(f"{name}_sha256"),
            expected_hash,
            code="INPUT_HASH_CHAIN_MISMATCH",
            path=f"$.render_report.source.{name}_sha256",
            label=f"Render report {name} hash",
        )
        _expect_equal(
            problems,
            report_source.get(f"{name}_schema_version"),
            expected_doc.get("schema_version"),
            code="INPUT_SCHEMA_VERSION_MISMATCH",
            path=f"$.render_report.source.{name}_schema_version",
            label=f"Render report {name} schema version",
        )

    layout_source = layout.get("source", {})
    template = {
        "template_id": str(report_source.get("template_id", "")),
        "template_version": str(report_source.get("template_version", "")),
        "template_sha256": str(report_source.get("template_sha256", "")),
    }
    for path, actual, expected in (
        ("$.layout.source.template_id", layout_source.get("template_id"), template["template_id"]),
        (
            "$.layout.source.template_version",
            layout_source.get("template_version"),
            template["template_version"],
        ),
        (
            "$.layout.source.template_sha256",
            layout_source.get("template_sha256"),
            template["template_sha256"],
        ),
        (
            "$.render_manifest.template.template_id",
            manifest.get("template", {}).get("template_id"),
            template["template_id"],
        ),
        (
            "$.render_manifest.template.template_version",
            manifest.get("template", {}).get("template_version"),
            template["template_version"],
        ),
        (
            "$.render_manifest.source.template.sha256",
            manifest_source.get("template", {}).get("sha256"),
            template["template_sha256"],
        ),
        (
            "$.render_report.source.svg_sha256",
            report_source.get("svg_sha256"),
            manifest_source.get("svg", {}).get("sha256"),
        ),
        (
            "$.render_manifest.source.poster_assets.sha256",
            manifest_source.get("poster_assets", {}).get("sha256"),
            layout_source.get("poster_assets_sha256"),
        ),
        (
            "$.render_report.source.poster_assets_sha256",
            report_source.get("poster_assets_sha256"),
            layout_source.get("poster_assets_sha256"),
        ),
        (
            "$.render_manifest.source.poster_assets.schema_version",
            manifest_source.get("poster_assets", {}).get("schema_version"),
            layout_source.get("poster_assets_schema_version"),
        ),
        (
            "$.render_report.source.poster_assets_schema_version",
            report_source.get("poster_assets_schema_version"),
            layout_source.get("poster_assets_schema_version"),
        ),
    ):
        _expect_equal(
            problems,
            actual,
            expected,
            code="INPUT_HASH_CHAIN_MISMATCH",
            path=path,
            label="Cross-artifact template/SVG identity",
        )

    if not (
        report.get("valid") is True
        and report.get("status") == "passed"
        and report.get("validation_mode") == "full"
        and all(
            check.get("status") == "passed"
            for check in report.get("checks", {}).values()
            if isinstance(check, Mapping)
        )
    ):
        problems.append(
            _problem(
                "FULL_RENDER_VALIDATION_REQUIRED",
                "input_bundle",
                "$.render_report",
                "Module 5 requires valid=true, status=passed, validation_mode=full, and every check passed",
            )
        )

    references = _build_reference_catalog(documents, problems)
    _raise_problems("Invalid Module 5 input bundle", problems)

    bundle_record = {
        "schema_version": SCHEMA_VERSION,
        "document_id": document_id,
        "inputs": {
            "preview": {"sha256": hashes["preview"], **{k: preview[k] for k in ("width_px", "height_px")}},
            **{
                role: {
                    "sha256": hashes[role],
                    "schema_version": documents[role]["schema_version"],
                }
                for role in SOURCE_ROLES
            },
        },
        "template": template,
    }
    bundle_hash = hashlib.sha256(json_text(bundle_record).encode("utf-8")).hexdigest()
    return Bundle(
        paths=paths,
        documents=documents,
        hashes=hashes,
        preview=preview,
        document_id=document_id,
        template=template,
        references=references,
        input_bundle_sha256=bundle_hash,
    )


def source_record(bundle: Bundle) -> dict[str, Any]:
    return {
        "preview": dict(bundle.preview),
        **{
            role: {
                "path": getattr(bundle.paths, role).name,
                "sha256": bundle.hashes[role],
                "schema_version": bundle.documents[role]["schema_version"],
            }
            for role in SOURCE_ROLES
        },
        "template": dict(bundle.template),
        "input_bundle_sha256": bundle.input_bundle_sha256,
    }


def bundle_lock(bundle: Bundle) -> dict[str, Any]:
    return {
        "artifact_type": "paper2poster.visual_critic_input_lock",
        "schema_version": SCHEMA_VERSION,
        "document_id": bundle.document_id,
        "source": source_record(bundle),
    }


def _bbox(value: Mapping[str, Any]) -> dict[str, Any] | None:
    if all(name in value for name in ("x", "y", "width", "height")):
        return {name: value[name] for name in ("x", "y", "width", "height")}
    return None


def critic_context(bundle: Bundle) -> dict[str, Any]:
    refs = bundle.references
    catalog: list[dict[str, Any]] = []
    for kind, values in (
        ("section", refs["layout_sections"]),
        ("visual", refs["visuals"]),
        ("layout_text_region", refs["layout_text_regions"]),
        ("text_block", refs["text_blocks"]),
        ("content_block", refs["content_blocks"]),
        ("header_block", refs["header_blocks"]),
        ("template_region", refs["regions"]),
    ):
        for identifier, item in values.items():
            entry: dict[str, Any] = {
                "component_kind": kind,
                "component_id": identifier,
                "section_id": refs["component_section"].get((kind, identifier)),
            }
            bbox = item.get("bbox") if isinstance(item.get("bbox"), Mapping) else _bbox(item)
            if bbox is not None:
                entry["bbox"] = bbox
            if kind == "section":
                entry["title"] = refs["sections"][identifier].get("title")
                entry["region_ids"] = item.get("region_ids", [])
                entry["priority"] = item.get("priority")
            if kind == "text_block":
                entry["content_kind"] = item.get("content_kind")
                entry["content_block_id"] = item.get("content_block_id")
                entry["layout_text_region_id"] = item.get("region_id")
                entry["visual_id"] = item.get("visual_source_id")
                entry["text"] = item.get("text")
                entry["lines"] = item.get("lines", [])
                entry["manifest_element_id"] = refs["element_owners"] and next(
                    (
                        element
                        for element, owner in refs["element_owners"].items()
                        if owner == (kind, identifier)
                    ),
                    None,
                )
            if kind == "visual":
                entry["display_role"] = item.get("display_role")
                entry["size_level"] = item.get("size_level")
                entry["caption_text_region_id"] = item.get(
                    "caption_text_region_id"
                )
                entry["viewport_bbox"] = item.get("viewport_bbox")
                entry["fitted_bbox"] = item.get("fitted_bbox")
                entry["manifest_element_id"] = next(
                    (
                        element
                        for element, owner in refs["element_owners"].items()
                        if owner == (kind, identifier)
                    ),
                    None,
                )
            if kind == "layout_text_region":
                entry["purpose"] = item.get("purpose")
                entry["template_region_id"] = item.get("region_id")
            if kind == "content_block":
                entry["content_kind"] = item.get("type")
                entry["visual_id"] = item.get("visual_source_id")
                entry["text_block_ids"] = [
                    text_id
                    for text_id, text in refs["text_blocks"].items()
                    if text.get("content_block_id") == identifier
                ]
            if kind == "header_block":
                entry["render_status"] = item.get("render_status")
                entry["manifest_element_ids"] = item.get("svg_element_ids", [])
            if kind == "template_region":
                entry["role"] = item.get("role")
            catalog.append(entry)
    return {
        "artifact_type": "paper2poster.visual_critic_context",
        "schema_version": SCHEMA_VERSION,
        "document_id": bundle.document_id,
        "source": source_record(bundle),
        "render_validation": {
            "status": bundle.documents["render_report"]["status"],
            "valid": bundle.documents["render_report"]["valid"],
            "validation_mode": bundle.documents["render_report"]["validation_mode"],
            "checks": {
                key: value.get("status")
                for key, value in bundle.documents["render_report"]["checks"].items()
            },
        },
        "paper_identity": {
            "display_title": bundle.documents["poster_content"]["poster_identity"].get(
                "display_title"
            ),
            "authors": [
                author.get("name")
                for author in bundle.documents["poster_content"]["poster_identity"].get(
                    "authors", []
                )
            ],
        },
        "sections": [
            {
                "section_id": identifier,
                "title": section.get("title"),
                "content_block_ids": [
                    block.get("block_id") for block in section.get("content_blocks", [])
                ],
                "visual_ids": [
                    visual_id
                    for visual_id, visual in refs["visuals"].items()
                    if visual.get("section_id") == identifier
                ],
                "text_block_ids": [
                    text_id
                    for text_id, text in refs["text_blocks"].items()
                    if text.get("section_id") == identifier
                ],
            }
            for identifier, section in refs["sections"].items()
        ],
        "reference_catalog": catalog,
        "manifest_element_ids": sorted(refs["manifest_elements"]),
        "evaluation_dimensions": list(CATEGORIES),
        "severity_order": list(SEVERITIES),
        "action_catalog": load_action_catalog(),
        "hard_boundaries": [
            "Evaluate visible presentation only; do not assess scientific correctness.",
            "Do not invent or rewrite paper content, numbers, identity, or visual assets.",
            "Do not provide SVG/XML/HTML/CSS or coordinate patches.",
            "Use only IDs and action/route pairs present in this context.",
            "Module 5 evaluates only and never modifies upstream artifacts.",
        ],
    }


def _all_reference_objects(response: Mapping[str, Any]) -> Iterable[tuple[str, Mapping[str, Any]]]:
    for index, score in enumerate(response.get("dimension_scores", [])):
        refs = score.get("references")
        if isinstance(refs, Mapping):
            yield f"$.dimension_scores[{index}].references", refs
    for index, strength in enumerate(response.get("strengths", [])):
        refs = strength.get("references")
        if isinstance(refs, Mapping):
            yield f"$.strengths[{index}].references", refs
    for index, issue in enumerate(response.get("issues", [])):
        refs = issue.get("references")
        if isinstance(refs, Mapping):
            yield f"$.issues[{index}].references", refs


def _reference_signature(refs: Mapping[str, Any]) -> str:
    return json.dumps(refs, sort_keys=True, separators=(",", ":"))


def _grounded_numbers(bundle: Bundle) -> set[str]:
    content = bundle.documents["poster_content"]
    values: list[str] = []
    identity = content.get("poster_identity", {})
    values.extend(
        str(identity.get(key, ""))
        for key in ("source_title", "display_title")
    )
    values.extend(
        str(author.get("name", ""))
        for author in identity.get("authors", [])
        if isinstance(author, Mapping)
    )
    values.extend(
        str(affiliation.get("name", ""))
        for affiliation in identity.get("affiliations", [])
        if isinstance(affiliation, Mapping)
    )
    for section in content.get("sections", []):
        values.append(str(section.get("title", "")))
        values.extend(
            str(block.get("text", ""))
            for block in section.get("content_blocks", [])
            if isinstance(block, Mapping)
        )
    return {match.group(0).lower() for value in values for match in _NUMBER.finditer(value)}


def _free_text_fields(response: Mapping[str, Any]) -> Iterable[tuple[str, str]]:
    overall = response.get("overall_summary")
    if isinstance(overall, str):
        yield "$.overall_summary", overall
    for index, score in enumerate(response.get("dimension_scores", [])):
        if isinstance(score.get("rationale"), str):
            yield f"$.dimension_scores[{index}].rationale", score["rationale"]
    for index, strength in enumerate(response.get("strengths", [])):
        if isinstance(strength.get("statement"), str):
            yield f"$.strengths[{index}].statement", strength["statement"]
    for index, issue in enumerate(response.get("issues", [])):
        for part in ("observation", "diagnosis"):
            value = issue.get(part, {})
            if isinstance(value, Mapping) and isinstance(value.get("statement"), str):
                yield f"$.issues[{index}].{part}.statement", value["statement"]


def validate_critic_response(
    response: Mapping[str, Any],
    bundle: Bundle,
) -> list[dict[str, str]]:
    problems: list[dict[str, str]] = []
    for error in validation_errors(response, critic_response_schema()):
        problems.append(
            _problem(
                "CRITIC_RESPONSE_SCHEMA_INVALID",
                "schema",
                error["path"],
                error["message"],
            )
        )
    if problems:
        return problems

    _expect_equal(
        problems,
        response.get("document_id"),
        bundle.document_id,
        code="DOCUMENT_ID_MISMATCH",
        path="$.document_id",
        label="Critic response document_id",
        check="document_identity",
    )

    scores = response["dimension_scores"]
    categories = [score["category"] for score in scores]
    _expect_equal(
        problems,
        categories,
        list(CATEGORIES),
        code="DIMENSION_ORDER_INVALID",
        path="$.dimension_scores",
        label="Dimensions must appear exactly once in canonical order",
        check="ordering",
    )

    strengths = response["strengths"]
    expected_strength_ids = [
        f"vc-strength-{index:04d}" for index in range(1, len(strengths) + 1)
    ]
    _expect_equal(
        problems,
        [item["strength_id"] for item in strengths],
        expected_strength_ids,
        code="STRENGTH_ORDER_INVALID",
        path="$.strengths",
        label="Strength IDs must be unique and sequential",
        check="ordering",
    )

    issues = response["issues"]
    expected_issue_ids = [
        f"vc-issue-{index:04d}" for index in range(1, len(issues) + 1)
    ]
    _expect_equal(
        problems,
        [item["issue_id"] for item in issues],
        expected_issue_ids,
        code="ISSUE_ID_INVALID",
        path="$.issues",
        label="Issue IDs must be unique and sequential",
        check="ordering",
    )
    expected_order = sorted(
        issues,
        key=lambda item: (
            SEVERITY_RANK[item["severity"]],
            CATEGORY_RANK[item["category"]],
            item["issue_id"],
        ),
    )
    if issues != expected_order:
        problems.append(
            _problem(
                "ISSUE_ORDER_INVALID",
                "ordering",
                "$.issues",
                "Issues must be ordered by severity, category, then issue_id",
            )
        )

    action_by_name = {
        action["action"]: action
        for action in load_action_catalog()["actions"]
    }
    for index, issue in enumerate(issues):
        prefix_category = next(
            (
                category
                for prefix, category in ISSUE_CATEGORY_PREFIX.items()
                if issue["issue_type"].startswith(prefix)
            ),
            None,
        )
        _expect_equal(
            problems,
            issue["category"],
            prefix_category,
            code="ISSUE_TAXONOMY_MISMATCH",
            path=f"$.issues[{index}].issue_type",
            label="Issue type category",
            check="routing",
        )
        action = action_by_name.get(issue["recommendation"]["recommended_action"])
        if action is None:
            problems.append(
                _problem(
                    "RECOMMENDED_ACTION_INVALID",
                    "routing",
                    f"$.issues[{index}].recommendation.recommended_action",
                    "Action is not in the Module 5 action catalog",
                )
            )
        elif action["route_to"] != issue["recommendation"]["route_to"]:
            problems.append(
                _problem(
                    "ROUTE_ACTION_MISMATCH",
                    "routing",
                    f"$.issues[{index}].recommendation.route_to",
                    f"Action {action['action']!r} routes only to {action['route_to']!r}",
                )
            )

    refs_data = bundle.references
    for path, refs in _all_reference_objects(response):
        for section_id in refs["section_ids"]:
            if section_id not in refs_data["known"]["section"]:
                problems.append(
                    _problem(
                        "UNKNOWN_SECTION_REFERENCE",
                        "references",
                        f"{path}.section_ids",
                        f"Unknown section_id {section_id!r}",
                    )
                )
        component_pairs: set[tuple[str, str]] = set()
        for component in refs["component_refs"]:
            pair = (component["component_kind"], component["component_id"])
            component_pairs.add(pair)
            if component["component_id"] not in refs_data["known"].get(
                component["component_kind"], set()
            ):
                problems.append(
                    _problem(
                        "UNKNOWN_COMPONENT_REFERENCE",
                        "references",
                        f"{path}.component_refs",
                        f"Unknown typed component {pair!r}",
                    )
                )
            section_id = refs_data["component_section"].get(pair)
            if section_id is not None and refs["section_ids"] and section_id not in refs["section_ids"]:
                problems.append(
                    _problem(
                        "COMPONENT_SECTION_REFERENCE_MISMATCH",
                        "references",
                        f"{path}.component_refs",
                        f"Component {pair!r} belongs to {section_id!r}",
                    )
                )
        for visual_id in refs["visual_ids"]:
            if visual_id not in refs_data["known"]["visual"]:
                problems.append(
                    _problem(
                        "UNKNOWN_VISUAL_REFERENCE",
                        "references",
                        f"{path}.visual_ids",
                        f"Unknown visual_id {visual_id!r}",
                    )
                )
            if ("visual", visual_id) not in component_pairs:
                problems.append(
                    _problem(
                        "VISUAL_COMPONENT_REFERENCE_REQUIRED",
                        "references",
                        f"{path}.component_refs",
                        f"visual_id {visual_id!r} needs a typed visual component_ref",
                    )
                )
        for text_id in refs["text_block_ids"]:
            if text_id not in refs_data["known"]["text_block"]:
                problems.append(
                    _problem(
                        "UNKNOWN_TEXT_BLOCK_REFERENCE",
                        "references",
                        f"{path}.text_block_ids",
                        f"Unknown text_block_id {text_id!r}",
                    )
                )
            if ("text_block", text_id) not in component_pairs:
                problems.append(
                    _problem(
                        "TEXT_COMPONENT_REFERENCE_REQUIRED",
                        "references",
                        f"{path}.component_refs",
                        f"text_block_id {text_id!r} needs a typed text_block component_ref",
                    )
                )
        for element in refs["manifest_element_ids"]:
            if element not in refs_data["manifest_elements"]:
                problems.append(
                    _problem(
                        "UNKNOWN_MANIFEST_ELEMENT_REFERENCE",
                        "references",
                        f"{path}.manifest_element_ids",
                        f"Unknown manifest element ID {element!r}",
                    )
                )
            elif refs_data["element_owners"].get(element) not in component_pairs:
                problems.append(
                    _problem(
                        "MANIFEST_COMPONENT_REFERENCE_REQUIRED",
                        "references",
                        f"{path}.component_refs",
                        f"Manifest element {element!r} needs its owning typed component_ref",
                    )
                )

    for index, issue in enumerate(issues):
        refs = issue["references"]
        has_ref = any(refs[name] for name in refs)
        if issue["impact_scope"] != "whole_poster" and not has_ref:
            problems.append(
                _problem(
                    "ISSUE_REFERENCE_REQUIRED",
                    "references",
                    f"$.issues[{index}].references",
                    "A non-whole-poster issue must cite at least one real reference",
                )
            )
        if issue["severity"] == "critical" and issue["confidence"] != "high":
            problems.append(
                _problem(
                    "CRITICAL_CONFIDENCE_INVALID",
                    "consistency",
                    f"$.issues[{index}].confidence",
                    "Critical issues require high confidence",
                )
            )

    grounded_numbers = _grounded_numbers(bundle)
    for path, text in _free_text_fields(response):
        if _FORBIDDEN_TAG.search(text):
            problems.append(
                _problem(
                    "DIRECT_MARKUP_PATCH_FORBIDDEN",
                    "boundaries",
                    path,
                    "SVG/XML/HTML/CSS markup is forbidden",
                )
            )
        if _FORBIDDEN_PATCH.search(text):
            problems.append(
                _problem(
                    "DIRECT_COORDINATE_PATCH_FORBIDDEN",
                    "boundaries",
                    path,
                    "Direct coordinate, geometry, or patch instructions are forbidden",
                )
            )
        if _FORBIDDEN_CONTENT_PROPOSAL.search(text):
            problems.append(
                _problem(
                    "UNGROUNDED_CONTENT_OR_ASSET_FORBIDDEN",
                    "boundaries",
                    path,
                    "New content, results, identity, or visual assets may not be proposed",
                )
            )
        if _SCIENTIFIC_JUDGMENT.search(text):
            problems.append(
                _problem(
                    "SCIENTIFIC_JUDGMENT_FORBIDDEN",
                    "boundaries",
                    path,
                    "Module 5 may not judge scientific correctness or evidence validity",
                )
            )
        if _VAGUE_RECOMMENDATION.search(text):
            problems.append(
                _problem(
                    "VAGUE_VISUAL_REQUEST_FORBIDDEN",
                    "boundaries",
                    path,
                    "Use a catalog action and observable expected effect, not a vague aesthetic request",
                )
            )
        for number in _NUMBER.findall(text):
            if number.lower() not in grounded_numbers:
                problems.append(
                    _problem(
                        "UNGROUNDED_NUMBER",
                        "boundaries",
                        path,
                        f"Number {number!r} does not occur in poster_content identity or visible copy",
                    )
                )

    score_by_category = {item["category"]: item["score"] for item in scores}
    severity_score_ceiling = {"critical": 1, "high": 2, "medium": 3, "low": 4}
    issue_categories: set[str] = set()
    for index, issue in enumerate(issues):
        issue_categories.add(issue["category"])
        ceiling = severity_score_ceiling[issue["severity"]]
        if score_by_category[issue["category"]] > ceiling:
            problems.append(
                _problem(
                    "DIMENSION_SCORE_SEVERITY_MISMATCH",
                    "consistency",
                    f"$.dimension_scores[{CATEGORY_RANK[issue['category']]}].score",
                    f"{issue['severity']} issue requires a score no greater than {ceiling}",
                )
            )
    for index, score in enumerate(scores):
        if score["score"] <= 3 and score["category"] not in issue_categories:
            problems.append(
                _problem(
                    "DIMENSION_SCORE_ISSUE_MISMATCH",
                    "consistency",
                    f"$.dimension_scores[{index}].score",
                    "A score of 3 or lower requires an issue in that dimension",
                )
            )

    issue_signatures = {
        (issue["category"], _reference_signature(issue["references"]))
        for issue in issues
    }
    for index, strength in enumerate(strengths):
        signature = (strength["category"], _reference_signature(strength["references"]))
        if signature in issue_signatures:
            problems.append(
                _problem(
                    "STRENGTH_ISSUE_CONFLICT",
                    "consistency",
                    f"$.strengths[{index}]",
                    "The same dimension and exact component set cannot be both a strength and an issue",
                )
            )
    return problems


def _issue_fingerprint(issue: Mapping[str, Any]) -> str:
    payload = {
        "category": issue["category"],
        "issue_type": issue["issue_type"],
        "references": issue["references"],
    }
    return hashlib.sha256(json_text(payload).encode("utf-8")).hexdigest()


def _overall(issues: list[Mapping[str, Any]], summary: str) -> dict[str, Any]:
    counts = {severity: 0 for severity in SEVERITIES}
    for issue in issues:
        counts[issue["severity"]] += 1
    counts["total"] = len(issues)
    highest = next((severity for severity in SEVERITIES if counts[severity]), "none")
    status = {
        "none": "pass",
        "low": "pass_with_observations",
        "medium": "revision_recommended",
        "high": "revision_required",
        "critical": "blocked",
    }[highest]
    return {
        "status": status,
        "summary": summary,
        "highest_severity": highest,
        "issue_counts": counts,
    }


def build_visual_critique(
    response: Mapping[str, Any],
    bundle: Bundle,
    *,
    response_path: Path,
    prompt_path: Path,
    context_path: Path,
    skill_version: str,
    generated_at: str | None = None,
) -> dict[str, Any]:
    problems = validate_critic_response(response, bundle)
    _raise_problems("Invalid visual Critic response", problems)
    action_by_name = {
        action["action"]: action
        for action in load_action_catalog()["actions"]
    }
    issues = []
    for issue in response["issues"]:
        final_issue = copy.deepcopy(issue)
        final_issue["issue_fingerprint"] = _issue_fingerprint(issue)
        final_issue["action_capability"] = action_by_name[
            issue["recommendation"]["recommended_action"]
        ]["execution_class"]
        issues.append(final_issue)
    referenced_count = sum(
        1 for issue in issues if any(issue["references"][key] for key in issue["references"])
    )
    result = {
        "artifact_type": "paper2poster.visual_critique",
        "schema_version": SCHEMA_VERSION,
        "document_id": bundle.document_id,
        "source": source_record(bundle),
        "provenance": {
            "method": "agent_visual_reasoning",
            "module": "visual_critic",
            "skill": "paper2poster",
            "skill_version": skill_version,
            "action_catalog_version": load_action_catalog()["schema_version"],
            "prompt_template_sha256": file_sha256(prompt_path),
            "context_sha256": file_sha256(context_path),
            "agent_response_sha256": file_sha256(response_path),
            "generated_at": generated_at or utc_now(),
        },
        "overall_assessment": _overall(issues, response["overall_summary"]),
        "dimension_scores": copy.deepcopy(response["dimension_scores"]),
        "strengths": copy.deepcopy(response["strengths"]),
        "issues": issues,
        "quality": {
            "status": "complete",
            "input_validation": {
                "schemas_valid": True,
                "document_ids_match": True,
                "hash_chain_valid": True,
                "full_render_validation_passed": True,
                "preview_valid": True,
                "input_hashes_locked": True,
            },
            "coverage": {
                "dimension_count": len(response["dimension_scores"]),
                "strength_count": len(response["strengths"]),
                "issue_count": len(issues),
                "referenced_issue_count": referenced_count,
                "unresolved_reference_count": 0,
            },
            "warnings": [
                "The V1 seven-artifact input contract hash-locks preview.png but does not include preview_manifest.json, so it cannot independently prove PNG derivation from the manifest SVG."
            ],
        },
    }
    schema_problems = [
        _problem(
            "VISUAL_CRITIQUE_SCHEMA_INVALID",
            "schema",
            error["path"],
            error["message"],
        )
        for error in validation_errors(result, critique_schema())
    ]
    _raise_problems("Built visual critique is invalid", schema_problems)
    return result


def _response_from_final(critique: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "schema_version": critique.get("schema_version"),
        "document_id": (
            critique.get("document_id")
            if isinstance(critique.get("document_id"), str)
            and re.fullmatch(r"sha256:[a-f0-9]{64}", critique["document_id"])
            else None
        ),
        "overall_summary": critique.get("overall_assessment", {}).get("summary"),
        "dimension_scores": copy.deepcopy(critique.get("dimension_scores", [])),
        "strengths": copy.deepcopy(critique.get("strengths", [])),
        "issues": [
            {
                key: copy.deepcopy(value)
                for key, value in issue.items()
                if key not in {"issue_fingerprint", "action_capability"}
            }
            for issue in critique.get("issues", [])
            if isinstance(issue, Mapping)
        ],
    }


def validate_visual_critique(
    critique: Mapping[str, Any],
    bundle: Bundle,
) -> list[dict[str, str]]:
    problems = [
        _problem(
            "VISUAL_CRITIQUE_SCHEMA_INVALID",
            "schema",
            error["path"],
            error["message"],
        )
        for error in validation_errors(critique, critique_schema())
    ]
    if problems:
        return problems
    _expect_equal(
        problems,
        critique["document_id"],
        bundle.document_id,
        code="DOCUMENT_ID_MISMATCH",
        path="$.document_id",
        label="visual_critique document_id",
        check="document_identity",
    )
    expected_source = source_record(bundle)
    _expect_equal(
        problems,
        critique["source"],
        expected_source,
        code="INPUT_BUNDLE_HASH_MISMATCH",
        path="$.source",
        label="Locked Module 5 source bundle",
    )
    response = _response_from_final(critique)
    problems.extend(validate_critic_response(response, bundle))
    actions = {
        action["action"]: action
        for action in load_action_catalog()["actions"]
    }
    for index, issue in enumerate(critique["issues"]):
        _expect_equal(
            problems,
            issue["issue_fingerprint"],
            _issue_fingerprint(issue),
            code="ISSUE_FINGERPRINT_MISMATCH",
            path=f"$.issues[{index}].issue_fingerprint",
            label="Deterministic issue fingerprint",
            check="consistency",
        )
        action = actions[issue["recommendation"]["recommended_action"]]
        _expect_equal(
            problems,
            issue["action_capability"],
            action["execution_class"],
            code="ACTION_CAPABILITY_MISMATCH",
            path=f"$.issues[{index}].action_capability",
            label="Catalog action capability",
            check="routing",
        )
    _expect_equal(
        problems,
        critique["overall_assessment"],
        _overall(critique["issues"], critique["overall_assessment"]["summary"]),
        code="OVERALL_ASSESSMENT_MISMATCH",
        path="$.overall_assessment",
        label="Derived overall assessment",
        check="consistency",
    )
    return problems


def validation_report(
    critique: Mapping[str, Any],
    bundle: Bundle,
    *,
    critique_path: Path,
    validated_at: str | None = None,
) -> dict[str, Any]:
    problems = validate_visual_critique(critique, bundle)
    checks: dict[str, Any] = {}
    for name in CHECK_NAMES:
        count = sum(
            1
            for issue in problems
            if issue["check"] == name and issue["severity"] == "error"
        )
        checks[name] = {
            "status": "failed" if count else "passed",
            "issue_count": count,
        }
    error_count = sum(issue["severity"] == "error" for issue in problems)
    warning_count = sum(issue["severity"] == "warning" for issue in problems)
    report = {
        "artifact_type": "paper2poster.visual_critique_validation_report",
        "schema_version": SCHEMA_VERSION,
        "document_id": critique.get("document_id"),
        "source": {
            "visual_critique_path": critique_path.name,
            "visual_critique_sha256": file_sha256(critique_path),
            "visual_critique_schema_version": critique.get("schema_version"),
        },
        "valid": error_count == 0,
        "status": "passed" if error_count == 0 else "failed",
        "checks": checks,
        "issues": problems,
        "summary": {
            "error_count": error_count,
            "warning_count": warning_count,
            "check_count": len(CHECK_NAMES),
            "passed_check_count": sum(
                value["status"] == "passed" for value in checks.values()
            ),
        },
        "provenance": {
            "method": "deterministic_visual_critique_validation",
            "module": "visual_critic",
            "validator_version": VALIDATOR_VERSION,
            "validated_at": validated_at or utc_now(),
        },
    }
    report_errors = validation_errors(report, report_schema())
    if report_errors:
        _raise_problems(
            "Internal validation report is invalid",
            [
                _problem(
                    "VALIDATION_REPORT_SCHEMA_INVALID",
                    "schema",
                    error["path"],
                    error["message"],
                )
                for error in report_errors
            ],
        )
    return report
