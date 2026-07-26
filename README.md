# Paper2Poster: deterministic paper parsing

Paper2Poster Module 1 converts a local research-paper PDF into structured text,
reusable figure and table crops, positioned page elements, and a validated
`paper_representation.json`.

It does not call an LLM, summarize the paper, interpret claims, or design a
poster. Python handles deterministic PDF work; the Agent running this Skill is
responsible for later reasoning.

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

## Quick start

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
