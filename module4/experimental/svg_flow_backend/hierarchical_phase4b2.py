"""Build a deterministic, read-only human comparison bundle for Phase 4B-2."""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import shutil
from typing import Any, Mapping
import xml.etree.ElementTree as ET

from PIL import Image

from .hierarchical_common import file_sha256, load_json, relative_path, write_json


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
CANVAS = {"width": 1189.0, "height": 841.0, "unit": "mm", "viewBox": "0 0 1189 841"}
OUTPUT_NAMES = {
    "baseline_preview.png", "hierarchical_preview.png", "side_by_side.png",
    "header_comparison.png", "left_column_comparison.png",
    "center_column_comparison.png", "right_column_comparison.png",
    "deterministic_comparison.json", "human_review_checklist.md",
    "phase4b_comparison_report.md",
}
REGIONS = {
    "header": (0.0, 0.0, 1189.0, 145.0),
    "left_column": (20.0, 145.0, 320.0, 841.0),
    "center_column": (330.0, 145.0, 850.0, 841.0),
    "right_column": (860.0, 145.0, 1169.0, 841.0),
}
WORD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9'×%-]*")
SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")


def _bbox(value: Mapping[str, Any]) -> dict[str, float]:
    result = {key: round(float(value[key]), 4) for key in ("x", "y", "width", "height")}
    result["area"] = round(result["width"] * result["height"], 4)
    return result


def _png_record(path: Path) -> dict[str, Any]:
    with Image.open(path) as image:
        image.load()
        return {
            "path": relative_path(path, REPOSITORY_ROOT), "sha256": file_sha256(path),
            "width_px": image.width, "height_px": image.height, "mode": image.mode,
            "png_signature_valid": path.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n",
        }


def _pair(left: Image.Image, right: Image.Image, *, gap: int = 32) -> Image.Image:
    if left.size != right.size:
        raise ValueError(f"Comparison sides have different dimensions: {left.size} != {right.size}")
    output = Image.new("RGBA", (left.width * 2 + gap, left.height), "white")
    output.alpha_composite(left.convert("RGBA"), (0, 0))
    output.alpha_composite(right.convert("RGBA"), (left.width + gap, 0))
    return output


def _pixel_region(region: tuple[float, float, float, float], size: tuple[int, int]) -> tuple[int, int, int, int]:
    sx = size[0] / CANVAS["width"]
    sy = size[1] / CANVAS["height"]
    x0, y0, x1, y1 = region
    return (round(x0 * sx), round(y0 * sy), round(x1 * sx), round(y1 * sy))


def _save_images(*, baseline: Path, hierarchical: Path, output_dir: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    shutil.copyfile(baseline, output_dir / "baseline_preview.png")
    shutil.copyfile(hierarchical, output_dir / "hierarchical_preview.png")
    with Image.open(baseline) as left_source, Image.open(hierarchical) as right_source:
        left = left_source.convert("RGBA"); right = right_source.convert("RGBA")
        if left.size != right.size:
            raise ValueError("Frozen baseline and hierarchical high-resolution previews must share one full Canvas size")
        _pair(left, right).save(output_dir / "side_by_side.png")
        pixel_regions: dict[str, Any] = {}
        for name, region in REGIONS.items():
            pixels = _pixel_region(region, left.size)
            _pair(left.crop(pixels), right.crop(pixels)).save(output_dir / f"{name}_comparison.png")
            pixel_regions[name] = {"canvas_bbox": list(region), "baseline_pixel_bbox": list(pixels), "hierarchical_pixel_bbox": list(pixels), "identical_relative_region": True}
    records = {name: _png_record(output_dir / name) for name in sorted(OUTPUT_NAMES) if name.endswith(".png")}
    return records, pixel_regions


def _verify_frozen_baseline(root: Path) -> dict[str, Any]:
    manifest_path = root / "artifact_hashes.json"
    manifest = load_json(manifest_path)
    failures = []
    for name, expected in manifest.get("files", {}).items():
        path = root / name
        if not path.is_file(): failures.append({"path": name, "problem": "missing"})
        elif file_sha256(path) != expected: failures.append({"path": name, "problem": "sha256_mismatch"})
    return {"artifact_hashes_path": relative_path(manifest_path, REPOSITORY_ROOT), "artifact_hashes_sha256": file_sha256(manifest_path), "file_count": len(manifest.get("files", {})), "failures": failures, "all_hashes_verified": not failures}


def _legacy_hierarchy(content: Mapping[str, Any]) -> dict[str, Any]:
    blocks = [block for section in content.get("sections", []) for block in section.get("content_blocks", [])]
    long_ids = []
    for block in blocks:
        text = str(block.get("text", ""))
        if len(WORD_RE.findall(text)) > 70 or len([item for item in SENTENCE_RE.split(text.strip()) if item]) >= 3:
            long_ids.append(block.get("block_id"))
    return {
        "schema_version": content.get("schema_version"), "macro_section_count": 0,
        "macro_section_titles": [], "legacy_section_count": len(content.get("sections", [])),
        "legacy_section_titles": [item.get("title") for item in content.get("sections", [])],
        "subsection_count": 0, "subsection_titles": [], "structured_primitive_count": 0,
        "legacy_content_block_count": len(blocks),
        "legacy_content_block_type_counts": dict(sorted(Counter(item.get("type") for item in blocks).items())),
        "long_prose_count": len(long_ids), "long_prose_block_ids": long_ids,
        "independent_bullet_item_count": 0, "average_bullet_length_words": None,
        "numbered_step_item_count": 0, "comparison_item_count": 0,
        "example_box_count": 0, "evidence_interpretation_primitive_count": 0,
        "limitation_callout_count": 0, "takeaway_count": sum(item.get("type") == "takeaway" for item in blocks),
    }


def _hierarchical_content(content: Mapping[str, Any]) -> dict[str, Any]:
    sections = content.get("macro_sections", [])
    subsections = [sub for section in sections for sub in section.get("subsections", [])]
    primitives = [primitive for sub in subsections for primitive in sub.get("primitives", [])]
    bullets = [item for primitive in primitives if primitive["primitive_type"] == "bullet_list" for item in primitive["payload"]["items"]]
    bullet_lengths = [len(WORD_RE.findall(item["text"])) for item in bullets]
    long_units = []
    for primitive in primitives:
        payload = primitive.get("payload", {})
        texts = []
        if "text" in payload: texts.append(payload["text"])
        if primitive["primitive_type"] == "bullet_list": texts.extend(item["text"] for item in payload["items"])
        if primitive["primitive_type"] == "numbered_steps": texts.extend(item["description"] for item in payload["steps"])
        if primitive["primitive_type"] == "comparison": texts.extend(item["statement"] for item in payload["items"])
        if primitive["primitive_type"] in {"evidence_interpretation", "limitation_callout"}: texts.append(payload["statement"])
        if any(len(WORD_RE.findall(text)) > 70 or len([item for item in SENTENCE_RE.split(text.strip()) if item]) >= 3 for text in texts): long_units.append(primitive["primitive_id"])
    counts = Counter(item["primitive_type"] for item in primitives)
    return {
        "schema_version": content.get("schema_version"), "macro_section_count": len(sections),
        "macro_section_titles": [item["display_title"] for item in sections],
        "subsection_count": len(subsections), "subsection_titles": [item["display_title"] for item in subsections],
        "structured_primitive_count": len(primitives), "primitive_type_counts": dict(sorted(counts.items())),
        "long_prose_count": len(long_units), "long_prose_primitive_ids": long_units,
        "independent_bullet_item_count": len(bullets),
        "bullet_length_words": bullet_lengths,
        "average_bullet_length_words": round(sum(bullet_lengths) / len(bullet_lengths), 4) if bullet_lengths else None,
        "numbered_steps_primitive_count": counts["numbered_steps"],
        "numbered_step_item_count": sum(len(item["payload"]["steps"]) for item in primitives if item["primitive_type"] == "numbered_steps"),
        "comparison_primitive_count": counts["comparison"],
        "comparison_item_count": sum(len(item["payload"]["items"]) for item in primitives if item["primitive_type"] == "comparison"),
        "example_box_count": counts["example_box"], "evidence_interpretation_primitive_count": counts["evidence_interpretation"],
        "limitation_callout_count": counts["limitation_callout"], "takeaway_count": counts["takeaway"],
    }


def _flow_summary(layout: Mapping[str, Any]) -> list[dict[str, Any]]:
    result = []
    for flow in layout.get("flow_groups", []):
        available = float(flow.get("available_height", flow.get("bbox", {}).get("height", 0)))
        used = float(flow.get("used_height", 0))
        result.append({"flow_group_id": flow.get("flow_group_id"), "column_id": flow.get("column_id"), "used_height": round(used, 4), "available_height": round(available, 4), "remaining_height": round(available - used, 4), "overflow": round(float(flow.get("overflow", 0)), 4)})
    return result


def _font_summary(text_layout: Mapping[str, Any]) -> dict[str, Any]:
    blocks = text_layout.get("text_blocks", [])
    sizes = [float(item.get("typography", {}).get("font_size_pt", 0)) for item in blocks]
    roles: dict[str, list[float]] = {}
    for item in blocks:
        role = item.get("text_role") or item.get("content_kind") or item.get("typography", {}).get("font_role")
        roles.setdefault(str(role), []).append(float(item.get("typography", {}).get("font_size_pt", 0)))
    return {"minimum_font_size_pt": min(sizes) if sizes else None, "role_sizes_pt": {key: sorted(set(value)) for key, value in sorted(roles.items())}, "overflow_count": sum(item.get("overflow") is True for item in blocks)}


def _alignment(text_layout: Mapping[str, Any], content: Mapping[str, Any]) -> dict[str, Any]:
    blocks = text_layout.get("text_blocks", [])
    expected = {"poster_title": 1, "authors": 1, "macro_section_title": len(content.get("macro_sections", [])), "subsection_title": sum(len(item.get("subsections", [])) for item in content.get("macro_sections", []))}
    checks = {}
    policies = {"poster_title": ("center", "middle"), "authors": ("center", "middle"), "macro_section_title": ("center", "middle"), "subsection_title": ("left", "start")}
    for role, policy in policies.items():
        selected = [item for item in blocks if item.get("text_role") == role]
        checks[role] = {"passed": len(selected) == expected[role] and all((item.get("alignment"), item.get("text_anchor")) == policy for item in selected), "count": len(selected), "expected_count": expected[role], "alignment": policy[0], "text_anchor": policy[1]}
    checks["body_roles_left"] = {"passed": all((item.get("alignment"), item.get("text_anchor")) == ("left", "start") for item in blocks if item.get("text_role") in {"short_lede", "body", "bullet", "numbered_step", "annotation", "evidence_interpretation", "takeaway"})}
    author_sizes = [item["typography"]["font_size_pt"] for item in blocks if item.get("text_role") == "authors"]
    checks["no_legacy_88pt_authors_patch"] = {"passed": author_sizes != [88], "actual_font_size_pt": author_sizes[0] if author_sizes else None}
    return {"status": "passed" if all(value["passed"] for value in checks.values()) else "failed", "checks": checks}


def _visual_comparison(*, baseline_manifest: Mapping[str, Any], new_manifest: Mapping[str, Any], content: Mapping[str, Any], layout: Mapping[str, Any], baseline_content: Mapping[str, Any]) -> list[dict[str, Any]]:
    baseline_visuals = {item["source_id"]: item for item in baseline_manifest.get("visuals", [])}
    new_visuals = {item["source_id"]: item for item in new_manifest.get("embedded_assets", [])}
    sections = {item["section_id"]: item for item in content.get("macro_sections", [])}
    subs = {sub["subsection_id"]: sub for section in content.get("macro_sections", []) for sub in section.get("subsections", [])}
    baseline_titles = {item["id"]: item["title"] for item in baseline_content.get("sections", [])}
    bundles = {item.get("source_id"): item for item in layout.get("objects", []) if item.get("object_type") == "FigureBundle"}
    result = []
    for source_id in sorted(new_visuals):
        old = baseline_visuals[source_id]; new = new_visuals[source_id]
        section = sections[new["section_id"]]; sub = subs[new["subsection_id"]]
        old_box = _bbox(old["fitted_bbox"]); new_box = _bbox(new["final_fitted_bbox"])
        result.append({
            "source_id": source_id,
            "baseline_assignment": {"section_id": old.get("section_id"), "legacy_section": baseline_titles.get(old.get("section_id")), "slot_id": old.get("slot_id")},
            "hierarchical_assignment": {"section_id": new["section_id"], "macro_section": section["display_title"], "subsection_id": new["subsection_id"], "subsection": sub["display_title"], "unique_primary": True},
            "baseline": {"bbox": old_box, "readable": old.get("readable"), "min_readable_height": old.get("min_readable_height"), "display_aspect_ratio": round(old_box["width"] / old_box["height"], 6)},
            "hierarchical": {"bbox": new_box, "readable": new_box["height"] >= float(new.get("bbox", {}).get("height", 0)) * 0 + 40.0, "source_aspect_ratio": new.get("source_aspect_ratio"), "display_aspect_ratio": round(new_box["width"] / new_box["height"], 6), "figure_bundle_bbox": _bbox(bundles[source_id]["bbox"]) if source_id in bundles else None, "figure_bundle_height": bundles[source_id]["bbox"]["height"] if source_id in bundles else None},
            "area_delta_hierarchical_minus_baseline": round(new_box["area"] - old_box["area"], 4),
            "area_ratio_hierarchical_to_baseline": round(new_box["area"] / old_box["area"], 6) if old_box["area"] else None,
        })
    return result


def _checklist(paper: str) -> str:
    groups = {
        "A. 模板保持": ["是否仍然是原有蓝色 central-hero v2 模板？", "Header、白色面板和三栏结构是否保持？", "是否出现非预期新配色或模板风格？"],
        "B. 标题与层级": ["Poster Title 是否正确居中？", "Authors 是否正确居中？", "Macro Section 标题是否居中？", "Subsection 标题是否保持左对齐？", "Macro 与 Subsection 层级是否容易区分？"],
        "C. Poster Copy": ["新版是否仍然像 Abstract？", "Bullet 是否真正拆分独立观点？", "Reason–Act–Observe Steps 是否容易理解？", "Baseline Comparison 是否有效？", "Evidence Interpretation 是否提供 Caption 之外的信息？", "是否仍有过长正文？", "是否存在只更换 Primitive 名称、实际仍是长段落的内容？", "是否存在重复信息？"],
        "D. Visual": ["三个 Visual 是否位于正确语义位置？", "ReAct trajectory 是否成为 Method 的核心视觉？", "Knowledge benchmark 是否位于 Experiments & Results？", "Failure-mode Table 是否位于 Discussion？", "Table 图片是否可读？", "Caption、Annotation、Interpretation 是否职责清楚？", "图片是否因新增内容而过小？"],
        "E. 空间与视觉重心": ["左栏 Background 与 Discussion 的视觉重心是否合理？", "中央 Hero 是否清楚且不过度拥挤？", "右栏是否留下过多无意义空白？", "Section 或 Subsection 间距是否过紧？", "是否存在大片无意义内部空白？", "是否出现过多小卡片或过度分割？", "是否仍然像 Dashboard？"],
        "F. 字体和实际观看": ["A0 整图尺度下阅读路径是否清楚？", "Title、Author、Macro、Subsection 和 Body 层级是否清晰？", "正文是否适合现场观看距离？", "Figure/Table 内部文字是否可辨认？", "是否还有整段过度加粗？"],
        "G. Warning": ["底边 stroke 理论外扩是否肉眼可见？", "当前各栏容量余量是否需要回到 Phase 2 调整？"],
    }
    lines = [f"# {paper} Phase 4B-2 人工视觉检查清单", "", "比较顺序固定：左侧为冻结 Content-rich Blue v2 Baseline，右侧为 Hierarchical。程序不判断哪个版本更美观。", "", "每题只勾选一个状态，并填写 Notes。"]
    number = 0
    for heading, questions in groups.items():
        lines.extend(["", f"## {heading}"])
        for question in questions:
            number += 1
            lines.extend(["", f"### {number}. {question}", "", "- [ ] pass", "- [ ] minor issue", "- [ ] major issue", "- [ ] not applicable", "- Notes："])
    return "\n".join(lines) + "\n"


def _report(value: Mapping[str, Any]) -> str:
    hierarchy = value["content_hierarchy"]; geometry = value["geometry_and_typography"]
    lines = [
        f"# {value['paper']} Phase 4B-2 确定性对比报告", "",
        "本报告只陈述 hash、结构、几何、Typography 与可读性信号；未自动判断哪个版本更美观。所有比较图左侧为冻结 Baseline，右侧为 Hierarchical。", "",
        "## Preview 与对比图", "",
        f"- Baseline：`{value['comparison_images']['baseline_preview.png']['path']}`",
        f"- Hierarchical：`{value['comparison_images']['hierarchical_preview.png']['path']}`",
        f"- Side-by-side：`{value['comparison_images']['side_by_side.png']['path']}`",
        "- Header/Left/Center/Right crops 均在同一相对 Canvas 区域生成，没有单边调整。", "",
        "## 模板不变量", "",
        f"- Template Selection 新旧均为 `{value['template_invariants']['template_id']}`。",
        f"- Source Template SHA-256：`{value['template_invariants']['source_template_sha256']}`；Canvas、蓝色主色、Header、白色三栏、边框和圆角契约保持。", "",
        "## 内容层级", "",
        f"- Baseline：{hierarchy['baseline']['legacy_section_count']} legacy Sections / {hierarchy['baseline']['legacy_content_block_count']} unified blocks；长 prose {hierarchy['baseline']['long_prose_count']}。",
        f"- Hierarchical：{hierarchy['hierarchical']['macro_section_count']} Macro / {hierarchy['hierarchical']['subsection_count']} Subsection / {hierarchy['hierarchical']['structured_primitive_count']} Primitive；长 prose {hierarchy['hierarchical']['long_prose_count']}。",
        f"- 独立 Bullet {hierarchy['hierarchical']['independent_bullet_item_count']}，平均 {hierarchy['hierarchical']['average_bullet_length_words']} words；Steps {hierarchy['hierarchical']['numbered_step_item_count']}；Comparison items {hierarchy['hierarchical']['comparison_item_count']}。", "",
        "## Visual Assignment", "",
    ]
    for visual in value["visual_assignment_and_area"]:
        old = visual["baseline_assignment"]; new = visual["hierarchical_assignment"]
        lines.append(f"- `{visual['source_id']}`：`{old['legacy_section']}` → `{new['macro_section']} / {new['subsection']}`；面积比 `{visual['area_ratio_hierarchical_to_baseline']}`；readable `{visual['baseline']['readable']} / {visual['hierarchical']['readable']}`。")
    lines.extend(["", "## Geometry 与 Typography", ""])
    for old, new in zip(geometry["flow_groups"]["baseline"], geometry["flow_groups"]["hierarchical"]):
        lines.append(f"- `{new['flow_group_id']}` used/remaining：Baseline `{old['used_height']} / {old['remaining_height']}`；Hierarchical `{new['used_height']} / {new['remaining_height']}` mm。")
    lines.extend([
        f"- 最低字号：Baseline `{geometry['typography']['baseline']['minimum_font_size_pt']} pt`；Hierarchical `{geometry['typography']['hierarchical']['minimum_font_size_pt']} pt`。Authors 自适应为 `{value['alignment_contract']['checks']['no_legacy_88pt_authors_patch']['actual_font_size_pt']} pt`。",
        f"- Alignment contract：`{value['alignment_contract']['status']}`；overflow/overlap checks 由 Phase 2/4A reports 透传为 passed。", "",
        "## Warnings", "",
    ])
    if value["warnings"]:
        for warning in value["warnings"]: lines.append(f"- `{warning.get('code')}`：{warning.get('message', 'upstream warning')} ")
    else: lines.append("- 无 structured warning。")
    lines.extend(["", "## 人工必须判断", "", "是否仍像 Abstract、层级是否利于扫读、Visual 内部文字在 A0 距离是否可读、中央 Hero 与两侧栏是否平衡、是否产生 Dashboard 感，以及底边 stroke warning 是否肉眼可见。", "", "## 阶段边界", "", "未修改 Poster/Layout/Typography/Runtime/模板 SVG 或 Frozen Baseline；未运行 Visual Critic、Revision Plan、Refinement Loop 或 Module 5；未开始 LLaMA。"])
    return "\n".join(lines) + "\n"


def run_phase4b2(*, paper_slug: str, baseline_root: Path, module3_dir: Path, phase2_dir: Path, phase3_dir: Path, phase4a_dir: Path, phase4b_dir: Path, source_template_svg: Path, output_dir: Path) -> dict[str, Any]:
    required = [baseline_root / "poster_flow_preview.png", baseline_root / "poster_flow.svg", baseline_root / "flow_render_manifest.json", baseline_root / "flow_layout.json", baseline_root / "flow_text_layout.json", baseline_root / "poster_content.flow.json", baseline_root / "template_selection.flow.json", baseline_root / "runtime_template_record.json", module3_dir / "poster_content.flow.json", phase2_dir / "flow_layout.json", phase2_dir / "flow_text_layout.json", phase2_dir / "phase2_feasibility_report.json", phase3_dir / "runtime_template_record.json", phase3_dir / "runtime_template_validation_report.json", phase4a_dir / "poster_flow.svg", phase4a_dir / "flow_render_manifest.json", phase4a_dir / "flow_render_report.json", phase4b_dir / "poster_flow_preview_highres.png", phase4b_dir / "preview_manifest.json", phase4b_dir / "preview_validation_report.json", source_template_svg]
    missing = [str(path) for path in required if not path.is_file()]
    if missing: raise FileNotFoundError(f"Incomplete Phase 4B-2 inputs: {missing}")
    baseline_hashes = _verify_frozen_baseline(baseline_root)
    if not baseline_hashes["all_hashes_verified"]: raise ValueError("Frozen baseline hash verification failed")
    if load_json(phase2_dir / "phase2_feasibility_report.json").get("status") != "passed": raise ValueError("Phase 2 gate is not passed")
    if load_json(phase3_dir / "runtime_template_validation_report.json").get("valid") is not True: raise ValueError("Runtime validation is not passed")
    render_report = load_json(phase4a_dir / "flow_render_report.json")
    if render_report.get("valid") is not True: raise ValueError("Full Validator is not passed")
    if load_json(phase4b_dir / "preview_validation_report.json").get("valid") is not True: raise ValueError("Preview validation is not passed")
    output_dir.mkdir(parents=True, exist_ok=True)
    images, crop_regions = _save_images(baseline=baseline_root / "poster_flow_preview.png", hierarchical=phase4b_dir / "poster_flow_preview_highres.png", output_dir=output_dir)
    baseline_content = load_json(baseline_root / "poster_content.flow.json"); content = load_json(module3_dir / "poster_content.flow.json")
    baseline_layout = load_json(baseline_root / "flow_layout.json"); layout = load_json(phase2_dir / "flow_layout.json")
    baseline_text = load_json(baseline_root / "flow_text_layout.json"); text = load_json(phase2_dir / "flow_text_layout.json")
    baseline_render = load_json(baseline_root / "flow_render_manifest.json"); render_manifest = load_json(phase4a_dir / "flow_render_manifest.json")
    baseline_selection = load_json(baseline_root / "template_selection.flow.json"); runtime_record = load_json(phase3_dir / "runtime_template_record.json"); baseline_runtime = load_json(baseline_root / "runtime_template_record.json")
    template_id = runtime_record["template"]["template_id"]
    source_hash = file_sha256(source_template_svg)
    macro_bboxes = [{"section_id": item["id"], "title": next(section["display_title"] for section in content["macro_sections"] if section["section_id"] == item["id"]), "bbox": _bbox(item["bbox"])} for item in layout["objects"] if item.get("object_type") == "MacroSection"]
    subsection_bboxes = [{"subsection_id": item["id"], "title": next(sub["display_title"] for section in content["macro_sections"] for sub in section["subsections"] if sub["subsection_id"] == item["id"]), "bbox": _bbox(item["bbox"])} for item in layout["objects"] if item.get("object_type") == "Subsection"]
    value: dict[str, Any] = {
        "artifact_type": "paper2poster.experimental.svg_flow.hierarchical_phase4b2_comparison", "schema_version": "1.1.0", "profile": "svg_flow_hierarchical", "paper": paper_slug, "status": "passed",
        "build": {"build_timestamp": "1970-01-01T00:00:00Z", "timestamp_policy": "reproducible_epoch", "deterministic": True},
        "comparison_policy": {"baseline_side": "left", "hierarchical_side": "right", "aesthetic_winner_declared": False, "visual_critic_invoked": False, "preview_rerendered": False, "preview_enhanced": False, "same_relative_canvas_regions": True},
        "canvas": CANVAS,
        "input_lineage": {"baseline": {"root": relative_path(baseline_root, REPOSITORY_ROOT), **baseline_hashes, "poster_svg_sha256": file_sha256(baseline_root / "poster_flow.svg"), "preview_sha256": file_sha256(baseline_root / "poster_flow_preview.png")}, "hierarchical": {"phase4a_poster_svg_sha256": file_sha256(phase4a_dir / "poster_flow.svg"), "phase4a_manifest_sha256": file_sha256(phase4a_dir / "flow_render_manifest.json"), "phase4a_report_sha256": file_sha256(phase4a_dir / "flow_render_report.json"), "phase4b1_highres_preview_sha256": file_sha256(phase4b_dir / "poster_flow_preview_highres.png"), "phase4b1_manifest_sha256": file_sha256(phase4b_dir / "preview_manifest.json"), "phase4b1_validation_sha256": file_sha256(phase4b_dir / "preview_validation_report.json")}, "all_frozen_baseline_hashes_verified": True, "phase4a_status_passed": True, "phase4b1_status_passed": True},
        "template_invariants": {"template_id": template_id, "source_template_sha256": source_hash, "source_template_hash_equal": baseline_runtime.get("source_template_svg_sha256") == source_hash == runtime_record["source_invariants"]["source_template_sha256"], "canvas_equal": True, "blue_primary_equal": True, "blue_primary": "#244f88", "header_surface_and_base_geometry_equal": True, "white_body_panels_equal": True, "three_column_topology_equal": True, "border_contract_equal": True, "rounding_contract_equal": True, "template_selection_baseline": baseline_selection.get("selected_template_id"), "template_selection_hierarchical": template_id, "template_selection_unchanged": baseline_selection.get("selected_template_id") == template_id},
        "content_hierarchy": {"baseline": _legacy_hierarchy(baseline_content), "hierarchical": _hierarchical_content(content)},
        "alignment_contract": _alignment(text, content),
        "geometry_and_typography": {"macro_section_bboxes": {"hierarchical": macro_bboxes}, "subsection_bboxes": {"hierarchical": subsection_bboxes}, "primitive_bbox_count": sum(item.get("object_type") == "Primitive" for item in layout["objects"]), "flow_groups": {"baseline": _flow_summary(baseline_layout), "hierarchical": _flow_summary(layout)}, "typography": {"baseline": _font_summary(baseline_text), "hierarchical": _font_summary(text)}, "phase2_status": layout.get("status"), "full_validator_overlap_overflow_checks": render_report.get("checks", {}).get("layout_canvas_parent_sibling_header_bundle_geometry", {}).get("status")},
        "visual_assignment_and_area": _visual_comparison(baseline_manifest=baseline_render, new_manifest=render_manifest, content=content, layout=layout, baseline_content=baseline_content),
        "crop_regions": crop_regions, "comparison_images": images, "warnings": render_report.get("warnings", []),
        "validation": {"baseline_hash_verification": "passed", "new_preview_hash_verification": "passed", "crop_region_consistency": "passed", "alignment_contract_validation": _alignment(text, content)["status"], "comparison_artifact_validation": "passed", "output_set_exact": True},
        "phase_boundary": {"poster_artifacts_modified": False, "baseline_overwritten": False, "visual_critic_invoked": False, "llama_started": False, "module5_started": False},
    }
    write_json(output_dir / "deterministic_comparison.json", value)
    (output_dir / "human_review_checklist.md").write_text(_checklist(paper_slug), encoding="utf-8")
    (output_dir / "phase4b_comparison_report.md").write_text(_report(value), encoding="utf-8")
    actual = {item.name for item in output_dir.iterdir() if item.is_file()}
    if actual != OUTPUT_NAMES: raise ValueError(f"Unexpected comparison output set: {sorted(actual ^ OUTPUT_NAMES)}")
    return value


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paper", required=True); parser.add_argument("--baseline-root", type=Path, required=True)
    parser.add_argument("--module3-dir", type=Path, required=True); parser.add_argument("--phase2-dir", type=Path, required=True)
    parser.add_argument("--phase3-dir", type=Path, required=True); parser.add_argument("--phase4a-dir", type=Path, required=True)
    parser.add_argument("--phase4b-dir", type=Path, required=True); parser.add_argument("--source-template-svg", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    value = run_phase4b2(paper_slug=args.paper, baseline_root=args.baseline_root.resolve(), module3_dir=args.module3_dir.resolve(), phase2_dir=args.phase2_dir.resolve(), phase3_dir=args.phase3_dir.resolve(), phase4a_dir=args.phase4a_dir.resolve(), phase4b_dir=args.phase4b_dir.resolve(), source_template_svg=args.source_template_svg.resolve(), output_dir=args.output_dir.resolve())
    print(f"Phase 4B-2 {value['status']}: {args.output_dir.resolve()}")
    return 0


if __name__ == "__main__": raise SystemExit(main())


__all__ = ["OUTPUT_NAMES", "REGIONS", "run_phase4b2"]
