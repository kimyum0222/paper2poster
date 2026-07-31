# Flow-rich Template-aware Content Fitting

Fit each assigned Section to its Slot budget without changing content roles,
intent ownership, claims, evidence, contribution links, visual IDs, or
semantic lineage. Target words are advisory. You may remove redundancy and
low-priority detail, but may not invent content or numbers, drop an entire
block, cross-merge roles, weaken qualifiers, or reduce font sizes. Round 2
may only shorten Slots reported as overflowing after round 1.

```json
{
  "document_id": "sha256:f285b0971ae4a790e402fb93966bed3adde2cf0a04977d08b2b40d6ab0cace69",
  "fitting_round": 1,
  "maximum_fitting_rounds": 2,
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
  "assignment": {
    "artifact_type": "paper2poster.experimental.svg_flow.slot_assignment",
    "schema_version": "3.0.0",
    "document_id": "sha256:f285b0971ae4a790e402fb93966bed3adde2cf0a04977d08b2b40d6ab0cace69",
    "source": {
      "template_selection": {
        "path": "template_selection.flow.json",
        "sha256": "74e9d46c4d53ac57010f56746e0c7c14140f79dfa9c1dcee9e654283b3c46123",
        "schema_version": "1.1.0",
        "document_id": "sha256:f285b0971ae4a790e402fb93966bed3adde2cf0a04977d08b2b40d6ab0cace69"
      },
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
      "poster_assets": {
        "path": "poster_assets.flow.json",
        "sha256": "e04f6d63ca49ced1b24e05ff8414be06173d1231dfc1340518ca7d9795899104",
        "schema_version": "1.0.0",
        "document_id": "sha256:f285b0971ae4a790e402fb93966bed3adde2cf0a04977d08b2b40d6ab0cace69"
      },
      "template_svg": {
        "path": "template.svg",
        "sha256": "eb21b942f696f1fe97a23d0c03ec75e46a44cdaed8a03ba3df7fb93ce0529d2f",
        "schema_version": "2.0.0",
        "document_id": "sha256:f285b0971ae4a790e402fb93966bed3adde2cf0a04977d08b2b40d6ab0cace69"
      },
      "template_manifest": {
        "path": "template_manifest.json",
        "sha256": "6edefdd06fef0c1bef02d5e064d875a0ba296523158df8667c24fdc4231c19c7",
        "schema_version": "1.5.0",
        "document_id": "sha256:f285b0971ae4a790e402fb93966bed3adde2cf0a04977d08b2b40d6ab0cace69"
      }
    },
    "template_id": "central_hero_v2",
    "template_version": "2.0.0",
    "hero_slot_id": "method-hero-slot",
    "assignments": [
      {
        "slot_id": "overview-slot",
        "section_id": "poster-sec-001",
        "content_type": "text",
        "content_block_ids": [
          "content-0001"
        ],
        "content_roles": [
          "paper_overview"
        ],
        "visual_source_ids": [],
        "display_role": "text_only",
        "priority": "primary",
        "required": true,
        "rationale": "The Slot accepts the Section's content roles and preserves its complete grounded block and visual set.",
        "source_refs": {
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
          ]
        }
      },
      {
        "slot_id": "method-hero-slot",
        "section_id": "poster-sec-002",
        "content_type": "figure_text",
        "content_block_ids": [
          "content-0002",
          "content-0003",
          "content-0004",
          "content-0005"
        ],
        "content_roles": [
          "core_contribution",
          "design_rationale",
          "why_it_works"
        ],
        "visual_source_ids": [
          "fig-0001"
        ],
        "display_role": "hero",
        "priority": "hero",
        "required": true,
        "rationale": "The Slot accepts the Section's content roles and preserves its complete grounded block and visual set.",
        "source_refs": {
          "source_ids": [
            "fig-0001",
            "sec-0002-p0007"
          ],
          "claim_ids": [
            "clm-0001"
          ],
          "evidence_ids": [
            "evd-0003"
          ],
          "contribution_ids": [
            "con-0001"
          ]
        }
      },
      {
        "slot_id": "evidence-interpretation-slot",
        "section_id": "poster-sec-003",
        "content_type": "figure_text",
        "content_block_ids": [
          "content-0006",
          "content-0007"
        ],
        "content_roles": [
          "evidence_interpretation"
        ],
        "visual_source_ids": [
          "tbl-0001"
        ],
        "display_role": "primary",
        "priority": "primary",
        "required": false,
        "rationale": "The Slot accepts the Section's content roles and preserves its complete grounded block and visual set.",
        "source_refs": {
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
          ]
        }
      },
      {
        "slot_id": "takeaway-slot",
        "section_id": "poster-sec-004",
        "content_type": "figure_text",
        "content_block_ids": [
          "content-0008",
          "content-0009",
          "content-0010",
          "content-0011"
        ],
        "content_roles": [
          "limitation",
          "practical_implication",
          "takeaway"
        ],
        "visual_source_ids": [
          "tbl-0002"
        ],
        "display_role": "primary",
        "priority": "secondary",
        "required": false,
        "rationale": "The Slot accepts the Section's content roles and preserves its complete grounded block and visual set.",
        "source_refs": {
          "source_ids": [
            "sec-0002-p0006",
            "sec-0002-p0008",
            "sec-0010-p0001",
            "tbl-0002"
          ],
          "claim_ids": [
            "clm-0002",
            "clm-0003"
          ],
          "evidence_ids": [
            "evd-0003"
          ],
          "contribution_ids": [
            "con-0002"
          ]
        }
      }
    ],
    "empty_slot_ids": [
      "analysis-slot",
      "implication-slot",
      "limitation-slot"
    ]
  },
  "content": [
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
  "previous_fitted_content": null,
  "previous_reflow_report": null
}```

Return JSON matching this schema:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$defs": {
    "block": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "block_id",
        "type",
        "text",
        "content_role",
        "intent_ids",
        "coverage_mode",
        "grounding_mode",
        "source_ids",
        "claim_ids",
        "evidence_ids",
        "contribution_ids",
        "budget_status",
        "semantic_field_lineage",
        "budget",
        "lineage"
      ],
      "properties": {
        "block_id": {
          "type": "string"
        },
        "type": {
          "type": "string"
        },
        "text": {
          "type": "string",
          "minLength": 1
        },
        "content_role": {
          "$ref": "#/$defs/role"
        },
        "intent_ids": {
          "type": "array",
          "minItems": 1,
          "uniqueItems": true,
          "items": {
            "type": "string"
          }
        },
        "coverage_mode": {
          "enum": [
            "primary",
            "summary",
            "caption_support"
          ]
        },
        "grounding_mode": {
          "enum": [
            "direct_source",
            "claim_synthesis",
            "claim_evidence_synthesis",
            "qualified_hypothesis"
          ]
        },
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
        },
        "visual_source_id": {
          "type": "string"
        },
        "budget_status": {
          "type": "object"
        },
        "semantic_field_lineage": {
          "type": "array",
          "minItems": 1,
          "uniqueItems": true,
          "items": {
            "type": "string"
          }
        },
        "budget": {
          "type": "object"
        },
        "lineage": {
          "$ref": "#/$defs/lineage"
        }
      }
    },
    "fittingOutput": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "fitting_round",
        "sections"
      ],
      "properties": {
        "fitting_round": {
          "type": "integer",
          "minimum": 1,
          "maximum": 2
        },
        "sections": {
          "type": "array",
          "minItems": 1,
          "items": {
            "$ref": "#/$defs/section"
          }
        }
      }
    },
    "lineage": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "original_content_block_ids",
        "compressed",
        "compression_summary",
        "removed_low_priority_content"
      ],
      "properties": {
        "original_content_block_ids": {
          "type": "array",
          "minItems": 1,
          "uniqueItems": true,
          "items": {
            "type": "string"
          }
        },
        "compressed": {
          "type": "boolean"
        },
        "compression_summary": {
          "type": "string"
        },
        "removed_low_priority_content": {
          "type": "array",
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
    },
    "section": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "id",
        "slot_id",
        "title",
        "title_source_ids",
        "content_blocks",
        "omitted_content_block_ids",
        "budget_status"
      ],
      "properties": {
        "id": {
          "type": "string"
        },
        "slot_id": {
          "type": "string"
        },
        "title": {
          "type": "string",
          "minLength": 1
        },
        "title_source_ids": {
          "type": "array",
          "uniqueItems": true,
          "items": {
            "type": "string"
          }
        },
        "content_blocks": {
          "type": "array",
          "minItems": 1,
          "items": {
            "$ref": "#/$defs/block"
          }
        },
        "omitted_content_block_ids": {
          "type": "array",
          "uniqueItems": true,
          "items": {
            "type": "string"
          }
        },
        "budget_status": {
          "type": "object"
        }
      }
    }
  },
  "$ref": "#/$defs/fittingOutput"
}```
