# Visual Design Exploration V0

This experimental Module 5 profile prepares and validates visual-design
exploration material without changing a poster. Python performs only local
hash verification, schema validation, protected-region construction, and a
content-safe scaffold render. It never calls a model, browser, or network
service.

Prepare the accepted ReAct bundle:

```bash
python -m module5.experimental.visual_design_exploration_v0.prepare_visual_design_bundle
```

The command is deliberately restricted to
`evaluation/svg-flow-visual-design-v0/react/`. It verifies the frozen ReAct
baseline and the complete accepted Phase 1–4B input chain before writing.

`poster_style_scaffold.png` is a design reference input, not a poster. Visible
text is replaced by neutral bars, and scientific figures/tables are replaced
by source-ID placeholders. Mockup outputs remain ineligible as final artifacts.

The subsequent deterministic commands are:

```bash
python -m module5.experimental.visual_design_exploration_v0.validate_visual_critique --help
python -m module5.experimental.visual_design_exploration_v0.build_mockup_request --help
python -m module5.experimental.visual_design_exploration_v0.validate_mockup_selection --help
python -m module5.experimental.visual_design_exploration_v0.build_visual_revision_plan --help
```

A revision plan contains only finite contract actions. It cannot contain SVG,
XML, CSS, selectors, coordinates, or element patches, and it is never executed
by V0.
