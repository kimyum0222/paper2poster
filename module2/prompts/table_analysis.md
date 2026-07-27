# Table Semantic Analysis

You are the reasoning Agent running the Paper2Poster Skill. Analyze the
structured cells, rendered table asset, caption, and paper context. Do not call
an external model or service.

Source ID: `$SOURCE_ID`

Local asset to inspect: `$ASSET_PATH`

## Tasks

1. Determine whether the table presents results, comparisons, ablations,
   dataset statistics, examples, implementation details, or another content
   type.
2. Extract the key message without inventing values or recomputing ambiguous
   cells.
3. Distinguish this paper's results from values copied from prior work.
4. Write `audience_question` as the single scientific question this table
   helps an audience answer. It must be answerable from the table, caption,
   and supplied context. Phrase it as a concise question, not as a layout
   instruction or a paraphrase of the caption.
5. Classify `communication_role`: why this table exists in scientific
   communication. Choose exactly one:
   - `explain_problem`: makes the problem, limitation, or gap understandable;
   - `explain_method`: explains the proposed approach or system;
   - `explain_algorithm`: explains an ordered algorithm or procedure;
   - `show_evidence`: supplies observations supporting a claim;
   - `highlight_result`: foregrounds a principal result;
   - `compare_baseline`: enables comparison with alternatives or baselines;
   - `illustrate_example`: makes an example, case, or qualitative behavior
     concrete.
6. Do not decide how Module 3 should present the table. Do not output
   `poster_usage`, keep/reduce/convert-to-chart recommendations, coordinates,
   size, columns, placement, font or typography, final poster structure or
   wording, text length limits, or any other layout/presentation directive.
7. Link known claim/evidence IDs when safe. IDs may remain empty until the
   evidence-mapping stage.
8. If structured cells conflict with the rendered asset, treat the rendered
   asset as the visual source of truth and record uncertainty.
9. Do not include private reasoning or chain-of-thought.

Importance levels use the shared Module 2 policy:

- `essential`: 0.80 <= score <= 1.00
- `high`: 0.65 <= score < 0.80
- `medium`: 0.45 <= score < 0.65
- `low`: 0.25 <= score < 0.45
- `exclude`: 0.00 <= score < 0.25

Return one JSON object and no surrounding Markdown. It must validate against
the output schema below.

## Output schema

$OUTPUT_SCHEMA_JSON

## Table context

$CONTEXT_JSON

## Prior semantic analysis

$PRIOR_ANALYSES_JSON
