# REACT sparse vs Content-rich SVG Flow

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
| Captions | 3 | 3 |
| Annotations | 1 | 0 |
| Body words | 36 | 302 |
| Caption words | 31 | 42 |
| Content roles | 0 | 8 |
| Visuals | 3 | 3 |
| Visual area | 193607.7119 | 178620.983 |
| Hero focal ratio | 0.62734 | 0.36052 |
| Effective image coverage | 0.968933 | 0.906433 |
| Panel ineffective whitespace | 0.230404 | 0.212855 |
| Canvas whitespace | 0.628098 | 0.368591 |
| Minimum font (pt) | 28.0 | 28.0 |
| Overflow | 0 | 0 |
| Full Validation | True | True |

Word growth is reported only as a quantity; it is not treated as a quality score.

## Content roles and fitting

- Sparse role metadata: `not represented by the legacy schema`
- Content-rich roles: `core_contribution, design_rationale, evidence_interpretation, limitation, paper_overview, practical_implication, takeaway, why_it_works`
- Overview facets: `{"approach": "ReAct addresses both weaknesses by interleaving reasoning, actions, and observations in one trajectory.", "finding_or_impact": "Across the evaluated question-answering, fact-verification, and interactive tasks, the reported comparisons support complementary gains while retaining visible reasoning and search failure modes.", "problem": "Reason-only traces can drift without environmental grounding, while action-only trajectories can lack high-level planning and recovery."}`
- Required primary claim coverage: `1.0`
- Required evidence coverage: `1.0`
- Grounded Block ratio: `1.0`
- Fitting rounds: `1`
- Fitting compression ratio: `0.0`
- Omitted roles: `[]`

## Section words, deduplication, and geometry

- Sparse per-Section words: `{"poster-sec-001": {"body_block_count": 1, "body_word_count": 11, "caption_count": 1, "caption_word_count": 9, "title": "ReAct in One Trajectory"}, "poster-sec-002": {"body_block_count": 1, "body_word_count": 8, "caption_count": 0, "caption_word_count": 0, "title": "Interleave, Do Not Isolate"}, "poster-sec-003": {"body_block_count": 1, "body_word_count": 9, "caption_count": 1, "caption_word_count": 12, "title": "Evidence Across Tasks"}, "poster-sec-004": {"body_block_count": 1, "body_word_count": 8, "caption_count": 1, "caption_word_count": 10, "title": "Complementary Failure Modes"}}`
- Content-rich per-Section words: `{"poster-sec-001": {"body_block_count": 1, "body_word_count": 51, "caption_count": 0, "caption_word_count": 0, "title": "ReAct at a Glance"}, "poster-sec-002": {"body_block_count": 3, "body_word_count": 115, "caption_count": 1, "caption_word_count": 15, "title": "Reason, Act, Observe"}, "poster-sec-003": {"body_block_count": 1, "body_word_count": 44, "caption_count": 1, "caption_word_count": 11, "title": "What the Evidence Supports"}, "poster-sec-004": {"body_block_count": 3, "body_word_count": 92, "caption_count": 1, "caption_word_count": 16, "title": "Use the Loop, Keep the Limits"}}`
- Sparse deduplication: `{"duplicate_primary_intent_count": 0, "exact_duplicate_text_count": 0, "high_similarity_warning_count": 0, "primary_intent_metadata_available": false}`
- Content-rich deduplication: `{"duplicate_primary_intent_count": 0, "exact_duplicate_text_count": 0, "high_similarity_warning_count": 0, "primary_intent_metadata_available": true}`
- Sparse Slot heights: `{"context-slot": 73.4933, "failure-slot": 162.5973, "method-slot": 435.1071, "result-slot": 327.5951}`
- Content-rich Slot heights: `{"evidence-interpretation-slot": 401.0673, "limitation-slot": 449.8351, "method-hero-slot": 580.1551, "overview-slot": 236.0533}`
- Content-rich Figure geometry: `{"fig-0001": {"area": 108761.94, "effective_coverage_ratio": 0.7193, "height": 300.0, "readable": true, "width": 362.5398}, "tbl-0001": {"area": 57409.3066, "effective_coverage_ratio": 1.0, "height": 195.9362, "readable": true, "width": 293.0}, "tbl-0002": {"area": 12449.7364, "effective_coverage_ratio": 1.0, "height": 43.8371, "readable": true, "width": 284.0}}`
- Column overflow: `{"center-flow": 0.0, "left-flow": 0.0, "right-flow": 0.0}`
- Runtime template adjustments: `[{"after": "24 mm bars; 27 mm for the Hero Slot", "before": "absent in v2 source SVG", "field": "template.svg.assigned_flow_slot_title_bars", "reason": "The renderer's fixed white section-title text requires the blue title surface represented by the template style. Only assigned runtime Slots receive a bar, so collapsed optional Slots stay invisible."}]`

## Validation and differences requiring human review

- Rich Narrative / Content / grounding / dedup / assignment / fitting / layout / typography / full render: `True`
- Sparse full render remains valid: `True`
- Content validator advisory warnings: `[{"code": "SPARSE_HIGH_IMPORTANCE_SECTION", "message": "poster-sec-001 should use multiple complementary grounded block types when sources support them", "path": "$.sections[0].content_blocks", "source_ids": ["sec-0002-p0006", "sec-0002-p0007", "sec-0002-p0008", "sec-0010-p0001"]}, {"code": "UNNECESSARY_INSUFFICIENT_STATUS", "message": "block meets the advisory minimum", "path": "$.sections[3].content_blocks[2].budget_status", "source_ids": ["sec-0010-p0001", "sec-0002-p0006", "sec-0002-p0008", "tbl-0002"]}, {"code": "UNNECESSARY_INSUFFICIENT_STATUS", "message": "block meets the advisory minimum", "path": "$.sections[3].content_blocks[3].budget_status", "source_ids": ["tbl-0002", "sec-0002-p0006"]}]`
- Inspect whether the added explanation is appropriately concise and whether semantic emphasis matches the paper.
- Inspect Figure legibility at physical A0 viewing distance, especially tables and wide figures.
- Inspect title/author balance, column rhythm, panel whitespace, and whether the Hero remains the intended focal point.
- Metrics can expose overflow, area, coverage, font size, and whitespace; they cannot decide aesthetic quality.

## Artifact hashes

```json
{
  "content_rich_assignment": "02baa7feb7773fb90fb3b5681831bb0ea1da4bb1501ee7cdfe84855c6669f0c3",
  "content_rich_content": "59dcdc1af35666afd4dffa65b3797a85a6dbdd2d64c419efc91ca10ec2302d6d",
  "content_rich_fitted_content": "0db52b5d3d3c5b0ad1b6ac39aebb458e6f5162ac1e3a35eb5122f56c7c97f937",
  "content_rich_flow_layout_rendered": "029a162c2ada9e927b122db00fc0e989ba1985ddf118666831239a16b48934d3",
  "content_rich_flow_layout_upstream": "4fb9337a855e4ae0be07aa92a94d259578facc062bccf1dbd778b4a43501ca3e",
  "content_rich_manifest": "3681fb2fcc7bfa912f7aa5ba944ccbcceff97cf22f5d50851962c9d6c14d5900",
  "content_rich_narrative": "a573bd72191216088c23372d2646031a235435517d314ea26b4da9feac6ba798",
  "content_rich_poster_svg": "69f5efb086be47baefa838e1ce1a792796babf9dbbbd8d0169b1071441fc0af0",
  "content_rich_preview": "d79b9a3648c8ffa16769030d70cbdc9058bd699df423e063edeedb01ba632711",
  "content_rich_render_report": "51f9a8d5831b798b88ddd96ba5c89d589a75aee1a10f5275999dacc422bb811c",
  "content_rich_text_layout": "117a2647a67cb9d2345c7645a46ca8b877d1b3194f6471cc0eaeff6b371b1cff",
  "sparse_fitted_content": "595ce6ff89c9a167685babe6d4693e38619f52ff9f74efe00668335ff6ebbf47",
  "sparse_flow_layout": "8405a9e4d7913b1e4a6f642831fe5dbf8c83164a6ad32a08de42e593776f693d",
  "sparse_poster_svg": "c536064e9eb9d68d13ba3ce92a5a31d2c1e750fc8f30bc81a8a05b26fe9e54bb",
  "sparse_preview": "360ae91593bc14456cdf3a165967d73084d9d72a8cb139ca930d5aff62be5d0e"
}
```
