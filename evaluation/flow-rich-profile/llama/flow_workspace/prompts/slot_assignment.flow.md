# Flow-rich Slot Assignment

Assign every rich Content Section exactly once to a compatible flow Slot.
Preserve every block, visual, role, and grounding reference. Empty optional
Slots must be listed in `empty_slot_ids`; required Slots cannot be empty.
Choose content type and display role, but never output coordinates, SVG/XML,
asset metadata, or rewritten text.

```json
{
  "document_id": "sha256:2e663675ae36ad12adb2f5a05281bac2747ecf8d23d92bedd9f937a89fee7136",
  "template": {
    "template_id": "result_heavy_v2",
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
          "method-slot"
        ]
      },
      {
        "flow_group_id": "center-flow",
        "column_id": "column-center",
        "slot_ids": [
          "result-hero-slot",
          "evidence-interpretation-slot"
        ]
      },
      {
        "flow_group_id": "right-flow",
        "column_id": "column-right",
        "slot_ids": [
          "comparison-slot",
          "limitation-slot",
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
        "slot_id": "method-slot",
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
          "core_contribution",
          "design_rationale",
          "why_it_works"
        ],
        "preferred_content_roles": [
          "core_contribution"
        ],
        "requirement_policy": "optional",
        "collapse_when_empty": true,
        "empty_height": 0.0,
        "max_visuals": 1,
        "required": false,
        "text_budget": {
          "min_words": 0,
          "target_words": 65,
          "max_words": 150,
          "max_lines": 22,
          "max_bullets": 12,
          "required": false
        },
        "figure_policy": {
          "min_readable_height": 40,
          "max_height": 290,
          "fit": "contain",
          "crop": false
        },
        "assignable": true
      },
      {
        "slot_id": "result-hero-slot",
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
          "evidence_interpretation"
        ],
        "preferred_content_roles": [
          "evidence_interpretation"
        ],
        "requirement_policy": "required",
        "collapse_when_empty": false,
        "empty_height": 0.0,
        "max_visuals": 2,
        "required": true,
        "text_budget": {
          "min_words": 25,
          "target_words": 80,
          "max_words": 180,
          "max_lines": 27,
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
        "slot_id": "evidence-interpretation-slot",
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
          "evidence_interpretation"
        ],
        "preferred_content_roles": [
          "evidence_interpretation"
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
          "max_height": 215,
          "fit": "contain",
          "crop": false
        },
        "assignable": true
      },
      {
        "slot_id": "comparison-slot",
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
        "requirement_policy": "optional",
        "collapse_when_empty": true,
        "empty_height": 0.0,
        "max_visuals": 2,
        "required": false,
        "text_budget": {
          "min_words": 0,
          "target_words": 55,
          "max_words": 130,
          "max_lines": 20,
          "max_bullets": 12,
          "required": false
        },
        "figure_policy": {
          "min_readable_height": 40,
          "max_height": 280,
          "fit": "contain",
          "crop": false
        },
        "assignable": true
      },
      {
        "slot_id": "limitation-slot",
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
          "max_height": 115,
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
        "order": 3,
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
          "max_height": 115,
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
        "order": 4,
        "span": 1,
        "priority": "secondary",
        "allowed_content": [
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
        "max_visuals": 0,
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
          "max_height": 170,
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
    "document_id": "sha256:2e663675ae36ad12adb2f5a05281bac2747ecf8d23d92bedd9f937a89fee7136",
    "source": {
      "poster_narrative": {
        "path": "poster_narrative.flow.json",
        "sha256": "e1e7347435ee1ee26ba11ef825c879df19592f6799e7eceeeca99cebb7ed4fcd",
        "schema_version": "3.0.0",
        "document_id": "sha256:2e663675ae36ad12adb2f5a05281bac2747ecf8d23d92bedd9f937a89fee7136"
      },
      "poster_content": {
        "path": "poster_content.flow.json",
        "sha256": "ec039107318240abcc52d33236d7999c0dc338a620bda8daa79c02721f646cc8",
        "schema_version": "4.0.0",
        "document_id": "sha256:2e663675ae36ad12adb2f5a05281bac2747ecf8d23d92bedd9f937a89fee7136"
      },
      "poster_spec": {
        "path": "poster_spec.flow.json",
        "sha256": "7dd987c1627d7c5fe1fa7852256c146194475d85aac70507328f3c9727efaf34",
        "schema_version": "2.0.0",
        "document_id": "sha256:2e663675ae36ad12adb2f5a05281bac2747ecf8d23d92bedd9f937a89fee7136"
      },
      "poster_assets": {
        "path": "poster_assets.flow.json",
        "sha256": "192af81600d3d525752817c9506d788f0831acfefab7d4753aa2ccddb7f3f03f",
        "schema_version": "1.0.0",
        "document_id": "sha256:2e663675ae36ad12adb2f5a05281bac2747ecf8d23d92bedd9f937a89fee7136"
      },
      "template_catalog": {
        "path": "template_catalog.rich.json",
        "sha256": "5eda9d2fec3eb57373061d1ee4bce219c30c62b1ca1a28b189dcc232744cb6ac",
        "schema_version": "1.1.0",
        "document_id": "sha256:2e663675ae36ad12adb2f5a05281bac2747ecf8d23d92bedd9f937a89fee7136"
      }
    },
    "selected_template_id": "result_heavy_v2",
    "selected_template_version": "2.0.0",
    "template_family": "result-heavy",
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
    "rationale": "The result-heavy topology moves both selected evidence visuals into the center result region and keeps the overview out of the former left-column Hero position.",
    "warnings": []
  },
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
  "narrative_sections": [
    {
      "id": "poster-sec-001",
      "purpose": "Summarize the inference-budget problem, approach, and main comparison.",
      "narrative_role": "overview",
      "key_question": "What trade-off does LLaMA target?",
      "visual_requirement": "none",
      "preferred_composition": "text_only",
      "importance": "essential",
      "no_visual_reason": "No selected Figure/Table has a distinct grounded role in this Section.",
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
      "content_intents": [
        {
          "intent_id": "intent-001",
          "content_role": "paper_overview",
          "required": true,
          "coverage_mode": "primary",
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
          "grounding_mode": "claim_evidence_synthesis"
        }
      ]
    },
    {
      "id": "poster-sec-002",
      "purpose": "Explain the model-family contribution and bounded empirical rationale.",
      "narrative_role": "design_rationale",
      "key_question": "Why train smaller models longer on documented public data?",
      "visual_requirement": "none",
      "preferred_composition": "text_only",
      "importance": "essential",
      "no_visual_reason": "No selected Figure/Table has a distinct grounded role in this Section.",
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
      "content_intents": [
        {
          "intent_id": "intent-002",
          "content_role": "core_contribution",
          "required": true,
          "coverage_mode": "primary",
          "source_ids": [
            "sec-0002-p0002",
            "sec-0002-p0006",
            "sec-0002-p0007"
          ],
          "claim_ids": [
            "clm-0001",
            "clm-0003"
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
            "sec-0002-p0002",
            "sec-0002-p0006",
            "sec-0002-p0007"
          ],
          "claim_ids": [
            "clm-0001"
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
          "intent_id": "intent-004",
          "content_role": "design_rationale",
          "required": true,
          "coverage_mode": "primary",
          "source_ids": [
            "sec-0002-p0002",
            "sec-0002-p0006",
            "sec-0002-p0007"
          ],
          "claim_ids": [
            "clm-0003"
          ],
          "evidence_ids": [
            "evd-0002"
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
      "purpose": "Interpret training curves and benchmark comparisons.",
      "narrative_role": "evidence_interpretation",
      "key_question": "What do the reported curves and tables support?",
      "visual_requirement": "required",
      "preferred_composition": "comparison_pair",
      "importance": "essential",
      "no_visual_reason": null,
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
      "content_intents": [
        {
          "intent_id": "intent-005",
          "content_role": "evidence_interpretation",
          "required": true,
          "coverage_mode": "primary",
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
          "grounding_mode": "claim_evidence_synthesis"
        }
      ]
    },
    {
      "id": "poster-sec-004",
      "purpose": "State research accessibility, bounded risks, and the central takeaway.",
      "narrative_role": "takeaway",
      "key_question": "What changes for researchers, and what remains limited?",
      "visual_requirement": "none",
      "preferred_composition": "text_only",
      "importance": "high",
      "no_visual_reason": "No selected Figure/Table has a distinct grounded role in this Section.",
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
      "content_intents": [
        {
          "intent_id": "intent-006",
          "content_role": "practical_implication",
          "required": true,
          "coverage_mode": "primary",
          "source_ids": [
            "sec-0002-p0007",
            "sec-0025-p0001"
          ],
          "claim_ids": [
            "clm-0003"
          ],
          "evidence_ids": [],
          "contribution_ids": [
            "con-0001"
          ],
          "grounding_mode": "claim_synthesis"
        },
        {
          "intent_id": "intent-007",
          "content_role": "limitation",
          "required": true,
          "coverage_mode": "primary",
          "source_ids": [
            "sec-0002-p0007",
            "sec-0025-p0001"
          ],
          "claim_ids": [],
          "evidence_ids": [],
          "contribution_ids": [
            "con-0001"
          ],
          "grounding_mode": "direct_source"
        },
        {
          "intent_id": "intent-008",
          "content_role": "takeaway",
          "required": true,
          "coverage_mode": "primary",
          "source_ids": [
            "sec-0002-p0007",
            "sec-0025-p0001"
          ],
          "claim_ids": [
            "clm-0002"
          ],
          "evidence_ids": [
            "evd-0001"
          ],
          "contribution_ids": [
            "con-0001"
          ],
          "grounding_mode": "claim_evidence_synthesis"
        }
      ]
    }
  ],
  "content_sections": [
    {
      "id": "poster-sec-001",
      "title": "LLaMA at a Glance",
      "title_source_ids": [
        "sec-0002-p0002",
        "sec-0002-p0007"
      ],
      "content_blocks": [
        {
          "block_id": "content-0001",
          "type": "section_lede",
          "text": "Training-compute-optimal scale is not always the best choice when inference cost matters, and inaccessible corpora limit reproducibility. LLaMA develops a family of smaller models trained longer on documented public data. Reported training curves and broad benchmarks support competitive performance across model sizes, including comparisons with substantially larger systems, while keeping the inference-budget trade-off central.",
          "content_role": "paper_overview",
          "intent_ids": [
            "intent-001"
          ],
          "coverage_mode": "primary",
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
      "title": "Train Longer for Inference Budgets",
      "title_source_ids": [
        "sec-0002-p0002",
        "sec-0002-p0006"
      ],
      "content_blocks": [
        {
          "block_id": "content-0002",
          "type": "bullet_list",
          "text": "The contribution is a released family of foundation language models sized for different inference budgets and trained on documented public sources. The work pairs the model family with an empirical scaling analysis of how additional training changes the performance-efficiency trade-off.",
          "content_role": "core_contribution",
          "intent_ids": [
            "intent-002"
          ],
          "coverage_mode": "primary",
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
            "semantic_representation#/evidence_map/claims/0",
            "semantic_representation#/evidence_map/claims/2"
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
          "text": "Training curves show that downstream quality continues improving late in pre-training, including for smaller models. This evidence supports longer training as an empirical explanation for the reported inference trade-off; it does not establish that RMSNorm, RoPE, SwiGLU, or another architectural choice caused the benchmark outcomes.",
          "content_role": "why_it_works",
          "intent_ids": [
            "intent-003"
          ],
          "coverage_mode": "primary",
          "grounding_mode": "claim_evidence_synthesis",
          "source_ids": [
            "sec-0002-p0002",
            "sec-0002-p0006",
            "sec-0002-p0007"
          ],
          "claim_ids": [
            "clm-0001"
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
          "text": "The high-level design objective is to spend more of the training budget on tokens while keeping several model sizes available for inference constraints. Building the corpus from documented public sources also makes the training basis more inspectable and reproducible than an inaccessible proprietary mixture.",
          "content_role": "design_rationale",
          "intent_ids": [
            "intent-004"
          ],
          "coverage_mode": "primary",
          "grounding_mode": "claim_evidence_synthesis",
          "source_ids": [
            "sec-0002-p0002",
            "sec-0002-p0006",
            "sec-0002-p0007"
          ],
          "claim_ids": [
            "clm-0003"
          ],
          "evidence_ids": [
            "evd-0002"
          ],
          "contribution_ids": [
            "con-0001"
          ],
          "budget_status": {
            "status": "within_range",
            "reason": null
          },
          "semantic_field_lineage": [
            "semantic_representation#/paper_story/research_gap/items/0",
            "semantic_representation#/evidence_map/evidence/1"
          ],
          "budget": {
            "min_words": 20,
            "target_words": 35,
            "max_words": 55,
            "max_bullets": 3,
            "max_lines_hint": 6
          }
        }
      ]
    },
    {
      "id": "poster-sec-003",
      "title": "Read the Curves and Comparisons",
      "title_source_ids": [
        "fig-0002",
        "tbl-0003"
      ],
      "content_blocks": [
        {
          "block_id": "content-0005",
          "type": "comparison",
          "text": "The training curve supports continued gains from additional tokens at fixed model size, while the benchmark table supports the paper's reported size-efficiency comparisons. Together they justify evaluating models at an inference budget, but they do not turn every architecture or dataset choice into a causal explanation of performance.",
          "content_role": "evidence_interpretation",
          "intent_ids": [
            "intent-005"
          ],
          "coverage_mode": "primary",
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
          "budget_status": {
            "status": "within_range",
            "reason": null
          },
          "semantic_field_lineage": [
            "semantic_representation#/evidence_map/claims/0",
            "semantic_representation#/evidence_map/claims/1",
            "semantic_representation#/evidence_map/evidence/0",
            "semantic_representation#/evidence_map/evidence/2"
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
          "block_id": "content-0006",
          "type": "figure_caption",
          "text": "Downstream performance continues improving as training proceeds, supporting the longer-training observation.",
          "content_role": "evidence_interpretation",
          "intent_ids": [
            "intent-005"
          ],
          "coverage_mode": "caption_support",
          "grounding_mode": "claim_evidence_synthesis",
          "source_ids": [
            "fig-0002",
            "sec-0002-p0006"
          ],
          "claim_ids": [
            "clm-0001"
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
            "semantic_representation#/content_elements/6",
            "semantic_representation#/evidence_map/evidence/2"
          ],
          "visual_source_id": "fig-0002",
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
          "text": "Reported zero-shot common-sense results compare the model family with named baselines.",
          "content_role": "evidence_interpretation",
          "intent_ids": [
            "intent-005"
          ],
          "coverage_mode": "caption_support",
          "grounding_mode": "claim_evidence_synthesis",
          "source_ids": [
            "tbl-0003",
            "sec-0025-p0001"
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
            "semantic_representation#/content_elements/9",
            "semantic_representation#/evidence_map/evidence/0"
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
      "title": "Access with Explicit Limits",
      "title_source_ids": [
        "sec-0002-p0007",
        "sec-0025-p0001"
      ],
      "content_blocks": [
        {
          "block_id": "content-0008",
          "type": "bullet_list",
          "text": "A released family trained on documented public data lowers the barrier to studying competitive foundation models across several inference budgets. Researchers can inspect the training mixture and choose a model size appropriate to available resources.",
          "content_role": "practical_implication",
          "intent_ids": [
            "intent-006"
          ],
          "coverage_mode": "primary",
          "grounding_mode": "claim_synthesis",
          "source_ids": [
            "sec-0002-p0007",
            "sec-0025-p0001"
          ],
          "claim_ids": [
            "clm-0003"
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
          "text": "The paper reports toxicity and bias risks and does not provide a complete deployment or social-impact evaluation. Public training data and research release do not by themselves establish safe behavior, fairness, or suitability for downstream deployment.",
          "content_role": "limitation",
          "intent_ids": [
            "intent-007"
          ],
          "coverage_mode": "primary",
          "grounding_mode": "direct_source",
          "source_ids": [
            "sec-0002-p0007",
            "sec-0025-p0001"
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
            "semantic_representation#/paper_story/impact/items/0"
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
          "text": "Evaluate language-model scale against inference cost and grounded benchmark evidence; longer training can make a smaller, openly documented model family competitive without implying architecture-level causality.",
          "content_role": "takeaway",
          "intent_ids": [
            "intent-008"
          ],
          "coverage_mode": "primary",
          "grounding_mode": "claim_evidence_synthesis",
          "source_ids": [
            "sec-0002-p0007",
            "sec-0025-p0001"
          ],
          "claim_ids": [
            "clm-0002"
          ],
          "evidence_ids": [
            "evd-0001"
          ],
          "contribution_ids": [
            "con-0001"
          ],
          "budget_status": {
            "status": "insufficient_grounded_content",
            "reason": "The grounded visual caption is intentionally shorter than the role-level prose target."
          },
          "semantic_field_lineage": [
            "semantic_representation#/paper_story/key_insight/items/0",
            "semantic_representation#/evidence_map/evidence/0"
          ],
          "budget": {
            "min_words": 15,
            "target_words": 25,
            "max_words": 35,
            "max_bullets": 2,
            "max_lines_hint": 4
          }
        }
      ]
    }
  ],
  "visual_story": [
    {
      "source_id": "fig-0002",
      "role": "highlight_result",
      "reason": "The curve shows downstream performance continuing to improve late in training.",
      "section_ids": [
        "poster-sec-003"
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
      "source_id": "tbl-0003",
      "role": "compare_results",
      "reason": "The table provides a direct reported benchmark comparison.",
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
    }
  ],
  "assets": [
    {
      "source_id": "fig-0002",
      "asset_type": "figure",
      "path": "figures/figure-2-p0008-002.png",
      "media_type": "image/png",
      "sha256": "d532631cfbf7221bccb29092ad53980dc65c954d1b213ab979d1b9ec7d2bf79f",
      "width_px": 1268,
      "height_px": 792,
      "aspect_ratio": 1.60101
    },
    {
      "source_id": "tbl-0003",
      "asset_type": "table",
      "path": "tables/table-3-p0004-003.png",
      "media_type": "image/png",
      "sha256": "8cb0eab009b908ef4784e4a01415f032331625682001cfec51f36eb1c018f49c",
      "width_px": 1195,
      "height_px": 460,
      "aspect_ratio": 2.597826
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
