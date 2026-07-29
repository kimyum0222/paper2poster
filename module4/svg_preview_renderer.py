#!/usr/bin/env python3
"""Rasterize an immutable poster.svg into a high-resolution PNG preview."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
from importlib import metadata
import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile
from typing import Any
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET


MODULE4_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = MODULE4_ROOT.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module3.common import (  # noqa: E402
    file_sha256,
    validation_errors,
    write_json_atomic,
)


DEFAULT_MANIFEST_SCHEMA_PATH = (
    MODULE4_ROOT / "schemas" / "preview-manifest.schema.json"
)
PREVIEW_MANIFEST_SCHEMA_VERSION = "1.0.0"
DEFAULT_DPI = 150.0
DEFAULT_MAX_PIXELS = 100_000_000
MAX_CAIRO_DIMENSION = 32_767
CSS_PIXELS_PER_INCH = 96.0
SVG_NAMESPACE = "http://www.w3.org/2000/svg"
XLINK_HREF = "{http://www.w3.org/1999/xlink}href"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
FORBIDDEN_DECLARATION = re.compile(
    br"<!\s*(?:DOCTYPE|ENTITY)\b",
    re.IGNORECASE,
)
REMOTE_CSS_URL = re.compile(
    rb"(?:url\s*\(\s*['\"]?\s*(?:https?:)?//|"
    rb"@import\s+(?:url\s*\()?\s*['\"]?\s*(?:https?:)?//)",
    re.IGNORECASE,
)
LENGTH_PATTERN = re.compile(
    r"\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)"
    r"(?:[eE][+-]?\d+)?)\s*(px|in|cm|mm|q|pt|pc)?\s*",
    re.IGNORECASE,
)
NUMBER_SPLIT = re.compile(r"[\s,]+")


@dataclass(frozen=True, slots=True)
class SvgDimensions:
    """Intrinsic SVG viewport dimensions expressed as CSS pixels."""

    width_css_px: float
    height_css_px: float
    warnings: tuple[str, ...]


class PreviewRenderError(RuntimeError):
    """Raised when SVG preflight, rasterization, or PNG validation fails."""


class PreviewBackendUnavailable(PreviewRenderError):
    """Raised when the declared CairoSVG dependency cannot be loaded."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _source_label(path: Path) -> str:
    resolved = path.expanduser().resolve()
    try:
        return resolved.relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return resolved.name


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _namespace(tag: str) -> str | None:
    if tag.startswith("{") and "}" in tag:
        return tag[1 : tag.index("}")]
    return None


def _finite_positive(value: str, *, label: str) -> float:
    try:
        number = float(value)
    except ValueError as exc:
        raise PreviewRenderError(
            f"{label} must be numeric"
        ) from exc
    if not math.isfinite(number) or number <= 0:
        raise PreviewRenderError(f"{label} must be finite and positive")
    return number


def _length_to_css_pixels(value: str, *, label: str) -> float:
    match = LENGTH_PATTERN.fullmatch(value)
    if match is None:
        raise PreviewRenderError(
            f"{label} uses an unsupported SVG length: {value!r}"
        )
    number = _finite_positive(match.group(1), label=label)
    unit = (match.group(2) or "px").lower()
    factors = {
        "px": 1.0,
        "in": CSS_PIXELS_PER_INCH,
        "cm": CSS_PIXELS_PER_INCH / 2.54,
        "mm": CSS_PIXELS_PER_INCH / 25.4,
        "q": CSS_PIXELS_PER_INCH / 101.6,
        "pt": CSS_PIXELS_PER_INCH / 72.0,
        "pc": CSS_PIXELS_PER_INCH / 6.0,
    }
    return number * factors[unit]


def _view_box_dimensions(value: str) -> tuple[float, float]:
    parts = [
        part for part in NUMBER_SPLIT.split(value.strip()) if part
    ]
    if len(parts) != 4:
        raise PreviewRenderError(
            "SVG viewBox must contain four finite numbers"
        )
    try:
        values = tuple(float(part) for part in parts)
    except ValueError as exc:
        raise PreviewRenderError(
            "SVG viewBox must contain four finite numbers"
        ) from exc
    if not all(math.isfinite(value) for value in values):
        raise PreviewRenderError(
            "SVG viewBox must contain four finite numbers"
        )
    width, height = values[2], values[3]
    if width <= 0 or height <= 0:
        raise PreviewRenderError(
            "SVG viewBox width and height must be positive"
        )
    return width, height


def _reject_remote_resources(root: ET.Element, raw_svg: bytes) -> None:
    if REMOTE_CSS_URL.search(raw_svg):
        raise PreviewRenderError(
            "remote CSS resources are not allowed during preview rendering"
        )
    for node in root.iter():
        href = node.attrib.get("href") or node.attrib.get(XLINK_HREF)
        if href is None:
            continue
        parsed = urlsplit(href.strip())
        if parsed.scheme in {"http", "https"} or (
            not parsed.scheme and parsed.netloc
        ):
            raise PreviewRenderError(
                "remote SVG resources are not allowed during preview "
                "rendering"
            )


def inspect_svg(
    svg_path: str | Path,
) -> SvgDimensions:
    """Validate SVG structure and return its intrinsic viewport size."""
    resolved = Path(svg_path).expanduser().resolve()
    try:
        raw_svg = resolved.read_bytes()
    except OSError as exc:
        raise PreviewRenderError(
            f"Cannot read SVG '{resolved}': {exc}"
        ) from exc
    if FORBIDDEN_DECLARATION.search(raw_svg):
        raise PreviewRenderError(
            "DOCTYPE and ENTITY declarations are not allowed"
        )
    try:
        root = ET.fromstring(raw_svg)
    except ET.ParseError as exc:
        raise PreviewRenderError(
            f"SVG is not well-formed XML: {exc}"
        ) from exc
    if _local_name(root.tag) != "svg":
        raise PreviewRenderError("SVG root element must be svg")
    if _namespace(root.tag) != SVG_NAMESPACE:
        raise PreviewRenderError(
            f"SVG root namespace must be {SVG_NAMESPACE!r}"
        )
    _reject_remote_resources(root, raw_svg)

    width_value = root.attrib.get("width")
    height_value = root.attrib.get("height")
    warnings: list[str] = []
    if width_value is not None and height_value is not None:
        width_css_px = _length_to_css_pixels(
            width_value,
            label="SVG width",
        )
        height_css_px = _length_to_css_pixels(
            height_value,
            label="SVG height",
        )
    elif width_value is None and height_value is None:
        view_box = root.attrib.get("viewBox")
        if view_box is None:
            raise PreviewRenderError(
                "SVG requires width/height or a valid viewBox"
            )
        width_css_px, height_css_px = _view_box_dimensions(view_box)
        warnings.append(
            "SVG width/height are absent; viewBox units were treated "
            "as CSS pixels"
        )
    else:
        raise PreviewRenderError(
            "SVG width and height must be supplied together"
        )
    return SvgDimensions(
        width_css_px=width_css_px,
        height_css_px=height_css_px,
        warnings=tuple(warnings),
    )


def calculate_output_size(
    dimensions: SvgDimensions,
    *,
    dpi: float = DEFAULT_DPI,
    max_pixels: int = DEFAULT_MAX_PIXELS,
) -> tuple[int, int, tuple[str, ...]]:
    """Calculate a high-resolution PNG size while preserving aspect ratio."""
    if not math.isfinite(dpi) or dpi <= 0 or dpi > 1200:
        raise PreviewRenderError("dpi must be greater than 0 and at most 1200")
    if max_pixels <= 0:
        raise PreviewRenderError("max_pixels must be positive")
    scale = dpi / CSS_PIXELS_PER_INCH
    width = max(1, round(dimensions.width_css_px * scale))
    height = max(1, round(dimensions.height_css_px * scale))
    if width > MAX_CAIRO_DIMENSION or height > MAX_CAIRO_DIMENSION:
        raise PreviewRenderError(
            f"requested PNG {width}x{height} exceeds Cairo's "
            f"{MAX_CAIRO_DIMENSION}px dimension limit"
        )
    pixel_count = width * height
    if pixel_count > max_pixels:
        raise PreviewRenderError(
            f"requested PNG contains {pixel_count} pixels, exceeding "
            f"max_pixels={max_pixels}"
        )
    warnings = list(dimensions.warnings)
    if pixel_count >= 50_000_000:
        warnings.append(
            f"large PNG preview requested: {width}x{height} pixels"
        )
    return width, height, tuple(warnings)


def _load_cairosvg() -> tuple[Any, str]:
    try:
        import cairosvg
    except (ImportError, OSError) as exc:
        raise PreviewBackendUnavailable(
            "CairoSVG backend is unavailable. Install requirements.txt "
            "and the platform Cairo library."
        ) from exc
    try:
        version = metadata.version("CairoSVG")
    except metadata.PackageNotFoundError:
        version = getattr(cairosvg, "__version__", "0.0.0")
    if re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version) is None:
        version = ".".join(
            (re.findall(r"\d+", version) + ["0", "0"])[:3]
        )
    return cairosvg, version


def _validate_png(
    png_path: Path,
    *,
    expected_width: int,
    expected_height: int,
) -> str:
    try:
        signature = png_path.read_bytes()[:8]
    except OSError as exc:
        raise PreviewRenderError(
            f"Cannot read generated PNG '{png_path}': {exc}"
        ) from exc
    if signature != PNG_SIGNATURE:
        raise PreviewRenderError("backend output is not a PNG file")
    try:
        from PIL import Image

        with Image.open(png_path) as image:
            image.load()
            if image.format != "PNG":
                raise PreviewRenderError(
                    "backend output format is not PNG"
                )
            if image.size != (expected_width, expected_height):
                raise PreviewRenderError(
                    "generated PNG dimensions differ from requested size"
                )
            color_mode = image.mode
    except PreviewRenderError:
        raise
    except Exception as exc:
        raise PreviewRenderError(
            f"generated PNG cannot be decoded: {exc}"
        ) from exc
    return color_mode


def validate_preview_manifest(
    manifest: Any,
    *,
    schema_path: str | Path = DEFAULT_MANIFEST_SCHEMA_PATH,
) -> tuple[dict[str, str], ...]:
    """Validate preview_manifest.json against its closed JSON Schema."""
    resolved_schema = Path(schema_path).expanduser().resolve()
    try:
        schema = json.loads(resolved_schema.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PreviewRenderError(
            f"Cannot read preview manifest schema: {exc}"
        ) from exc
    return tuple(
        {
            "path": str(error["path"]),
            "message": str(error["message"]),
        }
        for error in validation_errors(manifest, schema)
    )


def render_svg_preview(
    svg_path: str | Path,
    *,
    output_path: str | Path | None = None,
    manifest_path: str | Path | None = None,
    dpi: float = DEFAULT_DPI,
    max_pixels: int = DEFAULT_MAX_PIXELS,
    generated_at: str | None = None,
    schema_path: str | Path = DEFAULT_MANIFEST_SCHEMA_PATH,
) -> tuple[Path, dict[str, Any]]:
    """Rasterize one SVG to PNG without modifying the source file."""
    resolved_svg_path = Path(svg_path).expanduser().resolve()
    if resolved_svg_path.suffix.lower() != ".svg":
        raise PreviewRenderError("input path must end with .svg")
    if not resolved_svg_path.is_file():
        raise PreviewRenderError(
            f"SVG input does not exist: {resolved_svg_path}"
        )
    resolved_output_path = (
        Path(output_path).expanduser().resolve()
        if output_path is not None
        else resolved_svg_path.with_name("preview.png")
    )
    resolved_manifest_path = (
        Path(manifest_path).expanduser().resolve()
        if manifest_path is not None
        else resolved_svg_path.with_name("preview_manifest.json")
    )
    if resolved_output_path.suffix.lower() != ".png":
        raise PreviewRenderError("output path must end with .png")
    if resolved_manifest_path.suffix.lower() != ".json":
        raise PreviewRenderError("manifest path must end with .json")
    if resolved_output_path in {
        resolved_svg_path,
        resolved_manifest_path,
    } or resolved_manifest_path == resolved_svg_path:
        raise PreviewRenderError(
            "input, PNG output, and manifest paths must be distinct"
        )

    source_hash_before = file_sha256(resolved_svg_path)
    dimensions = inspect_svg(resolved_svg_path)
    width, height, warnings = calculate_output_size(
        dimensions,
        dpi=dpi,
        max_pixels=max_pixels,
    )
    cairosvg, backend_version = _load_cairosvg()
    resolved_output_path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{resolved_output_path.stem}-",
        suffix=".png",
        dir=resolved_output_path.parent,
    )
    os.close(descriptor)
    temporary_path = Path(temporary_name)
    try:
        try:
            cairosvg.svg2png(
                url=str(resolved_svg_path),
                write_to=str(temporary_path),
                dpi=dpi,
                output_width=width,
                output_height=height,
                unsafe=False,
            )
        except Exception as exc:
            raise PreviewRenderError(
                f"CairoSVG rasterization failed: {exc}"
            ) from exc
        color_mode = _validate_png(
            temporary_path,
            expected_width=width,
            expected_height=height,
        )
        os.replace(temporary_path, resolved_output_path)
    finally:
        if temporary_path.exists():
            temporary_path.unlink()

    source_hash_after = file_sha256(resolved_svg_path)
    if source_hash_after != source_hash_before:
        raise PreviewRenderError(
            "source SVG changed during preview generation"
        )
    manifest: dict[str, Any] = {
        "artifact_type": "paper2poster.preview_manifest",
        "schema_version": PREVIEW_MANIFEST_SCHEMA_VERSION,
        "source_svg_path": _source_label(resolved_svg_path),
        "source_svg_sha256": source_hash_before,
        "output_png_path": _source_label(resolved_output_path),
        "output_png_sha256": file_sha256(resolved_output_path),
        "render_backend": "cairosvg",
        "render_backend_version": backend_version,
        "image_size": {
            "width": width,
            "height": height,
            "unit": "px",
            "color_mode": color_mode,
        },
        "dpi": float(dpi),
        "timestamp": generated_at or _utc_now(),
        "warnings": list(warnings),
    }
    manifest_errors = validate_preview_manifest(
        manifest,
        schema_path=schema_path,
    )
    if manifest_errors:
        details = "; ".join(
            f"{error['path']}: {error['message']}"
            for error in manifest_errors[:10]
        )
        raise PreviewRenderError(
            f"generated preview manifest violates schema: {details}"
        )
    write_json_atomic(resolved_manifest_path, manifest)
    return resolved_output_path, manifest


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Rasterize poster.svg to a high-resolution preview.png using "
            "CairoSVG without modifying the SVG or evaluating its design."
        )
    )
    parser.add_argument("svg", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--dpi", type=float, default=DEFAULT_DPI)
    parser.add_argument(
        "--max-pixels",
        type=int,
        default=DEFAULT_MAX_PIXELS,
    )
    parser.add_argument(
        "--schema",
        type=Path,
        default=DEFAULT_MANIFEST_SCHEMA_PATH,
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_argument_parser().parse_args(argv)
    try:
        output_path, manifest = render_svg_preview(
            args.svg,
            output_path=args.output,
            manifest_path=args.manifest,
            dpi=args.dpi,
            max_pixels=args.max_pixels,
            schema_path=args.schema,
        )
    except PreviewRenderError as exc:
        raise SystemExit(str(exc)) from exc
    print(
        json.dumps(
            {
                "preview_path": _source_label(output_path),
                "backend": manifest["render_backend"],
                "width": manifest["image_size"]["width"],
                "height": manifest["image_size"]["height"],
                "warnings": len(manifest["warnings"]),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
