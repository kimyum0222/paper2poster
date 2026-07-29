from __future__ import annotations

import copy
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module3.common import file_sha256  # noqa: E402
from module4.render_validator import compute_render_report  # noqa: E402
from module4.svg_renderer import (  # noqa: E402
    AssetResolutionError,
    ResolvedLogo,
    compute_render_manifest,
    load_render_inputs,
    render_svg_bytes,
    validate_render_manifest_document,
)


GENERATED_AT = "2026-01-01T00:00:00Z"
CASES = {
    "react": ("story_flow", "horizontal_story_path", "required"),
    "resnet": ("central_method", "focal_center", "allowed"),
    "llama": ("three_column", "asymmetric_columns", "none"),
}


def case_paths(case: str, layout_type: str) -> tuple[Path, ...]:
    output = (
        PROJECT_ROOT / "evaluation" / "full-pipeline" / case / "output"
    )
    return (
        PROJECT_ROOT
        / "module4"
        / "templates"
        / layout_type
        / "template.json",
        output / "layout.json",
        output / "text_layout.json",
        output / "poster_content.json",
        output / "poster_assets.json",
    )


class Module4SvgRendererTest(unittest.TestCase):
    def test_optional_logo_block_embeds_verified_logo(self) -> None:
        inputs = load_render_inputs(
            *case_paths("llama", "three_column")
        )
        logo_payload = b"deterministic-logo-payload"
        logo_hash = hashlib.sha256(logo_payload).hexdigest()
        content = copy.deepcopy(inputs.poster_content)
        content["poster_identity"]["logos"] = [
            {
                "id": "logo-0001",
                "path": "logos/lab.png",
                "media_type": "image/png",
                "sha256": logo_hash,
                "alt_text": "Research lab logo",
            }
        ]
        logo = ResolvedLogo(
            logo_id="logo-0001",
            registry_path="logos/lab.png",
            absolute_path=Path("/deterministic/logos/lab.png"),
            media_type="image/png",
            sha256=logo_hash,
            alt_text="Research lab logo",
            payload=logo_payload,
        )
        with_logo = replace(
            inputs,
            poster_content=content,
            logos={"logo-0001": logo},
        )

        payload, header, _, _, _ = render_svg_bytes(with_logo)
        root = ET.fromstring(payload)
        logo_block = next(
            block
            for block in header["blocks"]
            if block["block_type"] == "LogoBlock"
        )
        logo_image = next(
            node
            for node in root.iter()
            if node.attrib.get("data-p2p-logo-id") == "logo-0001"
        )
        self.assertEqual(logo_block["render_status"], "rendered")
        self.assertEqual(logo_block["asset_sha256s"], [logo_hash])
        self.assertTrue(logo_image.attrib["href"].startswith("data:image/png"))

    def test_three_templates_render_distinct_topologies_and_assets(self) -> None:
        rendered_topologies: set[str] = set()
        rendered_style_sets: set[tuple[str, ...]] = set()
        for case, (
            layout_type,
            topology,
            connector_policy,
        ) in CASES.items():
            inputs = load_render_inputs(
                *case_paths(case, layout_type)
            )
            (
                payload,
                header_record,
                visual_records,
                text_records,
                warnings,
            ) = render_svg_bytes(inputs)
            root = ET.fromstring(payload)
            rendered_topologies.add(root.attrib["data-topology-kind"])
            section_nodes = [
                node
                for node in root.iter()
                if node.attrib.get("data-p2p-role") == "section"
            ]
            style_set = tuple(
                sorted(
                    {
                        node.attrib["data-surface-style"]
                        for node in section_nodes
                    }
                )
            )
            rendered_style_sets.add(style_set)
            connectors = [
                node
                for node in root.iter()
                if node.attrib.get("data-p2p-decor-role") == "connector"
            ]
            images = [
                node
                for node in root.iter()
                if node.tag.endswith("image")
            ]

            self.assertEqual(root.attrib["data-layout-type"], layout_type)
            self.assertEqual(root.attrib["data-topology-kind"], topology)
            self.assertEqual(
                root.attrib["data-connector-policy"],
                connector_policy,
            )
            self.assertGreaterEqual(len(style_set), 2)
            self.assertTrue(
                all(
                    node.attrib["data-display-role"]
                    in node.attrib["data-supported-display-roles"].split()
                    for node in section_nodes
                )
            )
            self.assertTrue(
                all(
                    node.attrib["data-supported-display-roles"]
                    == " ".join(
                        sorted(
                            inputs.template.region(
                                node.attrib["data-region-id"]
                            ).preferences.supported_node_kinds
                        )
                    )
                    for node in section_nodes
                )
            )
            self.assertEqual(
                len(connectors),
                0
                if connector_policy == "none"
                else len(section_nodes) - 1,
            )
            self.assertEqual(len(images), len(inputs.poster_assets["assets"]))
            self.assertEqual(len(visual_records), len(images))
            self.assertTrue(
                all(
                    node.attrib["href"].startswith("data:image/")
                    and node.attrib["data-embed-status"] == "embedded"
                    for node in images
                )
            )
            self.assertTrue(text_records)
            self.assertEqual(
                header_record["blocks"][0]["block_type"],
                "TitleBlock",
            )
            self.assertEqual(
                header_record["blocks"][0]["values"],
                [inputs.poster_content["poster_identity"]["display_title"]],
            )
            self.assertEqual(
                header_record["blocks"][0]["render_status"],
                "rendered",
            )
            self.assertEqual(
                header_record["blocks"][1]["render_status"],
                "rendered",
            )
            self.assertTrue(
                any(
                    node.attrib.get("data-p2p-header-block") == "TitleBlock"
                    for node in root.iter()
                )
            )
            self.assertTrue(warnings)

        self.assertEqual(rendered_topologies, {
            "horizontal_story_path",
            "focal_center",
            "asymmetric_columns",
        })
        self.assertEqual(len(rendered_style_sets), 3)

    def test_manifest_and_full_validator_cover_every_visual_and_text(self) -> None:
        inputs = load_render_inputs(
            *case_paths("react", "story_flow")
        )
        payload, header, visuals, texts, warnings = render_svg_bytes(inputs)
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            svg_path = root / "poster.svg"
            manifest_path = root / "render_manifest.json"
            svg_path.write_bytes(payload)
            manifest = compute_render_manifest(
                inputs,
                svg_path=svg_path,
                svg_sha256=hashlib.sha256(payload).hexdigest(),
                header_record=header,
                visual_records=visuals,
                text_records=texts,
                warnings=warnings,
                generated_at=GENERATED_AT,
            )
            manifest_path.write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            report = compute_render_report(
                svg_path,
                inputs.layout,
                layout_path=inputs.layout_path,
                template=inputs.template,
                template_path=inputs.template_path,
                text_layout=inputs.text_layout,
                text_layout_path=inputs.text_layout_path,
                poster_content=inputs.poster_content,
                poster_content_path=inputs.poster_content_path,
                poster_assets=inputs.poster_assets,
                poster_assets_path=inputs.poster_assets_path,
                render_manifest=manifest,
                render_manifest_path=manifest_path,
                generated_at=GENERATED_AT,
            )

        self.assertEqual(validate_render_manifest_document(manifest), ())
        self.assertEqual(manifest["quality"]["visual_count"], 3)
        self.assertEqual(manifest["quality"]["header_block_count"], 4)
        self.assertTrue(manifest["quality"]["header_identity_preserved"])
        self.assertEqual(
            [item["source_id"] for item in manifest["visuals"]],
            [item["source_id"] for item in inputs.poster_assets["assets"]],
        )
        self.assertEqual(
            len(manifest["texts"]),
            len(inputs.text_layout["text_blocks"]),
        )
        self.assertTrue(report["valid"], report["issues"])
        self.assertEqual(report["validation_mode"], "full")
        self.assertTrue(
            all(
                check["status"] == "passed"
                for check in report["checks"].values()
            )
        )

    def test_selected_asset_hash_mismatch_fails_before_render(self) -> None:
        source_paths = case_paths("react", "story_flow")
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            output = root / "output"
            output.mkdir()
            copied_paths = [source_paths[0]]
            for source in source_paths[1:]:
                target = output / source.name
                shutil.copy2(source, target)
                copied_paths.append(target)
            registry = json.loads(
                copied_paths[-1].read_text(encoding="utf-8")
            )
            for asset in registry["assets"]:
                source_asset = source_paths[-1].parent / asset["path"]
                target_asset = output / asset["path"]
                target_asset.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source_asset, target_asset)
            selected = output / registry["assets"][0]["path"]
            selected.write_bytes(selected.read_bytes() + b"tampered")

            with self.assertRaises(AssetResolutionError):
                load_render_inputs(*copied_paths)

    def test_full_validator_rejects_font_below_design_minimum(self) -> None:
        inputs = load_render_inputs(
            *case_paths("llama", "three_column")
        )
        payload, header, visuals, texts, warnings = render_svg_bytes(inputs)
        svg_root = ET.fromstring(payload)
        text_group = next(
            node
            for node in svg_root.iter()
            if "data-p2p-text-block-id" in node.attrib
        )
        text_group.set("data-font-size-pt", "12")
        tampered = ET.tostring(
            svg_root,
            encoding="utf-8",
            xml_declaration=True,
        )
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            svg_path = root / "poster.svg"
            manifest_path = root / "render_manifest.json"
            svg_path.write_bytes(tampered)
            manifest = compute_render_manifest(
                inputs,
                svg_path=svg_path,
                svg_sha256=hashlib.sha256(payload).hexdigest(),
                header_record=header,
                visual_records=copy.deepcopy(visuals),
                text_records=copy.deepcopy(texts),
                warnings=warnings,
                generated_at=GENERATED_AT,
            )
            manifest_path.write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            report = compute_render_report(
                svg_path,
                inputs.layout,
                layout_path=inputs.layout_path,
                template=inputs.template,
                template_path=inputs.template_path,
                text_layout=inputs.text_layout,
                text_layout_path=inputs.text_layout_path,
                poster_content=inputs.poster_content,
                poster_content_path=inputs.poster_content_path,
                poster_assets=inputs.poster_assets,
                poster_assets_path=inputs.poster_assets_path,
                render_manifest=manifest,
                render_manifest_path=manifest_path,
                generated_at=GENERATED_AT,
            )

        self.assertFalse(report["valid"])
        self.assertEqual(report["checks"]["font_sizes"]["status"], "failed")
        self.assertIn(
            "FONT_BELOW_MINIMUM",
            {issue["code"] for issue in report["issues"]},
        )

    def test_full_validator_rejects_tampered_visible_header(self) -> None:
        inputs = load_render_inputs(
            *case_paths("react", "story_flow")
        )
        payload, header, visuals, texts, warnings = render_svg_bytes(inputs)
        svg_root = ET.fromstring(payload)
        title_group = next(
            node
            for node in svg_root.iter()
            if node.attrib.get("data-p2p-header-block") == "TitleBlock"
        )
        visible_title = next(
            node for node in title_group if node.tag.endswith("text")
        )
        visible_title.text = "Invented title"
        tampered = ET.tostring(
            svg_root,
            encoding="utf-8",
            xml_declaration=True,
        )
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            svg_path = root / "poster.svg"
            manifest_path = root / "render_manifest.json"
            svg_path.write_bytes(tampered)
            manifest = compute_render_manifest(
                inputs,
                svg_path=svg_path,
                svg_sha256=hashlib.sha256(tampered).hexdigest(),
                header_record=header,
                visual_records=visuals,
                text_records=texts,
                warnings=warnings,
                generated_at=GENERATED_AT,
            )
            manifest_path.write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            report = compute_render_report(
                svg_path,
                inputs.layout,
                layout_path=inputs.layout_path,
                template=inputs.template,
                template_path=inputs.template_path,
                text_layout=inputs.text_layout,
                text_layout_path=inputs.text_layout_path,
                poster_content=inputs.poster_content,
                poster_content_path=inputs.poster_content_path,
                poster_assets=inputs.poster_assets,
                poster_assets_path=inputs.poster_assets_path,
                render_manifest=manifest,
                render_manifest_path=manifest_path,
                generated_at=GENERATED_AT,
            )

        self.assertFalse(report["valid"])
        self.assertIn(
            "POSTER_HEADER_TEXT_MISMATCH",
            {issue["code"] for issue in report["issues"]},
        )


if __name__ == "__main__":
    unittest.main()
