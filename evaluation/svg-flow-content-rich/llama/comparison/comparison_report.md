# LLAMA sparse vs Content-rich SVG Flow

This report compares deterministic measurements and visible artifact differences. It does not claim that either poster is more beautiful.

## Input identity

- Same document identity: `True`
- Same selected Visual set: `True`
- Same header identity: `True`
- The Module 3 content hashes intentionally differ: the right poster uses the Flow-rich profile, while the left poster is the frozen sparse SVG Flow baseline.

## Deterministic metrics

| Metric | Sparse | Content-rich |
|---|---:|---:|
| Sections | 5 | 4 |
| Body Blocks | 5 | 8 |
| Captions | 2 | 2 |
| Annotations | 0 | 0 |
| Body words | 61 | 327 |
| Caption words | 17 | 22 |
| Content roles | 0 | 8 |
| Visuals | 2 | 2 |
| Visual area | 167662.7304 | 212691.5118 |
| Hero focal ratio | 0.64005 | 0.680452 |
| Effective image coverage | 0.86385 | 1.0 |
| Panel ineffective whitespace | 0.295264 | 0.137451 |
| Canvas whitespace | 0.623859 | 0.372717 |
| Minimum font (pt) | 28.0 | 28.0 |
| Overflow | 0 | 0 |
| Full Validation | True | True |

Word growth is reported only as a quantity; it is not treated as a quality score.

## Content roles and fitting

- Sparse role metadata: `not represented by the legacy schema`
- Content-rich roles: `core_contribution, design_rationale, evidence_interpretation, limitation, paper_overview, practical_implication, takeaway, why_it_works`
- Overview facets: `{"approach": "LLaMA develops a family of smaller models trained longer on documented public data.", "finding_or_impact": "Reported training curves and broad benchmarks support competitive performance across model sizes, including comparisons with substantially larger systems, while keeping the inference-budget trade-off central.", "problem": "Training-compute-optimal scale is not always the best choice when inference cost matters, and inaccessible corpora limit reproducibility."}`
- Required primary claim coverage: `1.0`
- Required evidence coverage: `1.0`
- Grounded Block ratio: `1.0`
- Fitting rounds: `1`
- Fitting compression ratio: `0.0`
- Omitted roles: `[]`

## Section words, deduplication, and geometry

- Sparse per-Section words: `{"poster-sec-001": {"body_block_count": 1, "body_word_count": 14, "caption_count": 2, "caption_word_count": 17, "title": "Quality Keeps Improving"}, "poster-sec-002": {"body_block_count": 1, "body_word_count": 12, "caption_count": 0, "caption_word_count": 0, "title": "Scale Is Not the Goal"}, "poster-sec-003": {"body_block_count": 1, "body_word_count": 14, "caption_count": 0, "caption_word_count": 0, "title": "A Family for Inference Budgets"}, "poster-sec-004": {"body_block_count": 1, "body_word_count": 10, "caption_count": 0, "caption_word_count": 0, "title": "Spend Tokens, Save Parameters"}, "poster-sec-005": {"body_block_count": 1, "body_word_count": 11, "caption_count": 0, "caption_word_count": 0, "title": "Accessible Models Were Missing"}}`
- Content-rich per-Section words: `{"poster-sec-001": {"body_block_count": 1, "body_word_count": 54, "caption_count": 0, "caption_word_count": 0, "title": "LLaMA at a Glance"}, "poster-sec-002": {"body_block_count": 3, "body_word_count": 129, "caption_count": 0, "caption_word_count": 0, "title": "Train Longer for Inference Budgets"}, "poster-sec-003": {"body_block_count": 1, "body_word_count": 48, "caption_count": 2, "caption_word_count": 22, "title": "Read the Curves and Comparisons"}, "poster-sec-004": {"body_block_count": 3, "body_word_count": 96, "caption_count": 0, "caption_word_count": 0, "title": "Access with Explicit Limits"}}`
- Sparse deduplication: `{"duplicate_primary_intent_count": 0, "exact_duplicate_text_count": 0, "high_similarity_warning_count": 0, "primary_intent_metadata_available": false}`
- Content-rich deduplication: `{"duplicate_primary_intent_count": 0, "exact_duplicate_text_count": 0, "high_similarity_warning_count": 0, "primary_intent_metadata_available": true}`
- Sparse Slot heights: `{"story-end-primary-slot": 89.7493, "story-middle-primary-slot": 89.7493, "story-middle-support-slot": 73.4933, "story-start-hero-slot": 523.9047, "story-start-support-slot": 73.4933}`
- Content-rich Slot heights: `{"method-slot": 408.6133, "overview-slot": 203.5413, "result-hero-slot": 658.0502, "takeaway-slot": 343.5893}`
- Content-rich Figure geometry: `{"fig-0002": {"area": 131592.546, "effective_coverage_ratio": 1.0, "height": 286.694, "readable": true, "width": 459.0}, "tbl-0003": {"area": 81098.9658, "effective_coverage_ratio": 1.0, "height": 176.6862, "readable": true, "width": 459.0}}`
- Column overflow: `{"center-flow": 0.0, "left-flow": 0.0, "right-flow": 0.0}`
- Runtime template adjustments: `[{"after": "24 mm bars; 27 mm for the Hero Slot", "before": "absent in v2 source SVG", "field": "template.svg.assigned_flow_slot_title_bars", "reason": "The renderer's fixed white section-title text requires the blue title surface represented by the template style. Only assigned runtime Slots receive a bar, so collapsed optional Slots stay invisible."}]`

## Validation and differences requiring human review

- Rich Narrative / Content / grounding / dedup / assignment / fitting / layout / typography / full render: `True`
- Sparse full render remains valid: `True`
- Content validator advisory warnings: `[{"code": "SPARSE_HIGH_IMPORTANCE_SECTION", "message": "poster-sec-001 should use multiple complementary grounded block types when sources support them", "path": "$.sections[0].content_blocks", "source_ids": ["sec-0001-p0001", "sec-0002-p0002", "sec-0002-p0006", "sec-0002-p0007", "sec-0025-p0001"]}, {"code": "UNNECESSARY_INSUFFICIENT_STATUS", "message": "block meets the advisory minimum", "path": "$.sections[3].content_blocks[2].budget_status", "source_ids": ["sec-0002-p0007", "sec-0025-p0001"]}]`
- Inspect whether the added explanation is appropriately concise and whether semantic emphasis matches the paper.
- Inspect Figure legibility at physical A0 viewing distance, especially tables and wide figures.
- Inspect title/author balance, column rhythm, panel whitespace, and whether the Hero remains the intended focal point.
- Metrics can expose overflow, area, coverage, font size, and whitespace; they cannot decide aesthetic quality.

## Artifact hashes

```json
{
  "content_rich_assignment": "3062bee762ddf4b64eb9fc9a4c4fbe051de4456634753c16d3f04b49697aa6f7",
  "content_rich_content": "ec039107318240abcc52d33236d7999c0dc338a620bda8daa79c02721f646cc8",
  "content_rich_fitted_content": "0d6a82f40a6685e3410fdb189d2b1454f2d69e722dde7d5d05fb83bf812e62dc",
  "content_rich_flow_layout_rendered": "2ffb8eb5ee7c2c157b02130e81d0f35b0d0cf08393b5bce44eece7c8e7118a37",
  "content_rich_flow_layout_upstream": "fd28bfc5c0b0d16ca04d0abbfc7e7f4ff9c9050b4dfd4b1c4917c94fd55010c4",
  "content_rich_manifest": "aed1b03013bf8fb709b73264530c0a11347c7bedf245073ba4a5d99972aaa6cd",
  "content_rich_narrative": "e1e7347435ee1ee26ba11ef825c879df19592f6799e7eceeeca99cebb7ed4fcd",
  "content_rich_poster_svg": "4859e32749c5db24e05982300aee53a0cadcedece2e6913967fc3bea9f767f0d",
  "content_rich_preview": "a97abd3819852da3487b9abd9c31ed2b495afa1ac6426d59f7a333c54088f35d",
  "content_rich_render_report": "f149f743eea3895e2686f5f69b32c34c7c011304eabe86dbbc0bc4a606f2997f",
  "content_rich_text_layout": "8a3936baaaaa1c08f38e083867710d4ab24c39335547771e1fd0f2ac81571041",
  "sparse_fitted_content": "692758b336459be33b8f7f3ea8959cf783cdd3e2cad24752034882023f0c2eed",
  "sparse_flow_layout": "c518c663b4e55efa11971148087309829670ec31973d23b43bfcb70d96bf28bc",
  "sparse_poster_svg": "94e58793736b7bfa6f9f3145327c488145d9d7b1c39b783013dd26dd29a2714e",
  "sparse_preview": "9e7a7bb239bfcb2e196206a158d0579de31535a2f7e9f90dfa6312180885a58c"
}
```
