# Visual Design Exploration V0

This experimental Module 5 profile prepares and validates visual-design
exploration material without changing a poster. The primary path sends the
accepted full high-resolution poster preview plus locked narrative, hierarchy,
and capability context to a true generative visual-design provider. It produces
three complete design references and stops for human selection. Module 1–4
artifacts and the final SVG remain immutable.

The older scaffold, neutral-base, mask, and exact-overlay tools remain available
for optional content-lock previews and validation. They are no longer mandatory
creative inputs and are never substituted for a generative result.

## Primary full-poster generative workflow

Prepare the validated ReAct request:

```bash
python -m module5.experimental.visual_design_exploration_v0.full_poster_visual_design \
  prepare --provider codex-image-tool
```

The request names the accepted high-resolution preview as its primary visual
input and includes paper type, narrative summary, current visual hierarchy,
hero/evidence roles, and the closed `design_capabilities.json`. A genuine image
provider generates exactly these three directions:

- `refined_academic`
- `editorial_scientific`
- `modern_conference`

The built-in Codex image tool is invoked by the host once per request variant.
Its outputs are then validated and imported with:

```bash
python -m module5.experimental.visual_design_exploration_v0.full_poster_visual_design \
  import-codex-results \
  --refined-academic <generated-png> \
  --editorial-scientific <generated-png> \
  --modern-conference <generated-png>
```

A separately configured provider command may run the complete path with:

```bash
python -m module5.experimental.visual_design_exploration_v0.full_poster_visual_design \
  generate --provider configured-command
```

If no true provider is available, the terminal status is
`provider_unavailable`; no deterministic baseline is used as a fallback and no
mockup is published. Generated text, names, values, and scientific figures are
non-authoritative visual texture. Do not OCR or copy them. After generation the
workflow stops at `human_selection.md`; Mockup Interpreter, Revision Plan,
Refinement Loop, and final SVG changes require a later explicit phase.

## Legacy deterministic bundle preparation

Prepare the accepted ReAct bundle:

```bash
python -m module5.experimental.visual_design_exploration_v0.prepare_visual_design_bundle
```

The command is deliberately restricted to
`evaluation/svg-flow-visual-design-v0/react/`. It verifies the frozen ReAct
baseline and the complete accepted Phase 1–4B input chain before writing.

`poster_style_scaffold.png` is a design reference input, not a poster. Visible
text is replaced by neutral bars, and scientific figures/tables are replaced
by source-ID placeholders. Mockup outputs remain ineligible as final artifacts.

The subsequent deterministic commands are:

```bash
python -m module5.experimental.visual_design_exploration_v0.validate_visual_critique --help
python -m module5.experimental.visual_design_exploration_v0.build_mockup_request --help
python -m module5.experimental.visual_design_exploration_v0.validate_mockup_selection --help
python -m module5.experimental.visual_design_exploration_v0.build_visual_revision_plan --help
```

A revision plan contains only finite contract actions. It cannot contain SVG,
XML, CSS, selectors, coordinates, or element patches, and it is never executed
by V0.

## Optional content-locked mockup layers

The scaffold is never a completed mockup. Prepare the mask-aware handoff with:

```bash
python -m module5.experimental.visual_design_exploration_v0.prepare_content_locked_mockup
```

This creates a style-only render, a transparent exact-content overlay copied
losslessly from the validated high-resolution preview, complementary protected
and editable masks, the content-locked reference, and three background-only
prompt files. Until three `styled_background_<variant>.png` files are supplied,
the manifest remains `mockup_generation_status: prompt_package_only`.

After a hard-mask-capable image-edit environment returns all three backgrounds:

```bash
python -m module5.experimental.visual_design_exploration_v0.compose_content_locked_mockups
```

Composition clips generated pixels through the editable mask, restores the
style base inside protected regions, then applies the unchanged exact-content
overlay. It produces design references only; neither generated backgrounds nor
mockups enter the scientific-content hash chain.

## Deterministic style baselines

Run the accepted ReAct chain end to end without manually uploading files:

```bash
python -m module5.experimental.visual_design_exploration_v0.visual_style_pipeline \
  --paper react \
  --variant conservative \
  --provider configured
```

`configured` resolves through `image_style_provider_config.json`. The
`local-conservative` and `local-conservative-v2` providers are explicitly
classified as `provider_type: deterministic_baseline`. They are useful for
contract, mask, and regression testing, but they are not generative visual
design providers and cannot satisfy the primary workflow. `command` is the
legacy supplier-neutral adapter for a trusted image-style command configured through
`PAPER2POSTER_IMAGE_STYLE_COMMAND`; credentials stay in the environment and
are never serialized or logged.

The only terminal statuses are `generated`, `provider_unavailable`,
`generation_failed`, and `validation_failed`. A non-generated status is a
non-success exit and never publishes a styled background or content-locked
mockup. V0 supports only `conservative`; it never starts Mockup Interpreter,
Revision Plan, Refinement Loop, or changes the final SVG.

### Conservative effectiveness V2

Use V2 when the provider result is visually indistinguishable from the source:

```bash
python -m module5.experimental.visual_design_exploration_v0.visual_style_pipeline_v2 \
  --paper react --variant conservative --provider local-conservative-v2
```

V2 derives a neutral geometry-only base, protects formal content pixels plus a
small safety margin, and rejects near-copy styling before composition.
Thresholds are centralized in `visual_style_effectiveness_policy.json`.
Only `generated` publishes a content-locked mockup; the other V2 terminal
states are `insufficient_visual_change`, `mask_overconstrained`, and
`validation_failed`.
