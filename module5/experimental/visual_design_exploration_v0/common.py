"""Shared deterministic machinery for Module 5 Visual Design Exploration V0.

The shared helpers perform local preparation, hashing, validation, and safe
path enforcement.  Provider invocation is isolated in image_style_provider;
these helpers never call a model, browser, network service, or Module 4
renderer, and they never write into an upstream artifact directory.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping

from jsonschema import Draft202012Validator
from PIL import Image

from module3.common import load_json_object, write_json_atomic


PROJECT_ROOT = Path(__file__).resolve().parents[3]
PACKAGE_ROOT = Path(__file__).resolve().parent
SCHEMA_ROOT = PACKAGE_ROOT / "schemas"
V0_OUTPUT_ROOT = PROJECT_ROOT / "evaluation/svg-flow-visual-design-v0"
SCHEMA_VERSION = "0.1.0"
PROFILE_ID = "visual_design_exploration_v0"
DETERMINISTIC_TIMESTAMP = "1970-01-01T00:00:00Z"

CRITIQUE_DIMENSIONS = (
    "visual_hierarchy",
    "reading_flow",
    "density",
    "balance",
    "typography",
    "figure_prominence",
    "result_salience",
    "professional_appearance",
    "template_fit",
    "support_fragment_coherence",
)
EXPLORATION_LEVELS = ("conservative", "editorial", "exploratory")
REVISION_ACTIONS = (
    "adjust_surface_emphasis",
    "adjust_spacing_token",
    "adjust_subsection_style",
    "adjust_hero_share",
    "adjust_comparison_style",
    "adjust_visual_emphasis",
    "adjust_fragment_grouping",
    "adjust_capacity_preference",
    "adjust_color_rhythm",
    "adjust_reading_path_cue",
)
ACTION_ROUTES = {
    "adjust_surface_emphasis": "module4.design_tokens",
    "adjust_spacing_token": "module4.design_tokens",
    "adjust_subsection_style": "module4.design_tokens",
    "adjust_hero_share": "module4.template_manifest",
    "adjust_comparison_style": "module4.design_tokens",
    "adjust_visual_emphasis": "module4.template_manifest",
    "adjust_fragment_grouping": "module4.capacity_policy",
    "adjust_capacity_preference": "module4.capacity_policy",
    "adjust_color_rhythm": "module4.design_tokens",
    "adjust_reading_path_cue": "module4.design_tokens",
}

_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_NUMBER = re.compile(r"(?<![\w.-])[-+]?(?:\d+(?:\.\d+)?|\.\d+)%?(?![\w.-])")
_FORBIDDEN_PATCH = re.compile(
    r"<\s*/?\s*(?:svg|path|g|rect|text|style)\b|"
    r"\b(?:x|y|width|height|viewBox|transform|path\s+d)\s*[:=]|"
    r"\b(?:insert|replace|remove|patch)\b.{0,30}\b(?:svg|xml|node|element)\b",
    re.IGNORECASE,
)
_FORBIDDEN_COORDINATE_KEYS = {
    "x", "y", "width", "height", "bbox", "coordinates", "svg_patch",
    "xml_patch", "css", "selector", "path_data",
}


class VisualDesignV0Error(RuntimeError):
    """Raised when a V0 boundary, hash, schema, or reference check fails."""


def file_sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_sha256(value: Any) -> str:
    payload = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def relative_path(path: Path) -> str:
    path = path.resolve()
    try:
        return path.relative_to(PROJECT_ROOT).as_posix()
    except ValueError as exc:
        raise VisualDesignV0Error(f"Input is outside the Paper2Poster root: {path}") from exc


def schema_path(filename: str) -> Path:
    return SCHEMA_ROOT / filename


def validate_schema(instance: Any, filename: str) -> None:
    schema = load_json_object(schema_path(filename))
    errors = sorted(
        Draft202012Validator(schema).iter_errors(instance),
        key=lambda error: tuple(str(part) for part in error.absolute_path),
    )
    if errors:
        details = "; ".join(
            f"/{'/'.join(map(str, error.absolute_path))}: {error.message}"
            for error in errors[:8]
        )
        raise VisualDesignV0Error(f"{filename} validation failed: {details}")


def read_png(path: Path) -> dict[str, Any]:
    try:
        with Image.open(path) as image:
            image.load()
            if image.format != "PNG" or image.width < 1 or image.height < 1:
                raise VisualDesignV0Error(f"Invalid PNG: {path}")
            extrema = image.convert("RGB").getextrema()
            if all(low == high for low, high in extrema):
                raise VisualDesignV0Error(f"Blank PNG: {path}")
            return {
                "width_px": image.width,
                "height_px": image.height,
                "aspect_ratio": round(image.width / image.height, 10),
                "mode": image.mode,
            }
    except OSError as exc:
        raise VisualDesignV0Error(f"Cannot decode PNG {path}: {exc}") from exc


@dataclass(frozen=True)
class ReactInputPaths:
    preview: Path
    highres_preview: Path
    preview_manifest: Path
    preview_validation: Path
    poster_svg: Path
    render_manifest: Path
    render_report: Path
    semantic: Path
    narrative: Path
    content: Path
    spec: Path
    assets: Path
    assignment: Path
    layout: Path
    text_layout: Path
    runtime_template: Path
    runtime_record: Path
    runtime_validation: Path
    baseline_manifest: Path


def default_react_paths() -> ReactInputPaths:
    hierarchical = PROJECT_ROOT / "evaluation/svg-flow-hierarchical-v1/react"
    compact = hierarchical / "blue-contract-v2-copy-compact"
    phase2 = hierarchical / "slot-capacity-v2-phase2"
    phase3 = hierarchical / "slot-capacity-v2-phase3"
    phase4a = hierarchical / "slot-capacity-v2-phase4a"
    phase4b = hierarchical / "slot-capacity-v2-phase4b"
    return ReactInputPaths(
        preview=phase4b / "poster_flow_preview.png",
        highres_preview=phase4b / "poster_flow_preview_highres.png",
        preview_manifest=phase4b / "preview_manifest.json",
        preview_validation=phase4b / "preview_validation_report.json",
        poster_svg=phase4a / "poster_flow.svg",
        render_manifest=phase4a / "flow_render_manifest.json",
        render_report=phase4a / "flow_render_report.json",
        semantic=PROJECT_ROOT / "evaluation/full-pipeline/react/output/semantic_representation.eval.json",
        narrative=compact / "poster_narrative.flow.json",
        content=compact / "poster_content.flow.json",
        spec=compact / "poster_spec.flow.json",
        assets=compact / "poster_assets.flow.json",
        assignment=phase2 / "resolved_fragment_assignment.json",
        layout=phase2 / "flow_layout.json",
        text_layout=phase2 / "flow_text_layout.json",
        runtime_template=phase3 / "runtime_template.svg",
        runtime_record=phase3 / "runtime_template_record.json",
        runtime_validation=phase3 / "runtime_template_validation_report.json",
        baseline_manifest=PROJECT_ROOT / "evaluation/baselines/react-visual-design-baseline-v0/baseline_manifest.json",
    )


def _input_record(role: str, path: Path, document: Mapping[str, Any] | None = None) -> dict[str, Any]:
    record: dict[str, Any] = {
        "role": role,
        "path": relative_path(path),
        "sha256": file_sha256(path),
    }
    if document is not None:
        record.update(
            artifact_type=document.get("artifact_type"),
            schema_version=document.get("schema_version"),
            document_id=document.get("document_id"),
        )
    return record


def _match_record(records: Iterable[Mapping[str, Any]], role: str) -> Mapping[str, Any]:
    matches = [record for record in records if record.get("role") == role]
    if len(matches) != 1:
        raise VisualDesignV0Error(f"Expected exactly one hash record for {role}")
    return matches[0]


def _assert_hash(actual: str, expected: Any, label: str) -> None:
    if not isinstance(expected, str) or not _HEX64.fullmatch(expected) or actual != expected:
        raise VisualDesignV0Error(f"Hash mismatch for {label}: expected {expected}, got {actual}")


def load_react_bundle(
    paths: ReactInputPaths | None = None,
    *,
    paper_type: str = "agent_method_interactive_reasoning_system",
) -> dict[str, Any]:
    """Load and hash-verify the accepted ReAct source chain without mutation."""
    paths = paths or default_react_paths()
    for path in paths.__dict__.values():
        if not path.is_file():
            raise VisualDesignV0Error(f"Required input is missing: {path}")

    docs: dict[str, dict[str, Any]] = {}
    binary_roles = {"preview", "highres_preview", "poster_svg", "runtime_template"}
    for role, path in paths.__dict__.items():
        if role not in binary_roles:
            docs[role] = load_json_object(path)

    document_id = docs["content"].get("document_id")
    for role in ("semantic", "narrative", "content", "spec", "assets", "assignment", "layout", "text_layout", "render_manifest", "render_report"):
        if docs[role].get("document_id") != document_id:
            raise VisualDesignV0Error(f"Document identity mismatch: {role}")
    if docs["render_report"].get("status") != "passed" or not docs["render_report"].get("valid", True):
        raise VisualDesignV0Error("Phase 4A Full Validator v3 has not passed")
    if docs["preview_validation"].get("status") != "passed" or not docs["preview_validation"].get("valid"):
        raise VisualDesignV0Error("Phase 4B-1 preview validation has not passed")

    render = docs["render_manifest"]
    if render.get("status") != "rendered" or render.get("template", {}).get("template_id") != "central_hero_v2":
        raise VisualDesignV0Error("Input is not the accepted ReAct central_hero_v2 render")
    _assert_hash(file_sha256(paths.poster_svg), render.get("output", {}).get("poster_svg_sha256"), "poster SVG/render manifest")
    preview_outputs = docs["preview_manifest"].get("outputs", {})
    _assert_hash(file_sha256(paths.preview), preview_outputs.get("normal", {}).get("sha256"), "normal preview")
    _assert_hash(file_sha256(paths.highres_preview), preview_outputs.get("high_resolution", {}).get("sha256"), "high-resolution preview")
    read_png(paths.preview)
    read_png(paths.highres_preview)

    direct_inputs = render.get("direct_inputs", [])
    for role, path in (
        ("poster_content", paths.content), ("poster_spec", paths.spec),
        ("poster_assets", paths.assets), ("resolved_fragment_assignment", paths.assignment),
        ("flow_layout", paths.layout), ("flow_text_layout", paths.text_layout),
        ("runtime_template", paths.runtime_template), ("runtime_template_record", paths.runtime_record),
        ("runtime_template_validation", paths.runtime_validation),
    ):
        _assert_hash(file_sha256(path), _match_record(direct_inputs, role).get("sha256"), f"render input {role}")

    source = docs["content"].get("source", {})
    _assert_hash(file_sha256(paths.semantic), source.get("semantic_representation_sha256"), "semantic representation")
    _assert_hash(file_sha256(paths.narrative), source.get("poster_narrative_sha256"), "poster narrative")
    if docs["assignment"].get("template_id") != "central_hero_v2":
        raise VisualDesignV0Error("Fragment assignment changed template selection")
    if docs["layout"].get("schema_version") != "4.0.0" or docs["text_layout"].get("schema_version") != "4.0.0":
        raise VisualDesignV0Error("V0 requires accepted Flow Layout/Text Layout v4")

    baseline = docs["baseline_manifest"]
    if baseline.get("status") != "frozen" or baseline.get("baseline_id") != "react-visual-design-baseline-v0":
        raise VisualDesignV0Error("ReAct visual-design baseline is not frozen")
    for role, path in (
        ("poster_flow.svg", paths.poster_svg),
        ("poster_flow_preview.png", paths.preview),
        ("poster_flow_preview_highres.png", paths.highres_preview),
        ("preview_manifest.json", paths.preview_manifest),
    ):
        _assert_hash(file_sha256(path), _match_record(baseline["source_artifacts"], role).get("sha256"), f"frozen baseline {role}")

    asset_records = []
    registry = {asset["source_id"]: asset for asset in docs["assets"].get("assets", [])}
    for rendered in render.get("embedded_assets", []):
        source_id = rendered.get("source_id")
        if source_id not in registry:
            raise VisualDesignV0Error(f"Rendered visual is absent from asset registry: {source_id}")
        entry = registry[source_id]
        asset_path = (paths.assets.parent / entry["asset_path"]).resolve()
        relative_path(asset_path)
        _assert_hash(file_sha256(asset_path), entry.get("asset_sha256"), f"asset {source_id}")
        _assert_hash(entry["asset_sha256"], rendered.get("asset_sha256"), f"rendered asset {source_id}")
        asset_records.append({
            "source_id": source_id,
            "asset_type": entry["asset_type"],
            "sha256": entry["asset_sha256"],
            "scientific_role": entry["scientific_role"],
            "communication_role": entry["communication_role"],
            "section_id": entry["section_id"],
            "subsection_id": entry["subsection_id"],
            "pixel_width": rendered["pixel_width"],
            "pixel_height": rendered["pixel_height"],
            "aspect_ratio": rendered["source_aspect_ratio"],
            "bbox": rendered["bbox"],
            "placement_role": rendered["placement_role"],
            "fragment_id": rendered["fragment_id"],
        })
    if {record["source_id"] for record in asset_records} != set(registry):
        raise VisualDesignV0Error("Selected and rendered visual source IDs differ")

    input_records = []
    for role, path in paths.__dict__.items():
        input_records.append(_input_record(role, path, docs.get(role)))
    source_bundle_sha256 = canonical_sha256(input_records)
    fragments = docs["assignment"].get("fragments", [])
    role_summary = {
        "hero": [
            {"fragment_id": f["fragment_id"], "section_id": f["parent_macro_section_id"], "visual_source_ids": f["visual_source_ids"]}
            for f in fragments if f.get("placement_role") == "hero"
        ],
        "evidence": [
            {"fragment_id": f["fragment_id"], "section_id": f["parent_macro_section_id"], "visual_source_ids": f["visual_source_ids"]}
            for f in fragments if f.get("placement_role") == "evidence"
        ],
    }
    return {
        "artifact_type": "paper2poster.experimental.visual_design_input_bundle_lock",
        "schema_version": SCHEMA_VERSION,
        "profile": PROFILE_ID,
        "document_id": document_id,
        "source_bundle_sha256": source_bundle_sha256,
        "inputs": input_records,
        "locked_identity": {
            "paper_type": paper_type,
            "template_id": render["template"]["template_id"],
            "template_version": render["template"]["template_version"],
            "source_template_sha256": docs["layout"]["source"]["template_svg"]["sha256"],
            "preview_sha256": file_sha256(paths.preview),
            "highres_preview_sha256": file_sha256(paths.highres_preview),
            "layout_sha256": file_sha256(paths.layout),
            "text_layout_sha256": file_sha256(paths.text_layout),
            "content_sha256": file_sha256(paths.content),
            "narrative_sha256": file_sha256(paths.narrative),
            "asset_hashes": asset_records,
            "story_archetype": docs["narrative"].get("story_archetype"),
            "narrative_summary": docs["narrative"].get("main_message"),
            "narrative_summary_sha256": canonical_sha256(docs["narrative"].get("main_message")),
            "hero_and_evidence_roles": role_summary,
        },
        "documents": docs,
        "paths": paths,
    }


def serializable_bundle_lock(bundle: Mapping[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in bundle.items() if key not in {"documents", "paths"}}


def verify_bundle_manifest(manifest: Mapping[str, Any]) -> None:
    current = load_react_bundle()
    if manifest.get("source_bundle_sha256") != current["source_bundle_sha256"]:
        raise VisualDesignV0Error("Input bundle hash was tampered with or inputs changed")
    locked = manifest.get("locked_inputs", {})
    if locked != current["locked_identity"]:
        raise VisualDesignV0Error("Locked input identity differs from current verified bundle")


def component_catalog(protected: Mapping[str, Any]) -> dict[str, str]:
    catalog: dict[str, str] = {}
    for region in protected.get("text_regions", []):
        catalog[region["region_id"]] = region["region_type"]
        catalog[region["text_block_id"]] = "text_block"
    for asset in protected.get("scientific_assets", []):
        catalog[asset["source_id"]] = "scientific_asset"
        catalog[asset["layout_object_id"]] = "visual_region"
    for section in protected.get("hierarchy", {}).get("macro_sections", []):
        catalog[section["section_id"]] = "macro_section"
        for subsection in section.get("subsections", []):
            catalog[subsection["subsection_id"]] = "subsection"
            for primitive_id in subsection.get("primitive_ids", []):
                catalog[primitive_id] = "primitive"
    for fragment in protected.get("fragments", []):
        catalog[fragment["fragment_id"]] = "fragment"
    return catalog


def assert_known_components(references: Iterable[Mapping[str, Any]], protected: Mapping[str, Any]) -> None:
    catalog = component_catalog(protected)
    for reference in references:
        component_id = reference.get("component_id")
        if component_id not in catalog:
            raise VisualDesignV0Error(f"Unknown protected component: {component_id}")
        if reference.get("component_kind") != catalog[component_id]:
            raise VisualDesignV0Error(f"Component kind mismatch for {component_id}")


def iter_strings(value: Any) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        for child in value.values():
            yield from iter_strings(child)
    elif isinstance(value, list):
        for child in value:
            yield from iter_strings(child)


def reject_direct_patches(value: Any) -> None:
    def visit(node: Any) -> None:
        if isinstance(node, Mapping):
            for key, child in node.items():
                if str(key) in _FORBIDDEN_COORDINATE_KEYS:
                    raise VisualDesignV0Error(f"Direct geometry/SVG patch field is forbidden: {key}")
                visit(child)
        elif isinstance(node, list):
            for child in node:
                visit(child)
        elif isinstance(node, str) and _FORBIDDEN_PATCH.search(node):
            raise VisualDesignV0Error("Direct SVG/coordinate patch text is forbidden")
    visit(value)


def numeric_tokens(text: str) -> list[str]:
    return [match.group(0) for match in _NUMBER.finditer(text)]


def write_artifact(path: Path, value: Mapping[str, Any]) -> None:
    assert_v0_output_path(path)
    write_json_atomic(path.resolve(), dict(value))


def assert_v0_output_path(path: Path) -> None:
    path = path.resolve()
    output_root = V0_OUTPUT_ROOT.resolve()
    if path != output_root and output_root not in path.parents:
        raise VisualDesignV0Error(f"V0 output must remain inside {output_root}: {path}")
