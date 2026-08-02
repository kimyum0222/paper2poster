# Blue Content-rich SVG Flow Baseline

- Frozen at: `2026-07-31T16:39:04Z`
- Git commit: `330c611cc0019a1b9c231954640700a7327bc92f`
- Source output: `evaluation/svg-flow-content-rich/`
- Baseline manifest: `baseline_manifest.json`

## Fixed template selection

- ReAct: `central_hero_v2`
- ResNet: `method_heavy_v2`
- LLaMA: `result_heavy_v2`

The snapshot contains the complete current ReAct, ResNet, and LLaMA
Content-rich output directories, including Module 3 Flow artifacts, template
selection, Slot Assignment, fitted content, Flow Layout, Typography, runtime
template, scaffold, populated SVG, PNG preview, and render reports. The source
v2 templates are not copied or treated as runtime artifacts; their SVG and
manifest hashes are pinned in `baseline_manifest.json`.

## Frozen contract versions

- Flow-rich Narrative: `3.0.0`
- Flow-rich Content: `4.0.0`
- Poster Spec: `2.0.0`
- Poster Assets: `1.0.0`
- Flow Layout: `1.1.0`
- Flow Text Layout: `1.0.0`
- Experimental SVG Flow backend: `0.7.0`

## Baseline test result

The pre-change command was:

`python -m unittest tests.test_module3_flow_rich tests.test_module4_svg_flow_full_pipeline tests.test_module4_svg_flow_multitemplate`

It ran 38 tests: 37 passed and one ended with an environment error while
loading CairoSVG because the platform Cairo dynamic library is unavailable.
No repository assertion failed before that preview dependency was requested.
No dependency was installed and no network access was used.

## Immutability policy

This directory is a read-only comparison snapshot. Future hierarchical runs
must write under `evaluation/svg-flow-hierarchical-v1/` and must never modify,
regenerate, or use the frozen runtime templates as design sources.
