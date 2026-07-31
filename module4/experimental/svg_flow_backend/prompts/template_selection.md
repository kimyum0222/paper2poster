# Experimental SVG Flow Template Selection

Select one validated SVG Flow template for this paper. This is an offline
Module 3 planning handoff: return JSON only and do not call any API, browser,
network service, or renderer.

Use the deterministic candidate scores as a recommendation, then inspect the
paper story, Section roles, visual roles, and Slot topology. Preserve the
candidate score records exactly. You may choose a different candidate only
when the supplied content needs clearly justify it in `selection_rationale`.

Choose:

- `central-hero` for one dominant focal Figure with compact supporting story;
- `method-heavy` when the architecture or method is the primary contribution;
- `result-heavy` when several evidence/comparison visuals drive the story;
- `story-flow` for a longer left-to-right sequence of short Sections.

The output must not contain SVG/XML, coordinates, dimensions, bounding boxes,
or rewritten paper content. Ground the choice with only supplied Section IDs
and visual source IDs.
