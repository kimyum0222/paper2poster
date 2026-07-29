"""Prepare and save the deterministic Module 5 Visual Critic workflow."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from string import Template
from typing import Any

from module3.common import (
    json_text,
    load_json_object,
    write_json_atomic,
    write_text_atomic,
)
from module5.common import (
    DEFAULT_PROMPT,
    Bundle,
    BundlePaths,
    Module5Error,
    build_visual_critique,
    bundle_lock,
    critic_context,
    critic_response_schema,
    load_bundle,
    validation_report,
)


def _workspace_paths(workspace: Path) -> dict[str, Path]:
    return {
        "context": workspace / "contexts" / "visual_critic_context.json",
        "lock": workspace / "contexts" / "input_bundle_lock.json",
        "prompt": workspace / "prompts" / "visual_critic.md",
        "response": workspace / "responses" / "visual_critique_response.json",
        "output": workspace / "output" / "visual_critique.json",
        "report": workspace
        / "output"
        / "visual_critique_validation_report.json",
    }


def _assert_safe_destinations(
    bundle_paths: BundlePaths,
    destinations: dict[str, Path],
) -> None:
    source_paths = {
        getattr(bundle_paths, name).resolve()
        for name in (
            "preview",
            "poster_spec",
            "poster_content",
            "layout",
            "text_layout",
            "render_manifest",
            "render_report",
        )
    }
    resolved: dict[str, Path] = {
        name: path.expanduser().resolve() for name, path in destinations.items()
    }
    for name, path in resolved.items():
        if path in source_paths:
            raise Module5Error(
                f"Refusing to overwrite source artifact with {name}: {path}"
            )
    if len(set(resolved.values())) != len(resolved):
        raise Module5Error("Module 5 output destinations must be distinct")


def prepare_visual_critic(
    bundle_paths: BundlePaths,
    workspace: str | Path,
) -> dict[str, Path]:
    """Validate and hash-lock inputs, then render local Agent instructions."""
    resolved_workspace = Path(workspace).expanduser().resolve()
    paths = _workspace_paths(resolved_workspace)
    _assert_safe_destinations(
        bundle_paths,
        {name: paths[name] for name in ("context", "lock", "prompt")},
    )
    bundle = load_bundle(bundle_paths)
    context = critic_context(bundle)
    context["inspection"] = {
        "preview_path": str(bundle.paths.preview),
        "instruction": "Inspect this local PNG with the Codex image-view capability.",
    }
    write_json_atomic(paths["context"], context)
    write_json_atomic(paths["lock"], bundle_lock(bundle))
    prompt = Template(DEFAULT_PROMPT.read_text(encoding="utf-8")).substitute(
        OUTPUT_SCHEMA_JSON=json_text(critic_response_schema()),
        CRITIC_CONTEXT_JSON=json_text(context),
    )
    write_text_atomic(paths["prompt"], prompt)
    return paths


def _require_prepared_lock(bundle: Bundle, lock_path: Path) -> None:
    if not lock_path.is_file():
        raise Module5Error(
            f"Missing prepared input lock: {lock_path}; run prepare first"
        )
    lock = load_json_object(lock_path)
    expected = bundle_lock(bundle)
    if lock != expected:
        raise Module5Error(
            "Input artifact bundle changed after prepare; refusing to save",
            issues=(
                {
                    "code": "INPUT_BUNDLE_HASH_MISMATCH",
                    "severity": "error",
                    "check": "input_bundle",
                    "path": "$.source",
                    "message": (
                        "Current paths, hashes, PNG metadata, document_id, or "
                        "template identity differ from input_bundle_lock.json"
                    ),
                },
            ),
        )


def save_visual_critic(
    bundle_paths: BundlePaths,
    workspace: str | Path,
    response_path: str | Path,
    *,
    output_path: str | Path | None = None,
    validation_report_path: str | Path | None = None,
    skill_version: str = "1.0.0",
    generated_at: str | None = None,
) -> tuple[Path, Path]:
    """Validate the Agent response and save final critique plus report."""
    resolved_workspace = Path(workspace).expanduser().resolve()
    paths = _workspace_paths(resolved_workspace)
    bundle = load_bundle(bundle_paths)
    _require_prepared_lock(bundle, paths["lock"])
    if not paths["context"].is_file() or not paths["prompt"].is_file():
        raise Module5Error("Prepared context/prompt are missing; run prepare first")

    output = (
        Path(output_path).expanduser().resolve()
        if output_path is not None
        else paths["output"]
    )
    report_path = (
        Path(validation_report_path).expanduser().resolve()
        if validation_report_path is not None
        else paths["report"]
    )
    _assert_safe_destinations(
        bundle_paths,
        {
            "saved response": paths["response"],
            "visual critique": output,
            "validation report": report_path,
        },
    )
    response = load_json_object(response_path)
    write_json_atomic(paths["response"], response)
    critique = build_visual_critique(
        response,
        bundle,
        response_path=paths["response"],
        prompt_path=DEFAULT_PROMPT,
        context_path=paths["context"],
        skill_version=skill_version,
        generated_at=generated_at,
    )
    write_json_atomic(output, critique)
    report = validation_report(
        critique,
        bundle,
        critique_path=output,
        validated_at=generated_at,
    )
    if not report["valid"]:
        raise Module5Error(
            "Internal validation rejected the built visual critique",
            issues=report["issues"],
        )
    write_json_atomic(report_path, report)
    return output, report_path


def _add_bundle_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--preview", required=True, type=Path)
    parser.add_argument("--poster-spec", required=True, type=Path)
    parser.add_argument("--poster-content", required=True, type=Path)
    parser.add_argument("--layout", required=True, type=Path)
    parser.add_argument("--text-layout", required=True, type=Path)
    parser.add_argument("--render-manifest", required=True, type=Path)
    parser.add_argument("--render-report", required=True, type=Path)


def _bundle_from_args(args: argparse.Namespace) -> BundlePaths:
    return BundlePaths.create(
        preview=args.preview,
        poster_spec=args.poster_spec,
        poster_content=args.poster_content,
        layout=args.layout,
        text_layout=args.text_layout,
        render_manifest=args.render_manifest,
        render_report=args.render_report,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Prepare or save a local Agent-authored Module 5 visual critique; "
            "this command never calls a model or network service."
        )
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    prepare_parser = subparsers.add_parser(
        "prepare", help="validate/hash-lock inputs and render the Agent prompt"
    )
    _add_bundle_arguments(prepare_parser)
    prepare_parser.add_argument("--workspace", required=True, type=Path)

    save_parser = subparsers.add_parser(
        "save", help="validate an Agent response and save final artifacts"
    )
    _add_bundle_arguments(save_parser)
    save_parser.add_argument("--workspace", required=True, type=Path)
    save_parser.add_argument("--response", required=True, type=Path)
    save_parser.add_argument("--output", type=Path)
    save_parser.add_argument("--validation-report", type=Path)
    save_parser.add_argument("--skill-version", default="1.0.0")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        bundle_paths = _bundle_from_args(args)
        if args.command == "prepare":
            paths = prepare_visual_critic(bundle_paths, args.workspace)
            print(paths["prompt"])
            return 0
        output, report = save_visual_critic(
            bundle_paths,
            args.workspace,
            args.response,
            output_path=args.output,
            validation_report_path=args.validation_report,
            skill_version=args.skill_version,
        )
        print(output)
        print(report)
        return 0
    except Module5Error as exc:
        print(f"Module 5 error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
