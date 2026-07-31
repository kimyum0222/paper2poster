# Flow-rich Slot Assignment

Assign every rich Content Section exactly once to a compatible flow Slot.
Preserve every block, visual, role, and grounding reference. Empty optional
Slots must be listed in `empty_slot_ids`; required Slots cannot be empty.
Choose content type and display role, but never output coordinates, SVG/XML,
asset metadata, or rewritten text.

```json
{
  "document_id": "sha256:1e0651b6810ecba34a3dbc5b5b0209226f889004607c1f203540a48d64e5a93a",
  "template": {
    "template_id": "method_heavy_v2",
    "template_version": "2.0.0",
    "column_count": 3,
    "content_policy": {
      "require_exact_module3_text": false,
      "allow_compression": true,
      "fit_assigned_slots_to_content": true,
      "max_internal_blank_height": 16,
      "max_internal_blank_ratio": 0.18
    },
    "flow_groups": [
      {
        "flow_group_id": "left-flow",
        "column_id": "column-left",
        "slot_ids": [
          "overview-slot",
          "problem-slot",
          "limitation-slot"
        ]
      },
      {
        "flow_group_id": "center-flow",
        "column_id": "column-center",
        "slot_ids": [
          "method-hero-slot",
          "analysis-slot"
        ]
      },
      {
        "flow_group_id": "right-flow",
        "column_id": "column-right",
        "slot_ids": [
          "evidence-interpretation-slot",
          "implication-slot",
          "takeaway-slot"
        ]
      }
    ],
    "slots": [
      {
        "slot_id": "header-slot",
        "placement": "anchored",
        "column_id": null,
        "flow_group_id": null,
        "order": null,
        "span": 3,
        "priority": "hero",
        "allowed_content": [
          "text"
        ],
        "allowed_content_roles": [
          "core_contribution",
          "design_rationale",
          "evidence_interpretation",
          "limitation",
          "paper_overview",
          "practical_implication",
          "takeaway",
          "why_it_works"
        ],
        "preferred_content_roles": [
          "paper_overview"
        ],
        "requirement_policy": "optional",
        "collapse_when_empty": false,
        "empty_height": 0.0,
        "max_visuals": 0,
        "required": false,
        "text_budget": {
          "min_words": 0,
          "target_words": 24,
          "max_words": 36,
          "max_lines": 3,
          "max_bullets": 0,
          "required": false
        },
        "figure_policy": {
          "min_readable_height": 24,
          "max_height": 60,
          "fit": "contain",
          "crop": false
        },
        "assignable": false
      },
      {
        "slot_id": "overview-slot",
        "placement": "flow",
        "column_id": "column-left",
        "flow_group_id": "left-flow",
        "order": 1,
        "span": 1,
        "priority": "primary",
        "allowed_content": [
          "text"
        ],
        "allowed_content_roles": [
          "paper_overview"
        ],
        "preferred_content_roles": [
          "paper_overview"
        ],
        "requirement_policy": "required",
        "collapse_when_empty": false,
        "empty_height": 0.0,
        "max_visuals": 0,
        "required": true,
        "text_budget": {
          "min_words": 45,
          "target_words": 65,
          "max_words": 100,
          "max_lines": 14,
          "max_bullets": 12,
          "required": true
        },
        "figure_policy": {
          "min_readable_height": 40,
          "max_height": 245,
          "fit": "contain",
          "crop": false
        },
        "assignable": true
      },
      {
        "slot_id": "problem-slot",
        "placement": "flow",
        "column_id": "column-left",
        "flow_group_id": "left-flow",
        "order": 2,
        "span": 1,
        "priority": "secondary",
        "allowed_content": [
          "figure",
          "figure_text",
          "result_highlight",
          "text"
        ],
        "allowed_content_roles": [
          "design_rationale",
          "why_it_works"
        ],
        "preferred_content_roles": [
          "why_it_works"
        ],
        "requirement_policy": "optional",
        "collapse_when_empty": true,
        "empty_height": 0.0,
        "max_visuals": 1,
        "required": false,
        "text_budget": {
          "min_words": 0,
          "target_words": 45,
          "max_words": 105,
          "max_lines": 16,
          "max_bullets": 12,
          "required": false
        },
        "figure_policy": {
          "min_readable_height": 40,
          "max_height": 250,
          "fit": "contain",
          "crop": false
        },
        "assignable": true
      },
      {
        "slot_id": "limitation-slot",
        "placement": "flow",
        "column_id": "column-left",
        "flow_group_id": "left-flow",
        "order": 3,
        "span": 1,
        "priority": "secondary",
        "allowed_content": [
          "text"
        ],
        "allowed_content_roles": [
          "limitation"
        ],
        "preferred_content_roles": [
          "limitation"
        ],
        "requirement_policy": "optional",
        "collapse_when_empty": true,
        "empty_height": 0.0,
        "max_visuals": 0,
        "required": false,
        "text_budget": {
          "min_words": 0,
          "target_words": 28,
          "max_words": 55,
          "max_lines": 8,
          "max_bullets": 12,
          "required": false
        },
        "figure_policy": {
          "min_readable_height": 40,
          "max_height": 130,
          "fit": "contain",
          "crop": false
        },
        "assignable": true
      },
      {
        "slot_id": "method-hero-slot",
        "placement": "flow",
        "column_id": "column-center",
        "flow_group_id": "center-flow",
        "order": 1,
        "span": 1,
        "priority": "hero",
        "allowed_content": [
          "figure",
          "figure_text",
          "result_highlight",
          "text"
        ],
        "allowed_content_roles": [
          "core_contribution",
          "design_rationale",
          "why_it_works"
        ],
        "preferred_content_roles": [
          "core_contribution",
          "design_rationale"
        ],
        "requirement_policy": "required",
        "collapse_when_empty": false,
        "empty_height": 0.0,
        "max_visuals": 1,
        "required": true,
        "text_budget": {
          "min_words": 35,
          "target_words": 105,
          "max_words": 220,
          "max_lines": 32,
          "max_bullets": 12,
          "required": true
        },
        "figure_policy": {
          "min_readable_height": 40,
          "max_height": 300,
          "fit": "contain",
          "crop": false
        },
        "assignable": true
      },
      {
        "slot_id": "analysis-slot",
        "placement": "flow",
        "column_id": "column-center",
        "flow_group_id": "center-flow",
        "order": 2,
        "span": 1,
        "priority": "secondary",
        "allowed_content": [
          "figure",
          "figure_text",
          "result_highlight",
          "text"
        ],
        "allowed_content_roles": [
          "design_rationale",
          "why_it_works"
        ],
        "preferred_content_roles": [
          "why_it_works"
        ],
        "requirement_policy": "if_grounded",
        "collapse_when_empty": true,
        "empty_height": 0.0,
        "max_visuals": 1,
        "required": false,
        "text_budget": {
          "min_words": 0,
          "target_words": 45,
          "max_words": 105,
          "max_lines": 16,
          "max_bullets": 12,
          "required": false
        },
        "figure_policy": {
          "min_readable_height": 40,
          "max_height": 200,
          "fit": "contain",
          "crop": false
        },
        "assignable": true
      },
      {
        "slot_id": "evidence-interpretation-slot",
        "placement": "flow",
        "column_id": "column-right",
        "flow_group_id": "right-flow",
        "order": 1,
        "span": 1,
        "priority": "primary",
        "allowed_content": [
          "figure",
          "figure_text",
          "result_highlight",
          "text"
        ],
        "allowed_content_roles": [
          "evidence_interpretation"
        ],
        "preferred_content_roles": [
          "evidence_interpretation"
        ],
        "requirement_policy": "if_grounded",
        "collapse_when_empty": true,
        "empty_height": 0.0,
        "max_visuals": 2,
        "required": false,
        "text_budget": {
          "min_words": 25,
          "target_words": 80,
          "max_words": 180,
          "max_lines": 27,
          "max_bullets": 12,
          "required": false
        },
        "figure_policy": {
          "min_readable_height": 40,
          "max_height": 300,
          "fit": "contain",
          "crop": false
        },
        "assignable": true
      },
      {
        "slot_id": "implication-slot",
        "placement": "flow",
        "column_id": "column-right",
        "flow_group_id": "right-flow",
        "order": 2,
        "span": 1,
        "priority": "secondary",
        "allowed_content": [
          "text"
        ],
        "allowed_content_roles": [
          "practical_implication"
        ],
        "preferred_content_roles": [
          "practical_implication"
        ],
        "requirement_policy": "if_grounded",
        "collapse_when_empty": true,
        "empty_height": 0.0,
        "max_visuals": 0,
        "required": false,
        "text_budget": {
          "min_words": 0,
          "target_words": 32,
          "max_words": 55,
          "max_lines": 8,
          "max_bullets": 12,
          "required": false
        },
        "figure_policy": {
          "min_readable_height": 40,
          "max_height": 130,
          "fit": "contain",
          "crop": false
        },
        "assignable": true
      },
      {
        "slot_id": "takeaway-slot",
        "placement": "flow",
        "column_id": "column-right",
        "flow_group_id": "right-flow",
        "order": 3,
        "span": 1,
        "priority": "secondary",
        "allowed_content": [
          "figure",
          "figure_text",
          "result_highlight",
          "text"
        ],
        "allowed_content_roles": [
          "limitation",
          "practical_implication",
          "takeaway"
        ],
        "preferred_content_roles": [
          "practical_implication"
        ],
        "requirement_policy": "if_grounded",
        "collapse_when_empty": true,
        "empty_height": 0.0,
        "max_visuals": 1,
        "required": false,
        "text_budget": {
          "min_words": 15,
          "target_words": 60,
          "max_words": 130,
          "max_lines": 18,
          "max_bullets": 12,
          "required": false
        },
        "figure_policy": {
          "min_readable_height": 40,
          "max_height": 175,
          "fit": "contain",
          "crop": false
        },
        "assignable": true
      }
    ],
    "agent_geometry_policy": {
      "coordinates_exposed": false,
      "agent_may_output_geometry": false,
      "layout_json_is_geometry_truth": true
    }
  },
  "selection": {
    "artifact_type": "paper2poster.experimental.svg_flow.template_selection",
    "schema_version": "1.1.0",
    "document_id": "sha256:1e0651b6810ecba34a3dbc5b5b0209226f889004607c1f203540a48d64e5a93a",
    "source": {
      "poster_narrative": {
        "path": "poster_narrative.flow.json",
        "sha256": "e294cd1134d933a800ef21867f60d9187978f0593f5a435ece26a5c009d513b9",
        "schema_version": "3.0.0",
        "document_id": "sha256:1e0651b6810ecba34a3dbc5b5b0209226f889004607c1f203540a48d64e5a93a"
      },
      "poster_content": {
        "path": "poster_content.flow.json",
        "sha256": "f874a4559a2ad91c4fc64be8829464075026697742491207d60893d90ef0eee1",
        "schema_version": "4.0.0",
        "document_id": "sha256:1e0651b6810ecba34a3dbc5b5b0209226f889004607c1f203540a48d64e5a93a"
      },
      "poster_spec": {
        "path": "poster_spec.flow.json",
        "sha256": "3dfc6f4cb92e2c3e17c984fac42994c84c1241ba076bccc964895134d33d5a32",
        "schema_version": "2.0.0",
        "document_id": "sha256:1e0651b6810ecba34a3dbc5b5b0209226f889004607c1f203540a48d64e5a93a"
      },
      "poster_assets": {
        "path": "poster_assets.flow.json",
        "sha256": "562568fe2fb29026d9ae1805867a1daf811377088a0193dcc63fe53ead932353",
        "schema_version": "1.0.0",
        "document_id": "sha256:1e0651b6810ecba34a3dbc5b5b0209226f889004607c1f203540a48d64e5a93a"
      },
      "template_catalog": {
        "path": "template_catalog.rich.json",
        "sha256": "5eda9d2fec3eb57373061d1ee4bce219c30c62b1ca1a28b189dcc232744cb6ac",
        "schema_version": "1.1.0",
        "document_id": "sha256:1e0651b6810ecba34a3dbc5b5b0209226f889004607c1f203540a48d64e5a93a"
      }
    },
    "selected_template_id": "method_heavy_v2",
    "selected_template_version": "2.0.0",
    "template_family": "method-heavy",
    "matched_content_roles": [
      "paper_overview",
      "core_contribution",
      "why_it_works",
      "design_rationale",
      "evidence_interpretation",
      "practical_implication",
      "limitation",
      "takeaway"
    ],
    "rationale": "The method-heavy topology prioritizes the residual block and preserves separate capacity for controlled results and scoped closing analysis.",
    "warnings": []
  },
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
  "narrative_sections": [
    {
      "id": "poster-sec-001",
      "purpose": "Summarize degradation, residual learning, and the supported result.",
      "narrative_role": "overview",
      "key_question": "Why does residual learning matter?",
      "visual_requirement": "none",
      "preferred_composition": "text_only",
      "importance": "essential",
      "no_visual_reason": "No selected Figure/Table has a distinct grounded role in this Section.",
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
      "content_intents": [
        {
          "intent_id": "intent-001",
          "content_role": "paper_overview",
          "required": true,
          "coverage_mode": "primary",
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
          "grounding_mode": "claim_evidence_synthesis"
        }
      ]
    },
    {
      "id": "poster-sec-002",
      "purpose": "Explain residual parameterization and its qualified optimization hypothesis.",
      "narrative_role": "mechanism",
      "key_question": "Why can an identity shortcut make deeper models easier to optimize?",
      "visual_requirement": "required",
      "preferred_composition": "visual_lead",
      "importance": "essential",
      "no_visual_reason": null,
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
      "content_intents": [
        {
          "intent_id": "intent-002",
          "content_role": "core_contribution",
          "required": true,
          "coverage_mode": "primary",
          "source_ids": [
            "sec-0002-p0030",
            "fig-0002"
          ],
          "claim_ids": [
            "clm-0001"
          ],
          "evidence_ids": [],
          "contribution_ids": [
            "con-0001"
          ],
          "grounding_mode": "claim_synthesis"
        },
        {
          "intent_id": "intent-003",
          "content_role": "why_it_works",
          "required": true,
          "coverage_mode": "primary",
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
          "grounding_mode": "qualified_hypothesis"
        },
        {
          "intent_id": "intent-004",
          "content_role": "design_rationale",
          "required": true,
          "coverage_mode": "primary",
          "source_ids": [
            "sec-0002-p0030",
            "fig-0002"
          ],
          "claim_ids": [],
          "evidence_ids": [],
          "contribution_ids": [
            "con-0001"
          ],
          "grounding_mode": "direct_source"
        }
      ]
    },
    {
      "id": "poster-sec-003",
      "purpose": "Interpret controlled optimization and recognition evidence.",
      "narrative_role": "evidence_interpretation",
      "key_question": "What do the matched curves and benchmark table establish?",
      "visual_requirement": "required",
      "preferred_composition": "result_grid",
      "importance": "essential",
      "no_visual_reason": null,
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
      "content_intents": [
        {
          "intent_id": "intent-005",
          "content_role": "evidence_interpretation",
          "required": true,
          "coverage_mode": "primary",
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
          "grounding_mode": "claim_evidence_synthesis"
        }
      ]
    },
    {
      "id": "poster-sec-004",
      "purpose": "State transfer implications and preserve the narrow very-deep observation.",
      "narrative_role": "takeaway",
      "key_question": "Where does the result transfer, and what should not be generalized?",
      "visual_requirement": "required",
      "preferred_composition": "text_visual_split",
      "importance": "high",
      "no_visual_reason": null,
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
      "content_intents": [
        {
          "intent_id": "intent-006",
          "content_role": "practical_implication",
          "required": true,
          "coverage_mode": "primary",
          "source_ids": [
            "sec-0001-p0002",
            "sec-0011-p0052",
            "fig-0001"
          ],
          "claim_ids": [
            "clm-0003"
          ],
          "evidence_ids": [
            "evd-0003"
          ],
          "contribution_ids": [
            "con-0002"
          ],
          "grounding_mode": "claim_evidence_synthesis"
        },
        {
          "intent_id": "intent-007",
          "content_role": "limitation",
          "required": true,
          "coverage_mode": "primary",
          "source_ids": [
            "sec-0001-p0002",
            "sec-0011-p0052",
            "fig-0001"
          ],
          "claim_ids": [],
          "evidence_ids": [],
          "contribution_ids": [
            "con-0002"
          ],
          "grounding_mode": "direct_source"
        },
        {
          "intent_id": "intent-008",
          "content_role": "takeaway",
          "required": true,
          "coverage_mode": "primary",
          "source_ids": [
            "sec-0001-p0002",
            "sec-0011-p0052",
            "fig-0001"
          ],
          "claim_ids": [
            "clm-0003"
          ],
          "evidence_ids": [],
          "contribution_ids": [
            "con-0002"
          ],
          "grounding_mode": "claim_synthesis"
        }
      ]
    }
  ],
  "content_sections": [
    {
      "id": "poster-sec-001",
      "title": "Residual Learning at a Glance",
      "title_source_ids": [
        "sec-0002-p0020",
        "sec-0002-p0030"
      ],
      "content_blocks": [
        {
          "block_id": "content-0001",
          "type": "section_lede",
          "text": "Simply stacking more layers can increase training error even when overfitting is not the explanation. Residual learning reframes each stack as a learned change around an identity path. Controlled plain-versus-residual comparisons show that this parameterization eases optimization, while deeper residual models improve recognition under the paper's evaluated architectures and datasets.",
          "content_role": "paper_overview",
          "intent_ids": [
            "intent-001"
          ],
          "coverage_mode": "primary",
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
            "evd-0001"
          ],
          "contribution_ids": [
            "con-0001",
            "con-0002"
          ],
          "budget_status": {
            "status": "within_range",
            "reason": null
          },
          "semantic_field_lineage": [
            "semantic_representation#/paper_story/problem/items/0",
            "semantic_representation#/paper_story/solution/items/0",
            "semantic_representation#/paper_story/evidence/items/0"
          ],
          "budget": {
            "min_words": 45,
            "target_words": 65,
            "max_words": 90,
            "max_bullets": 3,
            "max_lines_hint": 8
          }
        }
      ]
    },
    {
      "id": "poster-sec-002",
      "title": "Learn the Residual",
      "title_source_ids": [
        "sec-0002-p0030"
      ],
      "content_blocks": [
        {
          "block_id": "content-0002",
          "type": "bullet_list",
          "text": "A residual block learns a change to the input and adds the unchanged input through an identity shortcut. This parameterization supplies a simple building block for substantially deeper networks without adding parameters or substantial computation to identity shortcuts.",
          "content_role": "core_contribution",
          "intent_ids": [
            "intent-002"
          ],
          "coverage_mode": "primary",
          "grounding_mode": "claim_synthesis",
          "source_ids": [
            "sec-0002-p0030",
            "fig-0002"
          ],
          "claim_ids": [
            "clm-0001"
          ],
          "evidence_ids": [],
          "contribution_ids": [
            "con-0001"
          ],
          "budget_status": {
            "status": "within_range",
            "reason": null
          },
          "semantic_field_lineage": [
            "semantic_representation#/contributions/0",
            "semantic_representation#/paper_story/solution/items/0"
          ],
          "budget": {
            "min_words": 25,
            "target_words": 40,
            "max_words": 60,
            "max_bullets": 3,
            "max_lines_hint": 6
          }
        },
        {
          "block_id": "content-0003",
          "type": "section_lede",
          "text": "If the desired mapping is close to identity, the authors hypothesize that driving a residual toward zero may be easier than fitting the full mapping directly. The matched optimization evidence is consistent with this explanation, but it does not establish a universal causal mechanism for every deep architecture.",
          "content_role": "why_it_works",
          "intent_ids": [
            "intent-003"
          ],
          "coverage_mode": "primary",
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
          "budget_status": {
            "status": "within_range",
            "reason": null
          },
          "semantic_field_lineage": [
            "semantic_representation#/paper_story/key_insight/items/0",
            "semantic_representation#/evidence_map/evidence/0"
          ],
          "budget": {
            "min_words": 30,
            "target_words": 50,
            "max_words": 70,
            "max_bullets": 3,
            "max_lines_hint": 7
          }
        },
        {
          "block_id": "content-0004",
          "type": "method_steps",
          "text": "The identity shortcut preserves a direct signal path while the stacked layers focus on the residual. For deeper bottleneck designs, projection shortcuts are used only when dimensions change, keeping the central residual formulation practical at scale.",
          "content_role": "design_rationale",
          "intent_ids": [
            "intent-004"
          ],
          "coverage_mode": "primary",
          "grounding_mode": "direct_source",
          "source_ids": [
            "sec-0002-p0030",
            "fig-0002"
          ],
          "claim_ids": [],
          "evidence_ids": [],
          "contribution_ids": [
            "con-0001"
          ],
          "budget_status": {
            "status": "within_range",
            "reason": null
          },
          "semantic_field_lineage": [
            "semantic_representation#/paper_story/solution/items/0",
            "semantic_representation#/contributions/0"
          ],
          "budget": {
            "min_words": 20,
            "target_words": 35,
            "max_words": 55,
            "max_bullets": 3,
            "max_lines_hint": 6
          }
        },
        {
          "block_id": "content-0005",
          "type": "figure_caption",
          "text": "The residual block learns a change while the identity path carries the input forward.",
          "content_role": "core_contribution",
          "intent_ids": [
            "intent-002"
          ],
          "coverage_mode": "caption_support",
          "grounding_mode": "claim_synthesis",
          "source_ids": [
            "fig-0002",
            "sec-0002-p0030"
          ],
          "claim_ids": [
            "clm-0001"
          ],
          "evidence_ids": [],
          "contribution_ids": [
            "con-0001"
          ],
          "budget_status": {
            "status": "insufficient_grounded_content",
            "reason": "The grounded visual caption is intentionally shorter than the role-level prose target."
          },
          "semantic_field_lineage": [
            "semantic_representation#/content_elements/7",
            "semantic_representation#/evidence_map/claims/0"
          ],
          "visual_source_id": "fig-0002",
          "budget": {
            "min_words": 25,
            "target_words": 40,
            "max_words": 60,
            "max_bullets": 3,
            "max_lines_hint": 6
          }
        }
      ]
    },
    {
      "id": "poster-sec-003",
      "title": "Evidence: Optimization and Accuracy",
      "title_source_ids": [
        "sec-0002-p0032"
      ],
      "content_blocks": [
        {
          "block_id": "content-0006",
          "type": "result_highlight",
          "text": "Matched training curves show the deeper plain model degrading while its residual counterpart optimizes effectively. Recognition tables then show gains from increased residual depth. Together, these results connect the parameterization to easier optimization and improved accuracy in the evaluated ImageNet and CIFAR settings, rather than proving that depth alone always helps.",
          "content_role": "evidence_interpretation",
          "intent_ids": [
            "intent-005"
          ],
          "coverage_mode": "primary",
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
          "budget_status": {
            "status": "within_range",
            "reason": null
          },
          "semantic_field_lineage": [
            "semantic_representation#/evidence_map/claims/0",
            "semantic_representation#/evidence_map/claims/1",
            "semantic_representation#/evidence_map/evidence/0",
            "semantic_representation#/evidence_map/evidence/1"
          ],
          "budget": {
            "min_words": 25,
            "target_words": 40,
            "max_words": 60,
            "max_bullets": 3,
            "max_lines_hint": 6
          }
        },
        {
          "block_id": "content-0007",
          "type": "figure_caption",
          "text": "Matched curves show residual networks reversing the degradation pattern seen in deeper plain networks.",
          "content_role": "evidence_interpretation",
          "intent_ids": [
            "intent-005"
          ],
          "coverage_mode": "caption_support",
          "grounding_mode": "claim_evidence_synthesis",
          "source_ids": [
            "fig-0004",
            "sec-0002-p0032"
          ],
          "claim_ids": [
            "clm-0001"
          ],
          "evidence_ids": [
            "evd-0001"
          ],
          "contribution_ids": [
            "con-0002"
          ],
          "budget_status": {
            "status": "insufficient_grounded_content",
            "reason": "The grounded visual caption is intentionally shorter than the role-level prose target."
          },
          "semantic_field_lineage": [
            "semantic_representation#/content_elements/9",
            "semantic_representation#/evidence_map/evidence/0"
          ],
          "visual_source_id": "fig-0004",
          "budget": {
            "min_words": 25,
            "target_words": 40,
            "max_words": 60,
            "max_bullets": 3,
            "max_lines_hint": 6
          }
        },
        {
          "block_id": "content-0008",
          "type": "figure_caption",
          "text": "Reported recognition errors compare deeper residual variants with prior systems and shallower counterparts.",
          "content_role": "evidence_interpretation",
          "intent_ids": [
            "intent-005"
          ],
          "coverage_mode": "caption_support",
          "grounding_mode": "claim_evidence_synthesis",
          "source_ids": [
            "tbl-0003",
            "sec-0002-p0032"
          ],
          "claim_ids": [
            "clm-0002"
          ],
          "evidence_ids": [
            "evd-0002"
          ],
          "contribution_ids": [
            "con-0002"
          ],
          "budget_status": {
            "status": "insufficient_grounded_content",
            "reason": "The grounded visual caption is intentionally shorter than the role-level prose target."
          },
          "semantic_field_lineage": [
            "semantic_representation#/content_elements/14",
            "semantic_representation#/evidence_map/evidence/1"
          ],
          "visual_source_id": "tbl-0003",
          "budget": {
            "min_words": 25,
            "target_words": 40,
            "max_words": 60,
            "max_bullets": 3,
            "max_lines_hint": 6
          }
        }
      ]
    },
    {
      "id": "poster-sec-004",
      "title": "Transfer, Scope, Takeaway",
      "title_source_ids": [
        "sec-0001-p0002",
        "sec-0011-p0052"
      ],
      "content_blocks": [
        {
          "block_id": "content-0009",
          "type": "bullet_list",
          "text": "Residual representations transfer beyond classification: the reported detection and localization comparisons support their use as reusable visual backbones. The practical implication is a trainable deep representation family, not merely a single classifier architecture.",
          "content_role": "practical_implication",
          "intent_ids": [
            "intent-006"
          ],
          "coverage_mode": "primary",
          "grounding_mode": "claim_evidence_synthesis",
          "source_ids": [
            "sec-0001-p0002",
            "sec-0011-p0052",
            "fig-0001"
          ],
          "claim_ids": [
            "clm-0003"
          ],
          "evidence_ids": [
            "evd-0003"
          ],
          "contribution_ids": [
            "con-0002"
          ],
          "budget_status": {
            "status": "within_range",
            "reason": null
          },
          "semantic_field_lineage": [
            "semantic_representation#/paper_story/impact/items/0",
            "semantic_representation#/evidence_map/evidence/2"
          ],
          "budget": {
            "min_words": 20,
            "target_words": 32,
            "max_words": 45,
            "max_bullets": 2,
            "max_lines_hint": 5
          }
        },
        {
          "block_id": "content-0010",
          "type": "bullet_list",
          "text": "The very-deep experiment is a narrow observation within the reported setting. It shows that the residual formulation can converge at extreme depth there; it should not be generalized into a universal depth limit or a guarantee for unrelated architectures.",
          "content_role": "limitation",
          "intent_ids": [
            "intent-007"
          ],
          "coverage_mode": "primary",
          "grounding_mode": "direct_source",
          "source_ids": [
            "sec-0001-p0002",
            "sec-0011-p0052",
            "fig-0001"
          ],
          "claim_ids": [],
          "evidence_ids": [],
          "contribution_ids": [
            "con-0002"
          ],
          "budget_status": {
            "status": "within_range",
            "reason": null
          },
          "semantic_field_lineage": [
            "semantic_representation#/contributions/1"
          ],
          "budget": {
            "min_words": 15,
            "target_words": 28,
            "max_words": 45,
            "max_bullets": 2,
            "max_lines_hint": 5
          }
        },
        {
          "block_id": "content-0011",
          "type": "takeaway",
          "text": "Residual representations can serve as reusable visual backbones, but their value should be judged through matched optimization and downstream task evidence rather than depth alone.",
          "content_role": "takeaway",
          "intent_ids": [
            "intent-008"
          ],
          "coverage_mode": "primary",
          "grounding_mode": "claim_synthesis",
          "source_ids": [
            "sec-0001-p0002",
            "sec-0011-p0052",
            "fig-0001"
          ],
          "claim_ids": [
            "clm-0003"
          ],
          "evidence_ids": [],
          "contribution_ids": [
            "con-0002"
          ],
          "budget_status": {
            "status": "insufficient_grounded_content",
            "reason": "The grounded visual caption is intentionally shorter than the role-level prose target."
          },
          "semantic_field_lineage": [
            "semantic_representation#/paper_story/impact/items/0",
            "semantic_representation#/evidence_map/claims/2"
          ],
          "budget": {
            "min_words": 15,
            "target_words": 25,
            "max_words": 35,
            "max_bullets": 2,
            "max_lines_hint": 4
          }
        },
        {
          "block_id": "content-0012",
          "type": "figure_caption",
          "text": "The plain-network curves expose the degradation problem that residual parameterization is designed to address.",
          "content_role": "limitation",
          "intent_ids": [
            "intent-007"
          ],
          "coverage_mode": "caption_support",
          "grounding_mode": "direct_source",
          "source_ids": [
            "fig-0001",
            "sec-0011-p0052"
          ],
          "claim_ids": [],
          "evidence_ids": [],
          "contribution_ids": [
            "con-0002"
          ],
          "budget_status": {
            "status": "insufficient_grounded_content",
            "reason": "The grounded visual caption is intentionally shorter than the role-level prose target."
          },
          "semantic_field_lineage": [
            "semantic_representation#/content_elements/6",
            "semantic_representation#/contributions/1"
          ],
          "visual_source_id": "fig-0001",
          "budget": {
            "min_words": 15,
            "target_words": 28,
            "max_words": 45,
            "max_bullets": 2,
            "max_lines_hint": 5
          }
        }
      ]
    }
  ],
  "visual_story": [
    {
      "source_id": "fig-0002",
      "role": "explain_method",
      "reason": "The residual block exposes the learned residual and identity shortcut.",
      "section_ids": [
        "poster-sec-002"
      ],
      "importance": "essential",
      "claim_ids": [
        "clm-0001"
      ],
      "evidence_ids": [
        "evd-0001"
      ]
    },
    {
      "source_id": "fig-0004",
      "role": "compare_results",
      "reason": "Matched-depth curves compare plain and residual optimization.",
      "section_ids": [
        "poster-sec-003"
      ],
      "importance": "essential",
      "claim_ids": [
        "clm-0001"
      ],
      "evidence_ids": [
        "evd-0001"
      ]
    },
    {
      "source_id": "tbl-0003",
      "role": "highlight_result",
      "reason": "The table grounds the reported recognition results.",
      "section_ids": [
        "poster-sec-003"
      ],
      "importance": "essential",
      "claim_ids": [
        "clm-0002"
      ],
      "evidence_ids": [
        "evd-0002"
      ]
    },
    {
      "source_id": "fig-0001",
      "role": "establish_problem",
      "reason": "The degradation curves delimit the optimization problem addressed by residual learning.",
      "section_ids": [
        "poster-sec-004"
      ],
      "importance": "high",
      "claim_ids": [
        "clm-0001"
      ],
      "evidence_ids": [
        "evd-0001"
      ]
    }
  ],
  "assets": [
    {
      "source_id": "fig-0002",
      "asset_type": "figure",
      "path": "figures/figure-2-p0002-002.png",
      "media_type": "image/png",
      "sha256": "38f9457de2fe02688a7c8b8850f33339852ea6a1a4403b41fa08364eccc7d8f4",
      "width_px": 394,
      "height_px": 248,
      "aspect_ratio": 1.58871
    },
    {
      "source_id": "fig-0004",
      "asset_type": "figure",
      "path": "figures/figure-4-p0005-004.png",
      "media_type": "image/png",
      "sha256": "eb8ee4dd45c9d0eae9a280c094e2623976b7a5fc0f78e83cf4b94597bb447421",
      "width_px": 1233,
      "height_px": 435,
      "aspect_ratio": 2.834483
    },
    {
      "source_id": "tbl-0003",
      "asset_type": "table",
      "path": "tables/table-3-p0006-003.png",
      "media_type": "image/png",
      "sha256": "8c74cf7454656bf39efeda5cf54637e2a3fbb1a44f2bd75e7c33c81b81b340ae",
      "width_px": 467,
      "height_px": 403,
      "aspect_ratio": 1.158809
    },
    {
      "source_id": "fig-0001",
      "asset_type": "figure",
      "path": "figures/figure-1-p0001-001.png",
      "media_type": "image/png",
      "sha256": "f9cf9a1dee1a3e386285b1b45d226a2acd25e004f7dee2380dda8bdb1fb231d9",
      "width_px": 708,
      "height_px": 267,
      "aspect_ratio": 2.651685
    }
  ]
}```

Return JSON matching this schema:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$defs": {
    "assignment": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "slot_id",
        "section_id",
        "content_type",
        "content_block_ids",
        "content_roles",
        "visual_source_ids",
        "display_role",
        "priority",
        "required",
        "rationale",
        "source_refs"
      ],
      "properties": {
        "slot_id": {
          "type": "string"
        },
        "section_id": {
          "type": "string"
        },
        "content_type": {
          "enum": [
            "text",
            "figure",
            "figure_text",
            "result_highlight"
          ]
        },
        "content_block_ids": {
          "type": "array",
          "minItems": 1,
          "uniqueItems": true,
          "items": {
            "type": "string"
          }
        },
        "content_roles": {
          "type": "array",
          "minItems": 1,
          "uniqueItems": true,
          "items": {
            "$ref": "#/$defs/role"
          }
        },
        "visual_source_ids": {
          "type": "array",
          "maxItems": 4,
          "uniqueItems": true,
          "items": {
            "type": "string"
          }
        },
        "display_role": {
          "enum": [
            "hero",
            "primary",
            "supporting",
            "comparison",
            "result_highlight",
            "text_only"
          ]
        },
        "priority": {
          "enum": [
            "supporting",
            "secondary",
            "primary",
            "hero"
          ]
        },
        "required": {
          "type": "boolean"
        },
        "rationale": {
          "type": "string",
          "minLength": 1,
          "maxLength": 800
        },
        "source_refs": {
          "$ref": "#/$defs/refs"
        }
      }
    },
    "assignmentOutput": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "hero_slot_id",
        "assignments",
        "empty_slot_ids"
      ],
      "properties": {
        "hero_slot_id": {
          "type": "string"
        },
        "assignments": {
          "type": "array",
          "minItems": 1,
          "items": {
            "$ref": "#/$defs/assignment"
          }
        },
        "empty_slot_ids": {
          "type": "array",
          "uniqueItems": true,
          "items": {
            "type": "string"
          }
        }
      }
    },
    "refs": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "source_ids",
        "claim_ids",
        "evidence_ids",
        "contribution_ids"
      ],
      "properties": {
        "source_ids": {
          "type": "array",
          "minItems": 1,
          "uniqueItems": true,
          "items": {
            "type": "string"
          }
        },
        "claim_ids": {
          "type": "array",
          "uniqueItems": true,
          "items": {
            "type": "string"
          }
        },
        "evidence_ids": {
          "type": "array",
          "uniqueItems": true,
          "items": {
            "type": "string"
          }
        },
        "contribution_ids": {
          "type": "array",
          "uniqueItems": true,
          "items": {
            "type": "string"
          }
        }
      }
    },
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
    }
  },
  "$ref": "#/$defs/assignmentOutput"
}```
