# Flow-rich Slot Assignment

Assign every rich Content Section exactly once to a compatible flow Slot.
Preserve every block, visual, role, and grounding reference. Empty optional
Slots must be listed in `empty_slot_ids`; required Slots cannot be empty.
Choose content type and display role, but never output coordinates, SVG/XML,
asset metadata, or rewritten text.

```json
{
  "document_id": "sha256:f285b0971ae4a790e402fb93966bed3adde2cf0a04977d08b2b40d6ab0cace69",
  "template": {
    "template_id": "central_hero_v2",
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
        "order": 2,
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
          "max_height": 150,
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
          "core_contribution"
        ],
        "requirement_policy": "required",
        "collapse_when_empty": false,
        "empty_height": 0.0,
        "max_visuals": 1,
        "required": true,
        "text_budget": {
          "min_words": 35,
          "target_words": 95,
          "max_words": 210,
          "max_lines": 30,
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
        "max_visuals": 0,
        "required": false,
        "text_budget": {
          "min_words": 0,
          "target_words": 45,
          "max_words": 100,
          "max_lines": 14,
          "max_bullets": 12,
          "required": false
        },
        "figure_policy": {
          "min_readable_height": 40,
          "max_height": 205,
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
          "target_words": 75,
          "max_words": 170,
          "max_lines": 25,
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
          "max_height": 145,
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
        "priority": "supporting",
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
          "takeaway"
        ],
        "requirement_policy": "if_grounded",
        "collapse_when_empty": true,
        "empty_height": 0.0,
        "max_visuals": 1,
        "required": false,
        "text_budget": {
          "min_words": 15,
          "target_words": 65,
          "max_words": 135,
          "max_lines": 18,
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
    "document_id": "sha256:f285b0971ae4a790e402fb93966bed3adde2cf0a04977d08b2b40d6ab0cace69",
    "source": {
      "poster_narrative": {
        "path": "poster_narrative.flow.json",
        "sha256": "a573bd72191216088c23372d2646031a235435517d314ea26b4da9feac6ba798",
        "schema_version": "3.0.0",
        "document_id": "sha256:f285b0971ae4a790e402fb93966bed3adde2cf0a04977d08b2b40d6ab0cace69"
      },
      "poster_content": {
        "path": "poster_content.flow.json",
        "sha256": "59dcdc1af35666afd4dffa65b3797a85a6dbdd2d64c419efc91ca10ec2302d6d",
        "schema_version": "4.0.0",
        "document_id": "sha256:f285b0971ae4a790e402fb93966bed3adde2cf0a04977d08b2b40d6ab0cace69"
      },
      "poster_spec": {
        "path": "poster_spec.flow.json",
        "sha256": "06654897e7191f2a9d2cef1cef2aa8df06253eb0d0bf4ff7ea571bdb7e78bfb8",
        "schema_version": "2.0.0",
        "document_id": "sha256:f285b0971ae4a790e402fb93966bed3adde2cf0a04977d08b2b40d6ab0cace69"
      },
      "poster_assets": {
        "path": "poster_assets.flow.json",
        "sha256": "e04f6d63ca49ced1b24e05ff8414be06173d1231dfc1340518ca7d9795899104",
        "schema_version": "1.0.0",
        "document_id": "sha256:f285b0971ae4a790e402fb93966bed3adde2cf0a04977d08b2b40d6ab0cace69"
      },
      "template_catalog": {
        "path": "template_catalog.rich.json",
        "sha256": "5eda9d2fec3eb57373061d1ee4bce219c30c62b1ca1a28b189dcc232744cb6ac",
        "schema_version": "1.1.0",
        "document_id": "sha256:f285b0971ae4a790e402fb93966bed3adde2cf0a04977d08b2b40d6ab0cace69"
      }
    },
    "selected_template_id": "central_hero_v2",
    "selected_template_version": "2.0.0",
    "template_family": "central-hero",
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
    "rationale": "The central-hero topology gives the grounded interaction trajectory the focal method position while keeping overview and evidence in independent reading columns.",
    "warnings": []
  },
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
  "narrative_sections": [
    {
      "id": "poster-sec-001",
      "purpose": "Orient the reader to the problem, approach, and grounded outcome.",
      "narrative_role": "overview",
      "key_question": "What did ReAct change and what did the evaluations establish?",
      "visual_requirement": "none",
      "preferred_composition": "text_only",
      "importance": "essential",
      "no_visual_reason": "No selected Figure/Table has a distinct grounded role in this Section.",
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
      "content_intents": [
        {
          "intent_id": "intent-001",
          "content_role": "paper_overview",
          "required": true,
          "coverage_mode": "primary",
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
          "grounding_mode": "claim_evidence_synthesis"
        }
      ]
    },
    {
      "id": "poster-sec-002",
      "purpose": "Explain the contribution, grounded loop, and interleaving choice.",
      "narrative_role": "mechanism",
      "key_question": "How does the reasoning-action-observation loop work?",
      "visual_requirement": "required",
      "preferred_composition": "visual_lead",
      "importance": "essential",
      "no_visual_reason": null,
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
      "content_intents": [
        {
          "intent_id": "intent-002",
          "content_role": "core_contribution",
          "required": true,
          "coverage_mode": "primary",
          "source_ids": [
            "sec-0002-p0007",
            "fig-0001"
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
          "grounding_mode": "claim_evidence_synthesis"
        },
        {
          "intent_id": "intent-004",
          "content_role": "design_rationale",
          "required": true,
          "coverage_mode": "primary",
          "source_ids": [
            "sec-0002-p0007",
            "fig-0001"
          ],
          "claim_ids": [],
          "evidence_ids": [
            "evd-0003"
          ],
          "contribution_ids": [
            "con-0001"
          ],
          "grounding_mode": "claim_evidence_synthesis"
        }
      ]
    },
    {
      "id": "poster-sec-003",
      "purpose": "Interpret the cross-task evidence without overstating it.",
      "narrative_role": "evidence_interpretation",
      "key_question": "What do the reported comparisons support?",
      "visual_requirement": "required",
      "preferred_composition": "highlight_with_evidence",
      "importance": "essential",
      "no_visual_reason": null,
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
      "content_intents": [
        {
          "intent_id": "intent-005",
          "content_role": "evidence_interpretation",
          "required": true,
          "coverage_mode": "primary",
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
          "grounding_mode": "claim_evidence_synthesis"
        }
      ]
    },
    {
      "id": "poster-sec-004",
      "purpose": "Close with the practical implication, bounded limitation, and takeaway.",
      "narrative_role": "takeaway",
      "key_question": "What should a reader retain, and what remains limited?",
      "visual_requirement": "required",
      "preferred_composition": "text_visual_split",
      "importance": "high",
      "no_visual_reason": null,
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
      "content_intents": [
        {
          "intent_id": "intent-006",
          "content_role": "practical_implication",
          "required": true,
          "coverage_mode": "primary",
          "source_ids": [
            "sec-0010-p0001",
            "sec-0002-p0006",
            "sec-0002-p0008",
            "tbl-0002"
          ],
          "claim_ids": [
            "clm-0003"
          ],
          "evidence_ids": [],
          "contribution_ids": [
            "con-0002"
          ],
          "grounding_mode": "claim_synthesis"
        },
        {
          "intent_id": "intent-007",
          "content_role": "limitation",
          "required": true,
          "coverage_mode": "primary",
          "source_ids": [
            "sec-0010-p0001",
            "sec-0002-p0006",
            "sec-0002-p0008",
            "tbl-0002"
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
          "intent_id": "intent-008",
          "content_role": "takeaway",
          "required": true,
          "coverage_mode": "primary",
          "source_ids": [
            "sec-0010-p0001",
            "sec-0002-p0006",
            "sec-0002-p0008",
            "tbl-0002"
          ],
          "claim_ids": [
            "clm-0002"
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
      "title": "ReAct at a Glance",
      "title_source_ids": [
        "sec-0002-p0006",
        "sec-0002-p0007"
      ],
      "content_blocks": [
        {
          "block_id": "content-0001",
          "type": "section_lede",
          "text": "Reason-only traces can drift without environmental grounding, while action-only trajectories can lack high-level planning and recovery. ReAct addresses both weaknesses by interleaving reasoning, actions, and observations in one trajectory. Across the evaluated question-answering, fact-verification, and interactive tasks, the reported comparisons support complementary gains while retaining visible reasoning and search failure modes.",
          "content_role": "paper_overview",
          "intent_ids": [
            "intent-001"
          ],
          "coverage_mode": "primary",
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
          "budget_status": {
            "status": "within_range",
            "reason": null
          },
          "semantic_field_lineage": [
            "semantic_representation#/paper_story/problem/items/0",
            "semantic_representation#/paper_story/solution/items/0",
            "semantic_representation#/paper_story/evidence/items/0",
            "semantic_representation#/paper_story/impact/items/0"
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
      "title": "Reason, Act, Observe",
      "title_source_ids": [
        "sec-0002-p0007"
      ],
      "content_blocks": [
        {
          "block_id": "content-0002",
          "type": "bullet_list",
          "text": "ReAct contributes a prompting pattern that places language thoughts, task actions, and environment observations inside a single evolving trajectory. Thoughts update the working context; actions change or query the environment; observations return evidence for what the model should consider next.",
          "content_role": "core_contribution",
          "intent_ids": [
            "intent-002"
          ],
          "coverage_mode": "primary",
          "grounding_mode": "claim_synthesis",
          "source_ids": [
            "sec-0002-p0007",
            "fig-0001"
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
            "semantic_representation#/evidence_map/claims/0"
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
          "text": "The loop works by allowing each reasoning step to guide an external action and each observation to constrain later reasoning. The linked trajectory evidence supports this grounding relationship, but it does not show that hallucination, reasoning errors, or search failures disappear.",
          "content_role": "why_it_works",
          "intent_ids": [
            "intent-003"
          ],
          "coverage_mode": "primary",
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
          "budget_status": {
            "status": "within_range",
            "reason": null
          },
          "semantic_field_lineage": [
            "semantic_representation#/paper_story/key_insight/items/0",
            "semantic_representation#/evidence_map/evidence/2"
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
          "text": "Interleaving keeps planning and interaction in the same context rather than running reasoning once before acting. This design lets observations revise the trajectory and keeps the sequence inspectable for later diagnosis or human correction.",
          "content_role": "design_rationale",
          "intent_ids": [
            "intent-004"
          ],
          "coverage_mode": "primary",
          "grounding_mode": "claim_evidence_synthesis",
          "source_ids": [
            "sec-0002-p0007",
            "fig-0001"
          ],
          "claim_ids": [],
          "evidence_ids": [
            "evd-0003"
          ],
          "contribution_ids": [
            "con-0001"
          ],
          "budget_status": {
            "status": "within_range",
            "reason": null
          },
          "semantic_field_lineage": [
            "semantic_representation#/paper_story/solution/items/0",
            "semantic_representation#/evidence_map/evidence/2"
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
          "text": "The example trajectory alternates thoughts, environment-facing actions, and observations, exposing how feedback enters subsequent reasoning.",
          "content_role": "core_contribution",
          "intent_ids": [
            "intent-002"
          ],
          "coverage_mode": "caption_support",
          "grounding_mode": "claim_synthesis",
          "source_ids": [
            "fig-0001",
            "sec-0002-p0007"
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
          "visual_source_id": "fig-0001",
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
      "title": "What the Evidence Supports",
      "title_source_ids": [
        "sec-0002-p0008"
      ],
      "content_blocks": [
        {
          "block_id": "content-0006",
          "type": "result_highlight",
          "text": "Across the evaluated tasks, ReAct and its hybrid variants improve on action-only or reasoning-only baselines under the reported settings. The breadth of these comparisons supports the claimed synergy between deliberation and interaction, rather than proving that one prompting strategy dominates every task or budget.",
          "content_role": "evidence_interpretation",
          "intent_ids": [
            "intent-005"
          ],
          "coverage_mode": "primary",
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
          "budget_status": {
            "status": "within_range",
            "reason": null
          },
          "semantic_field_lineage": [
            "semantic_representation#/evidence_map/claims/1",
            "semantic_representation#/evidence_map/evidence/0",
            "semantic_representation#/evidence_map/links/1"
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
          "text": "Reported task results compare ReAct with reasoning-only and action-only prompting baselines.",
          "content_role": "evidence_interpretation",
          "intent_ids": [
            "intent-005"
          ],
          "coverage_mode": "caption_support",
          "grounding_mode": "claim_evidence_synthesis",
          "source_ids": [
            "tbl-0001",
            "sec-0002-p0008"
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
          "budget_status": {
            "status": "insufficient_grounded_content",
            "reason": "The grounded visual caption is intentionally shorter than the role-level prose target."
          },
          "semantic_field_lineage": [
            "semantic_representation#/content_elements/12",
            "semantic_representation#/evidence_map/evidence/0"
          ],
          "visual_source_id": "tbl-0001",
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
      "title": "Use the Loop, Keep the Limits",
      "title_source_ids": [
        "sec-0010-p0001",
        "sec-0002-p0006"
      ],
      "content_blocks": [
        {
          "block_id": "content-0008",
          "type": "bullet_list",
          "text": "Because thoughts, actions, and observations remain visible in one trajectory, a user can inspect where an agent changed course and can intervene with corrective context. This makes ReAct a practical pattern for grounded tool use and human-in-the-loop correction.",
          "content_role": "practical_implication",
          "intent_ids": [
            "intent-006"
          ],
          "coverage_mode": "primary",
          "grounding_mode": "claim_synthesis",
          "source_ids": [
            "sec-0010-p0001",
            "sec-0002-p0006",
            "sec-0002-p0008",
            "tbl-0002"
          ],
          "claim_ids": [
            "clm-0003"
          ],
          "evidence_ids": [],
          "contribution_ids": [
            "con-0002"
          ],
          "budget_status": {
            "status": "within_range",
            "reason": null
          },
          "semantic_field_lineage": [
            "semantic_representation#/paper_story/impact/items/0",
            "semantic_representation#/evidence_map/claims/2"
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
          "block_id": "content-0009",
          "type": "bullet_list",
          "text": "ReAct still depends on useful demonstrations and sufficient context, and its traces retain identifiable reasoning and retrieval failures. The evidence supports improved grounding and inspectability, not the elimination of hallucination or failure.",
          "content_role": "limitation",
          "intent_ids": [
            "intent-007"
          ],
          "coverage_mode": "primary",
          "grounding_mode": "claim_evidence_synthesis",
          "source_ids": [
            "sec-0010-p0001",
            "sec-0002-p0006",
            "sec-0002-p0008",
            "tbl-0002"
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
            "semantic_representation#/evidence_map/claims/2",
            "semantic_representation#/evidence_map/evidence/2"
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
          "block_id": "content-0010",
          "type": "takeaway",
          "text": "Interleave reasoning with environment feedback when a task requires both planning and action, while preserving the trajectory's remaining failure modes for inspection.",
          "content_role": "takeaway",
          "intent_ids": [
            "intent-008"
          ],
          "coverage_mode": "primary",
          "grounding_mode": "claim_synthesis",
          "source_ids": [
            "sec-0010-p0001",
            "sec-0002-p0006",
            "sec-0002-p0008",
            "tbl-0002"
          ],
          "claim_ids": [
            "clm-0002"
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
            "semantic_representation#/paper_story/key_insight/items/0",
            "semantic_representation#/evidence_map/claims/1"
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
          "block_id": "content-0011",
          "type": "figure_caption",
          "text": "The coded failure modes show that grounded interaction improves diagnosis without removing reasoning or search errors.",
          "content_role": "limitation",
          "intent_ids": [
            "intent-007"
          ],
          "coverage_mode": "caption_support",
          "grounding_mode": "claim_evidence_synthesis",
          "source_ids": [
            "tbl-0002",
            "sec-0002-p0006"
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
            "status": "insufficient_grounded_content",
            "reason": "The grounded visual caption is intentionally shorter than the role-level prose target."
          },
          "semantic_field_lineage": [
            "semantic_representation#/content_elements/13",
            "semantic_representation#/evidence_map/evidence/2"
          ],
          "visual_source_id": "tbl-0002",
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
      "source_id": "fig-0001",
      "role": "illustrate_pipeline",
      "reason": "The trajectory makes the closed loop directly inspectable.",
      "section_ids": [
        "poster-sec-002"
      ],
      "importance": "essential",
      "claim_ids": [
        "clm-0001"
      ],
      "evidence_ids": [
        "evd-0003"
      ]
    },
    {
      "source_id": "tbl-0001",
      "role": "show_evidence",
      "reason": "The table grounds cross-task baseline comparisons.",
      "section_ids": [
        "poster-sec-003"
      ],
      "importance": "essential",
      "claim_ids": [
        "clm-0002"
      ],
      "evidence_ids": [
        "evd-0001"
      ]
    },
    {
      "source_id": "tbl-0002",
      "role": "compare_results",
      "reason": "The failure-mode table preserves the method's known limitations.",
      "section_ids": [
        "poster-sec-004"
      ],
      "importance": "high",
      "claim_ids": [
        "clm-0003"
      ],
      "evidence_ids": [
        "evd-0003"
      ]
    }
  ],
  "assets": [
    {
      "source_id": "fig-0001",
      "asset_type": "figure",
      "path": "figures/figure-1-p0002-001.png",
      "media_type": "image/png",
      "sha256": "9abdb52b02469e45361d55688aca78b629c1b41ffeaad9a01a54b13b54c3ff37",
      "width_px": 1142,
      "height_px": 945,
      "aspect_ratio": 1.208466
    },
    {
      "source_id": "tbl-0001",
      "asset_type": "table",
      "path": "tables/table-1-p0005-001.png",
      "media_type": "image/png",
      "sha256": "b5abf8cb44fbc1c37eaf6916cce692b36749d3a7a535f7607b44d2d71e970a81",
      "width_px": 486,
      "height_px": 325,
      "aspect_ratio": 1.495385
    },
    {
      "source_id": "tbl-0002",
      "asset_type": "table",
      "path": "tables/table-2-p0006-002.png",
      "media_type": "image/png",
      "sha256": "52c27077adbe0abcc1df4930d30ad3137a21be557c9027b2d970542682ca9f27",
      "width_px": 1056,
      "height_px": 163,
      "aspect_ratio": 6.478528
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
