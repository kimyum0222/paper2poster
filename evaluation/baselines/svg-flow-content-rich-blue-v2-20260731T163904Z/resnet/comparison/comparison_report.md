# RESNET sparse vs Content-rich SVG Flow

This report compares deterministic measurements and visible artifact differences. It does not claim that either poster is more beautiful.

## Input identity

- Same document identity: `True`
- Same selected Visual set: `True`
- Same header identity: `True`
- The Module 3 content hashes intentionally differ: the right poster uses the Flow-rich profile, while the left poster is the frozen sparse SVG Flow baseline.

## Deterministic metrics

| Metric | Sparse | Content-rich |
|---|---:|---:|
| Sections | 4 | 4 |
| Body Blocks | 4 | 8 |
| Captions | 4 | 4 |
| Annotations | 1 | 0 |
| Body words | 52 | 320 |
| Caption words | 49 | 55 |
| Content roles | 0 | 8 |
| Visuals | 4 | 4 |
| Visual area | 220121.8822 | 282973.9872 |
| Hero focal ratio | 0.65178 | 0.49529 |
| Effective image coverage | 0.88795 | 1.0 |
| Panel ineffective whitespace | 0.240041 | 0.141684 |
| Canvas whitespace | 0.57546 | 0.2887 |
| Minimum font (pt) | 28.0 | 28.0 |
| Overflow | 0 | 0 |
| Full Validation | True | True |

Word growth is reported only as a quantity; it is not treated as a quality score.

## Content roles and fitting

- Sparse role metadata: `not represented by the legacy schema`
- Content-rich roles: `core_contribution, design_rationale, evidence_interpretation, limitation, paper_overview, practical_implication, takeaway, why_it_works`
- Overview facets: `{"approach": "Residual learning reframes each stack as a learned change around an identity path.", "finding_or_impact": "Controlled plain-versus-residual comparisons show that this parameterization eases optimization, while deeper residual models improve recognition under the paper's evaluated architectures and datasets.", "problem": "Simply stacking more layers can increase training error even when overfitting is not the explanation."}`
- Required primary claim coverage: `1.0`
- Required evidence coverage: `1.0`
- Grounded Block ratio: `1.0`
- Fitting rounds: `1`
- Fitting compression ratio: `0.0`
- Omitted roles: `[]`

## Section words, deduplication, and geometry

- Sparse per-Section words: `{"poster-sec-001": {"body_block_count": 1, "body_word_count": 13, "caption_count": 1, "caption_word_count": 14, "title": "Identity Shortcuts"}, "poster-sec-002": {"body_block_count": 1, "body_word_count": 14, "caption_count": 1, "caption_word_count": 13, "title": "Depth Creates Degradation"}, "poster-sec-003": {"body_block_count": 1, "body_word_count": 14, "caption_count": 0, "caption_word_count": 0, "title": "Learn the Residual"}, "poster-sec-004": {"body_block_count": 1, "body_word_count": 11, "caption_count": 2, "caption_word_count": 22, "title": "Depth Becomes an Advantage"}}`
- Content-rich per-Section words: `{"poster-sec-001": {"body_block_count": 1, "body_word_count": 50, "caption_count": 0, "caption_word_count": 0, "title": "Residual Learning at a Glance"}, "poster-sec-002": {"body_block_count": 3, "body_word_count": 122, "caption_count": 1, "caption_word_count": 14, "title": "Learn the Residual"}, "poster-sec-003": {"body_block_count": 1, "body_word_count": 51, "caption_count": 2, "caption_word_count": 27, "title": "Evidence: Optimization and Accuracy"}, "poster-sec-004": {"body_block_count": 3, "body_word_count": 97, "caption_count": 1, "caption_word_count": 14, "title": "Transfer, Scope, Takeaway"}}`
- Sparse deduplication: `{"duplicate_primary_intent_count": 0, "exact_duplicate_text_count": 0, "high_similarity_warning_count": 0, "primary_intent_metadata_available": false}`
- Content-rich deduplication: `{"duplicate_primary_intent_count": 0, "exact_duplicate_text_count": 0, "high_similarity_warning_count": 0, "primary_intent_metadata_available": true}`
- Sparse Slot heights: `{"context-slot": 73.4933, "method-hero-slot": 410.0105, "problem-slot": 226.0104, "result-grid-slot": 419.0843}`
- Content-rich Slot heights: `{"evidence-interpretation-slot": 647.9419, "limitation-slot": 496.1064, "method-hero-slot": 582.7155, "overview-slot": 187.2853}`
- Content-rich Figure geometry: `{"fig-0001": {"area": 37182.4042, "effective_coverage_ratio": 1.0, "height": 118.4153, "readable": true, "width": 314.0}, "fig-0002": {"area": 141420.4122, "effective_coverage_ratio": 1.0, "height": 298.3553, "readable": true, "width": 474.0}, "fig-0004": {"area": 30287.3514, "effective_coverage_ratio": 1.0, "height": 103.3698, "readable": true, "width": 293.0}, "tbl-0003": {"area": 74083.8194, "effective_coverage_ratio": 1.0, "height": 252.8458, "readable": true, "width": 293.0}}`
- Column overflow: `{"center-flow": 0.0, "left-flow": 0.0, "right-flow": 0.0}`
- Runtime template adjustments: `[{"after": "24 mm bars; 27 mm for the Hero Slot", "before": "absent in v2 source SVG", "field": "template.svg.assigned_flow_slot_title_bars", "reason": "The renderer's fixed white section-title text requires the blue title surface represented by the template style. Only assigned runtime Slots receive a bar, so collapsed optional Slots stay invisible."}, {"after": 88, "before": 72, "field": "typography.header_author_max_size_pt", "reason": "The one-line title and one-line author list filled only 55.55% of the anchored Header at the selected template's 72 pt cap; the existing deterministic author-size search needs an 88 pt upper bound to satisfy the unchanged 60% vertical-fill constraint."}, {"after": [{"after": 43.9627, "before": 24.0, "slot_id": "evidence-interpretation-slot"}], "before": "single-line bar height", "field": "template.svg.wrapped_section_title_bar_heights", "reason": "A wrapped Section title must remain fully inside its blue surface; text content, font size, and layout bbox are unchanged."}]`

## Validation and differences requiring human review

- Rich Narrative / Content / grounding / dedup / assignment / fitting / layout / typography / full render: `True`
- Sparse full render remains valid: `True`
- Content validator advisory warnings: `[{"code": "SPARSE_HIGH_IMPORTANCE_SECTION", "message": "poster-sec-001 should use multiple complementary grounded block types when sources support them", "path": "$.sections[0].content_blocks", "source_ids": ["sec-0001-p0001", "sec-0002-p0020", "sec-0002-p0030", "sec-0002-p0032"]}, {"code": "UNNECESSARY_INSUFFICIENT_STATUS", "message": "block meets the advisory minimum", "path": "$.sections[3].content_blocks[2].budget_status", "source_ids": ["sec-0001-p0002", "sec-0011-p0052", "fig-0001"]}]`
- Inspect whether the added explanation is appropriately concise and whether semantic emphasis matches the paper.
- Inspect Figure legibility at physical A0 viewing distance, especially tables and wide figures.
- Inspect title/author balance, column rhythm, panel whitespace, and whether the Hero remains the intended focal point.
- Metrics can expose overflow, area, coverage, font size, and whitespace; they cannot decide aesthetic quality.

## Artifact hashes

```json
{
  "content_rich_assignment": "13b710fadfb130863995caf4fd0c14f659d2e50733373c794d86ce44e76bde64",
  "content_rich_content": "f874a4559a2ad91c4fc64be8829464075026697742491207d60893d90ef0eee1",
  "content_rich_fitted_content": "a91a5570898e44dd98da5140d334460a087140576a9cddee05e2a0ad07786967",
  "content_rich_flow_layout_rendered": "2cae5f3d08b0b45d05193d833a668d797c26bae6e28bf2eeb9e0225db33c4ade",
  "content_rich_flow_layout_upstream": "d1bb9e0a9c3a44554dd96faadf333f5b29cd55576104b48ae304da746c6edab7",
  "content_rich_manifest": "c27949f5144557a4cf6cc597f36eb22f1d24f23c0cf4f8dba2876ad69869ec99",
  "content_rich_narrative": "e294cd1134d933a800ef21867f60d9187978f0593f5a435ece26a5c009d513b9",
  "content_rich_poster_svg": "fc1e297ca35ae3d7bb6354e1280388f68c390a7d13aa65addf1154fcd328df1e",
  "content_rich_preview": "b3294979b02445a5aa5eecd3e4c43a594847e36b3fcd83444206a564e8343d71",
  "content_rich_render_report": "6d280c5aeee20c33865cbf7700f198b23cdee4d63daa0772fee7c96f2a572931",
  "content_rich_text_layout": "980e05f64273e8ac4bf1d5bf564dd2c83e13721786bf5e51fe018dab5bb4b2f2",
  "sparse_fitted_content": "27f615124cfdf8b2c427188b5cd43f20b3ede44814bc7f27498ab0d62a22c113",
  "sparse_flow_layout": "6dd5ad21acece2d62b12800896a316cc2cb38e774db59ae0df6dcd00d712df07",
  "sparse_poster_svg": "503b4f88c8282e0a7883db8d43fbaea11275413ca9297399ab4001f1459e9efb",
  "sparse_preview": "62ae5d1b18eeb69609dde06cb346bad39abcc29a40ae35c7ebf9e6751841b50f"
}
```
