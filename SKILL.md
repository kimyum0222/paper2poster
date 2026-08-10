---
name: paper2poster
description: Parse research-paper PDFs into structured poster artifacts, calculate layout.json and text_layout.json geometry, render and validate template-aware poster.svg, rasterize PNG previews, run structured Visual Critic, and generate non-authoritative full-poster visual-design mockups. Use for paper extraction, poster planning, templates, typography, deterministic SVG rendering, asset embedding, bounds/overlap, render validation, preview export, visual critique, or provider-backed design exploration. Never let Module 5 edit poster artifacts; only an eligible Module 5 generative provider adapter may invoke image generation.
---

# Paper2Poster

Module 1 parses a research paper PDF into grounded text structure and reusable
visual assets. Module 2 lets the Agent running this Skill create a grounded
semantic representation. Module 3.1 lets the Agent select a grounded poster
message, paper-specific story archetype, semantic sections, and participating
figures/tables.
Module 3.2 lets the Agent turn that frozen narrative into concise, traceable
section titles and complementary role-specific content blocks. Its
deterministic builder also copies immutable paper identity metadata into the
top-level `poster_identity` Header handoff.
Module 3.3 lets the Agent organize the frozen content into template positions,
relative section weights, section compositions, and visual size classes for
downstream rendering.
After Module 3.3, a deterministic builder copies immutable metadata for only
the final selected Figure/Table IDs into `poster_assets.json`. The Agent never
authors this registry.
Module 4.1 loads and validates developer-authored template JSON and exposes an
immutable Template object. Module 4.2 is the first stage that calculates
geometry: it deterministically combines `poster_spec.json`, immutable
`poster_content.json`, deterministic `poster_assets.json`, and the selected
Template into region, section, visual, fitted-image, and text bboxes in
`layout.json`. It uses text only for coarse occupancy estimation and asset
dimensions only for aspect-aware fitting.
Module 4.3 preserves Module 3.2 text while selecting typography, estimating
Unicode text metrics, wrapping lines, and reporting overflow in
`text_layout.json`. Module 4.4 is the formal deterministic template-aware SVG
Renderer: it consumes the selected template plus immutable layout, typography,
content, and asset contracts, renders the fixed template Header from
`poster_identity`, resolves and hash-checks every selected asset, then emits
`poster.svg`, `render_manifest.json`, `render_report.json`, and `preview.png`.
Module 4.5 remains the standalone immutable-SVG preview export
utility and records `preview_manifest.json`. These stages do not rewrite text,
reselect visuals, call an LLM, or visually evaluate output.
Module 5 V1 lets the Codex Agent inspect the validated local `preview.png` and
author a structured visual critique. Its Python workflow only prepares,
hash-locks, saves, and validates artifacts; it never performs visual reasoning
or modifies the poster.
Experimental Module 5 Visual Design Exploration V0 uses the accepted full
high-resolution poster preview as the primary input to an eligible generative
provider. It creates three non-authoritative full-poster design references and
stops for human selection. Optional scaffold, mask, and exact-overlay tools are
validation aids, not mandatory creative inputs. No mockup is a final poster or
a scientific hash-chain member.

## Pipeline and routing

Use the modules as independent contracts:

```text
Module 1: PDF parsing
paper.pdf
    ↓
paper_representation.json + figures/ + tables/
    ↓
Module 2: Paper understanding
semantic_representation.json
    ↓
Module 3.1: Poster Narrative Planning
poster_narrative.json
    ↓
Module 3.2: Poster Content Generation
poster_content.json
    ↓
Module 3.3: Poster Layout Planning
poster_spec.json
    ↓
Module 3: Deterministic Visual Asset Handoff
poster_spec.json + provenance-linked semantic_representation.json
    ↓
poster_assets.json
    ↓
Module 4.1: Template System
template.json + poster_spec.layout.type
    ↓
Template object
    ↓
Module 4.2: Layout Engine
poster_spec.json + poster_content.json + poster_assets.json + Template object
    ↓
layout.json
    ↓
Module 4.3: Typography Engine
layout.json + poster_content.json
    ↓
text_layout.json
    ↓
Layout/Typography feasibility gate (report.valid must be true)
    ↓
Module 4.4: Formal Template-aware SVG Renderer and Validation
template.json + layout.json + text_layout.json
    + poster_content.json + poster_assets.json
    ↓
poster.svg + render_manifest.json + render_report.json
    ↓
Module 4.5: SVG Preview Renderer
poster.svg
    ↓
preview.png + preview_manifest.json
```

Route by the supplied input:

- For a local PDF, run Module 1. Stop after parsing when the user only requests
  structured extraction; otherwise continue to Module 2 after Module 1
  validation succeeds.
- For `paper_representation.json`, validate it and start at Module 2. Do not
  rerun Module 1.
- For `semantic_representation.json`, validate it and start Module 3.1. Do not
  rerun Module 1 or Module 2 unless the user asks for regeneration.
- For `poster_narrative.json`, require its matching
  `semantic_representation.json`, validate both, and start Module 3.2. Do not
  regenerate the narrative unless the user asks.
- For `poster_content.json`, start Module 3.3 with that file as the only
  explicit input. Resolve its declared local `poster_narrative.json` and
  validate the artifact hash chain automatically. Do not require another
  Module 3.3 CLI input.
- For a developer-provided `template.json`, validate it with the Module 4
  Draft 2020-12 Schema and load it as an immutable Template object. To select
  by `poster_spec.layout.type`, use only
  `template.compatibility.layout_type`; never synthesize a template.
- For `poster_spec.json`, validate it, deterministically build or validate its
  matching `poster_assets.json`, resolve its exact `poster_content.json`,
  select the matching developer template, and run Module 4.2 with all four
  inputs. The asset builder may follow declared local provenance only to copy
  metadata for selected IDs; Module 4 must not reread paper semantics, rewrite
  content, or reselect visuals.
- For matching `layout.json` and `poster_content.json`, run Module 4.3. Preserve
  every source string and fixed text region; return a failed feasibility
  report and non-zero status on overflow instead of rewriting, deleting,
  moving, or shrinking content below a readability minimum.
- For matching `template.json`, `layout.json`, `text_layout.json`,
  `poster_content.json`, and `poster_assets.json`, run the formal Module 4.4
  Renderer. Require complete typography feasibility, exact artifact hashes,
  and resolvable selected assets; publish no successful render when one fails.
- For `poster.svg` plus its matching `layout.json`, run Module 4.4. Validate
  XML/SVG structure and geometry in compatibility mode. For full validation,
  also supply the template, text layout, content, assets, and render manifest
  so font floors, asset hashes, effective coverage, occupancy, and
  template-specific composition are checked.
- For `poster.svg` alone, run Module 4.5 to rasterize the existing SVG to a
  high-resolution PNG preview. Preserve the SVG byte-for-byte and perform no
  layout, text, font, component, or visual-quality decisions.
- For a poster request that starts from a PDF, complete Module 1 and Module 2
  in order before invoking Modules 3.1, 3.2, and 3.3.

Do not pass `paper.pdf` or `paper_representation.json` directly to Module 3.
Modules 3.1 and 3.2 must treat `semantic_representation.json` as their only
paper-content source. Module 3.2 additionally consumes the validated Module
3.1 narrative. Module 3.3 consumes only `poster_content.json` explicitly and
uses its provenance to load the narrative needed for allocation validation.
The deterministic asset-handoff builder runs only after the final
`poster_spec.json` exists and follows its validated local hash chain to copy
selected asset metadata; this is not Agent reasoning.
Coordinate calculation and coarse immutable-content occupancy estimation start
only in Module 4.2. Final section-content typography selection, block layout,
and line wrapping start only in Module 4.3. The formal Renderer applies fixed
design-system roles inside the already allocated template Header band for
`poster_identity` and fails rather than truncating an identity field. Drawing,
HTML/CSS, and SVG generation remain later Module 4 responsibilities.

## Module contracts

| Module | Input | Output | Responsibility |
| --- | --- | --- | --- |
| Module 1 | Local `paper.pdf` | `paper_representation.json`, visual assets, `validation_report.json` | Deterministic extraction only |
| Module 2 | Validated `paper_representation.json` and its local assets | `semantic_representation.json`, `semantic_validation_report.json`, `semantic_intermediate/` | Agent-authored paper understanding |
| Module 3.1 | Validated `semantic_representation.json` only | `poster_narrative.json`, `poster_narrative_validation_report.json`, `poster_intermediate/` | Agent-authored archetype, variable logical story, semantic sections, and visual participation |
| Module 3.2 | Matching validated `poster_narrative.json` and `semantic_representation.json` | `poster_content.json`, `poster_content_validation_report.json`, `poster_intermediate/` | Agent-authored concise section copy plus deterministic immutable `poster_identity` metadata copy |
| Module 3.3 | Validated `poster_content.json`; linked narrative resolved from provenance | `poster_spec.json`, `poster_spec_validation_report.json`, `poster_intermediate/` | Agent-authored layout type, abstract section positions/compositions, relative space/visual sizes, and rendering hints |
| Module 3 asset handoff | Validated `poster_spec.json`; linked content and semantics resolved from provenance | `poster_assets.json`, `poster_assets_validation_report.json` | Deterministic exact metadata copy for only selected Figure/Table IDs |
| Module 4.1 | Developer-provided `template.json`; optionally `poster_spec.layout.type` for selection | Immutable in-memory `Template` object | Deterministic template loading, JSON Schema validation, and Layout Engine interface |
| Module 4.2 | Matching `poster_spec.json`, `poster_content.json`, `poster_assets.json`, and developer Template | `layout.json`, `layout_validation_report.json` | Deterministic aspect-aware and composition-aware region, section, visual, fitted-image, and text geometry plus occupancy and feasibility checks |
| Module 4.3 | Matching validated `layout.json` and `poster_content.json` | `text_layout.json`, `text_layout_validation_report.json` | Design-system typography, composition-aware measure widths, Unicode wrapping, text integrity, and the mandatory pre-render Layout/Typography feasibility gate |
| Module 4.4 | Matching `template.json`, `layout.json`, `text_layout.json`, `poster_content.json`, and `poster_assets.json` | `poster.svg`, `render_manifest.json`, `render_report.json`, `preview.png` | Deterministic template-aware composition, exact asset resolution/embedding, immutable text rendering, full render validation, and preview export |
| Module 4.5 | Existing `poster.svg` | `preview.png`, `preview_manifest.json` | CairoSVG rasterization and PNG preview export only |

Never overwrite an upstream artifact. Preserve `document_id` across every
module boundary.

## Module 1: paper parsing

1. Confirm that the input is a local PDF.
2. Install `requirements.txt` only when PyMuPDF is unavailable.
3. Prefer the complete validated build:

   ```bash
   python scripts/build_paper_representation.py paper.pdf \
     --output-dir paper2poster-output
   ```

4. Require `validation_report.json` to contain `"valid": true`.
5. Inspect `metadata.pdf_type`.
   - Continue normally for `digital`.
   - Review the result for `hybrid`.
   - Treat `scanned` as requiring a future OCR-capable backend when no sections
     were extracted.
6. Inspect component manifests, `metadata.quality.warnings`, and
   `fusion.warnings`.
7. Treat low confidence as a review signal, not as missing source content.
8. Return the representation path, `figures/`, `tables/`, validation status,
   and any warnings.

### Module 1 rules

- Preserve extracted wording; do not summarize or rewrite it.
- Keep section and subsection headings in document order.
- Interpret all page fields as zero-based PDF page indexes.
- Interpret every `bbox` as `[x0, y0, x1, y1]` in PDF points with a top-left
  origin.
- Prefer rendered crops for final figure assets; retain embedded images as
  debugging evidence.
- Preserve every independent JSON output; do not overwrite component artifacts
  during fusion.
- Never fuse artifacts whose `document_id` values differ.
- Require paths in the final representation to remain relative to its output
  directory.
- Use confidence fields only as deterministic quality indicators.
- Do not add LLM calls, external metadata lookups, or network requirements.
- Use `--backend pymupdf` unless another registered backend is implemented.

## Module 2: paper understanding

Use Module 2 only with a validated local `paper_representation.json`.

Python prepares prompts and contexts, validates Agent-authored responses, and
assembles the final artifact. Python never calls a model. The Agent must read
each rendered prompt, inspect any referenced local visual asset, author the
requested JSON response, and pass that response through the corresponding
`save` command.

Use a workspace next to the input representation, normally
`semantic_intermediate/`.

1. Prepare paper-story analysis:

   ```bash
   python module2/analyze_paper.py prepare paper_representation.json \
     --stage story --workspace semantic_intermediate
   ```

2. Read the emitted `prompts/paper_story.md`, author its JSON response, and
   save it:

   ```bash
   python module2/analyze_paper.py save paper_representation.json \
     --stage story --workspace semantic_intermediate \
     --response agent-paper-story.json
   ```

3. Repeat `prepare` and `save` with `--stage contributions`.
4. Prepare every figure and table prompt:

   ```bash
   python module2/analyze_figures.py prepare paper_representation.json \
     --workspace semantic_intermediate

   python module2/analyze_tables.py prepare paper_representation.json \
     --workspace semantic_intermediate
   ```

5. For every emitted `fig-*.md` or `tbl-*.md`, inspect the referenced image,
   author one JSON response, and call the matching analyzer's `save` command.
6. Prepare and save `--stage evidence` only after all visual responses exist.
7. Assemble and validate:

   ```bash
   python module2/build_semantic_representation.py \
     paper_representation.json \
     --workspace semantic_intermediate
   ```

8. Require `semantic_validation_report.json` to contain `"valid": true`.
9. Return `semantic_representation.json`, its validation report, and any
   quality warnings when paper understanding is the requested endpoint.
10. When poster narrative planning is requested, pass only the validated
    `semantic_representation.json` to Module 3.1.

### Module 2 rules

- Follow the rendered prompt and its embedded stage schema exactly.
- Never call an external LLM API, model server, or metadata service.
- Every semantic story item, contribution, claim, and evidence item must point
  to source IDs from Module 1.
- Inspect visual assets directly; do not classify a figure from its caption
  alone.
- Classify each Figure on three independent axes: `visual_form` describes its
  observable form, `scientific_role` describes its primary narrative job, and
  `experiment_role` describes an applicable experiment category or is `null`.
- Do not encode results, ablations, or narrative purpose in `visual_form`.
- For every Figure and Table, write one grounded `audience_question` that the
  visual helps an audience answer and one `communication_role` from
  `explain_problem`, `explain_method`, `explain_algorithm`, `show_evidence`,
  `highlight_result`, `compare_baseline`, or `illustrate_example`.
- Do not emit `poster_usage` or any crop, redraw, conversion, size, placement,
  or presentation recommendation. Module 2 records what matters and its
  communication purpose; Module 3 decides how to present it.
- `importance` must contain semantic significance only. Do not emit
  `poster_candidate` or another poster-inclusion decision.
- Treat Module 1 confidence as extraction quality, not semantic importance.
- Preserve uncertainty and qualified scientific language.
- Do not store private chain-of-thought. Store conclusions, concise rationales,
  source links, and uncertainty notes.
- Do not hand-edit copied source payloads. The builder injects them
  deterministically from Module 1.
- Keep `semantic_representation.json` next to
  `paper_representation.json` so relative asset paths remain safe.
- Reject semantic JSON containing poster structure/usage, layout, columns,
  coordinates or bounding boxes, font/typography, placement, rendering,
  crop/redraw instructions, section sizing/order, final poster copy, or text
  length limits. Those belong to Module 3.
- Preserve source page references and native asset pixel dimensions copied
  from Module 1; they describe source evidence, not poster placement.
- Standalone equations are supported only through the forward-compatible
  `extensions.equations` input contract; current Module 1 does not extract
  them.

## Module 3.1: Poster Narrative Planning

Use Module 3.1 only with a validated local `semantic_representation.json`.
Python prepares the narrative context and schema, validates Agent-authored
JSON, verifies all semantic references, and assembles the final artifact.
Python never calls a model.

1. Prepare the narrative prompt:

   ```bash
   python module3/plan_narrative.py prepare \
     semantic_representation.json \
     --workspace poster_intermediate
   ```

2. Read `poster_intermediate/prompts/poster_narrative.md`, inspect any local
   visual asset needed to make a grounded selection, and author one JSON
   response.
3. Validate and save the Agent response:

   ```bash
   python module3/plan_narrative.py save \
     semantic_representation.json \
     --workspace poster_intermediate \
     --response agent-poster-narrative.json
   ```

4. Build and validate the final artifact:

   ```bash
   python module3/build_poster_narrative.py \
     semantic_representation.json \
     --workspace poster_intermediate
   ```

5. Require `poster_narrative_validation_report.json` to contain
   `"valid": true`.

### Module 3.1 rules

- Select one grounded `story_archetype`: `problem_solution`, `method_first`,
  `system_pipeline`, `benchmark_evidence`, `concept_explainer`, or
  `theory_argument`.
- Build a paper-specific sequence of two to eight narrative beats. Do not
  force every paper into the same roles or order.
- Treat `main_message`, beat intent, section purpose, audience question, and
  visual reason as internal planning statements, not final poster copy.
- Give every section a `narrative_role`, `key_question`,
  `visual_requirement`, `preferred_composition`, and `importance`. A section
  without a selected visual must state a grounded `no_visual_reason`.
- Make every beat and section traceable to Module 2 source, claim, evidence,
  and contribution IDs.
- Select only existing Figure/Table IDs for `visual_story`.
- A section is a semantic story unit, not a spatial region.
- Do not produce headlines, headings, body copy, bullets, captions, callouts,
  layout, rows, columns, coordinates, sizes, fonts, typography, colors, crop
  instructions, rendering instructions, or SVG.
- Do not read `paper.pdf` or `paper_representation.json`. Report an upstream
  semantic gap instead of bypassing Module 2.
- Do not call an external LLM API, model server, or metadata service.
- Store conclusions and concise rationales, never private chain-of-thought.

## Module 3.2: Poster Content Generation

Use Module 3.2 only with matching, validated `poster_narrative.json` and
`semantic_representation.json`. Python prepares a filtered content context,
validates Agent-authored copy and every source reference, checks numeric
grounding, and assembles the final artifact. Python never calls a model.

1. Prepare the content prompt:

   ```bash
   python module3/generate_content.py prepare \
     poster_narrative.json semantic_representation.json \
     --workspace poster_intermediate
   ```

2. Read `poster_intermediate/prompts/poster_content.md`, inspect selected
   visual assets when needed, and author one JSON response.
3. Validate and save the Agent response:

   ```bash
   python module3/generate_content.py save \
     poster_narrative.json semantic_representation.json \
     --workspace poster_intermediate \
     --response agent-poster-content.json
   ```

4. Build and validate the final artifact:

   ```bash
   python module3/build_poster_content.py \
     poster_narrative.json semantic_representation.json \
     --workspace poster_intermediate
   ```

5. Require `poster_content_validation_report.json` to contain
   `"valid": true`.

### Module 3.2 rules

- Preserve every narrative section ID and its logical order.
- Generate concise, audience-facing section titles rather than copying paper
  headings mechanically.
- Choose among `section_lede`, `problem_statement`, `bullet_list`,
  `method_steps`, `equation_callout`, `key_number`, `comparison`,
  `result_highlight`, `figure_annotation`, `figure_caption`, and `takeaway`.
- Prefer multiple complementary blocks for essential/high sections when the
  sources support them. Never invent content merely to increase density.
- Give every visible title and content block explicit Module 2 `source_ids`.
- Use only sources, claims, and evidence selected for the corresponding
  narrative section.
- Give every Figure/Table selected by `visual_story` exactly one grounded
  `figure_caption`; add `figure_annotation` only when it expresses a grounded
  relationship to that visual.
- Preserve metrics, values, comparators, conditions, directions, and
  uncertainty. Never invent or strengthen a result.
- Keep `poster_identity` outside the Agent response. Its deterministic builder
  must copy `metadata.title` byte-for-byte into both `source_title` and the
  default `display_title`, and copy every ordered `metadata.authors` string
  byte-for-byte into one author record without parsing or normalization.
- Preserve missing authors or affiliations as empty arrays and emit explicit
  degradation warnings. Never infer a person, institution, author split, or
  author-to-affiliation mapping.
- Do not produce layout, rows, columns, coordinates, bounding boxes, sizes,
  fonts, typography, colors, crop/redraw instructions, rendering, or SVG.
- Do not read `paper.pdf` or `paper_representation.json`.
- Do not call an external LLM API, model server, or metadata service.

## Module 3.3: Poster Layout Planning

Use Module 3.3 with validated `poster_content.json` as its only explicit input.
Python safely resolves the narrative path declared in the content provenance,
then validates both schemas, document identity, the content-to-narrative hash
chain, section/caption linkage, and the Agent-authored layout response. It
does not read semantic content or call a model.

1. Prepare the layout prompt:

   ```bash
   python module3/plan_layout.py prepare \
     poster_content.json \
     --workspace poster_intermediate
   ```

2. Read `poster_intermediate/prompts/poster_spec.md` and author one JSON
   response without rewriting any Module 3.2 content.
3. Validate and save the Agent response:

   ```bash
   python module3/plan_layout.py save \
     poster_content.json \
     --workspace poster_intermediate \
     --response agent-poster-spec.json
   ```

4. Build and validate the final artifact:

   ```bash
   python module3/build_poster_spec.py \
     poster_content.json \
     --workspace poster_intermediate
   ```

5. Require `poster_spec_validation_report.json` to contain `"valid": true`.
   The build command also writes `poster_assets.json` and
   `poster_assets_validation_report.json` by default; require the latter to
   contain `"valid": true`.

### Module 3.3 rules

- Select one of `three_column`, `two_column`, `central_method`, or
  `story_flow`.
- Allocate every content section exactly once and preserve its logical reading
  order.
- Use only the abstract template positions allowed by the selected layout.
- Express section area as relative `space_weight`, never coordinates or
  physical dimensions.
- Allocate every selected Figure/Table exactly once, reference its existing
  caption block, and choose a relative `size_level`.
- For each section, declare `composition`, `visual_text_relation`,
  `target_visual_share`, `density_target`, `allow_span`, and a complete
  semantic `content_order`. These are abstract composition constraints, not
  geometry.
- Select as many grounded visuals as the paper needs for clear, distinct
  purposes; do not impose a global visual-count target.
- Treat Module 3.2 content as immutable; reference section and content IDs
  instead of copying or rewriting text.
- Reject a missing, unsafe, hash-mismatched, or schema-incompatible narrative
  referenced by `poster_content.json`.
- Set non-geometric rendering hints and require overflow to fail rather than
  truncating content.
- Do not output x/y values, bounding boxes, percentages, pixel/mm/point
  dimensions, font properties, text measurements, drawing primitives, crop
  instructions, SVG, HTML, or CSS.
- Do not call an external LLM API, model server, or metadata service.

The Module 3 narrative and specification artifact contracts remain version
`2.0.0`. The required paper-level Header handoff makes
`poster_content.json` version `3.0.0`; regenerate Module 3.2 and every
hash-linked downstream artifact. Do not relabel a v2 content payload.

## Module 3: Deterministic Visual Asset Handoff

Run after a validated `poster_spec.json` exists:

```bash
python module3/build_poster_assets.py poster_spec.json
python module3/validate_poster_assets.py poster_assets.json
```

The closed Draft 2020-12 contract is
`module3/schemas/poster-assets.schema.json`.

- Treat `poster_spec.visual_elements[*].source_id` in order as the complete
  selection list. Include no unselected Figure/Table.
- Resolve `poster_content.json` and `semantic_representation.json` only through
  their declared safe local provenance and validate the hash chain.
- Copy `source_id`, Figure/Table type, relative path, media type, SHA-256,
  native pixel width, and native pixel height exactly from the matching
  semantic source payload. Calculate only `aspect_ratio = width_px / height_px`.
- Preserve `document_id`; reject unknown, duplicate, missing, null-asset,
  path-unsafe, hash-mismatched, dimension-mismatched, or reordered sources.
- Keep the registry outside every Agent response schema. Do not accept
  Agent-authored asset metadata or repair a tampered registry.
- Do not reinterpret science, change visual selection, calculate poster
  geometry, crop, render, generate SVG, or call a model.

Module 4.2 consumes matching `poster_spec.json`, `poster_content.json`,
`poster_assets.json`, and a Template. It maps abstract positions and
compositions to concrete geometry, uses native asset aspect ratios for
`contain` fitting, and emits `layout.json`. Module 4.3 then performs final
deterministic text measurement and wrapping. Module 4 must not rewrite Module
3.2 content or change Module 3.3 priorities; drawing and final output
generation remain downstream.

## Module 4.1: Template System

Use Module 4.1 only with developer-provided template JSON:

```python
from module4.template_loader import (
    load_template,
    load_template_for_layout,
    review_template,
)

template = load_template("module4/templates/template.example.json")
template = load_template_for_layout("three_column")
```

The formal Draft 2020-12 contract is
`module4/schemas/template.schema.json`. The example input is
`module4/templates/template.example.json`.

### Module 4.1 rules

- Load templates from disk; never generate, rewrite, or visually redesign
  them.
- Validate closed Canvas, Spacing, Band, Region, Compatibility, Component
  Constraint, Topology, Span Group, and Metadata contracts before returning a
  Template.
- Require Template schema `3.0.0` production inputs to declare minimum
  body/caption font sizes, maximum text measure, preferred visual aspect-ratio
  range, minimum effective image coverage, minimum focal visual area,
  supported compositions, and allowed spans.
- Use `review_template()` for a deterministic, non-geometric summary of macro
  ratios, focal/connector Regions, span routes, and capabilities.
- Resolve `layout_type` only through `compatibility.layout_type`.
- Expose immutable values and exact abstract-position lookup to the Layout
  Engine.
- Treat `accepts_positions` values as Module 3 abstract slots, never as
  coordinates.
- Reject fixed scientific sections, paper text, `source_id`, final geometry,
  and drawing/rendering payloads in templates.
- Do not consume or rewrite poster content.
- Do not calculate x/y values, bounding boxes, or final geometry.
- Do not render fonts, draw, emit SVG, or call an LLM API.

## Module 4.2: Layout Engine

Run with the validated Module 3 output:

```bash
python module4/layout_engine.py \
  poster_spec.json \
  poster_content.json \
  poster_assets.json \
  module4/templates/three_column/template.json
```

The engine requires all four explicit inputs. It writes `layout.json` and
`layout_validation_report.json`. The formal Draft 2020-12 output contract is
`module4/schemas/layout.schema.json`.

### Module 4.2 rules

- Treat all four inputs as immutable and validate document IDs, hash links,
  section/block coverage, selected-asset order, dimensions, and aspect ratios
  before geometry.
- Allocate template bands and regions first, then content-aware sections in
  global reading order, then composition-specific visual and text regions.
- Resolve each section position through exactly one region's
  `accepts_positions`.
- Reject any section `composition` or `allow_span` not declared by its
  resolved Region.
- Combine `space_weight`, priority, composition, density target, permitted
  span, and reading order with immutable-content estimates. Do not stretch a
  sparse section merely to fill its macro Region.
- Resolve multi-track geometry only through eligible Template span groups.
- Read `width_px`, `height_px`, and `aspect_ratio` only from
  `poster_assets.json`; preserve selection/order and default scientific
  visuals to `contain`.
- Adjust viewport aspect toward the source before accepting letterbox loss.
  Emit viewport/fitted bboxes and effective coverage.
- Fail with a feasibility error when a hero cannot satisfy focal-area,
  effective-coverage, or focal Region/span constraints.
- Emit allocated area, estimated content area, occupancy ratio, and explicit
  low-occupancy warnings for every section.
- Emit top-left-origin `x`, `y`, `width`, and `height` in the template canvas
  unit.
- Fail on out-of-bounds geometry, sibling overlap, unsupported template rules,
  or insufficient space. Never truncate or silently drop an element.
- Do not reread the paper, reinterpret science, modify Module 3 content/spec,
  choose another Figure/Table, render fonts, draw, emit HTML/CSS/SVG, or call
  an LLM API.

## Module 4.3: Typography Engine

Run:

```bash
python module4/typography_engine.py layout.json poster_content.json
```

Write `text_layout.json` and `text_layout_validation_report.json`. Use
`module4/schemas/text-layout.schema.json` as the closed Draft 2020-12 contract
and `module4/examples/text_layout.example.json` as the output example.

- Preserve every section title and content block byte-for-byte in `text`.
- Map section titles and non-caption content roles only to their fixed
  `section_body` region; map `figure_caption` blocks by `visual_source_id`.
- Source all font sizes from `module4/design_system.py`: poster title 80pt
  (72pt minimum), section header 36pt (32pt minimum), body/bullet 24pt
  (24pt minimum), and caption 18pt (18pt minimum).
- Derive line measure from the section composition and cap it with the
  template-provided `max_text_measure_width`; estimate Unicode widths without
  a host font dependency and emit reproducible lines and line geometry.
- Keep geometry in the layout canvas unit and font size/line height in points.
- Run the joint Layout/Typography gate before any SVG generation. Require
  minimum-font text fit, visual-plus-caption fit, complete section component
  fit, and occupancy reporting. Each issue must name its section, component,
  and visual source when applicable.
- Write a failed artifact/report and exit non-zero when content does not fit.
  The formal Renderer may proceed only when the validation report has
  `valid: true`. Never shrink below a minimum, truncate, delete, summarize,
  rewrite, reorder, or move content.
- Do not draw, emit HTML/CSS/SVG, or call an LLM API in the Typography Engine.

## Module 4.4: Formal Template-aware SVG Renderer and Validation

Run:

```bash
python module4/svg_renderer.py \
  template.json layout.json text_layout.json \
  poster_content.json poster_assets.json
```

Write `poster.svg`, `render_manifest.json`, `render_report.json`, and
`preview.png`. The Renderer consumes only the five explicit inputs; it must
not reread semantic or paper representations.

- Consume template topology, region emphasis, focal regions, connector policy,
  visual style tag, section composition/display role, and caption placement.
- Resolve each layout `source_id` only through `poster_assets.json`; require
  safe local paths and exact registry/file/layout hashes before embedding the
  asset as a data URI. An unresolved selected visual is a hard failure.
- Preserve every `text_layout.json` line, bbox, role, font size, and minimum.
- Render exactly one `TitleBlock` from `poster_identity.display_title`, an
  `AuthorBlock` and `AffiliationBlock` when their immutable arrays are
  non-empty, and an optional hash-verified `LogoBlock`. Record all four block
  states, source hashes, values, bboxes, font roles, and SVG IDs in
  `render_manifest.json`.
- Treat a missing author or affiliation array as an explicit omitted block
  with a warning. Never synthesize Header text, and fail if present identity
  text cannot fit the fixed Header band without truncation.
- Record every visual's source/path/hash, viewport and fitted bbox, fit mode,
  coverage, caption placement, and embed status; record every text block's
  content ID, font size, line count, bbox, and overflow status.
- Run full validation before reporting success: safe SVG, canvas/bounds,
  overlap, text overflow, design-system minimum fonts, selected-image
  presence and hashes, effective coverage and focal-area rules, occupancy,
  and template-specific composition.
- Do not rewrite content, reselect assets, call a visual/LLM model, or use the
  network.

`module4/render_validator.py poster.svg layout.json` remains available as a
geometry-only compatibility invocation. Add `--template`, `--text-layout`,
`--poster-content`, `--poster-assets`, and `--render-manifest` together for
standalone full validation.

## Module 4.5: SVG Preview Renderer

Run:

```bash
python module4/svg_preview_renderer.py poster.svg
```

Write `preview.png` and `preview_manifest.json`. Use CairoSVG from
`requirements.txt`, default to 150 DPI, and use
`module4/schemas/preview-manifest.schema.json` for the manifest.

- Treat the input SVG as immutable and verify its hash before and after export.
- Preserve the SVG viewport aspect ratio and derive physical output dimensions
  from SVG width/height units; A0 landscape defaults to about `7022x4967`.
- Validate the generated PNG signature, decoded dimensions, and format before
  atomically publishing it.
- Reject malformed/unsafe SVG, remote resources, invalid dimensions, and
  outputs exceeding configured pixel or Cairo dimension limits.
- Do not modify layout, text, fonts, components, or SVG; do not visually
  evaluate the PNG or call an LLM/visual model.

## Invocation examples

For a PDF-to-semantics request:

1. Run Module 1 with `scripts/build_paper_representation.py`.
2. Require `validation_report.json` to be valid.
3. Run every Module 2 `prepare`/Agent/`save` stage.
4. Build and validate `semantic_representation.json`.
5. Return the Module 2 artifacts, then run Modules 3.1, 3.2, and 3.3 when a
   complete render-ready planning specification is requested.

For a pre-parsed paper:

```text
Input: paper2poster-output/paper_representation.json
Action: skip Module 1, execute Module 2
Output: paper2poster-output/semantic_representation.json
```

For a pre-understood paper:

```text
Input: paper2poster-output/semantic_representation.json
Action: skip Module 1 and Module 2, validate and execute Module 3.1
Output: paper2poster-output/poster_narrative.json
```

For a pre-planned narrative:

```text
Input: paper2poster-output/poster_narrative.json plus its matching semantic_representation.json
Action: skip Modules 1, 2, and 3.1; validate both inputs and execute Module 3.2
Output: paper2poster-output/poster_content.json
```

For pre-generated content:

```text
Input: paper2poster-output/poster_content.json
Action: skip Modules 1 through 3.2; resolve the linked narrative, validate the hash chain, and execute Module 3.3
Output: paper2poster-output/poster_spec.json and poster_assets.json with both validation reports
```

For a validated layout specification:

```text
Input: paper2poster-output/poster_spec.json
Action: build or validate poster_assets.json, resolve the matching poster_content.json, select the developer template, and execute Module 4.2 with all four inputs
Output: paper2poster-output/poster_assets.json, poster_assets_validation_report.json, layout.json, and layout_validation_report.json
```

For fixed geometry and content:

```text
Input: paper2poster-output/layout.json and poster_content.json
Action: execute Module 4.3 without changing either input
Output: paper2poster-output/text_layout.json and text_layout_validation_report.json
```

For formal rendering:

```text
Input: matching template.json, layout.json, text_layout.json, poster_content.json, and poster_assets.json
Action: execute Module 4.4 deterministically after the typography feasibility gate passes
Output: paper2poster-output/poster.svg, render_manifest.json, render_report.json, and preview.png
```

For a PNG preview:

```text
Input: paper2poster-output/poster.svg
Action: execute Module 4.5 without changing or evaluating the SVG
Output: paper2poster-output/preview.png and preview_manifest.json
```

## Experimental multi-template SVG Flow backend

The formal Module 4 remains the default. Use the additive backend under
`module4/experimental/svg_flow_backend/` only when the user explicitly asks
for SVG Flow work or an experimental comparison. Never silently route a
normal render through it.

Its validated template catalog has four A0 landscape families:

- `react_flow_v1`: central-hero, 3 columns, 7 flow Slots;
- `method_heavy_v1`: wide method Hero plus a two-visual result Slot;
- `result_heavy_v1`: wide result Hero plus a two-visual comparison Slot;
- `story_flow_v1`: start/middle/end narrative with a two-visual opening Hero.

Each directory must contain both `template.svg` and
`template_manifest.json`. The SVG owns initial geometry and visual styling;
the manifest owns Slot semantics, content/budget constraints, typography,
height bounds, and flow order. All body surfaces must remain opaque white,
all title roles bold, and all Section titles centered. `flow_layout.json` is
the final geometry truth.

Run experimental template selection as a Module 3 prepare/save handoff:

```bash
python -m module4.experimental.svg_flow_backend.template_selection prepare \
  --poster-narrative poster_narrative.json \
  --poster-content poster_content.json \
  --poster-spec poster_spec.json \
  --poster-assets poster_assets.json \
  --workspace svg-flow-workspace
```

Read the generated prompt and use local Codex reasoning to author the response,
then run `template_selection save`. Do not call an external model or network
service. The Agent may choose a template, assign Sections/visuals to semantic
Slots, and fit grounded copy within bounded ranges. It must never output
coordinates, SVG/XML, new paper facts, or asset metadata. A multi-visual Slot
may retain multiple existing Figures/Tables only up to its declared
`max_visuals`, in declared order and without reuse.

Once template selection, Slot Assignment, and fitted content all validate,
Python alone computes vertical reflow, Typography, SVG population, hashes,
and the 21-check full validation report. Use:

```bash
python -m module4.experimental.svg_flow_backend.flow_pilot \
  --dataset-name PAPER_NAME \
  --poster-narrative poster_narrative.json \
  --poster-content poster_content.json \
  --poster-spec poster_spec.json \
  --poster-assets poster_assets.json \
  --template-svg TEMPLATE_DIR/template.svg \
  --template-manifest TEMPLATE_DIR/template_manifest.json \
  --template-selection template_selection.json \
  --slot-assignment slot_assignment.json \
  --fitted-content fitted_poster_content.json \
  --baseline-dir FORMAL_MODULE4_OUTPUT \
  --output-root EXPERIMENT_OUTPUT
```

The baseline directory is read-only by contract. The pilot must preserve it,
must stop on infeasibility or validation failure, and must not use Module 5
refinement. Do not declare the Flow backend more attractive from deterministic
metrics alone; report area, occupancy, whitespace, font floor, visual
coverage, overflow, hashes, and the questions still requiring human review.
Do not make this backend the default without explicit human approval and
three-paper regression evidence.

### Experimental Flow-rich Module 3 profile

When the user explicitly requests richer SVG Flow content, use the isolated
`module3/flow_rich/` workflow. It reads only the validated
`semantic_representation.json` and creates `poster_narrative.flow.json` v3,
`poster_content.flow.json` v4, `poster_spec.flow.json` v2, and
`poster_assets.flow.json` v1. Never overwrite or reinterpret the formal Module
3 artifacts, and never read individual Module 2 Agent responses.

The Agent may synthesize only the eight grounded roles `paper_overview`,
`core_contribution`, `why_it_works`, `design_rationale`,
`evidence_interpretation`, `practical_implication`, `limitation`, and
`takeaway`. Preserve every source/claim/evidence/contribution reference,
semantic-field lineage, hypothesis qualifier, comparison condition, and
intent owner. Do not fill an unavailable role, invent numbers, infer a
mechanism from Figure appearance, or add filler to meet a target. Declare
unsupported optional roles in `omissions`.

Use the v2 template pairs (`central_hero_v2`, `method_heavy_v2`,
`result_heavy_v2`, or `story_flow_v2`) only with the Flow-rich artifacts.
Their schema v1.5 manifests own semantic role compatibility and empty-Slot
collapse; the SVG owns initial geometry/style, and Flow Layout v1.1 owns final
geometry. Run the local Codex prepare/save boundaries for template selection,
Slot Assignment, and bounded Content Fitting through
`python -m module4.experimental.svg_flow_backend.rich_pipeline`. Python may
validate, hash-link, measure, and reflow, but may not call a model or alter
Agent-authored semantics.

Allow no more than two fitting/reflow rounds. Round 2 may only reduce content
in Slots that actually overflowed, may not add words, and must retain every
authored Block through lineage. If round 2 is still infeasible, stop with
`template_switch_required`; do not invoke a Router. The current Flow-rich
implementation ends at `flow_layout.json` feasibility and must not be routed
into final SVG/PNG rendering or Module 5 refinement.

For a structured visual critique, first read `module5/README.md`. Run
`python -m module5.visual_critic prepare` with the seven required Module 3/4
artifacts, inspect only the locked local preview named in the generated
context, write a response conforming to the embedded Schema, then run
`python -m module5.visual_critic save`. Keep observation, diagnosis, and the
single catalog recommendation separate. Cite only IDs in the component
catalog. Do not assess scientific truth, invent content/assets, emit markup or
coordinate patches, execute a route, or change any source artifact.

For full-poster generative design exploration, validate the accepted ReAct
bundle and prepare the request:

```bash
python -m module5.experimental.visual_design_exploration_v0.full_poster_visual_design \
  prepare --provider codex-image-tool
```

The accepted high-resolution preview is the primary visual input. Include its
paper type, narrative summary, hierarchy, hero/evidence roles, and the closed
design capability catalog. Generate exactly `refined_academic`,
`editorial_scientific`, and `modern_conference` through a provider whose type is
`generative_visual_design_provider`. If that provider is unavailable, emit
`provider_unavailable`, publish no mockups, and stop. Never fall back to a local
procedural provider.

When `codex-image-tool` is selected, the Agent must read the validated request,
invoke the built-in image-generation tool once per listed variant with the
same `primary_visual_input`, then import the three returned PNGs:

```bash
python -m module5.experimental.visual_design_exploration_v0.full_poster_visual_design \
  import-codex-results \
  --refined-academic <generated-png> \
  --editorial-scientific <generated-png> \
  --modern-conference <generated-png>
```

Do not claim `generated` before the import command passes the closed provider
result and mockup validation Schemas. The Python CLI deliberately cannot call
the host-owned built-in image tool itself.

The configured command adapter may run through Python:

```bash
python -m module5.experimental.visual_design_exploration_v0.full_poster_visual_design \
  generate --provider configured-command
```

Treat all generated words, authors, numbers, figures, and tables as disposable
visual texture: do not OCR, copy, or use them as scientific inputs. On success,
validate three distinct PNGs, mark them as design references, write the human
selection handoff, and stop. Mockup Interpreter may run only after explicit
human selection; it may propose finite Module 3/4 contract actions, never SVG
patches. Module 4 remains the only path to a deterministic final SVG.

The legacy `paper2poster.local_conservative_style_v2` adapter is
`provider_type: deterministic_baseline`. Neutral bases, protected/editable
masks, and exact overlays remain optional content-lock preview and validation
tools, not the creative main path. A deterministic baseline must never be
reported as completed generative design.

Read `README.md` for installation, all CLI commands, output contracts,
limitations, and the backend extension interface.
