---
name: paper2poster
description: Parse research-paper PDFs into paper_representation.json, build semantic_representation.json, plan poster_narrative.json, generate poster_content.json, and organize it into poster_spec.json. Use for paper extraction, understanding, narrative planning, concise content generation, or template-level Poster Layout Planning. Do not calculate coordinates, render fonts, draw, or generate SVG.
---

# Paper2Poster

Module 1 parses a research paper PDF into grounded text structure and reusable
visual assets. Module 2 lets the Agent running this Skill create a grounded
semantic representation. Module 3.1 lets the Agent select a grounded poster
message, story flow, semantic sections, and participating figures/tables.
Module 3.2 lets the Agent turn that frozen narrative into concise, traceable
section titles, bullets, captions, and result highlights.
Module 3.3 lets the Agent organize the frozen content into template positions,
relative section weights, and visual size classes for downstream rendering.
Keep all LLM reasoning outside the Python tools.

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
- For a poster request that starts from a PDF, complete Module 1 and Module 2
  in order before invoking Modules 3.1, 3.2, and 3.3.

Do not pass `paper.pdf` or `paper_representation.json` directly to Module 3.
Modules 3.1 and 3.2 must treat `semantic_representation.json` as their only
paper-content source. Module 3.2 additionally consumes the validated Module
3.1 narrative. Module 3.3 consumes only `poster_content.json` explicitly and
uses its provenance to load the narrative needed for allocation validation.
Coordinate calculation, font rendering, drawing, and SVG generation remain
Module 4 responsibilities.

## Module contracts

| Module | Input | Output | Responsibility |
| --- | --- | --- | --- |
| Module 1 | Local `paper.pdf` | `paper_representation.json`, visual assets, `validation_report.json` | Deterministic extraction only |
| Module 2 | Validated `paper_representation.json` and its local assets | `semantic_representation.json`, `semantic_validation_report.json`, `semantic_intermediate/` | Agent-authored paper understanding |
| Module 3.1 | Validated `semantic_representation.json` only | `poster_narrative.json`, `poster_narrative_validation_report.json`, `poster_intermediate/` | Agent-authored poster message, logical story, semantic sections, and visual participation |
| Module 3.2 | Matching validated `poster_narrative.json` and `semantic_representation.json` | `poster_content.json`, `poster_content_validation_report.json`, `poster_intermediate/` | Agent-authored concise section titles, headlines, bullets, captions, and result highlights |
| Module 3.3 | Validated `poster_content.json`; linked narrative resolved from provenance | `poster_spec.json`, `poster_spec_validation_report.json`, `poster_intermediate/` | Agent-authored layout type, abstract section positions, relative space/visual sizes, and rendering hints |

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

- Use the fixed logical flow `problem → gap → insight → solution → evidence`.
- Treat `main_message`, beat intent, section purpose, audience question, and
  visual reason as internal planning statements, not final poster copy.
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
- Use atomic headlines, bullets, captions, and result highlights that are easy
  to scan.
- Give every visible title and content block explicit Module 2 `source_ids`.
- Use only sources, claims, and evidence selected for the corresponding
  narrative section.
- Give every Figure/Table selected by `visual_story` exactly one grounded
  caption.
- Preserve metrics, values, comparators, conditions, directions, and
  uncertainty. Never invent or strengthen a result.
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

Module 4 consumes `poster_spec.json` together with its referenced content
artifact, maps template positions and relative size classes to concrete
geometry, performs font/text measurement, draws, and generates the final SVG.
Module 4 must not rewrite Module 3.2 content or change Module 3.3 priorities.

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
Output: paper2poster-output/poster_spec.json
```

Read `README.md` for installation, all CLI commands, output contracts,
limitations, and the backend extension interface.
