# Flow-rich Template Selection

Select one catalogued v2 SVG Flow template using the validated Narrative,
Content, Spec, and Assets summaries below. Prefer the topology that matches
the paper's dominant communication need and selected visuals. Do not output
coordinates, SVG/XML, new paper claims, or rewritten copy. `matched_content_roles`
must name only roles actually covered by the rich Content artifact.

```json
{
  "document_id": "sha256:2e663675ae36ad12adb2f5a05281bac2747ecf8d23d92bedd9f937a89fee7136",
  "story_archetype": "benchmark_evidence",
  "content_capabilities": [
    {
      "content_role": "paper_overview",
      "availability": "ready",
      "grounding_mode": "claim_evidence_synthesis",
      "source_ids": [
        "sec-0001-p0001",
        "sec-0002-p0002",
        "sec-0002-p0006",
        "sec-0002-p0007",
        "sec-0025-p0001"
      ],
      "claim_ids": [
        "clm-0001",
        "clm-0002",
        "clm-0003"
      ],
      "evidence_ids": [
        "evd-0001",
        "evd-0002",
        "evd-0003"
      ],
      "contribution_ids": [
        "con-0001",
        "con-0002"
      ],
      "reason": "Problem, approach, comparison, and impact are explicit."
    },
    {
      "content_role": "core_contribution",
      "availability": "ready",
      "grounding_mode": "claim_synthesis",
      "source_ids": [
        "sec-0002-p0002",
        "sec-0002-p0006",
        "sec-0002-p0007"
      ],
      "claim_ids": [
        "clm-0001",
        "clm-0003"
      ],
      "evidence_ids": [
        "evd-0002",
        "evd-0003"
      ],
      "contribution_ids": [
        "con-0001",
        "con-0002"
      ],
      "reason": "The released model family and training objective are explicit."
    },
    {
      "content_role": "why_it_works",
      "availability": "partial",
      "grounding_mode": "claim_evidence_synthesis",
      "source_ids": [
        "sec-0002-p0002",
        "sec-0002-p0006",
        "sec-0002-p0007"
      ],
      "claim_ids": [
        "clm-0001",
        "clm-0003"
      ],
      "evidence_ids": [
        "evd-0002",
        "evd-0003"
      ],
      "contribution_ids": [
        "con-0001",
        "con-0002"
      ],
      "reason": "Longer-training curves support an empirical explanation only."
    },
    {
      "content_role": "design_rationale",
      "availability": "ready",
      "grounding_mode": "claim_evidence_synthesis",
      "source_ids": [
        "sec-0002-p0002",
        "sec-0002-p0006",
        "sec-0002-p0007"
      ],
      "claim_ids": [
        "clm-0001",
        "clm-0003"
      ],
      "evidence_ids": [
        "evd-0002",
        "evd-0003"
      ],
      "contribution_ids": [
        "con-0001",
        "con-0002"
      ],
      "reason": "Inference budget and documented public data ground the high-level rationale."
    },
    {
      "content_role": "evidence_interpretation",
      "availability": "ready",
      "grounding_mode": "claim_evidence_synthesis",
      "source_ids": [
        "fig-0002",
        "tbl-0003",
        "sec-0002-p0006",
        "sec-0025-p0001"
      ],
      "claim_ids": [
        "clm-0001",
        "clm-0002"
      ],
      "evidence_ids": [
        "evd-0001",
        "evd-0003"
      ],
      "contribution_ids": [
        "con-0002"
      ],
      "reason": "Curves and benchmark tables have explicit claim-evidence links."
    },
    {
      "content_role": "practical_implication",
      "availability": "ready",
      "grounding_mode": "claim_synthesis",
      "source_ids": [
        "sec-0002-p0007",
        "sec-0025-p0001"
      ],
      "claim_ids": [
        "clm-0002",
        "clm-0003"
      ],
      "evidence_ids": [
        "evd-0001",
        "evd-0002"
      ],
      "contribution_ids": [
        "con-0001"
      ],
      "reason": "Release and public-data training support a research-access implication."
    },
    {
      "content_role": "limitation",
      "availability": "partial",
      "grounding_mode": "direct_source",
      "source_ids": [
        "sec-0002-p0007",
        "sec-0025-p0001"
      ],
      "claim_ids": [
        "clm-0002",
        "clm-0003"
      ],
      "evidence_ids": [
        "evd-0001",
        "evd-0002"
      ],
      "contribution_ids": [
        "con-0001"
      ],
      "reason": "The source discusses toxicity and bias risks, but not a complete deployment analysis."
    },
    {
      "content_role": "takeaway",
      "availability": "ready",
      "grounding_mode": "claim_evidence_synthesis",
      "source_ids": [
        "sec-0002-p0007",
        "sec-0025-p0001"
      ],
      "claim_ids": [
        "clm-0002",
        "clm-0003"
      ],
      "evidence_ids": [
        "evd-0001",
        "evd-0002"
      ],
      "contribution_ids": [
        "con-0001"
      ],
      "reason": "The reported efficiency comparison can be summarized without architecture causality."
    }
  ],
  "sections": [
    {
      "section_id": "poster-sec-001",
      "narrative_role": "overview",
      "content_roles": [
        "paper_overview"
      ],
      "word_count": 54
    },
    {
      "section_id": "poster-sec-002",
      "narrative_role": "design_rationale",
      "content_roles": [
        "core_contribution",
        "design_rationale",
        "why_it_works"
      ],
      "word_count": 129
    },
    {
      "section_id": "poster-sec-003",
      "narrative_role": "evidence_interpretation",
      "content_roles": [
        "evidence_interpretation"
      ],
      "word_count": 70
    },
    {
      "section_id": "poster-sec-004",
      "narrative_role": "takeaway",
      "content_roles": [
        "limitation",
        "practical_implication",
        "takeaway"
      ],
      "word_count": 96
    }
  ],
  "visuals": [
    {
      "source_id": "fig-0002",
      "role": "highlight_result",
      "section_ids": [
        "poster-sec-003"
      ]
    },
    {
      "source_id": "tbl-0003",
      "role": "compare_results",
      "section_ids": [
        "poster-sec-003"
      ]
    }
  ],
  "abstract_layout_type": "three_column",
  "asset_count": 2,
  "catalog": {
    "artifact_type": "paper2poster.experimental.svg_flow.template_catalog",
    "schema_version": "1.1.0",
    "templates": [
      {
        "template_id": "central_hero_v2",
        "template_version": "2.0.0",
        "family": "central-hero",
        "directory": "central_hero_v2"
      },
      {
        "template_id": "method_heavy_v2",
        "template_version": "2.0.0",
        "family": "method-heavy",
        "directory": "method_heavy_v2"
      },
      {
        "template_id": "result_heavy_v2",
        "template_version": "2.0.0",
        "family": "result-heavy",
        "directory": "result_heavy_v2"
      },
      {
        "template_id": "story_flow_v2",
        "template_version": "2.0.0",
        "family": "story-flow",
        "directory": "story_flow_v2"
      }
    ]
  },
  "constraints": {
    "llama_architecture_causality_forbidden": true,
    "geometry_forbidden": true
  }
}```

Return JSON matching this schema:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$defs": {
    "role": {
      "enum": [
        "paper_overview",
        "core_contribution",
        "why_it_works",
        "design_rationale",
        "evidence_interpretation",
        "practical_implication",
        "limitation",
        "takeaway"
      ]
    },
    "roles": {
      "type": "array",
      "minItems": 1,
      "uniqueItems": true,
      "items": {
        "$ref": "#/$defs/role"
      }
    },
    "selectionOutput": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "selected_template_id",
        "matched_content_roles",
        "rationale",
        "warnings"
      ],
      "properties": {
        "selected_template_id": {
          "type": "string"
        },
        "matched_content_roles": {
          "$ref": "#/$defs/roles"
        },
        "rationale": {
          "type": "string",
          "minLength": 1,
          "maxLength": 800
        },
        "warnings": {
          "type": "array",
          "items": {
            "type": "string",
            "minLength": 1
          }
        }
      }
    }
  },
  "$ref": "#/$defs/selectionOutput"
}```
