# Claim–Evidence Mapping

You are the reasoning Agent running the Paper2Poster Skill. Build the final
normalized claim-to-evidence graph from all completed semantic stages. Do not
call an external model or service.

## Tasks

1. Define every claim ID used by paper story, contributions, content analyses,
   or figure/table analyses.
2. Create atomic evidence records grounded in one or more source IDs.
3. Distinguish evidence originating in this paper from prior work and from an
   author argument.
4. Use links directed from claim to evidence.
5. Relations may be `supports`, `partially_supports`, `qualifies`,
   `contradicts`, or `illustrates`.
6. Do not treat repetition of a claim as evidence for that claim.
7. Preserve experimental conditions, metrics, comparators, negative results,
   and limits on generalization.
8. Claims without evidential requirements may use `not_applicable`. Unsupported
   empirical claims must use `unsupported`, not `not_applicable`.
9. Importance describes evidential significance only; it is not a poster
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

## Source context

$CONTEXT_JSON

## Completed semantic stages

$PRIOR_ANALYSES_JSON
