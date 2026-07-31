# Flow-rich Template Selection

Select one catalogued v2 SVG Flow template using the validated Narrative,
Content, Spec, and Assets summaries below. Prefer the topology that matches
the paper's dominant communication need and selected visuals. Do not output
coordinates, SVG/XML, new paper claims, or rewritten copy. `matched_content_roles`
must name only roles actually covered by the rich Content artifact.

```json
{
  "document_id": "sha256:f285b0971ae4a790e402fb93966bed3adde2cf0a04977d08b2b40d6ab0cace69",
  "story_archetype": "system_pipeline",
  "content_capabilities": [
    {
      "content_role": "paper_overview",
      "availability": "ready",
      "grounding_mode": "claim_evidence_synthesis",
      "source_ids": [
        "sec-0002-p0006",
        "sec-0002-p0007",
        "sec-0002-p0008",
        "sec-0010-p0001"
      ],
      "claim_ids": [
        "clm-0001",
        "clm-0002",
        "clm-0003"
      ],
      "evidence_ids": [
        "evd-0001",
        "evd-0003"
      ],
      "contribution_ids": [
        "con-0001",
        "con-0002"
      ],
      "reason": "Problem, approach, and evaluated impact are all present."
    },
    {
      "content_role": "core_contribution",
      "availability": "ready",
      "grounding_mode": "claim_synthesis",
      "source_ids": [
        "sec-0002-p0007",
        "fig-0001"
      ],
      "claim_ids": [
        "clm-0001"
      ],
      "evidence_ids": [
        "evd-0003"
      ],
      "contribution_ids": [
        "con-0001"
      ],
      "reason": "The interleaved prompting contribution is explicit."
    },
    {
      "content_role": "why_it_works",
      "availability": "ready",
      "grounding_mode": "claim_evidence_synthesis",
      "source_ids": [
        "sec-0002-p0007",
        "fig-0001"
      ],
      "claim_ids": [
        "clm-0001"
      ],
      "evidence_ids": [
        "evd-0003"
      ],
      "contribution_ids": [
        "con-0001"
      ],
      "reason": "The closed-loop grounding explanation is linked to trajectory evidence."
    },
    {
      "content_role": "design_rationale",
      "availability": "ready",
      "grounding_mode": "claim_evidence_synthesis",
      "source_ids": [
        "sec-0002-p0007",
        "fig-0001"
      ],
      "claim_ids": [
        "clm-0001"
      ],
      "evidence_ids": [
        "evd-0003"
      ],
      "contribution_ids": [
        "con-0001"
      ],
      "reason": "Interleaving is supported as a unified trajectory design choice."
    },
    {
      "content_role": "evidence_interpretation",
      "availability": "ready",
      "grounding_mode": "claim_evidence_synthesis",
      "source_ids": [
        "sec-0002-p0008",
        "tbl-0001"
      ],
      "claim_ids": [
        "clm-0002"
      ],
      "evidence_ids": [
        "evd-0001"
      ],
      "contribution_ids": [
        "con-0002"
      ],
      "reason": "Cross-task comparisons have linked claim and evidence records."
    },
    {
      "content_role": "practical_implication",
      "availability": "ready",
      "grounding_mode": "claim_synthesis",
      "source_ids": [
        "sec-0010-p0001",
        "sec-0002-p0006",
        "sec-0002-p0008",
        "tbl-0002"
      ],
      "claim_ids": [
        "clm-0002",
        "clm-0003"
      ],
      "evidence_ids": [
        "evd-0001",
        "evd-0003"
      ],
      "contribution_ids": [
        "con-0002"
      ],
      "reason": "Inspectable trajectories support correction and tool-use implications."
    },
    {
      "content_role": "limitation",
      "availability": "ready",
      "grounding_mode": "claim_evidence_synthesis",
      "source_ids": [
        "sec-0010-p0001",
        "sec-0002-p0006",
        "sec-0002-p0008",
        "tbl-0002"
      ],
      "claim_ids": [
        "clm-0002",
        "clm-0003"
      ],
      "evidence_ids": [
        "evd-0001",
        "evd-0003"
      ],
      "contribution_ids": [
        "con-0002"
      ],
      "reason": "The source records reasoning, retrieval, and demonstration limitations."
    },
    {
      "content_role": "takeaway",
      "availability": "ready",
      "grounding_mode": "claim_evidence_synthesis",
      "source_ids": [
        "sec-0010-p0001",
        "sec-0002-p0006",
        "sec-0002-p0008",
        "tbl-0002"
      ],
      "claim_ids": [
        "clm-0002",
        "clm-0003"
      ],
      "evidence_ids": [
        "evd-0001",
        "evd-0003"
      ],
      "contribution_ids": [
        "con-0002"
      ],
      "reason": "The central result can be summarized without claiming failures are eliminated."
    }
  ],
  "sections": [
    {
      "section_id": "poster-sec-001",
      "narrative_role": "overview",
      "content_roles": [
        "paper_overview"
      ],
      "word_count": 51
    },
    {
      "section_id": "poster-sec-002",
      "narrative_role": "mechanism",
      "content_roles": [
        "core_contribution",
        "design_rationale",
        "why_it_works"
      ],
      "word_count": 130
    },
    {
      "section_id": "poster-sec-003",
      "narrative_role": "evidence_interpretation",
      "content_roles": [
        "evidence_interpretation"
      ],
      "word_count": 55
    },
    {
      "section_id": "poster-sec-004",
      "narrative_role": "takeaway",
      "content_roles": [
        "limitation",
        "practical_implication",
        "takeaway"
      ],
      "word_count": 108
    }
  ],
  "visuals": [
    {
      "source_id": "fig-0001",
      "role": "illustrate_pipeline",
      "section_ids": [
        "poster-sec-002"
      ]
    },
    {
      "source_id": "tbl-0001",
      "role": "show_evidence",
      "section_ids": [
        "poster-sec-003"
      ]
    },
    {
      "source_id": "tbl-0002",
      "role": "compare_results",
      "section_ids": [
        "poster-sec-004"
      ]
    }
  ],
  "abstract_layout_type": "story_flow",
  "asset_count": 3,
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
