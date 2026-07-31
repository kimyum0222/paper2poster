"""Deterministic baseline-versus-flow metrics and visual comparison."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
from typing import Any, Mapping

from PIL import Image, ImageDraw

from module3.common import file_sha256, load_json_object, write_json_atomic

from .agent_common import word_count


COMPARISON_VERSION = "1.0.0"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _area(box: Mapping[str, Any]) -> float:
    return float(box["width"]) * float(box["height"])


def _content_blocks(value: Mapping[str, Any]) -> dict[str, Mapping[str, Any]]:
    return {
        block["block_id"]: block
        for section in value["sections"]
        for block in section["content_blocks"]
    }


def _preview_white_ratio(path: Path) -> float:
    with Image.open(path) as source:
        image = source.convert("RGB")
        image.thumbnail((768, 768), Image.Resampling.LANCZOS)
        pixels = list(image.getdata())
    if not pixels:
        return 0.0
    near_white = sum(
        1
        for red, green, blue in pixels
        if red >= 245 and green >= 245 and blue >= 245
    )
    return round(near_white / len(pixels), 6)


def create_side_by_side(
    baseline_preview: str | Path,
    flow_preview: str | Path,
    output_path: str | Path,
) -> Path:
    """Create a labeled comparison without modifying either source preview."""
    baseline_path = Path(baseline_preview).expanduser().resolve()
    flow_path = Path(flow_preview).expanduser().resolve()
    output = Path(output_path).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(baseline_path) as left_source, Image.open(
        flow_path
    ) as right_source:
        left = left_source.convert("RGB")
        right = right_source.convert("RGB")
        panel_width = 1400
        panel_height = round(
            panel_width
            * max(
                left.height / left.width,
                right.height / right.width,
            )
        )
        left.thumbnail(
            (panel_width, panel_height), Image.Resampling.LANCZOS
        )
        right.thumbnail(
            (panel_width, panel_height), Image.Resampling.LANCZOS
        )
        label_height = 54
        canvas = Image.new(
            "RGB",
            (panel_width * 2, panel_height + label_height),
            "#f3f4f6",
        )
        canvas.paste(
            left,
            (
                (panel_width - left.width) // 2,
                label_height + (panel_height - left.height) // 2,
            ),
        )
        canvas.paste(
            right,
            (
                panel_width + (panel_width - right.width) // 2,
                label_height + (panel_height - right.height) // 2,
            ),
        )
        draw = ImageDraw.Draw(canvas)
        draw.text((24, 18), "CURRENT MODULE 4 BASELINE", fill="#14213d")
        draw.text(
            (panel_width + 24, 18),
            "EXPERIMENTAL SVG FLOW BACKEND",
            fill="#14213d",
        )
        canvas.save(output, format="PNG", optimize=True)
    return output


def compute_comparison(
    *,
    poster_narrative_path: str | Path,
    poster_content_path: str | Path,
    poster_spec_path: str | Path,
    poster_assets_path: str | Path,
    fitted_content_path: str | Path,
    assignment_path: str | Path,
    baseline_layout_path: str | Path,
    baseline_manifest_path: str | Path,
    baseline_report_path: str | Path,
    baseline_preview_path: str | Path,
    flow_layout_path: str | Path,
    flow_text_layout_path: str | Path,
    flow_manifest_path: str | Path,
    flow_report_path: str | Path,
    flow_preview_path: str | Path,
) -> dict[str, Any]:
    paths = {
        name: Path(value).expanduser().resolve()
        for name, value in {
            "poster_narrative": poster_narrative_path,
            "poster_content": poster_content_path,
            "poster_spec": poster_spec_path,
            "poster_assets": poster_assets_path,
            "fitted_content": fitted_content_path,
            "assignment": assignment_path,
            "baseline_layout": baseline_layout_path,
            "baseline_manifest": baseline_manifest_path,
            "baseline_report": baseline_report_path,
            "baseline_preview": baseline_preview_path,
            "flow_layout": flow_layout_path,
            "flow_text_layout": flow_text_layout_path,
            "flow_manifest": flow_manifest_path,
            "flow_report": flow_report_path,
            "flow_preview": flow_preview_path,
        }.items()
    }
    original = load_json_object(paths["poster_content"])
    fitted = load_json_object(paths["fitted_content"])
    assets = load_json_object(paths["poster_assets"])
    assignment = load_json_object(paths["assignment"])
    baseline_layout = load_json_object(paths["baseline_layout"])
    baseline_manifest = load_json_object(paths["baseline_manifest"])
    baseline_report = load_json_object(paths["baseline_report"])
    flow_layout = load_json_object(paths["flow_layout"])
    flow_text_layout = load_json_object(paths["flow_text_layout"])
    flow_manifest = load_json_object(paths["flow_manifest"])
    flow_report = load_json_object(paths["flow_report"])

    original_blocks = _content_blocks(original)
    fitted_blocks = _content_blocks(fitted)
    compression = []
    for block_id, after in fitted_blocks.items():
        before = original_blocks[block_id]
        if before["text"] != after["text"]:
            compression.append(
                {
                    "content_block_id": block_id,
                    "before_words": word_count(before["text"]),
                    "after_words": word_count(after["text"]),
                    "removed_words": (
                        word_count(before["text"])
                        - word_count(after["text"])
                    ),
                    "compression_summary": after["lineage"][
                        "compression_summary"
                    ],
                    "removed_low_priority_content": after["lineage"][
                        "removed_low_priority_content"
                    ],
                }
            )

    baseline_sections = {
        item["id"]: item for item in baseline_layout["sections"]
    }
    baseline_section_area = sum(
        float(item["allocated_area"]) for item in baseline_sections.values()
    )
    baseline_text_area = sum(
        _area(item["bbox"])
        for item in baseline_manifest["texts"]
        if item.get("section_id") is not None
    )
    baseline_visual_area = sum(
        _area(item["fitted_bbox"]) for item in baseline_manifest["visuals"]
    )
    baseline_visual_areas = {
        item["source_id"]: round(_area(item["fitted_bbox"]), 4)
        for item in baseline_manifest["visuals"]
    }
    baseline_layout_visuals = {
        item["source_id"]: item
        for item in baseline_layout["visual_elements"]
    }
    baseline_hero_sources = {
        source_id
        for source_id, item in baseline_layout_visuals.items()
        if item["size_level"] == "hero"
    }
    baseline_hero_area = sum(
        baseline_visual_areas[source_id]
        for source_id in baseline_hero_sources
    )
    baseline_hero_section_area = sum(
        float(baseline_sections[item["section_id"]]["allocated_area"])
        for source_id, item in baseline_layout_visuals.items()
        if source_id in baseline_hero_sources
    )
    baseline_font_sizes = [
        float(item["font_size_pt"])
        for item in baseline_manifest["texts"]
    ] + [
        float(item["font_size_pt"])
        for item in baseline_manifest["header"]["blocks"]
        if item.get("font_size_pt") is not None
    ]
    baseline_coverage = [
        float(item["effective_coverage_ratio"])
        for item in baseline_manifest["visuals"]
    ]
    flow_metrics = flow_report["metrics"]

    actual_hashes = {
        name: file_sha256(paths[name])
        for name in (
            "poster_narrative",
            "poster_content",
            "poster_spec",
            "poster_assets",
        )
    }
    baseline_source = baseline_layout["source"]
    baseline_input_matches = {
        "poster_spec": (
            baseline_source["poster_spec_sha256"]
            == actual_hashes["poster_spec"]
        ),
        "poster_content": (
            baseline_source["poster_content_sha256"]
            == actual_hashes["poster_content"]
        ),
        "poster_assets": (
            baseline_source["poster_assets_sha256"]
            == actual_hashes["poster_assets"]
        ),
        "document_id": (
            baseline_layout["document_id"]
            == flow_layout["document_id"]
            == original["document_id"]
        ),
    }
    flow_input_matches = {
        "poster_narrative": (
            flow_layout["inputs"]["poster_narrative"]["sha256"]
            == actual_hashes["poster_narrative"]
        ),
        "poster_content": (
            flow_text_layout["source"]["poster_content_identity"]["sha256"]
            == actual_hashes["poster_content"]
        ),
        "poster_spec": (
            flow_layout["inputs"]["poster_spec"]["sha256"]
            == actual_hashes["poster_spec"]
        ),
        "poster_assets": (
            flow_manifest["source"]["poster_assets"]["sha256"]
            == actual_hashes["poster_assets"]
        ),
        "document_id": (
            flow_manifest["document_id"] == original["document_id"]
        ),
    }
    asset_hashes = {
        item["source_id"]: item["sha256"] for item in assets["assets"]
    }
    baseline_figure_hashes = {
        item["source_id"]: item["asset_sha256"]
        for item in baseline_manifest["visuals"]
    }
    flow_figure_hashes = {
        item["source_id"]: item["asset_sha256"]
        for item in flow_manifest["visuals"]
    }

    metrics = {
        "artifact_type": (
            "paper2poster.experimental.svg_flow.comparison_metrics"
        ),
        "schema_version": COMPARISON_VERSION,
        "document_id": original["document_id"],
        "generated_at": _utc_now(),
        "inputs": {
            "artifact_hashes": actual_hashes,
            "baseline_matches_source_inputs": baseline_input_matches,
            "flow_matches_source_inputs": flow_input_matches,
            "verification_scope": {
                "baseline_direct_hashes": [
                    "poster_spec",
                    "poster_content",
                    "poster_assets",
                ],
                "baseline_narrative_hash_recorded": False,
                "narrative_chain_check": (
                    "document_id plus poster_spec hash; the formal baseline "
                    "does not record poster_narrative hash directly"
                ),
            },
            "same_inputs": (
                all(baseline_input_matches.values())
                and all(flow_input_matches.values())
            ),
        },
        "content": {
            "original_section_count": len(original["sections"]),
            "baseline_section_count": len(baseline_sections),
            "flow_section_count": len(assignment["assignments"]),
            "original_word_count": sum(
                word_count(block["text"])
                for block in original_blocks.values()
            ),
            "baseline_word_count": sum(
                word_count(block["text"])
                for block in original_blocks.values()
            ),
            "flow_word_count": sum(
                word_count(block["text"])
                for block in fitted_blocks.values()
            ),
            "compressed_block_count": len(compression),
            "compressions": compression,
        },
        "figures": {
            "registry_hashes": asset_hashes,
            "baseline_hashes": baseline_figure_hashes,
            "flow_hashes": flow_figure_hashes,
            "same_source_ids": (
                set(baseline_figure_hashes)
                == set(flow_figure_hashes)
                == set(asset_hashes)
            ),
            "same_asset_hashes": (
                baseline_figure_hashes
                == flow_figure_hashes
                == asset_hashes
            ),
        },
        "baseline": {
            "validation_valid": bool(baseline_report["valid"]),
            "validation_status": baseline_report["status"],
            "section_count": len(baseline_sections),
            "visual_count": len(baseline_manifest["visuals"]),
            "visual_area": round(baseline_visual_area, 4),
            "visual_areas": baseline_visual_areas,
            "hero_focal_ratio": round(
                baseline_hero_area / baseline_hero_section_area, 6
            )
            if baseline_hero_section_area
            else 0.0,
            "effective_image_coverage_mean": round(
                sum(baseline_coverage) / max(1, len(baseline_coverage)),
                6,
            ),
            "geometric_whitespace_ratio": round(
                max(
                    0.0,
                    1.0
                    - (
                        baseline_text_area + baseline_visual_area
                    )
                    / baseline_section_area,
                ),
                6,
            ),
            "preview_near_white_pixel_ratio": _preview_white_ratio(
                paths["baseline_preview"]
            ),
            "section_occupancy": {
                section_id: item["estimated_occupancy_ratio"]
                for section_id, item in baseline_sections.items()
            },
            "minimum_font_size_pt": min(baseline_font_sizes),
            "overflow_count": sum(
                1
                for item in baseline_manifest["texts"]
                if item["overflow_status"]
            ),
            "artifact_hashes": {
                "svg": baseline_manifest["source"]["svg"]["sha256"],
                "manifest": file_sha256(paths["baseline_manifest"]),
                "report": file_sha256(paths["baseline_report"]),
                "preview": file_sha256(paths["baseline_preview"]),
            },
        },
        "flow": {
            "validation_valid": bool(flow_report["valid"]),
            "validation_status": flow_report["status"],
            "section_count": flow_metrics["assigned_section_count"],
            "visual_count": flow_metrics["rendered_visual_count"],
            "visual_area": flow_metrics["visual_area"],
            "visual_areas": flow_metrics["visual_areas"],
            "hero_focal_ratio": flow_metrics["hero_focal_ratio"],
            "effective_image_coverage_mean": flow_metrics[
                "effective_image_coverage_mean"
            ],
            "geometric_whitespace_ratio": flow_metrics[
                "geometric_whitespace_ratio"
            ],
            "preview_near_white_pixel_ratio": _preview_white_ratio(
                paths["flow_preview"]
            ),
            "section_occupancy": flow_metrics["section_occupancy"],
            "minimum_font_size_pt": flow_metrics[
                "minimum_font_size_pt"
            ],
            "overflow_count": flow_metrics["overflow_count"],
            "artifact_hashes": {
                "svg": flow_manifest["source"]["svg"]["sha256"],
                "manifest": file_sha256(paths["flow_manifest"]),
                "report": file_sha256(paths["flow_report"]),
                "preview": file_sha256(paths["flow_preview"]),
            },
        },
    }
    return metrics


def _metric_table(metrics: Mapping[str, Any]) -> str:
    baseline = metrics["baseline"]
    flow = metrics["flow"]
    rows = (
        ("Section 数量", baseline["section_count"], flow["section_count"]),
        ("文字词数", metrics["content"]["baseline_word_count"], metrics["content"]["flow_word_count"]),
        ("Visual 数量", baseline["visual_count"], flow["visual_count"]),
        ("Visual 实际面积 (mm²)", f"{baseline['visual_area']:.2f}", f"{flow['visual_area']:.2f}"),
        ("Hero focal ratio", f"{baseline['hero_focal_ratio']:.4f}", f"{flow['hero_focal_ratio']:.4f}"),
        ("Effective image coverage", f"{baseline['effective_image_coverage_mean']:.4f}", f"{flow['effective_image_coverage_mean']:.4f}"),
        ("几何空白比例", f"{baseline['geometric_whitespace_ratio']:.4f}", f"{flow['geometric_whitespace_ratio']:.4f}"),
        ("近白像素比例", f"{baseline['preview_near_white_pixel_ratio']:.4f}", f"{flow['preview_near_white_pixel_ratio']:.4f}"),
        ("最低字号 (pt)", f"{baseline['minimum_font_size_pt']:.1f}", f"{flow['minimum_font_size_pt']:.1f}"),
        ("Overflow 数量", baseline["overflow_count"], flow["overflow_count"]),
        ("Validation", baseline["validation_status"], flow["validation_status"]),
    )
    lines = [
        "| 指标 | Current baseline | SVG Flow |",
        "|---|---:|---:|",
    ]
    lines.extend(f"| {name} | {left} | {right} |" for name, left, right in rows)
    return "\n".join(lines)


def write_comparison_report(
    metrics: Mapping[str, Any],
    output_path: str | Path,
    *,
    dataset_name: str,
) -> Path:
    output = Path(output_path).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    compression = metrics["content"]["compressions"]
    compression_lines = (
        [
            (
                f"- `{item['content_block_id']}`: "
                f"{item['before_words']} → {item['after_words']} words；"
                f"{item['compression_summary']}"
            )
            for item in compression
        ]
        or ["- 无文字压缩。"]
    )
    baseline = metrics["baseline"]
    flow = metrics["flow"]
    improvements: list[str] = []
    regressions: list[str] = []
    if flow["hero_focal_ratio"] > baseline["hero_focal_ratio"]:
        improvements.append(
            "- Hero Figure 在所属板块中的面积占比提高；需人工确认主视觉层级是否更清晰。"
        )
    if (
        flow["effective_image_coverage_mean"]
        > baseline["effective_image_coverage_mean"]
    ):
        improvements.append(
            "- 平均图片有效覆盖率提高，超宽表格使用了更完整的可用宽度。"
        )
    if flow["visual_area"] > baseline["visual_area"]:
        improvements.append("- 已选 Visual 的实际显示总面积增加。")
    if (
        flow["geometric_whitespace_ratio"]
        > baseline["geometric_whitespace_ratio"]
    ):
        regressions.append(
            "- 按文本/图片 bbox 计算的几何空白比例上升。"
        )
    low_slots = [
        (section_id, value)
        for section_id, value in flow["section_occupancy"].items()
        if float(value) < 0.25
    ]
    if low_slots:
        regressions.append(
            "- Flow 中仍有低占用板块："
            + "、".join(
                f"`{section_id}`={value:.3f}"
                for section_id, value in low_slots
            )
            + "。"
        )
    body = [
        f"# {dataset_name} SVG Flow Pilot 对比报告",
        "",
        "本报告只陈述确定性指标与可见结构差异，不对审美优劣作程序结论。",
        "",
        "## 输入一致性",
        "",
        f"- 可直接核验的共享 {dataset_name} 输入一致：`{str(metrics['inputs']['same_inputs']).lower()}`。",
        "- 正式 baseline 直接记录 `poster_spec`、`poster_content`、"
        "`poster_assets` hash；未直接记录 `poster_narrative` hash，"
        "该上游链路只能通过相同 `document_id` 与 `poster_spec` hash 核验。",
        f"- Figure source_id 一致：`{str(metrics['figures']['same_source_ids']).lower()}`。",
        f"- Figure 文件 hash 一致：`{str(metrics['figures']['same_asset_hashes']).lower()}`。",
        "",
        "## 确定性指标",
        "",
        _metric_table(metrics),
        "",
        "### Section occupancy",
        "",
        f"- Baseline：`{json.dumps(baseline['section_occupancy'], ensure_ascii=False, sort_keys=True)}`",
        f"- SVG Flow：`{json.dumps(flow['section_occupancy'], ensure_ascii=False, sort_keys=True)}`",
        "",
        "### Visual 实际面积",
        "",
        f"- Baseline：`{json.dumps(baseline['visual_areas'], ensure_ascii=False, sort_keys=True)}`",
        f"- SVG Flow：`{json.dumps(flow['visual_areas'], ensure_ascii=False, sort_keys=True)}`",
        "",
        "## 受控内容压缩",
        "",
        *compression_lines,
        "",
        "未压缩内容保持原 `source_ids`、`claim_ids`、`evidence_ids` 与 content block lineage；Flow Full Validation 独立检查最终 SVG。",
        "",
        "## 可能改善的指标或结构",
        "",
        *(improvements or ["- 没有可由确定性指标直接支持的改善候选。"]),
        "",
        "## 可能退化的指标或结构",
        "",
        *(regressions or ["- 没有检测到确定性指标退化。"]),
        "",
        "## 必须人工视觉判断",
        "",
        "- 三栏阅读顺序、主次层级与扫读路径是否自然。",
        "- 白色正文 surface 与论文截图白底的融合是否协调。",
        "- Hero 与其他已选 Figure/Table 的相对尺度是否便于阅读。",
        "- 空白是否形成有意的节奏，还是显得内容不足。",
        "- 标题换行、Section bar、边框和配色是否符合目标展示环境。",
        "",
        "## Artifact hash",
        "",
        f"- Baseline：`{json.dumps(baseline['artifact_hashes'], sort_keys=True)}`",
        f"- SVG Flow：`{json.dumps(flow['artifact_hashes'], sort_keys=True)}`",
        "",
    ]
    output.write_text("\n".join(body), encoding="utf-8")
    return output


def build_comparison_bundle(
    *,
    baseline_preview_source: str | Path,
    baseline_output_dir: str | Path,
    flow_preview_source: str | Path,
    comparison_output_dir: str | Path,
    metric_arguments: Mapping[str, Any],
    dataset_name: str,
) -> dict[str, Any]:
    baseline_dir = Path(baseline_output_dir).expanduser().resolve()
    comparison_dir = Path(comparison_output_dir).expanduser().resolve()
    baseline_dir.mkdir(parents=True, exist_ok=True)
    comparison_dir.mkdir(parents=True, exist_ok=True)
    baseline_preview = baseline_dir / "baseline_preview.png"
    shutil.copyfile(
        Path(baseline_preview_source).expanduser().resolve(),
        baseline_preview,
    )
    flow_preview = Path(flow_preview_source).expanduser().resolve()
    side_by_side = create_side_by_side(
        baseline_preview,
        flow_preview,
        comparison_dir / "side_by_side.png",
    )
    arguments = dict(metric_arguments)
    arguments["baseline_preview_path"] = baseline_preview
    arguments["flow_preview_path"] = flow_preview
    metrics = compute_comparison(**arguments)
    metrics_path = comparison_dir / "comparison_metrics.json"
    write_json_atomic(metrics_path, metrics)
    report_path = write_comparison_report(
        metrics,
        comparison_dir / "comparison_report.md",
        dataset_name=dataset_name,
    )
    return {
        "baseline_preview": baseline_preview,
        "flow_preview": flow_preview,
        "side_by_side": side_by_side,
        "comparison_metrics": metrics_path,
        "comparison_report": report_path,
        "metrics": metrics,
    }


__all__ = [
    "build_comparison_bundle",
    "compute_comparison",
    "create_side_by_side",
    "write_comparison_report",
]
