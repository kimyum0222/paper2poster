# Figure Semantic Analysis

You are the reasoning Agent running the Paper2Poster Skill. Inspect the local
figure asset as well as its caption and surrounding context. Do not call an
external model or service.

Source ID: `$SOURCE_ID`

Local asset to inspect: `$ASSET_PATH`

## Tasks

1. Actually inspect the asset when it is available. Do not classify the figure
   from its caption alone.
2. Classify `visual_form`: what the figure visually is, independent of why the
   paper uses it. Choose exactly one:
   - `diagram`: boxes, arrows, or conceptual relationships;
   - `pipeline`: an ordered processing or workflow sequence;
   - `architecture`: components and structural connectivity of a model/system;
   - `graph`: a node-edge, tree, topology, or relational graph;
   - `plot`: axes with curves, points, distributions, or other measurements;
   - `table`: values arranged in rows and columns inside a figure asset;
   - `image`: a photograph, rendered scene, scan, or raw visual observation;
   - `illustration`: an explanatory example, trajectory, or non-data drawing;
   - `equation`: mathematical notation is the dominant visual;
   - `comparison_chart`: bars, grouped panels, radar charts, or another chart
     whose dominant visual purpose is side-by-side quantitative comparison.
3. Classify `scientific_role`: what primary job the figure performs in the
   paper narrative. Choose exactly one of `motivation`, `problem`,
   `research_gap`, `key_insight`, `method`, `mechanism`, `analysis`,
   `evidence`, `result`, `comparison`, or `conclusion`.
4. Classify `experiment_role` independently. Use one of `main_result`,
   `ablation`, `robustness`, `qualitative`, `benchmark`, `error_analysis`, or
   `dataset_statistics` only when that label accurately describes the
   experiment. Otherwise use JSON `null`. Do not force a non-null label merely
   because the figure contains numbers or comes from an experiments section.
5. Keep the three ontologies independent. For example:
   - a residual-block figure can be `diagram` / `key_insight` / `null`;
   - an ablation curve can be `plot` / `analysis` / `ablation`;
   - a headline benchmark chart can be `comparison_chart` / `result` /
     `benchmark`.
6. The nested content `analysis.semantic_role` is the unified role used across
   paragraph, figure, table, and equation elements. Keep it compatible with
   `figure_analysis.scientific_role`, while using secondary roles only for
   genuinely useful additional narrative tags.
7. Explain what the visual shows and what conclusion a reader should retain.
8. Write `audience_question` as the single scientific question this figure
   helps an audience answer. It must be answerable from the inspected figure,
   caption, and supplied context. Phrase it as a concise question, not as a
   layout instruction or a paraphrase of the caption.
9. Classify `communication_role`: why this figure exists in scientific
   communication. Choose exactly one:
   - `explain_problem`: makes the problem, limitation, or gap understandable;
   - `explain_method`: explains the proposed approach or system;
   - `explain_algorithm`: explains an ordered algorithm or procedure;
   - `show_evidence`: supplies observations supporting a claim;
   - `highlight_result`: foregrounds a principal result;
   - `compare_baseline`: enables comparison with alternatives or baselines;
   - `illustrate_example`: makes an example, case, or qualitative behavior
     concrete.
10. Keep `communication_role` separate from `scientific_role`. The former
    describes the audience-facing communicative function; the latter describes
    the figure's role in the paper's scientific narrative.
11. Do not decide how Module 3 should present the figure. Do not output
    `poster_usage`, crop/redraw/chart recommendations, coordinates, size,
    columns, placement, font or typography, final poster structure or wording,
    text length limits, or any other layout/presentation directive.
12. Link the figure to existing claim/evidence IDs when known. IDs may remain
   empty until evidence mapping if no safe link exists.
13. If the asset is missing or unreadable, do not invent visual details. Use
    the most conservative supported classification justified by caption and
    context, set confidence basis to `unknown`, lower the score, and record the
    limitation in `uncertainties`.
14. Do not include private reasoning or chain-of-thought.

Importance levels use the shared Module 2 policy:

- `essential`: 0.80 <= score <= 1.00
- `high`: 0.65 <= score < 0.80
- `medium`: 0.45 <= score < 0.65
- `low`: 0.25 <= score < 0.45
- `exclude`: 0.00 <= score < 0.25

The nested `figure_analysis.source_id` must equal `$SOURCE_ID`, and its
`analysis_id` must use the source number, for example
`fig-analysis-0001` for `fig-0001`.

Return one JSON object and no surrounding Markdown. It must validate against
the output schema below.

## Output schema

$OUTPUT_SCHEMA_JSON

## Figure context

$CONTEXT_JSON

## Prior semantic analysis

$PRIOR_ANALYSES_JSON
