# Flow-rich Content Profile regression

This directory contains the checked-in, source-grounded ReAct, ResNet, and
LLaMA regression for the additive Module 3 Flow-rich profile. The JSON files
under `agent_responses/` are fixed local Codex-authored fixtures. Python does
not generate their semantic decisions and does not call a model, browser, API,
or network service.

The regression ends at deterministic `flow_layout.json` feasibility. It does
not generate text layout, SVG, PNG, visual critique, routing, or refinement.
The formal Current Backend outputs under `evaluation/full-pipeline/*/output/`
remain in place; `current_backend_baseline_hashes.json` freezes their four
Module 3 handoff hashes.

## Regression summary

| Paper | Sparse blocks / words | Flow-rich blocks / words | Template | Partial roles | Layout |
|---|---:|---:|---|---|---|
| ReAct | 8 / 75 | 11 / 344 | `central_hero_v2` | none | feasible, max overflow 0 |
| ResNet | 9 / 112 | 12 / 375 | `method_heavy_v2` | `why_it_works`, `limitation` | feasible, max overflow 0 |
| LLaMA | 7 / 78 | 10 / 349 | `result_heavy_v2` | `why_it_works`, `limitation` | feasible, max overflow 0 |

All three profiles cover the eight requested roles. This does not mean every
Block reaches its advisory minimum: ReAct has four, ResNet five, and LLaMA
three `insufficient_grounded_content` Blocks, mainly concise captions and
takeaways. No filler is added. There are no `unavailable` roles in these three
fixtures; the schemas and tests support unavailable-role omissions.

The LLaMA assignment keeps Overview and compact Method in the left column,
moves both selected evidence visuals (`fig-0002`, `tbl-0003`) to the central
Result Hero, and places the closing Section in the right column. Its
why-it-works text explicitly limits the explanation to longer-training
evidence and rejects RMSNorm/RoPE/SwiGLU causal attribution.

## Per-paper artifacts

Each paper directory contains:

```text
agent_responses/  fixed local Agent responses
artifacts/        template selection, Slot assignment, fitted content, reports
reflow/round_1/   resolved assignment, Flow Layout, validation report
reflow/fitting_reflow_report.json
```

The Module 3 `.flow.json` artifacts and their validation/coverage reports live
beside the formal artifacts in `evaluation/full-pipeline/<paper>/output/`.
Every downstream source record includes a local filename, SHA-256, schema
version, and unchanged `document_id`.

## Rebuild fixtures

`build_agent_fixtures.py` only materializes the already reviewed fixed
responses. It is not a production inference client:

```bash
python evaluation/flow-rich-profile/build_agent_fixtures.py
python -m module4.experimental.svg_flow_backend.rich_pipeline reflow \
  --poster-narrative evaluation/full-pipeline/react/output/poster_narrative.flow.json \
  --poster-content evaluation/full-pipeline/react/output/poster_content.flow.json \
  --poster-spec evaluation/full-pipeline/react/output/poster_spec.flow.json \
  --poster-assets evaluation/full-pipeline/react/output/poster_assets.flow.json \
  --template-selection evaluation/flow-rich-profile/react/artifacts/template_selection.flow.json \
  --slot-assignment evaluation/flow-rich-profile/react/artifacts/slot_assignment.flow.json \
  --fitted-round-1 evaluation/flow-rich-profile/react/artifacts/fitted_poster_content.flow.json \
  --output-dir evaluation/flow-rich-profile/react/reflow
```

The same command applies to `resnet` and `llama`. Selection, assignment, and
fitting responses must be rebuilt through their matching prepare/save
boundaries if an upstream artifact or template changes.
