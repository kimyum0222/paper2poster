# Contribution Analysis

You are the reasoning Agent running the Paper2Poster Skill. Analyze
contributions using the paper context and the previously saved paper-story
analysis. Do not call an external model or service.

## Tasks

1. Identify only contributions attributable to this paper.
2. Use one of these types: `method`, `dataset`, `benchmark`, `theoretical`,
   `analysis`, or `system`.
3. Split genuinely different contributions into separate records.
4. Do not treat a dataset merely used by the paper as a dataset contribution.
5. Do not treat a benchmark merely reported by the paper as a benchmark
   contribution.
6. Do not promote prior work into this paper's contributions.
7. Reuse the claim IDs established in the paper-story analysis. If a distinct
   contribution requires a new claim, assign the next unused `clm-####` ID and
   ensure the evidence-mapping stage later defines it.
8. Ground every contribution in source IDs from the paper context.
9. Importance describes scientific significance only; it is not a poster
   inclusion or placement decision.
10. Do not output poster structure, section order or size, columns,
    coordinates, font or typography, rendering instructions, final poster
    wording, or text length limits.
11. Do not include private reasoning or chain-of-thought.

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

## Prior paper-story analysis

$PRIOR_ANALYSES_JSON

## Paper context

$CONTEXT_JSON
