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

## Blue-v2 hierarchical design contract

`templates/blue_v2_hierarchical_design_contract.json` is the authoritative
skill-level contract shared by `central_hero_v2`, `method_heavy_v2`, and
`result_heavy_v2`. Each template manifest pins the contract path, SHA-256,
and version. The parser verifies that reference before resolving tokens; the
family contract overrides older inline hierarchical tokens without modifying
any source `template.svg`.

Contract 2.0.0 preserves the blue Macro Section bar and source-owned canvas,
Header, white panels, columns, borders, and rounded corners. It strengthens
the internal hierarchy instead: Subsection titles are 34 pt, weight 700,
blue, and left aligned; body-like roles use the near-black `body_ink` color
with fixed role-specific line and item spacing. Caption and annotation roles
use a distinct `secondary_ink` color. The renderer consumes the resolved fill
from `flow_text_layout.json`; it does not infer one global text color.

Primitive inset contract 2.0.0 defines directional, fixed content insets for
comparisons, examples, evidence, captions, annotations, compact tables,
table-adjacent text, takeaways, and limitations. Comparison item boxes and
table cells have equal left/right safe distances measured from the inside
painted border edge. Comparison cells are equal-width/equal-height and share
label/body row starts. Compact tables create deterministic `TableCell`
geometry from already-validated structured cells. Compact layout may reduce
only the gap between Subsections; it may not shrink Subsection Header padding,
the header-to-first-Primitive gap, Primitive gaps, component insets, or fonts.

The `sans_primary` font role declares an ordered candidate list rather than a
single host font. Resolved Design Tokens, Typography Measurement, and Flow Text
Layout record requested and resolved families, candidate order, fallback state,
resolution method, and the CSS family list. Design Contract 2.0 also requires
`color_role` and resolved fill on every visible text block; the Renderer fails
instead of falling back to blue body text.

This is intentionally a breaking manifest/hash-chain upgrade. Existing
frozen Phase 2-4 artifacts remain valid historical baselines, but the current
hash-locked loaders reject mixing them with the new manifests. The validators
retain an explicit legacy path so frozen historical outputs remain auditable.
Any new render must rerun content fitting and Phase 2 feasibility before
compiling a runtime template.
Dense or near-capacity posters may become infeasible because larger text and
fixed safe insets require more height; the permitted response is fitting or
vertical reflow, not a paper-specific patch, font reduction below tokens, or
source-template editing.

## Hierarchical ResNet Phase 2

The isolated hierarchical path consumes the validated Module 3
`Macro Section -> Subsection -> Structured Poster Primitive` artifacts and
stops after deterministic typography placement and feasibility validation:

```bash
python -m module4.experimental.svg_flow_backend.hierarchical_phase2
```

Its default output is
`evaluation/svg-flow-hierarchical-v1/resnet/module4-phase2/`. The command
keeps `method_heavy_v2` pinned, performs a lossless Slot projection, resolves
the blue-v2 measurement tokens, writes `flow_layout.json` 2.0.0 as the sole
final geometry truth, and writes `flow_text_layout.json` 2.0.0 without
changing measured lines or font sizes. A failed assignment, measurement,
layout, or placement gate exits nonzero after writing structured reports.

The hierarchical Typography contract resolves alignment per text role rather
than applying one global rule. Poster Title, Authors, Macro Section titles,
Figure captions, equations, key-number values, and comparison labels use
center/middle anchors; Subsection titles and body-like roles remain
left/start. Every Text Layout block records its container bbox, resolved
alignment, anchor, padding policy, Design Token, and alignment source. The
Renderer consumes those fields verbatim and never recalculates alignment.

This command never invokes template scoring, Content Agents, Runtime Template
compilation, SVG rendering, Preview rendering, Module 5, network access, or an
external model API. It does not write a runtime template, scaffold, SVG, render
manifest/report, or PNG.

## Hierarchical ResNet Phase 3

Phase 3 compiles the pinned `method_heavy_v2` source template and immutable,
passed Phase 2 artifacts into a rebuildable runtime skeleton:

```bash
python -m module4.experimental.svg_flow_backend.hierarchical_phase3
```

The default shadow output is
`evaluation/svg-flow-hierarchical-v1/resnet/module4-phase3/` and contains only:

- `runtime_template.svg`;
- `runtime_template_record.json` 2.0.0;
- `runtime_template_validation_report.json`;
- `runtime_template_comparison_report.json`.

The compiler copies source-owned blue-v2 canvas, Header, column topology,
palette, borders, and rounding; updates marked Slot surfaces from
`flow_layout.json` v2; and adds metadata-rich Macro, Subsection, Primitive,
Visual, Caption, Annotation, Comparison, and Header placeholders. Every
generated bbox is copied verbatim from `flow_layout.json`. Text placeholders
reference the final font, size, wrapping, and line count from
`flow_text_layout.json` without emitting body text. Assets are not embedded.

The independent validator re-hashes all direct inputs, checks source/style
invariants, geometry and hierarchy coverage, typography references, palette,
XML safety, output/record correspondence, and the absence of legacy evaluation
patches. The old Content-rich runtime is read only after compilation for an
informational shadow comparison; it is never a compiler input. The known
0.432-unit right-column remainder is preserved as a non-failing structured
warning.

This phase does not import or invoke the scaffold, SVG population renderer,
render validator, Cairo, Preview export, an external model, network access, or
Module 5. It cannot produce `scaffold_instance.svg`, `poster_flow.svg`, a
render manifest/report, or PNG.

## Hierarchical ResNet Phase 4A

Phase 4A is the first deterministic population step for the hierarchical
ResNet path:

```bash
python -m module4.experimental.svg_flow_backend.hierarchical_phase4a
```

It copies the exact validated Phase 3 runtime skeleton, consumes every runtime
placeholder once, renders only the approved `flow_text_layout.json` v2 lines
at their recorded anchors and baselines, and embeds the four selected
PNG assets only after registry hash, media signature, dimensions, aspect ratio,
and semantic assignment checks. `flow_layout.json` v2 remains the exclusive
final geometry truth. The renderer adds bullet markers but no new cards,
surfaces, borders, Macro headers, or Subsection decorations.

The default output directory is
`evaluation/svg-flow-hierarchical-v1/resnet/module4-phase4a/` and contains
exactly:

- `poster_flow.svg`;
- `flow_render_manifest.json` v2;
- `flow_render_report.json` v2;
- `phase4a_summary.md`.

Full Validator v2 independently re-hashes the complete input chain, revalidates
the Phase 3 runtime, compares a renderer-stripped skeleton fingerprint, checks
hierarchy and placeholder cardinality, reconstructs atomic Primitive copy and
grounding, checks exact line geometry and typography, verifies embedded asset
bytes, enforces the blue-v2 palette and no-new-card rule, and records painted
bounds. The source-owned v2 column strokes extend 0.75 unit over the bottom
canvas edge; because changing them would redesign the frozen source template,
this is recorded as a structured source-owned warning while all renderer-owned
painted bounds remain strict failures.

This phase does not generate a scaffold or PNG, does not run Phase 4B, Visual
Critic, revision, refinement, Module 5, an external model, or network access.
It never modifies the source template, Phase 3 runtime artifact, or Phase 1/2/3
inputs in place.

## Hierarchical ReAct Phase 7A

Phase 7A exercises the same manifest-driven Module 3-to-4 pipeline against the
locked `central_hero_v2` selection. Paper-specific authored content lives only
in `module3/flow_rich/examples/react_hierarchical.py`; assignment, typography,
vertical reflow, runtime compilation, SVG population, full validation, preview,
and comparison remain shared engines with no ReAct branch.

The validated outputs are rooted at
`evaluation/svg-flow-hierarchical-v1/react/`. The chain contains four Macro
Sections, fourteen Subsections, twenty Structured Primitives, and the original
selected ReAct visual set (`fig-0001`, `tbl-0001`, `tbl-0002`). The trajectory
figure belongs to Method, the benchmark table to Experiments & Results, and the
failure-mode table to Discussion. All assets are hash-verified before embedding.

`central_hero_v2/template_manifest.json` supplies the hierarchical capability,
geometry, token, and alignment contract. Its source `template.svg` remains
byte-identical to the Phase 0 baseline. `flow_layout.json` v2 remains the only
final geometry truth; neither the runtime compiler nor renderer changes content,
alignment, font size, visual assignment, or geometry.

Preview rasterization on the current macOS development host requires Cairo from
Homebrew to be visible only to the preview process:

```bash
DYLD_LIBRARY_PATH=/opt/homebrew/opt/cairo/lib \
python -m module4.experimental.svg_flow_backend.hierarchical_phase4b1 \
  --paper react \
  --phase4a-dir evaluation/svg-flow-hierarchical-v1/react/module4-phase4a \
  --output-dir evaluation/svg-flow-hierarchical-v1/react/module4-phase4b
```

Phase 4B-2 copies the frozen and hierarchical previews, uses identical relative
Canvas crop regions on both sides, verifies every frozen baseline hash, and
records deterministic differences without naming an aesthetic winner. It does
not invoke Visual Critic, revision, refinement, LLaMA, or Module 5.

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

## Slot Capacity Policy v2 Phase 2 gate

The blue family capacity semantics live separately from the typography/inset
contract in `templates/blue_v2_slot_capacity_policy.json`. The first integration
is `central_hero_v2`: its Manifest Schema v3 declares dynamic height semantics,
Hero immutability, and finite role-compatible support routes. Every Support
Route must declare `destination_placement_role`; the allocator copies that role
verbatim into the Resolved Fragment Assignment and records the independent
target Slot `capacity_role`. Missing or unknown destination roles fail without
a `supporting` fallback. The Route Contract hash participates in the allocation
hash, so pre-contract plans and assignments cannot pass the new gate.
The allocator measures
every eligible Subsection at each destination width before evaluating a route,
moves only complete Subsections, preserves a policy-owned Flow Group safety
reserve, and selects the stable lexicographic minimum.

The ReAct compact Phase 2-only command is:

```bash
python -m module4.experimental.svg_flow_backend.hierarchical_phase2_capacity_v2
```

It writes to the independent
`evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase2/` directory.
The terminal artifacts are `flow_layout.json` v4 and
`flow_text_layout.json` v4. The command deliberately does not invoke the
Runtime Template Compiler, Renderer, Preview, Visual Critic, or Module 5.

## Fragment-aware Runtime Template Phase 3 v2

The Fragment-aware Runtime Compiler consumes the passed Slot Capacity v2
Phase 2 chain without re-running assignment, capacity allocation, geometry, or
text measurement. Resolved Fragment Assignment v3 is the ownership truth:
`placement_role`, destination Slot, independent Slot `capacity_role`, Route,
and Subsection/Primitive/Visual membership are copied verbatim. A logical Macro
has one Home Fragment and zero or more Support Fragments. Only the Home
Fragment owns the Macro Header; a Support Fragment retains its parent Macro
lineage but never repeats that Header.

Run the integration gate with:

```bash
python -m module4.experimental.svg_flow_backend.hierarchical_phase3_capacity_v2
```

The independent output directory is
`evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase3/` and is
restricted to `runtime_template.svg`, its v3 record, the independent v3
validation report, and a read-only shadow comparison report. The Runtime SVG
contains metadata-only placeholders: it has no `<text>`, `<image>`, authored
payload, or data URI. Flow Layout v4 and Flow Text Layout v4 remain the sole
geometry and typography truths. This command does not invoke the Renderer,
generate a populated Poster SVG or Preview, or enter Visual Critic or Module 5.

## Fragment-aware population and Full Validation Phase 4A v2

The Fragment-aware population renderer consumes the validated Phase 3 v2
Runtime Template directly. It never re-runs assignment or capacity allocation:
Resolved Fragment Assignment v3 supplies Home/Support/Closing placement-role
metadata, Flow Layout v4 supplies every final bbox, and Flow Text Layout v4
supplies every visible line box, baseline, font, color, and alignment value.
Support Fragments retain Macro lineage without creating duplicate visible Macro
Headers or exposing internal placement-role labels.

Run the ReAct-only Phase 4A v2 gate with:

```bash
python -m module4.experimental.svg_flow_backend.hierarchical_phase4a_capacity_v2
```

The independent output directory is
`evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase4a/` and is
restricted to the populated `poster_flow.svg`, Render Manifest v3, independent
Full Validation Report v3, and a deterministic Markdown summary. The renderer
adds only text, bullet markers, and hash-verified embedded registry assets; it
does not add cards, borders, strokes, padding, or geometry. The validator
independently checks the full hash chain, single-use Runtime placeholder
consumption, fragment ownership, visible Macro Header uniqueness, exact text,
typography and color roles, Blue Contract 2.0 insets, asset payloads, capacity
warnings, and Runtime skeleton preservation.

Phase 4A v2 deliberately does not generate PNG previews, compare aesthetics,
invoke Visual Critic, create a revision plan, enter refinement, or run Module 5.

## Fragment-aware immutable Preview Phase 4B-1

After Fragment-aware Full Validator v3 passes, the immutable SVG can be
rasterized through the existing CairoSVG Preview backend without re-running
layout, typography, capacity allocation, Runtime compilation, or population:

```bash
DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/opt/cairo/lib \
XDG_CACHE_HOME=/private/tmp/paper2poster-font-cache \
python -m module4.experimental.svg_flow_backend.hierarchical_phase4b1 \
  --phase4a-dir evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase4a \
  --output-dir evaluation/svg-flow-hierarchical-v1/react/slot-capacity-v2-phase4b \
  --paper react \
  --freeze-baseline-dir evaluation/baselines/react-visual-design-baseline-v0
```

The integration gate requires Render Manifest v3 and Full Validator v3,
verifies the source SVG hash before and after export, produces complete-canvas
96-DPI and 150-DPI previews, repeats both renders in the same environment, and
records the actually loaded Cairo library plus font-family resolution. The
optional baseline directory contains byte-identical frozen copies of the SVG
and both previews together with a hash-locked input manifest. Cross-environment
PNG byte identity is not asserted because the Cairo, Fontconfig, FreeType, and
installed-font environment can differ.

This phase does not use a browser or network fallback and does not invoke
Visual Critic, mockup generation, revision, refinement, or Module 5.
