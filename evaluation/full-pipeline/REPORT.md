# Paper2Poster formal Renderer regression

This evaluation rebuilds ReAct, ResNet, and LLaMA from their validated
semantics through Module 3.1, Module 3.2 content v3, Module 3.3, Layout Engine
2.1, Typography Engine 2.0, and the formal deterministic template-aware SVG
Renderer. The Renderer consumes only its five formal inputs and never reads
`semantic_representation.json`.

## Results

| Case | Template | Topology | Sections | Selected/embedded visuals | Text blocks | Header | Full render validation |
| --- | --- | --- | ---: | ---: | ---: | --- | --- |
| ReAct | `story_flow` | `horizontal_story_path` | 4 | 3 / 3 | 12 | Title + Author rendered | passed; 0 errors, 1 occupancy warning |
| ResNet | `central_method` | `focal_center` | 4 | 4 / 4 | 13 | Title + Author rendered | passed; 0 errors, 0 warnings |
| LLaMA | `three_column` | `asymmetric_columns` | 5 | 2 / 2 | 12 | Title + Author rendered | passed; 0 errors, 2 occupancy warnings |

Every full report passes SVG legality, canvas/bounds, overlap, image presence,
text overflow, font-size floors, effective image coverage, asset hashes,
section occupancy metadata, and template-specific composition. All selected
visuals are embedded data images whose payload hashes match
`poster_assets.json`. Header validation also confirms the exact visible title
and author strings, Header-band bounds, source-value hashes, manifest
coverage, and SVG IDs.

## Header handoff

All three `poster_content.json` artifacts use schema `3.0.0`.
`source_title` and `display_title` exactly equal
`semantic_representation.metadata.title`; each semantic author string is
copied unchanged into one `authors[*].name`. The Agent response contains no
`poster_identity`.

The available Module 2 metadata contains no structured affiliations for these
papers. The deterministic builder therefore emits `affiliations: []` and
`POSTER_IDENTITY_AFFILIATIONS_MISSING`. Each render manifest records
`TitleBlock=rendered`, `AuthorBlock=rendered`,
`AffiliationBlock=omitted_missing`, and `LogoBlock=omitted_missing`; no author,
institution, title, or author-to-affiliation relationship is inferred.

## Layout and render metrics

| Case | Hero source | Hero coverage | Hero focal-area ratio | Other visual coverage | Minimum body/bullet | Minimum caption |
| --- | --- | ---: | ---: | --- | ---: | ---: |
| ReAct | `fig-0001` | 1.000 | 0.374 | 1.000, 0.400 | 24pt | 18pt |
| ResNet | `fig-0002` | 1.000 | 0.477 | 0.754, 0.706, 1.000 | 24pt | 18pt |
| LLaMA | `fig-0002` | 1.000 | 0.394 | 0.847 | 24pt | 18pt |

All visuals use `contain`. No hero is below its template's effective-coverage
or focal-area threshold. Section occupancy is content-capped instead of
stretching sparse content to fill an entire macro region. ReAct section 2
(`0.141`) and LLaMA sections 3/4 (`0.255`, `0.219`) intentionally remain
warnings rather than readability-compromising expansion.

## Topology differentiation

- ReAct renders a horizontal story path with required connectors, emphasized
  story nodes, a focal middle node, visual nodes, and evidence nodes.
- ResNet renders a real center stage with left/right support rails, a focal
  hero center, dashed allowed connectors, and a bottom evidence strip.
- LLaMA renders an asymmetric 28/44/28 three-column field, a focal center
  column, open side-column surfaces, and no connectors.

The renderer validates every derived display role against the selected
template region's `supported_node_kinds`; it also carries composition,
visual-text relation, emphasis, display role, surface style, caption
placement, topology, and visual style as deterministic SVG metadata.

## Poster previews

### ReAct — Story Flow

[PNG](react/output/preview.png) ·
[SVG](react/output/poster.svg) ·
[layout](react/output/layout.json) ·
[render manifest](react/output/render_manifest.json) ·
[render report](react/output/render_report.json)

![ReAct poster preview](react/output/preview.png)

### ResNet — Central Method

[PNG](resnet/output/preview.png) ·
[SVG](resnet/output/poster.svg) ·
[layout](resnet/output/layout.json) ·
[render manifest](resnet/output/render_manifest.json) ·
[render report](resnet/output/render_report.json)

![ResNet poster preview](resnet/output/preview.png)

### LLaMA — Three Column

[PNG](llama/output/preview.png) ·
[SVG](llama/output/poster.svg) ·
[layout](llama/output/layout.json) ·
[render manifest](llama/output/render_manifest.json) ·
[render report](llama/output/render_report.json)

![LLaMA poster preview](llama/output/preview.png)

## Tests and boundaries

The offline repository suite passes: `120 tests`, `0 failures`.

Module 1 and Module 2 files were not modified. The formal renderer calls no
LLM, visual model, browser, or network service. Vision Critic is not
implemented.

## Remaining limitations

- Current Module 2 metadata does not expose structured affiliations for these
  three inputs, so their AffiliationBlocks are correctly omitted with
  warnings. Supplying affiliations requires an immutable upstream metadata
  contract, not Renderer inference.
- Low occupancy remains visible for the three sparse sections listed above.
  Fixing their content density belongs to Module 3, or their allocation policy
  to Layout Engine—not the Renderer.
- CairoSVG uses the deterministic host font environment; packaged font files
  and exact shaping are still not integrated.

## Evaluation inputs

- ReAct: <https://arxiv.org/abs/2210.03629>
- ResNet: <https://arxiv.org/abs/1512.03385>
- LLaMA: <https://arxiv.org/abs/2302.13971>
