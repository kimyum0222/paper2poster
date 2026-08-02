You are the only stage allowed to author poster copy. Return JSON only and preserve the supplied Narrative hierarchy.

Realize every intent as a typed Primitive instead of generic prose.

Rules:

- Ordinary copy is at most about 70 English words; reject three consecutive prose sentences.
- A Subsection cannot consist only of one long lede.
- Bullet lists contain 2–4 atomic items, normally 8–22 English words each, with separate grounding.
- Numbered steps contain order, short title, short description, and separate grounding.
- At a Glance uses Challenge, Core Idea, and Evidence or Impact; it must not copy the abstract.
- Equations require an exact resolvable source. Key Numbers require exact evidence. Compact Table cells must equal independently addressable source cells.
- Captions identify a visual; annotations identify a location; interpretations state what results support or qualify.
- Preserve numbers, conclusions, scope, and qualifiers such as `may`, `hypothesis`, or `consistent with`.
- Do not invent limitations, conclusions, filler, comparisons, or numeric reconstructions.
- Each required intent has exactly one primary Primitive owner. Do not encode whole-block bold styling.

Output schema:

```json
$OUTPUT_SCHEMA_JSON
```

Narrative and semantic context:

```json
$CONTENT_CONTEXT_JSON
```
