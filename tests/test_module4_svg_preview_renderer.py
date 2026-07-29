from __future__ import annotations

import base64
from io import BytesIO
import json
from pathlib import Path
import sys
import tempfile
import unittest

from jsonschema import Draft202012Validator
from PIL import Image


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module3.common import validation_errors  # noqa: E402
from module4.svg_preview_renderer import (  # noqa: E402
    DEFAULT_MANIFEST_SCHEMA_PATH,
    PreviewRenderError,
    calculate_output_size,
    inspect_svg,
    render_svg_preview,
    validate_preview_manifest,
)
from tests.test_module4_layout_engine import GENERATED_AT  # noqa: E402


def embedded_red_png() -> str:
    buffer = BytesIO()
    Image.new("RGB", (8, 8), (230, 20, 20)).save(
        buffer,
        format="PNG",
    )
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def visible_elements_svg() -> str:
    return f"""\
<svg xmlns="http://www.w3.org/2000/svg"
     width="200px" height="100px" viewBox="0 0 200 100">
  <rect x="0" y="0" width="200" height="100" fill="white"/>
  <image x="10" y="10" width="40" height="40"
         href="data:image/png;base64,{embedded_red_png()}"/>
  <text x="70" y="42" font-family="sans-serif" font-size="22"
        fill="black">Visible Text</text>
</svg>
"""


class Module4SvgPreviewRendererTest(unittest.TestCase):
    def setUp(self) -> None:
        self.schema = json.loads(
            DEFAULT_MANIFEST_SCHEMA_PATH.read_text(encoding="utf-8")
        )

    def test_normal_svg_conversion_and_manifest(self) -> None:
        Draft202012Validator.check_schema(self.schema)
        example = json.loads(
            (
                PROJECT_ROOT
                / "module4"
                / "examples"
                / "preview_manifest.example.json"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(validation_errors(example, self.schema), [])

        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            svg_path = root / "poster.svg"
            source = visible_elements_svg()
            svg_path.write_text(source, encoding="utf-8")

            preview_path, manifest = render_svg_preview(
                svg_path,
                dpi=96,
                generated_at=GENERATED_AT,
            )

            self.assertEqual(
                preview_path,
                (root / "preview.png").resolve(),
            )
            self.assertTrue(preview_path.is_file())
            self.assertTrue((root / "preview_manifest.json").is_file())
            self.assertEqual(
                svg_path.read_text(encoding="utf-8"),
                source,
            )
            self.assertEqual(manifest["render_backend"], "cairosvg")
            self.assertEqual(
                manifest["image_size"]["width"],
                200,
            )
            self.assertEqual(
                manifest["image_size"]["height"],
                100,
            )
            self.assertEqual(manifest["timestamp"], GENERATED_AT)
            self.assertEqual(validate_preview_manifest(manifest), ())

    def test_invalid_svg_fails_without_partial_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            svg_path = root / "poster.svg"
            svg_path.write_text("<svg", encoding="utf-8")

            with self.assertRaises(PreviewRenderError):
                render_svg_preview(svg_path)

            self.assertFalse((root / "preview.png").exists())
            self.assertFalse((root / "preview_manifest.json").exists())

    def test_a0_large_preview_renders_at_requested_resolution(self) -> None:
        svg = """\
<svg xmlns="http://www.w3.org/2000/svg"
     width="1189mm" height="841mm" viewBox="0 0 1189 841">
  <rect width="1189" height="841" fill="white"/>
  <rect x="40" y="40" width="1109" height="761" fill="#e8eef7"/>
  <text x="80" y="130" font-family="sans-serif"
        font-size="48" fill="#102a43">A0 Poster Preview</text>
</svg>
"""
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            svg_path = root / "poster.svg"
            svg_path.write_text(svg, encoding="utf-8")

            preview_path, manifest = render_svg_preview(
                svg_path,
                dpi=72,
                max_pixels=10_000_000,
                generated_at=GENERATED_AT,
            )

            self.assertEqual(
                (
                    manifest["image_size"]["width"],
                    manifest["image_size"]["height"],
                ),
                (3370, 2384),
            )
            with Image.open(preview_path) as image:
                self.assertEqual(image.size, (3370, 2384))
            self.assertGreater(preview_path.stat().st_size, 10_000)

    def test_default_a0_size_is_high_resolution(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            svg_path = Path(temporary_directory) / "poster.svg"
            svg_path.write_text(
                """\
<svg xmlns="http://www.w3.org/2000/svg"
     width="1189mm" height="841mm" viewBox="0 0 1189 841"/>
""",
                encoding="utf-8",
            )
            dimensions = inspect_svg(svg_path)
            width, height, warnings = calculate_output_size(dimensions)

        self.assertEqual((width, height), (7022, 4967))
        self.assertEqual(warnings, ())

    def test_image_and_text_pixels_remain_visible(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            svg_path = root / "poster.svg"
            svg_path.write_text(
                visible_elements_svg(),
                encoding="utf-8",
            )
            preview_path, _ = render_svg_preview(svg_path, dpi=96)

            with Image.open(preview_path) as image:
                rgb = image.convert("RGB")
                red_pixel = rgb.getpixel((30, 30))
                text_crop = rgb.crop((65, 15, 195, 55))
                pixels = (
                    text_crop.get_flattened_data()
                    if hasattr(text_crop, "get_flattened_data")
                    else text_crop.getdata()
                )
                dark_pixel_count = sum(
                    max(pixel) < 100 for pixel in pixels
                )

            self.assertGreater(red_pixel[0], 180)
            self.assertLess(red_pixel[1], 80)
            self.assertLess(red_pixel[2], 80)
            self.assertGreater(dark_pixel_count, 20)


if __name__ == "__main__":
    unittest.main()
