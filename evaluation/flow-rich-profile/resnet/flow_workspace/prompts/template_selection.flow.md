# Flow-rich Template Selection

Select one catalogued v2 SVG Flow template using the validated Narrative,
Content, Spec, and Assets summaries below. Prefer the topology that matches
the paper's dominant communication need and selected visuals. Do not output
coordinates, SVG/XML, new paper claims, or rewritten copy. `matched_content_roles`
must name only roles actually covered by the rich Content artifact.

```json
{
  "document_id": "sha256:1e0651b6810ecba34a3dbc5b5b0209226f889004607c1f203540a48d64e5a93a",
  "story_archetype": "method_first",
  "content_capabilities": [
    {
      "content_role": "paper_overview",
      "availability": "ready",
      "grounding_mode": "claim_evidence_synthesis",
      "source_ids": [
        "sec-0001-p0001",
        "sec-0002-p0020",
        "sec-0002-p0030",
        "sec-0002-p0032"
      ],
      "claim_ids": [
        "clm-0001",
        "clm-0002"
      ],
      "evidence_ids": [
        "evd-0001",
        "evd-0002"
      ],
      "contribution_ids": [
        "con-0001",
        "con-0002"
      ],
      "reason": "Problem, method, and findings are explicit."
    },
    {
      "content_role": "core_contribution",
      "availability": "ready",
      "grounding_mode": "claim_synthesis",
      "source_ids": [
        "sec-0002-p0030",
        "fig-0002"
      ],
      "claim_ids": [
        "clm-0001"
      ],
      "evidence_ids": [
        "evd-0001"
      ],
      "contribution_ids": [
        "con-0001"
      ],
      "reason": "Residual parameterization and identity shortcuts are explicit."
    },
    {
      "content_role": "why_it_works",
      "availability": "partial",
      "grounding_mode": "qualified_hypothesis",
      "source_ids": [
        "sec-0002-p0030",
        "fig-0002"
      ],
      "claim_ids": [
        "clm-0001"
      ],
      "evidence_ids": [
        "evd-0001"
      ],
      "contribution_ids": [
        "con-0001"
      ],
      "reason": "The near-zero residual explanation is a qualified optimization hypothesis."
    },
    {
      "content_role": "design_rationale",
      "availability": "ready",
      "grounding_mode": "claim_synthesis",
      "source_ids": [
        "sec-0002-p0030",
        "fig-0002"
      ],
      "claim_ids": [
        "clm-0001"
      ],
      "evidence_ids": [
        "evd-0001"
      ],
      "contribution_ids": [
        "con-0001"
      ],
      "reason": "Identity shortcuts and bottleneck efficiency are grounded design choices."
    },
    {
      "content_role": "evidence_interpretation",
      "availability": "ready",
      "grounding_mode": "claim_evidence_synthesis",
      "source_ids": [
        "sec-0002-p0032",
        "fig-0004",
        "tbl-0003"
      ],
      "claim_ids": [
        "clm-0001",
        "clm-0002"
      ],
      "evidence_ids": [
        "evd-0001",
        "evd-0002"
      ],
      "contribution_ids": [
        "con-0002"
      ],
      "reason": "Matched curves and benchmark evidence have explicit links."
    },
    {
      "content_role": "practical_implication",
      "availability": "ready",
      "grounding_mode": "claim_evidence_synthesis",
      "source_ids": [
        "sec-0001-p0002",
        "sec-0011-p0052",
        "fig-0001"
      ],
      "claim_ids": [
        "clm-0001",
        "clm-0003"
      ],
      "evidence_ids": [
        "evd-0001",
        "evd-0003"
      ],
      "contribution_ids": [
        "con-0002"
      ],
      "reason": "Transfer evidence supports use as a recognition backbone."
    },
    {
      "content_role": "limitation",
      "availability": "partial",
      "grounding_mode": "direct_source",
      "source_ids": [
        "sec-0001-p0002",
        "sec-0011-p0052",
        "fig-0001"
      ],
      "claim_ids": [
        "clm-0001",
        "clm-0003"
      ],
      "evidence_ids": [
        "evd-0001",
        "evd-0003"
      ],
      "contribution_ids": [
        "con-0002"
      ],
      "reason": "Only a narrow very-deep experiment supports the scoped observation."
    },
    {
      "content_role": "takeaway",
      "availability": "ready",
      "grounding_mode": "claim_evidence_synthesis",
      "source_ids": [
        "sec-0001-p0002",
        "sec-0011-p0052",
        "fig-0001"
      ],
      "claim_ids": [
        "clm-0001",
        "clm-0003"
      ],
      "evidence_ids": [
        "evd-0001",
        "evd-0003"
      ],
      "contribution_ids": [
        "con-0002"
      ],
      "reason": "The optimization contribution can be summarized without a universal depth claim."
    }
  ],
  "sections": [
    {
      "section_id": "poster-sec-001",
      "narrative_role": "overview",
      "content_roles": [
        "paper_overview"
      ],
      "word_count": 50
    },
    {
      "section_id": "poster-sec-002",
      "narrative_role": "mechanism",
      "content_roles": [
        "core_contribution",
        "design_rationale",
        "why_it_works"
      ],
      "word_count": 136
    },
    {
      "section_id": "poster-sec-003",
      "narrative_role": "evidence_interpretation",
      "content_roles": [
        "evidence_interpretation"
      ],
      "word_count": 78
    },
    {
      "section_id": "poster-sec-004",
      "narrative_role": "takeaway",
      "content_roles": [
        "limitation",
        "practical_implication",
        "takeaway"
      ],
      "word_count": 111
    }
  ],
  "visuals": [
    {
      "source_id": "fig-0002",
      "role": "explain_method",
      "section_ids": [
        "poster-sec-002"
      ]
    },
    {
      "source_id": "fig-0004",
      "role": "compare_results",
      "section_ids": [
        "poster-sec-003"
      ]
    },
    {
      "source_id": "tbl-0003",
      "role": "highlight_result",
      "section_ids": [
        "poster-sec-003"
      ]
    },
    {
      "source_id": "fig-0001",
      "role": "establish_problem",
      "section_ids": [
        "poster-sec-004"
      ]
    }
  ],
  "abstract_layout_type": "central_method",
  "asset_count": 4,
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
