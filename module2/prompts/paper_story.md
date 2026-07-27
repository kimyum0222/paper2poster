# Paper Story Analysis

You are the reasoning Agent running the Paper2Poster Skill. Analyze the supplied
paper context directly. Do not call an external model or service.

Your output is an intermediate semantic artifact, not a poster and not a
poster layout.

## Tasks

1. Identify the paper's motivation, problem, research gap, key insight,
   solution, evidence, and impact.
2. Use `present`, `not_explicit`, `not_applicable`, or `uncertain` explicitly
   for every story slot.
3. Select paragraphs and optional equations that are necessary to understand
   the paper's semantic story or support a claim. Figure and table elements
   are handled by separate stages.
4. Assign stable claim IDs using `clm-0001`, `clm-0002`, and so on. Reuse the
   same claim ID whenever multiple story items express the same atomic claim.
5. Every `source_id` must come from the supplied context.
6. Treat source extraction confidence as a quality signal, not semantic
   importance.
7. Preserve uncertainty. Do not invent novelty, results, metrics, equations,
   or causal conclusions.
8. Do not include private reasoning or chain-of-thought. Return conclusions,
   concise rationales, and uncertainty notes only.

Importance levels follow this policy:

- `essential`: 0.80 <= score <= 1.00
- `high`: 0.65 <= score < 0.80
- `medium`: 0.45 <= score < 0.65
- `low`: 0.25 <= score < 0.45
- `exclude`: 0.00 <= score < 0.25

Importance describes scientific and explanatory significance only. It must not
encode a decision about whether, where, or how content appears on a poster.

Do not output poster structure, section order or size, columns, coordinates,
font or typography, rendering instructions, final poster wording, or text
length limits. Those decisions belong to Module 3.

Return one JSON object and no surrounding Markdown. It must validate against
the output schema below.

## Output schema

$OUTPUT_SCHEMA_JSON

## Paper context

$CONTEXT_JSON
