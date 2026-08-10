# Paper2Poster: grounded paper understanding, poster planning, and templates

Paper2Poster Module 1 converts a local research-paper PDF into structured text,
reusable figure and table crops, positioned page elements, and a validated
`paper_representation.json`. Module 2 guides the Agent running this Skill
through paper understanding and produces a validated
`semantic_representation.json`. Module 3.1 guides the Agent through Poster
Narrative Planning and produces `poster_narrative.json`. Module 3.2 turns that
narrative into concise, source-grounded `poster_content.json`; its
deterministic builder also injects a paper-level `poster_identity` copied from
immutable semantic metadata for the template Header. Module 3.3
organizes that content into an abstract layout specification and produces
`poster_spec.json`. A deterministic Module 3 asset-handoff builder then copies
metadata for only those selected Figure/Table sources into
`poster_assets.json`; these fields are never Agent-authored. Module 4.1 loads
and validates developer-provided rendering templates as immutable Python
objects. Module 4.2 deterministically converts the specification and selected
template into renderable geometry in
`layout.json`. Module 4.3 preserves the final copy while selecting typography,
measuring Unicode text, wrapping lines, and reporting overflow in
`text_layout.json`. Module 4.4 is the formal template-aware SVG Renderer: it
renders `TitleBlock`, `AuthorBlock`, `AffiliationBlock`, and optional
`LogoBlock` components from `poster_identity`, resolves and embeds verified
selected assets, renders immutable section text and template topology, then
writes `poster.svg`, `render_manifest.json`, `render_report.json`, and
`preview.png`. Module 4.5 also exposes standalone
immutable-SVG preview export with `preview_manifest.json`.
Module 5 V1 prepares a hash-locked inspection context for the Codex Agent,
validates its structured visual evaluation, and writes `visual_critique.json`
plus `visual_critique_validation_report.json` without changing the poster.

Modules 1–4 and the formal Module 5 Visual Critic do not call an LLM or visual
model. Python handles deterministic PDF work,
prompt/context preparation, Agent-response validation, and artifact assembly.
The Agent running this Skill is responsible for semantic and narrative
reasoning and final poster copy. Module 3.1 does not generate copy, while
Module 3.2 does not generate layout. Module 3.3 plans relative spatial
organization but does not calculate coordinates, choose fonts, draw, or
generate SVG. Module 4.1 only loads, validates, and exposes templates. Module
4.2 is the first stage that calculates coordinates. Module 4.3 is the first
stage that measures and wraps section content. Module 4.4 applies fixed
design-system roles within the template's existing Header band, draws only
from validated contracts, and performs complete deterministic validation.
Module 4.5
rasterizes the unchanged SVG without making layout, typography, component, or
visual-quality decisions. Module 5 V1 only prepares, saves, hashes, and
validates; visual reasoning is performed by the Codex Agent running this
Skill. Experimental Module 5 V0 may send the accepted full high-resolution
preview and locked narrative/hierarchy context only through an eligible
generative visual-design provider. It returns three non-authoritative
full-poster design references and stops for human selection. Generated copy and
scientific graphics are never read back as content. Legacy neutral bases,
masks, and exact overlays remain optional validation tools, and deterministic
local style providers are explicitly classified as baselines. Module 5 never
edits the final SVG or Module 1–4 artifacts.

## Requirements

- Python 3.10 or newer
- PyMuPDF
- jsonschema
- CairoSVG and its native Cairo library

Install:

```bash
python -m pip install -r requirements.txt
```

No LLM API key, external service, model download, or network connection is
required at runtime. The default experimental Visual Style Provider is local
and deterministic; an optional command provider may use environment-owned
credentials without serializing them.

CairoSVG is the preview backend. Install the platform Cairo library before
installing Python requirements when it is not already present (for example,
`brew install cairo` on macOS or the distribution's Cairo package on Linux).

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
Module 3 deterministic visual asset handoff
poster_spec.json + provenance-linked semantics → poster_assets.json
    ↓
Module 4.1 — Template loading and validation
template.json → Template object
    ↓
Module 4.2 — Deterministic Layout Engine
poster_spec.json + poster_content.json + poster_assets.json + Template object
    → layout.json
    ↓
Module 4.3 — Deterministic Typography Engine
layout.json + poster_content.json → text_layout.json
    ↓
Mandatory Layout/Typography feasibility gate
text_layout_validation_report.json.valid must be true
    ↓
Module 4.4 — Formal Template-aware SVG Renderer and Validation
template.json + layout.json + text_layout.json
    + poster_content.json + poster_assets.json
    → poster.svg + render_manifest.json + render_report.json
    ↓
Module 4.5 — Deterministic SVG Preview Renderer
poster.svg → preview.png + preview_manifest.json
    ↓
Module 5 V1 — Visual Critic
validated preview/render bundle → visual_critique.json
    + visual_critique_validation_report.json
    ↓
Experimental Module 5 V0 — Full-poster Visual Design Exploration
accepted high-resolution preview + locked design context
    → refined_academic + editorial_scientific + modern_conference mockups
    → human selection (stop)
```

The modules communicate only through validated JSON contracts:

- Module 1 never performs semantic interpretation.
- Module 2 never reparses the PDF and never generates a poster.
- Module 3.1 and Module 3.2 use `semantic_representation.json` as their only
  paper-content source.
- Module 3.2 keeps `poster_identity` outside the Agent response and copies the
  source title and ordered author strings byte-for-byte. Missing affiliations
  remain empty and produce a degradation warning.
- Module 3.3 takes final Module 3.2 content as its only explicit input,
  resolves the linked Module 3.1 narrative from validated provenance, and
  does not reinterpret the paper.
- The deterministic asset builder takes the completed `poster_spec.json`,
  follows its validated local provenance to `semantic_representation.json`,
  and copies asset metadata only for the final `visual_elements` IDs. It makes
  no selection, content, layout, crop, or rendering decision.
- Module 4.1 loads only developer-provided templates and selects them by the
  `layout_type` already chosen by Module 3.3.
- Module 4.2 calculates geometry without rereading the paper, rewriting
  content, or changing selected visuals.
- Module 4.3 preserves every source string and fixed text region while
  producing design-system typography, line wrapping, text geometry, and a
  mandatory pass/fail pre-render feasibility report.
- Module 4.4 consumes template topology and immutable render inputs, embeds
  only hash-verified selected assets/logos, renders and audits immutable Header
  identity, and checks geometry, fonts, coverage, occupancy, composition,
  overlap, and text overflow without a browser or visual model.
- Module 4.5 converts the immutable SVG to PNG at an explicit DPI, validates
  the PNG, and records hashes, dimensions, backend, timestamp, and warnings.
- Module 5 hash-locks a passing full-render bundle, lets the local Codex Agent
  evaluate only visible presentation, and rejects unknown references,
  uncontrolled routes/actions, content invention, and direct markup or
  coordinate patches.
- This repository implements Module 3.1 narrative planning, Module 3.2 content
  generation, Module 3.3 layout planning, Module 4.1 template loading, and
  Module 4.2 geometry layout, Module 4.3 typography layout, Module 4.4 formal
  SVG rendering and validation, Module 4.5 preview export, and Module 5 V1
  structured visual critique.

### Input routing

| Supplied input | Start at | Result |
| --- | --- | --- |
| `paper.pdf` | Module 1 | Parse first; continue to Module 2 only when semantic understanding or poster planning is requested |
| `paper_representation.json` | Module 2 | Validate and build `semantic_representation.json` without rerunning PDF parsing |
| `semantic_representation.json` | Module 3.1 | Validate and build `poster_narrative.json` without rerunning Module 1 or Module 2 |
| `poster_narrative.json` plus matching semantics | Module 3.2 | Validate both and build `poster_content.json` without regenerating upstream artifacts |
| `poster_content.json` | Module 3.3 | Resolve and verify its linked narrative, then build `poster_spec.json` and its deterministic `poster_assets.json` companion without rewriting content |
| `poster_spec.json` | Module 3 asset handoff | Resolve its validated local hash chain and rebuild `poster_assets.json` without asking an Agent |
| Developer-provided `template.json` | Module 4.1 | Validate and return an immutable `Template` object without generating a template or geometry |
| `poster_spec.json` | Module 4.2 | Select its matching developer template and produce validated `layout.json` geometry |
| Matching `layout.json` and `poster_content.json` | Module 4.3 | Produce validated `text_layout.json` without rewriting content or changing fixed regions |
| Matching template, layout, text layout, content, and asset registry | Module 4.4 | Produce verified `poster.svg`, `render_manifest.json`, `render_report.json`, and `preview.png` without rewriting content or reselecting assets |
| `poster.svg` plus matching `layout.json` | Module 4.4 validator compatibility mode | Produce deterministic geometry-only `render_report.json` without changing either input |
| `poster.svg` | Module 4.5 | Produce `preview.png` and `preview_manifest.json` without changing or visually evaluating the SVG |
| Matching passing full-render bundle plus `preview.png` | Module 5 | Prepare a local Agent prompt, then save a structured visual critique without modifying any source artifact |

### Module inputs and outputs

| Module | Input | Primary output | Supporting output |
| --- | --- | --- | --- |
| Module 1 | Local research-paper PDF | `paper_representation.json` | `figures/`, `tables/`, `validation_report.json`, deterministic intermediate/debug files |
| Module 2 | Validated `paper_representation.json` plus its local Figure/Table assets | `semantic_representation.json` | `semantic_validation_report.json`, `semantic_intermediate/` prompts, contexts, and Agent responses |
| Module 3.1 | Validated `semantic_representation.json` only | `poster_narrative.json` | `poster_narrative_validation_report.json`, `poster_intermediate/` prompts, contexts, and Agent response |
| Module 3.2 | Matching validated `poster_narrative.json` and `semantic_representation.json` | `poster_content.json` with deterministic `poster_identity` | `poster_content_validation_report.json`, `poster_intermediate/` prompts, context, and Agent response |
| Module 3.3 | Validated `poster_content.json`; narrative resolved from its provenance | `poster_spec.json` | `poster_spec_validation_report.json`, `poster_intermediate/` prompt, context, and Agent response |
| Module 3 asset handoff | Validated `poster_spec.json`; content and semantics resolved from provenance | `poster_assets.json` | `poster_assets_validation_report.json`; exact selected Figure/Table metadata copied by code |
| Module 4.1 | Developer-provided `template.json`; optional Module 3 `layout_type` for selection | In-memory immutable `Template` | Draft 2020-12 Schema validation and semantic consistency checks |
| Module 4.2 | Validated `poster_spec.json` and matching developer Template | `layout.json` | `layout_validation_report.json` with bounds, overlap, template-rule, and overflow checks |
| Module 4.3 | Matching validated `layout.json` and `poster_content.json` | `text_layout.json` | `text_layout_validation_report.json` with design-system font floors, composition-aware measure, text integrity, joint geometry feasibility, and occupancy checks |
| Module 4.4 | Matching `template.json`, `layout.json`, `text_layout.json`, `poster_content.json`, and `poster_assets.json` | `poster.svg`, `render_manifest.json`, `render_report.json`, `preview.png` | Template-aware rendering, verified asset embedding, immutable text rendering, and complete deterministic render validation |
| Module 4.5 | Existing `poster.svg` | `preview.png`, `preview_manifest.json` | CairoSVG rasterization, PNG integrity checks, and an export manifest |
| Module 5 V1 | `preview.png`, `poster_spec.json`, `poster_content.json`, `layout.json`, `text_layout.json`, `render_manifest.json`, and passing full `render_report.json` | `visual_critique.json` | `visual_critique_validation_report.json`, hash-locked context/prompt, and checked Agent response |

`document_id` remains unchanged across Modules 1, 2, 3.1, 3.2, 3.3, the
asset handoff, 4.2,
4.3, 4.4, and Module 5. No module overwrites an upstream artifact.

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
- `poster_assets.json` must contain exactly the ordered visual source IDs from
  `poster_spec.json`; every path, media type, hash, width, and height must equal
  the corresponding immutable Module 2 source payload.
- Modules 1 through 3 never create SVG. Module 4.1 also never calculates
  geometry. Module 4.2 calculates only geometry; Module 4.3 measures and wraps
  text; Module 4.4 alone emits the formal SVG from validated immutable
  contracts; Module 4.5 only rasterizes that SVG.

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
source-grounded section titles plus complementary role-specific content
blocks in `poster_content.json`.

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

### Example 6: Load a developer-provided template

Load one explicit template:

```python
from module4.template_loader import load_template

template = load_template("module4/templates/template.example.json")
```

Or select exactly one template using the `layout_type` already present in
`poster_spec.json`:

```python
from module4.template_loader import load_template_for_layout

template = load_template_for_layout("three_column")
```

Selection reads only `compatibility.layout_type`. It fails when no template or
more than one template supports the requested layout type.

### Example 7: Calculate layout geometry

Provide the four matching immutable inputs:

```bash
python module4/layout_engine.py \
  paper2poster-output/poster_spec.json \
  paper2poster-output/poster_content.json \
  paper2poster-output/poster_assets.json \
  module4/templates/three_column/template.json
```

The command validates the complete document/hash/selection chain, then writes
`layout.json` and `layout_validation_report.json` next to the spec.

### Example 8: Calculate typography

Provide matching geometry and final content:

```bash
python module4/typography_engine.py \
  paper2poster-output/layout.json \
  paper2poster-output/poster_content.json
```

The command writes `text_layout.json` and
`text_layout_validation_report.json` next to `layout.json`. Overflow is a
warning in the output artifact, not permission to modify the text.

### Example 9: Render and validate the poster

```bash
python module4/svg_renderer.py \
  module4/templates/three_column/template.json \
  paper2poster-output/layout.json \
  paper2poster-output/text_layout.json \
  paper2poster-output/poster_content.json \
  paper2poster-output/poster_assets.json
```

The command writes `poster.svg`, `render_manifest.json`,
`render_report.json`, and `preview.png`. It fails when any selected asset,
input hash, template rule, font floor, coverage rule, or geometry check fails.

To validate an externally supplied SVG in geometry-only compatibility mode:

```bash
python module4/render_validator.py \
  paper2poster-output/poster.svg \
  paper2poster-output/layout.json
```

### Example 10: Export a PNG preview

```bash
python module4/svg_preview_renderer.py \
  paper2poster-output/poster.svg
```

The command writes `preview.png` and `preview_manifest.json` next to the SVG.
It defaults to 150 DPI; use `--dpi` and `--max-pixels` for an explicitly
approved larger export.

### Example 11: Prepare and save a Visual Critic response

Use `python -m module5.visual_critic prepare` with the seven required render
artifacts, let the Codex Agent inspect the locked local preview and author the
requested JSON, then use `python -m module5.visual_critic save` with the same
inputs. See `module5/README.md` for the complete commands, output tree,
reference rules, and independent validator.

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
`module3/schemas/poster-narrative.schema.json`. It selects one of six
paper-specific story archetypes, supports two to eight ordered narrative
beats, requires every beat and section to resolve to Module 2 IDs, and permits
`visual_story` to select only existing figures and tables.

`poster_narrative.json` contains internal planning language only:

- one grounded core message;
- one of `problem_solution`, `method_first`, `system_pipeline`,
  `benchmark_evidence`, `concept_explainer`, or `theory_argument`;
- a paper-specific sequence of two to eight narrative beats;
- semantic sections with narrative role, key question, importance, visual
  requirement, preferred composition, and explicit no-visual reason;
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
`title_source_ids`; every content block has `source_ids`, `claim_ids`, and
`evidence_ids`. Supported blocks are `section_lede`, `problem_statement`,
`bullet_list`, `method_steps`, `equation_callout`, `key_number`, `comparison`,
`result_highlight`, `figure_annotation`, `figure_caption`, and `takeaway`.
The builder-owned Header handoff has this shape:

```json
{
  "poster_identity": {
    "source_title": "Exact semantic metadata title",
    "display_title": "Exact semantic metadata title",
    "authors": [
      {
        "name": "Exact semantic metadata author string",
        "affiliation_ids": []
      }
    ],
    "affiliations": [],
    "logos": [],
    "source_refs": [
      "semantic_representation#/metadata/title",
      "semantic_representation#/metadata/authors"
    ]
  }
}
```

The current Module 2 contract does not provide affiliations, so the
deterministic builder emits an empty list and
`POSTER_IDENTITY_AFFILIATIONS_MISSING`; it does not parse an author line to
guess institutions or author-to-affiliation links.

The validator enforces:

- `source_title`, ordered author strings, and available affiliations exactly
  match immutable semantic metadata;
- default `display_title` exactly equals `source_title`;
- missing authors or affiliations remain empty and produce explicit warnings;
- `poster_identity` cannot appear in the Agent-authored response;
- the exact Module 3.1 section IDs and logical order;
- source/claim/evidence membership in the corresponding narrative section;
- exactly one caption for every Figure/Table selected by `visual_story`;
- a required visual for every section marked `required`;
- numeric tokens grounded in the referenced source, claim, or evidence;
- soft warnings for uniformly sparse content and essential/high sections that
  lack complementary grounded blocks;
- upstream document identity and artifact hashes;
- closed schemas that reject layout, typography, coordinates, and rendering
  fields.

The content is final visible copy plus immutable document identity for
downstream planning, but it contains no spatial regions, placement,
dimensions, fonts, color system, or SVG.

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

Build the immutable specification and validation report. By default this
command also builds `poster_assets.json` and
`poster_assets_validation_report.json`:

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

Validate the generated asset registry independently:

```bash
python module3/validate_poster_assets.py \
  paper2poster-output/poster_assets.json
```

The asset handoff can also be rebuilt directly without an Agent:

```bash
python module3/build_poster_assets.py \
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
- section-level `composition`, `visual_text_relation`, `target_visual_share`,
  `density_target`, `allow_span`, and complete semantic `content_order`;
- every Module 3.1 visual selection appears exactly once and links to its
  Module 3.2 caption block;
- relative visual size levels (`small`, `medium`, `large`, or `hero`) and at
  most one hero visual;
- exact upstream document identity and content/narrative hashes;
- safe automatic narrative resolution from `poster_content.json` provenance;
- a closed schema that rejects coordinates, font instructions, copied content,
  and SVG.

`poster_spec.json`, `poster_content.json`, and `poster_assets.json` form the
Module 3 → Module 4 handoff. The spec contains Agent-selected abstract
organization, content contains immutable Header identity plus visible section
copy, and assets contain only deterministic selected Figure/Table metadata.
Module 4.2 consumes all three artifacts plus the Template. Later rendering
stages read visible text and Header identity from `poster_content.json`;
Module 3.3 and `layout.json` never duplicate that text.

`poster_narrative.json` and `poster_spec.json` remain schema version `2.0.0`.
The required paper-level Header contract upgrades `poster_content.json` to
`3.0.0`. This is intentionally breaking: regenerate Module 3.2, Module 3.3,
the asset registry, layout, typography, and render outputs; do not relabel a
v2 content payload or reuse its stale hashes.

## Module 4.1: Template System

The Template System is the first implementation step of Poster Rendering. It
does not create visual templates. Developers place pre-authored JSON files in
`module4/templates/` or pass an explicit template path.

The formal Draft 2020-12 contract is
`module4/schemas/template.schema.json`. Template schema version `3.0.0`
defines:

- Canvas width, height, unit, and orientation;
- Compatibility with one `poster_spec` schema version and one `layout_type`;
- A topology kind, reading axis, connector policy, span routes, ordered bands,
  and relative split weights;
- Regions with role, track weight, accepted Module 3 positions, flow,
  component permissions, supported compositions, allowed spans, node kinds,
  emphasis, connector capability, and visual preferences;
- Four-sided page margin plus band, region, element, and section spacing;
- Minimum body/caption font sizes, maximum text measure, preferred visual
  aspect-ratio range, minimum effective image coverage, minimum focal visual
  area, and relative visual-size constraints;
- Template identity, version, descriptive metadata, and recommended usage.

All objects use closed schemas. Final `x`, `y`, `bbox`, `source_id`, scientific
section labels, paper text, SVG, and drawing commands are rejected. Font fields
are minimum readability constraints only, not per-element typography.

The public interface is:

```python
from module4.template_loader import (
    load_template,
    load_template_for_layout,
    load_templates,
    review_template,
    select_template,
    validate_template_data,
)
```

`load_template()` returns an immutable `Template` composed of Canvas, Band,
Region, Spacing, Compatibility, and Component Constraint value objects. The
Layout Engine can use `template.region(id)` or
`template.region_for_layout_position(position)` without receiving coordinates.
`review_template()` returns only normalized track ratios, topology,
capabilities, and constraints; it never calculates final geometry.

In addition to JSON Schema validation, the loader checks:

- canvas dimensions agree with portrait/landscape orientation;
- region and band IDs are unique;
- every Region belongs to exactly one Band and every Band reference resolves;
- accepted layout positions exactly and uniquely cover the declared
  `layout_type`;
- content Regions declare section limits and minimum extents;
- section composition and `allow_span` are supported by their mapped Region;
- span groups contain capable Regions from one macro Band;
- topology kind matches `layout_type`, and connector policy matches Region
  preferences;
- body/caption minimum sizes, text measure width, aspect-ratio range, image
  coverage, and focal-area constraints are internally consistent;
- visual size fractions strictly increase from `small` to `hero`;
- page margins leave positive canvas width and height.

The checked-in `module4/templates/template.example.json` is a schema example,
not an automatically designed or generated production template.

Production templates use the convention:

```text
module4/templates/
├── three_column/template.json
├── central_method/template.json
└── story_flow/template.json
```

Their macro skeletons are intentionally different:

- `three_column`: header + `28/44/28` column field + footer, with deterministic
  left-center and center-right two-column span routes;
- `central_method`: header + one three-region center stage
  (`24/52/24`) + a separate bottom evidence strip + footer;
- `story_flow`: header + a horizontal `28/44/28` start/middle/end path +
  footer, with connector-capable nodes and distinct standard/visual/evidence
  node support.

## Module 4.2: Layout Engine

The Layout Engine is the first stage to create poster geometry. It consumes
four matching immutable inputs:

```bash
python module4/layout_engine.py \
  poster_spec.json \
  poster_content.json \
  poster_assets.json \
  module4/templates/three_column/template.json
```

The formal output contract is
`module4/schemas/layout.schema.json` (version `2.0.0`).

The engine performs these deterministic stages:

1. Inset the canvas by the template page margin.
2. Allocate ordered Bands and Regions using declared axes, weights, and gaps.
3. Validate content-section/block coverage and the exact selected-asset
   registry, including native dimensions and aspect ratios.
4. Resolve each Module 3 section position to a content Region and an eligible
   Template span group when a hero or multi-visual composition needs it.
5. Reject a section whose `composition` or `allow_span` is unsupported by its
   resolved Region.
6. Allocate content-capped sections using priority, `space_weight`,
   composition, density target, resolved span, reading order, and deterministic
   immutable-text estimates.
7. Resolve the six composition geometries and construct aspect-aware visual
   viewports from `poster_assets.json`.
8. Fit source images with `contain`, record fitted bboxes and effective
   coverage, and fail when hero focal-area or image-coverage constraints cannot
   be met.
9. Record section allocation/content-area/occupancy metrics and warn on
   obvious low occupancy.
10. Validate schema, bounds, sibling overlap, exact source coverage, and
    template rules.

The coordinate system has a top-left origin and uses the template canvas unit.
Every Region, section, visual element, and text region contains geometry.
Visual elements additionally contain `asset_ref`, `viewport_bbox`,
`fitted_bbox`, source/viewport aspect ratios, `fit_mode`, and effective
coverage. `layout.json` does not copy final poster text or captions.

Insufficient minimum space raises `LayoutOverflowError`. The engine never
truncates, drops, reorders, or moves content to another semantic position to
force a fit. It never modifies any input, reselects a Figure/Table, calls an
LLM API, performs final typography, draws, creates HTML/CSS, or emits SVG.

## Module 4.3: Typography Engine

The Typography Engine consumes the fixed geometry and final poster copy:

```bash
python module4/typography_engine.py \
  layout.json poster_content.json
```

It writes `text_layout.json` and
`text_layout_validation_report.json`. The closed Draft 2020-12 contract is
`module4/schemas/text-layout.schema.json`; the generated example is
`module4/examples/text_layout.example.json`.

The engine:

- maps each section title and non-caption Module 3.2 content role to the
  section's existing `section_body` region;
- maps each `figure_caption` to its existing region through
  `visual_source_id`;
- selects Noto Sans/CJK family labels while sourcing every font size from the
  code design system: poster title 80/72pt default/minimum, section header
  36/32pt, body and bullet 24/24pt, and caption 18/18pt;
- uses composition-created text regions capped by the template
  `max_text_measure_width`, preventing full-width 1000mm line measures;
- estimates Unicode glyph widths without requiring an installed font;
- wraps at whitespace and, for unbroken/CJK text, at conservative grapheme
  boundaries without inserting hyphens;
- emits block and line `x`, `y`, `width`, and `height` in the layout unit,
  while font size and line height remain in points;
- runs a mandatory pre-SVG joint gate for minimum-font text capacity,
  visual-plus-caption capacity, complete section component fit, and low
  occupancy;
- marks output/report as failed and exits non-zero when fixed space is
  insufficient, with section/component/source identifiers in each error.

The original string remains in every text block's `text` field. The engine
never shrinks below a design-system minimum and does not truncate, summarize,
rewrite, delete, reorder, or move content. The formal Renderer must not run
unless `text_layout_validation_report.json.valid` is true. The engine also
does not draw, generate HTML/CSS, emit SVG, or call an LLM API. Measurement is
explicitly labeled `estimated`; exact glyph shaping
against packaged font files belongs to a later renderer integration.

## Module 4.4: Formal Template-aware SVG Renderer and Validation

Run:

```bash
python module4/svg_renderer.py \
  template.json layout.json text_layout.json \
  poster_content.json poster_assets.json
```

The Renderer publishes `poster.svg`, `render_manifest.json`,
`render_report.json`, and `preview.png`. It consumes only those five inputs and
never rereads the paper or semantic representation. It uses the selected
template topology, focal/emphasis/connector preferences, visual style,
section compositions/display roles, and caption placement so the three
templates retain distinct macro structures.

The Renderer reads the top-level `poster_identity` contract directly. It
renders the exact `display_title` as `TitleBlock`, preserves each author name
inside `AuthorBlock`, renders available institutions in `AffiliationBlock`,
and optionally embeds hash-verified logos in `LogoBlock`. Empty author or
affiliation arrays omit only that block and remain visible as manifest
warnings; no replacement text is generated. Header text that cannot fit the
fixed Header band fails instead of being truncated.

Every selected `source_id` resolves through `poster_assets.json`. The path is
confined to the registry directory; file, registry, and layout hashes must
match before the image is embedded as a data URI. Missing or altered assets
fail the render. The manifest records every visual's source/path/hash,
viewport/fitted bboxes, fit mode, coverage, caption placement, and embed
status, every text block's content ID, font, line count, bbox, and overflow
status, and all four HeaderBlock states with their source hashes, exact values,
bboxes, font roles, asset hashes, and SVG IDs.

Renderer-managed SVG nodes use:

- `data-p2p-role="section|visual|text"`;
- `data-layout-id` matching the corresponding layout section ID, visual
  `source_id`, or text-region ID;
- `data-bbox-x`, `data-bbox-y`, `data-bbox-width`, and
  `data-bbox-height` in final layout canvas coordinates;
- optional `data-overflow="true|false"` for text.

Full validation checks well-formed safe SVG, namespace, viewBox/canvas,
unique IDs, managed-element bounds, visual/text overlap, exact visual and
text-region coverage, embedded payload and source hashes, font floors,
effective image coverage and focal area, section occupancy,
template-specific composition, exact visible Header text/identity hashes, and
text overflow. Section containers are
excluded from overlap checks because they intentionally contain child
elements. Remote image URLs fail and are never fetched.

For an already supplied SVG, geometry-only compatibility validation remains:

```bash
python module4/render_validator.py poster.svg layout.json
```

Supply `--template`, `--text-layout`, `--poster-content`, `--poster-assets`,
and `--render-manifest` together to run standalone full validation.

## Module 4.5: SVG Preview Renderer

The SVG Preview Renderer consumes an already generated `poster.svg`:

```bash
python module4/svg_preview_renderer.py poster.svg
```

It uses CairoSVG to write `preview.png` and the closed Draft 2020-12 manifest
`preview_manifest.json`. The manifest contract is
`module4/schemas/preview-manifest.schema.json`; an example is
`module4/examples/preview_manifest.example.json`.

The renderer preserves the SVG viewport aspect ratio and converts physical SVG
units at an explicit DPI. The default 150 DPI produces approximately
`7022x4967` pixels for an A0 landscape poster. It verifies the input hash,
PNG signature, decoded format, and dimensions, then atomically publishes the
PNG and manifest. Malformed or unsafe SVG, remote resources, invalid
dimensions, and configured size-limit violations fail deterministically
without leaving a partial output.

This stage does not modify the SVG, layout, text, fonts, or components. It does
not re-render components independently, evaluate visual quality, use a
browser, access the network, call an LLM API, or call a visual model. Font
availability remains part of the deterministic host rendering environment;
the renderer itself performs no font substitution or text rewriting.

## Experimental Module 4: Multi-template SVG Flow Backend

The formal JSON-template Module 4 above remains the default. An additive
experimental backend lives at
`module4/experimental/svg_flow_backend/`; it is not imported by, and does not
replace, the formal pipeline.

The experimental catalog contains four A0 landscape SVG/manifest pairs:

| Family | Template | Slot topology |
|---|---|---|
| central-hero | `react_flow_v1` | 3 columns, 7 flow Slots, central method Hero |
| method-heavy | `method_heavy_v1` | 3 unequal columns, 6 flow Slots, wide method Hero, two-visual result Slot |
| result-heavy | `result_heavy_v1` | 3 unequal columns, 6 flow Slots, wide result Hero, two-visual comparison Slot |
| story-flow | `story_flow_v1` | 3 start/middle/end columns, 6 flow Slots, two-visual opening Hero |

Every pair uses `template.svg` for initial geometry and visual styling and
`template_manifest.json` for semantic Slot constraints. Body surfaces are
opaque white so source-paper Figures and Tables blend cleanly. All title roles
are bold; Section titles are centered. Slot height is content-measured and
reflowed without reducing body/caption fonts below the template policy.

Template selection is an experimental Module 3 prepare/save boundary:

```bash
python -m module4.experimental.svg_flow_backend.template_selection prepare \
  --poster-narrative poster_narrative.json \
  --poster-content poster_content.json \
  --poster-spec poster_spec.json \
  --poster-assets poster_assets.json \
  --workspace svg-flow-workspace
```

Codex chooses one catalog entry using the prepared semantic context and
deterministic candidate scores. The response may contain no geometry, SVG, or
rewritten paper content. Run `template_selection save` with the same inputs to
validate and persist `template_selection.json`.

After the existing Slot Assignment and bounded Content Fitting prepare/save
steps, Python alone performs Flow, Typography, SVG population, full
validation, preview rendering, and deterministic baseline comparison:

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

The current ReAct, ResNet, and LLaMA comparisons are under
`evaluation/svg-flow-multitemplate/`. They retain all selected visuals and
Module 3 content, use no compression in the checked-in pilot responses, and
pass the experimental 21-check full renderer. These results are evaluation
evidence only: human review of hierarchy, whitespace, balance, and Figure
legibility is still required before considering a default-backend change.

### Flow-rich Content Profile (experimental, layout-feasibility only)

The additive Flow-rich profile enriches Module 3 without upgrading artifacts
in place. Formal `poster_narrative.json` v2, `poster_content.json` v3,
`poster_spec.json` v2, and `poster_assets.json` v1 remain untouched. The new
chain uses `.flow.json` filenames: Narrative v3, Content v4, Spec v2, and
Assets v1. It then creates Template Selection v1.1, Slot Assignment v3,
Fitted Content v2, and Flow Layout v1.1 artifacts.

Flow-rich Content separates the display primitive (`type`) from eight semantic
roles: `paper_overview`, `core_contribution`, `why_it_works`,
`design_rationale`, `evidence_interpretation`, `practical_implication`,
`limitation`, and `takeaway`. Every Block retains source/claim/evidence/
contribution references and semantic-field lineage. Unsupported roles are
declared as omissions; target word counts are advisory and never justify
filler.

The v2 A0 SVG templates coexist with the renderable v1 pilot templates:

| Family | Flow-rich template | Main topology |
|---|---|---|
| central-hero | `central_hero_v2` | overview + closing / method Hero + analysis / evidence + closing |
| method-heavy | `method_heavy_v2` | overview + limitation / method Hero + analysis / evidence + takeaway |
| result-heavy | `result_heavy_v2` | overview + compact method / result Hero + evidence / comparison + closing |
| story-flow | `story_flow_v2` | overview + opening / method + analysis / results + closing |

Each `template_manifest.json` is schema v1.5 and defines role compatibility,
`required`/`optional`/`if_grounded` policy, and empty-Slot collapse. Empty
optional Slots have zero height and do not leave blank cards. The SVG still
owns initial A0 geometry and surfaces; `flow_layout.json` owns final geometry.

Run the Narrative prepare/save/build handoff first (repeat the same pattern for
Content and Layout):

```bash
python -m module3.flow_rich.narrative prepare \
  semantic_representation.json --workspace flow-rich-workspace
python -m module3.flow_rich.narrative save \
  semantic_representation.json --workspace flow-rich-workspace \
  --response agent-poster-narrative-flow.json
python -m module3.flow_rich.narrative build \
  semantic_representation.json --workspace flow-rich-workspace

python -m module3.flow_rich.content prepare \
  poster_narrative.flow.json semantic_representation.json \
  --workspace flow-rich-workspace
python -m module3.flow_rich.layout prepare \
  poster_content.flow.json --workspace flow-rich-workspace
```

After building `poster_spec.flow.json` and `poster_assets.flow.json`, prepare
the three Agent boundaries with
`python -m module4.experimental.svg_flow_backend.rich_pipeline` using
`selection-prepare`, `assignment-prepare`, and `fitting-prepare`. Match each
with its `*-save` command, then run deterministic reflow:

```bash
python -m module4.experimental.svg_flow_backend.rich_pipeline reflow \
  --poster-narrative poster_narrative.flow.json \
  --poster-content poster_content.flow.json \
  --poster-spec poster_spec.flow.json \
  --poster-assets poster_assets.flow.json \
  --template-selection template_selection.flow.json \
  --slot-assignment slot_assignment.flow.json \
  --fitted-round-1 fitted_poster_content.flow.json \
  --output-dir flow-rich-reflow
```

At most two fitting/reflow rounds are accepted. An infeasible first round asks
for one bounded refit; an infeasible second round returns
`template_switch_required`. This implementation intentionally stops at Flow
Layout feasibility: it does not create text layout, SVG, PNG, a Router, or a
refinement loop. Checked-in grounded regressions live under
`evaluation/flow-rich-profile/` for ReAct, ResNet, and LLaMA.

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

Run only the Module 4 Template System tests:

```bash
python -m unittest tests.test_module4_template_loader -v
```

Run all Module 4 tests:

```bash
python -m unittest \
  tests.test_module4_template_loader \
  tests.test_module4_layout_engine \
  tests.test_module4_typography_engine \
  tests.test_module4_render_validator \
  tests.test_module4_svg_renderer \
  tests.test_module4_svg_preview_renderer -v
```

Run Module 5 boundary, integration, and three-paper regression tests:

```bash
python -m unittest tests.test_module5_visual_critic -v
```

The offline matrix uses reduced, source-grounded fixtures representing three
paper styles:

- Agent: ReAct;
- CV: ResNet;
- LLM: LLaMA.

Each fixture completes Module 3.1 → 3.2 → 3.3 and exercises a different layout
family, story archetype, narrative order, and visual count. ReAct uses
`system_pipeline` with three visuals, ResNet uses `method_first` with four,
and LLaMA uses `benchmark_evidence` with two. The tests validate all three JSON
Schemas, source grounding, artifact hashes, the single-input Module 3.3
interface, exact layout-to-content coverage, and the absence of SVG output.
Negative probes verify that Module 2 rejects poster layout, Module 3.1/3.2
reject SVG fields, unknown content sources fail, and an incomplete layout
cannot pass.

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
- Module 3.1 archetype, variable story-flow, cross-reference,
  visual-requirement, visual-selection, and input-hash validation;
- Module 3.2 content-role grounding, complementary-block warnings, section
  boundaries, visual captions, numeric traceability, both input hashes,
  deterministic paper identity copying, missing-affiliation degradation, and
  rejection of Agent-authored or tampered Header identity;
- Module 3.3 layout-family constraints, exact section allocation, reading
  order, composition/content-order contracts, visual/caption linkage, relative
  sizing, single-content-input provenance resolution, and upstream hashes;
- Module 4 templates for three-column, central-method, and story-flow layouts;
- Module 4 region/section/visual/text geometry, bounds, overlap, template
  compatibility, visual size mapping, overflow detection, and input
  immutability;
- Module 4 typography selection, Unicode measurement, English/CJK wrapping,
  unbroken bullets, source-text integrity, line geometry, and text overflow;
- Module 4 template-aware SVG topology, selected-asset resolution and
  embedding, Title/Author/Affiliation/optional Logo HeaderBlocks, render
  manifest coverage, Header tamper detection, font-floor enforcement, full
  render validation, and three-paper regression artifacts;
- Module 4 deterministic SVG parsing, canvas/layout bounds, element overlap,
  missing image and render coverage checks, and rendered-text overflow;
- Module 4 CairoSVG preview export, invalid SVG failure, A0 dimensions,
  manifest validation, and visible rasterized image/text pixels;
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
- Module 5 V1's seven-artifact input contract hash-locks `preview.png` but
  does not consume `preview_manifest.json`, so it cannot independently prove
  PNG-to-SVG derivation.
- Module 5 V1 only evaluates and routes controlled recommendations. It does
  not implement a Revision Router or Refinement Loop.
- Equation, citation, bibliography-entry, and provenance-span schemas are
  future extensions.

## Open-source release notes

This repository does not yet contain a project `LICENSE`. Maintainers must
choose and add one before publishing the Skill as open source.

PyMuPDF/MuPDF is offered under AGPL and commercial licensing terms. Review the
official PyMuPDF licensing documentation and make sure the selected project
license and distribution model are compatible before release.
