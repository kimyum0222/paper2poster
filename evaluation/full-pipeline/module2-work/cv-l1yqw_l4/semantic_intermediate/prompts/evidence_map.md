# Claim–Evidence Mapping

You are the reasoning Agent running the Paper2Poster Skill. Build the final
normalized claim-to-evidence graph from all completed semantic stages. Do not
call an external model or service.

## Tasks

1. Define every claim ID used by paper story, contributions, content analyses,
   or figure/table analyses.
2. Create atomic evidence records grounded in one or more source IDs.
3. Distinguish evidence originating in this paper from prior work and from an
   author argument.
4. Use links directed from claim to evidence.
5. Relations may be `supports`, `partially_supports`, `qualifies`,
   `contradicts`, or `illustrates`.
6. Do not treat repetition of a claim as evidence for that claim.
7. Preserve experimental conditions, metrics, comparators, negative results,
   and limits on generalization.
8. Claims without evidential requirements may use `not_applicable`. Unsupported
   empirical claims must use `unsupported`, not `not_applicable`.
9. Importance describes evidential significance only; it is not a poster
   inclusion or placement decision.
10. Do not output poster structure, section order or size, columns,
    coordinates, font or typography, rendering instructions, final poster
    wording, or text length limits.
11. Do not include private reasoning or chain-of-thought.

Importance levels use the shared Module 2 policy:

- `essential`: 0.80 <= score <= 1.00
- `high`: 0.65 <= score < 0.80
- `medium`: 0.45 <= score < 0.65
- `low`: 0.25 <= score < 0.45
- `exclude`: 0.00 <= score < 0.25

Return one JSON object and no surrounding Markdown. It must validate against
the output schema below.

## Output schema

{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$defs": {
    "claim": {
      "type": "object",
      "required": [
        "claim_id",
        "statement",
        "claim_type",
        "source_ids",
        "importance",
        "support_status",
        "confidence"
      ],
      "properties": {
        "claim_id": {
          "$ref": "#/$defs/claimId"
        },
        "statement": {
          "type": "string",
          "minLength": 1
        },
        "claim_type": {
          "enum": [
            "motivation",
            "problem",
            "research_gap",
            "key_insight",
            "solution",
            "contribution",
            "result",
            "impact",
            "limitation"
          ]
        },
        "source_ids": {
          "allOf": [
            {
              "$ref": "#/$defs/sourceIdList"
            },
            {
              "minItems": 1
            }
          ]
        },
        "importance": {
          "$ref": "#/$defs/importance"
        },
        "support_status": {
          "enum": [
            "supported",
            "partially_supported",
            "unsupported",
            "not_applicable"
          ]
        },
        "confidence": {
          "$ref": "#/$defs/confidence"
        }
      },
      "additionalProperties": false
    },
    "claimId": {
      "type": "string",
      "pattern": "^clm-[0-9]{4}$"
    },
    "confidence": {
      "type": "object",
      "required": [
        "score",
        "basis",
        "uncertainties"
      ],
      "properties": {
        "score": {
          "type": "number",
          "minimum": 0,
          "maximum": 1
        },
        "basis": {
          "enum": [
            "explicit",
            "strong_inference",
            "weak_inference",
            "unknown"
          ]
        },
        "uncertainties": {
          "type": "array",
          "items": {
            "type": "string"
          },
          "uniqueItems": true
        }
      },
      "additionalProperties": false
    },
    "evidence": {
      "type": "object",
      "required": [
        "evidence_id",
        "description",
        "evidence_type",
        "origin",
        "key_result",
        "observations",
        "source_ids",
        "importance",
        "confidence"
      ],
      "properties": {
        "evidence_id": {
          "$ref": "#/$defs/evidenceId"
        },
        "description": {
          "type": "string",
          "minLength": 1
        },
        "evidence_type": {
          "enum": [
            "quantitative_result",
            "qualitative_result",
            "comparison",
            "ablation",
            "case_study",
            "theoretical_argument",
            "proof",
            "dataset_statistic",
            "benchmark_result",
            "error_analysis",
            "other"
          ]
        },
        "origin": {
          "enum": [
            "this_paper",
            "prior_work",
            "author_argument"
          ]
        },
        "key_result": {
          "type": "string",
          "minLength": 1
        },
        "observations": {
          "type": "array",
          "items": {
            "$ref": "#/$defs/evidenceObservation"
          }
        },
        "source_ids": {
          "allOf": [
            {
              "$ref": "#/$defs/sourceIdList"
            },
            {
              "minItems": 1
            }
          ]
        },
        "importance": {
          "$ref": "#/$defs/importance"
        },
        "confidence": {
          "$ref": "#/$defs/confidence"
        }
      },
      "additionalProperties": false
    },
    "evidenceId": {
      "type": "string",
      "pattern": "^evd-[0-9]{4}$"
    },
    "evidenceLink": {
      "type": "object",
      "required": [
        "link_id",
        "claim_id",
        "evidence_id",
        "relation",
        "directness",
        "strength",
        "explanation"
      ],
      "properties": {
        "link_id": {
          "type": "string",
          "pattern": "^link-[0-9]{4}$"
        },
        "claim_id": {
          "$ref": "#/$defs/claimId"
        },
        "evidence_id": {
          "$ref": "#/$defs/evidenceId"
        },
        "relation": {
          "enum": [
            "supports",
            "partially_supports",
            "qualifies",
            "contradicts",
            "illustrates"
          ]
        },
        "directness": {
          "enum": [
            "direct",
            "indirect"
          ]
        },
        "strength": {
          "type": "number",
          "minimum": 0,
          "maximum": 1
        },
        "explanation": {
          "type": "string",
          "minLength": 1
        }
      },
      "additionalProperties": false
    },
    "evidenceMap": {
      "type": "object",
      "required": [
        "claims",
        "evidence",
        "links"
      ],
      "properties": {
        "claims": {
          "type": "array",
          "items": {
            "$ref": "#/$defs/claim"
          }
        },
        "evidence": {
          "type": "array",
          "items": {
            "$ref": "#/$defs/evidence"
          }
        },
        "links": {
          "type": "array",
          "items": {
            "$ref": "#/$defs/evidenceLink"
          }
        }
      },
      "additionalProperties": false
    },
    "evidenceMapOutput": {
      "type": "object",
      "required": [
        "evidence_map"
      ],
      "properties": {
        "evidence_map": {
          "$ref": "#/$defs/evidenceMap"
        }
      },
      "additionalProperties": false
    },
    "evidenceObservation": {
      "type": "object",
      "required": [
        "metric",
        "value_text",
        "comparator",
        "condition",
        "direction"
      ],
      "properties": {
        "metric": {
          "type": "string"
        },
        "value_text": {
          "type": "string"
        },
        "comparator": {
          "type": "string"
        },
        "condition": {
          "type": "string"
        },
        "direction": {
          "enum": [
            "improves",
            "no_change",
            "worsens",
            "mixed",
            "not_applicable"
          ]
        }
      },
      "additionalProperties": false
    },
    "importance": {
      "description": "Scientific and explanatory significance only; not a poster inclusion, layout, or rendering decision.",
      "type": "object",
      "required": [
        "score",
        "level",
        "rationale"
      ],
      "properties": {
        "score": {
          "type": "number",
          "minimum": 0,
          "maximum": 1
        },
        "level": {
          "enum": [
            "essential",
            "high",
            "medium",
            "low",
            "exclude"
          ]
        },
        "rationale": {
          "type": "string",
          "minLength": 1
        }
      },
      "allOf": [
        {
          "if": {
            "properties": {
              "score": {
                "minimum": 0.8
              }
            },
            "required": [
              "score"
            ]
          },
          "then": {
            "properties": {
              "level": {
                "const": "essential"
              }
            }
          }
        },
        {
          "if": {
            "properties": {
              "score": {
                "minimum": 0.65,
                "exclusiveMaximum": 0.8
              }
            },
            "required": [
              "score"
            ]
          },
          "then": {
            "properties": {
              "level": {
                "const": "high"
              }
            }
          }
        },
        {
          "if": {
            "properties": {
              "score": {
                "minimum": 0.45,
                "exclusiveMaximum": 0.65
              }
            },
            "required": [
              "score"
            ]
          },
          "then": {
            "properties": {
              "level": {
                "const": "medium"
              }
            }
          }
        },
        {
          "if": {
            "properties": {
              "score": {
                "minimum": 0.25,
                "exclusiveMaximum": 0.45
              }
            },
            "required": [
              "score"
            ]
          },
          "then": {
            "properties": {
              "level": {
                "const": "low"
              }
            }
          }
        },
        {
          "if": {
            "properties": {
              "score": {
                "exclusiveMaximum": 0.25
              }
            },
            "required": [
              "score"
            ]
          },
          "then": {
            "properties": {
              "level": {
                "const": "exclude"
              }
            }
          }
        }
      ],
      "additionalProperties": false
    },
    "sourceId": {
      "type": "string",
      "pattern": "^(sec-[0-9]{4}-p[0-9]{4}|fig-[0-9]{4}|tbl-[0-9]{4}|eq-[0-9]{4})$"
    },
    "sourceIdList": {
      "type": "array",
      "items": {
        "$ref": "#/$defs/sourceId"
      },
      "uniqueItems": true
    }
  },
  "$ref": "#/$defs/evidenceMapOutput"
}

## Source context

{
  "document_id": "sha256:1e0651b6810ecba34a3dbc5b5b0209226f889004607c1f203540a48d64e5a93a",
  "metadata": {
    "title": "Deep Residual Learning for Image Recognition",
    "author": "Kaiming He Xiangyu Zhang Shaoqing Ren Jian Sun",
    "authors": [
      "Kaiming He Xiangyu Zhang Shaoqing Ren Jian Sun"
    ],
    "abstract": "Deeper neural networks are more difﬁcult to train. We present a residual learning framework to ease the training of networks that are substantially deeper than those used previously. We explicitly reformulate the layers as learning residual functions with reference to the layer inputs, instead of learning unreferenced functions. We provide comprehensive empirical evidence showing that these residual networks are easier to optimize, and can gain accuracy from considerably increased depth. On the ImageNet dataset we evaluate residual nets with a depth of up to 152 layers—8× deeper than VGG nets [41] but still having lower complexity. An ensemble of these residual nets achieves 3.57% error on the ImageNet test set. This result won the 1st place on the ILSVRC 2015 classiﬁcation task. We also present analysis on CIFAR-10 with 100 and 1000 layers.\n\nThe depth of representations is of central importance for many visual recognition tasks. Solely due to our extremely deep representations, we obtain a 28% relative improvement on the COCO object detection dataset. Deep residual nets are foundations of our submissions to ILSVRC & COCO 2015 competitions1, where we also won the 1st places on the tasks of ImageNet detection, ImageNet localization, COCO detection, and COCO segmentation.",
    "page_count": 12,
    "pdf_type": "digital",
    "quality": {
      "text_layer_page_ratio": 1.0,
      "dropped_corrupt_text_blocks": 17,
      "two_column_page_count": 12,
      "warnings": [
        "CORRUPT_TEXT_BLOCKS_DROPPED"
      ]
    }
  },
  "input_quality": {
    "fusion": {
      "sources": {
        "text": {
          "path": "intermediate/text_structure.json",
          "sha256": "915f17eec4f788b6aae94e0d83a90ed615a2104ee9d06f3a1ee73621bbb2d3b4"
        },
        "visuals": {
          "path": "intermediate/visual_assets.json",
          "sha256": "e8fa1e1077da8917bf73a719a855c1ede6d03ed59f5c1e1148b0ea2abd507f40"
        },
        "layout": {
          "path": "intermediate/layout.json",
          "sha256": "70f62f2c7b9a9d98cdd7a9095b1102eea66956ec69cd99b70afadd0255480e64"
        }
      },
      "counts": {
        "pages": 12,
        "sections": 19,
        "figures": 7,
        "tables": 14
      },
      "confidence": {
        "overall": 0.949,
        "text": 0.958,
        "layout": 0.92,
        "consistency": 0.97,
        "figures": 0.957,
        "tables": 0.958
      },
      "warnings": [
        {
          "code": "CORRUPT_TEXT_BLOCKS_DROPPED",
          "component": "text"
        }
      ]
    },
    "metadata_quality": {
      "text_layer_page_ratio": 1.0,
      "dropped_corrupt_text_blocks": 17,
      "two_column_page_count": 12,
      "warnings": [
        "CORRUPT_TEXT_BLOCKS_DROPPED"
      ]
    }
  },
  "sections": [
    {
      "id": "sec-0001",
      "title": "Abstract",
      "level": 1,
      "parent_id": null,
      "page_start": 0,
      "page_end": 0,
      "paragraphs": [
        {
          "source_id": "sec-0001-p0001",
          "text": "Deeper neural networks are more difﬁcult to train. We present a residual learning framework to ease the training of networks that are substantially deeper than those used previously. We explicitly reformulate the layers as learning residual functions with reference to the layer inputs, instead of learning unreferenced functions. We provide comprehensive empirical evidence showing that these residual networks are easier to optimize, and can gain accuracy from considerably increased depth. On the ImageNet dataset we evaluate residual nets with a depth of up to 152 layers—8× deeper than VGG nets [41] but still having lower complexity. An ensemble of these residual nets achieves 3.57% error on the ImageNet test set. This result won the 1st place on the ILSVRC 2015 classiﬁcation task. We also present analysis on CIFAR-10 with 100 and 1000 layers.",
          "role": "body",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0001-p0002",
          "text": "The depth of representations is of central importance for many visual recognition tasks. Solely due to our extremely deep representations, we obtain a 28% relative improvement on the COCO object detection dataset. Deep residual nets are foundations of our submissions to ILSVRC & COCO 2015 competitions1, where we also won the 1st places on the tasks of ImageNet detection, ImageNet localization, COCO detection, and COCO segmentation.",
          "role": "body",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0002",
      "title": "1. Introduction",
      "level": 1,
      "parent_id": null,
      "page_start": 0,
      "page_end": 1,
      "paragraphs": [
        {
          "source_id": "sec-0002-p0001",
          "text": "Deep convolutional neural networks [22, 21] have led to a series of breakthroughs for image classiﬁcation [21, 50, 40]. Deep networks naturally integrate low/mid/highlevel features [50] and classiﬁers in an end-to-end multilayer fashion, and the “levels” of features can be enriched by the number of stacked layers (depth). Recent evidence [41, 44] reveals that network depth is of crucial importance, and the leading results [41, 44, 13, 16] on the challenging ImageNet dataset [36] all exploit “very deep” [41] models, with a depth of sixteen [41] to thirty [16]. Many other nontrivial visual recognition tasks [8, 12, 7, 32, 27] have also",
          "role": "body",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0002",
          "text": "1http://image-net.org/challenges/LSVRC/2015/ and http://mscoco.org/dataset/#detections-challenge2015.",
          "role": "body",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0003",
          "text": "20",
          "role": "figure_text",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0004",
          "text": "20",
          "role": "figure_text",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0005",
          "text": "training error (%)",
          "role": "figure_text",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0006",
          "text": "56-layer",
          "role": "figure_text",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0007",
          "text": "test error (%)",
          "role": "figure_text",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0008",
          "text": "20-layer",
          "role": "figure_text",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0009",
          "text": "10",
          "role": "figure_text",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0010",
          "text": "10",
          "role": "figure_text",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0011",
          "text": "56-layer",
          "role": "figure_text",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0012",
          "text": "20-layer",
          "role": "figure_text",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0013",
          "text": "0 1 2 3 4 5 6 0",
          "role": "figure_text",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0014",
          "text": "0 1 2 3 4 5 6 0",
          "role": "figure_text",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0015",
          "text": "iter. (1e4)",
          "role": "figure_text",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0016",
          "text": "iter. (1e4)",
          "role": "figure_text",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0017",
          "text": "Figure 1. Training error (left) and test error (right) on CIFAR-10 with 20-layer and 56-layer “plain” networks. The deeper network has higher training error, and thus test error. Similar phenomena on ImageNet is presented in Fig. 4.",
          "role": "caption",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0018",
          "text": "greatly beneﬁted from very deep models.",
          "role": "body",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0019",
          "text": "Driven by the signiﬁcance of depth, a question arises: Is learning better networks as easy as stacking more layers? An obstacle to answering this question was the notorious problem of vanishing/exploding gradients [1, 9], which hamper convergence from the beginning. This problem, however, has been largely addressed by normalized initialization [23, 9, 37, 13] and intermediate normalization layers [16], which enable networks with tens of layers to start converging for stochastic gradient descent (SGD) with backpropagation [22].",
          "role": "body",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0020",
          "text": "When deeper networks are able to start converging, a degradation problem has been exposed: with the network depth increasing, accuracy gets saturated (which might be unsurprising) and then degrades rapidly. Unexpectedly, such degradation is not caused by overﬁtting, and adding more layers to a suitably deep model leads to higher training error, as reported in [11, 42] and thoroughly veriﬁed by our experiments. Fig. 1 shows a typical example.",
          "role": "body",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0021",
          "text": "The degradation (of training accuracy) indicates that not all systems are similarly easy to optimize. Let us consider a shallower architecture and its deeper counterpart that adds more layers onto it. There exists a solution by construction to the deeper model: the added layers are identity mapping, and the other layers are copied from the learned shallower model. The existence of this constructed solution indicates that a deeper model should produce no higher training error than its shallower counterpart. But experiments show that our current solvers on hand are unable to ﬁnd solutions that",
          "role": "body",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0022",
          "text": "x",
          "role": "figure_text",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0023",
          "text": "weight layer",
          "role": "figure_text",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0024",
          "text": "relu",
          "role": "figure_text",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0025",
          "text": "F(x) x",
          "role": "figure_text",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0026",
          "text": "weight layer",
          "role": "figure_text",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0027",
          "text": "identity",
          "role": "figure_text",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0028",
          "text": "Figure 2. Residual learning: a building block.",
          "role": "figure_text",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0029",
          "text": "are comparably good or better than the constructed solution (or unable to do so in feasible time).",
          "role": "body",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0030",
          "text": "In this paper, we address the degradation problem by introducing a deep residual learning framework. Instead of hoping each few stacked layers directly ﬁt a desired underlying mapping, we explicitly let these layers ﬁt a residual mapping. Formally, denoting the desired underlying mapping as H(x), we let the stacked nonlinear layers ﬁt another mapping of F(x) := H(x)−x. The original mapping is recast into F(x)+x. We hypothesize that it is easier to optimize the residual mapping than to optimize the original, unreferenced mapping. To the extreme, if an identity mapping were optimal, it would be easier to push the residual to zero than to ﬁt an identity mapping by a stack of nonlinear layers.",
          "role": "body",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0031",
          "text": "The formulation of F(x)+x can be realized by feedforward neural networks with “shortcut connections” (Fig. 2). Shortcut connections [2, 34, 49] are those skipping one or more layers. In our case, the shortcut connections simply perform identity mapping, and their outputs are added to the outputs of the stacked layers (Fig. 2). Identity shortcut connections add neither extra parameter nor computational complexity. The entire network can still be trained end-to-end by SGD with backpropagation, and can be easily implemented using common libraries (e.g., Caffe [19]) without modifying the solvers.",
          "role": "body",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0032",
          "text": "We present comprehensive experiments on ImageNet [36] to show the degradation problem and evaluate our method. We show that: 1) Our extremely deep residual nets are easy to optimize, but the counterpart “plain” nets (that simply stack layers) exhibit higher training error when the depth increases; 2) Our deep residual nets can easily enjoy accuracy gains from greatly increased depth, producing results substantially better than previous networks.",
          "role": "body",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0033",
          "text": "Similar phenomena are also shown on the CIFAR-10 set [20], suggesting that the optimization difﬁculties and the effects of our method are not just akin to a particular dataset. We present successfully trained models on this dataset with over 100 layers, and explore models with over 1000 layers.",
          "role": "body",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0034",
          "text": "On the ImageNet classiﬁcation dataset [36], we obtain excellent results by extremely deep residual nets. Our 152layer residual net is the deepest network ever presented on ImageNet, while still having lower complexity than VGG nets [41]. Our ensemble has 3.57% top-5 error on the",
          "role": "body",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0035",
          "text": "ImageNet test set, and won the 1st place in the ILSVRC 2015 classiﬁcation competition. The extremely deep representations also have excellent generalization performance on other recognition tasks, and lead us to further win the 1st places on: ImageNet detection, ImageNet localization, COCO detection, and COCO segmentation in ILSVRC & COCO 2015 competitions. This strong evidence shows that the residual learning principle is generic, and we expect that it is applicable in other vision and non-vision problems.",
          "role": "body",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0003",
      "title": "2. Related Work",
      "level": 1,
      "parent_id": null,
      "page_start": 1,
      "page_end": 2,
      "paragraphs": [
        {
          "source_id": "sec-0003-p0001",
          "text": "Residual Representations. In image recognition, VLAD [18] is a representation that encodes by the residual vectors with respect to a dictionary, and Fisher Vector [30] can be formulated as a probabilistic version [18] of VLAD. Both of them are powerful shallow representations for image retrieval and classiﬁcation [4, 48]. For vector quantization, encoding residual vectors [17] is shown to be more effective than encoding original vectors.",
          "role": "body",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0003-p0002",
          "text": "In low-level vision and computer graphics, for solving Partial Differential Equations (PDEs), the widely used Multigrid method [3] reformulates the system as subproblems at multiple scales, where each subproblem is responsible for the residual solution between a coarser and a ﬁner scale. An alternative to Multigrid is hierarchical basis preconditioning [45, 46], which relies on variables that represent residual vectors between two scales. It has been shown [3, 45, 46] that these solvers converge much faster than standard solvers that are unaware of the residual nature of the solutions. These methods suggest that a good reformulation or preconditioning can simplify the optimization.",
          "role": "body",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0003-p0003",
          "text": "Shortcut Connections. Practices and theories that lead to shortcut connections [2, 34, 49] have been studied for a long time. An early practice of training multi-layer perceptrons (MLPs) is to add a linear layer connected from the network input to the output [34, 49]. In [44, 24], a few intermediate layers are directly connected to auxiliary classiﬁers for addressing vanishing/exploding gradients. The papers of [39, 38, 31, 47] propose methods for centering layer responses, gradients, and propagated errors, implemented by shortcut connections. In [44], an “inception” layer is composed of a shortcut branch and a few deeper branches.",
          "role": "body",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0003-p0004",
          "text": "Concurrent with our work, “highway networks” [42, 43] present shortcut connections with gating functions [15]. These gates are data-dependent and have parameters, in contrast to our identity shortcuts that are parameter-free. When a gated shortcut is “closed” (approaching zero), the layers in highway networks represent non-residual functions. On the contrary, our formulation always learns residual functions; our identity shortcuts are never closed, and all information is always passed through, with additional residual functions to be learned. In addition, high-",
          "role": "body",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0003-p0005",
          "text": "way networks have not demonstrated accuracy gains with extremely increased depth (e.g., over 100 layers).",
          "role": "body",
          "page_start": 2,
          "page_end": 2,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0004",
      "title": "3. Deep Residual Learning",
      "level": 1,
      "parent_id": null,
      "page_start": 2,
      "page_end": 2,
      "paragraphs": []
    },
    {
      "id": "sec-0005",
      "title": "3.1. Residual Learning",
      "level": 2,
      "parent_id": "sec-0004",
      "page_start": 2,
      "page_end": 2,
      "paragraphs": [
        {
          "source_id": "sec-0005-p0001",
          "text": "Let us consider H(x) as an underlying mapping to be ﬁt by a few stacked layers (not necessarily the entire net), with x denoting the inputs to the ﬁrst of these layers. If one hypothesizes that multiple nonlinear layers can asymptotically approximate complicated functions2, then it is equivalent to hypothesize that they can asymptotically approximate the residual functions, i.e., H(x) −x (assuming that the input and output are of the same dimensions). So rather than expect stacked layers to approximate H(x), we explicitly let these layers approximate a residual function F(x) := H(x) −x. The original function thus becomes F(x)+x. Although both forms should be able to asymptotically approximate the desired functions (as hypothesized), the ease of learning might be different.",
          "role": "body",
          "page_start": 2,
          "page_end": 2,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0005-p0002",
          "text": "This reformulation is motivated by the counterintuitive phenomena about the degradation problem (Fig. 1, left). As we discussed in the introduction, if the added layers can be constructed as identity mappings, a deeper model should have training error no greater than its shallower counterpart. The degradation problem suggests that the solvers might have difﬁculties in approximating identity mappings by multiple nonlinear layers. With the residual learning reformulation, if identity mappings are optimal, the solvers may simply drive the weights of the multiple nonlinear layers toward zero to approach identity mappings.",
          "role": "body",
          "page_start": 2,
          "page_end": 2,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0005-p0003",
          "text": "In real cases, it is unlikely that identity mappings are optimal, but our reformulation may help to precondition the problem. If the optimal function is closer to an identity mapping than to a zero mapping, it should be easier for the solver to ﬁnd the perturbations with reference to an identity mapping, than to learn the function as a new one. We show by experiments (Fig. 7) that the learned residual functions in general have small responses, suggesting that identity mappings provide reasonable preconditioning.",
          "role": "body",
          "page_start": 2,
          "page_end": 2,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0006",
      "title": "3.2. Identity Mapping by Shortcuts",
      "level": 2,
      "parent_id": "sec-0004",
      "page_start": 2,
      "page_end": 2,
      "paragraphs": [
        {
          "source_id": "sec-0006-p0001",
          "text": "We adopt residual learning to every few stacked layers. A building block is shown in Fig. 2. Formally, in this paper we consider a building block deﬁned as:",
          "role": "body",
          "page_start": 2,
          "page_end": 2,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0006-p0002",
          "text": "y = F(x, {Wi}) + x. (1)",
          "role": "body",
          "page_start": 2,
          "page_end": 2,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0006-p0003",
          "text": "Here x and y are the input and output vectors of the layers considered. The function F(x, {Wi}) represents the residual mapping to be learned. For the example in Fig. 2 that has two layers, F = W2σ(W1x) in which σ denotes",
          "role": "body",
          "page_start": 2,
          "page_end": 2,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0006-p0004",
          "text": "2This hypothesis, however, is still an open question. See [28].",
          "role": "body",
          "page_start": 2,
          "page_end": 2,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0006-p0005",
          "text": "ReLU [29] and the biases are omitted for simplifying notations. The operation F + x is performed by a shortcut connection and element-wise addition. We adopt the second nonlinearity after the addition (i.e., σ(y), see Fig. 2).",
          "role": "body",
          "page_start": 2,
          "page_end": 2,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0006-p0006",
          "text": "The shortcut connections in Eqn.(1) introduce neither extra parameter nor computation complexity. This is not only attractive in practice but also important in our comparisons between plain and residual networks. We can fairly compare plain/residual networks that simultaneously have the same number of parameters, depth, width, and computational cost (except for the negligible element-wise addition).",
          "role": "body",
          "page_start": 2,
          "page_end": 2,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0006-p0007",
          "text": "The dimensions of x and F must be equal in Eqn.(1). If this is not the case (e.g., when changing the input/output channels), we can perform a linear projection Ws by the shortcut connections to match the dimensions:",
          "role": "body",
          "page_start": 2,
          "page_end": 2,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0006-p0008",
          "text": "y = F(x, {Wi}) + Wsx. (2)",
          "role": "body",
          "page_start": 2,
          "page_end": 2,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0006-p0009",
          "text": "We can also use a square matrix Ws in Eqn.(1). But we will show by experiments that the identity mapping is sufﬁcient for addressing the degradation problem and is economical, and thus Ws is only used when matching dimensions.",
          "role": "body",
          "page_start": 2,
          "page_end": 2,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0006-p0010",
          "text": "The form of the residual function F is ﬂexible. Experiments in this paper involve a function F that has two or three layers (Fig. 5), while more layers are possible. But if F has only a single layer, Eqn.(1) is similar to a linear layer: y = W1x + x, for which we have not observed advantages.",
          "role": "body",
          "page_start": 2,
          "page_end": 2,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0006-p0011",
          "text": "We also note that although the above notations are about fully-connected layers for simplicity, they are applicable to convolutional layers. The function F(x, {Wi}) can represent multiple convolutional layers. The element-wise addition is performed on two feature maps, channel by channel.",
          "role": "body",
          "page_start": 2,
          "page_end": 2,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0007",
      "title": "3.3. Network Architectures",
      "level": 2,
      "parent_id": "sec-0004",
      "page_start": 2,
      "page_end": 3,
      "paragraphs": [
        {
          "source_id": "sec-0007-p0001",
          "text": "We have tested various plain/residual nets, and have observed consistent phenomena. To provide instances for discussion, we describe two models for ImageNet as follows.",
          "role": "body",
          "page_start": 2,
          "page_end": 2,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0002",
          "text": "Plain Network. Our plain baselines (Fig. 3, middle) are mainly inspired by the philosophy of VGG nets [41] (Fig. 3, left). The convolutional layers mostly have 3×3 ﬁlters and follow two simple design rules: (i) for the same output feature map size, the layers have the same number of ﬁlters; and (ii) if the feature map size is halved, the number of ﬁlters is doubled so as to preserve the time complexity per layer. We perform downsampling directly by convolutional layers that have a stride of 2. The network ends with a global average pooling layer and a 1000-way fully-connected layer with softmax. The total number of weighted layers is 34 in Fig. 3 (middle).",
          "role": "body",
          "page_start": 2,
          "page_end": 2,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0003",
          "text": "It is worth noticing that our model has fewer ﬁlters and lower complexity than VGG nets [41] (Fig. 3, left). Our 34layer baseline has 3.6 billion FLOPs (multiply-adds), which is only 18% of VGG-19 (19.6 billion FLOPs).",
          "role": "body",
          "page_start": 2,
          "page_end": 2,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0004",
          "text": "VGG-19 34-layer plain",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0005",
          "text": "image 34-layer residual",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0006",
          "text": "image",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0007",
          "text": "image",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0008",
          "text": "output size: 224",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0009",
          "text": "3x3 conv, 64",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0010",
          "text": "3x3 conv, 64",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0011",
          "text": "pool, /2",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0012",
          "text": "output size: 112",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0013",
          "text": "3x3 conv, 128",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0014",
          "text": "3x3 conv, 128",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0015",
          "text": "7x7 conv, 64, /2",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0016",
          "text": "7x7 conv, 64, /2",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0017",
          "text": "pool, /2",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0018",
          "text": "pool, /2",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0019",
          "text": "pool, /2",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0020",
          "text": "output size: 56",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0021",
          "text": "3x3 conv, 256",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0022",
          "text": "3x3 conv, 64",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0023",
          "text": "3x3 conv, 64",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0024",
          "text": "3x3 conv, 256",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0025",
          "text": "3x3 conv, 64",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0026",
          "text": "3x3 conv, 64",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0027",
          "text": "3x3 conv, 256",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0028",
          "text": "3x3 conv, 64",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0029",
          "text": "3x3 conv, 64",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0030",
          "text": "3x3 conv, 256",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0031",
          "text": "3x3 conv, 64",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0032",
          "text": "3x3 conv, 64",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0033",
          "text": "3x3 conv, 64",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0034",
          "text": "3x3 conv, 64",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0035",
          "text": "3x3 conv, 64",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0036",
          "text": "3x3 conv, 64",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0037",
          "text": "pool, /2",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0038",
          "text": "3x3 conv, 128, /2",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0039",
          "text": "3x3 conv, 128, /2",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0040",
          "text": "output size: 28",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0041",
          "text": "3x3 conv, 512",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0042",
          "text": "3x3 conv, 128",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0043",
          "text": "3x3 conv, 128",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0044",
          "text": "3x3 conv, 512",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0045",
          "text": "3x3 conv, 128",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0046",
          "text": "3x3 conv, 128",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0047",
          "text": "3x3 conv, 512",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0048",
          "text": "3x3 conv, 128",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0049",
          "text": "3x3 conv, 128",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0050",
          "text": "3x3 conv, 512",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0051",
          "text": "3x3 conv, 128",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0052",
          "text": "3x3 conv, 128",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0053",
          "text": "3x3 conv, 128",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0054",
          "text": "3x3 conv, 128",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0055",
          "text": "3x3 conv, 128",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0056",
          "text": "3x3 conv, 128",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0057",
          "text": "3x3 conv, 128",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0058",
          "text": "3x3 conv, 128",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0059",
          "text": "output size: 14",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0060",
          "text": "pool, /2",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0061",
          "text": "3x3 conv, 256, /2",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0062",
          "text": "3x3 conv, 256, /2",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0063",
          "text": "3x3 conv, 512",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0064",
          "text": "3x3 conv, 256",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0065",
          "text": "3x3 conv, 256",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0066",
          "text": "3x3 conv, 512",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0067",
          "text": "3x3 conv, 256",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0068",
          "text": "3x3 conv, 256",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0069",
          "text": "3x3 conv, 512",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0070",
          "text": "3x3 conv, 256",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0071",
          "text": "3x3 conv, 256",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0072",
          "text": "3x3 conv, 512",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0073",
          "text": "3x3 conv, 256",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0074",
          "text": "3x3 conv, 256",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0075",
          "text": "3x3 conv, 256",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0076",
          "text": "3x3 conv, 256",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0077",
          "text": "3x3 conv, 256",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0078",
          "text": "3x3 conv, 256",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0079",
          "text": "3x3 conv, 256",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0080",
          "text": "3x3 conv, 256",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0081",
          "text": "3x3 conv, 256",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0082",
          "text": "3x3 conv, 256",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0083",
          "text": "3x3 conv, 256",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0084",
          "text": "3x3 conv, 256",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0085",
          "text": "3x3 conv, 256",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0086",
          "text": "3x3 conv, 256",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0087",
          "text": "3x3 conv, 256",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0088",
          "text": "3x3 conv, 256",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0089",
          "text": "output",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0090",
          "text": "pool, /2",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0091",
          "text": "3x3 conv, 512, /2",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0092",
          "text": "3x3 conv, 512, /2",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0093",
          "text": "size: 7",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0094",
          "text": "3x3 conv, 512",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0095",
          "text": "3x3 conv, 512",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0096",
          "text": "3x3 conv, 512",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0097",
          "text": "3x3 conv, 512",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0098",
          "text": "3x3 conv, 512",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0099",
          "text": "3x3 conv, 512",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0100",
          "text": "3x3 conv, 512",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0101",
          "text": "3x3 conv, 512",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0102",
          "text": "3x3 conv, 512",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0103",
          "text": "3x3 conv, 512",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0104",
          "text": "output",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0105",
          "text": "fc 4096",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0106",
          "text": "avg pool",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0107",
          "text": "avg pool",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0108",
          "text": "size: 1",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0109",
          "text": "fc 4096",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0110",
          "text": "fc 1000",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0111",
          "text": "fc 1000",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0112",
          "text": "fc 1000",
          "role": "figure_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0113",
          "text": "Figure 3. Example network architectures for ImageNet. Left: the VGG-19 model [41] (19.6 billion FLOPs) as a reference. Middle: a plain network with 34 parameter layers (3.6 billion FLOPs). Right: a residual network with 34 parameter layers (3.6 billion FLOPs). The dotted shortcuts increase dimensions. Table 1 shows more details and other variants.",
          "role": "caption",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0114",
          "text": "Residual Network. Based on the above plain network, we insert shortcut connections (Fig. 3, right) which turn the network into its counterpart residual version. The identity shortcuts (Eqn.(1)) can be directly used when the input and output are of the same dimensions (solid line shortcuts in Fig. 3). When the dimensions increase (dotted line shortcuts in Fig. 3), we consider two options: (A) The shortcut still performs identity mapping, with extra zero entries padded for increasing dimensions. This option introduces no extra parameter; (B) The projection shortcut in Eqn.(2) is used to match dimensions (done by 1×1 convolutions). For both options, when the shortcuts go across feature maps of two sizes, they are performed with a stride of 2.",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0008",
      "title": "3.4. Implementation",
      "level": 2,
      "parent_id": "sec-0004",
      "page_start": 3,
      "page_end": 3,
      "paragraphs": [
        {
          "source_id": "sec-0008-p0001",
          "text": "Our implementation for ImageNet follows the practice in [21, 41]. The image is resized with its shorter side randomly sampled in [256, 480] for scale augmentation [41]. A 224×224 crop is randomly sampled from an image or its horizontal ﬂip, with the per-pixel mean subtracted [21]. The standard color augmentation in [21] is used. We adopt batch normalization (BN) [16] right after each convolution and before activation, following [16]. We initialize the weights as in [13] and train all plain/residual nets from scratch. We use SGD with a mini-batch size of 256. The learning rate starts from 0.1 and is divided by 10 when the error plateaus, and the models are trained for up to 60 × 104 iterations. We use a weight decay of 0.0001 and a momentum of 0.9. We do not use dropout [14], following the practice in [16].",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0008-p0002",
          "text": "In testing, for comparison studies we adopt the standard 10-crop testing [21]. For best results, we adopt the fullyconvolutional form as in [41, 13], and average the scores at multiple scales (images are resized such that the shorter side is in {224, 256, 384, 480, 640}).",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0009",
      "title": "4. Experiments",
      "level": 1,
      "parent_id": null,
      "page_start": 3,
      "page_end": 3,
      "paragraphs": []
    },
    {
      "id": "sec-0010",
      "title": "4.1. ImageNet Classiﬁcation",
      "level": 2,
      "parent_id": "sec-0009",
      "page_start": 3,
      "page_end": 6,
      "paragraphs": [
        {
          "source_id": "sec-0010-p0001",
          "text": "We evaluate our method on the ImageNet 2012 classiﬁcation dataset [36] that consists of 1000 classes. The models are trained on the 1.28 million training images, and evaluated on the 50k validation images. We also obtain a ﬁnal result on the 100k test images, reported by the test server. We evaluate both top-1 and top-5 error rates.",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0002",
          "text": "Plain Networks. We ﬁrst evaluate 18-layer and 34-layer plain nets. The 34-layer plain net is in Fig. 3 (middle). The 18-layer plain net is of a similar form. See Table 1 for detailed architectures.",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0003",
          "text": "The results in Table 2 show that the deeper 34-layer plain net has higher validation error than the shallower 18-layer plain net. To reveal the reasons, in Fig. 4 (left) we compare their training/validation errors during the training procedure. We have observed the degradation problem - the",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.84,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0004",
          "text": "layer name output size 18-layer 34-layer 50-layer 101-layer 152-layer conv1 112×112 7×7, 64, stride 2",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0005",
          "text": "",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0006",
          "text": "conv2 x 56×56",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0007",
          "text": "3×3, 64 3×3, 64",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0008",
          "text": "3×3, 64 3×3, 64",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0009",
          "text": "×2",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0010",
          "text": "×3",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0011",
          "text": "",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0012",
          "text": "",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0013",
          "text": "3×3, 128 3×3, 128",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0014",
          "text": "3×3, 128 3×3, 128",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0015",
          "text": "×2",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0016",
          "text": "×4",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0017",
          "text": "",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0018",
          "text": "",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0019",
          "text": "3×3, 256 3×3, 256",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0020",
          "text": "3×3, 256 3×3, 256",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0021",
          "text": "×2",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0022",
          "text": "×6",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0023",
          "text": "",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0024",
          "text": "",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0025",
          "text": "3×3, 512 3×3, 512",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0026",
          "text": "3×3, 512 3×3, 512",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0027",
          "text": "×2",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0028",
          "text": "×3",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0029",
          "text": "",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0030",
          "text": "",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0031",
          "text": "",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0032",
          "text": "",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0033",
          "text": "",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0034",
          "text": "",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0035",
          "text": "1×1, 64 3×3, 64 1×1, 256",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0036",
          "text": "1×1, 64 3×3, 64 1×1, 256",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0037",
          "text": "1×1, 64 3×3, 64 1×1, 256",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0038",
          "text": "×3",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0039",
          "text": "×3",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0040",
          "text": "×3",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0041",
          "text": "",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0042",
          "text": "",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0043",
          "text": "",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0044",
          "text": "",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0045",
          "text": "",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0046",
          "text": "",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0047",
          "text": "",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0048",
          "text": "1×1, 128 3×3, 128 1×1, 512",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0049",
          "text": "1×1, 128 3×3, 128 1×1, 512",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0050",
          "text": "1×1, 128 3×3, 128 1×1, 512",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0051",
          "text": "×4",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0052",
          "text": "×4",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0053",
          "text": "×8",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0054",
          "text": "",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0055",
          "text": "",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0056",
          "text": "",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0057",
          "text": "",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0058",
          "text": "",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0059",
          "text": "",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0060",
          "text": "",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0061",
          "text": "1×1, 256 3×3, 256 1×1, 1024",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0062",
          "text": "1×1, 256 3×3, 256 1×1, 1024",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0063",
          "text": "1×1, 256 3×3, 256 1×1, 1024",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0064",
          "text": "×6",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0065",
          "text": "×23",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0066",
          "text": "×36",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0067",
          "text": "",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0068",
          "text": "",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0069",
          "text": "",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0070",
          "text": "",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0071",
          "text": "",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0072",
          "text": "",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0073",
          "text": "",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0074",
          "text": "1×1, 512 3×3, 512 1×1, 2048",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0075",
          "text": "1×1, 512 3×3, 512 1×1, 2048",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0076",
          "text": "1×1, 512 3×3, 512 1×1, 2048",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0077",
          "text": "×3",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0078",
          "text": "×3",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0079",
          "text": "×3",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0080",
          "text": "",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0081",
          "text": "",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0082",
          "text": "1×1 average pool, 1000-d fc, softmax FLOPs 1.8×109 3.6×109 3.8×109 7.6×109 11.3×109",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0083",
          "text": "Table 1. Architectures for ImageNet. Building blocks are shown in brackets (see also Fig. 5), with the numbers of blocks stacked. Downsampling is performed by conv3 1, conv4 1, and conv5 1 with a stride of 2.",
          "role": "caption",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0084",
          "text": "60",
          "role": "figure_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0085",
          "text": "50",
          "role": "figure_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0086",
          "text": "error (%)",
          "role": "figure_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0087",
          "text": "40",
          "role": "figure_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0088",
          "text": "60",
          "role": "figure_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0089",
          "text": "50",
          "role": "figure_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0090",
          "text": "error (%)",
          "role": "figure_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0091",
          "text": "40",
          "role": "figure_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0092",
          "text": "34-layer 18-layer",
          "role": "figure_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0093",
          "text": "30",
          "role": "figure_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0094",
          "text": "18-layer",
          "role": "figure_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0095",
          "text": "plain-18 plain-34",
          "role": "figure_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0096",
          "text": "0 10 20 30 40 50 20",
          "role": "figure_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0097",
          "text": "iter. (1e4)",
          "role": "figure_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0098",
          "text": "30",
          "role": "figure_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0099",
          "text": "ResNet-18 ResNet-34",
          "role": "figure_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0100",
          "text": "34-layer",
          "role": "figure_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0101",
          "text": "0 10 20 30 40 50 20",
          "role": "figure_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0102",
          "text": "iter. (1e4)",
          "role": "figure_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0103",
          "text": "Figure 4. Training on ImageNet. Thin curves denote training error, and bold curves denote validation error of the center crops. Left: plain networks of 18 and 34 layers. Right: ResNets of 18 and 34 layers. In this plot, the residual networks have no extra parameter compared to their plain counterparts.",
          "role": "caption",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0104",
          "text": "plain ResNet 18 layers 27.94 27.88 34 layers 28.54 25.03",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0105",
          "text": "Table 2. Top-1 error (%, 10-crop testing) on ImageNet validation. Here the ResNets have no extra parameter compared to their plain counterparts. Fig. 4 shows the training procedures.",
          "role": "caption",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0106",
          "text": "34-layer plain net has higher training error throughout the whole training procedure, even though the solution space of the 18-layer plain network is a subspace of that of the 34-layer one.",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0107",
          "text": "We argue that this optimization difﬁculty is unlikely to be caused by vanishing gradients. These plain networks are trained with BN [16], which ensures forward propagated signals to have non-zero variances. We also verify that the backward propagated gradients exhibit healthy norms with BN. So neither forward nor backward signals vanish. In fact, the 34-layer plain net is still able to achieve competitive accuracy (Table 3), suggesting that the solver works to some extent. We conjecture that the deep plain nets may have exponentially low convergence rates, which impact the",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0108",
          "text": "reducing of the training error3. The reason for such optimization difﬁculties will be studied in the future.",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0109",
          "text": "Residual Networks. Next we evaluate 18-layer and 34layer residual nets (ResNets). The baseline architectures are the same as the above plain nets, expect that a shortcut connection is added to each pair of 3×3 ﬁlters as in Fig. 3 (right). In the ﬁrst comparison (Table 2 and Fig. 4 right), we use identity mapping for all shortcuts and zero-padding for increasing dimensions (option A). So they have no extra parameter compared to the plain counterparts.",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0110",
          "text": "We have three major observations from Table 2 and Fig. 4. First, the situation is reversed with residual learning – the 34-layer ResNet is better than the 18-layer ResNet (by 2.8%). More importantly, the 34-layer ResNet exhibits considerably lower training error and is generalizable to the validation data. This indicates that the degradation problem is well addressed in this setting and we manage to obtain accuracy gains from increased depth.",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0111",
          "text": "Second, compared to its plain counterpart, the 34-layer",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0112",
          "text": "3We have experimented with more training iterations (3×) and still observed the degradation problem, suggesting that this problem cannot be feasibly addressed by simply using more iterations.",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0113",
          "text": "model top-1 err. top-5 err.",
          "role": "table_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0114",
          "text": "VGG-16 [41] 28.07 9.33",
          "role": "table_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0115",
          "text": "GoogLeNet [44] - 9.15",
          "role": "table_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0116",
          "text": "PReLU-net [13] 24.27 7.38",
          "role": "table_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0117",
          "text": "plain-34 28.54 10.02",
          "role": "table_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0118",
          "text": "ResNet-34 A 25.03 7.76",
          "role": "table_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0119",
          "text": "ResNet-34 B 24.52 7.46",
          "role": "table_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0120",
          "text": "ResNet-34 C 24.19 7.40",
          "role": "table_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0121",
          "text": "ResNet-50 22.85 6.71",
          "role": "table_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0122",
          "text": "ResNet-101 21.75 6.05",
          "role": "table_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0123",
          "text": "ResNet-152 21.43 5.71",
          "role": "table_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0124",
          "text": "Table 3. Error rates (%, 10-crop testing) on ImageNet validation. VGG-16 is based on our test. ResNet-50/101/152 are of option B that only uses projections for increasing dimensions.",
          "role": "caption",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0125",
          "text": "method top-1 err. top-5 err. VGG [41] (ILSVRC’14) - 8.43†",
          "role": "table_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0126",
          "text": "GoogLeNet [44] (ILSVRC’14) - 7.89 VGG [41] (v5) 24.4 7.1 PReLU-net [13] 21.59 5.71 BN-inception [16] 21.99 5.81 ResNet-34 B 21.84 5.71 ResNet-34 C 21.53 5.60 ResNet-50 20.74 5.25 ResNet-101 19.87 4.60 ResNet-152 19.38 4.49",
          "role": "table_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0127",
          "text": "Table 4. Error rates (%) of single-model results on the ImageNet validation set (except † reported on the test set).",
          "role": "caption",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0128",
          "text": "method top-5 err. (test) VGG [41] (ILSVRC’14) 7.32 GoogLeNet [44] (ILSVRC’14) 6.66 VGG [41] (v5) 6.8 PReLU-net [13] 4.94 BN-inception [16] 4.82 ResNet (ILSVRC’15) 3.57",
          "role": "table_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0129",
          "text": "Table 5. Error rates (%) of ensembles. The top-5 error is on the test set of ImageNet and reported by the test server.",
          "role": "caption",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0130",
          "text": "ResNet reduces the top-1 error by 3.5% (Table 2), resulting from the successfully reduced training error (Fig. 4 right vs. left). This comparison veriﬁes the effectiveness of residual learning on extremely deep systems.",
          "role": "body",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0131",
          "text": "Last, we also note that the 18-layer plain/residual nets are comparably accurate (Table 2), but the 18-layer ResNet converges faster (Fig. 4 right vs. left). When the net is “not overly deep” (18 layers here), the current SGD solver is still able to ﬁnd good solutions to the plain net. In this case, the ResNet eases the optimization by providing faster convergence at the early stage.",
          "role": "body",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0132",
          "text": "Identity vs. Projection Shortcuts. We have shown that",
          "role": "body",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0133",
          "text": "64-d 256-d",
          "role": "figure_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0134",
          "text": "1x1, 64 relu",
          "role": "figure_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0135",
          "text": "3x3, 64",
          "role": "figure_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0136",
          "text": "relu",
          "role": "figure_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0137",
          "text": "3x3, 64",
          "role": "figure_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0138",
          "text": "1x1, 256 relu",
          "role": "figure_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0139",
          "text": "3x3, 64",
          "role": "figure_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0140",
          "text": "relu",
          "role": "figure_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0141",
          "text": "relu",
          "role": "figure_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0142",
          "text": "Figure 5. A deeper residual function F for ImageNet. Left: a building block (on 56×56 feature maps) as in Fig. 3 for ResNet- 34. Right: a “bottleneck” building block for ResNet-50/101/152.",
          "role": "caption",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0143",
          "text": "parameter-free, identity shortcuts help with training. Next we investigate projection shortcuts (Eqn.(2)). In Table 3 we compare three options: (A) zero-padding shortcuts are used for increasing dimensions, and all shortcuts are parameterfree (the same as Table 2 and Fig. 4 right); (B) projection shortcuts are used for increasing dimensions, and other shortcuts are identity; and (C) all shortcuts are projections.",
          "role": "body",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0144",
          "text": "Table 3 shows that all three options are considerably better than the plain counterpart. B is slightly better than A. We argue that this is because the zero-padded dimensions in A indeed have no residual learning. C is marginally better than B, and we attribute this to the extra parameters introduced by many (thirteen) projection shortcuts. But the small differences among A/B/C indicate that projection shortcuts are not essential for addressing the degradation problem. So we do not use option C in the rest of this paper, to reduce memory/time complexity and model sizes. Identity shortcuts are particularly important for not increasing the complexity of the bottleneck architectures that are introduced below.",
          "role": "caption",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0145",
          "text": "Deeper Bottleneck Architectures. Next we describe our deeper nets for ImageNet. Because of concerns on the training time that we can afford, we modify the building block as a bottleneck design4. For each residual function F, we use a stack of 3 layers instead of 2 (Fig. 5). The three layers are 1×1, 3×3, and 1×1 convolutions, where the 1×1 layers are responsible for reducing and then increasing (restoring) dimensions, leaving the 3×3 layer a bottleneck with smaller input/output dimensions. Fig. 5 shows an example, where both designs have similar time complexity.",
          "role": "body",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0146",
          "text": "The parameter-free identity shortcuts are particularly important for the bottleneck architectures. If the identity shortcut in Fig. 5 (right) is replaced with projection, one can show that the time complexity and model size are doubled, as the shortcut is connected to the two high-dimensional ends. So identity shortcuts lead to more efﬁcient models for the bottleneck designs.",
          "role": "body",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0147",
          "text": "50-layer ResNet: We replace each 2-layer block in the",
          "role": "body",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0148",
          "text": "4Deeper non-bottleneck ResNets (e.g., Fig. 5 left) also gain accuracy from increased depth (as shown on CIFAR-10), but are not as economical as the bottleneck ResNets. So the usage of bottleneck designs is mainly due to practical considerations. We further note that the degradation problem of plain nets is also witnessed for the bottleneck designs.",
          "role": "body",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0149",
          "text": "34-layer net with this 3-layer bottleneck block, resulting in a 50-layer ResNet (Table 1). We use option B for increasing dimensions. This model has 3.8 billion FLOPs.",
          "role": "body",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0150",
          "text": "101-layer and 152-layer ResNets: We construct 101layer and 152-layer ResNets by using more 3-layer blocks (Table 1). Remarkably, although the depth is signiﬁcantly increased, the 152-layer ResNet (11.3 billion FLOPs) still has lower complexity than VGG-16/19 nets (15.3/19.6 billion FLOPs).",
          "role": "body",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0151",
          "text": "The 50/101/152-layer ResNets are more accurate than the 34-layer ones by considerable margins (Table 3 and 4). We do not observe the degradation problem and thus enjoy signiﬁcant accuracy gains from considerably increased depth. The beneﬁts of depth are witnessed for all evaluation metrics (Table 3 and 4).",
          "role": "body",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0152",
          "text": "Comparisons with State-of-the-art Methods. In Table 4 we compare with the previous best single-model results. Our baseline 34-layer ResNets have achieved very competitive accuracy. Our 152-layer ResNet has a single-model top-5 validation error of 4.49%. This single-model result outperforms all previous ensemble results (Table 5). We combine six models of different depth to form an ensemble (only with two 152-layer ones at the time of submitting). This leads to 3.57% top-5 error on the test set (Table 5). This entry won the 1st place in ILSVRC 2015.",
          "role": "body",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0011",
      "title": "4.2. CIFAR-10 and Analysis",
      "level": 2,
      "parent_id": "sec-0009",
      "page_start": 6,
      "page_end": 7,
      "paragraphs": [
        {
          "source_id": "sec-0011-p0001",
          "text": "We conducted more studies on the CIFAR-10 dataset [20], which consists of 50k training images and 10k testing images in 10 classes. We present experiments trained on the training set and evaluated on the test set. Our focus is on the behaviors of extremely deep networks, but not on pushing the state-of-the-art results, so we intentionally use simple architectures as follows.",
          "role": "body",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0002",
          "text": "The plain/residual architectures follow the form in Fig. 3 (middle/right). The network inputs are 32×32 images, with the per-pixel mean subtracted. The ﬁrst layer is 3×3 convolutions. Then we use a stack of 6n layers with 3×3 convolutions on the feature maps of sizes {32, 16, 8} respectively, with 2n layers for each feature map size. The numbers of ﬁlters are {16, 32, 64} respectively. The subsampling is performed by convolutions with a stride of 2. The network ends with a global average pooling, a 10-way fully-connected layer, and softmax. There are totally 6n+2 stacked weighted layers. The following table summarizes the architecture:",
          "role": "body",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0003",
          "text": "output map size 32×32 16×16 8×8 # layers 1+2n 2n 2n # ﬁlters 16 32 64",
          "role": "body",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0004",
          "text": "When shortcut connections are used, they are connected to the pairs of 3×3 layers (totally 3n shortcuts). On this dataset we use identity shortcuts in all cases (i.e., option A),",
          "role": "body",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0005",
          "text": "method error (%) Maxout [10] 9.38 NIN [25] 8.81 DSN [24] 8.22 # layers # params FitNet [35] 19 2.5M 8.39 Highway [42, 43] 19 2.3M 7.54 (7.72±0.16) Highway [42, 43] 32 1.25M 8.80 ResNet 20 0.27M 8.75 ResNet 32 0.46M 7.51 ResNet 44 0.66M 7.17 ResNet 56 0.85M 6.97 ResNet 110 1.7M 6.43 (6.61±0.16) ResNet 1202 19.4M 7.93",
          "role": "table_text",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0006",
          "text": "Table 6. Classiﬁcation error on the CIFAR-10 test set. All methods are with data augmentation. For ResNet-110, we run it 5 times and show “best (mean±std)” as in [43].",
          "role": "caption",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0007",
          "text": "so our residual models have exactly the same depth, width, and number of parameters as the plain counterparts.",
          "role": "body",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0008",
          "text": "We use a weight decay of 0.0001 and momentum of 0.9, and adopt the weight initialization in [13] and BN [16] but with no dropout. These models are trained with a minibatch size of 128 on two GPUs. We start with a learning rate of 0.1, divide it by 10 at 32k and 48k iterations, and terminate training at 64k iterations, which is determined on a 45k/5k train/val split. We follow the simple data augmentation in [24] for training: 4 pixels are padded on each side, and a 32×32 crop is randomly sampled from the padded image or its horizontal ﬂip. For testing, we only evaluate the single view of the original 32×32 image.",
          "role": "body",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0009",
          "text": "We compare n = {3, 5, 7, 9}, leading to 20, 32, 44, and 56-layer networks. Fig. 6 (left) shows the behaviors of the plain nets. The deep plain nets suffer from increased depth, and exhibit higher training error when going deeper. This phenomenon is similar to that on ImageNet (Fig. 4, left) and on MNIST (see [42]), suggesting that such an optimization difﬁculty is a fundamental problem.",
          "role": "body",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0010",
          "text": "Fig. 6 (middle) shows the behaviors of ResNets. Also similar to the ImageNet cases (Fig. 4, right), our ResNets manage to overcome the optimization difﬁculty and demonstrate accuracy gains when the depth increases.",
          "role": "caption",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0011",
          "text": "We further explore n = 18 that leads to a 110-layer ResNet. In this case, we ﬁnd that the initial learning rate of 0.1 is slightly too large to start converging5. So we use 0.01 to warm up the training until the training error is below 80% (about 400 iterations), and then go back to 0.1 and continue training. The rest of the learning schedule is as done previously. This 110-layer network converges well (Fig. 6, middle). It has fewer parameters than other deep and thin",
          "role": "body",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0012",
          "text": "5With an initial learning rate of 0.1, it starts converging (<90% error) after several epochs, but still reaches similar accuracy.",
          "role": "body",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0013",
          "text": "ResNet-20 ResNet-32 ResNet-44 ResNet-56 ResNet-110 56-layer",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0014",
          "text": "error (%)",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0015",
          "text": "error (%)",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0016",
          "text": "10",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0017",
          "text": "10",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0018",
          "text": "20-layer",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0019",
          "text": "5",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0020",
          "text": "5",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0021",
          "text": "plain-20 plain-32 plain-44 plain-56",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0022",
          "text": "0 1 2 3 4 5 6 0",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0023",
          "text": "iter. (1e4)",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0024",
          "text": "error (%)",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0025",
          "text": "10",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0026",
          "text": "20-layer",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0027",
          "text": "110-layer",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0028",
          "text": "5",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0029",
          "text": "4 5 6 0 1",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0030",
          "text": "0 1 2 3 4 5 6 0",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0031",
          "text": "iter. (1e4)",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0032",
          "text": "iter. (1e4)",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0033",
          "text": "Figure 6. Training on CIFAR-10. Dashed lines denote training error, and bold lines denote testing error. Left: plain networks. The error of plain-110 is higher than 60% and not displayed. Middle: ResNets. Right: ResNets with 110 and 1202 layers.",
          "role": "caption",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0034",
          "text": "20",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0035",
          "text": "20",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0036",
          "text": "plain-20 plain-56 ResNet-20 ResNet-56 ResNet-110",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0037",
          "text": "3",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0038",
          "text": "std",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0039",
          "text": "2",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0040",
          "text": "1",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0041",
          "text": "0 20 40 60 80 100",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0042",
          "text": "layer index (original)",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0043",
          "text": "plain-20 plain-56 ResNet-20 ResNet-56 ResNet-110",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0044",
          "text": "3",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0045",
          "text": "std",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0046",
          "text": "2",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0047",
          "text": "1",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0048",
          "text": "0 20 40 60 80 100",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0049",
          "text": "layer index (sorted by magnitude)",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0050",
          "text": "Figure 7. Standard deviations (std) of layer responses on CIFAR- 10. The responses are the outputs of each 3×3 layer, after BN and before nonlinearity. Top: the layers are shown in their original order. Bottom: the responses are ranked in descending order.",
          "role": "caption",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0051",
          "text": "networks such as FitNet [35] and Highway [42] (Table 6), yet is among the state-of-the-art results (6.43%, Table 6).",
          "role": "body",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0052",
          "text": "Analysis of Layer Responses. Fig. 7 shows the standard deviations (std) of the layer responses. The responses are the outputs of each 3×3 layer, after BN and before other nonlinearity (ReLU/addition). For ResNets, this analysis reveals the response strength of the residual functions. Fig. 7 shows that ResNets have generally smaller responses than their plain counterparts. These results support our basic motivation (Sec.3.1) that the residual functions might be generally closer to zero than the non-residual functions. We also notice that the deeper ResNet has smaller magnitudes of responses, as evidenced by the comparisons among ResNet-20, 56, and 110 in Fig. 7. When there are more layers, an individual layer of ResNets tends to modify the signal less.",
          "role": "body",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0053",
          "text": "Exploring Over 1000 layers. We explore an aggressively deep model of over 1000 layers. We set n = 200 that leads to a 1202-layer network, which is trained as described above. Our method shows no optimization difﬁculty, and this 103-layer network is able to achieve training error <0.1% (Fig. 6, right). Its test error is still fairly good (7.93%, Table 6).",
          "role": "body",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0054",
          "text": "But there are still open problems on such aggressively deep models. The testing result of this 1202-layer network is worse than that of our 110-layer network, although both",
          "role": "body",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0055",
          "text": "20",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0056",
          "text": "residual-110 residual-1202",
          "role": "figure_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0057",
          "text": "training data 07+12 07++12 test data VOC 07 test VOC 12 test VGG-16 73.2 70.4 ResNet-101 76.4 73.8",
          "role": "table_text",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0058",
          "text": "Table 7. Object detection mAP (%) on the PASCAL VOC 2007/2012 test sets using baseline Faster R-CNN. See also Table 10 and 11 for better results.",
          "role": "caption",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0059",
          "text": "metric mAP@.5 mAP@[.5, .95] VGG-16 41.5 21.2 ResNet-101 48.4 27.2",
          "role": "body",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0060",
          "text": "Table 8. Object detection mAP (%) on the COCO validation set using baseline Faster R-CNN. See also Table 9 for better results.",
          "role": "caption",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0061",
          "text": "have similar training error. We argue that this is because of overﬁtting. The 1202-layer network may be unnecessarily large (19.4M) for this small dataset. Strong regularization such as maxout [10] or dropout [14] is applied to obtain the best results ([10, 25, 24, 35]) on this dataset. In this paper, we use no maxout/dropout and just simply impose regularization via deep and thin architectures by design, without distracting from the focus on the difﬁculties of optimization. But combining with stronger regularization may improve results, which we will study in the future.",
          "role": "body",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0012",
      "title": "4.3. Object Detection on PASCAL and MS COCO",
      "level": 2,
      "parent_id": "sec-0009",
      "page_start": 7,
      "page_end": 7,
      "paragraphs": [
        {
          "source_id": "sec-0012-p0001",
          "text": "Our method has good generalization performance on other recognition tasks. Table 7 and 8 show the object detection baseline results on PASCAL VOC 2007 and 2012 [5] and COCO [26]. We adopt Faster R-CNN [32] as the detection method. Here we are interested in the improvements of replacing VGG-16 [41] with ResNet-101. The detection implementation (see appendix) of using both models is the same, so the gains can only be attributed to better networks. Most remarkably, on the challenging COCO dataset we obtain a 6.0% increase in COCO’s standard metric (mAP@[.5, .95]), which is a 28% relative improvement. This gain is solely due to the learned representations.",
          "role": "body",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0012-p0002",
          "text": "Based on deep residual nets, we won the 1st places in several tracks in ILSVRC & COCO 2015 competitions: ImageNet detection, ImageNet localization, COCO detection, and COCO segmentation. The details are in the appendix.",
          "role": "body",
          "page_start": 7,
          "page_end": 7,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0013",
      "title": "References",
      "level": 1,
      "parent_id": null,
      "page_start": 8,
      "page_end": 8,
      "paragraphs": [
        {
          "source_id": "sec-0013-p0001",
          "text": "[1] Y. Bengio, P. Simard, and P. Frasconi. Learning long-term dependen-",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0002",
          "text": "cies with gradient descent is difﬁcult. IEEE Transactions on Neural Networks, 5(2):157–166, 1994. [2] C. M. Bishop. Neural networks for pattern recognition. Oxford university press, 1995. [3] W. L. Briggs, S. F. McCormick, et al. A Multigrid Tutorial. Siam,",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0003",
          "text": "2000. [4] K. Chatﬁeld, V. Lempitsky, A. Vedaldi, and A. Zisserman. The devil",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0004",
          "text": "is in the details: an evaluation of recent feature encoding methods. In BMVC, 2011. [5] M. Everingham, L. Van Gool, C. K. Williams, J. Winn, and A. Zis-",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0005",
          "text": "serman. The Pascal Visual Object Classes (VOC) Challenge. IJCV, pages 303–338, 2010. [6] S. Gidaris and N. Komodakis. Object detection via a multi-region &",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0006",
          "text": "semantic segmentation-aware cnn model. In ICCV, 2015. [7] R. Girshick. Fast R-CNN. In ICCV, 2015. [8] R. Girshick, J. Donahue, T. Darrell, and J. Malik. Rich feature hier-",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0007",
          "text": "archies for accurate object detection and semantic segmentation. In CVPR, 2014. [9] X. Glorot and Y. Bengio. Understanding the difﬁculty of training",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0008",
          "text": "deep feedforward neural networks. In AISTATS, 2010. [10] I. J. Goodfellow, D. Warde-Farley, M. Mirza, A. Courville, and",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0009",
          "text": "Y. Bengio. Maxout networks. arXiv:1302.4389, 2013. [11] K. He and J. Sun. Convolutional neural networks at constrained time",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0010",
          "text": "cost. In CVPR, 2015. [12] K. He, X. Zhang, S. Ren, and J. Sun. Spatial pyramid pooling in deep",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0011",
          "text": "convolutional networks for visual recognition. In ECCV, 2014. [13] K. He, X. Zhang, S. Ren, and J. Sun. Delving deep into rectiﬁers:",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0012",
          "text": "Surpassing human-level performance on imagenet classiﬁcation. In ICCV, 2015. [14] G. E. Hinton, N. Srivastava, A. Krizhevsky, I. Sutskever, and",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0013",
          "text": "R. R. Salakhutdinov. Improving neural networks by preventing coadaptation of feature detectors. arXiv:1207.0580, 2012. [15] S. Hochreiter and J. Schmidhuber. Long short-term memory. Neural",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0014",
          "text": "computation, 9(8):1735–1780, 1997. [16] S. Ioffe and C. Szegedy. Batch normalization: Accelerating deep",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0015",
          "text": "network training by reducing internal covariate shift. In ICML, 2015. [17] H. Jegou, M. Douze, and C. Schmid. Product quantization for nearest",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0016",
          "text": "neighbor search. TPAMI, 33, 2011. [18] H. Jegou, F. Perronnin, M. Douze, J. Sanchez, P. Perez, and",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0017",
          "text": "C. Schmid. Aggregating local image descriptors into compact codes. TPAMI, 2012. [19] Y. Jia, E. Shelhamer, J. Donahue, S. Karayev, J. Long, R. Girshick,",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0018",
          "text": "S. Guadarrama, and T. Darrell. Caffe: Convolutional architecture for fast feature embedding. arXiv:1408.5093, 2014. [20] A. Krizhevsky. Learning multiple layers of features from tiny im-",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0019",
          "text": "ages. Tech Report, 2009. [21] A. Krizhevsky, I. Sutskever, and G. Hinton. Imagenet classiﬁcation",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0020",
          "text": "with deep convolutional neural networks. In NIPS, 2012. [22] Y. LeCun, B. Boser, J. S. Denker, D. Henderson, R. E. Howard,",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0021",
          "text": "W. Hubbard, and L. D. Jackel. Backpropagation applied to handwritten zip code recognition. Neural computation, 1989. [23] Y. LeCun, L. Bottou, G. B. Orr, and K.-R. M¨uller. Efﬁcient backprop.",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0022",
          "text": "In Neural Networks: Tricks of the Trade, pages 9–50. Springer, 1998. [24] C.-Y. Lee, S. Xie, P. Gallagher, Z. Zhang, and Z. Tu. Deeplysupervised nets. arXiv:1409.5185, 2014. [25] M. Lin, Q. Chen, and S. Yan. Network in network. arXiv:1312.4400,",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0023",
          "text": "2013. [26] T.-Y. Lin, M. Maire, S. Belongie, J. Hays, P. Perona, D. Ramanan,",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0024",
          "text": "P. Doll´ar, and C. L. Zitnick. Microsoft COCO: Common objects in context. In ECCV. 2014. [27] J. Long, E. Shelhamer, and T. Darrell. Fully convolutional networks",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0025",
          "text": "for semantic segmentation. In CVPR, 2015.",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0026",
          "text": "[28] G. Mont´ufar, R. Pascanu, K. Cho, and Y. Bengio. On the number of",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0027",
          "text": "linear regions of deep neural networks. In NIPS, 2014. [29] V. Nair and G. E. Hinton. Rectiﬁed linear units improve restricted",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0028",
          "text": "boltzmann machines. In ICML, 2010. [30] F. Perronnin and C. Dance. Fisher kernels on visual vocabularies for",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0029",
          "text": "image categorization. In CVPR, 2007. [31] T. Raiko, H. Valpola, and Y. LeCun. Deep learning made easier by",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0030",
          "text": "linear transformations in perceptrons. In AISTATS, 2012. [32] S. Ren, K. He, R. Girshick, and J. Sun. Faster R-CNN: Towards",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0031",
          "text": "real-time object detection with region proposal networks. In NIPS, 2015. [33] S. Ren, K. He, R. Girshick, X. Zhang, and J. Sun. Object detection",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0032",
          "text": "networks on convolutional feature maps. arXiv:1504.06066, 2015. [34] B. D. Ripley. Pattern recognition and neural networks. Cambridge",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0033",
          "text": "university press, 1996. [35] A. Romero, N. Ballas, S. E. Kahou, A. Chassang, C. Gatta, and",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0034",
          "text": "Y. Bengio. Fitnets: Hints for thin deep nets. In ICLR, 2015. [36] O. Russakovsky, J. Deng, H. Su, J. Krause, S. Satheesh, S. Ma,",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0035",
          "text": "Z. Huang, A. Karpathy, A. Khosla, M. Bernstein, et al. Imagenet large scale visual recognition challenge. arXiv:1409.0575, 2014. [37] A. M. Saxe, J. L. McClelland, and S. Ganguli. Exact solutions to",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0036",
          "text": "the nonlinear dynamics of learning in deep linear neural networks. arXiv:1312.6120, 2013. [38] N. N. Schraudolph. Accelerated gradient descent by factor-centering",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0037",
          "text": "decomposition. Technical report, 1998. [39] N. N. Schraudolph. Centering neural network gradient factors. In",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0038",
          "text": "Neural Networks: Tricks of the Trade, pages 207–226. Springer, 1998. [40] P. Sermanet, D. Eigen, X. Zhang, M. Mathieu, R. Fergus, and Y. Le-",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0039",
          "text": "Cun. Overfeat: Integrated recognition, localization and detection using convolutional networks. In ICLR, 2014. [41] K. Simonyan and A. Zisserman. Very deep convolutional networks",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0040",
          "text": "for large-scale image recognition. In ICLR, 2015. [42] R. K. Srivastava, K. Greff, and J. Schmidhuber. Highway networks.",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0041",
          "text": "arXiv:1505.00387, 2015. [43] R. K. Srivastava, K. Greff, and J. Schmidhuber. Training very deep",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0042",
          "text": "networks. 1507.06228, 2015. [44] C. Szegedy, W. Liu, Y. Jia, P. Sermanet, S. Reed, D. Anguelov, D. Er-",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0043",
          "text": "han, V. Vanhoucke, and A. Rabinovich. Going deeper with convolutions. In CVPR, 2015. [45] R. Szeliski. Fast surface interpolation using hierarchical basis func-",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0044",
          "text": "tions. TPAMI, 1990. [46] R. Szeliski. Locally adapted hierarchical basis preconditioning. In",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0045",
          "text": "SIGGRAPH, 2006. [47] T. Vatanen, T. Raiko, H. Valpola, and Y. LeCun. Pushing stochas-",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0046",
          "text": "tic gradient towards second-order methods–backpropagation learning with transformations in nonlinearities. In Neural Information Processing, 2013. [48] A. Vedaldi and B. Fulkerson. VLFeat: An open and portable library",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0047",
          "text": "of computer vision algorithms, 2008. [49] W. Venables and B. Ripley. Modern applied statistics with s-plus.",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0048",
          "text": "1999. [50] M. D. Zeiler and R. Fergus. Visualizing and understanding convolu-",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0049",
          "text": "tional neural networks. In ECCV, 2014.",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0014",
      "title": "A. Object Detection Baselines",
      "level": 1,
      "parent_id": null,
      "page_start": 9,
      "page_end": 9,
      "paragraphs": [
        {
          "source_id": "sec-0014-p0001",
          "text": "In this section we introduce our detection method based on the baseline Faster R-CNN [32] system. The models are initialized by the ImageNet classiﬁcation models, and then ﬁne-tuned on the object detection data. We have experimented with ResNet-50/101 at the time of the ILSVRC & COCO 2015 detection competitions.",
          "role": "body",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0014-p0002",
          "text": "Unlike VGG-16 used in [32], our ResNet has no hidden fc layers. We adopt the idea of “Networks on Conv feature maps” (NoC) [33] to address this issue. We compute the full-image shared conv feature maps using those layers whose strides on the image are no greater than 16 pixels (i.e., conv1, conv2 x, conv3 x, and conv4 x, totally 91 conv layers in ResNet-101; Table 1). We consider these layers as analogous to the 13 conv layers in VGG-16, and by doing so, both ResNet and VGG-16 have conv feature maps of the same total stride (16 pixels). These layers are shared by a region proposal network (RPN, generating 300 proposals) [32] and a Fast R-CNN detection network [7]. RoI pooling [7] is performed before conv5 1. On this RoI-pooled feature, all layers of conv5 x and up are adopted for each region, playing the roles of VGG-16’s fc layers. The ﬁnal classiﬁcation layer is replaced by two sibling layers (classiﬁcation and box regression [7]).",
          "role": "body",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0014-p0003",
          "text": "For the usage of BN layers, after pre-training, we compute the BN statistics (means and variances) for each layer on the ImageNet training set. Then the BN layers are ﬁxed during ﬁne-tuning for object detection. As such, the BN layers become linear activations with constant offsets and scales, and BN statistics are not updated by ﬁne-tuning. We ﬁx the BN layers mainly for reducing memory consumption in Faster R-CNN training.",
          "role": "body",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0015",
      "title": "PASCAL VOC",
      "level": 2,
      "parent_id": "sec-0014",
      "page_start": 9,
      "page_end": 9,
      "paragraphs": [
        {
          "source_id": "sec-0015-p0001",
          "text": "Following [7, 32], for the PASCAL VOC 2007 test set, we use the 5k trainval images in VOC 2007 and 16k trainval images in VOC 2012 for training (“07+12”). For the PASCAL VOC 2012 test set, we use the 10k trainval+test images in VOC 2007 and 16k trainval images in VOC 2012 for training (“07++12”). The hyper-parameters for training Faster R-CNN are the same as in [32]. Table 7 shows the results. ResNet-101 improves the mAP by >3% over VGG-16. This gain is solely because of the improved features learned by ResNet.",
          "role": "body",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0016",
      "title": "MS COCO",
      "level": 2,
      "parent_id": "sec-0014",
      "page_start": 9,
      "page_end": 9,
      "paragraphs": [
        {
          "source_id": "sec-0016-p0001",
          "text": "The MS COCO dataset [26] involves 80 object categories. We evaluate the PASCAL VOC metric (mAP @ IoU = 0.5) and the standard COCO metric (mAP @ IoU = .5:.05:.95). We use the 80k images on the train set for training and the 40k images on the val set for evaluation. Our detection system for COCO is similar to that for PASCAL VOC. We train the COCO models with an 8-GPU implementation, and thus the RPN step has a mini-batch size of",
          "role": "body",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0016-p0002",
          "text": "8 images (i.e., 1 per GPU) and the Fast R-CNN step has a mini-batch size of 16 images. The RPN step and Fast R- CNN step are both trained for 240k iterations with a learning rate of 0.001 and then for 80k iterations with 0.0001.",
          "role": "body",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0016-p0003",
          "text": "Table 8 shows the results on the MS COCO validation set. ResNet-101 has a 6% increase of mAP@[.5, .95] over VGG-16, which is a 28% relative improvement, solely contributed by the features learned by the better network. Remarkably, the mAP@[.5, .95]’s absolute increase (6.0%) is nearly as big as mAP@.5’s (6.9%). This suggests that a deeper network can improve both recognition and localization.",
          "role": "caption",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0017",
      "title": "B. Object Detection Improvements",
      "level": 1,
      "parent_id": null,
      "page_start": 9,
      "page_end": 10,
      "paragraphs": [
        {
          "source_id": "sec-0017-p0001",
          "text": "For completeness, we report the improvements made for the competitions. These improvements are based on deep features and thus should beneﬁt from residual learning.",
          "role": "body",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0017-p0002",
          "text": "MS COCO Box reﬁnement. Our box reﬁnement partially follows the iterative localization in [6]. In Faster R-CNN, the ﬁnal output is a regressed box that is different from its proposal box. So for inference, we pool a new feature from the regressed box and obtain a new classiﬁcation score and a new regressed box. We combine these 300 new predictions with the original 300 predictions. Non-maximum suppression (NMS) is applied on the union set of predicted boxes using an IoU threshold of 0.3 [8], followed by box voting [6]. Box reﬁnement improves mAP by about 2 points (Table 9).",
          "role": "body",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0017-p0003",
          "text": "Global context. We combine global context in the Fast R-CNN step. Given the full-image conv feature map, we pool a feature by global Spatial Pyramid Pooling [12] (with a “single-level” pyramid) which can be implemented as “RoI” pooling using the entire image’s bounding box as the RoI. This pooled feature is fed into the post-RoI layers to obtain a global context feature. This global feature is concatenated with the original per-region feature, followed by the sibling classiﬁcation and box regression layers. This new structure is trained end-to-end. Global context improves mAP@.5 by about 1 point (Table 9).",
          "role": "body",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0017-p0004",
          "text": "Multi-scale testing. In the above, all results are obtained by single-scale training/testing as in [32], where the image’s shorter side is s = 600 pixels. Multi-scale training/testing has been developed in [12, 7] by selecting a scale from a feature pyramid, and in [33] by using maxout layers. In our current implementation, we have performed multi-scale testing following [33]; we have not performed multi-scale training because of limited time. In addition, we have performed multi-scale testing only for the Fast R-CNN step (but not yet for the RPN step). With a trained model, we compute conv feature maps on an image pyramid, where the image’s shorter sides are s ∈{200, 400, 600, 800, 1000}.",
          "role": "body",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0017-p0005",
          "text": "training data COCO train COCO trainval test data COCO val COCO test-dev mAP @.5 @[.5, .95] @.5 @[.5, .95] baseline Faster R-CNN (VGG-16) 41.5 21.2 baseline Faster R-CNN (ResNet-101) 48.4 27.2 +box reﬁnement 49.9 29.9 +context 51.1 30.0 53.3 32.2 +multi-scale testing 53.8 32.5 55.7 34.9 ensemble 59.0 37.4",
          "role": "table_text",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0017-p0006",
          "text": "Table 9. Object detection improvements on MS COCO using Faster R-CNN and ResNet-101.",
          "role": "caption",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0017-p0007",
          "text": "system net data mAP areo bike bird boat bottle bus car cat chair cow table dog horse mbike person plant sheep sofa train tv baseline VGG-16 07+12 73.2 76.5 79.0 70.9 65.5 52.1 83.1 84.7 86.4 52.0 81.9 65.7 84.8 84.6 77.5 76.7 38.8 73.6 73.9 83.0 72.6 baseline ResNet-101 07+12 76.4 79.8 80.7 76.2 68.3 55.9 85.1 85.3 89.8 56.7 87.8 69.4 88.3 88.9 80.9 78.4 41.7 78.6 79.8 85.3 72.0 baseline+++ ResNet-101 COCO+07+12 85.6 90.0 89.6 87.8 80.8 76.1 89.9 89.9 89.6 75.5 90.0 80.7 89.6 90.3 89.1 88.7 65.4 88.1 85.6 89.0 86.8",
          "role": "table_text",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0017-p0008",
          "text": "Table 10. Detection results on the PASCAL VOC 2007 test set. The baseline is the Faster R-CNN system. The system “baseline+++” include box reﬁnement, context, and multi-scale testing in Table 9.",
          "role": "caption",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0017-p0009",
          "text": "system net data mAP areo bike bird boat bottle bus car cat chair cow table dog horse mbike person plant sheep sofa train tv baseline VGG-16 07++12 70.4 84.9 79.8 74.3 53.9 49.8 77.5 75.9 88.5 45.6 77.1 55.3 86.9 81.7 80.9 79.6 40.1 72.6 60.9 81.2 61.5 baseline ResNet-101 07++12 73.8 86.5 81.6 77.2 58.0 51.0 78.6 76.6 93.2 48.6 80.4 59.0 92.1 85.3 84.8 80.7 48.1 77.3 66.5 84.7 65.6 baseline+++ ResNet-101 COCO+07++12 83.8 92.1 88.4 84.8 75.9 71.4 86.3 87.8 94.2 66.8 89.4 69.2 93.9 91.9 90.9 89.6 67.9 88.2 76.8 90.3 80.0",
          "role": "table_text",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0017-p0010",
          "text": "Table 11. Detection results on the PASCAL VOC 2012 test set (http://host.robots.ox.ac.uk:8080/leaderboard/ displaylb.php?challengeid=11&compid=4). The baseline is the Faster R-CNN system. The system “baseline+++” include box reﬁnement, context, and multi-scale testing in Table 9.",
          "role": "caption",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0017-p0011",
          "text": "We select two adjacent scales from the pyramid following [33]. RoI pooling and subsequent layers are performed on the feature maps of these two scales [33], which are merged by maxout as in [33]. Multi-scale testing improves the mAP by over 2 points (Table 9).",
          "role": "body",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0017-p0012",
          "text": "Using validation data. Next we use the 80k+40k trainval set for training and the 20k test-dev set for evaluation. The testdev set has no publicly available ground truth and the result is reported by the evaluation server. Under this setting, the results are an mAP@.5 of 55.7% and an mAP@[.5, .95] of 34.9% (Table 9). This is our single-model result.",
          "role": "body",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0017-p0013",
          "text": "Ensemble. In Faster R-CNN, the system is designed to learn region proposals and also object classiﬁers, so an ensemble can be used to boost both tasks. We use an ensemble for proposing regions, and the union set of proposals are processed by an ensemble of per-region classiﬁers. Table 9 shows our result based on an ensemble of 3 networks. The mAP is 59.0% and 37.4% on the test-dev set. This result won the 1st place in the detection task in COCO 2015.",
          "role": "body",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0018",
      "title": "PASCAL VOC",
      "level": 2,
      "parent_id": "sec-0017",
      "page_start": 10,
      "page_end": 11,
      "paragraphs": [
        {
          "source_id": "sec-0018-p0001",
          "text": "We revisit the PASCAL VOC dataset based on the above model. With the single model on the COCO dataset (55.7% mAP@.5 in Table 9), we ﬁne-tune this model on the PAS- CAL VOC sets. The improvements of box reﬁnement, context, and multi-scale testing are also adopted. By doing so",
          "role": "body",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0018-p0002",
          "text": "val2 test",
          "role": "table_text",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0018-p0003",
          "text": "GoogLeNet [44] (ILSVRC’14) - 43.9",
          "role": "table_text",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0018-p0004",
          "text": "our single model (ILSVRC’15) 60.5 58.8 our ensemble (ILSVRC’15) 63.6 62.1",
          "role": "table_text",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0018-p0005",
          "text": "Table 12. Our results (mAP, %) on the ImageNet detection dataset. Our detection system is Faster R-CNN [32] with the improvements in Table 9, using ResNet-101.",
          "role": "caption",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0018-p0006",
          "text": "we achieve 85.6% mAP on PASCAL VOC 2007 (Table 10) and 83.8% on PASCAL VOC 2012 (Table 11)6. The result on PASCAL VOC 2012 is 10 points higher than the previous state-of-the-art result [6].",
          "role": "body",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0018-p0007",
          "text": "ImageNet Detection",
          "role": "body",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0018-p0008",
          "text": "The ImageNet Detection (DET) task involves 200 object categories. The accuracy is evaluated by mAP@.5. Our object detection algorithm for ImageNet DET is the same as that for MS COCO in Table 9. The networks are pretrained on the 1000-class ImageNet classiﬁcation set, and are ﬁne-tuned on the DET data. We split the validation set into two parts (val1/val2) following [8]. We ﬁne-tune the detection models using the DET training set and the val1 set. The val2 set is used for validation. We do not use other ILSVRC 2015 data. Our single model with ResNet-101 has",
          "role": "body",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0018-p0009",
          "text": "6http://host.robots.ox.ac.uk:8080/anonymous/3OJ4OJ.html, submitted on 2015-11-26.",
          "role": "body",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.86,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0018-p0010",
          "text": "top-5 LOC error on predicted CLS VGG’s [41] VGG-16 1-crop 33.1 [41] RPN ResNet-101 1-crop 13.3 RPN ResNet-101 dense 11.7 RPN ResNet-101 dense ResNet-101 14.4 RPN+RCNN ResNet-101 dense ResNet-101 10.6 RPN+RCNN ensemble dense ensemble 8.9",
          "role": "table_text",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0018-p0011",
          "text": "LOC method",
          "role": "table_text",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0018-p0012",
          "text": "LOC network testing LOC error",
          "role": "table_text",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0018-p0013",
          "text": "classiﬁcation",
          "role": "table_text",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0018-p0014",
          "text": "on GT CLS",
          "role": "table_text",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0018-p0015",
          "text": "network",
          "role": "table_text",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0018-p0016",
          "text": "Table 13. Localization error (%) on the ImageNet validation. In the column of “LOC error on GT class” ([41]), the ground truth class is used. In the “testing” column, “1-crop” denotes testing on a center crop of 224×224 pixels, “dense” denotes dense (fully convolutional) and multi-scale testing.",
          "role": "caption",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0018-p0017",
          "text": "58.8% mAP and our ensemble of 3 models has 62.1% mAP on the DET test set (Table 12). This result won the 1st place in the ImageNet detection task in ILSVRC 2015, surpassing the second place by 8.5 points (absolute).",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0019",
      "title": "C. ImageNet Localization",
      "level": 1,
      "parent_id": null,
      "page_start": 11,
      "page_end": 11,
      "paragraphs": [
        {
          "source_id": "sec-0019-p0001",
          "text": "The ImageNet Localization (LOC) task [36] requires to classify and localize the objects. Following [40, 41], we assume that the image-level classiﬁers are ﬁrst adopted for predicting the class labels of an image, and the localization algorithm only accounts for predicting bounding boxes based on the predicted classes. We adopt the “per-class regression” (PCR) strategy [40, 41], learning a bounding box regressor for each class. We pre-train the networks for ImageNet classiﬁcation and then ﬁne-tune them for localization. We train networks on the provided 1000-class ImageNet training set.",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0019-p0002",
          "text": "Our localization algorithm is based on the RPN framework of [32] with a few modiﬁcations. Unlike the way in [32] that is category-agnostic, our RPN for localization is designed in a per-class form. This RPN ends with two sibling 1×1 convolutional layers for binary classiﬁcation (cls) and box regression (reg), as in [32]. The cls and reg layers are both in a per-class from, in contrast to [32]. Speciﬁcally, the cls layer has a 1000-d output, and each dimension is binary logistic regression for predicting being or not being an object class; the reg layer has a 1000×4-d output consisting of box regressors for 1000 classes. As in [32], our bounding box regression is with reference to multiple translation-invariant “anchor” boxes at each position.",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0019-p0003",
          "text": "As in our ImageNet classiﬁcation training (Sec. 3.4), we randomly sample 224×224 crops for data augmentation. We use a mini-batch size of 256 images for ﬁne-tuning. To avoid negative samples being dominate, 8 anchors are randomly sampled for each image, where the sampled positive and negative anchors have a ratio of 1:1 [32]. For testing, the network is applied on the image fully-convolutionally.",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0019-p0004",
          "text": "Table 13 compares the localization results. Following [41], we ﬁrst perform “oracle” testing using the ground truth class as the classiﬁcation prediction. VGG’s paper [41] re-",
          "role": "caption",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0019-p0005",
          "text": "method top-5 localization err",
          "role": "table_text",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0019-p0006",
          "text": "val test OverFeat [40] (ILSVRC’13) 30.0 29.9 GoogLeNet [44] (ILSVRC’14) - 26.7 VGG [41] (ILSVRC’14) 26.9 25.3 ours (ILSVRC’15) 8.9 9.0",
          "role": "table_text",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0019-p0007",
          "text": "Table 14. Comparisons of localization error (%) on the ImageNet dataset with state-of-the-art methods.",
          "role": "caption",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0019-p0008",
          "text": "ports a center-crop error of 33.1% (Table 13) using ground truth classes. Under the same setting, our RPN method using ResNet-101 net signiﬁcantly reduces the center-crop error to 13.3%. This comparison demonstrates the excellent performance of our framework. With dense (fully convolutional) and multi-scale testing, our ResNet-101 has an error of 11.7% using ground truth classes. Using ResNet-101 for predicting classes (4.6% top-5 classiﬁcation error, Table 4), the top-5 localization error is 14.4%.",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0019-p0009",
          "text": "The above results are only based on the proposal network (RPN) in Faster R-CNN [32]. One may use the detection network (Fast R-CNN [7]) in Faster R-CNN to improve the results. But we notice that on this dataset, one image usually contains a single dominate object, and the proposal regions highly overlap with each other and thus have very similar RoI-pooled features. As a result, the image-centric training of Fast R-CNN [7] generates samples of small variations, which may not be desired for stochastic training. Motivated by this, in our current experiment we use the original R- CNN [8] that is RoI-centric, in place of Fast R-CNN.",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0019-p0010",
          "text": "Our R-CNN implementation is as follows. We apply the per-class RPN trained as above on the training images to predict bounding boxes for the ground truth class. These predicted boxes play a role of class-dependent proposals. For each training image, the highest scored 200 proposals are extracted as training samples to train an R-CNN classiﬁer. The image region is cropped from a proposal, warped to 224×224 pixels, and fed into the classiﬁcation network as in R-CNN [8]. The outputs of this network consist of two sibling fc layers for cls and reg, also in a per-class form. This R-CNN network is ﬁne-tuned on the training set using a mini-batch size of 256 in the RoI-centric fashion. For testing, the RPN generates the highest scored 200 proposals for each predicted class, and the R-CNN network is used to update these proposals’ scores and box positions.",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0019-p0011",
          "text": "This method reduces the top-5 localization error to 10.6% (Table 13). This is our single-model result on the validation set. Using an ensemble of networks for both classiﬁcation and localization, we achieve a top-5 localization error of 9.0% on the test set. This number signiﬁcantly outperforms the ILSVRC 14 results (Table 14), showing a 64% relative reduction of error. This result won the 1st place in the ImageNet localization task in ILSVRC 2015.",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        }
      ]
    }
  ],
  "figures": [
    {
      "source_id": "fig-0001",
      "source_type": "figure",
      "source_payload": {
        "label": "Figure 1",
        "caption": "Figure 1. Training error (left) and test error (right) on CIFAR-10 with 20-layer and 56-layer “plain” networks. The deeper network has higher training error, and thus test error. Similar phenomena on ImageNet is presented in Fig. 4.",
        "context": "When deeper networks are able to start converging, a degradation problem has been exposed: with the network depth increasing, accuracy gets saturated (which might be unsurprising) and then degrades rapidly. Unexpectedly, such degradation is not caused by overﬁtting, and adding more layers to a suitably deep model leads to higher training error, as reported in [11, 42] and thoroughly veriﬁed by our experiments. Fig. 1 shows a typical example.",
        "section_id": null,
        "page": 0,
        "asset": {
          "path": "figures/figure-1-p0001-001.png",
          "media_type": "image/png",
          "sha256": "f9cf9a1dee1a3e386285b1b45d226a2acd25e004f7dee2380dda8bdb1fb231d9",
          "width_px": 708,
          "height_px": 267
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/resnet/output/figures/figure-1-p0001-001.png",
      "source_quality": {
        "extraction": 0.9,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "fig-0002",
      "source_type": "figure",
      "source_payload": {
        "label": "Figure 2",
        "caption": "Figure 2. Residual learning: a building block.",
        "context": "The formulation of F(x)+x can be realized by feedforward neural networks with “shortcut connections” (Fig. 2). Shortcut connections [2, 34, 49] are those skipping one or more layers. In our case, the shortcut connections simply perform identity mapping, and their outputs are added to the outputs of the stacked layers (Fig. 2). Identity shortcut connections add neither extra parameter nor computational complexity. The entire network can still be trained end-to-end by SGD with backpropagation, and can be easily implemented using common libraries (e.g., Caffe [19]) without modifying the solvers. ReLU [29] and the biases are omitted for simplifying notations. The operation F + x is performed by a shortcut connection and element-wise addition. We adopt the second nonlinearity after the addition (i.e., σ(y), see Fig. 2).",
        "section_id": null,
        "page": 1,
        "asset": {
          "path": "figures/figure-2-p0002-002.png",
          "media_type": "image/png",
          "sha256": "38f9457de2fe02688a7c8b8850f33339852ea6a1a4403b41fa08364eccc7d8f4",
          "width_px": 394,
          "height_px": 248
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/resnet/output/figures/figure-2-p0002-002.png",
      "source_quality": {
        "extraction": 0.9,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "fig-0003",
      "source_type": "figure",
      "source_payload": {
        "label": "Figure 3",
        "caption": "Figure 3. Example network architectures for ImageNet. Left: the VGG-19 model [41] (19.6 billion FLOPs) as a reference. Middle: a plain network with 34 parameter layers (3.6 billion FLOPs). Right: a residual network with 34 parameter layers (3.6 billion FLOPs). The dotted shortcuts increase dimensions. Table 1 shows more details and other variants.",
        "context": "Residual Network. Based on the above plain network, we insert shortcut connections (Fig. 3, right) which turn the network into its counterpart residual version. The identity shortcuts (Eqn.(1)) can be directly used when the input and output are of the same dimensions (solid line shortcuts in Fig. 3). When the dimensions increase (dotted line shortcuts in Fig. 3), we consider two options: (A) The shortcut still performs identity mapping, with extra zero entries padded for increasing dimensions. This option introduces no extra parameter; (B) The projection shortcut in Eqn.(2) is used to match dimensions (done by 1×1 convolutions). For both options, when the shortcuts go across feature maps of two sizes, they are performed with a stride of 2. Plain Networks. We ﬁrst evaluate 18-layer and 34-layer plain nets. The 34-layer plain net is in Fig. 3 (middle). The 18-layer plain net is of a similar form. See Table 1 for detailed architectures.",
        "section_id": null,
        "page": 3,
        "asset": {
          "path": "figures/figure-3-p0004-003.png",
          "media_type": "image/png",
          "sha256": "9e4f93cdad77eae5231f658c46ca4d576684e9ebbb6cc55bab3307809244abe7",
          "width_px": 684,
          "height_px": 1075
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/resnet/output/figures/figure-3-p0004-003.png",
      "source_quality": {
        "extraction": 0.9,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "fig-0004",
      "source_type": "figure",
      "source_payload": {
        "label": "Figure 4",
        "caption": "Figure 4. Training on ImageNet. Thin curves denote training error, and bold curves denote validation error of the center crops. Left: plain networks of 18 and 34 layers. Right: ResNets of 18 and 34 layers. In this plot, the residual networks have no extra parameter compared to their plain counterparts.",
        "context": "Table 2. Top-1 error (%, 10-crop testing) on ImageNet validation. Here the ResNets have no extra parameter compared to their plain counterparts. Fig. 4 shows the training procedures. Residual Networks. Next we evaluate 18-layer and 34layer residual nets (ResNets). The baseline architectures are the same as the above plain nets, expect that a shortcut connection is added to each pair of 3×3 ﬁlters as in Fig. 3 (right). In the ﬁrst comparison (Table 2 and Fig. 4 right), we use identity mapping for all shortcuts and zero-padding for increasing dimensions (option A). So they have no extra parameter compared to the plain counterparts.",
        "section_id": null,
        "page": 4,
        "asset": {
          "path": "figures/figure-4-p0005-004.png",
          "media_type": "image/png",
          "sha256": "eb8ee4dd45c9d0eae9a280c094e2623976b7a5fc0f78e83cf4b94597bb447421",
          "width_px": 1233,
          "height_px": 435
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/resnet/output/figures/figure-4-p0005-004.png",
      "source_quality": {
        "extraction": 0.9,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "fig-0005",
      "source_type": "figure",
      "source_payload": {
        "label": "Figure 5",
        "caption": "Figure 5. A deeper residual function F for ImageNet. Left: a building block (on 56×56 feature maps) as in Fig. 3 for ResNet- 34. Right: a “bottleneck” building block for ResNet-50/101/152.",
        "context": "Deeper Bottleneck Architectures. Next we describe our deeper nets for ImageNet. Because of concerns on the training time that we can afford, we modify the building block as a bottleneck design4. For each residual function F, we use a stack of 3 layers instead of 2 (Fig. 5). The three layers are 1×1, 3×3, and 1×1 convolutions, where the 1×1 layers are responsible for reducing and then increasing (restoring) dimensions, leaving the 3×3 layer a bottleneck with smaller input/output dimensions. Fig. 5 shows an example, where both designs have similar time complexity. The parameter-free identity shortcuts are particularly important for the bottleneck architectures. If the identity shortcut in Fig. 5 (right) is replaced with projection, one can show that the time complexity and model size are doubled, as the shortcut is connected to the two high-dimensional ends. So identity shortcuts lead to more efﬁcient models for the bottleneck designs.",
        "section_id": null,
        "page": 5,
        "asset": {
          "path": "figures/figure-5-p0006-005.png",
          "media_type": "image/png",
          "sha256": "6d35e7acdb9dddb2559d30d36b3a526e5569db391601cca6aba50a055c6cfb0c",
          "width_px": 612,
          "height_px": 249
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/resnet/output/figures/figure-5-p0006-005.png",
      "source_quality": {
        "extraction": 0.9,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "fig-0006",
      "source_type": "figure",
      "source_payload": {
        "label": "Figure 6",
        "caption": "Figure 6. Training on CIFAR-10. Dashed lines denote training error, and bold lines denote testing error. Left: plain networks. The error of plain-110 is higher than 60% and not displayed. Middle: ResNets. Right: ResNets with 110 and 1202 layers.",
        "context": "Exploring Over 1000 layers. We explore an aggressively deep model of over 1000 layers. We set n = 200 that leads to a 1202-layer network, which is trained as described above. Our method shows no optimization difﬁculty, and this 103-layer network is able to achieve training error <0.1% (Fig. 6, right). Its test error is still fairly good (7.93%, Table 6). We compare n = {3, 5, 7, 9}, leading to 20, 32, 44, and 56-layer networks. Fig. 6 (left) shows the behaviors of the plain nets. The deep plain nets suffer from increased depth, and exhibit higher training error when going deeper. This phenomenon is similar to that on ImageNet (Fig. 4, left) and on MNIST (see [42]), suggesting that such an optimization difﬁculty is a fundamental problem.",
        "section_id": null,
        "page": 7,
        "asset": {
          "path": "figures/figure-6-p0008-006.png",
          "media_type": "image/png",
          "sha256": "538f0b6b7fa72e4087f2055271e0cb352c4d66ab4affd24ffa2f682bcfddc528",
          "width_px": 1151,
          "height_px": 332
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/resnet/output/figures/figure-6-p0008-006.png",
      "source_quality": {
        "extraction": 0.9,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "fig-0007",
      "source_type": "figure",
      "source_payload": {
        "label": "Figure 7",
        "caption": "Figure 7. Standard deviations (std) of layer responses on CIFAR- 10. The responses are the outputs of each 3×3 layer, after BN and before nonlinearity. Top: the layers are shown in their original order. Bottom: the responses are ranked in descending order.",
        "context": "Analysis of Layer Responses. Fig. 7 shows the standard deviations (std) of the layer responses. The responses are the outputs of each 3×3 layer, after BN and before other nonlinearity (ReLU/addition). For ResNets, this analysis reveals the response strength of the residual functions. Fig. 7 shows that ResNets have generally smaller responses than their plain counterparts. These results support our basic motivation (Sec.3.1) that the residual functions might be generally closer to zero than the non-residual functions. We also notice that the deeper ResNet has smaller magnitudes of responses, as evidenced by the comparisons among ResNet-20, 56, and 110 in Fig. 7. When there are more layers, an individual layer of ResNets tends to modify the signal less.",
        "section_id": null,
        "page": 7,
        "asset": {
          "path": "figures/figure-7-p0008-007.png",
          "media_type": "image/png",
          "sha256": "faf50f770a494393585a27401886a90cf421e737c84d08ca72d08ae589a72120",
          "width_px": 641,
          "height_px": 375
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/resnet/output/figures/figure-7-p0008-007.png",
      "source_quality": {
        "extraction": 0.9,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    }
  ],
  "tables": [
    {
      "source_id": "tbl-0001",
      "source_type": "table",
      "source_payload": {
        "label": "Table 1",
        "caption": "Table 1. Architectures for ImageNet. Building blocks are shown in brackets (see also Fig. 5), with the numbers of blocks stacked. Downsampling is performed by conv3 1, conv4 1, and conv5 1 with a stride of 2.",
        "content": [
          [
            "",
            "3 3× ×3 3, 6 64 ×3 , 4",
            " 1×1, 64   3×3, 64 × 1×1, 256",
            " 1×1, 64  3 3×3, 64 ×3  1×1, 256"
          ],
          [
            "28×28 3 3× ×3 3, 1 12 28 ×2 , 8",
            "3 3× ×33 ,, 1 1228 ×4 8",
            " 1×1, 128   3×3, 128 × 1×1, 512",
            " 1×1, 128  4 3×3, 128 ×4  1×1, 512"
          ],
          [
            "14×14 3 3× ×3 3, 2 25 56 ×2 , 6",
            "3 3× ×33 ,, 2 2556 ×6 6",
            " 1×1, 256   3×3, 256 × 1×1, 1024",
            " 1×1, 256  6 3×3, 256 ×23  1×1, 1024"
          ],
          [
            "7×7 3 3× ×3 3, 5 51 12 ×2 , 2",
            "3 3× ×33 ,, 5 5112 ×3 2",
            " 1×1, 512   3×3, 512 × 1×1, 2048",
            " 1×1, 512  3 3×3, 512 ×3  1×1, 2048"
          ]
        ],
        "section_id": null,
        "page": 4,
        "asset": {
          "path": "tables/table-1-p0005-001.png",
          "media_type": "image/png",
          "sha256": "e6daaf099b80e8ddaa0129097993893962eebf40fdfa3e7b1ef5dda68dc3a7d9",
          "width_px": 715,
          "height_px": 310
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/resnet/output/tables/table-1-p0005-001.png",
      "source_quality": {
        "extraction": 0.94,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0002",
      "source_type": "table",
      "source_payload": {
        "label": "Table 2",
        "caption": "Table 2. Top-1 error (%, 10-crop testing) on ImageNet validation. Here the ResNets have no extra parameter compared to their plain counterparts. Fig. 4 shows the training procedures.",
        "content": [
          [
            "60 50 (%) 40 error 34-layer 30 18-layer plain-18 plain-34 20 0 10 20 30 40 50 iter. (1e4)",
            "60 50 (%) 40 error 18 30 ResNet-18 ResNet-34 34 20 0 10 20 30 40 iter. (1e4)",
            ""
          ],
          [
            "",
            "",
            "18"
          ],
          [
            "",
            "",
            "ResNet-18 ResNet-34 34"
          ]
        ],
        "section_id": null,
        "page": 4,
        "asset": {
          "path": "tables/table-2-p0005-002.png",
          "media_type": "image/png",
          "sha256": "e00049c75263ad6b9e11a30bbd0afa46d5c687783c3e9debf661ca1ecaee3886",
          "width_px": 1133,
          "height_px": 404
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/resnet/output/tables/table-2-p0005-002.png",
      "source_quality": {
        "extraction": 0.68,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0003",
      "source_type": "table",
      "source_payload": {
        "label": "Table 3",
        "caption": "Table 3. Error rates (%, 10-crop testing) on ImageNet validation. VGG-16 is based on our test. ResNet-50/101/152 are of option B that only uses projections for increasing dimensions.",
        "content": [
          [
            "model",
            "top-1 err. top-5 err."
          ],
          [
            "VGG-16 [41] GoogLeNet [44] PReLU-net [13]",
            "28.07 9.33 - 9.15 24.27 7.38"
          ],
          [
            "plain-34 ResNet-34 A ResNet-34 B ResNet-34 C",
            "28.54 10.02 25.03 7.76 24.52 7.46 24.19 7.40"
          ],
          [
            "ResNet-50 ResNet-101 ResNet-152",
            "22.85 6.71 21.75 6.05 21.43 5.71"
          ]
        ],
        "section_id": null,
        "page": 5,
        "asset": {
          "path": "tables/table-3-p0006-003.png",
          "media_type": "image/png",
          "sha256": "8c74cf7454656bf39efeda5cf54637e2a3fbb1a44f2bd75e7c33c81b81b340ae",
          "width_px": 467,
          "height_px": 403
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/resnet/output/tables/table-3-p0006-003.png",
      "source_quality": {
        "extraction": 0.94,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0004",
      "source_type": "table",
      "source_payload": {
        "label": "Table 4",
        "caption": "Table 4. Error rates (%) of single-model results on the ImageNet validation set (except † reported on the test set).",
        "content": [
          [
            "method",
            "top-1 err. top-5 err."
          ],
          [
            "VGG [41] (ILSVRC’14) GoogLeNet [44] (ILSVRC’14)",
            "- 8.43† - 7.89"
          ],
          [
            "VGG [41] (v5) PReLU-net [13] BN-inception [16]",
            "24.4 7.1 21.59 5.71 21.99 5.81"
          ],
          [
            "ResNet-34 B ResNet-34 C ResNet-50 ResNet-101 ResNet-152",
            "21.84 5.71 21.53 5.60 20.74 5.25 19.87 4.60 19.38 4.49"
          ]
        ],
        "section_id": null,
        "page": 5,
        "asset": {
          "path": "tables/table-4-p0006-004.png",
          "media_type": "image/png",
          "sha256": "1829ce5d30825611fb1a23d46b1e81df723c6e3033ec8abf4e9eaad1202c31cd",
          "width_px": 625,
          "height_px": 396
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/resnet/output/tables/table-4-p0006-004.png",
      "source_quality": {
        "extraction": 0.94,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0005",
      "source_type": "table",
      "source_payload": {
        "label": "Table 5",
        "caption": "Table 5. Error rates (%) of ensembles. The top-5 error is on the test set of ImageNet and reported by the test server.",
        "content": [
          [
            "method",
            "top-5 err. (test)"
          ],
          [
            "VGG [41] (ILSVRC’14) GoogLeNet [44] (ILSVRC’14)",
            "7.32 6.66"
          ],
          [
            "VGG [41] (v5) PReLU-net [13] BN-inception [16]",
            "6.8 4.94 4.82"
          ],
          [
            "ResNet (ILSVRC’15)",
            "3.57"
          ]
        ],
        "section_id": null,
        "page": 5,
        "asset": {
          "path": "tables/table-5-p0006-005.png",
          "media_type": "image/png",
          "sha256": "69dac645b65d67797e869fbc8326879ba89780c0cc111caf2df8f2b4bcea66d9",
          "width_px": 625,
          "height_px": 262
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/resnet/output/tables/table-5-p0006-005.png",
      "source_quality": {
        "extraction": 0.94,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0006",
      "source_type": "table",
      "source_payload": {
        "label": "Table 6",
        "caption": "Table 6. Classiﬁcation error on the CIFAR-10 test set. All methods are with data augmentation. For ResNet-110, we run it 5 times and show “best (mean±std)” as in [43].",
        "content": [
          [
            "method",
            "",
            "",
            "error (%)"
          ],
          [
            "Maxout [10] NIN [25] DSN [24]",
            "",
            "",
            "9.38 8.81 8.22"
          ],
          [
            "",
            "# layers",
            "# params",
            ""
          ],
          [
            "FitNet [35] Highway [42, 43] Highway [42, 43]",
            "19 19 32",
            "2.5M 2.3M 1.25M",
            "8.39 7.54 (7.72±0.16) 8.80"
          ],
          [
            "ResNet ResNet ResNet ResNet ResNet ResNet",
            "20 32 44 56 110 1202",
            "0.27M 0.46M 0.66M 0.85M 1.7M 19.4M",
            "8.75 7.51 7.17 6.97 6.43 (6.61±0.16) 7.93"
          ]
        ],
        "section_id": null,
        "page": 6,
        "asset": {
          "path": "tables/table-6-p0007-006.png",
          "media_type": "image/png",
          "sha256": "578a8d9fd73b6e0dc5cad3cabcfc0aede86cd6564ab72a9cd3e522c304546cb1",
          "width_px": 666,
          "height_px": 494
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/resnet/output/tables/table-6-p0007-006.png",
      "source_quality": {
        "extraction": 0.94,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0007",
      "source_type": "table",
      "source_payload": {
        "label": "Table 7",
        "caption": "Table 7. Object detection mAP (%) on the PASCAL VOC 2007/2012 test sets using baseline Faster R-CNN. See also Table 10 and 11 for better results.",
        "content": [
          [
            "20 ResNet-20 ResNet-32 ResNet-44 ResNet-56 56-layer ResNet-110 (%) 20-layer 10 20-layer error 5 110-layer 3 4 5 6 00 1 2 3 4 5 6 iter. (1e4) iter. (1e4)",
            "2 (%) 1 error",
            "0 residual-110 residual-1202 0 5 1 0 4 5 6 iter. (1e4)",
            "residual-110 residual-1202",
            "residual-110 residual-1202"
          ]
        ],
        "section_id": null,
        "page": 7,
        "asset": {
          "path": "tables/table-7-p0008-007.png",
          "media_type": "image/png",
          "sha256": "b28a150ebb4a95a553bd79650d751f8d4d3e36ef665d6865bcad606928d42f87",
          "width_px": 958,
          "height_px": 297
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/resnet/output/tables/table-7-p0008-007.png",
      "source_quality": {
        "extraction": 0.68,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0008",
      "source_type": "table",
      "source_payload": {
        "label": "Table 8",
        "caption": "Table 8. Object detection mAP (%) on the COCO validation set using baseline Faster R-CNN. See also Table 9 for better results.",
        "content": [
          [
            "07+12",
            "07++12"
          ],
          [
            "VOC 07 test",
            "VOC 12 test"
          ],
          [
            "73.2 76.4",
            "70.4 73.8"
          ]
        ],
        "section_id": null,
        "page": 7,
        "asset": {
          "path": "tables/table-8-p0008-008.png",
          "media_type": "image/png",
          "sha256": "d324717439f73c6f79b9c9c55fd680f320f68c6c94683c2382367511654c497a",
          "width_px": 357,
          "height_px": 150
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/resnet/output/tables/table-8-p0008-008.png",
      "source_quality": {
        "extraction": 0.94,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0009",
      "source_type": "table",
      "source_payload": {
        "label": "Table 9",
        "caption": "Table 9. Object detection improvements on MS COCO using Faster R-CNN and ResNet-101.",
        "content": [
          [
            "training data",
            "COCO train",
            "",
            "COCO trainval",
            ""
          ],
          [
            "test data",
            "COCO val",
            "",
            "COCO test-dev",
            ""
          ],
          [
            "mAP",
            "@.5",
            "@[.5, .95]",
            "@.5",
            "@[.5, .95]"
          ],
          [
            "baseline Faster R-CNN (VGG-16) baseline Faster R-CNN (ResNet-101) +box refinement +context +multi-scale testing",
            "41.5 48.4 49.9 51.1 53.8",
            "21.2 27.2 29.9 30.0 32.5",
            "53.3 55.7",
            "32.2 34.9"
          ],
          [
            "ensemble",
            "",
            "",
            "59.0",
            "37.4"
          ]
        ],
        "section_id": null,
        "page": 10,
        "asset": {
          "path": "tables/table-9-p0011-009.png",
          "media_type": "image/png",
          "sha256": "5db0ea3a60d9188bcdee9b91061a4a488c81abada32324fc092062da90a0ad32",
          "width_px": 904,
          "height_px": 316
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/resnet/output/tables/table-9-p0011-009.png",
      "source_quality": {
        "extraction": 0.94,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0010",
      "source_type": "table",
      "source_payload": {
        "label": "Table 10",
        "caption": "Table 10. Detection results on the PASCAL VOC 2007 test set. The baseline is the Faster R-CNN system. The system “baseline+++” include box reﬁnement, context, and multi-scale testing in Table 9.",
        "content": [
          [
            "system",
            "net",
            "data",
            "mAP",
            "areo bike bird boat bottle bus car cat chair cow table dog horse mbike person plant sheep sofa train tv"
          ],
          [
            "baseline baseline baseline+++",
            "VGG-16 ResNet-101 ResNet-101",
            "07+12 07+12 COCO+07+12",
            "73.2 76.4 85.6",
            "76.5 79.0 70.9 65.5 52.1 83.1 84.7 86.4 52.0 81.9 65.7 84.8 84.6 77.5 76.7 38.8 73.6 73.9 83.0 72.6 79.8 80.7 76.2 68.3 55.9 85.1 85.3 89.8 56.7 87.8 69.4 88.3 88.9 80.9 78.4 41.7 78.6 79.8 85.3 72.0 90.0 89.6 87.8 80.8 76.1 89.9 89.9 89.6 75.5 90.0 80.7 89.6 90.3 89.1 88.7 65.4 88.1 85.6 89.0 86.8"
          ]
        ],
        "section_id": null,
        "page": 10,
        "asset": {
          "path": "tables/table-10-p0011-010.png",
          "media_type": "image/png",
          "sha256": "5516cf9cc643e93979a93fa91392d41cd0f91aacbd56264eca1886233a1be6ff",
          "width_px": 1388,
          "height_px": 140
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/resnet/output/tables/table-10-p0011-010.png",
      "source_quality": {
        "extraction": 0.94,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0011",
      "source_type": "table",
      "source_payload": {
        "label": "Table 11",
        "caption": "Table 11. Detection results on the PASCAL VOC 2012 test set (http://host.robots.ox.ac.uk:8080/leaderboard/ displaylb.php?challengeid=11&compid=4). The baseline is the Faster R-CNN system. The system “baseline+++” include box reﬁnement, context, and multi-scale testing in Table 9.",
        "content": [
          [
            "system",
            "net",
            "data",
            "mAP",
            "areo bike bird boat bottle bus car cat chair cow table dog horse mbike person plant sheep sofa train tv"
          ],
          [
            "baseline baseline baseline+++",
            "VGG-16 ResNet-101 ResNet-101",
            "07++12 07++12 COCO+07++12",
            "70.4 73.8 83.8",
            "84.9 79.8 74.3 53.9 49.8 77.5 75.9 88.5 45.6 77.1 55.3 86.9 81.7 80.9 79.6 40.1 72.6 60.9 81.2 61.5 86.5 81.6 77.2 58.0 51.0 78.6 76.6 93.2 48.6 80.4 59.0 92.1 85.3 84.8 80.7 48.1 77.3 66.5 84.7 65.6 92.1 88.4 84.8 75.9 71.4 86.3 87.8 94.2 66.8 89.4 69.2 93.9 91.9 90.9 89.6 67.9 88.2 76.8 90.3 80.0"
          ]
        ],
        "section_id": null,
        "page": 10,
        "asset": {
          "path": "tables/table-11-p0011-011.png",
          "media_type": "image/png",
          "sha256": "a90d99fbd3656380f2c77c8468c42a38ccb7f36f5bb48818aa221efe547604a6",
          "width_px": 1388,
          "height_px": 140
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/resnet/output/tables/table-11-p0011-011.png",
      "source_quality": {
        "extraction": 0.94,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0012",
      "source_type": "table",
      "source_payload": {
        "label": "Table 12",
        "caption": "Table 12. Our results (mAP, %) on the ImageNet detection dataset. Our detection system is Faster R-CNN [32] with the improvements in Table 9, using ResNet-101.",
        "content": [
          [
            "",
            "val2",
            "test"
          ],
          [
            "GoogLeNet [44] (ILSVRC’14)",
            "-",
            "43.9"
          ],
          [
            "our single model (ILSVRC’15) our ensemble (ILSVRC’15)",
            "60.5 63.6",
            "58.8 62.1"
          ]
        ],
        "section_id": null,
        "page": 10,
        "asset": {
          "path": "tables/table-12-p0011-012.png",
          "media_type": "image/png",
          "sha256": "a5c6adc412a38d7e3b51c473c87b86318382c0afb2237b92f5c7d09ff990402e",
          "width_px": 592,
          "height_px": 172
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/resnet/output/tables/table-12-p0011-012.png",
      "source_quality": {
        "extraction": 0.94,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0013",
      "source_type": "table",
      "source_payload": {
        "label": "Table 13",
        "caption": "Table 13. Localization error (%) on the ImageNet validation. In the column of “LOC error on GT class” ([41]), the ground truth class is used. In the “testing” column, “1-crop” denotes testing on a center crop of 224×224 pixels, “dense” denotes dense (fully convolutional) and multi-scale testing.",
        "content": [
          [
            "LOC method",
            "LOC network",
            "testing",
            "LOC error on GT CLS",
            "classification network",
            "top-5 LOC error on predicted CLS"
          ],
          [
            "VGG’s [41] RPN RPN",
            "VGG-16 ResNet-101 ResNet-101",
            "1-crop 1-crop dense",
            "33.1 [41] 13.3 11.7",
            "",
            ""
          ],
          [
            "RPN RPN+RCNN RPN+RCNN",
            "ResNet-101 ResNet-101 ensemble",
            "dense dense dense",
            "",
            "ResNet-101 ResNet-101 ensemble",
            "14.4 10.6 8.9"
          ]
        ],
        "section_id": null,
        "page": 11,
        "asset": {
          "path": "tables/table-13-p0012-013.png",
          "media_type": "image/png",
          "sha256": "be698e2fe5251626e5e81e4ab94e1a3f12ff64b55dc9fa38c69fd12a72d181a6",
          "width_px": 669,
          "height_px": 231
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/resnet/output/tables/table-13-p0012-013.png",
      "source_quality": {
        "extraction": 0.94,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0014",
      "source_type": "table",
      "source_payload": {
        "label": "Table 14",
        "caption": "Table 14. Comparisons of localization error (%) on the ImageNet dataset with state-of-the-art methods.",
        "content": [
          [
            "method",
            "top-5 localization err",
            ""
          ],
          [
            "",
            "val",
            "test"
          ],
          [
            "OverFeat [40] (ILSVRC’13) GoogLeNet [44] (ILSVRC’14) VGG [41] (ILSVRC’14)",
            "30.0 - 26.9",
            "29.9 26.7 25.3"
          ],
          [
            "ours (ILSVRC’15)",
            "8.9",
            "9.0"
          ]
        ],
        "section_id": null,
        "page": 11,
        "asset": {
          "path": "tables/table-14-p0012-014.png",
          "media_type": "image/png",
          "sha256": "96a808133c34cb31430dfb0f98f70c77c1478818b3d36a772a2fa391f9ab8ef5",
          "width_px": 654,
          "height_px": 217
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/resnet/output/tables/table-14-p0012-014.png",
      "source_quality": {
        "extraction": 0.94,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    }
  ],
  "equations": []
}

## Completed semantic stages

{
  "story": {
    "metadata_enrichment": {
      "language": "en",
      "keywords": [
        "computer vision",
        "residual networks",
        "image recognition",
        "deep learning"
      ]
    },
    "paper_story": {
      "motivation": {
        "status": "present",
        "items": [
          {
            "story_id": "story-motivation-001",
            "description": "Greater depth enriches learned visual representations and had driven progress in image recognition.",
            "key_message": "Depth is valuable only if deeper models remain trainable.",
            "importance": {
              "score": 0.88,
              "level": "essential",
              "rationale": "Importance to the paper's semantic narrative."
            },
            "source_ids": [
              "sec-0001-p0001"
            ],
            "claim_ids": [],
            "confidence": {
              "score": 0.9,
              "basis": "explicit",
              "uncertainties": []
            }
          }
        ]
      },
      "problem": {
        "status": "present",
        "items": [
          {
            "story_id": "story-problem-001",
            "description": "Plain networks exhibit degradation: adding layers can increase training error even when gradients converge.",
            "key_message": "The barrier is optimization degradation, not simply overfitting.",
            "importance": {
              "score": 0.96,
              "level": "essential",
              "rationale": "Importance to the paper's semantic narrative."
            },
            "source_ids": [
              "sec-0002-p0020"
            ],
            "claim_ids": [
              "clm-0001"
            ],
            "confidence": {
              "score": 0.9,
              "basis": "explicit",
              "uncertainties": []
            }
          }
        ]
      },
      "research_gap": {
        "status": "present",
        "items": [
          {
            "story_id": "story-research_gap-001",
            "description": "Existing deep architectures did not provide a simple construction that made identity-like solutions easy for much deeper networks to learn.",
            "key_message": "A deeper model needs a parameterization that does not make a good shallow solution harder to reach.",
            "importance": {
              "score": 0.85,
              "level": "essential",
              "rationale": "Importance to the paper's semantic narrative."
            },
            "source_ids": [
              "sec-0002-p0020",
              "sec-0002-p0030"
            ],
            "claim_ids": [
              "clm-0001"
            ],
            "confidence": {
              "score": 0.9,
              "basis": "explicit",
              "uncertainties": []
            }
          }
        ]
      },
      "key_insight": {
        "status": "present",
        "items": [
          {
            "story_id": "story-key_insight-001",
            "description": "Parameterize stacked layers as a residual F(x) around an identity shortcut so a near-identity mapping corresponds to a near-zero residual.",
            "key_message": "Optimize F(x), then add x back.",
            "importance": {
              "score": 0.99,
              "level": "essential",
              "rationale": "Importance to the paper's semantic narrative."
            },
            "source_ids": [
              "sec-0002-p0030",
              "fig-0002"
            ],
            "claim_ids": [
              "clm-0001"
            ],
            "confidence": {
              "score": 0.9,
              "basis": "explicit",
              "uncertainties": []
            }
          }
        ]
      },
      "solution": {
        "status": "present",
        "items": [
          {
            "story_id": "story-solution-001",
            "description": "Residual blocks add identity shortcut connections around stacked nonlinear layers and train the resulting deep network end to end.",
            "key_message": "Identity shortcuts implement residual learning without adding parameters or substantial computation.",
            "importance": {
              "score": 0.98,
              "level": "essential",
              "rationale": "Importance to the paper's semantic narrative."
            },
            "source_ids": [
              "sec-0002-p0030",
              "fig-0002",
              "fig-0003"
            ],
            "claim_ids": [
              "clm-0001"
            ],
            "confidence": {
              "score": 0.9,
              "basis": "explicit",
              "uncertainties": []
            }
          }
        ]
      },
      "evidence": {
        "status": "present",
        "items": [
          {
            "story_id": "story-evidence-001",
            "description": "Controlled plain-versus-residual training curves, ImageNet and CIFAR results, and transfer experiments test optimization, classification accuracy, and downstream detection.",
            "key_message": "Evidence links the parameterization to easier optimization, depth gains, and transfer.",
            "importance": {
              "score": 0.95,
              "level": "essential",
              "rationale": "Importance to the paper's semantic narrative."
            },
            "source_ids": [
              "sec-0002-p0032",
              "fig-0004",
              "tbl-0003"
            ],
            "claim_ids": [
              "clm-0001",
              "clm-0002",
              "clm-0003"
            ],
            "confidence": {
              "score": 0.9,
              "basis": "explicit",
              "uncertainties": []
            }
          }
        ]
      },
      "impact": {
        "status": "present",
        "items": [
          {
            "story_id": "story-impact-001",
            "description": "Residual networks enabled substantially deeper backbones and improved classification, detection, localization, and segmentation.",
            "key_message": "Residual learning became a broadly useful visual representation backbone.",
            "importance": {
              "score": 0.9,
              "level": "essential",
              "rationale": "Importance to the paper's semantic narrative."
            },
            "source_ids": [
              "sec-0001-p0002"
            ],
            "claim_ids": [
              "clm-0003"
            ],
            "confidence": {
              "score": 0.9,
              "basis": "explicit",
              "uncertainties": []
            }
          }
        ]
      }
    },
    "content_analyses": [
      {
        "source_id": "sec-0001-p0001",
        "analysis": {
          "semantic_role": {
            "primary": "contribution",
            "secondary": []
          },
          "content_type": "claim",
          "semantic_description": "The abstract presents residual learning as a way to optimize substantially deeper image-recognition networks and summarizes ImageNet and CIFAR evidence.",
          "key_message": "Residual learning makes very deep networks easier to optimize and more accurate.",
          "importance": {
            "score": 0.97,
            "level": "essential",
            "rationale": "Agent-authored evaluation annotation grounded in the source."
          },
          "claim_ids": [
            "clm-0001",
            "clm-0002"
          ],
          "evidence_ids": [
            "evd-0001",
            "evd-0002"
          ],
          "confidence": {
            "score": 0.9,
            "basis": "explicit",
            "uncertainties": []
          }
        }
      },
      {
        "source_id": "sec-0001-p0002",
        "analysis": {
          "semantic_role": {
            "primary": "impact",
            "secondary": []
          },
          "content_type": "claim",
          "semantic_description": "The residual representations transfer to detection and segmentation, producing a reported relative COCO detection improvement and multiple competition wins.",
          "key_message": "Residual networks generalize beyond classification to major visual recognition tasks.",
          "importance": {
            "score": 0.86,
            "level": "essential",
            "rationale": "Agent-authored evaluation annotation grounded in the source."
          },
          "claim_ids": [
            "clm-0003"
          ],
          "evidence_ids": [
            "evd-0003"
          ],
          "confidence": {
            "score": 0.9,
            "basis": "explicit",
            "uncertainties": []
          }
        }
      },
      {
        "source_id": "sec-0002-p0020",
        "analysis": {
          "semantic_role": {
            "primary": "problem",
            "secondary": []
          },
          "content_type": "background_context",
          "semantic_description": "Increasing depth in plain networks can increase training error even after vanishing gradients are controlled, exposing an optimization degradation problem rather than overfitting.",
          "key_message": "Simply stacking layers can make the training objective harder, not just generalization worse.",
          "importance": {
            "score": 0.94,
            "level": "essential",
            "rationale": "Agent-authored evaluation annotation grounded in the source."
          },
          "claim_ids": [
            "clm-0001"
          ],
          "evidence_ids": [
            "evd-0001"
          ],
          "confidence": {
            "score": 0.9,
            "basis": "explicit",
            "uncertainties": []
          }
        }
      },
      {
        "source_id": "sec-0002-p0030",
        "analysis": {
          "semantic_role": {
            "primary": "key_insight",
            "secondary": []
          },
          "content_type": "method_description",
          "semantic_description": "Instead of directly fitting H(x), stacked layers fit the residual F(x)=H(x)-x and recover the target through F(x)+x.",
          "key_message": "Learning a residual around identity is easier than learning an unconstrained mapping from scratch.",
          "importance": {
            "score": 0.99,
            "level": "essential",
            "rationale": "Agent-authored evaluation annotation grounded in the source."
          },
          "claim_ids": [
            "clm-0001"
          ],
          "evidence_ids": [
            "evd-0001"
          ],
          "confidence": {
            "score": 0.9,
            "basis": "explicit",
            "uncertainties": []
          }
        }
      },
      {
        "source_id": "sec-0002-p0032",
        "analysis": {
          "semantic_role": {
            "primary": "evidence",
            "secondary": []
          },
          "content_type": "quantitative_result",
          "semantic_description": "The authors summarize controlled ImageNet experiments showing that residual counterparts optimize better than equally sized plain networks and gain accuracy from depth.",
          "key_message": "Controlled plain-versus-residual comparisons isolate the value of residual learning.",
          "importance": {
            "score": 0.92,
            "level": "essential",
            "rationale": "Agent-authored evaluation annotation grounded in the source."
          },
          "claim_ids": [
            "clm-0001",
            "clm-0002"
          ],
          "evidence_ids": [
            "evd-0001",
            "evd-0002"
          ],
          "confidence": {
            "score": 0.9,
            "basis": "explicit",
            "uncertainties": []
          }
        }
      },
      {
        "source_id": "sec-0011-p0052",
        "analysis": {
          "semantic_role": {
            "primary": "evidence",
            "secondary": []
          },
          "content_type": "quantitative_result",
          "semantic_description": "Layer-response magnitudes are smaller in residual networks, supporting the motivating hypothesis that residual functions tend to be closer to zero than unreferenced mappings.",
          "key_message": "Internal response analysis is consistent with the residual-learning hypothesis.",
          "importance": {
            "score": 0.71,
            "level": "high",
            "rationale": "Agent-authored evaluation annotation grounded in the source."
          },
          "claim_ids": [
            "clm-0001"
          ],
          "evidence_ids": [
            "evd-0001"
          ],
          "confidence": {
            "score": 0.9,
            "basis": "explicit",
            "uncertainties": []
          }
        }
      }
    ]
  },
  "contributions": {
    "contributions": [
      {
        "contribution_id": "con-0001",
        "description": "The residual-learning parameterization and identity-shortcut building block for optimizing very deep neural networks.",
        "type": "method",
        "importance": {
          "score": 0.99,
          "level": "essential",
          "rationale": "Importance among the paper's claimed contributions."
        },
        "source_ids": [
          "sec-0002-p0030",
          "fig-0002"
        ],
        "claim_ids": [
          "clm-0001"
        ],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        }
      },
      {
        "contribution_id": "con-0002",
        "description": "Controlled optimization and layer-response analyses that explain why residual networks benefit from increased depth.",
        "type": "analysis",
        "importance": {
          "score": 0.82,
          "level": "essential",
          "rationale": "Importance among the paper's claimed contributions."
        },
        "source_ids": [
          "sec-0002-p0032",
          "sec-0011-p0052",
          "fig-0007"
        ],
        "claim_ids": [
          "clm-0001",
          "clm-0002"
        ],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        }
      }
    ]
  },
  "figure_analyses": [
    {
      "source_id": "fig-0001",
      "analysis": {
        "semantic_role": {
          "primary": "problem",
          "secondary": [
            "motivation",
            "evidence"
          ]
        },
        "content_type": "comparison",
        "semantic_description": "CIFAR-10 training and test curves compare 20-layer and 56-layer plain networks; the deeper model has higher training error as well as test error.",
        "key_message": "More layers can make a plain network harder to optimize, exposing the degradation problem.",
        "importance": {
          "score": 0.92,
          "level": "essential",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [
          "clm-0001"
        ],
        "evidence_ids": [
          "evd-0001"
        ],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        },
        "audience_question": "Why can simply increasing the depth of a plain network hurt optimization?",
        "communication_role": "explain_problem"
      },
      "figure_analysis": {
        "analysis_id": "fig-analysis-0001",
        "source_id": "fig-0001",
        "visual_form": "plot",
        "scientific_role": "problem",
        "experiment_role": "main_result",
        "explanation": "CIFAR-10 training and test curves compare 20-layer and 56-layer plain networks; the deeper model has higher training error as well as test error.",
        "audience_question": "Why can simply increasing the depth of a plain network hurt optimization?",
        "communication_role": "explain_problem",
        "claim_ids": [
          "clm-0001"
        ],
        "evidence_ids": [
          "evd-0001"
        ],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        }
      }
    },
    {
      "source_id": "fig-0002",
      "analysis": {
        "semantic_role": {
          "primary": "key_insight",
          "secondary": [
            "method"
          ]
        },
        "content_type": "method_description",
        "semantic_description": "A residual block routes x through two weight layers to learn F(x) while an identity shortcut adds x before the final activation.",
        "key_message": "The block learns a residual F(x) and reconstructs the mapping as F(x)+x.",
        "importance": {
          "score": 0.99,
          "level": "essential",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [
          "clm-0001"
        ],
        "evidence_ids": [
          "evd-0001"
        ],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        },
        "audience_question": "How does a residual block learn F(x) while preserving the identity path?",
        "communication_role": "explain_method"
      },
      "figure_analysis": {
        "analysis_id": "fig-analysis-0002",
        "source_id": "fig-0002",
        "visual_form": "diagram",
        "scientific_role": "key_insight",
        "experiment_role": null,
        "explanation": "A residual block routes x through two weight layers to learn F(x) while an identity shortcut adds x before the final activation.",
        "audience_question": "How does a residual block learn F(x) while preserving the identity path?",
        "communication_role": "explain_method",
        "claim_ids": [
          "clm-0001"
        ],
        "evidence_ids": [
          "evd-0001"
        ],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        }
      }
    },
    {
      "source_id": "fig-0003",
      "analysis": {
        "semantic_role": {
          "primary": "method",
          "secondary": [
            "comparison"
          ]
        },
        "content_type": "system_description",
        "semantic_description": "The diagram aligns VGG-19, a 34-layer plain network, and a 34-layer residual network, highlighting shortcut placement and matched computational scale.",
        "key_message": "ResNet changes connectivity through shortcuts while retaining a comparable deep backbone.",
        "importance": {
          "score": 0.8,
          "level": "essential",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [
          "clm-0001"
        ],
        "evidence_ids": [],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        },
        "audience_question": "How does the ResNet architecture differ from matched plain and VGG networks?",
        "communication_role": "explain_method"
      },
      "figure_analysis": {
        "analysis_id": "fig-analysis-0003",
        "source_id": "fig-0003",
        "visual_form": "architecture",
        "scientific_role": "method",
        "experiment_role": null,
        "explanation": "The diagram aligns VGG-19, a 34-layer plain network, and a 34-layer residual network, highlighting shortcut placement and matched computational scale.",
        "audience_question": "How does the ResNet architecture differ from matched plain and VGG networks?",
        "communication_role": "explain_method",
        "claim_ids": [
          "clm-0001"
        ],
        "evidence_ids": [],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        }
      }
    },
    {
      "source_id": "fig-0004",
      "analysis": {
        "semantic_role": {
          "primary": "evidence",
          "secondary": [
            "result"
          ]
        },
        "content_type": "comparison",
        "semantic_description": "ImageNet training and validation curves contrast 18- and 34-layer plain networks with equally sized ResNets.",
        "key_message": "Depth hurts the plain network but helps the residual network under the matched setup.",
        "importance": {
          "score": 0.95,
          "level": "essential",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [
          "clm-0001",
          "clm-0002"
        ],
        "evidence_ids": [
          "evd-0001"
        ],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        },
        "audience_question": "Do residual networks optimize better than matched plain networks as depth increases?",
        "communication_role": "compare_baseline"
      },
      "figure_analysis": {
        "analysis_id": "fig-analysis-0004",
        "source_id": "fig-0004",
        "visual_form": "plot",
        "scientific_role": "evidence",
        "experiment_role": "main_result",
        "explanation": "ImageNet training and validation curves contrast 18- and 34-layer plain networks with equally sized ResNets.",
        "audience_question": "Do residual networks optimize better than matched plain networks as depth increases?",
        "communication_role": "compare_baseline",
        "claim_ids": [
          "clm-0001",
          "clm-0002"
        ],
        "evidence_ids": [
          "evd-0001"
        ],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        }
      }
    },
    {
      "source_id": "fig-0005",
      "analysis": {
        "semantic_role": {
          "primary": "method",
          "secondary": []
        },
        "content_type": "method_description",
        "semantic_description": "The figure compares the basic two-layer residual block with the three-layer bottleneck block used by deeper ResNet-50/101/152 models.",
        "key_message": "Bottleneck blocks preserve residual learning while making very deep networks computationally practical.",
        "importance": {
          "score": 0.73,
          "level": "high",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [
          "clm-0001"
        ],
        "evidence_ids": [],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        },
        "audience_question": "How does the bottleneck residual block enable deeper ResNet models?",
        "communication_role": "explain_method"
      },
      "figure_analysis": {
        "analysis_id": "fig-analysis-0005",
        "source_id": "fig-0005",
        "visual_form": "architecture",
        "scientific_role": "method",
        "experiment_role": null,
        "explanation": "The figure compares the basic two-layer residual block with the three-layer bottleneck block used by deeper ResNet-50/101/152 models.",
        "audience_question": "How does the bottleneck residual block enable deeper ResNet models?",
        "communication_role": "explain_method",
        "claim_ids": [
          "clm-0001"
        ],
        "evidence_ids": [],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        }
      }
    },
    {
      "source_id": "fig-0006",
      "analysis": {
        "semantic_role": {
          "primary": "evidence",
          "secondary": [
            "result"
          ]
        },
        "content_type": "ablation",
        "semantic_description": "CIFAR-10 curves vary depth for plain and residual networks, then compare 110- and 1202-layer residual models.",
        "key_message": "Residual optimization continues to very large depth, although the 1202-layer model exposes a generalization limit.",
        "importance": {
          "score": 0.82,
          "level": "essential",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [
          "clm-0001",
          "clm-0002"
        ],
        "evidence_ids": [
          "evd-0002"
        ],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        },
        "audience_question": "How does network depth affect plain and residual models on CIFAR-10?",
        "communication_role": "show_evidence"
      },
      "figure_analysis": {
        "analysis_id": "fig-analysis-0006",
        "source_id": "fig-0006",
        "visual_form": "plot",
        "scientific_role": "analysis",
        "experiment_role": "ablation",
        "explanation": "CIFAR-10 curves vary depth for plain and residual networks, then compare 110- and 1202-layer residual models.",
        "audience_question": "How does network depth affect plain and residual models on CIFAR-10?",
        "communication_role": "show_evidence",
        "claim_ids": [
          "clm-0001",
          "clm-0002"
        ],
        "evidence_ids": [
          "evd-0002"
        ],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        }
      }
    },
    {
      "source_id": "fig-0007",
      "analysis": {
        "semantic_role": {
          "primary": "evidence",
          "secondary": [
            "key_insight"
          ]
        },
        "content_type": "quantitative_result",
        "semantic_description": "Layer-response standard deviations are plotted by layer and rank for plain and residual networks of different depths.",
        "key_message": "Residual responses are generally smaller, consistent with learning perturbations around identity.",
        "importance": {
          "score": 0.66,
          "level": "high",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [
          "clm-0001"
        ],
        "evidence_ids": [
          "evd-0001"
        ],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        },
        "audience_question": "Are learned residual responses smaller than responses in comparable plain networks?",
        "communication_role": "show_evidence"
      },
      "figure_analysis": {
        "analysis_id": "fig-analysis-0007",
        "source_id": "fig-0007",
        "visual_form": "plot",
        "scientific_role": "analysis",
        "experiment_role": null,
        "explanation": "Layer-response standard deviations are plotted by layer and rank for plain and residual networks of different depths.",
        "audience_question": "Are learned residual responses smaller than responses in comparable plain networks?",
        "communication_role": "show_evidence",
        "claim_ids": [
          "clm-0001"
        ],
        "evidence_ids": [
          "evd-0001"
        ],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        }
      }
    }
  ],
  "table_analyses": [
    {
      "source_id": "tbl-0001",
      "analysis": {
        "semantic_role": {
          "primary": "method",
          "secondary": []
        },
        "content_type": "system_description",
        "semantic_description": "Table semantics grounded in its caption: Table 1. Architectures for ImageNet. Building blocks are shown in brackets (see also Fig. 5), with the numbers of blocks stacked. Downsampling is performed by conv3 1, conv4 1, and conv5 1 with a stride of 2.",
        "key_message": "Table 1. Architectures for ImageNet. Building blocks are shown in brackets (see also Fig. 5), with the numbers of blocks stacked. Downsampling is performed by conv3 1, conv4 1, and conv5 1 with a stride of 2.",
        "importance": {
          "score": 0.38,
          "level": "low",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [],
        "evidence_ids": [],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        },
        "audience_question": "What scientific information does tbl-0001 provide about Table 1. Architectures for ImageNet. Building blocks are shown in brackets (see also Fig. 5), with the numbers of blocks stacked. Downsampling is performed by conv3 1, conv4 1, and conv5 1 with a stride of 2?",
        "communication_role": "explain_method"
      }
    },
    {
      "source_id": "tbl-0002",
      "analysis": {
        "semantic_role": {
          "primary": "evidence",
          "secondary": [
            "result"
          ]
        },
        "content_type": "comparison",
        "semantic_description": "Table semantics grounded in its caption: Table 2. Top-1 error (%, 10-crop testing) on ImageNet validation. Here the ResNets have no extra parameter compared to their plain counterparts. Fig. 4 shows the training procedures.",
        "key_message": "Table 2. Top-1 error (%, 10-crop testing) on ImageNet validation. Here the ResNets have no extra parameter compared to their plain counterparts. Fig. 4 shows the training procedures.",
        "importance": {
          "score": 0.76,
          "level": "high",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [
          "clm-0001"
        ],
        "evidence_ids": [
          "evd-0001"
        ],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        },
        "audience_question": "What scientific information does tbl-0002 provide about Table 2. Top-1 error (%, 10-crop testing) on ImageNet validation. Here the ResNets have no extra parameter compared to their plain counterparts. Fig. 4 shows the training procedures?",
        "communication_role": "compare_baseline"
      }
    },
    {
      "source_id": "tbl-0003",
      "analysis": {
        "semantic_role": {
          "primary": "evidence",
          "secondary": [
            "result"
          ]
        },
        "content_type": "quantitative_result",
        "semantic_description": "Table semantics grounded in its caption: Table 3. Error rates (%, 10-crop testing) on ImageNet validation. VGG-16 is based on our test. ResNet-50/101/152 are of option B that only uses projections for increasing dimensions.",
        "key_message": "Table 3. Error rates (%, 10-crop testing) on ImageNet validation. VGG-16 is based on our test. ResNet-50/101/152 are of option B that only uses projections for increasing dimensions.",
        "importance": {
          "score": 0.76,
          "level": "high",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [
          "clm-0002"
        ],
        "evidence_ids": [
          "evd-0002"
        ],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        },
        "audience_question": "What scientific information does tbl-0003 provide about Table 3. Error rates (%, 10-crop testing) on ImageNet validation. VGG-16 is based on our test. ResNet-50/101/152 are of option B that only uses projections for increasing dimensions?",
        "communication_role": "show_evidence"
      }
    },
    {
      "source_id": "tbl-0004",
      "analysis": {
        "semantic_role": {
          "primary": "evidence",
          "secondary": [
            "result"
          ]
        },
        "content_type": "benchmark_description",
        "semantic_description": "Table semantics grounded in its caption: Table 4. Error rates (%) of single-model results on the ImageNet validation set (except † reported on the test set).",
        "key_message": "Table 4. Error rates (%) of single-model results on the ImageNet validation set (except † reported on the test set).",
        "importance": {
          "score": 0.38,
          "level": "low",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [
          "clm-0002"
        ],
        "evidence_ids": [
          "evd-0002"
        ],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        },
        "audience_question": "What scientific information does tbl-0004 provide about Table 4. Error rates (%) of single-model results on the ImageNet validation set (except † reported on the test set)?",
        "communication_role": "show_evidence"
      }
    },
    {
      "source_id": "tbl-0005",
      "analysis": {
        "semantic_role": {
          "primary": "evidence",
          "secondary": [
            "result"
          ]
        },
        "content_type": "benchmark_description",
        "semantic_description": "Table semantics grounded in its caption: Table 5. Error rates (%) of ensembles. The top-5 error is on the test set of ImageNet and reported by the test server.",
        "key_message": "Table 5. Error rates (%) of ensembles. The top-5 error is on the test set of ImageNet and reported by the test server.",
        "importance": {
          "score": 0.38,
          "level": "low",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [
          "clm-0002"
        ],
        "evidence_ids": [
          "evd-0002"
        ],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        },
        "audience_question": "What scientific information does tbl-0005 provide about Table 5. Error rates (%) of ensembles. The top-5 error is on the test set of ImageNet and reported by the test server?",
        "communication_role": "show_evidence"
      }
    },
    {
      "source_id": "tbl-0006",
      "analysis": {
        "semantic_role": {
          "primary": "evidence",
          "secondary": [
            "result"
          ]
        },
        "content_type": "quantitative_result",
        "semantic_description": "Table semantics grounded in its caption: Table 6. Classiﬁcation error on the CIFAR-10 test set. All methods are with data augmentation. For ResNet-110, we run it 5 times and show “best (mean±std)” as in [43].",
        "key_message": "Table 6. Classiﬁcation error on the CIFAR-10 test set. All methods are with data augmentation. For ResNet-110, we run it 5 times and show “best (mean±std)” as in [43].",
        "importance": {
          "score": 0.76,
          "level": "high",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [
          "clm-0002"
        ],
        "evidence_ids": [
          "evd-0002"
        ],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        },
        "audience_question": "What scientific information does tbl-0006 provide about Table 6. Classiﬁcation error on the CIFAR-10 test set. All methods are with data augmentation. For ResNet-110, we run it 5 times and show “best (mean±std)” as in [43]?",
        "communication_role": "show_evidence"
      }
    },
    {
      "source_id": "tbl-0007",
      "analysis": {
        "semantic_role": {
          "primary": "evidence",
          "secondary": [
            "result"
          ]
        },
        "content_type": "quantitative_result",
        "semantic_description": "Table semantics grounded in its caption: Table 7. Object detection mAP (%) on the PASCAL VOC 2007/2012 test sets using baseline Faster R-CNN. See also Table 10 and 11 for better results.",
        "key_message": "Table 7. Object detection mAP (%) on the PASCAL VOC 2007/2012 test sets using baseline Faster R-CNN. See also Table 10 and 11 for better results.",
        "importance": {
          "score": 0.38,
          "level": "low",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [
          "clm-0003"
        ],
        "evidence_ids": [
          "evd-0003"
        ],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        },
        "audience_question": "What scientific information does tbl-0007 provide about Table 7. Object detection mAP (%) on the PASCAL VOC 2007/2012 test sets using baseline Faster R-CNN. See also Table 10 and 11 for better results?",
        "communication_role": "show_evidence"
      }
    },
    {
      "source_id": "tbl-0008",
      "analysis": {
        "semantic_role": {
          "primary": "evidence",
          "secondary": [
            "result"
          ]
        },
        "content_type": "quantitative_result",
        "semantic_description": "Table semantics grounded in its caption: Table 8. Object detection mAP (%) on the COCO validation set using baseline Faster R-CNN. See also Table 9 for better results.",
        "key_message": "Table 8. Object detection mAP (%) on the COCO validation set using baseline Faster R-CNN. See also Table 9 for better results.",
        "importance": {
          "score": 0.76,
          "level": "high",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [
          "clm-0003"
        ],
        "evidence_ids": [
          "evd-0003"
        ],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        },
        "audience_question": "What scientific information does tbl-0008 provide about Table 8. Object detection mAP (%) on the COCO validation set using baseline Faster R-CNN. See also Table 9 for better results?",
        "communication_role": "show_evidence"
      }
    },
    {
      "source_id": "tbl-0009",
      "analysis": {
        "semantic_role": {
          "primary": "evidence",
          "secondary": [
            "result"
          ]
        },
        "content_type": "quantitative_result",
        "semantic_description": "Table semantics grounded in its caption: Table 9. Object detection improvements on MS COCO using Faster R-CNN and ResNet-101.",
        "key_message": "Table 9. Object detection improvements on MS COCO using Faster R-CNN and ResNet-101.",
        "importance": {
          "score": 0.38,
          "level": "low",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [],
        "evidence_ids": [],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        },
        "audience_question": "What scientific information does tbl-0009 provide about Table 9. Object detection improvements on MS COCO using Faster R-CNN and ResNet-101?",
        "communication_role": "show_evidence"
      }
    },
    {
      "source_id": "tbl-0010",
      "analysis": {
        "semantic_role": {
          "primary": "evidence",
          "secondary": [
            "result"
          ]
        },
        "content_type": "quantitative_result",
        "semantic_description": "Table semantics grounded in its caption: Table 10. Detection results on the PASCAL VOC 2007 test set. The baseline is the Faster R-CNN system. The system “baseline+++” include box reﬁnement, context, and multi-scale testing in Table 9.",
        "key_message": "Table 10. Detection results on the PASCAL VOC 2007 test set. The baseline is the Faster R-CNN system. The system “baseline+++” include box reﬁnement, context, and multi-scale testing in Table 9.",
        "importance": {
          "score": 0.38,
          "level": "low",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [],
        "evidence_ids": [],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        },
        "audience_question": "What scientific information does tbl-0010 provide about Table 10. Detection results on the PASCAL VOC 2007 test set. The baseline is the Faster R-CNN system. The system “baseline+++” include box reﬁnement, context, and multi-scale testing in Table 9?",
        "communication_role": "show_evidence"
      }
    },
    {
      "source_id": "tbl-0011",
      "analysis": {
        "semantic_role": {
          "primary": "evidence",
          "secondary": [
            "result"
          ]
        },
        "content_type": "quantitative_result",
        "semantic_description": "Table semantics grounded in its caption: Table 11. Detection results on the PASCAL VOC 2012 test set (http://host.robots.ox.ac.uk:8080/leaderboard/ displaylb.php?challengeid=11&compid=4). The baseline is the Faster R-CNN system. The system “baseline+++” include box reﬁnement, context, and multi-scale testing in Table 9.",
        "key_message": "Table 11. Detection results on the PASCAL VOC 2012 test set (http://host.robots.ox.ac.uk:8080/leaderboard/ displaylb.php?challengeid=11&compid=4). The baseline is the Faster R-CNN system. The system “baseline+++” include box reﬁnement, context, and multi-scale testing in Table 9.",
        "importance": {
          "score": 0.38,
          "level": "low",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [],
        "evidence_ids": [],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        },
        "audience_question": "What scientific information does tbl-0011 provide about Table 11. Detection results on the PASCAL VOC 2012 test set (http://host.robots.ox.ac.uk:8080/leaderboard/ displaylb.php?challengeid=11&compid=4). The baseline is the Faster R-CNN system. The system “baseline+++” include box reﬁnement, context, and multi-scale testing in Table 9?",
        "communication_role": "show_evidence"
      }
    },
    {
      "source_id": "tbl-0012",
      "analysis": {
        "semantic_role": {
          "primary": "evidence",
          "secondary": [
            "result"
          ]
        },
        "content_type": "benchmark_description",
        "semantic_description": "Table semantics grounded in its caption: Table 12. Our results (mAP, %) on the ImageNet detection dataset. Our detection system is Faster R-CNN [32] with the improvements in Table 9, using ResNet-101.",
        "key_message": "Table 12. Our results (mAP, %) on the ImageNet detection dataset. Our detection system is Faster R-CNN [32] with the improvements in Table 9, using ResNet-101.",
        "importance": {
          "score": 0.38,
          "level": "low",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [
          "clm-0003"
        ],
        "evidence_ids": [
          "evd-0003"
        ],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        },
        "audience_question": "What scientific information does tbl-0012 provide about Table 12. Our results (mAP, %) on the ImageNet detection dataset. Our detection system is Faster R-CNN [32] with the improvements in Table 9, using ResNet-101?",
        "communication_role": "show_evidence"
      }
    },
    {
      "source_id": "tbl-0013",
      "analysis": {
        "semantic_role": {
          "primary": "evidence",
          "secondary": [
            "result"
          ]
        },
        "content_type": "quantitative_result",
        "semantic_description": "Table semantics grounded in its caption: Table 13. Localization error (%) on the ImageNet validation. In the column of “LOC error on GT class” ([41]), the ground truth class is used. In the “testing” column, “1-crop” denotes testing on a center crop of 224×224 pixels, “dense” denotes dense (fully convolutional) and multi-scale testing.",
        "key_message": "Table 13. Localization error (%) on the ImageNet validation. In the column of “LOC error on GT class” ([41]), the ground truth class is used. In the “testing” column, “1-crop” denotes testing on a center crop of 224×224 pixels, “dense” denotes dense (fully convolutional) and multi-scale testing.",
        "importance": {
          "score": 0.38,
          "level": "low",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [],
        "evidence_ids": [],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        },
        "audience_question": "What scientific information does tbl-0013 provide about Table 13. Localization error (%) on the ImageNet validation. In the column of “LOC error on GT class” ([41]), the ground truth class is used. In the “testing” column, “1-crop” denotes testing on a center crop of 224×224 pixels, “dense” denotes dense (fully convolutional) and multi-scale testing?",
        "communication_role": "show_evidence"
      }
    },
    {
      "source_id": "tbl-0014",
      "analysis": {
        "semantic_role": {
          "primary": "evidence",
          "secondary": [
            "result"
          ]
        },
        "content_type": "benchmark_description",
        "semantic_description": "Table semantics grounded in its caption: Table 14. Comparisons of localization error (%) on the ImageNet dataset with state-of-the-art methods.",
        "key_message": "Table 14. Comparisons of localization error (%) on the ImageNet dataset with state-of-the-art methods.",
        "importance": {
          "score": 0.38,
          "level": "low",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [
          "clm-0003"
        ],
        "evidence_ids": [
          "evd-0003"
        ],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        },
        "audience_question": "What scientific information does tbl-0014 provide about Table 14. Comparisons of localization error (%) on the ImageNet dataset with state-of-the-art methods?",
        "communication_role": "show_evidence"
      }
    }
  ]
}
