"""End-to-end contracts for the ReAct hierarchical SVG Flow Phase 7A pilot."""

from __future__ import annotations

from pathlib import Path
import re
import tempfile
import unittest

from module4.experimental.svg_flow_backend.hierarchical_common import file_sha256, load_json
from module4.experimental.svg_flow_backend.hierarchical_phase4b2 import OUTPUT_NAMES, REGIONS, run_phase4b2
from module4.experimental.svg_flow_backend.hierarchical_renderer import HierarchicalRendererError, render_hierarchical_svg


ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "module4/experimental/svg_flow_backend"
EVALUATION = ROOT / "evaluation/svg-flow-hierarchical-v1/react"
MODULE3 = EVALUATION / "module3"
PHASE2 = EVALUATION / "module4-phase2"
PHASE3 = EVALUATION / "module4-phase3"
PHASE4A = EVALUATION / "module4-phase4a"
PHASE4B = EVALUATION / "module4-phase4b"
COMPARISON = PHASE4B / "comparison"
BASELINE = ROOT / "evaluation/baselines/svg-flow-content-rich-blue-v2-20260731T163904Z/react"
TEMPLATE = BACKEND / "templates/central_hero_v2/template.svg"
SOURCE_SVG_SHA256 = "b2210d428646991700446e29edc85072641024544e4951876ca6e68b96cfc63e"


class ReActHierarchicalPhase7ATest(unittest.TestCase):
    def test_module3_hierarchy_grounding_and_visual_assignment(self):
        coverage = load_json(MODULE3 / "hierarchical_content_coverage_report.json")
        visual = load_json(MODULE3 / "visual_assignment_report.json")
        grounding = load_json(MODULE3 / "grounding_report.json")
        self.assertTrue(coverage["valid"] and visual["valid"] and grounding["valid"])
        self.assertEqual(coverage["counts"]["macro_sections"], 4)
        self.assertEqual(coverage["counts"]["subsections"], 14)
        self.assertEqual(coverage["counts"]["primitives"], 20)
        self.assertEqual(coverage["counts"]["atomic_units"], coverage["counts"]["grounded_atomic_units"])
        assignment = {item["source_id"]: (item["section_id"], item["subsection_id"]) for item in visual["assignments"]}
        self.assertEqual(assignment, {
            "fig-0001": ("poster-sec-002", "poster-subsec-007"),
            "tbl-0001": ("poster-sec-003", "poster-subsec-008"),
            "tbl-0002": ("poster-sec-004", "poster-subsec-011"),
        })
        self.assertEqual(visual["selected_source_ids"], ["fig-0001", "tbl-0001", "tbl-0002"])

    def test_template_selection_source_svg_and_phase2_gate(self):
        selection = load_json(PHASE2 / "template_selection.flow.json")
        gate = load_json(PHASE2 / "phase2_feasibility_report.json")
        layout = load_json(PHASE2 / "flow_layout.json")
        self.assertEqual(selection["selected_template_id"], "central_hero_v2")
        self.assertFalse(selection["migration"]["selection_changed"])
        self.assertEqual(file_sha256(TEMPLATE), SOURCE_SVG_SHA256)
        self.assertEqual(gate["status"], "passed")
        self.assertTrue(gate["checks"]["hash_chain_valid"])
        self.assertTrue(gate["checks"]["baseline"]["all_source_svgs_unchanged"])
        self.assertEqual(layout["status"], "feasible")
        self.assertFalse(layout["issues"])
        for group in layout["flow_groups"]:
            self.assertLessEqual(group["used_height"], group["available_height"])

    def test_runtime_render_preview_and_comparison_are_valid(self):
        runtime = load_json(PHASE3 / "runtime_template_record.json")
        runtime_validation = load_json(PHASE3 / "runtime_template_validation_report.json")
        render_manifest = load_json(PHASE4A / "flow_render_manifest.json")
        render_report = load_json(PHASE4A / "flow_render_report.json")
        preview = load_json(PHASE4B / "preview_validation_report.json")
        comparison = load_json(COMPARISON / "deterministic_comparison.json")
        self.assertEqual(runtime["template"]["template_id"], "central_hero_v2")
        self.assertTrue(runtime_validation["valid"])
        self.assertTrue(render_report["valid"] and preview["valid"])
        self.assertEqual(render_manifest["hierarchy"]["counts"], {
            "macro_sections": 4, "subsections": 14, "primitives": 20,
            "visuals": 3, "captions": 3, "annotations": 2,
        })
        self.assertEqual(render_manifest["output"]["renderer_added_surface_count"], 0)
        self.assertEqual(render_manifest["output"]["renderer_added_stroke_count"], 0)
        self.assertEqual({item["source_id"] for item in render_manifest["embedded_assets"]}, {"fig-0001", "tbl-0001", "tbl-0002"})
        self.assertEqual(comparison["status"], "passed")
        self.assertTrue(comparison["input_lineage"]["all_frozen_baseline_hashes_verified"])
        self.assertTrue(comparison["comparison_policy"]["same_relative_canvas_regions"])
        self.assertFalse(comparison["comparison_policy"]["aesthetic_winner_declared"])
        self.assertEqual({item.name for item in COMPARISON.iterdir() if item.is_file()}, OUTPUT_NAMES)
        for name, region in comparison["crop_regions"].items():
            self.assertEqual(tuple(region["canvas_bbox"]), REGIONS[name])
            self.assertEqual(region["baseline_pixel_bbox"], region["hierarchical_pixel_bbox"])

    def test_alignment_contract_and_no_legacy_author_patch(self):
        text = load_json(PHASE2 / "flow_text_layout.json")
        roles: dict[str, list[dict]] = {}
        for block in text["text_blocks"]:
            roles.setdefault(block["text_role"], []).append(block)
        for role in ("poster_title", "authors", "macro_section_title"):
            self.assertTrue(roles[role])
            self.assertTrue(all(item["alignment"] == "center" and item["text_anchor"] == "middle" for item in roles[role]))
        for role in ("subsection_title", "bullet", "body", "annotation"):
            self.assertTrue(roles[role])
            self.assertTrue(all(item["alignment"] == "left" and item["text_anchor"] == "start" for item in roles[role]))
        authors = roles["authors"][0]
        self.assertNotEqual(authors["typography"]["font_size_pt"], 88)
        self.assertEqual(authors["typography"]["font_size_pt"], 62)

    def test_pre_upgrade_svg_is_frozen_and_stale_runtime_is_rejected(self):
        expected = file_sha256(PHASE4A / "poster_flow.svg")
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            with self.assertRaises(HierarchicalRendererError):
                render_hierarchical_svg(runtime_dir=PHASE3, phase2_dir=PHASE2, module3_dir=MODULE3, output_dir=Path(first), paper_slug="react")
            with self.assertRaises(HierarchicalRendererError):
                render_hierarchical_svg(runtime_dir=PHASE3, phase2_dir=PHASE2, module3_dir=MODULE3, output_dir=Path(second), paper_slug="react")
            self.assertFalse(any(Path(first).iterdir()))
            self.assertFalse(any(Path(second).iterdir()))
        self.assertEqual(file_sha256(PHASE4A / "poster_flow.svg"), expected)

    def test_frozen_baseline_hashes_and_comparison_repeat(self):
        hashes = load_json(BASELINE / "artifact_hashes.json")["files"]
        self.assertTrue(hashes)
        for name, expected in hashes.items():
            with self.subTest(name=name):
                self.assertEqual(file_sha256(BASELINE / name), expected)
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "comparison"
            value = run_phase4b2(
                paper_slug="react", baseline_root=BASELINE, module3_dir=MODULE3,
                phase2_dir=PHASE2, phase3_dir=PHASE3, phase4a_dir=PHASE4A,
                phase4b_dir=PHASE4B, source_template_svg=TEMPLATE, output_dir=output,
            )
            self.assertEqual(value["status"], "passed")
            self.assertEqual({item.name for item in output.iterdir()}, OUTPUT_NAMES)
            for name in OUTPUT_NAMES:
                if name.endswith(".png"):
                    self.assertEqual(file_sha256(output / name), file_sha256(COMPARISON / name))

    def test_generic_engines_have_no_react_branch_or_network_call(self):
        engines = [
            "hierarchical_assignment.py", "hierarchical_flow_layout.py",
            "hierarchical_typography.py", "runtime_template_compiler.py",
            "runtime_template_validator.py", "hierarchical_renderer.py",
            "hierarchical_full_validator.py", "hierarchical_phase4b2.py",
        ]
        forbidden_network = ("requests.", "httpx.", "urlopen(", "openai.", "anthropic.")
        react_branch = re.compile(r"\bif\b[^\n]*(?:paper_slug|paper)\s*(?:==|in)\s*[^\n]*react", re.IGNORECASE)
        for name in engines:
            source = (BACKEND / name).read_text(encoding="utf-8")
            with self.subTest(name=name):
                self.assertIsNone(react_branch.search(source))
                self.assertFalse(any(marker in source for marker in forbidden_network))
        self.assertFalse((ROOT / "evaluation/svg-flow-hierarchical-v1/llama").exists())


if __name__ == "__main__":
    unittest.main()
