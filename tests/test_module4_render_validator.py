from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

from jsonschema import Draft202012Validator


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module3.common import validation_errors  # noqa: E402
from module4.layout_engine import compute_layout  # noqa: E402
from module4.render_validator import (  # noqa: E402
    DEFAULT_RENDER_REPORT_SCHEMA_PATH,
    build_render_report,
    compute_render_report,
    validate_render_report_document,
)
from module4.template_loader import load_template_for_layout  # noqa: E402
from tests.test_module4_layout_engine import (  # noqa: E402
    GENERATED_AT,
    make_poster_assets,
    make_poster_content,
    make_poster_spec,
)


SVG_NAMESPACE = "http://www.w3.org/2000/svg"


def _number(value: object) -> str:
    return str(float(value))


def make_valid_svg(layout: dict[str, object]) -> str:
    canvas = layout["canvas"]
    unit = layout["coordinate_system"]["unit"]
    lines = [
        (
            f'<svg xmlns="{SVG_NAMESPACE}" '
            f'width="{_number(canvas["width"])}{unit}" '
            f'height="{_number(canvas["height"])}{unit}" '
            f'viewBox="0 0 {_number(canvas["width"])} '
            f'{_number(canvas["height"])}">'
        )
    ]
    for visual in layout["visual_elements"]:
        attributes = (
            f'id="render-{visual["source_id"]}" '
            'data-p2p-role="visual" '
            f'data-layout-id="{visual["source_id"]}" '
            f'data-bbox-x="{_number(visual["x"])}" '
            f'data-bbox-y="{_number(visual["y"])}" '
            f'data-bbox-width="{_number(visual["width"])}" '
            f'data-bbox-height="{_number(visual["height"])}"'
        )
        if visual["element_type"] == "figure":
            lines.append(
                (
                    f"<image {attributes} "
                    f'x="{_number(visual["x"])}" '
                    f'y="{_number(visual["y"])}" '
                    f'width="{_number(visual["width"])}" '
                    f'height="{_number(visual["height"])}" '
                    'href="figure.png"/>'
                )
            )
        else:
            lines.append(
                (
                    f"<g {attributes}>"
                    f'<rect x="{_number(visual["x"])}" '
                    f'y="{_number(visual["y"])}" '
                    f'width="{_number(visual["width"])}" '
                    f'height="{_number(visual["height"])}"/>'
                    "</g>"
                )
            )
    for index, region in enumerate(layout["text_regions"], start=1):
        width = min(10.0, float(region["width"]) / 2)
        height = min(5.0, float(region["height"]) / 2)
        lines.append(
            (
                f'<g id="render-text-{index:04d}" '
                'data-p2p-role="text" '
                f'data-layout-id="{region["id"]}" '
                f'data-bbox-x="{_number(region["x"])}" '
                f'data-bbox-y="{_number(region["y"])}" '
                f'data-bbox-width="{_number(width)}" '
                f'data-bbox-height="{_number(height)}" '
                'data-overflow="false">'
                f'<text x="{_number(region["x"])}" '
                f'y="{_number(float(region["y"]) + height)}">'
                "Text"
                "</text>"
                "</g>"
            )
        )
    lines.append("</svg>")
    return "\n".join(lines)


class Module4RenderValidatorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.layout = compute_layout(
            make_poster_spec("three_column"),
            make_poster_content(),
            make_poster_assets(),
            load_template_for_layout("three_column"),
            generated_at=GENERATED_AT,
        )
        self.schema = json.loads(
            DEFAULT_RENDER_REPORT_SCHEMA_PATH.read_text(encoding="utf-8")
        )

    def _workspace(self) -> tempfile.TemporaryDirectory[str]:
        return tempfile.TemporaryDirectory()

    def _write_valid_inputs(
        self,
        root: Path,
    ) -> tuple[Path, Path]:
        svg_path = root / "poster.svg"
        layout_path = root / "layout.json"
        svg_path.write_text(
            make_valid_svg(self.layout),
            encoding="utf-8",
        )
        layout_path.write_text(
            json.dumps(self.layout, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        (root / "figure.png").write_bytes(b"deterministic-test-image")
        return svg_path, layout_path

    def test_schema_and_valid_render_pass_all_checks(self) -> None:
        Draft202012Validator.check_schema(self.schema)
        example = json.loads(
            (
                PROJECT_ROOT
                / "module4"
                / "examples"
                / "render_report.example.json"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(validation_errors(example, self.schema), [])
        with self._workspace() as temporary_directory:
            svg_path, _ = self._write_valid_inputs(
                Path(temporary_directory)
            )
            report = compute_render_report(
                svg_path,
                self.layout,
                generated_at=GENERATED_AT,
            )

        self.assertEqual(validation_errors(report, self.schema), [])
        self.assertEqual(validate_render_report_document(report), ())
        self.assertTrue(report["valid"])
        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["validation_mode"], "geometry_only")
        self.assertTrue(
            all(
                check["status"] == "passed"
                for name, check in report["checks"].items()
                if name
                in {
                    "svg_validity",
                    "bounds",
                    "overlaps",
                    "images",
                    "text_overflow",
                }
            )
        )
        self.assertTrue(
            all(
                report["checks"][name]["status"] == "not_run"
                for name in {
                    "font_sizes",
                    "image_coverage",
                    "asset_hashes",
                    "section_occupancy",
                    "template_composition",
                }
            )
        )
        self.assertEqual(
            report["checks"]["images"]["expected_visual_count"],
            len(self.layout["visual_elements"]),
        )
        self.assertEqual(
            report["checks"]["text_overflow"]["expected_region_count"],
            len(self.layout["text_regions"]),
        )

    def test_malformed_svg_returns_report_with_not_run_checks(self) -> None:
        with self._workspace() as temporary_directory:
            root = Path(temporary_directory)
            svg_path = root / "poster.svg"
            svg_path.write_text("<svg", encoding="utf-8")
            report = compute_render_report(
                svg_path,
                self.layout,
                generated_at=GENERATED_AT,
            )

        self.assertFalse(report["valid"])
        self.assertEqual(
            report["checks"]["svg_validity"]["status"],
            "failed",
        )
        self.assertEqual(
            report["checks"]["bounds"]["status"],
            "not_run",
        )
        self.assertIn(
            "SVG_PARSE_ERROR",
            {issue["code"] for issue in report["issues"]},
        )

    def test_managed_element_out_of_bounds_is_reported(self) -> None:
        with self._workspace() as temporary_directory:
            root_path = Path(temporary_directory)
            svg_path, _ = self._write_valid_inputs(root_path)
            svg_root = ET.fromstring(svg_path.read_bytes())
            text_node = next(
                node
                for node in svg_root.iter()
                if node.attrib.get("data-p2p-role") == "text"
            )
            text_node.set("data-bbox-x", "-1")
            ET.ElementTree(svg_root).write(
                svg_path,
                encoding="utf-8",
                xml_declaration=True,
            )
            report = compute_render_report(
                svg_path,
                self.layout,
                generated_at=GENERATED_AT,
            )

        codes = {issue["code"] for issue in report["issues"]}
        self.assertIn("ELEMENT_OUT_OF_CANVAS", codes)
        self.assertIn("ELEMENT_OUT_OF_LAYOUT_SLOT", codes)
        self.assertFalse(report["valid"])
        self.assertGreater(
            report["checks"]["bounds"]["out_of_bounds_count"],
            0,
        )

    def test_overlapping_managed_elements_are_reported(self) -> None:
        with self._workspace() as temporary_directory:
            root_path = Path(temporary_directory)
            svg_path, _ = self._write_valid_inputs(root_path)
            svg_root = ET.fromstring(svg_path.read_bytes())
            text_node = next(
                node
                for node in svg_root.iter()
                if node.attrib.get("data-p2p-role") == "text"
            )
            duplicate = copy.deepcopy(text_node)
            duplicate.set("id", "render-text-overlap")
            svg_root.append(duplicate)
            ET.ElementTree(svg_root).write(
                svg_path,
                encoding="utf-8",
                xml_declaration=True,
            )
            report = compute_render_report(
                svg_path,
                self.layout,
                generated_at=GENERATED_AT,
            )

        self.assertIn(
            "ELEMENT_OVERLAP",
            {issue["code"] for issue in report["issues"]},
        )
        self.assertEqual(
            report["checks"]["overlaps"]["overlap_count"],
            1,
        )

    def test_missing_image_file_is_reported_without_network(self) -> None:
        with self._workspace() as temporary_directory:
            root_path = Path(temporary_directory)
            svg_path, _ = self._write_valid_inputs(root_path)
            svg_root = ET.fromstring(svg_path.read_bytes())
            image = next(
                node
                for node in svg_root.iter()
                if node.tag.endswith("image")
            )
            image.set("href", "missing-image.png")
            ET.ElementTree(svg_root).write(
                svg_path,
                encoding="utf-8",
                xml_declaration=True,
            )
            report = compute_render_report(
                svg_path,
                self.layout,
                generated_at=GENERATED_AT,
            )

        self.assertIn(
            "IMAGE_FILE_MISSING",
            {issue["code"] for issue in report["issues"]},
        )
        self.assertEqual(
            report["checks"]["images"]["status"],
            "failed",
        )
        self.assertGreater(
            report["checks"]["images"]["missing_count"],
            0,
        )

    def test_text_overflow_flag_and_geometry_are_reported(self) -> None:
        with self._workspace() as temporary_directory:
            root_path = Path(temporary_directory)
            svg_path, _ = self._write_valid_inputs(root_path)
            svg_root = ET.fromstring(svg_path.read_bytes())
            text_nodes = [
                node
                for node in svg_root.iter()
                if node.attrib.get("data-p2p-role") == "text"
            ]
            text_nodes[0].set("data-overflow", "true")
            text_nodes[1].set(
                "data-bbox-height",
                str(float(self.layout["canvas"]["height"])),
            )
            ET.ElementTree(svg_root).write(
                svg_path,
                encoding="utf-8",
                xml_declaration=True,
            )
            report = compute_render_report(
                svg_path,
                self.layout,
                generated_at=GENERATED_AT,
            )

        overflow_issues = [
            issue
            for issue in report["issues"]
            if issue["code"] == "TEXT_OVERFLOW"
        ]
        self.assertEqual(len(overflow_issues), 2)
        self.assertEqual(
            report["checks"]["text_overflow"]["overflow_count"],
            2,
        )
        self.assertEqual(
            report["checks"]["text_overflow"]["status"],
            "failed",
        )

    def test_missing_managed_visual_and_text_region_are_reported(self) -> None:
        with self._workspace() as temporary_directory:
            root_path = Path(temporary_directory)
            svg_path, _ = self._write_valid_inputs(root_path)
            svg_root = ET.fromstring(svg_path.read_bytes())
            visual = next(
                node
                for node in svg_root
                if node.attrib.get("data-p2p-role") == "visual"
            )
            text = next(
                node
                for node in svg_root
                if node.attrib.get("data-p2p-role") == "text"
            )
            svg_root.remove(visual)
            svg_root.remove(text)
            ET.ElementTree(svg_root).write(
                svg_path,
                encoding="utf-8",
                xml_declaration=True,
            )
            report = compute_render_report(
                svg_path,
                self.layout,
                generated_at=GENERATED_AT,
            )

        codes = {issue["code"] for issue in report["issues"]}
        self.assertIn("VISUAL_ELEMENT_MISSING", codes)
        self.assertIn("TEXT_REGION_MISSING", codes)

    def test_builder_writes_report_without_modifying_inputs(self) -> None:
        with self._workspace() as temporary_directory:
            root = Path(temporary_directory)
            svg_path, layout_path = self._write_valid_inputs(root)
            original_svg = svg_path.read_bytes()
            original_layout = layout_path.read_bytes()

            report = build_render_report(svg_path, layout_path)

            self.assertTrue((root / "render_report.json").is_file())
            self.assertTrue(report["valid"])
            self.assertEqual(svg_path.read_bytes(), original_svg)
            self.assertEqual(layout_path.read_bytes(), original_layout)


if __name__ == "__main__":
    unittest.main()
