from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

import fitz
from jsonschema import Draft202012Validator


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from module2.common import semantic_schema  # noqa: E402
from module2.validate_semantic import (  # noqa: E402
    validate_semantic_representation,
)
from module3.build_poster_assets import (  # noqa: E402
    assemble as assemble_assets,
)
from module3.build_poster_content import (  # noqa: E402
    assemble as assemble_content,
)
from module3.build_poster_narrative import (  # noqa: E402
    assemble as assemble_narrative,
)
from module3.build_poster_spec import (  # noqa: E402
    assemble as assemble_spec,
    main as build_spec_main,
)
from module3.common import (  # noqa: E402
    DEFAULT_CONTENT_SCHEMA,
    DEFAULT_NARRATIVE_SCHEMA,
    DEFAULT_SPEC_SCHEMA,
    file_sha256,
    spec_response_schema,
    validation_errors,
    write_json_atomic,
)
from module3.generate_content import save as save_content  # noqa: E402
from module3.plan_layout import save as save_layout  # noqa: E402
from module3.plan_narrative import save as save_narrative  # noqa: E402
from module3.validate_poster_assets import (  # noqa: E402
    DEFAULT_POSTER_ASSETS_SCHEMA,
    main as validate_assets_main,
    poster_assets_schema,
    validate_poster_assets,
)
from tests.test_module3_content import make_content_response  # noqa: E402
from tests.test_module3_narrative import (  # noqa: E402
    make_narrative_response,
    make_semantic,
)
from tests.test_module3_spec import make_spec_response  # noqa: E402


GENERATED_AT = "2026-01-01T00:00:00Z"


class Module3PosterAssetsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.workspace = self.root / "poster_intermediate"
        self.semantic_path = self.root / "semantic_representation.json"
        self.narrative_path = self.root / "poster_narrative.json"
        self.content_path = self.root / "poster_content.json"
        self.spec_path = self.root / "poster_spec.json"

        semantic = make_semantic()
        self._attach_asset(
            semantic["content_elements"][1],
            "figures/figure-1.png",
            width=120,
            height=80,
        )
        self._attach_asset(
            semantic["content_elements"][2],
            "tables/table-1.png",
            width=90,
            height=60,
        )
        unselected = copy.deepcopy(semantic["content_elements"][1])
        unselected["source_id"] = "fig-0002"
        unselected["source_payload"]["label"] = "Figure 2"
        self._attach_asset(
            unselected,
            "figures/figure-2-unselected.png",
            width=160,
            height=100,
        )
        semantic["content_elements"].append(unselected)
        unselected_analysis = copy.deepcopy(semantic["figure_analysis"][0])
        unselected_analysis["analysis_id"] = "fig-analysis-0002"
        unselected_analysis["source_id"] = "fig-0002"
        semantic["figure_analysis"].append(unselected_analysis)
        semantic["quality"]["input_validation"]["asset_integrity_valid"] = True
        semantic["quality"]["coverage"]["input_counts"]["figure"] = 2
        semantic["quality"]["coverage"]["represented_counts"]["figure"] = 2
        semantic["quality"]["coverage"]["figure_analysis_count"] = 2
        write_json_atomic(self.semantic_path, semantic)
        semantic_report = validate_semantic_representation(
            semantic,
            schema=semantic_schema(),
            base_dir=self.root,
            check_source=False,
            check_assets=True,
        )
        self.assertTrue(semantic_report["valid"], semantic_report["errors"])
        self.semantic = semantic

        narrative_response_path = self.root / "agent-narrative.json"
        write_json_atomic(
            narrative_response_path,
            make_narrative_response(),
        )
        save_narrative(
            self.semantic_path,
            workspace=self.workspace,
            response=narrative_response_path,
            check_source=False,
            check_assets=True,
        )
        narrative, narrative_report = assemble_narrative(
            self.semantic_path,
            workspace=self.workspace,
            narrative_schema_path=DEFAULT_NARRATIVE_SCHEMA,
            output_path=self.narrative_path,
            check_source=False,
            check_assets=True,
            skill_version="1.0.0",
        )
        self.assertTrue(narrative_report["valid"], narrative_report["errors"])
        write_json_atomic(self.narrative_path, narrative)

        content_response_path = self.root / "agent-content.json"
        write_json_atomic(content_response_path, make_content_response())
        save_content(
            self.narrative_path,
            self.semantic_path,
            workspace=self.workspace,
            response=content_response_path,
            check_source=False,
            check_assets=True,
        )
        content, content_report = assemble_content(
            self.narrative_path,
            self.semantic_path,
            workspace=self.workspace,
            content_schema_path=DEFAULT_CONTENT_SCHEMA,
            narrative_schema_path=DEFAULT_NARRATIVE_SCHEMA,
            output_path=self.content_path,
            check_source=False,
            check_assets=True,
            skill_version="1.0.0",
        )
        self.assertTrue(content_report["valid"], content_report["errors"])
        write_json_atomic(self.content_path, content)

        spec_response_path = self.root / "agent-spec.json"
        write_json_atomic(spec_response_path, make_spec_response())
        save_layout(
            self.content_path,
            workspace=self.workspace,
            response=spec_response_path,
        )
        spec, spec_report = assemble_spec(
            self.content_path,
            workspace=self.workspace,
            spec_schema_path=DEFAULT_SPEC_SCHEMA,
            content_schema_path=DEFAULT_CONTENT_SCHEMA,
            narrative_schema_path=DEFAULT_NARRATIVE_SCHEMA,
            output_path=self.spec_path,
            skill_version="1.0.0",
        )
        self.assertTrue(spec_report["valid"], spec_report["errors"])
        write_json_atomic(self.spec_path, spec)
        self.spec = spec

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def _attach_asset(
        self,
        element: dict[str, object],
        relative_path: str,
        *,
        width: int,
        height: int,
    ) -> None:
        path = self.root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        pixmap = fitz.Pixmap(
            fitz.csRGB,
            fitz.IRect(0, 0, width, height),
            False,
        )
        pixmap.clear_with(255)
        pixmap.save(path)
        element["source_payload"]["asset"] = {
            "path": relative_path,
            "media_type": "image/png",
            "sha256": file_sha256(path),
            "width_px": width,
            "height_px": height,
        }

    def _assemble_assets(self) -> tuple[dict[str, object], dict[str, object]]:
        return assemble_assets(
            self.spec_path,
            output_path=self.root / "poster_assets.json",
            check_source=False,
            check_assets=True,
            generated_at=GENERATED_AT,
            skill_version="1.0.0",
        )

    def test_asset_and_render_manifest_schemas_are_valid(self) -> None:
        Draft202012Validator.check_schema(poster_assets_schema())
        render_schema_path = (
            PROJECT_ROOT / "module4" / "schemas" / "render-manifest.schema.json"
        )
        render_schema = json.loads(
            render_schema_path.read_text(encoding="utf-8")
        )
        Draft202012Validator.check_schema(render_schema)

    def test_builder_copies_only_poster_spec_selected_assets(self) -> None:
        registry, report = self._assemble_assets()

        self.assertTrue(report["valid"], report["errors"])
        self.assertEqual(
            [asset["source_id"] for asset in registry["assets"]],
            ["fig-0001", "tbl-0001"],
        )
        self.assertNotIn(
            "fig-0002",
            {asset["source_id"] for asset in registry["assets"]},
        )
        figure = registry["assets"][0]
        semantic_asset = self.semantic["content_elements"][1][
            "source_payload"
        ]["asset"]
        for field in (
            "path",
            "media_type",
            "sha256",
            "width_px",
            "height_px",
        ):
            self.assertEqual(figure[field], semantic_asset[field])
        self.assertEqual(figure["asset_type"], "figure")
        self.assertEqual(figure["aspect_ratio"], 1.5)
        self.assertEqual(
            registry["quality"]["coverage"]["registered_visual_ratio"],
            1.0,
        )

    def test_validator_rejects_agent_like_asset_field_tampering(self) -> None:
        registry, _ = self._assemble_assets()
        mutations = {
            "document_id": lambda value: value.__setitem__(
                "document_id",
                "sha256:" + "f" * 64,
            ),
            "source_id": lambda value: value["assets"][0].__setitem__(
                "source_id",
                "fig-0002",
            ),
            "path": lambda value: value["assets"][0].__setitem__(
                "path",
                "figures/other.png",
            ),
            "sha256": lambda value: value["assets"][0].__setitem__(
                "sha256",
                "f" * 64,
            ),
            "width_px": lambda value: value["assets"][0].__setitem__(
                "width_px",
                121,
            ),
            "height_px": lambda value: value["assets"][0].__setitem__(
                "height_px",
                81,
            ),
            "aspect_ratio": lambda value: value["assets"][0].__setitem__(
                "aspect_ratio",
                2.0,
            ),
        }
        for label, mutate in mutations.items():
            with self.subTest(field=label):
                tampered = copy.deepcopy(registry)
                mutate(tampered)
                report = validate_poster_assets(
                    tampered,
                    poster_spec=self.spec,
                    semantic=self.semantic,
                    base_dir=self.root,
                    poster_spec_path=self.spec_path,
                    semantic_path=self.semantic_path,
                    check_assets=False,
                )
                self.assertFalse(report["valid"])

    def test_validator_rejects_changed_asset_file(self) -> None:
        registry, _ = self._assemble_assets()
        figure_path = self.root / registry["assets"][0]["path"]
        figure_path.write_bytes(figure_path.read_bytes() + b"tampered")
        report = validate_poster_assets(
            registry,
            poster_spec=self.spec,
            semantic=self.semantic,
            base_dir=self.root,
            poster_spec_path=self.spec_path,
            semantic_path=self.semantic_path,
            check_assets=True,
        )
        self.assertFalse(report["valid"])
        self.assertIn(
            "ASSET_FILE_HASH_MISMATCH",
            {error["code"] for error in report["errors"]},
        )

    def test_agent_spec_schema_cannot_author_asset_metadata(self) -> None:
        response = make_spec_response()
        response["visual_elements"][0]["path"] = "figures/injected.png"
        self.assertTrue(
            validation_errors(response, spec_response_schema())
        )
        response = make_spec_response()
        response["poster_assets"] = [{"source_id": "fig-0001"}]
        self.assertTrue(
            validation_errors(response, spec_response_schema())
        )

    def test_spec_cli_builds_and_validates_poster_assets(self) -> None:
        exit_code = build_spec_main(
            [
                str(self.content_path),
                "--workspace",
                str(self.workspace),
                "--skip-asset-source",
            ]
        )
        self.assertEqual(exit_code, 0)
        assets_path = self.root / "poster_assets.json"
        report_path = self.root / "poster_assets_validation_report.json"
        self.assertTrue(assets_path.is_file())
        self.assertTrue(report_path.is_file())
        validate_exit = validate_assets_main(
            [
                str(assets_path),
                "--skip-source",
            ]
        )
        self.assertEqual(validate_exit, 0)

    def test_closed_schema_rejects_unknown_asset_fields(self) -> None:
        registry, _ = self._assemble_assets()
        registry["assets"][0]["crop"] = {"x": 0}
        self.assertTrue(
            validation_errors(
                registry,
                poster_assets_schema(DEFAULT_POSTER_ASSETS_SCHEMA),
            )
        )


if __name__ == "__main__":
    unittest.main()
