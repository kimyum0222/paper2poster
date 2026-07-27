# Paper2Poster: grounded paper understanding and poster planning

Paper2Poster Module 1 converts a local research-paper PDF into structured text,
reusable figure and table crops, positioned page elements, and a validated
`paper_representation.json`. Module 2 guides the Agent running this Skill
through paper understanding and produces a validated
`semantic_representation.json`. Module 3.1 guides the Agent through Poster
Narrative Planning and produces `poster_narrative.json`. Module 3.2 turns that
narrative into concise, source-grounded `poster_content.json`. Module 3.3
organizes that content into an abstract layout specification and produces
`poster_spec.json`.

No Python component calls an LLM. Python handles deterministic PDF work,
prompt/context preparation, Agent-response validation, and artifact assembly.
The Agent running this Skill is responsible for semantic and narrative
reasoning and final poster copy. Module 3.1 does not generate copy, while
Module 3.2 does not generate layout. Module 3.3 plans relative spatial
organization but does not calculate coordinates, choose fonts, draw, or
generate SVG.

## Requirements

- Python 3.10 or newer
- PyMuPDF
- jsonschema

Install:

```bash
python -m pip install -r requirements.txt
```

No LLM API key, external service, model download, or network connection is
required at runtime.

## End-to-end workflow

```text
Module 1 — PDF parsing
paper.pdf
    ↓
paper_representation.json
    ↓
Module 2 — Paper understanding
semantic_representation.json
    ↓
Module 3.1 — Poster Narrative Planning
poster_narrative.json
    ↓
Module 3.2 — Poster Content Generation
poster_content.json
    ↓
Module 3.3 — Poster Layout Planning
poster_spec.json
    ↓
Module 4 — SVG rendering (downstream)
```

The modules communicate only through validated JSON contracts:

- Module 1 never performs semantic interpretation.
- Module 2 never reparses the PDF and never generates a poster.
- Module 3.1 and Module 3.2 use `semantic_representation.json` as their only
  paper-content source.
- Module 3.3 takes final Module 3.2 content as its only explicit input,
  resolves the linked Module 3.1 narrative from validated provenance, and
  does not reinterpret the paper.
- This repository implements Module 3.1 narrative planning, Module 3.2 content
  generation, and Module 3.3 layout planning. SVG rendering remains
  downstream Module 4 work.

### Input routing

| Supplied input | Start at | Result |
| --- | --- | --- |
| `paper.pdf` | Module 1 | Parse first; continue to Module 2 only when semantic understanding or poster planning is requested |
| `paper_representation.json` | Module 2 | Validate and build `semantic_representation.json` without rerunning PDF parsing |
| `semantic_representation.json` | Module 3.1 | Validate and build `poster_narrative.json` without rerunning Module 1 or Module 2 |
| `poster_narrative.json` plus matching semantics | Module 3.2 | Validate both and build `poster_content.json` without regenerating upstream artifacts |
| `poster_content.json` | Module 3.3 | Resolve and verify its linked narrative, then build `poster_spec.json` without rewriting content or rereading semantics |

### Module inputs and outputs

| Module | Input | Primary output | Supporting output |
| --- | --- | --- | --- |
| Module 1 | Local research-paper PDF | `paper_representation.json` | `figures/`, `tables/`, `validation_report.json`, deterministic intermediate/debug files |
| Module 2 | Validated `paper_representation.json` plus its local Figure/Table assets | `semantic_representation.json` | `semantic_validation_report.json`, `semantic_intermediate/` prompts, contexts, and Agent responses |
| Module 3.1 | Validated `semantic_representation.json` only | `poster_narrative.json` | `poster_narrative_validation_report.json`, `poster_intermediate/` prompts, contexts, and Agent response |
| Module 3.2 | Matching validated `poster_narrative.json` and `semantic_representation.json` | `poster_content.json` | `poster_content_validation_report.json`, `poster_intermediate/` prompts, context, and Agent response |
| Module 3.3 | Validated `poster_content.json`; narrative resolved from its provenance | `poster_spec.json` | `poster_spec_validation_report.json`, `poster_intermediate/` prompt, context, and Agent response |

`document_id` remains unchanged across Modules 1, 2, 3.1, 3.2, and 3.3. No
module overwrites an upstream artifact.

### Integration invariants

- Module 2 rejects poster sections, layout, coordinates, typography, final
  copy, and rendering instructions.
- Module 3.1 produces story decisions only; Module 3.2 produces visible copy
  only; Module 3.3 produces abstract spatial organization only.
- Every Module 3.1 and 3.2 source reference must resolve to a Module 2 content
  element, claim, evidence item, or contribution as required by its schema.
- Every `poster_spec.json` section must resolve to one
  `poster_content.json` section, and every selected visual must resolve to its
  existing caption block.
- Modules 1 through 3 never create SVG. Module 4 is the first stage allowed to
  calculate geometry, measure fonts, draw, or emit SVG.

## Usage examples

### Example 1: PDF to semantic representation

Parse the PDF:

```bash
python scripts/build_paper_representation.py paper.pdf \
  --output-dir paper2poster-output
```

Confirm that:

```text
paper2poster-output/validation_report.json
```

contains `"valid": true`. Then run the Module 2 workflow described below with:

```text
input:     paper2poster-output/paper_representation.json
workspace: paper2poster-output/semantic_intermediate
output:    paper2poster-output/semantic_representation.json
```

Do not run Module 2 when Module 1 validation fails.

### Example 2: Start from an existing representation

When a validated representation already exists, skip PDF parsing:

```bash
python module2/analyze_paper.py prepare \
  paper2poster-output/paper_representation.json \
  --stage story \
  --workspace paper2poster-output/semantic_intermediate
```

Continue through contributions, Figure/Table analysis, evidence mapping, and
final assembly. Module 1 files remain unchanged.

### Example 3: Poster Narrative Planning

When `semantic_validation_report.json` contains `"valid": true`, provide:

```text
paper2poster-output/semantic_representation.json
```

as the only paper-content input to Module 3.1. Module 3.1 must not reinterpret
`paper.pdf` or depend on Module 1 layout internals. Run the Module 3.1 workflow
documented below to produce `poster_narrative.json`.

### Example 4: Poster Content Generation

When both upstream validation reports are valid, provide:

```text
paper2poster-output/poster_narrative.json
paper2poster-output/semantic_representation.json
```

to Module 3.2. It preserves the narrative sections and produces final
source-grounded section titles, headlines, bullets, captions, and result
highlights in `poster_content.json`.

### Example 5: Poster Layout Planning

Provide the Module 3.2 output:

```text
paper2poster-output/poster_content.json
```

Module 3.3 selects an abstract layout family, assigns each section to a named
region, and assigns relative visual sizes. It produces `poster_spec.json`
without copying or rewriting poster text and without generating coordinates,
fonts, or SVG. It safely resolves `poster_narrative.json` from the path stored
in the content artifact and verifies that file against the stored SHA-256.

Example user requests:

```text
Use $paper2poster to parse paper.pdf and build a semantic representation.
```

```text
Use $paper2poster to continue from paper_representation.json and perform paper
understanding without reparsing the PDF.
```

## Module 2: Agent-driven paper understanding

Module 2 uses an explicit Agent handoff:

```text
prepare prompt/context
        ↓
running Agent reads, reasons, and authors JSON
        ↓
save and validate the Agent response
        ↓
assemble semantic_representation.json
```

There is deliberately no model client in `module2/`.

Create a workspace next to `paper_representation.json`:

```bash
python module2/analyze_paper.py prepare \
  paper2poster-output/paper_representation.json \
  --stage story \
  --workspace paper2poster-output/semantic_intermediate
```

The command writes:

```text
semantic_intermediate/
├── contexts/
├── prompts/
└── responses/
```

The Agent reads `prompts/paper_story.md`, authors a JSON response, and asks the
script to validate and save it:

```bash
python module2/analyze_paper.py save \
  paper2poster-output/paper_representation.json \
  --stage story \
  --workspace paper2poster-output/semantic_intermediate \
  --response agent-paper-story.json
```

Repeat for contributions:

```bash
python module2/analyze_paper.py prepare \
  paper2poster-output/paper_representation.json \
  --stage contributions \
  --workspace paper2poster-output/semantic_intermediate
```

Prepare visual prompts after story and contributions have been saved:

```bash
python module2/analyze_figures.py prepare \
  paper2poster-output/paper_representation.json \
  --workspace paper2poster-output/semantic_intermediate

python module2/analyze_tables.py prepare \
  paper2poster-output/paper_representation.json \
  --workspace paper2poster-output/semantic_intermediate
```

For each rendered prompt, the Agent must inspect the referenced local image and
save one response:

```bash
python module2/analyze_figures.py save \
  paper2poster-output/paper_representation.json \
  --workspace paper2poster-output/semantic_intermediate \
  --response agent-fig-0001.json

python module2/analyze_tables.py save \
  paper2poster-output/paper_representation.json \
  --workspace paper2poster-output/semantic_intermediate \
  --response agent-tbl-0001.json
```

After all visuals are saved, prepare and save the evidence stage:

```bash
python module2/analyze_paper.py prepare \
  paper2poster-output/paper_representation.json \
  --stage evidence \
  --workspace paper2poster-output/semantic_intermediate
```

Finally assemble:

```bash
python module2/build_semantic_representation.py \
  paper2poster-output/paper_representation.json \
  --workspace paper2poster-output/semantic_intermediate
```

This creates:

```text
paper2poster-output/
├── semantic_representation.json
├── semantic_validation_report.json
└── semantic_intermediate/
    ├── contexts/
    ├── prompts/
    └── responses/
```

Validate independently with:

```bash
python module2/validate_semantic.py \
  paper2poster-output/semantic_representation.json
```

The formal Draft 2020-12 output contract is
`module2/schemas/semantic-representation.schema.json`.

Module 2 output contains:

- paper story: motivation, problem, research gap, key insight, solution,
  evidence, and impact;
- typed contributions;
- unified paragraph, figure, table, and optional equation content elements;
- detailed figure semantics with independent `visual_form`,
  `scientific_role`, and nullable `experiment_role` ontologies;
- Figure/Table communication semantics: `audience_question` states the
  scientific question the visual helps an audience answer, while
  `communication_role` states why that visual exists in the explanation;
- normalized claims, evidence nodes, and claim-to-evidence links;
- source identity, asset references, coverage, and quality warnings.

For every Figure and Table, `communication_role` is exactly one of:
`explain_problem`, `explain_method`, `explain_algorithm`, `show_evidence`,
`highlight_result`, `compare_baseline`, or `illustrate_example`.

Module 2 answers **what is important and why it matters to the audience**.
It does not choose crops, redraws, chart conversions, dimensions, coordinates,
layout, or final presentation. Those **how to present it** decisions belong
exclusively to Module 3.

`importance` contains only `score`, `level`, and a semantic `rationale`.
It does not contain a poster-inclusion decision such as `poster_candidate`.
Module 3 may use importance as one input to its own selection policy, but
Module 2 does not make that selection.

The shared score policy is enforced by both stage Schema and the final
Validator: `essential` is 0.80–1.00, `high` is 0.65–<0.80, `medium` is
0.45–<0.65, `low` is 0.25–<0.45, and `exclude` is 0.00–<0.25.

Intrinsic source facts copied from Module 1 remain available for grounding:
paper page references and an asset's native `width_px`/`height_px` describe
the source document and source image. They are not poster coordinates or
requested render dimensions.

The semantic validator fails with `MODULE_BOUNDARY_VIOLATION` if a JSON key
encodes poster/layout/rendering intent, including poster structure or usage,
layout, columns, coordinates or bounding boxes, font/typography, placement,
crop/redraw/render instructions, section sizing/order, final copy, or text
length limits. The output schema is closed and no longer provides an
unrestricted top-level `extensions` escape hatch.

Example stage responses:

- [Figure analysis example](module2/examples/figure-analysis-response.example.json)
- [Table analysis example](module2/examples/table-analysis-response.example.json)

The essential visual communication fields look like:

```json
{
  "audience_question": "How does the proposed agent integrate memory into the reasoning process?",
  "communication_role": "explain_method"
}
```

Module 2 semantic schema version `4.0.0` removes `poster_candidate`, removes
the unrestricted output `extensions` object, and explicitly rejects
Module 3 presentation fields. Version 3 removed `poster_usage` and introduced
the required `audience_question` and `communication_role` fields. Version 4
retains the Figure ontologies and communication fields. This is an
intentionally breaking contract change: regenerate the Module 2 artifact or
use an explicit migration step.

## Module 3.1: Poster Narrative Planning

Module 3.1 follows the same explicit Agent handoff and contains no model
client:

```text
prepare narrative prompt/context
        ↓
running Agent selects the grounded poster story
        ↓
save and validate the Agent response
        ↓
assemble poster_narrative.json
```

Prepare:

```bash
python module3/plan_narrative.py prepare \
  paper2poster-output/semantic_representation.json \
  --workspace paper2poster-output/poster_intermediate
```

The Agent reads
`poster_intermediate/prompts/poster_narrative.md`, authors exactly one JSON
response, then saves it:

```bash
python module3/plan_narrative.py save \
  paper2poster-output/semantic_representation.json \
  --workspace paper2poster-output/poster_intermediate \
  --response agent-poster-narrative.json
```

Build the immutable artifact and validation report:

```bash
python module3/build_poster_narrative.py \
  paper2poster-output/semantic_representation.json \
  --workspace paper2poster-output/poster_intermediate
```

Validate an existing artifact independently:

```bash
python module3/validate_narrative.py \
  paper2poster-output/poster_narrative.json
```

The formal Draft 2020-12 contract is
`module3/schemas/poster-narrative.schema.json`. It fixes the audience logic to
`problem → gap → insight → solution → evidence`, requires every story beat and
section to resolve to Module 2 IDs, and permits `visual_story` to select only
existing figures and tables.

`poster_narrative.json` contains internal planning language only:

- one grounded core message;
- five ordered narrative beats;
- required/supporting/optional semantic sections;
- selected Figure/Table participation and narrative reasons;
- input identity, provenance, coverage, and warnings.

It contains no final headline or body copy, no spatial regions, no coordinates,
no typography, and no rendering instructions. Those remain downstream Module
3.2, Module 3.3, and Module 4 responsibilities.

## Module 3.2: Poster Content Generation

Module 3.2 uses the same local Agent handoff and contains no model client:

```text
prepare filtered narrative/semantic context
        ↓
running Agent authors concise grounded content
        ↓
save and validate every content/source relationship
        ↓
assemble poster_content.json
```

Prepare:

```bash
python module3/generate_content.py prepare \
  paper2poster-output/poster_narrative.json \
  paper2poster-output/semantic_representation.json \
  --workspace paper2poster-output/poster_intermediate
```

The Agent reads `poster_intermediate/prompts/poster_content.md`, authors one
JSON response, then saves it:

```bash
python module3/generate_content.py save \
  paper2poster-output/poster_narrative.json \
  paper2poster-output/semantic_representation.json \
  --workspace paper2poster-output/poster_intermediate \
  --response agent-poster-content.json
```

Build the immutable artifact and validation report:

```bash
python module3/build_poster_content.py \
  paper2poster-output/poster_narrative.json \
  paper2poster-output/semantic_representation.json \
  --workspace paper2poster-output/poster_intermediate
```

Validate independently:

```bash
python module3/validate_content.py \
  paper2poster-output/poster_content.json
```

The Draft 2020-12 contract is
`module3/schemas/poster-content.schema.json`. Every visible section title has
`title_source_ids`; every headline, bullet, caption, and result highlight has
`source_ids`, `claim_ids`, and `evidence_ids`. The validator enforces:

- the exact Module 3.1 section IDs and logical order;
- source/claim/evidence membership in the corresponding narrative section;
- exactly one caption for every Figure/Table selected by `visual_story`;
- numeric tokens grounded in the referenced source, claim, or evidence;
- upstream document identity and artifact hashes;
- closed schemas that reject layout, typography, coordinates, and rendering
  fields.

The content is final visible copy for downstream planning, but it contains no
spatial regions, placement, dimensions, fonts, color system, or SVG.

## Module 3.3: Poster Layout Planning

Module 3.3 uses the same local Agent handoff and contains no model client:

```text
prepare content and provenance-linked narrative context
        ↓
running Agent plans abstract spatial organization
        ↓
save and validate every allocation
        ↓
assemble poster_spec.json
```

Prepare:

```bash
python module3/plan_layout.py prepare \
  paper2poster-output/poster_content.json \
  --workspace paper2poster-output/poster_intermediate
```

The Agent reads `poster_intermediate/prompts/poster_spec.md`, authors one JSON
response, then saves it:

```bash
python module3/plan_layout.py save \
  paper2poster-output/poster_content.json \
  --workspace paper2poster-output/poster_intermediate \
  --response agent-poster-spec.json
```

Build the immutable artifact and validation report:

```bash
python module3/build_poster_spec.py \
  paper2poster-output/poster_content.json \
  --workspace paper2poster-output/poster_intermediate
```

Validate independently:

```bash
python module3/validate_spec.py \
  paper2poster-output/poster_spec.json
```

The Draft 2020-12 contract is
`module3/schemas/poster-spec.schema.json`. It supports four layout families:
`three_column`, `two_column`, `central_method`, and `story_flow`. Each family
has named abstract regions; these region labels are templates, not
coordinates.

The validator enforces:

- every Module 3.2 section appears exactly once and preserves its reading
  order;
- section priority, relative `space_weight`, and compatible named positions;
- every Module 3.1 visual selection appears exactly once and links to its
  Module 3.2 caption block;
- relative visual size levels (`small`, `medium`, `large`, or `hero`) and at
  most one hero visual;
- exact upstream document identity and content/narrative hashes;
- safe automatic narrative resolution from `poster_content.json` provenance;
- a closed schema that rejects coordinates, font instructions, copied content,
  and SVG.

`poster_spec.json` is the Module 4 handoff contract. Module 4 resolves abstract
positions, weights, size levels, reading order, and rendering hints into a
concrete canvas, coordinates, typography, and SVG. Module 4 reads visible text
from `poster_content.json`; Module 3.3 never duplicates that text.

## Module 1 quick start

Run the complete pipeline:

```bash
python scripts/build_paper_representation.py paper.pdf \
  --output-dir paper2poster-output
```

A successful build exits with status `0` and creates:

```text
paper2poster-output/
├── paper_representation.json
├── validation_report.json
├── build_manifest.json
├── figures/
│   └── figure-1-p0002-001.png
├── tables/
│   └── table-1-p0003-001.png
├── intermediate/
│   ├── text_structure.json
│   ├── visual_assets.json
│   └── layout.json
└── debug/
    ├── visual/
    ├── layout/
    └── fusion/
```

The build preserves every intermediate result even if final validation fails.
Exit status `1` means the build completed but validation found an invalid
contract or broken reference. Exit status `2` means a stage could not run.

## Independent stages

Each stage can be run and inspected separately:

```bash
python scripts/parse_pdf.py paper.pdf \
  --output text_structure.json

python scripts/extract_visual_assets.py paper.pdf \
  --output visual_assets.json

python scripts/extract_layout.py paper.pdf \
  --visual-assets visual_assets.json \
  --output layout.json

python scripts/fuse_representation.py \
  --text text_structure.json \
  --visuals visual_assets.json \
  --layout layout.json \
  --output paper_representation.json

python scripts/validate_representation.py \
  paper_representation.json
```

Fusion verifies that all three component artifacts have the same source PDF
SHA-256. It refuses to combine artifacts produced from different papers.

## Output contract

The final output implements schema version `1.0.0`. Its formal Draft 2020-12
contract is in
`references/paper-representation.schema.json`.

The high-level shape is:

```json
{
  "artifact_type": "paper2poster.representation",
  "schema_version": "1.0.0",
  "document_id": "sha256:...",
  "source": {
    "file_name": "paper.pdf",
    "sha256": "...",
    "media_type": "application/pdf",
    "size_bytes": 123456,
    "page_count": 12
  },
  "metadata": {
    "title": "Example Paper",
    "author": "A. Researcher; B. Researcher",
    "authors": ["A. Researcher", "B. Researcher"],
    "abstract": "Verbatim extracted abstract text.",
    "page_count": 12,
    "pdf_type": "digital",
    "quality": {
      "text_layer_page_ratio": 1.0,
      "dropped_corrupt_text_blocks": 0,
      "two_column_page_count": 12,
      "warnings": []
    }
  },
  "sections": [],
  "figures": [],
  "tables": [],
  "layout": {
    "coordinate_system": {
      "origin": "top-left",
      "unit": "pdf-point",
      "bbox_format": ["x0", "y0", "x1", "y1"]
    },
    "pages": []
  },
  "fusion": {
    "sources": {},
    "counts": {},
    "confidence": {},
    "warnings": []
  }
}
```

Important conventions:

- Page indexes are zero-based.
- Every `bbox` is `[x0, y0, x1, y1]` in PDF points with a top-left origin.
- `sec-####`, `fig-####`, and `tbl-####` are unique machine IDs.
- Human labels such as `Figure 2` remain in each asset's `id`.
- Section hierarchy is explicit through `parent_id`.
- Paragraphs retain `role`, source bbox, page range, layout references, and
  extraction confidence.
- Every image asset includes a relative path, media type, SHA-256, and pixel
  dimensions.
- `metadata.abstract` and section text are extracted verbatim; they are not
  summaries.

## Parsing design

### Text and two-column reading order

The PyMuPDF backend extracts positioned blocks, font signals, PDF metadata, and
page dimensions. The structure builder:

- ignores rotated repository headers when choosing the title;
- recovers visible author lines when PDF metadata is absent;
- removes repeated headers and footers;
- drops control-character-corrupted blocks instead of promoting them as
  headings;
- identifies numbered, common academic, and typographic headings;
- detects common two-column pages and reads the complete left column before the
  right column, while preserving spanning titles and captions;
- records stable section, paragraph, hierarchy, bbox, and confidence fields.

`pdf_type` is:

- `digital` when most pages have a usable text layer;
- `hybrid` when only part of the document has usable text;
- `scanned` when no useful text layer is available.

This module does not silently run OCR.

### Figures

The extractor uses two strategies:

1. Direct embedded-image extraction is retained as debug evidence.
2. Caption-guided rendered page crops are the canonical figure assets.

Rendered crops are the robust default because research figures may contain a
mixture of embedded raster images, vector drawings, and PDF text. Candidate
primitives are grouped above or below a real `Figure N` caption and constrained
to the caption's column. If no reliable primitive group exists, a lower-
confidence rendered fallback crop is produced.

Body references such as `Fig. 6 (middle) shows ...` are rejected as captions.
Each figure includes its caption bbox, crop method, page, figure bbox,
surrounding source context, image integrity metadata, and explainable
confidence values.

### Tables

Table extraction is deliberately precision-oriented:

- geometric tables use PyMuPDF `find_tables()`;
- caption-guided bounded text-table recovery handles many borderless academic
  tables;
- nearby figure and table captions bound the fallback search region;
- numeric row cores remove surrounding prose from borderless candidates;
- candidates need a real `Table N` caption by default;
- one-column chart legends and diagram fragments are rejected.

Use `--include-uncaptioned-tables` only when recall is more important than
precision. All raw page renders and detector evidence remain in `debug/` even
when a candidate is not promoted.

Structured cells in complex borderless tables may still contain split words
because PDFs store glyph positions rather than logical cells. The rendered
table crop is retained as the visual source of truth.

### Layout and fusion

Layout pages contain ordered `text`, `figure`, and `table` elements. Each
element has geometry, reading order, column assignment, container links, and
confidence. Fusion connects:

- section headings and paragraphs to text layout elements;
- visual assets to their layout elements by stable asset ID;
- text inside detected figure/table bounds to `figure_text` or `table_text`
  paragraph roles.

Fusion warnings and component confidence values are deterministic quality
signals. They are not semantic judgments.

## Validation

`validate_representation.py` checks:

- Draft 2020-12 JSON Schema conformance;
- source hash and `document_id`;
- page counts and zero-based page sequence;
- unique section, paragraph, asset, and layout IDs;
- section parents and cross-artifact references;
- reading-order continuity;
- bboxes against page dimensions;
- relative asset paths;
- image existence, SHA-256, and pixel dimensions;
- final fusion counts.

To validate a moved JSON without its images:

```bash
python scripts/validate_representation.py \
  paper_representation.json \
  --skip-assets
```

## Debug artifacts

Visual debug pages contain:

- full-page renders;
- text blocks and coordinates;
- image and drawing primitives;
- figure and table caption candidates;
- direct embedded-image evidence;
- selected crop method and primitive indexes;
- accepted table cells and rejected detector messages.

Layout debug pages include column-detection evidence and every positioned
element. Fusion debug files contain text-layout matches and warnings.

Do not remove `intermediate/` or `debug/` when reporting an extraction bug.

## Tests

Run the offline test suite:

```bash
python -m unittest discover -s tests -v
```

Run only the Module 3 integration contract matrix:

```bash
python -m unittest tests.test_module3_integration -v
```

The offline matrix uses reduced, source-grounded fixtures representing three
paper styles:

- Agent: ReAct;
- CV: ResNet;
- LLM: LLaMA.

Each fixture completes Module 3.1 → 3.2 → 3.3 and exercises a different layout
family. The tests validate all three JSON Schemas, source grounding, artifact
hashes, the single-input Module 3.3 interface, exact layout-to-content
coverage, and the absence of SVG output. Negative probes verify that Module 2
rejects poster layout, Module 3.1/3.2 reject SVG fields, unknown content
sources fail, and an incomplete layout cannot pass.

Run the grounded Module 2 evaluation after producing three local Module 1
artifacts:

```bash
python tests/evaluate_module2.py \
  --case agent=/path/to/react/paper_representation.json \
  --case cv=/path/to/resnet/paper_representation.json \
  --case llm=/path/to/llama/paper_representation.json \
  --json-output evaluation/module2-evaluation-results.json \
  --markdown-output evaluation/module2-evaluation-report.md
```

This replays Agent-authored, source-grounded response snapshots through the
real Module 2 prompt/save/build/validate workflow. It does not call a model API.
The evaluator checks schema and cross-reference validity, Figure/Table
coverage, the independent visual-form/scientific-role/experiment-role
ontologies, the audience question and communication role, and whether Poster
Planning can resolve its inputs from `semantic_representation.json` alone. It
also verifies that Module 3 layout/rendering fields are rejected.

The tests generate PDFs at runtime and cover:

- digital and scanned PDFs;
- rotated arXiv-style headers;
- section hierarchy and stable IDs;
- two-column section reading order;
- embedded, vector, and text-plus-drawing figures;
- body-reference versus real-caption disambiguation;
- structured table extraction;
- positioned layout and cross-artifact fusion;
- cross-PDF fusion rejection;
- Module 3.1 story-flow, cross-reference, visual-selection, and input-hash
  validation;
- Module 3.2 content grounding, section boundaries, visual captions, numeric
  traceability, and both input hashes;
- Module 3.3 layout-family constraints, exact section allocation, reading
  order, visual/caption linkage, relative sizing, single-content-input
  provenance resolution, and upstream hashes;
- Agent/ReAct, CV/ResNet, and LLM/LLaMA Module 3 integration contracts;
- one-command build and full schema/asset validation.

Release review also uses temporary, uncommitted copies of three public paper
styles: an LLM paper (LLaMA), a CV paper (ResNet), and an Agent paper (ReAct).
The PDFs are not redistributed in this repository.

## Backend extension

Text parsing depends on the `PDFBackend` contract in
`scripts/paper2poster_parser/backends/base.py`. A Marker or GROBID adapter
should:

1. implement `PDFBackend.extract()`;
2. return the shared `RawDocument`, `RawPage`, and `TextBlock` models;
3. preserve zero-based pages and PDF-point bboxes;
4. register its factory in
   `scripts/paper2poster_parser/backends/__init__.py`.

Keep external backends optional. The default Skill must remain usable with
PyMuPDF alone and must not require an LLM API.

## Known limitations

- Scanned PDFs require a future local OCR backend.
- Reading-order logic targets common one- and two-column academic layouts, not
  arbitrary magazine layouts.
- Mathematical notation, ligatures, and custom font encodings can produce
  imperfect text. Corrupted blocks are dropped and reported.
- Figures without detectable captions remain debug evidence and are not
  promoted.
- Highly irregular, merged-cell, rotated, or non-numeric borderless tables may
  be omitted or have fragmented cells.
- Caption text can include adjacent prose when the PDF encodes both as one text
  block.
- Equation, citation, bibliography-entry, and provenance-span schemas are
  future extensions.

## Open-source release notes

This repository does not yet contain a project `LICENSE`. Maintainers must
choose and add one before publishing the Skill as open source.

PyMuPDF/MuPDF is offered under AGPL and commercial licensing terms. Review the
official PyMuPDF licensing documentation and make sure the selected project
license and distribution model are compatible before release.
