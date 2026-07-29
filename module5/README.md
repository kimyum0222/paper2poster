# Module 5 V1: Visual Critic

Module 5 evaluates the visible poster without changing it. Python validates
and hash-locks an existing full-render bundle, prepares a grounded context and
prompt, validates the JSON authored by the Codex Agent running this Skill, and
saves `visual_critique.json` plus
`visual_critique_validation_report.json`.

V1 never calls an LLM/Vision API, browser, model server, or network service.
It never edits SVG or any Module 3/4 artifact, executes a revision, assesses
scientific correctness, or proposes arbitrary geometry.

## Input contract

All seven files are required:

- `preview.png`
- `poster_spec.json`
- `poster_content.json`
- `layout.json`
- `text_layout.json`
- `render_manifest.json`
- `render_report.json`

The JSON artifacts must validate against their current Module 3/4 Schemas,
share one `document_id`, form a consistent hash chain, and end in a passing
`full` render report. The preview must be a completely decodable, non-empty
PNG. `prepare` records each file hash and PNG dimensions; `save` recomputes
them and rejects any changed bundle.

The seven-file V1 contract does not include `preview_manifest.json`.
Consequently it proves that the inspected PNG is unchanged between prepare
and save, but does not independently prove that the PNG was rasterized from
the manifest's SVG. The final artifact records this limitation.

## Prepare, inspect, and save

Prepare a self-contained local Agent prompt:

```bash
python -m module5.visual_critic prepare \
  --preview output/preview.png \
  --poster-spec output/poster_spec.json \
  --poster-content output/poster_content.json \
  --layout output/layout.json \
  --text-layout output/text_layout.json \
  --render-manifest output/render_manifest.json \
  --render-report output/render_report.json \
  --workspace output/module5-work
```

The command writes:

```text
module5-work/
├── contexts/
│   ├── input_bundle_lock.json
│   └── visual_critic_context.json
└── prompts/
    └── visual_critic.md
```

The Codex Agent reads the rendered prompt, inspects the exact local PNG named
by `inspection.preview_path`, and writes only the JSON response requested by
the embedded response Schema. No Python command performs the visual
reasoning.

Save the response:

```bash
python -m module5.visual_critic save \
  --preview output/preview.png \
  --poster-spec output/poster_spec.json \
  --poster-content output/poster_content.json \
  --layout output/layout.json \
  --text-layout output/text_layout.json \
  --render-manifest output/render_manifest.json \
  --render-report output/render_report.json \
  --workspace output/module5-work \
  --response /path/to/agent-response.json
```

Default saved files are:

```text
module5-work/
├── responses/visual_critique_response.json
└── output/
    ├── visual_critique.json
    └── visual_critique_validation_report.json
```

Use `--output` and `--validation-report` to select other destinations. The
source artifacts remain read-only.

Validate a previously saved critique independently:

```bash
python -m module5.validate_visual_critique \
  --critique output/module5-work/output/visual_critique.json \
  --preview output/preview.png \
  --poster-spec output/poster_spec.json \
  --poster-content output/poster_content.json \
  --layout output/layout.json \
  --text-layout output/text_layout.json \
  --render-manifest output/render_manifest.json \
  --render-report output/render_report.json \
  --output output/visual_critique_validation_report.json
```

## Critic response rules

The closed Draft 2020-12 contract is
`module5/schemas/visual-critique.schema.json`, version `1.0.0`. The Agent must
evaluate all eight dimensions in canonical order with integer scores from one
through five. An empty issue list is legal.

Each issue separates:

- `observation`: a visible condition and evidence type;
- `diagnosis`: its viewer impact;
- `recommendation`: one controlled action, one route, and one expected visual
  effect.

References are typed. A `component_id` is valid only together with its
`component_kind`; visual IDs, text block IDs, section IDs, and rendered
manifest element IDs are checked against the actual bundle. Manifest elements
must cite their owning typed component.

`module5/action_catalog.json` is the complete V1 action vocabulary. Every
accepted action has exactly one route and an execution class:

- `upstream_regeneration_required`: an existing Module 3 planning capability
  could consume the recommendation in a future explicit workflow;
- `developer_change_required`: the recommendation identifies a Module 4
  policy or validator change, not a runtime artifact edit.

Neither execution class is executed by V1. A future Revision Router may
consume the stable issue fingerprint, typed references, action, route, and
execution class after separate authorization.

The validator rejects unknown IDs, action/route mismatches, duplicate or
misordered issue IDs, taxonomy/category mismatches, inconsistent severity and
scores, direct SVG/XML/HTML/CSS or coordinate patches, ungrounded numbers,
proposals for new content or assets, scientific-correctness judgments, and
vague requests such as “make it more beautiful.”

## Tests

```bash
python -m unittest tests.test_module5_visual_critic -v
```

The regression test loads the passing ReAct, ResNet, and LLaMA full-render
bundles, then exercises prepare/save without calling a model or network
service.
