---
name: paper2poster
description: Parse research-paper PDFs into a structured paper_representation.json containing metadata, hierarchical text, figures, tables, positioned page elements, page structure, cross-artifact links, and explainable confidence values. Use when an Agent needs deterministic local text, visual, layout, or information-fusion extraction for a paper-to-poster workflow. Do not summarize, interpret, or design a poster.
---

# Paper2Poster

Parse a research paper PDF into grounded text structure and reusable visual
assets. Keep all LLM reasoning outside the Python tools.

## Workflow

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

## Rules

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

Read `README.md` for installation, CLI options, output fields, limitations, and
the backend extension interface.
