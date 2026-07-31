# Experimental SVG Flow Backend

This isolated prototype implements four additive phases:

1. `marked blank SVG + manifest + fixed assignment -> measurement -> vertical
   reflow -> flow_layout.json -> scaffold_instance.svg`;
2. `poster_narrative + poster_content draft + poster_assets + Slot budgets ->
   offline Agent handoff -> validated Slot Assignment -> offline Agent handoff
   -> validated fitted content -> measurement/reflow`;
3. `validated flow artifacts -> deterministic typography -> hash-verified
   SVG population -> independent full validation -> PNG preview -> baseline
   comparison`;
4. `validated Module 3 artifacts -> offline template-selection handoff ->
   one of central-hero / method-heavy / result-heavy / story-flow`.

It is not imported by the production Module 4 pipeline. It does not call an
LLM, browse, crop figures, revise content during rendering, or perform Module 5
refinement. Python prepares prompts, saves explicit Agent responses, validates
references, measures content, reflows geometry, and renders only validated
artifacts. Codex supplies the Agent reasoning between `prepare` and `save`.

## Marker protocol

The SVG is the source of initial geometry and visual styling:

- root: `data-p2p-template-id`, `data-p2p-template-version`,
  `data-p2p-protocol-version`;
- column rectangle: `data-p2p-column-id`, `data-p2p-column-box="true"`;
- flow-group rectangle: `data-p2p-flow-group-id`,
  `data-p2p-flow-group-box="true"`;
- slot group: `data-p2p-slot="true"`, `data-p2p-slot-id`,
  `data-p2p-placement`;
- exactly one rectangle inside a slot group:
  `data-p2p-slot-box="true"`.

Marked geometry uses absolute, unitless SVG values and cannot use transforms.
The manifest owns flow order, allowed content, min/target/max word ranges,
line/bullet limits, required/optional status, min/max height, span, priority,
grow/shrink weights, padding, internal gaps, figure readability limits,
template-specific typography, and exact-content/content-fit policies.

Every flow slot's marked surface rectangle must use a direct, fully opaque
`fill="#ffffff"`. The required manifest `surface_policy` fixes this as a
template-family invariant. Color belongs on borders, title bars, the Header,
and other decorations—not behind body text or paper screenshots.

`flow_layout.json`, never the source SVG, is the final computed geometry truth.
The scaffold copies styling from the SVG but writes every final slot bbox from
that layout artifact.

All templates are explicit A0 landscape SVG/manifest pairs with opaque white
body surfaces, bold centered Section titles, compact gaps, and no font-size
reduction. The catalog currently contains:

- `react_flow_v1` (`central-hero`): 3 columns, 7 flow Slots, central method
  Hero;
- `method_heavy_v1`: 3 unequal columns, 6 flow Slots, wide method Hero and a
  two-visual result Slot;
- `result_heavy_v1`: 3 unequal columns, 6 flow Slots, wide result Hero plus a
  two-visual comparison Slot;
- `story_flow_v1`: 3 unequal start/middle/end columns, 6 flow Slots, a
  two-visual opening Hero.

`react_flow_v1` requires verbatim, one-to-one Module 3 content. Assigned panels
are capped to their measured content height instead of absorbing unused column
space. Its readable type floor is 48 pt for centered Section headings, 36 pt
for body copy, and 28 pt for captions. The Header title uses one fixed 96 pt
template size; the centered author line deterministically selects the largest
configured 48–56 pt size that fits. The template explicitly assigns weight
800 to both the Header title and every Section title. Three-column gutters
are 16 canvas units,
flow gaps are capped at 8 units, and content-panel padding/internal gaps are
8/5 units. Its SVG root explicitly declares the standard A0 landscape
physical size `1189mm × 841mm`; the unchanged `0 0 1189 841` viewBox remains
the deterministic geometry coordinate system. The optional first-column
footer renders only source-declared,
hash-verified publication/institution logos; it remains invisible when the
Module 3 identity contains no logo.

## CLI

From the repository root:

```bash
python -m module4.experimental.svg_flow_backend.cli build \
  --template-svg module4/experimental/svg_flow_backend/templates/react_flow_v1/template.svg \
  --template-manifest module4/experimental/svg_flow_backend/templates/react_flow_v1/template_manifest.json \
  --assignment module4/experimental/svg_flow_backend/fixtures/react_slot_assignment.json \
  --output-dir module4/experimental/svg_flow_backend/examples/react_flow_v1 \
  --scaffold-mode debug
```

Use `--scaffold-mode clean` to retain instantiated surfaces and metadata while
omitting the visible debug overlay. `parse` can validate a template without
loading content.

## Phase 2 Agent handoffs

Prepare the experimental Module 3 template choice first:

```bash
python -m module4.experimental.svg_flow_backend.template_selection prepare \
  --poster-narrative evaluation/full-pipeline/resnet/output/poster_narrative.json \
  --poster-content evaluation/full-pipeline/resnet/output/poster_content.json \
  --poster-spec evaluation/full-pipeline/resnet/output/poster_spec.json \
  --poster-assets evaluation/full-pipeline/resnet/output/poster_assets.json \
  --workspace module4/experimental/svg_flow_backend/examples/multitemplate/resnet
```

Codex selects only a catalog template; it cannot emit geometry, SVG, or
rewritten copy. `template_selection save` validates the exact deterministic
candidate scores, catalog version/family, document identity, and complete
Section/visual references.

Prepare Slot Assignment:

```bash
python -m module4.experimental.svg_flow_backend.slot_assignment prepare \
  --template-svg module4/experimental/svg_flow_backend/templates/react_flow_v1/template.svg \
  --template-manifest module4/experimental/svg_flow_backend/templates/react_flow_v1/template_manifest.json \
  --poster-narrative evaluation/full-pipeline/react/output/poster_narrative.json \
  --poster-content-draft evaluation/full-pipeline/react/output/poster_content.json \
  --poster-assets evaluation/full-pipeline/react/output/poster_assets.json \
  --workspace module4/experimental/svg_flow_backend/examples/react_flow_v1/phase2
```

After Codex writes the explicit response path printed by `prepare`, run
`slot_assignment save` with the same inputs plus `--response`, `--output`, and
`--validation-report`.

Prepare Content Fitting with `content_fitting prepare --round 1`, then use
`content_fitting save --round 1`. A second round is accepted only with both
`--previous-fitted-content` and a prior reflow report whose outcome is
`needs_refit`.

Finally, measure and reflow:

```bash
python -m module4.experimental.svg_flow_backend.fitting_reflow \
  --template-svg module4/experimental/svg_flow_backend/templates/react_flow_v1/template.svg \
  --template-manifest module4/experimental/svg_flow_backend/templates/react_flow_v1/template_manifest.json \
  --poster-narrative evaluation/full-pipeline/react/output/poster_narrative.json \
  --poster-content-draft evaluation/full-pipeline/react/output/poster_content.json \
  --poster-assets evaluation/full-pipeline/react/output/poster_assets.json \
  --slot-assignment module4/experimental/svg_flow_backend/examples/react_flow_v1/phase2/slot_assignment.json \
  --round-1-content module4/experimental/svg_flow_backend/examples/react_flow_v1/phase2/fitted_poster_content.json \
  --output-dir module4/experimental/svg_flow_backend/examples/react_flow_v1/phase2/reflow
```

The orchestration stops after at most two rounds. A second infeasible layout
produces `feasibility_failure`; it does not shrink fonts, delete content,
crop a core Figure, or continue looping.

## Multi-paper full pilot

The generic pilot reads the already validated
Phase 2 Assignment/Fitted Content, regenerates the Flow Layout, lays out exact
text, embeds only hash-verified selected assets, runs 21 independent final
checks (including assigned-panel content fit), renders a preview, and builds a
baseline comparison. It never writes to the current baseline directory.

```bash
DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/opt/cairo/lib \
python -m module4.experimental.svg_flow_backend.flow_pilot \
  --dataset-name ResNet \
  --poster-narrative evaluation/full-pipeline/resnet/output/poster_narrative.json \
  --poster-content evaluation/full-pipeline/resnet/output/poster_content.json \
  --poster-spec evaluation/full-pipeline/resnet/output/poster_spec.json \
  --poster-assets evaluation/full-pipeline/resnet/output/poster_assets.json \
  --template-svg module4/experimental/svg_flow_backend/templates/method_heavy_v1/template.svg \
  --template-manifest module4/experimental/svg_flow_backend/templates/method_heavy_v1/template_manifest.json \
  --template-selection module4/experimental/svg_flow_backend/examples/multitemplate/resnet/template_selection.json \
  --slot-assignment module4/experimental/svg_flow_backend/examples/multitemplate/resnet/slot_assignment.json \
  --fitted-content module4/experimental/svg_flow_backend/examples/multitemplate/resnet/fitted_poster_content.json \
  --baseline-dir evaluation/full-pipeline/resnet/output \
  --output-root evaluation/svg-flow-multitemplate/resnet \
  --dpi 150
```

The `DYLD_FALLBACK_LIBRARY_PATH` prefix is needed on the current macOS
development machine because Cairo is installed through Homebrew. It is not a
network dependency.

Primary outputs:

- `flow-backend/flow_layout.json`: final Slot geometry truth;
- `flow-backend/flow_text_layout.json`: immutable text/visual placement;
- `flow-backend/scaffold_instance.svg`: debug geometry scaffold;
- `flow-backend/poster_flow.svg`: populated, embedded experimental poster;
- `flow-backend/flow_render_manifest.json`: hash-locked render ledger;
- `flow-backend/flow_render_report.json`: 21-check independent full report;
- `flow-backend/poster_flow_preview.png`: raster preview;
- `comparison/side_by_side.png` and `comparison/comparison_report.md`.

The comparison reports deterministic measurements and visible structural
differences only. It does not decide aesthetic quality or promote this backend
to the default.
