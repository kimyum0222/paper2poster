from __future__ import annotations

import copy
import hashlib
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
from module3.build_poster_content import (  # noqa: E402
    assemble as assemble_content,
)
from module3.build_poster_assets import (  # noqa: E402
    assemble as assemble_assets,
)
from module3.build_poster_narrative import (  # noqa: E402
    assemble as assemble_narrative,
)
from module3.build_poster_spec import assemble as assemble_spec  # noqa: E402
from module3.common import (  # noqa: E402
    DEFAULT_CONTENT_SCHEMA,
    DEFAULT_NARRATIVE_SCHEMA,
    DEFAULT_SPEC_SCHEMA,
    content_response_schema,
    content_schema,
    file_sha256,
    narrative_response_schema,
    narrative_schema,
    spec_response_schema,
    spec_schema,
    validation_errors,
    write_json_atomic,
)
from module3.generate_content import save as save_content  # noqa: E402
from module3.plan_layout import (  # noqa: E402
    prepare as prepare_layout,
    save as save_layout,
)
from module3.plan_narrative import save as save_narrative  # noqa: E402
from module3.validate_content import validate_content_payload  # noqa: E402
from module3.validate_spec import (  # noqa: E402
    load_layout_inputs,
    validate_spec_payload,
)
from module3.validate_poster_assets import poster_assets_schema  # noqa: E402
from tests.test_module3_content import make_content_response  # noqa: E402
from tests.test_module3_narrative import (  # noqa: E402
    make_narrative_response,
    make_semantic,
)
from tests.test_module3_spec import make_spec_response  # noqa: E402


PAPER_PROFILES = {
    "agent": {
        "paper_kind": "Agent 论文",
        "title": "REACT: SYNERGIZING REASONING AND ACTING IN LANGUAGE MODELS",
        "pdf_file_name": "react.pdf",
        "problem": (
            "Reason-only and action-only language agents have complementary "
            "failure modes."
        ),
        "method": (
            "ReAct interleaves reasoning, actions, and observations in one "
            "grounded trajectory."
        ),
        "evidence": (
            "Reported task evaluations support the benefit of combining "
            "reasoning with interaction."
        ),
        "figure_caption": "A ReAct reasoning-and-acting trajectory.",
        "table_caption": "ReAct evaluation against reported baselines.",
        "layout_type": "story_flow",
        "story_archetype": "system_pipeline",
    },
    "cv": {
        "paper_kind": "CV 论文",
        "title": "Deep Residual Learning for Image Recognition",
        "pdf_file_name": "resnet.pdf",
        "problem": (
            "Increasing network depth can make visual recognition models "
            "harder to optimize."
        ),
        "method": (
            "Residual connections reformulate stacked layers around a learned "
            "residual function."
        ),
        "evidence": (
            "Reported image-recognition comparisons support the residual "
            "learning formulation."
        ),
        "figure_caption": "The residual block used by the proposed network.",
        "table_caption": "Image-recognition comparison with reported models.",
        "layout_type": "central_method",
        "story_archetype": "method_first",
    },
    "llm": {
        "paper_kind": "LLM 论文",
        "title": "LLaMA: Open and Efficient Foundation Language Models",
        "pdf_file_name": "llama.pdf",
        "problem": (
            "Strong language-model performance is often tied to very large "
            "training budgets and inaccessible systems."
        ),
        "method": (
            "LLaMA studies efficient foundation models trained on public data "
            "with a compute-aware design."
        ),
        "evidence": (
            "Reported benchmark comparisons support the efficiency and "
            "performance claims."
        ),
        "figure_caption": "Overview of the efficient language-model design.",
        "table_caption": "Language benchmark comparison with reported models.",
        "layout_type": "three_column",
        "story_archetype": "benchmark_evidence",
    },
}


def make_profile_semantic(profile: dict[str, str]) -> dict[str, object]:
    semantic = make_semantic()
    digest = hashlib.sha256(
        profile["pdf_file_name"].encode("utf-8")
    ).hexdigest()
    semantic["document_id"] = f"sha256:{digest}"
    semantic["source"]["pdf_file_name"] = profile["pdf_file_name"]
    semantic["source"]["pdf_sha256"] = digest
    semantic["metadata"]["title"] = profile["title"]
    semantic["metadata"]["abstract"] = (
        f"{profile['problem']} {profile['method']} {profile['evidence']}"
    )

    paragraph = semantic["content_elements"][0]
    paragraph["source_payload"]["text"] = (
        f"{profile['problem']} {profile['method']}"
    )
    paragraph["semantic_description"] = profile["problem"]
    paragraph["key_message"] = profile["method"]

    figure = semantic["content_elements"][1]
    figure["source_payload"]["caption"] = profile["figure_caption"]
    figure["source_payload"]["context"] = profile["method"]
    figure["semantic_description"] = profile["method"]
    figure["key_message"] = profile["method"]

    table = semantic["content_elements"][2]
    table["source_payload"]["caption"] = profile["table_caption"]
    table["semantic_description"] = profile["evidence"]
    table["key_message"] = profile["evidence"]

    for slot in semantic["paper_story"].values():
        slot["items"][0]["description"] = profile["problem"]
        slot["items"][0]["key_message"] = profile["method"]
    semantic["contributions"][0]["description"] = profile["method"]
    semantic["evidence_map"]["claims"][0]["statement"] = profile["method"]
    evidence = semantic["evidence_map"]["evidence"][0]
    evidence["description"] = profile["evidence"]
    evidence["key_result"] = profile["evidence"]
    return semantic


def make_profile_narrative(
    profile: dict[str, str],
) -> dict[str, object]:
    narrative = make_narrative_response()
    narrative["poster_story"]["main_message"] = (
        f"{profile['method']} {profile['evidence']}"
    )
    narrative["poster_story"]["story_archetype"] = profile[
        "story_archetype"
    ]
    if profile["story_archetype"] == "system_pipeline":
        order = [0, 2, 1, 3, 4]
    elif profile["story_archetype"] == "benchmark_evidence":
        order = [3, 0, 1, 2, 4]
    else:
        order = [2, 0, 1, 3, 4]
    flow = narrative["poster_story"]["story_flow"]
    narrative["poster_story"]["story_flow"] = [
        flow[index] for index in order
    ]
    for index, beat in enumerate(
        narrative["poster_story"]["story_flow"],
        start=1,
    ):
        beat["beat_id"] = f"beat-{index:03d}"
    narrative["visual_story"][0]["reason"] = profile["figure_caption"]
    narrative["visual_story"][1]["reason"] = profile["table_caption"]
    return narrative


def make_profile_content(profile: dict[str, str]) -> dict[str, object]:
    content = make_content_response()
    content["sections"][0]["content_blocks"][0]["text"] = profile["problem"]
    method_section = content["sections"][2]
    method_section["content_blocks"][0]["text"] = profile["method"]
    method_section["content_blocks"][1]["text"] = profile["figure_caption"]
    evidence_section = content["sections"][3]
    evidence_section["content_blocks"][0]["text"] = profile["evidence"]
    evidence_section["content_blocks"][1]["text"] = profile["table_caption"]
    return content


def make_profile_spec(profile: dict[str, str]) -> dict[str, object]:
    spec = make_spec_response()
    layout_type = profile["layout_type"]
    spec["layout"]["type"] = layout_type
    if layout_type == "central_method":
        return spec

    if layout_type == "story_flow":
        positions = [
            ("flow_start", 1),
            ("flow_start", 2),
            ("flow_middle", 1),
            ("flow_middle", 2),
            ("flow_end", 1),
        ]
    else:
        positions = [
            ("column_1", 1),
            ("column_1", 2),
            ("column_2", 1),
            ("column_2", 2),
            ("column_3", 1),
        ]
    for section, (position, order) in zip(
        spec["layout"]["sections"],
        positions,
        strict=True,
    ):
        section["position"] = position
        section["order_in_position"] = order
    return spec


class Module3IntegrationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def _build_profile(
        self,
        profile_name: str,
    ) -> dict[str, object]:
        profile = PAPER_PROFILES[profile_name]
        root = self.root / profile_name
        root.mkdir()
        workspace = root / "poster_intermediate"
        semantic_path = root / "semantic_representation.json"
        narrative_path = root / "poster_narrative.json"
        content_path = root / "poster_content.json"
        spec_path = root / "poster_spec.json"
        assets_path = root / "poster_assets.json"

        semantic = make_profile_semantic(profile)
        for element, relative_path, width, height in (
            (
                semantic["content_elements"][1],
                "figures/figure-1.png",
                120,
                80,
            ),
            (
                semantic["content_elements"][2],
                "tables/table-1.png",
                90,
                60,
            ),
        ):
            asset_path = root / relative_path
            asset_path.parent.mkdir(parents=True, exist_ok=True)
            pixmap = fitz.Pixmap(
                fitz.csRGB,
                fitz.IRect(0, 0, width, height),
                False,
            )
            pixmap.clear_with(255)
            pixmap.save(asset_path)
            element["source_payload"]["asset"] = {
                "path": relative_path,
                "media_type": "image/png",
                "sha256": file_sha256(asset_path),
                "width_px": width,
                "height_px": height,
            }
        semantic["quality"]["input_validation"]["asset_integrity_valid"] = True
        write_json_atomic(semantic_path, semantic)
        semantic_report = validate_semantic_representation(
            semantic,
            schema=semantic_schema(),
            base_dir=root,
            check_source=False,
            check_assets=False,
        )
        self.assertTrue(semantic_report["valid"], semantic_report["errors"])

        narrative_response_path = root / "agent-narrative.json"
        write_json_atomic(
            narrative_response_path,
            make_profile_narrative(profile),
        )
        save_narrative(
            semantic_path,
            workspace=workspace,
            response=narrative_response_path,
            check_source=False,
            check_assets=False,
        )
        narrative, narrative_report = assemble_narrative(
            semantic_path,
            workspace=workspace,
            narrative_schema_path=DEFAULT_NARRATIVE_SCHEMA,
            output_path=narrative_path,
            check_source=False,
            check_assets=False,
            skill_version="1.0.0",
        )
        self.assertTrue(narrative_report["valid"], narrative_report["errors"])
        write_json_atomic(narrative_path, narrative)

        content_response_path = root / "agent-content.json"
        write_json_atomic(
            content_response_path,
            make_profile_content(profile),
        )
        save_content(
            narrative_path,
            semantic_path,
            workspace=workspace,
            response=content_response_path,
            check_source=False,
            check_assets=False,
        )
        content, content_report = assemble_content(
            narrative_path,
            semantic_path,
            workspace=workspace,
            content_schema_path=DEFAULT_CONTENT_SCHEMA,
            narrative_schema_path=DEFAULT_NARRATIVE_SCHEMA,
            output_path=content_path,
            check_source=False,
            check_assets=False,
            skill_version="1.0.0",
        )
        self.assertTrue(content_report["valid"], content_report["errors"])
        write_json_atomic(content_path, content)

        prompt_path = prepare_layout(
            content_path,
            workspace=workspace,
        )
        self.assertTrue(prompt_path.is_file())
        spec_response_path = root / "agent-spec.json"
        write_json_atomic(
            spec_response_path,
            make_profile_spec(profile),
        )
        save_layout(
            content_path,
            workspace=workspace,
            response=spec_response_path,
        )
        spec, spec_report = assemble_spec(
            content_path,
            workspace=workspace,
            spec_schema_path=DEFAULT_SPEC_SCHEMA,
            content_schema_path=DEFAULT_CONTENT_SCHEMA,
            narrative_schema_path=DEFAULT_NARRATIVE_SCHEMA,
            output_path=spec_path,
            skill_version="1.0.0",
        )
        self.assertTrue(spec_report["valid"], spec_report["errors"])
        write_json_atomic(spec_path, spec)
        assets, assets_report = assemble_assets(
            spec_path,
            output_path=assets_path,
            check_source=False,
            check_assets=True,
            generated_at="2026-01-01T00:00:00Z",
            skill_version="1.0.0",
        )
        self.assertTrue(assets_report["valid"], assets_report["errors"])
        write_json_atomic(assets_path, assets)
        return {
            "root": root,
            "semantic_path": semantic_path,
            "narrative_path": narrative_path,
            "content_path": content_path,
            "spec_path": spec_path,
            "assets_path": assets_path,
            "semantic": semantic,
            "narrative": narrative,
            "content": content,
            "spec": spec,
            "assets": assets,
        }

    def test_module3_schemas_are_valid_draft_2020_12(self) -> None:
        for label, schema in (
            ("narrative", narrative_schema()),
            ("content", content_schema()),
            ("spec", spec_schema()),
            ("poster_assets", poster_assets_schema()),
        ):
            with self.subTest(schema=label):
                Draft202012Validator.check_schema(schema)

    def test_agent_cv_llm_complete_module3_contract(self) -> None:
        for profile_name, profile in PAPER_PROFILES.items():
            with self.subTest(paper=profile["paper_kind"]):
                artifacts = self._build_profile(profile_name)
                semantic = artifacts["semantic"]
                narrative = artifacts["narrative"]
                content = artifacts["content"]
                spec = artifacts["spec"]
                assets = artifacts["assets"]

                known_sources = {
                    item["source_id"]
                    for item in semantic["content_elements"]
                }
                content_sources = {
                    source_id
                    for section in content["sections"]
                    for block in section["content_blocks"]
                    for source_id in block["source_ids"]
                }
                self.assertTrue(content_sources <= known_sources)
                self.assertEqual(
                    narrative["source"]["semantic_representation_sha256"],
                    file_sha256(artifacts["semantic_path"]),
                )
                self.assertEqual(
                    content["source"]["poster_narrative_sha256"],
                    file_sha256(artifacts["narrative_path"]),
                )

                _, linked_narrative, input_report = load_layout_inputs(
                    artifacts["content_path"]
                )
                self.assertTrue(input_report["valid"])
                self.assertEqual(
                    linked_narrative["document_id"],
                    content["document_id"],
                )
                self.assertEqual(
                    spec["source"]["poster_content_sha256"],
                    file_sha256(artifacts["content_path"]),
                )
                self.assertEqual(
                    spec["layout"]["type"],
                    profile["layout_type"],
                )
                self.assertEqual(
                    narrative["poster_story"]["story_archetype"],
                    profile["story_archetype"],
                )
                self.assertEqual(
                    [asset["source_id"] for asset in assets["assets"]],
                    [
                        visual["source_id"]
                        for visual in spec["visual_elements"]
                    ],
                )
                self.assertEqual(
                    {
                        section["id"]
                        for section in spec["layout"]["sections"]
                    },
                    {section["id"] for section in content["sections"]},
                )
                self.assertFalse(
                    list(artifacts["root"].rglob("*.svg")),
                    "Module 1-3 must not generate SVG",
                )

    def test_real_fixtures_vary_archetype_flow_and_visual_count(self) -> None:
        fixture_root = PROJECT_ROOT / "evaluation" / "full-pipeline"
        expected = {
            "react": ("system_pipeline", 3),
            "resnet": ("method_first", 4),
            "llama": ("benchmark_evidence", 2),
        }
        observed_flows: set[tuple[str, ...]] = set()
        observed_visual_counts: set[int] = set()

        for case, (archetype, visual_count) in expected.items():
            with self.subTest(case=case):
                output = fixture_root / case / "output"
                narrative = json.loads(
                    (output / "poster_narrative.json").read_text()
                )
                content = json.loads(
                    (output / "poster_content.json").read_text()
                )
                spec = json.loads((output / "poster_spec.json").read_text())

                self.assertEqual(
                    validation_errors(narrative, narrative_schema()),
                    [],
                )
                self.assertEqual(
                    validation_errors(content, content_schema()),
                    [],
                )
                self.assertEqual(validation_errors(spec, spec_schema()), [])
                self.assertEqual(
                    narrative["poster_story"]["story_archetype"],
                    archetype,
                )
                self.assertEqual(len(spec["visual_elements"]), visual_count)
                observed_flows.add(
                    tuple(
                        beat["narrative_role"]
                        for beat in narrative["poster_story"]["story_flow"]
                    )
                )
                observed_visual_counts.add(visual_count)

        self.assertEqual(len(observed_flows), len(expected))
        self.assertGreater(len(observed_visual_counts), 1)

    def test_source_grounding_rejects_unknown_source(self) -> None:
        semantic = make_semantic()
        narrative = make_narrative_response()
        content = make_content_response()
        content["sections"][0]["content_blocks"][0]["source_ids"] = [
            "fig-9999"
        ]
        report = validate_content_payload(
            content,
            semantic=semantic,
            narrative=narrative,
        )
        self.assertFalse(report["valid"])
        self.assertIn(
            "UNKNOWN_SOURCE_REF",
            {error["code"] for error in report["errors"]},
        )

    def test_module_boundaries_reject_layout_svg_and_missing_content(
        self,
    ) -> None:
        semantic = make_semantic()
        semantic["layout"] = {"columns": 3}
        semantic_report = validate_semantic_representation(
            semantic,
            schema=semantic_schema(),
            base_dir=self.root,
            check_source=False,
            check_assets=False,
        )
        self.assertFalse(semantic_report["valid"])
        self.assertIn(
            "MODULE_BOUNDARY_VIOLATION",
            {error["code"] for error in semantic_report["errors"]},
        )

        for label, payload, schema in (
            (
                "narrative",
                make_narrative_response(),
                narrative_response_schema(),
            ),
            (
                "content",
                make_content_response(),
                content_response_schema(),
            ),
        ):
            with self.subTest(stage=label):
                payload["svg"] = "<svg/>"
                errors = list(
                    Draft202012Validator(schema).iter_errors(payload)
                )
                self.assertTrue(errors)

        content = make_content_response()
        narrative = make_narrative_response()
        incomplete_spec = make_spec_response()
        incomplete_spec["layout"]["sections"].pop()
        report = validate_spec_payload(
            incomplete_spec,
            content=content,
            narrative=narrative,
        )
        self.assertFalse(report["valid"])
        self.assertIn(
            "SECTION_ALLOCATION_MISMATCH",
            {error["code"] for error in report["errors"]},
        )

        premature_spec = make_spec_response()
        premature_spec["visual_elements"][0]["svg"] = "<svg/>"
        self.assertTrue(
            list(
                Draft202012Validator(
                    spec_response_schema()
                ).iter_errors(premature_spec)
            )
        )


if __name__ == "__main__":
    unittest.main()
