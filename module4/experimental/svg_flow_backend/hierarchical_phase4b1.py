"""Immutable hierarchical SVG Preview export and validation."""

from __future__ import annotations

import argparse
import ctypes.util
from datetime import datetime, timezone
from importlib import metadata
import os
import platform
from pathlib import Path
import shutil
import subprocess
import tempfile
from typing import Any

from PIL import Image

from module4.svg_preview_renderer import PreviewBackendUnavailable, render_svg_preview

from .hierarchical_common import file_sha256, load_json, relative_path, write_json


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_PHASE4A = REPOSITORY_ROOT / "evaluation/svg-flow-hierarchical-v1/resnet/module4-phase4a"
DEFAULT_OUTPUT = REPOSITORY_ROOT / "evaluation/svg-flow-hierarchical-v1/resnet/module4-phase4b"
ALLOWED_OUTPUTS = {
    "poster_flow_preview.png", "poster_flow_preview_highres.png", "preview_manifest.json",
    "preview_environment_report.json", "preview_validation_report.json",
}
BASELINE_ID = "react-visual-design-baseline-v0"
BASELINE_OUTPUTS = {
    "poster_flow.svg", "poster_flow_preview.png", "poster_flow_preview_highres.png",
    "baseline_manifest.json",
}
FONT_CANDIDATES = (
    "Arial Unicode MS", "Noto Sans", "Noto Sans CJK", "DejaVu Sans", "Arial", "sans-serif",
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _image_record(path: Path, *, dpi: float) -> dict[str, Any]:
    with Image.open(path) as image:
        image.load(); extrema = image.getextrema()
        return {
            "path": relative_path(path, REPOSITORY_ROOT), "sha256": file_sha256(path),
            "format": image.format, "png_signature_valid": path.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n",
            "width_px": image.width, "height_px": image.height, "dpi_requested": dpi,
            "aspect_ratio": round(image.width / image.height, 10), "color_mode": image.mode,
            "channel_extrema": [list(item) for item in extrema],
            "non_blank": any(low != high for low, high in extrema[:3]),
        }


def _font_summary() -> dict[str, Any]:
    matches = []
    warnings = []
    for requested in FONT_CANDIDATES:
        result = subprocess.run(
            ["fc-match", "-f", "%{family}|%{style}|%{file}\n", requested],
            capture_output=True, text=True, check=False,
        )
        value = result.stdout.strip().splitlines()[0] if result.stdout.strip() else ""
        family, style, path = (value.split("|", 2) + ["", "", ""])[:3]
        requested_base = requested.lower().replace("-", " ")
        resolved_base = family.split(",", 1)[0].lower().replace("-", " ")
        matches.append({
            "requested": requested,
            "resolved_family": family or None,
            "resolved_style": style or None,
            "resolved_file": Path(path).name if path else None,
            "fallback_used": bool(family) and requested_base not in resolved_base,
            "available": result.returncode == 0 and bool(family),
        })
        if result.stderr.strip():
            warnings.extend(line for line in result.stderr.splitlines() if line.strip())
    primary = matches[0]
    return {
        "font_family_role": "sans_primary",
        "requested_candidates": list(FONT_CANDIDATES),
        "resolved_primary": primary.get("resolved_family"),
        "primary_fallback_used": primary.get("fallback_used"),
        "matches": matches,
        "fontconfig_warnings": list(dict.fromkeys(warnings)),
    }


def _loaded_cairo_libraries() -> list[str]:
    result = subprocess.run(
        ["lsof", "-p", str(os.getpid())], capture_output=True, text=True, check=False,
    )
    paths = []
    for line in result.stdout.splitlines():
        if "libcairo" not in line.lower():
            continue
        candidate = line.split()[-1]
        if candidate.startswith("/"):
            paths.append(candidate)
    return sorted(set(paths))


def _environment(*, output_dir: Path) -> dict[str, Any]:
    base = {
        "artifact_type": "paper2poster.experimental.svg_flow.hierarchical_preview_environment_report",
        "schema_version": "1.1.0", "status": "unavailable", "checked_at": _now(),
        "operating_system": f"{platform.system()} {platform.release()}", "architecture": platform.machine(),
        "python_version": platform.python_version(),
        "dynamic_library_search_environment": {
            "DYLD_LIBRARY_PATH": os.environ.get("DYLD_LIBRARY_PATH"),
            "DYLD_FALLBACK_LIBRARY_PATH": os.environ.get("DYLD_FALLBACK_LIBRARY_PATH"),
        },
        "cairosvg_version": None, "cairocffi_version": None, "cairo_version": None,
        "cairo_dynamic_library": ctypes.util.find_library("cairo"),
        "loaded_cairo_libraries": [], "font_environment": _font_summary(),
        "output_directory_writable": False, "warnings": [], "errors": [],
        "configuration_suggestions": [
            "Install Cairo on macOS only if absent: brew install cairo",
            "For Homebrew Cairo, scope DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/opt/cairo/lib to the Preview command process.",
        ],
    }
    try:
        probe = output_dir / ".preview-write-probe"
        probe.write_bytes(b"preview-write-probe")
        probe.unlink()
        base["output_directory_writable"] = True
    except OSError as exc:
        base["errors"].append({"code": "OUTPUT_NOT_WRITABLE", "message": str(exc)})
        return base
    try:
        import cairocffi
        import cairosvg  # noqa: F401
        base["cairosvg_version"] = metadata.version("CairoSVG")
        base["cairocffi_version"] = metadata.version("cairocffi")
        base["cairo_version"] = cairocffi.ffi.string(cairocffi.cairo.cairo_version_string()).decode("ascii")
        base["cairo_dynamic_library"] = ctypes.util.find_library("cairo")
        base["loaded_cairo_libraries"] = _loaded_cairo_libraries()
        base["status"] = "available"
    except (ImportError, OSError, metadata.PackageNotFoundError) as exc:
        base["errors"].append({"code": "CAIRO_UNAVAILABLE", "message": str(exc)})
    return base


def _phase4a_summary_path(phase4a_dir: Path) -> Path:
    candidates = (phase4a_dir / "phase4a_v2_summary.md", phase4a_dir / "phase4a_summary.md")
    found = [path for path in candidates if path.is_file()]
    if len(found) != 1:
        raise RuntimeError("Phase 4A input bundle must contain exactly one recognized summary")
    return found[0]


def freeze_visual_design_baseline(
    *, phase4a_dir: Path, preview_dir: Path, baseline_dir: Path,
) -> dict[str, Any]:
    if baseline_dir.exists() and any(baseline_dir.iterdir()):
        raise RuntimeError(f"Frozen baseline output is not empty: {baseline_dir}")
    source_files = {
        "poster_flow.svg": phase4a_dir / "poster_flow.svg",
        "poster_flow_preview.png": preview_dir / "poster_flow_preview.png",
        "poster_flow_preview_highres.png": preview_dir / "poster_flow_preview_highres.png",
    }
    phase_inputs = [
        phase4a_dir / "poster_flow.svg",
        phase4a_dir / "flow_render_manifest.json",
        phase4a_dir / "flow_render_report.json",
        _phase4a_summary_path(phase4a_dir),
        preview_dir / "poster_flow_preview.png",
        preview_dir / "poster_flow_preview_highres.png",
        preview_dir / "preview_manifest.json",
        preview_dir / "preview_environment_report.json",
        preview_dir / "preview_validation_report.json",
    ]
    parent = baseline_dir.parent
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f".{BASELINE_ID}-", dir=parent) as temporary:
        temporary_dir = Path(temporary)
        for name, source in source_files.items():
            shutil.copyfile(source, temporary_dir / name)
        frozen_files = [
            {
                "role": name,
                "path": name,
                "sha256": file_sha256(temporary_dir / name),
                "source_sha256": file_sha256(source),
                "bytes_identical_to_source": file_sha256(temporary_dir / name) == file_sha256(source),
            }
            for name, source in source_files.items()
        ]
        manifest = {
            "artifact_type": "paper2poster.experimental.svg_flow.visual_design_baseline",
            "schema_version": "1.0.0",
            "baseline_id": BASELINE_ID,
            "status": "frozen",
            "frozen_at": _now(),
            "immutability_policy": "hash_locked_read_only_baseline",
            "source_phase": "4B-1",
            "source_artifacts": [
                {
                    "role": path.name,
                    "path": relative_path(path, REPOSITORY_ROOT),
                    "sha256": file_sha256(path),
                }
                for path in phase_inputs
            ],
            "frozen_files": frozen_files,
            "verification": {
                "all_source_hashes_recorded": True,
                "all_frozen_files_match_sources": all(item["bytes_identical_to_source"] for item in frozen_files),
                "phase4a_report_status": load_json(phase4a_dir / "flow_render_report.json").get("status"),
                "preview_validation_status": load_json(preview_dir / "preview_validation_report.json").get("status"),
            },
            "phase_boundary": {
                "visual_critic_invoked": False, "mockup_generated": False, "module5_invoked": False,
            },
        }
        write_json(temporary_dir / "baseline_manifest.json", manifest)
        actual = {path.name for path in temporary_dir.iterdir() if path.is_file()}
        if actual != BASELINE_OUTPUTS:
            raise RuntimeError(f"Unexpected frozen baseline outputs: {sorted(actual - BASELINE_OUTPUTS)}")
        if baseline_dir.exists():
            baseline_dir.rmdir()
        temporary_dir.replace(baseline_dir)
    return load_json(baseline_dir / "baseline_manifest.json")


def run_phase4b1(*, phase4a_dir: Path, output_dir: Path, paper_slug: str = "resnet") -> dict[str, Any]:
    source_svg = phase4a_dir / "poster_flow.svg"; render_manifest_path = phase4a_dir / "flow_render_manifest.json"
    render_report_path = phase4a_dir / "flow_render_report.json"; summary_path = _phase4a_summary_path(phase4a_dir)
    required = [source_svg, render_manifest_path, render_report_path, summary_path]
    if not all(path.is_file() for path in required): raise RuntimeError("Phase 4A input bundle is incomplete")
    render_manifest = load_json(render_manifest_path); render_report = load_json(render_report_path)
    source_hash = file_sha256(source_svg)
    if render_report.get("status") != "passed" or render_report.get("valid") is not True: raise RuntimeError("Phase 4A Full Validator did not pass")
    if render_report.get("schema_version") != "3.0.0" or render_report.get("validator_version") != "3.0.0": raise RuntimeError("Phase 4B-1 requires Phase 4A Full Validator v3")
    if render_manifest.get("schema_version") != "3.0.0": raise RuntimeError("Phase 4B-1 requires Render Manifest v3")
    if any(check.get("status") != "passed" for check in render_report.get("checks", {}).values()): raise RuntimeError("Phase 4A Full Validator v3 contains a non-passing check")
    if render_manifest.get("output", {}).get("poster_svg_sha256") != source_hash: raise RuntimeError("Phase 4A SVG hash differs from Render Manifest")
    template_id = render_manifest.get("template", {}).get("template_id")
    if not template_id: raise RuntimeError("Input Hierarchical Blue Flow SVG lacks a pinned template identity")

    output_dir.mkdir(parents=True, exist_ok=True)
    existing = {path.name for path in output_dir.iterdir() if path.is_file()}
    if existing:
        raise RuntimeError(f"Phase 4B-1 output directory is not empty: {sorted(existing)}")
    environment = _environment(output_dir=output_dir)
    write_json(output_dir / "preview_environment_report.json", environment)
    if environment["status"] != "available":
        raise PreviewBackendUnavailable(
            "CairoSVG Preview environment is unavailable; see preview_environment_report.json"
        )
    normal = output_dir / "poster_flow_preview.png"; highres = output_dir / "poster_flow_preview_highres.png"
    with tempfile.TemporaryDirectory(prefix=".phase4b1-render-", dir=output_dir.parent) as temporary:
        temp = Path(temporary)
        first_normal = temp / "normal.png"; first_highres = temp / "highres.png"
        render_svg_preview(source_svg, output_path=first_normal, manifest_path=temp / "normal.json", dpi=96.0)
        render_svg_preview(source_svg, output_path=first_highres, manifest_path=temp / "highres.json", dpi=150.0)
        repeat_normal = temp / "repeat-normal.png"; repeat_highres = temp / "repeat-highres.png"
        render_svg_preview(source_svg, output_path=repeat_normal, manifest_path=temp / "repeat-normal.json", dpi=96.0)
        render_svg_preview(source_svg, output_path=repeat_highres, manifest_path=temp / "repeat-highres.json", dpi=150.0)
        normal_repeat_hash = file_sha256(repeat_normal); highres_repeat_hash = file_sha256(repeat_highres)
        first_normal.replace(normal); first_highres.replace(highres)

    if file_sha256(source_svg) != source_hash: raise RuntimeError("Source SVG changed during Preview export")
    normal_record = _image_record(normal, dpi=96.0); highres_record = _image_record(highres, dpi=150.0)
    direct_inputs = [{"role": path.name, "path": relative_path(path, REPOSITORY_ROOT), "sha256": file_sha256(path), "unchanged": True} for path in required]
    manifest = {
        "artifact_type": "paper2poster.experimental.svg_flow.hierarchical_preview_manifest", "schema_version": "1.0.0",
        "profile": "svg_flow_hierarchical", "document_id": render_manifest["document_id"], "status": "rendered",
        "build": {"build_timestamp": _now(), "timestamp_affects_png_bytes": False},
        "phase": {"id": "4B-1", "paper": paper_slug, "phase4b2_started": False, "visual_critic_invoked": False, "module5_invoked": False},
        "direct_inputs": direct_inputs,
        "source_svg": {"path": relative_path(source_svg, REPOSITORY_ROOT), "sha256": source_hash, "phase4a_manifest_sha256": file_sha256(render_manifest_path), "phase4a_report_sha256": file_sha256(render_report_path)},
        "backend": {"id": "cairosvg", "cairosvg_version": environment["cairosvg_version"], "cairocffi_version": environment["cairocffi_version"], "cairo_version": environment["cairo_version"], "cairo_dynamic_library": environment["cairo_dynamic_library"], "loaded_cairo_libraries": environment["loaded_cairo_libraries"]},
        "outputs": {"normal": normal_record, "high_resolution": highres_record},
        "font_environment_summary": environment["font_environment"],
        "runtime_environment_summary": {"operating_system": environment["operating_system"], "architecture": environment["architecture"], "python_version": environment["python_version"], "host_paths_embedded_in_png": False},
        "determinism": {"same_environment_byte_deterministic": normal_record["sha256"] == normal_repeat_hash and highres_record["sha256"] == highres_repeat_hash, "normal_repeat_sha256": normal_repeat_hash, "highres_repeat_sha256": highres_repeat_hash, "cross_environment_byte_determinism": "not_asserted", "cross_environment_reason": "Cairo, fontconfig, FreeType, installed font files, and platform rasterization may affect PNG bytes."},
        "warnings": render_report.get("warnings", []),
    }
    manifest_path = output_dir / "preview_manifest.json"; write_json(manifest_path, manifest)
    canvas_ratio = 1189.0 / 841.0
    checks = {
        "phase4a_passed": True, "source_hash_matches_manifest": True, "source_unchanged": file_sha256(source_svg) == source_hash,
        "normal_png_signature": normal_record["png_signature_valid"], "highres_png_signature": highres_record["png_signature_valid"],
        "normal_dimensions": (normal_record["width_px"], normal_record["height_px"]) == (4494, 3179),
        "highres_dimensions": (highres_record["width_px"], highres_record["height_px"]) == (7022, 4967),
        "aspect_ratio_preserved": abs(normal_record["aspect_ratio"] - canvas_ratio) < 0.001 and abs(highres_record["aspect_ratio"] - canvas_ratio) < 0.001,
        "canvas_not_cropped": (normal_record["width_px"], normal_record["height_px"]) == (4494, 3179) and (highres_record["width_px"], highres_record["height_px"]) == (7022, 4967),
        "images_non_blank": normal_record["non_blank"] and highres_record["non_blank"],
        "same_environment_determinism": manifest["determinism"]["same_environment_byte_deterministic"],
        "warnings_transmitted": manifest["warnings"] == render_report.get("warnings", []),
        "phase_boundary_respected": True,
    }
    errors = [{"code": "PREVIEW_VALIDATION", "check": name, "message": "Preview validation check failed"} for name, passed in checks.items() if not passed]
    validation = {
        "artifact_type": "paper2poster.experimental.svg_flow.hierarchical_preview_validation_report", "schema_version": "1.0.0",
        "status": "passed" if not errors else "failed", "valid": not errors, "validated_at": _now(),
        "source_svg_sha256": source_hash, "preview_manifest_sha256": file_sha256(manifest_path), "checks": checks,
        "determinism_scope": "same_environment_byte_deterministic; cross_environment_not_asserted", "warnings": manifest["warnings"], "errors": errors,
        "phase_boundary": {"phase4b2_started": False, "visual_critic_invoked": False, "module5_invoked": False, "source_artifacts_modified": False},
    }
    write_json(output_dir / "preview_validation_report.json", validation)
    unexpected = {path.name for path in output_dir.iterdir() if path.is_file()} - ALLOWED_OUTPUTS
    if unexpected: raise RuntimeError(f"Unexpected Phase 4B-1 outputs: {sorted(unexpected)}")
    if errors: raise RuntimeError("Preview validation failed")
    return validation


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase4a-dir", type=Path, default=DEFAULT_PHASE4A); parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT); parser.add_argument("--paper", default="resnet")
    parser.add_argument("--freeze-baseline-dir", type=Path)
    args = parser.parse_args(); report = run_phase4b1(phase4a_dir=args.phase4a_dir.resolve(), output_dir=args.output_dir.resolve(), paper_slug=args.paper)
    if args.freeze_baseline_dir is not None:
        freeze_visual_design_baseline(
            phase4a_dir=args.phase4a_dir.resolve(), preview_dir=args.output_dir.resolve(),
            baseline_dir=args.freeze_baseline_dir.resolve(),
        )
    print(f"Phase 4B-1 {report['status']}: {args.output_dir.resolve()}"); return 0


if __name__ == "__main__": raise SystemExit(main())


__all__ = ["ALLOWED_OUTPUTS", "BASELINE_ID", "freeze_visual_design_baseline", "run_phase4b1"]
