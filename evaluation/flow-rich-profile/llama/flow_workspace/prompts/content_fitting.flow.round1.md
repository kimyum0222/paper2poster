# Flow-rich Template-aware Content Fitting

Fit each assigned Section to its Slot budget without changing content roles,
intent ownership, claims, evidence, contribution links, visual IDs, or
semantic lineage. Target words are advisory. You may remove redundancy and
low-priority detail, but may not invent content or numbers, drop an entire
block, cross-merge roles, weaken qualifiers, or reduce font sizes. Round 2
may only shorten Slots reported as overflowing after round 1.

```json
{
  "document_id": "sha256:2e663675ae36ad12adb2f5a05281bac2747ecf8d23d92bedd9f937a89fee7136",
  "fitting_round": 1,
  "maximum_fitting_rounds": 2,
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
  "assignment": {
    "artifact_type": "paper2poster.experimental.svg_flow.slot_assignment",
    "schema_version": "3.0.0",
    "document_id": "sha256:2e663675ae36ad12adb2f5a05281bac2747ecf8d23d92bedd9f937a89fee7136",
    "source": {
      "template_selection": {
        "path": "template_selection.flow.json",
        "sha256": "c12e1b3cc49c32fd97f4303f82936f067a4c9aa276b67c753638da7a826de92b",
        "schema_version": "1.1.0",
        "document_id": "sha256:2e663675ae36ad12adb2f5a05281bac2747ecf8d23d92bedd9f937a89fee7136"
      },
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
      "poster_assets": {
        "path": "poster_assets.flow.json",
        "sha256": "192af81600d3d525752817c9506d788f0831acfefab7d4753aa2ccddb7f3f03f",
        "schema_version": "1.0.0",
        "document_id": "sha256:2e663675ae36ad12adb2f5a05281bac2747ecf8d23d92bedd9f937a89fee7136"
      },
      "template_svg": {
        "path": "template.svg",
        "sha256": "8c8977315d9ebca178b457e035660b9a7345806ee7bfd4c9beb03d0a864007f1",
        "schema_version": "2.0.0",
        "document_id": "sha256:2e663675ae36ad12adb2f5a05281bac2747ecf8d23d92bedd9f937a89fee7136"
      },
      "template_manifest": {
        "path": "template_manifest.json",
        "sha256": "2b7eaf907d1aaa5661ae7bb735739033da072f70025eb81fa81ed21b30aa6b55",
        "schema_version": "1.5.0",
        "document_id": "sha256:2e663675ae36ad12adb2f5a05281bac2747ecf8d23d92bedd9f937a89fee7136"
      }
    },
    "template_id": "result_heavy_v2",
    "template_version": "2.0.0",
    "hero_slot_id": "result-hero-slot",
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
          ]
        }
      },
      {
        "slot_id": "method-slot",
        "section_id": "poster-sec-002",
        "content_type": "text",
        "content_block_ids": [
          "content-0002",
          "content-0003",
          "content-0004"
        ],
        "content_roles": [
          "core_contribution",
          "design_rationale",
          "why_it_works"
        ],
        "visual_source_ids": [],
        "display_role": "text_only",
        "priority": "secondary",
        "required": false,
        "rationale": "The Slot accepts the Section's content roles and preserves its complete grounded block and visual set.",
        "source_refs": {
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
          ]
        }
      },
      {
        "slot_id": "result-hero-slot",
        "section_id": "poster-sec-003",
        "content_type": "figure_text",
        "content_block_ids": [
          "content-0005",
          "content-0006",
          "content-0007"
        ],
        "content_roles": [
          "evidence_interpretation"
        ],
        "visual_source_ids": [
          "fig-0002",
          "tbl-0003"
        ],
        "display_role": "hero",
        "priority": "hero",
        "required": true,
        "rationale": "The Slot accepts the Section's content roles and preserves its complete grounded block and visual set.",
        "source_refs": {
          "source_ids": [
            "fig-0002",
            "sec-0002-p0006",
            "sec-0025-p0001",
            "tbl-0003"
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
          ]
        }
      },
      {
        "slot_id": "takeaway-slot",
        "section_id": "poster-sec-004",
        "content_type": "text",
        "content_block_ids": [
          "content-0008",
          "content-0009",
          "content-0010"
        ],
        "content_roles": [
          "limitation",
          "practical_implication",
          "takeaway"
        ],
        "visual_source_ids": [],
        "display_role": "text_only",
        "priority": "secondary",
        "required": false,
        "rationale": "The Slot accepts the Section's content roles and preserves its complete grounded block and visual set.",
        "source_refs": {
          "source_ids": [
            "sec-0002-p0007",
            "sec-0025-p0001"
          ],
          "claim_ids": [
            "clm-0002",
            "clm-0003"
          ],
          "evidence_ids": [
            "evd-0001"
          ],
          "contribution_ids": [
            "con-0001"
          ]
        }
      }
    ],
    "empty_slot_ids": [
      "comparison-slot",
      "evidence-interpretation-slot",
      "implication-slot",
      "limitation-slot"
    ]
  },
  "content": [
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
