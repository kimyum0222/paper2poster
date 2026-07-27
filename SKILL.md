---
name: paper2poster
description: Parse research-paper PDFs into a grounded paper_representation.json, then guide the running Agent through an evidence-linked paper-understanding workflow that produces semantic_representation.json for later Poster Planning. Use for deterministic PDF extraction or Agent-authored semantic analysis. Do not design the poster.
---

# Paper2Poster

Module 1 parses a research paper PDF into grounded text structure and reusable
visual assets. Module 2 lets the Agent running this Skill create a grounded
semantic representation. Keep all LLM reasoning outside the Python tools.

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
Module 3: Poster planning
poster planning artifact
```

Route by the supplied input:

- For a local PDF, run Module 1. Stop after parsing when the user only requests
  structured extraction; otherwise continue to Module 2 after Module 1
  validation succeeds.
- For `paper_representation.json`, validate it and start at Module 2. Do not
  rerun Module 1.
- For `semantic_representation.json`, validate it and hand it to Module 3. Do
  not rerun Module 1 or Module 2 unless the user asks for regeneration.
- For a poster request that starts from a PDF, complete Module 1 and Module 2
  in order before invoking an available Module 3 implementation.

Do not pass `paper.pdf` or `paper_representation.json` directly to Module 3.
Module 3 must treat `semantic_representation.json` as its only paper-content
input. Module 3 is the downstream boundary and is not implemented in this
repository yet.

## Module contracts

| Module | Input | Output | Responsibility |
| --- | --- | --- | --- |
| Module 1 | Local `paper.pdf` | `paper_representation.json`, visual assets, `validation_report.json` | Deterministic extraction only |
| Module 2 | Validated `paper_representation.json` and its local assets | `semantic_representation.json`, `semantic_validation_report.json`, `semantic_intermediate/` | Agent-authored paper understanding |
| Module 3 | Validated `semantic_representation.json` only | Poster planning artifact | Narrative selection and poster planning |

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
10. When poster planning is requested and Module 3 is available, pass only the
    validated `semantic_representation.json` to Module 3.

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

## Invocation examples

For a PDF-to-semantics request:

1. Run Module 1 with `scripts/build_paper_representation.py`.
2. Require `validation_report.json` to be valid.
3. Run every Module 2 `prepare`/Agent/`save` stage.
4. Build and validate `semantic_representation.json`.
5. Return the Module 2 artifacts, or hand the validated semantic artifact to
   Module 3 when poster planning is explicitly requested and available.

For a pre-parsed paper:

```text
Input: paper2poster-output/paper_representation.json
Action: skip Module 1, execute Module 2
Output: paper2poster-output/semantic_representation.json
```

For a pre-understood paper:

```text
Input: paper2poster-output/semantic_representation.json
Action: skip Module 1 and Module 2, validate and hand off to Module 3
```

Read `README.md` for installation, all CLI commands, output contracts,
limitations, and the backend extension interface.
