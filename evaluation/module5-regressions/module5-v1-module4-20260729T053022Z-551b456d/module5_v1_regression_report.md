# Module 5 V1 Visual Critic Regression Report

## Scope

This regression ran Visual Critic Schema version `1.0.0` against the frozen
Module 4 baseline at
`evaluation/module5-baselines/module4-20260729T053022Z-551b456d`.
The repository HEAD at evaluation time is
`6dedbc31ae91b38e3b410d7272c54e56c6e0ca4c`; the Module 5 implementation and
these regression artifacts are uncommitted working-tree changes.

For ReAct, ResNet, and LLaMA, the run:

1. executed `module5.visual_critic prepare` against the seven frozen inputs;
2. inspected the complete local `preview.png`;
3. consulted `poster_spec.json`, `poster_content.json`, `layout.json`,
   `text_layout.json`, `render_manifest.json`, and `render_report.json`;
4. authored a Critic response following `visual_critic.md`;
5. executed `module5.visual_critic save`;
6. executed the independent `module5.validate_visual_critique` validator.

No baseline artifact, SVG, layout, typography, manifest, content, or
specification was modified. No Revision Router or Refinement Loop was run.

## Validation summary

| Paper | Template | Full Module 4 validation | Visual Critic Schema | References | Routing | Boundaries | Final validator |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ReAct | `story_flow@2.0.0` | passed | passed | passed | passed | passed | passed |
| ResNet | `central_method@2.0.0` | passed | passed | passed | passed | passed | passed |
| LLaMA | `three_column@2.0.0` | passed | passed | passed | passed | passed | passed |

Every final validation report has `valid: true`, zero errors, zero warnings,
and all eight deterministic checks passed.

## Dimension scores

| Dimension | ReAct | ResNet | LLaMA |
| --- | ---: | ---: | ---: |
| `visual_hierarchy` | 4 | 5 | 4 |
| `reading_flow` | 3 | 3 | 4 |
| `information_density` | 4 | 4 | 4 |
| `spatial_balance` | 3 | 4 | 3 |
| `typography_readability` | 4 | 4 | 3 |
| `figure_usage` | 3 | 4 | 3 |
| `result_salience` | 4 | 2 | 4 |
| `professional_appearance` | 4 | 4 | 4 |

## Severity counts

| Paper | Critical | High | Medium | Low | Total | Overall status |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| ReAct | 0 | 0 | 3 | 0 | 3 | `revision_recommended` |
| ResNet | 0 | 1 | 1 | 1 | 3 | `revision_required` |
| LLaMA | 0 | 0 | 3 | 0 | 3 | `revision_recommended` |
| **Aggregate** | **0** | **1** | **7** | **1** | **9** | — |

Each paper also records three grounded strengths, within the required range.

## Main issues by paper

### ReAct

- `vc-issue-0001` — `FLOW_SEQUENCE_AMBIGUOUS`, medium:
  the visible story rises from `poster-sec-001` to `poster-sec-002` before
  descending through the remaining story.
- `vc-issue-0002` — `BALANCE_WHITESPACE_DISTRIBUTION`, medium:
  the real `story_start`, `story_middle`, and `story_end` template components
  all retain broad unused lower areas.
- `vc-issue-0003` — `FIGURE_TOO_SMALL`, medium:
  `tbl-0002` in `poster-sec-004` appears substantially smaller than the other
  evidence visuals.

### ResNet

- `vc-issue-0001` — `RESULT_NOT_VISUALLY_PROMINENT`, high:
  primary result section `poster-sec-004` occupies only part of the broad
  `bottom_evidence` component and is visually subordinate to the central
  method section.
- `vc-issue-0002` — `FLOW_CONNECTOR_MISLEADING`, medium:
  the visible connector between `poster-sec-001` and `poster-sec-004` takes a
  long diagonal route through empty space.
- `vc-issue-0003` — `FIGURE_LOW_EFFECTIVE_VISIBILITY`, low:
  the lower edge of `fig-0002` visibly ends through a partial line of source
  text.

The connector has no independent V1 `component_id` in the prepared manifest
catalog. The issue therefore explicitly references its two real endpoint
sections instead of inventing a connector ID.

### LLaMA

- `vc-issue-0001` — `BALANCE_LEFT_RIGHT`, medium:
  `poster-sec-001` carries most left/center visual weight while
  `poster-sec-005` leaves the lower `right_column` broadly empty.
- `vc-issue-0002` — `TYPE_BODY_HARD_TO_READ`, medium:
  the real rendered `AuthorBlock` contains several visibly square glyphs.
- `vc-issue-0003` — `FIGURE_CAPTION_ASSOCIATION_WEAK`, medium:
  `tbl-0003` and `text-block-0004` are separated by a large visible gap
  inside `poster-sec-001`.

## Issue category distribution

| Category | ReAct | ResNet | LLaMA | Total |
| --- | ---: | ---: | ---: | ---: |
| `reading_flow` | 1 | 1 | 0 | 2 |
| `spatial_balance` | 1 | 0 | 1 | 2 |
| `typography_readability` | 0 | 0 | 1 | 1 |
| `figure_usage` | 1 | 1 | 1 | 3 |
| `result_salience` | 0 | 1 | 0 | 1 |

No issue was assigned to `visual_hierarchy`, `information_density`, or
`professional_appearance`.

## Route distribution

| Route | Count | Execution class |
| --- | ---: | --- |
| `module3.spec` | 3 | upstream regeneration required |
| `module4.layout` | 2 | developer change required |
| `module4.typography` | 1 | developer change required |
| `module4.renderer` | 2 | developer change required |
| `module4.validator` | 1 | developer change required |

No issue routed to Module 1, Module 2, `module3.narrative`, or
`module3.content`.

## Action distribution

| Recommended action | Count |
| --- | ---: |
| `review_connector_rendering` | 2 |
| `review_section_allocation_policy` | 2 |
| `change_visual_size_level` | 1 |
| `add_visual_quality_check_candidate` | 1 |
| `change_section_space_weight` | 1 |
| `review_typography_design_tokens` | 1 |
| `change_caption_position` | 1 |

All actions are members of the Schema vocabulary and match their catalog
route. There are no unknown, illegal, or unroutable recommendations.

Three recommendations have execution class
`upstream_regeneration_required`; six have execution class
`developer_change_required`. V1 intentionally executes none of them. Thus
there is no recommendation without an owner, but there is also no
automatically executable recommendation inside Module 5 V1.

## Reference integrity

- Unknown `section_id`: none.
- Unknown typed `component_id`: none.
- Unknown `visual_id`: none.
- Unknown text block: none.
- Unknown manifest element: none.
- Unresolved reference count in final artifacts: zero.
- Connector-specific limitation: one ResNet issue is grounded to its real
  endpoint sections because connector elements are not exposed as manifest
  components.

## Template-specific Critic behavior

- **Story flow:** the Critic focused on vertical reversals in the connected
  reading path, distributed whitespace across the three story regions, and
  the small terminal evidence visual.
- **Central method:** the Critic recognized the strong method focal point but
  penalized the weak visual payoff of the primary result section and the long
  center-to-evidence connector.
- **Three column:** the Critic accepted the strong evidence block while
  identifying cross-column weight imbalance, a Header glyph problem, and a
  weak table-to-caption association.

These differences arise from visible template composition rather than a
scientific assessment of the papers.

## Current V1 limitations

1. Connector graphics are not first-class referenceable components, so a
   connector observation can only cite real endpoint sections.
2. `preview_manifest.json` is outside the seven-file V1 input contract. The
   PNG is hash-locked between prepare and save, but V1 does not independently
   prove PNG derivation from the manifest SVG.
3. Internal visual defects, such as partial source text inside a selected
   image, are observable to the Agent but are not currently deterministically
   characterized by Module 4 validation.
4. Controlled actions are intentionally coarse. Developer-change actions
   identify an owning Module but are not immediately executable runtime
   operations.
5. Scores and issue selection remain a single-Agent visual judgment. The
   deterministic validator checks structure, grounding, references, routing,
   and boundaries, not inter-rater calibration.
