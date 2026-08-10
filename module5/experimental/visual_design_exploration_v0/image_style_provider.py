"""Provider boundaries for Module 5 visual-design exploration.

Only adapters in this module may invoke an external process. Full-poster
generative providers are kept distinct from the legacy deterministic style
baselines, which draw only content-free fills, borders, dividers, shadows, and
emphasis surfaces.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import shlex
import subprocess
from typing import Any, Mapping

from PIL import Image, ImageChops, ImageDraw

from module3.common import load_json_object

from .common import PACKAGE_ROOT, PROJECT_ROOT, VisualDesignV0Error, relative_path, validate_schema
from .prepare_content_locked_mockup import _save_png_atomic


PROVIDER_STATUSES = (
    "generated",
    "provider_unavailable",
    "generation_failed",
    "validation_failed",
)
ALLOWED_CAPABILITIES = {
    "solid_fill",
    "linear_gradient",
    "rounded_rectangle",
    "border",
    "accent_line",
    "divider",
    "simple_geometric_pattern",
    "subtle_shadow",
    "simple_connector",
    "hero_background_emphasis",
}
CONFIG_PATH = PACKAGE_ROOT / "image_style_provider_config.json"
FULL_POSTER_CONFIG_PATH = PACKAGE_ROOT / "full_poster_provider_config.json"
FULL_POSTER_VARIANTS = ("refined_academic", "editorial_scientific", "modern_conference")


@dataclass(frozen=True)
class StyleProviderRequest:
    request: Mapping[str, Any]
    request_path: Path
    style_base_path: Path
    editable_mask_path: Path
    protected_mask_path: Path
    content_reference_path: Path
    output_path: Path


@dataclass(frozen=True)
class StyleProviderOutcome:
    status: str
    provider_id: str
    provider_version: str
    model_id: str
    model_version: str
    raw_output_path: Path | None = None
    supports_hard_mask: bool = False
    deterministic_generation: bool = False
    generation_backend: str = "unavailable"
    used_design_capabilities: tuple[str, ...] = field(default_factory=tuple)
    implemented_design_actions: tuple[str, ...] = field(default_factory=tuple)
    non_color_action_categories: tuple[str, ...] = field(default_factory=tuple)
    content_safety_attestation: bool = False
    geometry_preservation_attestation: bool = False
    warnings: tuple[dict[str, str], ...] = field(default_factory=tuple)
    errors: tuple[dict[str, str], ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if self.status not in PROVIDER_STATUSES:
            raise ValueError(f"Unknown provider status: {self.status}")


class ImageStyleProvider(ABC):
    """Supplier-neutral interface for a style-only background generator."""

    @abstractmethod
    def generate_styled_background(
        self, provider_request: StyleProviderRequest
    ) -> StyleProviderOutcome:
        """Generate a background containing no text or scientific content."""


@dataclass(frozen=True)
class FullPosterProviderOutcome:
    """Result of a true full-poster generative provider invocation."""

    status: str
    provider_id: str
    provider_version: str
    model_id: str
    model_version: str
    invocation_mode: str
    output_paths: Mapping[str, Path] = field(default_factory=dict)
    warnings: tuple[dict[str, str], ...] = field(default_factory=tuple)
    errors: tuple[dict[str, str], ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if self.status not in PROVIDER_STATUSES:
            raise ValueError(f"Unknown full-poster provider status: {self.status}")
        if set(self.output_paths) - set(FULL_POSTER_VARIANTS):
            raise ValueError("Full-poster provider returned an unknown variant")


class FullPosterImageGenerationProvider(ABC):
    """Interface implemented only by generative visual-design providers."""

    @abstractmethod
    def generate_full_poster_mockups(
        self, request_path: Path, output_dir: Path
    ) -> FullPosterProviderOutcome:
        """Generate all required full-poster visual-design variants."""


class ConfiguredFullPosterProvider(FullPosterImageGenerationProvider):
    """Invoke a trusted full-poster generator configured through environment.

    The command receives a validated request plus output directory and must
    publish the three fixed PNG names. Credentials and command text are never
    serialized or logged.
    """

    def __init__(self, config: Mapping[str, Any]) -> None:
        self.config = dict(config)
        if self.config.get("provider_type") != "generative_visual_design_provider":
            raise VisualDesignV0Error("Full-poster generation requires a generative provider type")

    def generate_full_poster_mockups(
        self, request_path: Path, output_dir: Path
    ) -> FullPosterProviderOutcome:
        variable = self.config["command_environment_variable"]
        command_value = os.environ.get(variable)
        common = {
            "provider_id": self.config["provider_id"], "provider_version": self.config["provider_version"],
            "model_id": self.config["model_id"], "model_version": self.config["model_version"],
            "invocation_mode": "configured_command",
        }
        if not command_value:
            return FullPosterProviderOutcome(
                status="provider_unavailable", **common,
                errors=({"code": "GEN_IMAGE_PROVIDER_UNAVAILABLE", "message": f"Environment variable {variable} is not configured."},),
            )
        command = shlex.split(command_value)
        if not command:
            return FullPosterProviderOutcome(
                status="provider_unavailable", **common,
                errors=({"code": "GEN_IMAGE_PROVIDER_UNAVAILABLE", "message": "Configured full-poster provider command is empty."},),
            )
        relative_path(request_path); relative_path(output_dir)
        try:
            completed = subprocess.run(
                [*command, "--request", str(request_path), "--output-dir", str(output_dir)],
                cwd=PROJECT_ROOT, check=False, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, timeout=1800,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return FullPosterProviderOutcome(
                status="generation_failed", **common,
                errors=({"code": "GEN_IMAGE_PROVIDER_FAILED", "message": f"Configured provider failed with {type(exc).__name__}."},),
            )
        names = {variant: output_dir / f"mockup_{variant}.png" for variant in FULL_POSTER_VARIANTS}
        if completed.returncode != 0 or any(not path.is_file() for path in names.values()):
            return FullPosterProviderOutcome(
                status="generation_failed", **common,
                errors=({"code": "GEN_IMAGE_PROVIDER_INCOMPLETE", "message": "Configured provider did not publish all three mockups."},),
            )
        return FullPosterProviderOutcome(status="generated", output_paths=names, **common)


def load_full_poster_provider_config() -> dict[str, Any]:
    config = load_json_object(FULL_POSTER_CONFIG_PATH)
    validate_schema(config, "full-poster-provider-config.schema.json")
    return config


def full_poster_provider_metadata(requested: str) -> tuple[str, dict[str, Any]]:
    config = load_full_poster_provider_config()
    name = config["default_provider"] if requested == "configured" else requested
    provider = config["providers"].get(name)
    if provider is None:
        raise VisualDesignV0Error(f"Unknown full-poster provider: {name}")
    if provider["provider_type"] != "generative_visual_design_provider":
        raise VisualDesignV0Error(
            f"Provider {name} is {provider['provider_type']} and cannot generate visual-design mockups"
        )
    return name, dict(provider)


def _pixel_bbox(
    bbox: Mapping[str, Any], canvas: Mapping[str, Any], size: tuple[int, int]
) -> tuple[int, int, int, int]:
    scale_x = size[0] / float(canvas["geometry_width"])
    scale_y = size[1] / float(canvas["geometry_height"])
    x0 = round(float(bbox["x"]) * scale_x)
    y0 = round(float(bbox["y"]) * scale_y)
    x1 = round((float(bbox["x"]) + float(bbox["width"])) * scale_x)
    y1 = round((float(bbox["y"]) + float(bbox["height"])) * scale_y)
    return max(0, x0), max(0, y0), min(size[0], x1), min(size[1], y1)


def _vertical_gradient(size: tuple[int, int], top: str, bottom: str) -> Image.Image:
    def rgb(value: str) -> tuple[int, int, int]:
        value = value.lstrip("#")
        return tuple(int(value[index:index + 2], 16) for index in (0, 2, 4))  # type: ignore[return-value]

    start, end = rgb(top), rgb(bottom)
    strip = Image.new("RGB", (1, size[1]))
    pixels = []
    denominator = max(1, size[1] - 1)
    for row in range(size[1]):
        ratio = row / denominator
        pixels.append(tuple(round(start[channel] * (1 - ratio) + end[channel] * ratio) for channel in range(3)))
    strip.putdata(pixels)
    return strip.resize(size, Image.Resampling.NEAREST)


def _horizontal_gradient(size: tuple[int, int], left: str, right: str) -> Image.Image:
    return _vertical_gradient((size[1], size[0]), left, right).transpose(Image.Transpose.ROTATE_90)


class LocalConservativeStyleProviderV2(ImageStyleProvider):
    """Deterministic, content-free editorial treatment for a neutral base.

    The adapter intentionally produces an unmasked candidate.  The core V2
    pipeline owns hard-mask enforcement and can therefore measure how much of
    the proposed treatment survives the content protection boundary.
    """

    def __init__(self, config: Mapping[str, Any]) -> None:
        self.config = dict(config)

    def generate_styled_background(
        self, provider_request: StyleProviderRequest
    ) -> StyleProviderOutcome:
        request = provider_request.request
        if request.get("variant") != "conservative":
            return StyleProviderOutcome(
                status="generation_failed", provider_id=self.config["provider_id"],
                provider_version=self.config["provider_version"], model_id=self.config["model_id"],
                model_version=self.config["model_version"], generation_backend="local_procedural_v2",
                errors=({"code": "UNSUPPORTED_VARIANT", "message": "The local V2 provider supports conservative only."},),
            )

        base = Image.open(provider_request.style_base_path).convert("RGB")
        canvas = request["canvas"]
        size = base.size
        if size != (canvas["width_px"], canvas["height_px"]):
            raise VisualDesignV0Error("Neutral base dimensions differ from the request Canvas")

        records = [item for item in request["source_artifacts"] if item["role"] == "design_freedom_map"]
        if len(records) != 1:
            raise VisualDesignV0Error("V2 provider requires exactly one design freedom map")
        map_path = (PROJECT_ROOT / records[0]["path"]).resolve()
        relative_path(map_path)
        design_map = load_json_object(map_path)
        regions = design_map["regions"]
        by_type: dict[str, list[Mapping[str, Any]]] = {}
        for region in regions:
            by_type.setdefault(region["region_type"], []).append(region)

        candidate = _vertical_gradient(size, "#f8fafc", "#eaf0f6")
        draw = ImageDraw.Draw(candidate, "RGBA")
        scale = size[0] / float(canvas["geometry_width"])
        radius = max(8, round(4.0 * scale))
        thin = max(2, round(0.35 * scale))
        accent = max(4, round(0.9 * scale))

        # 1) Global header: deep restrained gradient plus sparse geometric rhythm.
        for region in by_type.get("global_header", []):
            box = _pixel_bbox(region["bbox"], canvas, size)
            gradient = _horizontal_gradient((box[2] - box[0], box[3] - box[1]), "#183a67", "#315f96")
            candidate.paste(gradient, box[:2])
            spacing = max(38, round(11 * scale))
            dot = max(2, round(0.55 * scale))
            motif_limit = box[0] + round((box[2] - box[0]) * 0.18)
            for x in range(box[0] + spacing, motif_limit, spacing):
                for y in range(box[1] + spacing, box[3] - spacing, spacing):
                    draw.ellipse((x - dot, y - dot, x + dot, y + dot), fill=(255, 255, 255, 38))
            for x in range(box[2] - spacing, box[2] - round((box[2] - box[0]) * 0.18), -spacing):
                for y in range(box[1] + spacing // 2, box[3] - spacing, spacing):
                    draw.ellipse((x - dot, y - dot, x + dot, y + dot), fill=(255, 255, 255, 30))
            draw.line((box[0], box[3] - accent, box[2], box[3] - accent), fill=(126, 176, 224, 175), width=accent)

        # 2) Panels: shared geometry, differentiated editorial hierarchy.
        columns = sorted(by_type.get("column_panel", []), key=lambda item: float(item["bbox"]["x"]))
        for index, region in enumerate(columns):
            box = _pixel_bbox(region["bbox"], canvas, size)
            shadow_offset = max(5, round(1.2 * scale))
            shadow = (box[0] + shadow_offset, box[1] + shadow_offset, box[2] + shadow_offset, box[3] + shadow_offset)
            shadow_alpha = 28 if index == len(columns) // 2 else 16
            draw.rounded_rectangle(shadow, radius=radius, fill=(24, 58, 103, shadow_alpha))
            fill = (248, 251, 255, 255) if index == len(columns) // 2 else (255, 255, 255, 255)
            outline = (48, 93, 145, 155) if index == len(columns) // 2 else (108, 130, 153, 105)
            draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=thin)

        for region in by_type.get("macro_panel_surface", []):
            box = _pixel_bbox(region["bbox"], canvas, size)
            draw.rounded_rectangle(box, radius=radius, fill=(255, 255, 255, 238), outline=(122, 143, 163, 82), width=thin)

        # 3) Macro headers: dimensional blue rhythm and a fine accent rule.
        for region in by_type.get("macro_header_surface", []):
            box = _pixel_bbox(region["bbox"], canvas, size)
            layer = _horizontal_gradient((box[2] - box[0], box[3] - box[1]), "#1f4779", "#3b6da2")
            mask = Image.new("L", layer.size, 0)
            ImageDraw.Draw(mask).rounded_rectangle((0, 0, layer.width - 1, layer.height - 1), radius=radius, fill=255)
            candidate.paste(layer, box[:2], mask)
            draw.line((box[0] + radius, box[3] - accent, box[2] - radius, box[3] - accent), fill=(145, 194, 235, 190), width=accent)

        # 4) Primitive surfaces use a limited shared vocabulary.
        surface_styles = {
            "comparison_cell_surface": ((238, 245, 252, 235), (71, 119, 166, 110)),
            "evidence_surface": ((235, 244, 251, 240), (55, 109, 163, 130)),
            "takeaway_surface": ((229, 240, 249, 245), (40, 93, 145, 145)),
            "limitation_surface": ((247, 244, 239, 245), (149, 128, 97, 115)),
            "example_surface": ((244, 248, 252, 235), (91, 122, 151, 100)),
        }
        for region_type, (fill, outline) in surface_styles.items():
            for region in by_type.get(region_type, []):
                box = _pixel_bbox(region["bbox"], canvas, size)
                draw.rounded_rectangle(box, radius=max(5, radius // 2), fill=fill, outline=outline, width=thin)
                draw.rectangle((box[0], box[1], min(box[2], box[0] + accent), box[3]), fill=(42, 91, 143, 150))

        # 5/6) Light dividers and sparse gutter/margin rhythm.
        for region in by_type.get("gutter_margin", []):
            box = _pixel_bbox(region["bbox"], canvas, size)
            if box[2] - box[0] < box[3] - box[1]:
                x = (box[0] + box[2]) // 2
                draw.line((x, box[1], x, box[3]), fill=(53, 96, 139, 45), width=thin)
                step = max(44, round(14 * scale))
                for y in range(box[1] + step, box[3] - step, step):
                    draw.ellipse((x - thin, y - thin, x + thin, y + thin), fill=(53, 96, 139, 70))
            else:
                step = max(48, round(16 * scale))
                for x in range(box[0] + step, box[2] - step, step):
                    draw.ellipse((x - thin, box[1] + thin, x + thin, box[1] + 3 * thin), fill=(53, 96, 139, 45))

        # 7) Hero emphasis is a background halo only; the figure bbox is unchanged.
        for region in by_type.get("hero_frame", []):
            box = _pixel_bbox(region["bbox"], canvas, size)
            expansion = max(12, round(3.2 * scale))
            outer = (max(0, box[0] - expansion), max(0, box[1] - expansion), min(size[0], box[2] + expansion), min(size[1], box[3] + expansion))
            draw.rounded_rectangle(outer, radius=radius * 2, fill=(207, 226, 244, 92), outline=(42, 91, 143, 155), width=max(thin, 3))
            inner = max(4, round(1.0 * scale))
            draw.rounded_rectangle((box[0] - inner, box[1] - inner, box[2] + inner, box[3] + inner), radius=radius, outline=(92, 145, 193, 135), width=thin)

        _save_png_atomic(candidate, provider_request.output_path)
        return StyleProviderOutcome(
            status="generated", provider_id=self.config["provider_id"],
            provider_version=self.config["provider_version"], model_id=self.config["model_id"],
            model_version=self.config["model_version"], raw_output_path=provider_request.output_path,
            supports_hard_mask=False, deterministic_generation=True,
            generation_backend="local_procedural_v2",
            used_design_capabilities=(
                "solid_fill", "linear_gradient", "rounded_rectangle", "border", "accent_line",
                "divider", "simple_geometric_pattern", "subtle_shadow", "hero_background_emphasis",
            ),
            implemented_design_actions=(
                "global_header_treatment", "panel_hierarchy", "macro_header_treatment",
                "primitive_surfaces", "divider_border_system", "background_rhythm", "hero_emphasis",
            ),
            non_color_action_categories=("motif", "accent_rule", "border_system", "hero_halo", "divider"),
            content_safety_attestation=True, geometry_preservation_attestation=True,
        )


class LocalConservativeStyleProvider(ImageStyleProvider):
    """Deterministic provider limited to an auditable flat-SVG vocabulary."""

    def __init__(self, config: Mapping[str, Any]) -> None:
        self.config = dict(config)

    def generate_styled_background(
        self, provider_request: StyleProviderRequest
    ) -> StyleProviderOutcome:
        request = provider_request.request
        if request.get("variant") != "conservative":
            return StyleProviderOutcome(
                status="generation_failed",
                provider_id=self.config["provider_id"],
                provider_version=self.config["provider_version"],
                model_id=self.config["model_id"],
                model_version=self.config["model_version"],
                generation_backend="local_procedural",
                errors=({"code": "UNSUPPORTED_VARIANT", "message": "The local V0 provider supports conservative only."},),
            )

        base = Image.open(provider_request.style_base_path).convert("RGB")
        editable = Image.open(provider_request.editable_mask_path).convert("L")
        protected = Image.open(provider_request.protected_mask_path).convert("L")
        if base.size != editable.size or base.size != protected.size:
            raise VisualDesignV0Error("Provider input dimensions differ")
        if ImageChops.add(editable, protected, scale=1.0, offset=-255).getbbox() is not None:
            raise VisualDesignV0Error("Provider masks are not complementary")

        size = base.size
        canvas = request["canvas"]
        candidate = _vertical_gradient(size, "#f6f9fc", "#e9f0f8")
        draw = ImageDraw.Draw(candidate, "RGBA")
        scale = size[0] / float(canvas["geometry_width"])
        radius = max(8, round(4.0 * scale))
        thin = max(2, round(0.45 * scale))
        accent = max(4, round(1.0 * scale))
        shadow_offset = max(7, round(1.8 * scale))

        regions = list(request.get("style_regions", []))
        # Structural panels receive one shared editorial surface treatment.
        for region in regions:
            if region["component_kind"] not in {"Column", "MacroSection"}:
                continue
            box = _pixel_bbox(region["bbox"], canvas, size)
            shadow = (box[0] + shadow_offset, box[1] + shadow_offset, box[2] + shadow_offset, box[3] + shadow_offset)
            draw.rounded_rectangle(shadow, radius=radius, fill=(31, 41, 51, 18))
            draw.rounded_rectangle(box, radius=radius, fill=(255, 255, 255, 255), outline=(36, 79, 136, 105), width=thin)

        # Restore the established blue rhythm, then add a restrained accent.
        for region in regions:
            kind = region["component_kind"]
            box = _pixel_bbox(region["bbox"], canvas, size)
            if kind in {"Header", "MacroHeader"}:
                draw.rounded_rectangle(box, radius=radius if kind == "MacroHeader" else 0, fill=(36, 79, 136, 255))
                y = max(box[1], box[3] - accent)
                draw.rectangle((box[0], y, box[2], box[3]), fill=(105, 154, 205, 125))
            elif kind == "Subsection":
                line_x = min(box[2], box[0] + accent)
                draw.rectangle((box[0], box[1], line_x, box[3]), fill=(36, 79, 136, 105))

        # Hero/evidence emphasis is derived only from generic placement roles.
        for region in regions:
            emphasis = region["emphasis_role"]
            if emphasis not in {"hero", "evidence"}:
                continue
            box = _pixel_bbox(region["bbox"], canvas, size)
            expansion = max(10, round((3.5 if emphasis == "hero" else 2.5) * scale))
            expanded = (
                max(0, box[0] - expansion), max(0, box[1] - expansion),
                min(size[0], box[2] + expansion), min(size[1], box[3] + expansion),
            )
            fill = (226, 237, 248, 230) if emphasis == "hero" else (238, 243, 249, 210)
            outline = (36, 79, 136, 170 if emphasis == "hero" else 105)
            draw.rounded_rectangle(expanded, radius=radius, fill=fill, outline=outline, width=thin)

        # Dividers reinforce left-to-right reading without adding components.
        columns = [region for region in regions if region["component_kind"] == "Column"]
        columns.sort(key=lambda region: float(region["bbox"]["x"]))
        for left, right in zip(columns, columns[1:]):
            x_mm = (float(left["bbox"]["x"]) + float(left["bbox"]["width"]) + float(right["bbox"]["x"])) / 2
            x = round(x_mm * scale)
            y0 = round(float(left["bbox"]["y"]) * size[1] / float(canvas["geometry_height"]))
            y1 = round((float(left["bbox"]["y"]) + float(left["bbox"]["height"])) * size[1] / float(canvas["geometry_height"]))
            draw.line((x, y0, x, y1), fill=(36, 79, 136, 40), width=thin)

        # Native hard mask: protected pixels are copied from the exact style base.
        output = Image.composite(candidate, base, editable)
        _save_png_atomic(output, provider_request.output_path)
        return StyleProviderOutcome(
            status="generated",
            provider_id=self.config["provider_id"],
            provider_version=self.config["provider_version"],
            model_id=self.config["model_id"],
            model_version=self.config["model_version"],
            raw_output_path=provider_request.output_path,
            supports_hard_mask=True,
            deterministic_generation=True,
            generation_backend="local_procedural",
            used_design_capabilities=(
                "solid_fill", "linear_gradient", "rounded_rectangle", "border",
                "accent_line", "divider", "subtle_shadow", "hero_background_emphasis",
            ),
            content_safety_attestation=True,
            geometry_preservation_attestation=True,
        )


class UnavailableStyleProvider(ImageStyleProvider):
    def __init__(self, provider_id: str = "paper2poster.unavailable") -> None:
        self.provider_id = provider_id

    def generate_styled_background(
        self, provider_request: StyleProviderRequest
    ) -> StyleProviderOutcome:
        del provider_request
        return StyleProviderOutcome(
            status="provider_unavailable",
            provider_id=self.provider_id,
            provider_version="1.0.0",
            model_id="unavailable",
            model_version="unavailable",
            generation_backend="unavailable",
            errors=({"code": "IMAGE_STYLE_PROVIDER_UNAVAILABLE", "message": "No configured image style provider is available."},),
        )


class ConfiguredCommandStyleProvider(ImageStyleProvider):
    """Adapter for a trusted command configured through the environment.

    The command receives only `--request` and `--output`.  It must write a PNG
    and a sibling `<output>.provider.json` safety attestation.  The command,
    inherited environment, and credentials are never serialized.
    """

    def __init__(self, config: Mapping[str, Any]) -> None:
        self.config = dict(config)

    def generate_styled_background(
        self, provider_request: StyleProviderRequest
    ) -> StyleProviderOutcome:
        variable = self.config["command_environment_variable"]
        command_value = os.environ.get(variable)
        if not command_value:
            return UnavailableStyleProvider(self.config["provider_id"]).generate_styled_background(provider_request)
        command = shlex.split(command_value)
        if not command:
            return UnavailableStyleProvider(self.config["provider_id"]).generate_styled_background(provider_request)
        relative_path(provider_request.request_path)
        relative_path(provider_request.output_path)
        try:
            completed = subprocess.run(
                [*command, "--request", str(provider_request.request_path), "--output", str(provider_request.output_path)],
                cwd=PROJECT_ROOT,
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=600,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return StyleProviderOutcome(
                status="generation_failed", provider_id=self.config["provider_id"], provider_version=self.config["provider_version"],
                model_id="configured-command", model_version="unknown", generation_backend="configured_command",
                errors=({"code": "PROVIDER_COMMAND_FAILED", "message": f"Configured provider process failed: {type(exc).__name__}."},),
            )
        if completed.returncode != 0 or not provider_request.output_path.is_file():
            return StyleProviderOutcome(
                status="generation_failed", provider_id=self.config["provider_id"], provider_version=self.config["provider_version"],
                model_id="configured-command", model_version="unknown", generation_backend="configured_command",
                errors=({"code": "PROVIDER_COMMAND_NONZERO", "message": "Configured provider did not publish a successful PNG."},),
            )
        sidecar = provider_request.output_path.with_suffix(".provider.json")
        try:
            metadata = load_json_object(sidecar)
        except Exception:
            if sidecar.is_file():
                sidecar.unlink()
            return StyleProviderOutcome(
                status="validation_failed", provider_id=self.config["provider_id"], provider_version=self.config["provider_version"],
                model_id="configured-command", model_version="unknown", raw_output_path=provider_request.output_path,
                generation_backend="configured_command",
                errors=({"code": "PROVIDER_ATTESTATION_MISSING", "message": "Configured provider safety attestation is missing or invalid."},),
            )
        sidecar.unlink()
        allowed_metadata = {
            "model_id", "model_version", "supports_hard_mask",
            "deterministic_generation", "used_design_capabilities",
            "content_safety_attestation", "geometry_preservation_attestation",
        }
        if set(metadata) - allowed_metadata:
            return StyleProviderOutcome(
                status="validation_failed", provider_id=self.config["provider_id"], provider_version=self.config["provider_version"],
                model_id="configured-command", model_version="unknown", raw_output_path=provider_request.output_path,
                generation_backend="configured_command",
                errors=({"code": "PROVIDER_ATTESTATION_UNKNOWN_FIELD", "message": "Configured provider attestation contains forbidden fields."},),
            )
        capabilities = tuple(metadata.get("used_design_capabilities", []))
        return StyleProviderOutcome(
            status="generated", provider_id=self.config["provider_id"], provider_version=self.config["provider_version"],
            model_id=str(metadata.get("model_id", "configured-command")), model_version=str(metadata.get("model_version", "unknown")),
            raw_output_path=provider_request.output_path,
            supports_hard_mask=bool(metadata.get("supports_hard_mask", False)),
            deterministic_generation=bool(metadata.get("deterministic_generation", False)),
            generation_backend="configured_command", used_design_capabilities=capabilities,
            content_safety_attestation=metadata.get("content_safety_attestation") is True,
            geometry_preservation_attestation=metadata.get("geometry_preservation_attestation") is True,
        )


def resolve_provider(requested: str) -> tuple[str, ImageStyleProvider]:
    config = load_json_object(CONFIG_PATH)
    validate_schema(config, "image-style-provider-config.schema.json")
    provider_name = config["default_provider"] if requested == "configured" else requested
    providers = config["providers"]
    if provider_name == "unavailable":
        return provider_name, UnavailableStyleProvider()
    if provider_name == "local-conservative":
        return provider_name, LocalConservativeStyleProvider(providers[provider_name])
    if provider_name == "local-conservative-v2":
        return provider_name, LocalConservativeStyleProviderV2(providers[provider_name])
    if provider_name == "command":
        return provider_name, ConfiguredCommandStyleProvider(providers[provider_name])
    raise VisualDesignV0Error(f"Unknown Image Style Provider: {provider_name}")
