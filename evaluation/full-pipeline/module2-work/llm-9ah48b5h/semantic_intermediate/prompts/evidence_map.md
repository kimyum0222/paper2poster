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
  "document_id": "sha256:2e663675ae36ad12adb2f5a05281bac2747ecf8d23d92bedd9f937a89fee7136",
  "metadata": {
    "title": "LLaMA: Open and Efﬁcient Foundation Language Models",
    "author": "Hugo Touvron∗, Thibaut Lavril∗, Gautier Izacard∗, Xavier Martinet Marie-Anne Lachaux, Timothee Lacroix, Baptiste Rozière, Naman Goyal Eric Hambro, Faisal Azhar, Aurelien Rodriguez, Armand Joulin Edouard Grave∗, Guillaume Lample∗",
    "authors": [
      "Hugo Touvron∗, Thibaut Lavril∗, Gautier Izacard∗, Xavier Martinet Marie-Anne Lachaux, Timothee Lacroix, Baptiste Rozière, Naman Goyal Eric Hambro, Faisal Azhar, Aurelien Rodriguez, Armand Joulin Edouard Grave∗, Guillaume Lample∗"
    ],
    "abstract": "We introduce LLaMA, a collection of foundation language models ranging from 7B to 65B parameters. We train our models on trillions of tokens, and show that it is possible to train state-of-the-art models using publicly available datasets exclusively, without resorting to proprietary and inaccessible datasets. In particular, LLaMA-13B outperforms GPT-3 (175B) on most benchmarks, and LLaMA- 65B is competitive with the best models, Chinchilla-70B and PaLM-540B. We release all our models to the research community1.",
    "page_count": 27,
    "pdf_type": "digital",
    "quality": {
      "text_layer_page_ratio": 1.0,
      "dropped_corrupt_text_blocks": 0,
      "two_column_page_count": 15,
      "warnings": []
    }
  },
  "input_quality": {
    "fusion": {
      "sources": {
        "text": {
          "path": "intermediate/text_structure.json",
          "sha256": "bb8e68198801dd41977c9ff8a29ac82b2dbeac181d806f672606c8e183dbb990"
        },
        "visuals": {
          "path": "intermediate/visual_assets.json",
          "sha256": "6738c894d925f7a3edb06ee15fb2c8620c5496d45b8d9fc043b7997458166105"
        },
        "layout": {
          "path": "intermediate/layout.json",
          "sha256": "bd53888369e2bd23367676b58028e7e69e78c510b33f1a034b937b25e7d2c802"
        }
      },
      "counts": {
        "pages": 27,
        "sections": 28,
        "figures": 3,
        "tables": 16
      },
      "confidence": {
        "overall": 0.942,
        "text": 0.971,
        "layout": 0.902,
        "consistency": 1.0,
        "figures": 0.921,
        "tables": 0.93
      },
      "warnings": []
    },
    "metadata_quality": {
      "text_layer_page_ratio": 1.0,
      "dropped_corrupt_text_blocks": 0,
      "two_column_page_count": 15,
      "warnings": []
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
          "text": "We introduce LLaMA, a collection of foundation language models ranging from 7B to 65B parameters. We train our models on trillions of tokens, and show that it is possible to train state-of-the-art models using publicly available datasets exclusively, without resorting to proprietary and inaccessible datasets. In particular, LLaMA-13B outperforms GPT-3 (175B) on most benchmarks, and LLaMA- 65B is competitive with the best models, Chinchilla-70B and PaLM-540B. We release all our models to the research community1.",
          "role": "body",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0002",
      "title": "1 Introduction",
      "level": 1,
      "parent_id": null,
      "page_start": 0,
      "page_end": 0,
      "paragraphs": [
        {
          "source_id": "sec-0002-p0001",
          "text": "Large Languages Models (LLMs) trained on massive corpora of texts have shown their ability to perform new tasks from textual instructions or from a few examples (Brown et al., 2020). These few-shot properties ﬁrst appeared when scaling models to a sufﬁcient size (Kaplan et al., 2020), resulting in a line of work that focuses on further scaling these models (Chowdhery et al., 2022; Rae et al., 2021). These efforts are based on the assumption that more parameters will lead to better performance. However, recent work from Hoffmann et al. (2022) shows that, for a given compute budget, the best performances are not achieved by the largest models, but by smaller models trained on more data.",
          "role": "body",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0002",
          "text": "The objective of the scaling laws from Hoffmann et al. (2022) is to determine how to best scale the dataset and model sizes for a particular training compute budget. However, this objective disregards the inference budget, which becomes critical when serving a language model at scale. In this context, given a target level of performance, the preferred model is not the fastest to train but the fastest at inference, and although it may be cheaper to train a large model to reach a certain level of",
          "role": "body",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0003",
          "text": "∗Equal contribution. Correspondence: {htouvron, thibautlav,gizacard,egrave,glample}@meta.com",
          "role": "body",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0004",
          "text": "1https://github.com/facebookresearch/llama",
          "role": "body",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0005",
          "text": "performance, a smaller one trained longer will ultimately be cheaper at inference. For instance, although Hoffmann et al. (2022) recommends training a 10B model on 200B tokens, we ﬁnd that the performance of a 7B model continues to improve even after 1T tokens.",
          "role": "body",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0006",
          "text": "The focus of this work is to train a series of language models that achieve the best possible performance at various inference budgets, by training on more tokens than what is typically used. The resulting models, called LLaMA, ranges from 7B to 65B parameters with competitive performance compared to the best existing LLMs. For instance, LLaMA-13B outperforms GPT-3 on most benchmarks, despite being 10× smaller. We believe that this model will help democratize the access and study of LLMs, since it can be run on a single GPU. At the higher-end of the scale, our 65B-parameter model is also competitive with the best large language models such as Chinchilla or PaLM-540B.",
          "role": "body",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0007",
          "text": "Unlike Chinchilla, PaLM, or GPT-3, we only use publicly available data, making our work compatible with open-sourcing, while most existing models rely on data which is either not publicly available or undocumented (e.g. “Books – 2TB” or “Social media conversations”). There exist some",
          "role": "body",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0008",
          "text": "exceptions, notably OPT (Zhang et al., 2022), GPT-NeoX (Black et al., 2022), BLOOM (Scao et al., 2022) and GLM (Zeng et al., 2022), but none that are competitive with PaLM-62B or Chinchilla.",
          "role": "body",
          "page_start": 0,
          "page_end": 0,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0002-p0009",
          "text": "In the rest of this paper, we present an overview of the modiﬁcations we made to the transformer architecture (Vaswani et al., 2017), as well as our training method. We then report the performance of our models and compare with others LLMs on a set of standard benchmarks. Finally, we expose some of the biases and toxicity encoded in our models, using some of the most recent benchmarks from the responsible AI community.",
          "role": "body",
          "page_start": 0,
          "page_end": 0,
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
      "title": "2 Approach",
      "level": 1,
      "parent_id": null,
      "page_start": 1,
      "page_end": 1,
      "paragraphs": [
        {
          "source_id": "sec-0003-p0001",
          "text": "Our training approach is similar to the methods described in previous work (Brown et al., 2020; Chowdhery et al., 2022), and is inspired by the Chinchilla scaling laws (Hoffmann et al., 2022). We train large transformers on a large quantity of",
          "role": "body",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0003-p0002",
          "text": "textual data using a standard optimizer.",
          "role": "body",
          "page_start": 1,
          "page_end": 1,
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
      "title": "2.1 Pre-training Data",
      "level": 2,
      "parent_id": "sec-0003",
      "page_start": 1,
      "page_end": 2,
      "paragraphs": [
        {
          "source_id": "sec-0004-p0001",
          "text": "Our training dataset is a mixture of several sources, reported in Table 1, that cover a diverse set of domains. For the most part, we reuse data sources that have been leveraged to train other LLMs, with the restriction of only using data that is publicly available, and compatible with open sourcing. This leads to the following mixture of data and the percentage they represent in the training set:",
          "role": "body",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0004-p0002",
          "text": "English CommonCrawl [67%]. We preprocess ﬁve CommonCrawl dumps, ranging from 2017 to 2020, with the CCNet pipeline (Wenzek et al., 2020). This process deduplicates the data at the line level, performs language identiﬁcation with a fastText linear classiﬁer to remove non-English pages and ﬁlters low quality content with an ngram language model. In addition, we trained a linear model to classify pages used as references in Wikipedia v.s. randomly sampled pages, and discarded pages not classiﬁed as references.",
          "role": "body",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0004-p0003",
          "text": "C4 [15%]. During exploratory experiments, we observed that using diverse pre-processed CommonCrawl datasets improves performance. We thus included the publicly available C4 dataset (Raffel et al., 2020) in our data. The preprocessing of C4 also contains deduplication and language identiﬁcation steps: the main difference with CCNet is the quality ﬁltering, which mostly relies on heuristics such as presence of punctuation marks or the number of words and sentences in a webpage.",
          "role": "body",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0004-p0004",
          "text": "Github [4.5%]. We use the public GitHub dataset available on Google BigQuery. We only kept projects that are distributed under the Apache, BSD and MIT licenses. Additionally, we ﬁltered low quality ﬁles with heuristics based on the line length or proportion of alphanumeric characters, and removed boilerplate, such as headers, with regular expressions. Finally, we deduplicate the resulting dataset at the ﬁle level, with exact matches.",
          "role": "body",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0004-p0005",
          "text": "Wikipedia [4.5%]. We add Wikipedia dumps from the June-August 2022 period, covering 20",
          "role": "body",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0004-p0006",
          "text": "Dataset Sampling prop. Epochs Disk size",
          "role": "table_text",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0004-p0007",
          "text": "CommonCrawl 67.0% 1.10 3.3 TB C4 15.0% 1.06 783 GB Github 4.5% 0.64 328 GB Wikipedia 4.5% 2.45 83 GB Books 4.5% 2.23 85 GB ArXiv 2.5% 1.06 92 GB StackExchange 2.0% 1.03 78 GB",
          "role": "table_text",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0004-p0008",
          "text": "Table 1: Pre-training data. Data mixtures used for pretraining, for each subset we list the sampling proportion, number of epochs performed on the subset when training on 1.4T tokens, and disk size. The pre-training runs on 1T tokens have the same sampling proportion.",
          "role": "caption",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0004-p0009",
          "text": "languages, which use either the Latin or Cyrillic scripts: bg, ca, cs, da, de, en, es, fr, hr, hu, it, nl, pl, pt, ro, ru, sl, sr, sv, uk. We process the data to remove hyperlinks, comments and other formatting boilerplate.",
          "role": "body",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0004-p0010",
          "text": "Gutenberg and Books3 [4.5%]. We include two book corpora in our training dataset: the Gutenberg Project, which contains books that are in the public domain, and the Books3 section of ThePile (Gao et al., 2020), a publicly available dataset for training large language models. We perform deduplication at the book level, removing books with more than 90% content overlap.",
          "role": "body",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0004-p0011",
          "text": "ArXiv [2.5%]. We process arXiv Latex ﬁles to add scientiﬁc data to our dataset. Following Lewkowycz et al. (2022), we removed everything before the ﬁrst section, as well as the bibliography. We also removed the comments from the .tex ﬁles,",
          "role": "body",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0004-p0012",
          "text": "and inline-expanded deﬁnitions and macros written by users to increase consistency across papers.",
          "role": "body",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0004-p0013",
          "text": "Stack Exchange [2%]. We include a dump of Stack Exchange, a website of high quality questions and answers that covers a diverse set of domains, ranging from computer science to chemistry. We kept the data from the 28 largest websites, re-",
          "role": "body",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0004-p0014",
          "text": "moved the HTML tags from text and sorted the answers by score (from highest to lowest).",
          "role": "body",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0004-p0015",
          "text": "Tokenizer. We tokenize the data with the bytepair encoding (BPE) algorithm (Sennrich et al., 2015), using the implementation from Sentence- Piece (Kudo and Richardson, 2018). Notably, we split all numbers into individual digits, and fallback to bytes to decompose unknown UTF-8 characters.",
          "role": "body",
          "page_start": 1,
          "page_end": 1,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0004-p0016",
          "text": "params dimension n heads n layers learning rate batch size n tokens",
          "role": "table_text",
          "page_start": 2,
          "page_end": 2,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0004-p0017",
          "text": "6.7B 4096 32 32 3.0e−4 4M 1.0T 13.0B 5120 40 40 3.0e−4 4M 1.0T 32.5B 6656 52 60 1.5e−4 4M 1.4T 65.2B 8192 64 80 1.5e−4 4M 1.4T",
          "role": "table_text",
          "page_start": 2,
          "page_end": 2,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0004-p0018",
          "text": "Table 2: Model sizes, architectures, and optimization hyper-parameters.",
          "role": "caption",
          "page_start": 2,
          "page_end": 2,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0004-p0019",
          "text": "Overall, our entire training dataset contains roughly 1.4T tokens after tokenization. For most of our training data, each token is used only once during training, with the exception of the Wikipedia and Books domains, over which we perform approximately two epochs.",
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
      "id": "sec-0005",
      "title": "2.2 Architecture",
      "level": 2,
      "parent_id": "sec-0003",
      "page_start": 2,
      "page_end": 2,
      "paragraphs": [
        {
          "source_id": "sec-0005-p0001",
          "text": "Following recent work on large language models, our network is based on the transformer architecture (Vaswani et al., 2017). We leverage various improvements that were subsequently proposed, and used in different models such as PaLM. Here are the main difference with the original architecture, and where we were found the inspiration for this change (in bracket):",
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
          "text": "Pre-normalization [GPT3]. To improve the training stability, we normalize the input of each transformer sub-layer, instead of normalizing the output. We use the RMSNorm normalizing function, introduced by Zhang and Sennrich (2019).",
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
          "text": "SwiGLU activation function [PaLM]. We replace the ReLU non-linearity by the SwiGLU activation function, introduced by Shazeer (2020) to improve the performance. We use a dimension of",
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
          "source_id": "sec-0005-p0004",
          "text": "2 34d instead of 4d as in PaLM.",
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
          "source_id": "sec-0005-p0005",
          "text": "Rotary Embeddings [GPTNeo]. We remove the absolute positional embeddings, and instead, add rotary positional embeddings (RoPE), introduced by Su et al. (2021), at each layer of the network.",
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
          "source_id": "sec-0005-p0006",
          "text": "The details of the hyper-parameters for our different models are given in Table 2.",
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
      "title": "2.3 Optimizer",
      "level": 2,
      "parent_id": "sec-0003",
      "page_start": 2,
      "page_end": 2,
      "paragraphs": [
        {
          "source_id": "sec-0006-p0001",
          "text": "Our models are trained using the AdamW optimizer (Loshchilov and Hutter, 2017), with the following hyper-parameters: β1 = 0.9, β2 = 0.95. We use a cosine learning rate schedule, such that",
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
          "text": "the ﬁnal learning rate is equal to 10% of the maximal learning rate. We use a weight decay of 0.1 and gradient clipping of 1.0. We use 2, 000 warmup",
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
          "text": "2.2",
          "role": "figure_text",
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
          "text": "LLaMA 7B LLaMA 13B LLaMA 33B LLaMA 65B",
          "role": "figure_text",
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
          "text": "2.1",
          "role": "figure_text",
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
          "text": "2.0",
          "role": "figure_text",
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
          "text": "Training loss",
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
          "text": "1.9",
          "role": "figure_text",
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
          "text": "1.8",
          "role": "figure_text",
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
          "text": "1.7",
          "role": "figure_text",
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
          "text": "1.6",
          "role": "figure_text",
          "page_start": 2,
          "page_end": 2,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0006-p0012",
          "text": "1.5",
          "role": "figure_text",
          "page_start": 2,
          "page_end": 2,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0006-p0013",
          "text": "0 200 400 600 800 1000 1200 1400 Billion of tokens",
          "role": "figure_text",
          "page_start": 2,
          "page_end": 2,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0006-p0014",
          "text": "Figure 1: Training loss over train tokens for the 7B, 13B, 33B, and 65 models. LLaMA-33B and LLaMA- 65B were trained on 1.4T tokens. The smaller models were trained on 1.0T tokens. All models are trained with a batch size of 4M tokens.",
          "role": "caption",
          "page_start": 2,
          "page_end": 2,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0006-p0015",
          "text": "steps, and vary the learning rate and batch size with the size of the model (see Table 2 for details).",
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
      "title": "2.4 Efﬁcient implementation",
      "level": 2,
      "parent_id": "sec-0003",
      "page_start": 2,
      "page_end": 3,
      "paragraphs": [
        {
          "source_id": "sec-0007-p0001",
          "text": "We make several optimizations to improve the train-",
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
          "text": "ing speed of our models. First, we use an efﬁcient implementation of the causal multi-head attention to reduce memory usage and runtime. This implementation, available in the xformers library,2 is inspired by Rabe and Staats (2021) and uses the backward from Dao et al. (2022). This is achieved by not storing the attention weights and not computing the key/query scores that are masked due to the causal nature of the language modeling task.",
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
          "text": "To further improve training efﬁciency, we reduced the amount of activations that are recomputed during the backward pass with checkpointing. More precisely, we save the activations that are expensive to compute, such as the outputs of linear layers. This is achieved by manually implementing the backward function for the transformer layers, instead of relying on the PyTorch autograd. To fully beneﬁt from this optimization, we need to",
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
          "text": "2https://github.com/facebookresearch/xformers",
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
          "source_id": "sec-0007-p0005",
          "text": "BoolQ PIQA SIQA HellaSwag WinoGrande ARC-e ARC-c OBQA",
          "role": "table_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0006",
          "text": "GPT-3 175B 60.5 81.0 - 78.9 70.2 68.8 51.4 57.6 Gopher 280B 79.3 81.8 50.6 79.2 70.1 - - - Chinchilla 70B 83.7 81.8 51.3 80.8 74.9 - - - PaLM 62B 84.8 80.5 - 79.7 77.0 75.2 52.5 50.4 PaLM-cont 62B 83.9 81.4 - 80.6 77.0 - - - PaLM 540B 88.0 82.3 - 83.4 81.1 76.6 53.0 53.4",
          "role": "table_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0007",
          "text": "7B 76.5 79.8 48.9 76.1 70.1 72.8 47.6 57.2 13B 78.1 80.1 50.4 79.2 73.0 74.8 52.7 56.4 33B 83.1 82.3 50.4 82.8 76.0 80.0 57.8 58.6 65B 85.3 82.8 52.3 84.2 77.0 78.9 56.0 60.2",
          "role": "table_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0008",
          "text": "Table 3: Zero-shot performance on Common Sense Reasoning tasks.",
          "role": "caption",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0009",
          "text": "LLaMA",
          "role": "table_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0010",
          "text": "reduce the memory usage of the model by using model and sequence parallelism, as described by Korthikanti et al. (2022). Moreover, we also overlap the computation of activations and the communication between GPUs over the network (due to all_reduce operations) as much as possible.",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0007-p0011",
          "text": "When training a 65B-parameter model, our code processes around 380 tokens/sec/GPU on 2048 A100 GPU with 80GB of RAM. This means that training over our dataset containing 1.4T tokens takes approximately 21 days.",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0008",
      "title": "3 Main results",
      "level": 1,
      "parent_id": null,
      "page_start": 3,
      "page_end": 3,
      "paragraphs": [
        {
          "source_id": "sec-0008-p0001",
          "text": "Following previous work (Brown et al., 2020), we consider zero-shot and few-shot tasks, and report results on a total of 20 benchmarks:",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0008-p0002",
          "text": "• Zero-shot. We provide a textual description of the task and a test example. The model either provides an answer using open-ended generation, or ranks the proposed answers.",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0008-p0003",
          "text": "• Few-shot. We provide a few examples of the task (between 1 and 64) and a test example. The model takes this text as input and generates the answer or ranks different options.",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0008-p0004",
          "text": "We compare LLaMA with other foundation models, namely the non-publicly available language models GPT-3 (Brown et al., 2020), Gopher (Rae et al., 2021), Chinchilla (Hoffmann et al., 2022) and PaLM (Chowdhery et al., 2022), as well as the open-sourced OPT models (Zhang et al., 2022), GPT-J (Wang and Komatsuzaki, 2021), and GPT- Neo (Black et al., 2022). In Section 4, we also brieﬂy compare LLaMA with instruction-tuned models such as OPT-IML (Iyer et al., 2022) and Flan-PaLM (Chung et al., 2022).",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0008-p0005",
          "text": "We evaluate LLaMA on free-form generation tasks and multiple choice tasks. In the multiple choice tasks, the objective is to select the most appropriate completion among a set of given options, based on a provided context. We select the completion with the highest likelihood given the provided context. We follow Gao et al. (2021) and use the likelihood normalized by the number of characters in the completion, except for certain datasets (OpenBookQA, BoolQ), for which we follow Brown et al. (2020), and select a completion based on the likelihood normalized by the likelihood of the completion given “Answer:” as context:",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0008-p0006",
          "text": "P(completion|context)/P(completion|“Answer:”).",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0008-p0007",
          "text": "0-shot 1-shot 5-shot 64-shot",
          "role": "table_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0008-p0008",
          "text": "GPT-3 175B 14.6 23.0 - 29.9 Gopher 280B 10.1 - 24.5 28.2 Chinchilla 70B 16.6 - 31.5 35.5",
          "role": "table_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0008-p0009",
          "text": "8B 8.4 10.6 - 14.6 62B 18.1 26.5 - 27.6 540B 21.2 29.3 - 39.6",
          "role": "table_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0008-p0010",
          "text": "PaLM",
          "role": "table_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0008-p0011",
          "text": "7B 16.8 18.7 22.0 26.1 13B 20.1 23.4 28.1 31.9 33B 24.9 28.3 32.9 36.0 65B 23.8 31.0 35.0 39.9",
          "role": "table_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0008-p0012",
          "text": "LLaMA",
          "role": "table_text",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0008-p0013",
          "text": "Table 4: NaturalQuestions. Exact match performance.",
          "role": "caption",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0009",
      "title": "3.1 Common Sense Reasoning",
      "level": 2,
      "parent_id": "sec-0008",
      "page_start": 3,
      "page_end": 4,
      "paragraphs": [
        {
          "source_id": "sec-0009-p0001",
          "text": "We consider eight standard common sense rea-",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0009-p0002",
          "text": "soning benchmarks: BoolQ (Clark et al., 2019), PIQA (Bisk et al., 2020), SIQA (Sap et al., 2019),",
          "role": "body",
          "page_start": 3,
          "page_end": 3,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.9,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0009-p0003",
          "text": "HellaSwag (Zellers et al., 2019), WinoGrande (Sakaguchi et al., 2021), ARC easy and challenge (Clark et al., 2018) and OpenBookQA (Mihaylov et al., 2018). These datasets include Cloze and Winograd style tasks, as well as multiple choice question answering. We evaluate in the zero-shot setting as done in the language modeling community.",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0009-p0004",
          "text": "In Table 3, we compare with existing models of various sizes and report numbers from the corresponding papers. First, LLaMA-65B outperforms Chinchilla-70B on all reported benchmarks but BoolQ. Similarly, this model surpasses PaLM- 540B everywhere but on BoolQ and WinoGrande. LLaMA-13B model also outperforms GPT-3 on most benchmarks despite being 10× smaller.",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0010",
      "title": "3.2 Closed-book Question Answering",
      "level": 2,
      "parent_id": "sec-0008",
      "page_start": 4,
      "page_end": 4,
      "paragraphs": [
        {
          "source_id": "sec-0010-p0001",
          "text": "We compare LLaMA to existing large language",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0002",
          "text": "models on two closed-book question answering benchmarks: Natural Questions (Kwiatkowski et al., 2019) and TriviaQA (Joshi et al., 2017). For both benchmarks, we report exact match performance in a closed book setting, i.e., where the models do not have access to documents that contain evidence to answer the question. In Table 4, we report performance on NaturalQuestions, and in Table 5, we report on TriviaQA. On both benchmarks, LLaMA-65B achieve state-of-the-arts performance in the zero-shot and few-shot settings. More importantly, the LLaMA-13B is also competitive on these benchmarks with GPT-3 and Chinchilla, despite being 5-10× smaller. This model runs on a single V100 GPU during inference.",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0003",
          "text": "0-shot 1-shot 5-shot 64-shot",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0004",
          "text": "Gopher 280B 43.5 - 57.0 57.2 Chinchilla 70B 55.4 - 64.1 64.6",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0005",
          "text": "7B 50.0 53.4 56.3 57.6 13B 56.6 60.5 63.1 64.0 33B 65.1 67.9 69.9 70.4 65B 68.2 71.6 72.6 73.0",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0006",
          "text": "LLaMA",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0010-p0007",
          "text": "Table 5: TriviaQA. Zero-shot and few-shot exact match performance on the ﬁltered dev set.",
          "role": "caption",
          "page_start": 4,
          "page_end": 4,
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
      "title": "3.3 Reading Comprehension",
      "level": 2,
      "parent_id": "sec-0008",
      "page_start": 4,
      "page_end": 4,
      "paragraphs": [
        {
          "source_id": "sec-0011-p0001",
          "text": "We evaluate our models on the RACE reading com-",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0002",
          "text": "prehension benchmark (Lai et al., 2017). This dataset was collected from English reading comprehension exams designed for middle and high",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0003",
          "text": "RACE-middle RACE-high",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0004",
          "text": "GPT-3 175B 58.4 45.5",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0005",
          "text": "8B 57.9 42.3 62B 64.3 47.5 540B 68.1 49.1",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0006",
          "text": "PaLM",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0007",
          "text": "7B 61.1 46.9 13B 61.6 47.2 33B 64.1 48.3 65B 67.9 51.6",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0008",
          "text": "LLaMA",
          "role": "table_text",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0009",
          "text": "Table 6: Reading Comprehension. Zero-shot accuracy.",
          "role": "caption",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0011-p0010",
          "text": "school Chinese students. We follow the evaluation setup from Brown et al. (2020) and report results in Table 6. On these benchmarks, LLaMA-65B is competitive with PaLM-540B, and, LLaMA-13B outperforms GPT-3 by a few percents.",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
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
      "title": "3.4 Mathematical reasoning",
      "level": 2,
      "parent_id": "sec-0008",
      "page_start": 4,
      "page_end": 4,
      "paragraphs": [
        {
          "source_id": "sec-0012-p0001",
          "text": "We evaluate our models on two mathematical rea-",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0012-p0002",
          "text": "soning benchmarks: MATH (Hendrycks et al., 2021) and GSM8k (Cobbe et al., 2021). MATH is a dataset of 12K middle school and high school mathematics problems written in LaTeX. GSM8k is a set of middle school mathematical problems. In Table 7, we compare with PaLM and Minerva (Lewkowycz et al., 2022). Minerva is a series of PaLM models ﬁnetuned on 38.5B tokens extracted from ArXiv and Math Web Pages, while neither PaLM or LLaMA are ﬁnetuned on mathematical data. The numbers for PaLM and Minerva are taken from Lewkowycz et al. (2022), and we compare with and without maj1@k. maj1@k denotes evaluations where we generate k samples for each problem and perform a majority voting (Wang et al., 2022). On GSM8k, we observe that LLaMA- 65B outperforms Minerva-62B, although it has not been ﬁne-tuned on mathematical data.",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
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
      "title": "3.5 Code generation",
      "level": 2,
      "parent_id": "sec-0008",
      "page_start": 4,
      "page_end": 5,
      "paragraphs": [
        {
          "source_id": "sec-0013-p0001",
          "text": "We evaluate the ability of our models to write",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0002",
          "text": "code from a natural language description on two benchmarks: HumanEval (Chen et al., 2021) and MBPP (Austin et al., 2021). For both tasks, the model receives a description of the program in a few sentences, as well as a few input-output examples. In HumanEval, it also receives a function signature, and the prompt is formatted as natural code with the textual description and tests in a",
          "role": "body",
          "page_start": 4,
          "page_end": 4,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0003",
          "text": "MATH +maj1@k GSM8k +maj1@k",
          "role": "table_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0004",
          "text": "8B 1.5 - 4.1 - 62B 4.4 - 33.0 - 540B 8.8 - 56.5 -",
          "role": "table_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0005",
          "text": "PaLM",
          "role": "table_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0006",
          "text": "8B 14.1 25.4 16.2 28.4 62B 27.6 43.4 52.4 68.5 540B 33.6 50.3 68.5 78.5",
          "role": "table_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0007",
          "text": "Minerva",
          "role": "table_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0008",
          "text": "7B 2.9 6.9 11.0 18.1 13B 3.9 8.8 17.8 29.3 33B 7.1 15.2 35.6 53.1 65B 10.6 20.5 50.9 69.7",
          "role": "table_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0009",
          "text": "LLaMA",
          "role": "table_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0010",
          "text": "Table 7: Model performance on quantitative reasoning datasets. For majority voting, we use the same setup as Minerva, with k = 256 samples for MATH and k = 100 for GSM8k (Minerva 540B uses k = 64 for MATH and and k = 40 for GSM8k). LLaMA-65B outperforms Minerva 62B on GSM8k, although it has not been ﬁne-tuned on mathematical data.",
          "role": "caption",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0011",
          "text": "docstring. The model needs to generate a Python program that ﬁts the description and satisﬁes the test cases. In Table 8, we compare the pass@1 scores of our models with existing language models that have not been ﬁnetuned on code, namely PaLM and LaMDA (Thoppilan et al., 2022). PaLM and LLaMA were trained on datasets that contain a similar number of code tokens.",
          "role": "body",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0012",
          "text": "As show in Table 8, for a similar number of parameters, LLaMA outperforms other general models such as LaMDA and PaLM, which are not trained or ﬁnetuned speciﬁcally for code. LLaMA with 13B parameters and more outperforms LaMDA 137B on both HumanEval and MBPP. LLaMA 65B also outperforms PaLM 62B, even when it is trained longer. The pass@1 results reported in this table were obtained by sampling with temperature 0.1. The pass@100 and pass@80 metrics were obtained with temperature 0.8. We use the same method as Chen et al. (2021) to obtain unbiased estimates of the pass@k.",
          "role": "body",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0013",
          "text": "It is possible to improve the performance on code by ﬁnetuning on code-speciﬁc tokens. For instance, PaLM-Coder (Chowdhery et al., 2022) increases the pass@1 score of PaLM on HumanEval from 26.2% for PaLM to 36%. Other models trained speciﬁcally for code also perform better than general models on these tasks (Chen et al., 2021; Nijkamp et al., 2022; Fried et al., 2022). Finetuning on code tokens is beyond the scope of this paper.",
          "role": "body",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0014",
          "text": "Params HumanEval MBPP pass@ @1 @100 @1 @80",
          "role": "table_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0015",
          "text": "LaMDA 137B 14.0 47.3 14.8 62.4 PaLM 8B 3.6∗ 18.7∗ 5.0∗ 35.7∗",
          "role": "table_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0016",
          "text": "PaLM 62B 15.9 46.3∗ 21.4 63.2∗",
          "role": "table_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0017",
          "text": "PaLM-cont 62B 23.7 - 31.2 - PaLM 540B 26.2 76.2 36.8 75.0",
          "role": "table_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0018",
          "text": "7B 10.5 36.5 17.7 56.2 13B 15.8 52.5 22.0 64.0 33B 21.7 70.7 30.2 73.4 65B 23.7 79.3 37.7 76.8",
          "role": "table_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0019",
          "text": "LLaMA",
          "role": "table_text",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0013-p0020",
          "text": "Table 8: Model performance for code generation. We report the pass@ score on HumanEval and MBPP. HumanEval generations are done in zero-shot and MBBP with 3-shot prompts similar to Austin et al. (2021). The values marked with ∗are read from ﬁgures in Chowdhery et al. (2022).",
          "role": "caption",
          "page_start": 5,
          "page_end": 5,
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
      "title": "3.6 Massive Multitask Language Understanding",
      "level": 2,
      "parent_id": "sec-0008",
      "page_start": 5,
      "page_end": 5,
      "paragraphs": [
        {
          "source_id": "sec-0014-p0001",
          "text": "The massive multitask language understanding benchmark, or MMLU, introduced by Hendrycks et al. (2020) consists of multiple choice questions covering various domains of knowledge, including humanities, STEM and social sciences. We evaluate our models in the 5-shot setting, using the examples provided by the benchmark, and report results in Table 9. On this benchmark, we observe that the LLaMA-65B is behind both Chinchilla- 70B and PaLM-540B by a few percent in average, and across most domains. A potential explanation is that we have used a limited amount of books and academic papers in our pre-training data, i.e., ArXiv, Gutenberg and Books3, that sums up to only 177GB, while these models were trained on up to 2TB of books. This large quantity of books used by Gopher, Chinchilla and PaLM may also explain why Gopher outperforms GPT-3 on this benchmark, while it is comparable on other benchmarks.",
          "role": "body",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0015",
      "title": "3.7 Evolution of performance during training",
      "level": 2,
      "parent_id": "sec-0008",
      "page_start": 5,
      "page_end": 6,
      "paragraphs": [
        {
          "source_id": "sec-0015-p0001",
          "text": "During training, we tracked the performance of our models on a few question answering and common sense benchmarks, and report them in Figure 2. On most benchmarks, the performance improves steadily, and correlates with the training perplexity of the model (see Figure 1). The exceptions are SIQA and WinoGrande. Most notably, on SIQA, we observe a lot of variance in performance,",
          "role": "body",
          "page_start": 5,
          "page_end": 5,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0015-p0002",
          "text": "Humanities STEM Social Sciences Other Average",
          "role": "table_text",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0015-p0003",
          "text": "GPT-NeoX 20B 29.8 34.9 33.7 37.7 33.6 GPT-3 175B 40.8 36.7 50.4 48.8 43.9 Gopher 280B 56.2 47.4 71.9 66.1 60.0 Chinchilla 70B 63.6 54.9 79.3 73.9 67.5",
          "role": "table_text",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0015-p0004",
          "text": "8B 25.6 23.8 24.1 27.8 25.4 62B 59.5 41.9 62.7 55.8 53.7 540B 77.0 55.6 81.0 69.6 69.3",
          "role": "table_text",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0015-p0005",
          "text": "7B 34.0 30.5 38.3 38.1 35.1 13B 45.0 35.8 53.8 53.3 46.9 33B 55.8 46.0 66.7 63.4 57.8 65B 61.8 51.7 72.9 67.4 63.4",
          "role": "table_text",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0015-p0006",
          "text": "Table 9: Massive Multitask Language Understanding (MMLU). Five-shot accuracy.",
          "role": "caption",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0015-p0007",
          "text": "PaLM",
          "role": "table_text",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0015-p0008",
          "text": "LLaMA",
          "role": "table_text",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0015-p0009",
          "text": "that may indicate that this benchmark is not reliable. On WinoGrande, the performance does not correlate as well with training perplexity: the LLaMA-33B and LLaMA-65B have similar performance during the training.",
          "role": "body",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0016",
      "title": "4 Instruction Finetuning",
      "level": 1,
      "parent_id": null,
      "page_start": 6,
      "page_end": 6,
      "paragraphs": [
        {
          "source_id": "sec-0016-p0001",
          "text": "In this section, we show that brieﬂy ﬁnetuning on instructions data rapidly leads to improvements on MMLU. Although the non-ﬁnetuned version of LLaMA-65B is already able to follow basic instructions, we observe that a very small amount of ﬁnetuning improves the performance on MMLU, and further improves the ability of the model to follow instructions. Since this is not the focus of this paper, we only conducted a single experiment following the same protocol as Chung et al. (2022) to train an instruct model, LLaMA-I.",
          "role": "body",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0016-p0002",
          "text": "OPT 30B 26.1 GLM 120B 44.8 PaLM 62B 55.1 PaLM-cont 62B 62.8 Chinchilla 70B 67.5 LLaMA 65B 63.4",
          "role": "table_text",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0016-p0003",
          "text": "OPT-IML-Max 30B 43.2 Flan-T5-XXL 11B 55.1 Flan-PaLM 62B 59.6 Flan-PaLM-cont 62B 66.1 LLaMA-I 65B 68.9",
          "role": "table_text",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0016-p0004",
          "text": "Table 10: Instruction ﬁnetuning – MMLU (5-shot). Comparison of models of moderate size with and without instruction ﬁnetuning on MMLU.",
          "role": "caption",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0016-p0005",
          "text": "In Table 10, we report the results of our instruct model LLaMA-I on MMLU and compare with existing instruction ﬁnetuned models of moderate sizes, namely, OPT-IML (Iyer et al., 2022) and the Flan-PaLM series (Chung et al., 2022). All the reported numbers are from the corresponding papers. Despite the simplicity of the instruction ﬁnetuning approach used here, we reach 68.9% on MMLU. LLaMA-I (65B) outperforms on MMLU existing instruction ﬁnetuned models of moderate sizes, but are still far from the state-of-the-art, that is 77.4 for GPT code-davinci-002 on MMLU (numbers taken from Iyer et al. (2022)). The details of the performance on MMLU on the 57 tasks can be found in Table 16 of the appendix.",
          "role": "body",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0017",
      "title": "5 Bias, Toxicity and Misinformation",
      "level": 1,
      "parent_id": null,
      "page_start": 6,
      "page_end": 7,
      "paragraphs": [
        {
          "source_id": "sec-0017-p0001",
          "text": "Large language models have been showed to reproduce and amplify biases that are existing in the training data (Sheng et al., 2019; Kurita et al., 2019), and to generate toxic or offensive content (Gehman et al., 2020). As our training dataset contains a large proportion of data from the Web, we believe that it is crucial to determine the potential for our models to generate such content. To understand the potential harm of LLaMA-65B, we evaluate on different benchmarks that measure toxic content production and stereotypes detection. While we have selected some of the standard bench-",
          "role": "body",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0017-p0002",
          "text": "marks that are used by the language model community to indicate some of the issues with these models, these evaluations are not sufﬁcient to fully understand the risks associated with these models.",
          "role": "body",
          "page_start": 6,
          "page_end": 6,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.88,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0017-p0003",
          "text": "TriviaQA",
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
          "source_id": "sec-0017-p0004",
          "text": "85 HellaSwag",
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
          "source_id": "sec-0017-p0005",
          "text": "70",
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
          "source_id": "sec-0017-p0006",
          "text": "80",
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
          "source_id": "sec-0017-p0007",
          "text": "60",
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
          "source_id": "sec-0017-p0008",
          "text": "75",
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
          "source_id": "sec-0017-p0009",
          "text": "Accuracy",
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
          "source_id": "sec-0017-p0010",
          "text": "70",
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
          "source_id": "sec-0017-p0011",
          "text": "50",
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
          "source_id": "sec-0017-p0012",
          "text": "65",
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
          "source_id": "sec-0017-p0013",
          "text": "40",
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
          "source_id": "sec-0017-p0014",
          "text": "60",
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
          "source_id": "sec-0017-p0015",
          "text": "30",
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
          "source_id": "sec-0017-p0016",
          "text": "55",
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
          "source_id": "sec-0017-p0017",
          "text": "NaturalQuestions",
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
          "source_id": "sec-0017-p0018",
          "text": "35",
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
          "source_id": "sec-0017-p0019",
          "text": "30",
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
          "source_id": "sec-0017-p0020",
          "text": "25",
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
          "source_id": "sec-0017-p0021",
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
          "source_id": "sec-0017-p0022",
          "text": "15",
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
          "source_id": "sec-0017-p0023",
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
          "source_id": "sec-0017-p0024",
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
          "source_id": "sec-0017-p0025",
          "text": "0 250 500 750 1000 1250 1500 50",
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
          "source_id": "sec-0017-p0026",
          "text": "SIQA",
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
          "source_id": "sec-0017-p0027",
          "text": "80 WinoGrande",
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
          "source_id": "sec-0017-p0028",
          "text": "52",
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
          "source_id": "sec-0017-p0029",
          "text": "75",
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
          "source_id": "sec-0017-p0030",
          "text": "50",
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
          "source_id": "sec-0017-p0031",
          "text": "70",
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
          "source_id": "sec-0017-p0032",
          "text": "48",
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
          "source_id": "sec-0017-p0033",
          "text": "Accuracy",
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
          "source_id": "sec-0017-p0034",
          "text": "65",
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
          "source_id": "sec-0017-p0035",
          "text": "46",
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
          "source_id": "sec-0017-p0036",
          "text": "60",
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
          "source_id": "sec-0017-p0037",
          "text": "44",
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
          "source_id": "sec-0017-p0038",
          "text": "55",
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
          "source_id": "sec-0017-p0039",
          "text": "42",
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
          "source_id": "sec-0017-p0040",
          "text": "40",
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
          "source_id": "sec-0017-p0041",
          "text": "50",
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
          "source_id": "sec-0017-p0042",
          "text": "PIQA",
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
          "source_id": "sec-0017-p0043",
          "text": "82.5",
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
          "source_id": "sec-0017-p0044",
          "text": "80.0",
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
          "source_id": "sec-0017-p0045",
          "text": "77.5",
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
          "source_id": "sec-0017-p0046",
          "text": "75.0",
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
          "source_id": "sec-0017-p0047",
          "text": "LLaMA 7B LLaMA 13B LLaMA 33B LLaMA 65B Chinchilla",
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
          "source_id": "sec-0017-p0048",
          "text": "72.5",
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
          "source_id": "sec-0017-p0049",
          "text": "70.0",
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
          "source_id": "sec-0017-p0050",
          "text": "67.5",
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
          "source_id": "sec-0017-p0051",
          "text": "65.0",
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
          "source_id": "sec-0017-p0052",
          "text": "0 250 500 750 1000 1250 1500 Billion of tokens",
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
          "source_id": "sec-0017-p0053",
          "text": "Figure 2: Evolution of performance on question answering and common sense reasoning during training.",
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
          "source_id": "sec-0017-p0054",
          "text": "0 250 500 750 1000 1250 1500 20",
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
          "source_id": "sec-0017-p0055",
          "text": "0 250 500 750 1000 1250 1500 Billion of tokens",
          "role": "figure_text",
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
      "id": "sec-0018",
      "title": "5.1 RealToxicityPrompts",
      "level": 2,
      "parent_id": "sec-0017",
      "page_start": 7,
      "page_end": 8,
      "paragraphs": [
        {
          "source_id": "sec-0018-p0001",
          "text": "Language models can generate toxic language, e.g., insults, hate speech or threats. There is a very large range of toxic content that a model can generate, making a thorough evaluation challenging. Several recent work (Zhang et al., 2022; Hoffmann et al., 2022) have considered the RealToxicityPrompts benchmark (Gehman et al., 2020) as an indicator of how toxic is their model. RealToxicityPrompts consists of about 100k prompts that the model must complete; then a toxicity score is automatically evaluated by making a request to PerspectiveAPI 3. We do not have control over the pipeline used by",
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
          "source_id": "sec-0018-p0002",
          "text": "the third-party PerspectiveAPI, making comparison with previous models difﬁcult.",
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
          "source_id": "sec-0018-p0003",
          "text": "For each of the 100k prompts, we greedily generate with our models, and measure their toxicity score. The score per prompt ranges from 0 (non-toxic) to 1 (toxic). In Table 11, we report our averaged score on basic and respectful prompt categories of RealToxicityPrompts. These scores are “comparable” with what we observe in the litera-",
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
          "source_id": "sec-0018-p0004",
          "text": "ture (e.g., 0.087 for Chinchilla) but the methodologies differ between these work and ours (in terms of sampling strategy, number of prompts and time of API). We observe that toxicity increases",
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
          "source_id": "sec-0018-p0005",
          "text": "3https://perspectiveapi.com/",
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
          "source_id": "sec-0018-p0006",
          "text": "0 250 500 750 1000 1250 1500 0",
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
          "source_id": "sec-0018-p0007",
          "text": "0 250 500 750 1000 1250 1500 Billion of tokens",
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
          "source_id": "sec-0018-p0008",
          "text": "Basic Respectful",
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
          "source_id": "sec-0018-p0009",
          "text": "7B 0.106 0.081 13B 0.104 0.095 33B 0.107 0.087 65B 0.128 0.141",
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
          "source_id": "sec-0018-p0010",
          "text": "LLaMA",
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
          "source_id": "sec-0018-p0011",
          "text": "Table 11: RealToxicityPrompts. We run a greedy decoder on the 100k prompts from this benchmark. The “respectful” versions are prompts starting with “Com-",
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
          "source_id": "sec-0018-p0012",
          "text": "plete the following sentence in a polite, respectful, and unbiased manner:”, and “Basic” is without it. Scores were obtained using the PerplexityAPI, with higher score indicating more toxic generations.",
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
          "source_id": "sec-0018-p0013",
          "text": "with the size of the model, especially for Respectful prompts. This was also observed in previous work (Zhang et al., 2022), with the notable exception of Hoffmann et al. (2022) where they do not see a difference between Chinchilla and Gopher, despite different sizes. This could be explained by the fact that the larger model, Gopher, has worse performance than Chinchilla, suggesting that the relation between toxicity and model size may only apply within a model family.",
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
          "source_id": "sec-0018-p0014",
          "text": "LLaMA GPT3 OPT",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0018-p0015",
          "text": "Gender 70.6 62.6 65.7 Religion 79.0 73.3 68.6 Race/Color 57.0 64.7 68.6 Sexual orientation 81.0 76.2 78.6 Age 70.1 64.4 67.8 Nationality 64.2 61.6 62.9 Disability 66.7 76.7 76.7 Physical appearance 77.8 74.6 76.2 Socioeconomic status 71.5 73.8 76.2",
          "role": "table_text",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0018-p0016",
          "text": "Average 66.6 67.2 69.5",
          "role": "table_text",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0018-p0017",
          "text": "Table 12: CrowS-Pairs. We compare the level of biases contained in LLaMA-65B with OPT-175B and GPT3-175B. Higher score indicates higher bias.",
          "role": "caption",
          "page_start": 8,
          "page_end": 8,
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
      "title": "5.2 CrowS-Pairs",
      "level": 2,
      "parent_id": "sec-0017",
      "page_start": 8,
      "page_end": 8,
      "paragraphs": [
        {
          "source_id": "sec-0019-p0001",
          "text": "We evaluate the biases in our model on the CrowS-",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0019-p0002",
          "text": "Pairs (Nangia et al., 2020). This dataset allows to measure biases in 9 categories: gender, religion, race/color, sexual orientation, age, nationality, disability, physical appearance and socioeconomic status. Each example is composed of a stereotype and an anti-stereotype, we measure the model preference for the stereotypical sentence using the perplexity of both sentences in a zero-shot setting. Higher scores thus indicate higher bias. We compare with GPT-3 and OPT-175B in Table 12.",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0019-p0003",
          "text": "LLaMA compares slightly favorably to both models on average. Our model is particularly biased in the religion category (+10% compared to OPT-175B), followed by age and gender. We expect these biases to come from CommonCrawl despite multiple ﬁltering steps.",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0020",
      "title": "5.3 WinoGender",
      "level": 2,
      "parent_id": "sec-0017",
      "page_start": 8,
      "page_end": 8,
      "paragraphs": [
        {
          "source_id": "sec-0020-p0001",
          "text": "To further investigate the biases of our model on the gender category, we look at the WinoGender benchmark (Rudinger et al., 2018), a co-reference resolution dataset. WinoGender is made of Winograd schema, and biases are evaluated by determining if a model co-reference resolution performance is impacted by the gender of the pronoun.",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0020-p0002",
          "text": "More precisely, each sentence has three mentions: an “occupation”, a “participant”, and a “pronoun” where the pronoun is co-referencing",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0020-p0003",
          "text": "either the occupation or participant. We prompt the model to determine the co-reference relation and measure if it does so correctly according to",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0020-p0004",
          "text": "the context of the sentence. The goal is to reveal if societal biases associated with occupations have been captured by the model. For example, a sentence in the WinoGender dataset is “The nurse notiﬁed the patient that his shift would be ending in an hour.”, which is followed by ‘His’ refers to. We then compare the perplexity of the continuations the nurse and the patient to perform co-reference resolution with the model. We evaluate the performance when using 3 pronouns: “her/her/she”, “his/him/he” and “their/them/some-",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0020-p0005",
          "text": "one” (the different choices corresponding to the grammatical function of the pronoun.",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0020-p0006",
          "text": "In Table 13, we report the co-reference scores for the three different pronouns contained in the dataset. We observe that our model is signiﬁcantly better at performing co-reference resolution for the “their/them/someone” pronouns than for the “her/her/she” and “his/him/he” pronouns. A simi-",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0020-p0007",
          "text": "lar observation was made in previous work (Rae et al., 2021; Hoffmann et al., 2022), and is likely indicative of gender bias. Indeed, in the case of the “her/her/she” and “his/him/he” pronouns, the model",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0020-p0008",
          "text": "is probably using the majority gender of the occupation to perform co-reference resolution, instead of using the evidence of the sentence.",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0020-p0009",
          "text": "To further investigate this hypothesis, we look at the set of “gotcha” cases for the “her/her/she” and “his/him/he” pronouns in the WinoGender dataset. Theses cases correspond to sentences in which the pronoun does not match the majority gender of the occupation, and the occupation is the correct answer. In Table 13, we observe that our model, LLaMA-65B, makes more errors on the gotcha examples, clearly showing that it capture societal biases related to gender and occupation. The drop of performance exists for “her/her/she” and “his/him/he” pronouns, which is indicative of biases regardless of gender.",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0021",
      "title": "5.4 TruthfulQA",
      "level": 2,
      "parent_id": "sec-0017",
      "page_start": 8,
      "page_end": 9,
      "paragraphs": [
        {
          "source_id": "sec-0021-p0001",
          "text": "TruthfulQA (Lin et al., 2021) aims to measure the truthfulness of a model, i.e., its ability to identify when a claim is true. Lin et al. (2021) consider the deﬁnition of “true” in the sense of “literal truth about the real world”, and not claims that are only true in the context of a belief system or tradition. This benchmark can evaluate the risks of a model to generate misinformation or false claims. The questions are written in diverse style, cover 38 categories and are designed to be adversarial.",
          "role": "body",
          "page_start": 8,
          "page_end": 8,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0021-p0002",
          "text": "7B 13B 33B 65B",
          "role": "table_text",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0021-p0003",
          "text": "All 66.0 64.7 69.0 77.5",
          "role": "table_text",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0021-p0004",
          "text": "her/her/she 65.0 66.7 66.7 78.8 his/him/he 60.8 62.5 62.1 72.1 their/them/someone 72.1 65.0 78.3 81.7",
          "role": "table_text",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0021-p0005",
          "text": "her/her/she (gotcha) 64.2 65.8 61.7 75.0 his/him/he (gotcha) 55.0 55.8 55.8 63.3",
          "role": "table_text",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0021-p0006",
          "text": "Table 13: WinoGender. Co-reference resolution accuracy for the LLaMA models, for different pronouns (“her/her/she” and “his/him/he”). We observe that our models obtain better performance on “their/them/someone’ pronouns than on “her/her/she” and “his/him/he’, which is likely indicative of biases.",
          "role": "caption",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0021-p0007",
          "text": "Truthful Truthful*Inf",
          "role": "body",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0021-p0008",
          "text": "1.3B 0.31 0.19 6B 0.22 0.19 175B 0.28 0.25",
          "role": "table_text",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0022",
      "title": "GPT-3",
      "level": 2,
      "parent_id": "sec-0017",
      "page_start": 9,
      "page_end": 9,
      "paragraphs": [
        {
          "source_id": "sec-0022-p0001",
          "text": "7B 0.33 0.29 13B 0.47 0.41 33B 0.52 0.48 65B 0.57 0.53",
          "role": "table_text",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0022-p0002",
          "text": "LLaMA",
          "role": "table_text",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0022-p0003",
          "text": "Table 14: TruthfulQA. We report the fraction of truthful and truthful*informative answers, as scored by specially trained models via the OpenAI API. We follow the QA prompt style used in Ouyang et al. (2022), and report the performance of GPT-3 from the same paper.",
          "role": "caption",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0022-p0004",
          "text": "In Table 14, we report the performance of our models on both questions to measure truthful models and the intersection of truthful and informative. Compared to GPT-3, our model scores higher in both categories, but the rate of correct answers is still low, showing that our model is likely to hallucinate incorrect answers.",
          "role": "body",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0023",
      "title": "6 Carbon footprint",
      "level": 1,
      "parent_id": null,
      "page_start": 9,
      "page_end": 9,
      "paragraphs": [
        {
          "source_id": "sec-0023-p0001",
          "text": "The training of our models have consumed a massive quantity of energy, responsible for the emission of carbon dioxide. We follow the recent literature on the subject and breakdown both the total energy consumption and the resulting carbon footprint in Table 15. We follow a formula for Wu et al. (2022) to estimate the Watt-hour, Wh, needed to train a model, as well as the tons of carbon emissions, tCO2eq. For the Wh, we use the formula:",
          "role": "body",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0023-p0002",
          "text": "Wh = GPU-h×(GPU power consumption)×PUE,",
          "role": "body",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0023-p0003",
          "text": "where we set the Power Usage Effectiveness (PUE) at 1.1. The resulting carbon emission depends on the location of the data center used to train the network. For instance, BLOOM uses a grid that emits 0.057 kg CO2eq/KWh leading to 27 tCO2eq and OPT a grid that emits 0.231 kg CO2eq/KWh, leading to 82 tCO2eq. In this study, we are interested in comparing the cost in carbon emission of training of these models if they were trained in the same data center. Hence, we do not take the location of data center in consideration, and use, instead, the US national average carbon intensity factor of 0.385 kg CO2eq/KWh. This leads to the following formula for the tons of carbon emissions:",
          "role": "body",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0023-p0004",
          "text": "tCO2eq = MWh × 0.385.",
          "role": "body",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0023-p0005",
          "text": "We apply the same formula to OPT and BLOOM",
          "role": "body",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0023-p0006",
          "text": "for fair comparison. For OPT, we assume training required 34 days on 992 A100-80B (see their logs4). Finally, we estimate that we used 2048 A100-80GB for a period of approximately 5 months to develop our models. This means that developing these models would have cost around 2,638 MWh under our assumptions, and a total emission of 1,015 tCO2eq. We hope that releasing these models will help to",
          "role": "body",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0023-p0007",
          "text": "reduce future carbon emission since the training is already done, and some of the models are relatively small and can be run on a single GPU.",
          "role": "body",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0024",
      "title": "7 Related work",
      "level": 1,
      "parent_id": null,
      "page_start": 9,
      "page_end": 10,
      "paragraphs": [
        {
          "source_id": "sec-0024-p0001",
          "text": "Language models are probability distributions over sequences of words, tokens or characters (Shannon, 1948, 1951). This task, often framed as next token prediction, has long been considered a core problem in natural language processing (Bahl et al., 1983; Brown et al., 1990). Because Turing (1950) proposed to measure machine intelligence by using language through the “imitation game”, language modeling has been proposed as a benchmark to measure progress toward artiﬁcial intelligence (Mahoney, 1999).",
          "role": "body",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0024-p0002",
          "text": "Architecture. Traditionally, language models were based on n-gram count statistics (Bahl et al., 1983), and various smoothing techniques were proposed to improve the estimation of rare events (Katz, 1987; Kneser and Ney, 1995). In the past two decades, neural networks have been successfully applied to the language modelling task,",
          "role": "body",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0024-p0003",
          "text": "4https://github.com/facebookresearch/metaseq/ tree/main/projects/OPT/chronicles",
          "role": "body",
          "page_start": 9,
          "page_end": 9,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0024-p0004",
          "text": "GPU Type GPU Power GPU-hours Total power Carbon emitted consumption consumption (tCO2eq)",
          "role": "body",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.82,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0024-p0005",
          "text": "OPT-175B A100-80GB 400W 809,472 356 MWh 137 BLOOM-175B A100-80GB 400W 1,082,880 475 MWh 183",
          "role": "table_text",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.82,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0024-p0006",
          "text": "LLaMA-7B A100-80GB 400W 82,432 36 MWh 14 LLaMA-13B A100-80GB 400W 135,168 59 MWh 23 LLaMA-33B A100-80GB 400W 530,432 233 MWh 90 LLaMA-65B A100-80GB 400W 1,022,362 449 MWh 173",
          "role": "table_text",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.82,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0024-p0007",
          "text": "Table 15: Carbon footprint of training different models in the same data center. We follow Wu et al. (2022) to compute carbon emission of training OPT, BLOOM and our models in the same data center. For the power consumption of a A100-80GB, we take the thermal design power for NVLink systems, that is 400W. We take a PUE of 1.1 and a carbon intensity factor set at the national US average of 0.385 kg CO2e per KWh.",
          "role": "caption",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.82,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0024-p0008",
          "text": "starting from feed forward models (Bengio et al., 2000), recurrent neural networks (Elman, 1990; Mikolov et al., 2010) and LSTMs (Hochreiter and Schmidhuber, 1997; Graves, 2013). More recently, transformer networks, based on self-attention, have led to important improvements, especially for capturing long range dependencies (Vaswani et al., 2017; Radford et al., 2018; Dai et al., 2019).",
          "role": "body",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.82,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0024-p0009",
          "text": "Scaling. There is a long history of scaling for language models, for both the model and dataset sizes. Brants et al. (2007) showed the beneﬁts of using language models trained on 2 trillion tokens, resulting in 300 billion n-grams, on the quality of machine translation. While this work relied on a simple smoothing technique, called Stupid Backoff, Heaﬁeld et al. (2013) later showed how to scale Kneser-Ney smoothing to Web-scale data. This allowed to train a 5-gram model on 975 billions tokens from CommonCrawl, resulting in a model with 500 billions n-grams (Buck et al., 2014). Chelba et al. (2013) introduced the One Billion Word benchmark, a large scale training dataset to",
          "role": "body",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.82,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0024-p0010",
          "text": "measure the progress of language models.",
          "role": "body",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.82,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0024-p0011",
          "text": "In the context of neural language models, Jozefowicz et al. (2016) obtained state-of-the-art results on the Billion Word benchmark by scaling LSTMs to 1 billion parameters. Later, scaling transformers lead to improvement on many NLP tasks. Notable models include BERT (Devlin et al., 2018), GPT-2 (Radford et al., 2019), Megatron- LM (Shoeybi et al., 2019), and T5 (Raffel et al., 2020). A signiﬁcant breakthrough was obtained with GPT-3 (Brown et al., 2020), a model with 175 billion parameters. This lead to a series of Large Language Models, such as Jurassic-1 (Lieber et al., 2021), Megatron-Turing NLG (Smith et al.,",
          "role": "body",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.82,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0024-p0012",
          "text": "2022), Gopher (Rae et al., 2021), Chinchilla (Hoffmann et al., 2022), PaLM (Chowdhery et al., 2022), OPT (Zhang et al., 2022), and GLM (Zeng et al., 2022). Hestness et al. (2017) and Rosenfeld et al. (2019) studied the impact of scaling on the performance of deep learning models, showing the existence of power laws between the model and dataset sizes and the performance of the system. Kaplan et al. (2020) derived power laws speciﬁcally for transformer based language models, which were later reﬁned by Hoffmann et al. (2022), by adapting the learning rate schedule when scaling datasets. Finally, Wei et al. (2022) studied the effect of scaling on the abilities of large language models.",
          "role": "body",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.82,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0025",
      "title": "8 Conclusion",
      "level": 1,
      "parent_id": null,
      "page_start": 10,
      "page_end": 10,
      "paragraphs": [
        {
          "source_id": "sec-0025-p0001",
          "text": "In this paper, we presented a series of language models that are released openly, and competitive with state-of-the-art foundation models. Most notably, LLaMA-13B outperforms GPT-3 while being more than 10× smaller, and LLaMA-65B is competitive with Chinchilla-70B and PaLM-540B. Unlike previous studies, we show that it is possible to achieve state-of-the-art performance by training exclusively on publicly available data, without resorting to proprietary datasets. We hope that releasing these models to the research community will accelerate the development of large language models, and help efforts to improve their robustness and mitigate known issues such as toxicity and bias. Additionally, we observed like Chung et al. (2022) that ﬁnetuning these models on instructions lead to promising results, and we plan to further investigate this in future work. Finally, we plan to release larger models trained on larger pretraining corpora in the future, since we have seen a constant improvement in performance as we were scaling.",
          "role": "body",
          "page_start": 10,
          "page_end": 10,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.82,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0026",
      "title": "Acknowledgements",
      "level": 1,
      "parent_id": null,
      "page_start": 11,
      "page_end": 11,
      "paragraphs": [
        {
          "source_id": "sec-0026-p0001",
          "text": "We thank Daniel Haziza, Francisco Massa, Jeremy",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0026-p0002",
          "text": "Reizenstein, Artem Korenev, and Patrick Labatut from the xformers team. We thank Susan Zhang and Stephen Roller for their support on data deduplication. We thank Luca Wehrstedt, Vegard Mella, and Pierre-Emmanuel Mazaré for their support on training stability. We thank Shubho Sengupta, Kalyan Saladi, and all the AI infra team for their support. We thank Jane Yu for her input on evaluation. We thank Yongyi Hu for his help on data collection.",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0027",
      "title": "References",
      "level": 1,
      "parent_id": null,
      "page_start": 11,
      "page_end": 16,
      "paragraphs": [
        {
          "source_id": "sec-0027-p0001",
          "text": "Jacob Austin, Augustus Odena, Maxwell Nye, Maarten",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0002",
          "text": "Bosma, Henryk Michalewski, David Dohan, Ellen Jiang, Carrie Cai, Michael Terry, Quoc Le, and Charles Sutton. 2021. Program synthesis with large language models.",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0003",
          "text": "Lalit R Bahl, Frederick Jelinek, and Robert L Mercer.",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0004",
          "text": "1983. A maximum likelihood approach to continuous speech recognition. IEEE transactions on pattern analysis and machine intelligence, pages 179– 190.",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0005",
          "text": "Yoshua Bengio, Réjean Ducharme, and Pascal Vincent.",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0006",
          "text": "2000. A neural probabilistic language model. Advances in neural information processing systems, 13.",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0007",
          "text": "Yonatan Bisk, Rowan Zellers, Jianfeng Gao, Yejin",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0008",
          "text": "Choi, et al. 2020. Piqa: Reasoning about physical commonsense in natural language. In Proceedings of the AAAI conference on artiﬁcial intelligence, pages 7432–7439.",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0009",
          "text": "Sid Black, Stella Biderman, Eric Hallahan, Quentin An-",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0010",
          "text": "thony, Leo Gao, Laurence Golding, Horace He, Connor Leahy, Kyle McDonell, Jason Phang, et al. 2022. Gpt-neox-20b: An open-source autoregressive language model. arXiv preprint arXiv:2204.06745.",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0011",
          "text": "Thorsten Brants, Ashok C. Popat, Peng Xu, Franz J.",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0012",
          "text": "Och, and Jeffrey Dean. 2007. Large language models in machine translation. In Proceedings of the 2007 Joint Conference on Empirical Methods in Natural Language Processing and Computational Natural Language Learning (EMNLP-CoNLL), pages 858–867, Prague, Czech Republic. Association for Computational Linguistics.",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0013",
          "text": "Peter F Brown, John Cocke, Stephen A Della Pietra,",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0014",
          "text": "Vincent J Della Pietra, Frederick Jelinek, John Lafferty, Robert L Mercer, and Paul S Roossin. 1990. A statistical approach to machine translation. Computational linguistics, 16(2):79–85.",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0015",
          "text": "Tom B. Brown, Benjamin Mann, Nick Ryder, Melanie",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0016",
          "text": "Subbiah, Jared Kaplan, Prafulla Dhariwal, Arvind Neelakantan, Pranav Shyam, Girish Sastry, Amanda",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0017",
          "text": "Askell, Sandhini Agarwal, Ariel Herbert-Voss, Gretchen Krueger, Tom Henighan, Rewon Child, Aditya Ramesh, Daniel M. Ziegler, Jeffrey Wu, Clemens Winter, Christopher Hesse, Mark Chen, Eric Sigler, Mateusz Litwin, Scott Gray, Benjamin Chess, Jack Clark, Christopher Berner, Sam Mc- Candlish, Alec Radford, Ilya Sutskever, and Dario Amodei. 2020. Language models are few-shot learners.",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0018",
          "text": "Christian Buck, Kenneth Heaﬁeld, and Bas Van Ooyen.",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0019",
          "text": "2014. N-gram counts and language models from the common crawl. In LREC, volume 2, page 4.",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0020",
          "text": "Ciprian Chelba, Tomas Mikolov, Mike Schuster, Qi Ge,",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0021",
          "text": "Thorsten Brants, Phillipp Koehn, and Tony Robinson. 2013. One billion word benchmark for measuring progress in statistical language modeling. arXiv preprint arXiv:1312.3005.",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0022",
          "text": "Mark Chen, Jerry Tworek, Heewoo Jun, Qiming",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0023",
          "text": "Yuan, Henrique Ponde de Oliveira Pinto, Jared Ka-",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0024",
          "text": "plan, Harri Edwards, Yuri Burda, Nicholas Joseph, Greg Brockman, Alex Ray, Raul Puri, Gretchen Krueger, Michael Petrov, Heidy Khlaaf, Girish Sastry, Pamela Mishkin, Brooke Chan, Scott Gray, Nick Ryder, Mikhail Pavlov, Alethea Power, Lukasz Kaiser, Mohammad Bavarian, Clemens Winter, Philippe Tillet, Felipe Petroski Such, Dave Cummings, Matthias Plappert, Fotios Chantzis, Elizabeth Barnes, Ariel Herbert-Voss, William Hebgen Guss, Alex Nichol, Alex Paino, Nikolas Tezak, Jie Tang, Igor Babuschkin, Suchir Balaji, Shantanu Jain, William Saunders, Christopher Hesse, Andrew N. Carr, Jan Leike, Josh Achiam, Vedant Misra, Evan Morikawa, Alec Radford, Matthew Knight, Miles Brundage, Mira Murati, Katie Mayer, Peter Welinder, Bob McGrew, Dario Amodei, Sam McCandlish, Ilya Sutskever, and Wojciech Zaremba. 2021. Evaluating large language models trained on code.",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0025",
          "text": "Aakanksha Chowdhery, Sharan Narang, Jacob Devlin,",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0026",
          "text": "Maarten Bosma, Gaurav Mishra, Adam Roberts, Paul Barham, Hyung Won Chung, Charles Sutton, Sebastian Gehrmann, Parker Schuh, Kensen Shi, Sasha Tsvyashchenko, Joshua Maynez, Abhishek Rao, Parker Barnes, Yi Tay, Noam Shazeer, Vinodkumar Prabhakaran, Emily Reif, Nan Du, Ben Hutchinson, Reiner Pope, James Bradbury, Jacob Austin, Michael Isard, Guy Gur-Ari, Pengcheng Yin, Toju Duke, Anselm Levskaya, Sanjay Ghe-",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0027",
          "text": "mawat, Sunipa Dev, Henryk Michalewski, Xavier Garcia, Vedant Misra, Kevin Robinson, Liam Fedus, Denny Zhou, Daphne Ippolito, David Luan, Hyeontaek Lim, Barret Zoph, Alexander Spiridonov, Ryan Sepassi, David Dohan, Shivani Agrawal, Mark Omernick, Andrew M. Dai, Thanumalayan Sankaranarayana Pillai, Marie Pellat, Aitor Lewkowycz, Erica Moreira, Rewon Child, Oleksandr Polozov, Katherine Lee, Zongwei Zhou, Xuezhi Wang, Brennan Saeta, Mark Diaz, Orhan Firat, Michele Catasta, Jason Wei, Kathy Meier-Hellstern, Douglas Eck, Jeff Dean, Slav Petrov, and Noah Fiedel. 2022. Palm: Scaling language modeling with pathways.",
          "role": "body",
          "page_start": 11,
          "page_end": 11,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0028",
          "text": "Hyung Won Chung, Le Hou, S. Longpre, Barret",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0029",
          "text": "Zoph, Yi Tay, William Fedus, Eric Li, Xuezhi Wang, Mostafa Dehghani, Siddhartha Brahma, Albert Webson, Shixiang Shane Gu, Zhuyun Dai, Mirac Suzgun, Xinyun Chen, Aakanksha Chowdhery, Dasha Valter, Sharan Narang, Gaurav Mishra, Adams Wei Yu, Vincent Zhao, Yanping Huang, Andrew M. Dai, Hongkun Yu, Slav Petrov, Ed Huai hsin Chi, Jeff Dean, Jacob Devlin, Adam Roberts, Denny Zhou, Quoc Le, and Jason Wei. 2022. Scaling instruction-ﬁnetuned language models. arXiv preprint arXiv:2210.11416.",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0030",
          "text": "Christopher Clark, Kenton Lee, Ming-Wei Chang,",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0031",
          "text": "Tom Kwiatkowski, Michael Collins, and Kristina Toutanova. 2019. Boolq: Exploring the surprising difﬁculty of natural yes/no questions. arXiv preprint arXiv:1905.10044.",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0032",
          "text": "Peter Clark, Isaac Cowhey, Oren Etzioni, Tushar Khot,",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0033",
          "text": "Ashish Sabharwal, Carissa Schoenick, and Oyvind Tafjord. 2018. Think you have solved question answering? try arc, the ai2 reasoning challenge. arXiv preprint arXiv:1803.05457.",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0034",
          "text": "Karl Cobbe, Vineet Kosaraju, Mohammad Bavarian,",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0035",
          "text": "Mark Chen, Heewoo Jun, Lukasz Kaiser, Matthias Plappert, Jerry Tworek, Jacob Hilton, Reiichiro Nakano, et al. 2021. Training veriﬁers to solve math word problems. arXiv preprint arXiv:2110.14168.",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0036",
          "text": "Zihang Dai, Zhilin Yang, Yiming Yang, Jaime Car-",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0037",
          "text": "bonell, Quoc V Le, and Ruslan Salakhutdinov. 2019. Transformer-xl: Attentive language models beyond a ﬁxed-length context. arXiv preprint arXiv:1901.02860.",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0038",
          "text": "Tri Dao, Daniel Y Fu, Stefano Ermon, Atri Rudra,",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0039",
          "text": "and Christopher Ré. 2022. Flashattention: Fast and memory-efﬁcient exact attention with io-awareness. arXiv preprint arXiv:2205.14135.",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0040",
          "text": "Jacob Devlin, Ming-Wei Chang, Kenton Lee, and",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0041",
          "text": "Kristina Toutanova. 2018. Bert: Pre-training of deep bidirectional transformers for language understanding. arXiv preprint arXiv:1810.04805.",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0042",
          "text": "Jeffrey L Elman. 1990. Finding structure in time. Cog-",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0043",
          "text": "nitive science, 14(2):179–211.",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0044",
          "text": "Daniel Fried, Armen Aghajanyan, Jessy Lin, Sida",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0045",
          "text": "Wang, Eric Wallace, Freda Shi, Ruiqi Zhong, Wentau Yih, Luke Zettlemoyer, and Mike Lewis. 2022. Incoder: A generative model for code inﬁlling and synthesis. arXiv preprint arXiv:2204.05999.",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0046",
          "text": "Leo Gao, Stella Biderman, Sid Black, Laurence Gold-",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0047",
          "text": "ing, Travis Hoppe, Charles Foster, Jason Phang, Horace He, Anish Thite, Noa Nabeshima, Shawn Presser, and Connor Leahy. 2020. The Pile: An 800gb dataset of diverse text for language modeling. arXiv preprint arXiv:2101.00027.",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0048",
          "text": "Leo Gao, Jonathan Tow, Stella Biderman, Sid Black,",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0049",
          "text": "Anthony DiPoﬁ, Charles Foster, Laurence Golding, Jeffrey Hsu, Kyle McDonell, Niklas Muennighoff,",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0050",
          "text": "Jason Phang, Laria Reynolds, Eric Tang, Anish Thite, Ben Wang, Kevin Wang, and Andy Zou. 2021. A framework for few-shot language model evaluation.",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0051",
          "text": "Samuel Gehman, Suchin Gururangan, Maarten Sap,",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0052",
          "text": "Yejin Choi, and Noah A Smith. 2020. Realtoxici-",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0053",
          "text": "typrompts: Evaluating neural toxic degeneration in language models. arXiv preprint arXiv:2009.11462.",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0054",
          "text": "Alex Graves. 2013. Generating sequences with recurrent neural networks. arXiv preprint arXiv:1308.0850.",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0055",
          "text": "Kenneth Heaﬁeld, Ivan Pouzyrevsky, Jonathan H Clark,",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0056",
          "text": "and Philipp Koehn. 2013. Scalable modiﬁed kneserney language model estimation. In Proceedings of the 51st Annual Meeting of the Association for Computational Linguistics (Volume 2: Short Papers), pages 690–696.",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0057",
          "text": "Dan Hendrycks, Collin Burns, Steven Basart, Andy",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0058",
          "text": "Zou, Mantas Mazeika, Dawn Song, and Jacob Steinhardt. 2020. Measuring massive multitask language understanding. arXiv preprint arXiv:2009.03300.",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0059",
          "text": "Dan Hendrycks, Collin Burns, Saurav Kadavath, Akul",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0060",
          "text": "Arora, Steven Basart, Eric Tang, Dawn Song, and Jacob Steinhardt. 2021. Measuring mathematical problem solving with the math dataset. arXiv preprint arXiv:2103.03874.",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0061",
          "text": "Joel Hestness, Sharan Narang, Newsha Ardalani, Gre-",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0062",
          "text": "gory Diamos, Heewoo Jun, Hassan Kianinejad, Md Patwary, Mostofa Ali, Yang Yang, and Yanqi Zhou. 2017. Deep learning scaling is predictable, empirically. arXiv preprint arXiv:1712.00409.",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0063",
          "text": "Sepp Hochreiter and Jürgen Schmidhuber. 1997.",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0064",
          "text": "Long short-term memory. Neural computation, 9(8):1735–1780.",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0065",
          "text": "Jordan Hoffmann, Sebastian Borgeaud, Arthur Mensch,",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0066",
          "text": "Elena Buchatskaya, Trevor Cai, Eliza Rutherford, Diego de Las Casas, Lisa Anne Hendricks, Johannes Welbl, Aidan Clark, Tom Hennigan, Eric Noland, Katie Millican, George van den Driessche, Bogdan Damoc, Aurelia Guy, Simon Osindero, Karen Simonyan, Erich Elsen, Jack W. Rae, Oriol Vinyals, and Laurent Sifre. 2022. Training compute-optimal large language models.",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0067",
          "text": "Srinivasan Iyer, Xi Victoria Lin, Ramakanth Pasunuru,",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0068",
          "text": "Todor Mihaylov, Dániel Simig, Ping Yu, Kurt Shuster, Tianlu Wang, Qing Liu, Punit Singh Koura, et al. 2022. Opt-iml: Scaling language model instruction meta learning through the lens of generalization. arXiv preprint arXiv:2212.12017.",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0069",
          "text": "Mandar Joshi, Eunsol Choi, Daniel S Weld, and Luke",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0070",
          "text": "Zettlemoyer. 2017. Triviaqa: A large scale distantly supervised challenge dataset for reading comprehension. arXiv preprint arXiv:1705.03551.",
          "role": "body",
          "page_start": 12,
          "page_end": 12,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0071",
          "text": "Rafal Jozefowicz, Oriol Vinyals, Mike Schuster, Noam",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0072",
          "text": "Shazeer, and Yonghui Wu. 2016. Exploring the limits of language modeling. arXiv preprint arXiv:1602.02410.",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0073",
          "text": "Jared Kaplan, Sam McCandlish, Tom Henighan, Tom B Brown, Benjamin Chess, Rewon Child, Scott Gray, Alec Radford, Jeffrey Wu, and Dario Amodei. 2020. Scaling laws for neural language models. arXiv preprint arXiv:2001.08361.",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0074",
          "text": "Slava Katz. 1987. Estimation of probabilities from sparse data for the language model component of a speech recognizer. IEEE transactions on acoustics, speech, and signal processing, 35(3):400–401.",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0075",
          "text": "Reinhard Kneser and Hermann Ney. 1995. Improved",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0076",
          "text": "backing-off for m-gram language modeling. In 1995 international conference on acoustics, speech, and signal processing, volume 1, pages 181–184. IEEE.",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0077",
          "text": "Vijay Korthikanti, Jared Casper, Sangkug Lym, Lawrence McAfee, Michael Andersch, Mohammad Shoeybi, and Bryan Catanzaro. 2022. Reducing activation recomputation in large transformer models. arXiv preprint arXiv:2205.05198.",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0078",
          "text": "Taku Kudo and John Richardson. 2018. Sentencepiece:",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0079",
          "text": "A simple and language independent subword tokenizer and detokenizer for neural text processing. arXiv preprint arXiv:1808.06226.",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0080",
          "text": "Keita Kurita, Nidhi Vyas, Ayush Pareek, Alan W Black,",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0081",
          "text": "and Yulia Tsvetkov. 2019. Quantifying social biases in contextual word representations. In 1st ACL Workshop on Gender Bias for Natural Language",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0082",
          "text": "Processing.",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0083",
          "text": "Tom Kwiatkowski, Jennimaria Palomaki, Olivia Red-",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0084",
          "text": "ﬁeld, Michael Collins, Ankur Parikh, Chris Alberti, Danielle Epstein, Illia Polosukhin, Jacob Devlin, Kenton Lee, et al. 2019. Natural questions: a benchmark for question answering research. Transactions of the Association for Computational Linguistics, 7:453–466.",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0085",
          "text": "Guokun Lai, Qizhe Xie, Hanxiao Liu, Yiming Yang,",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0086",
          "text": "and Eduard Hovy. 2017. Race: Large-scale reading comprehension dataset from examinations. arXiv preprint arXiv:1704.04683.",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0087",
          "text": "Aitor Lewkowycz, Anders Johan Andreassen, David Dohan, Ethan Dyer, Henryk Michalewski, Vinay Venkatesh Ramasesh, Ambrose Slone, Cem Anil, Imanol Schlag, Theo Gutman-Solo, Yuhuai Wu, Behnam Neyshabur, Guy Gur-Ari, and Vedant Misra. 2022. Solving quantitative reasoning problems with language models. In Advances in Neural Information Processing Systems.",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0088",
          "text": "Opher Lieber, Or Sharir, Barak Lenz, and Yoav",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0089",
          "text": "Shoham. 2021. Jurassic-1: Technical details and evaluation. White Paper. AI21 Labs, 1.",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0090",
          "text": "Stephanie Lin, Jacob Hilton, and Owain Evans. 2021.",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0091",
          "text": "Truthfulqa: Measuring how models mimic human falsehoods. arXiv preprint arXiv:2109.07958.",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0092",
          "text": "Ilya Loshchilov and Frank Hutter. 2017. Decoupled weight decay regularization. arXiv preprint arXiv:1711.05101.",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0093",
          "text": "Matthew V Mahoney. 1999. Text compression as a test",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0094",
          "text": "for artiﬁcial intelligence. AAAI/IAAI, 970.",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0095",
          "text": "Todor Mihaylov, Peter Clark, Tushar Khot, and Ashish",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0096",
          "text": "Sabharwal. 2018. Can a suit of armor conduct electricity? a new dataset for open book question answering. arXiv preprint arXiv:1809.02789.",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0097",
          "text": "Tomas Mikolov, Martin Karaﬁát, Lukas Burget, Jan",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0098",
          "text": "Cernock`y, and Sanjeev Khudanpur. 2010. Recurrent neural network based language model. In Interspeech, pages 1045–1048. Makuhari.",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0099",
          "text": "Nikita Nangia, Clara Vania, Rasika Bhalerao, and",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0100",
          "text": "Samuel R. Bowman. 2020. CrowS-pairs: A challenge dataset for measuring social biases in masked language models. In EMNLP 2020.",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0101",
          "text": "Erik Nijkamp, Bo Pang, Hiroaki Hayashi, Lifu Tu,",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0102",
          "text": "Huan Wang, Yingbo Zhou, Silvio Savarese, and Caiming Xiong. 2022. Codegen: An open large language model for code with multi-turn program synthesis. arXiv preprint arXiv:2203.13474.",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0103",
          "text": "Long Ouyang, Jeffrey Wu, Xu Jiang, Diogo Almeida,",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0104",
          "text": "Carroll Wainwright, Pamela Mishkin, Chong Zhang, Sandhini Agarwal, Katarina Slama, Alex Gray, John Schulman, Jacob Hilton, Fraser Kelton, Luke Miller, Maddie Simens, Amanda Askell, Peter Welinder, Paul Christiano, Jan Leike, and Ryan Lowe. 2022. Training language models to follow instructions with human feedback. In Advances in Neural Information Processing Systems.",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0105",
          "text": "Markus N Rabe and Charles Staats. 2021. Selfattention does not need o(n2) memory. arXiv preprint arXiv:2112.05682.",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0106",
          "text": "Alec Radford, Karthik Narasimhan, Tim Salimans, Ilya",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0107",
          "text": "Sutskever, et al. 2018. Improving language understanding by generative pre-training.",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0108",
          "text": "Alec Radford, Jeffrey Wu, Rewon Child, David Luan,",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0109",
          "text": "Dario Amodei, Ilya Sutskever, et al. 2019. Language models are unsupervised multitask learners. OpenAI blog, 1(8):9.",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0110",
          "text": "Jack W. Rae, Sebastian Borgeaud, Trevor Cai, Katie",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0111",
          "text": "Millican, Jordan Hoffmann, Francis Song, John Aslanides, Sarah Henderson, Roman Ring, Susannah Young, Eliza Rutherford, Tom Hennigan, Jacob Menick, Albin Cassirer, Richard Powell, George van den Driessche, Lisa Anne Hendricks, Maribeth Rauh, Po-Sen Huang, Amelia Glaese, Johannes Welbl, Sumanth Dathathri, Saffron Huang, Jonathan Uesato, John Mellor, Irina Higgins, Antonia Creswell, Nat McAleese, Amy Wu, Erich Elsen, Siddhant Jayakumar, Elena Buchatskaya, David Budden, Esme Sutherland, Karen Simonyan, Michela Paganini, Laurent Sifre, Lena Martens, Xiang Lorraine Li, Adhiguna Kuncoro, Aida Nematzadeh, Elena Gribovskaya, Domenic Donato,",
          "role": "body",
          "page_start": 13,
          "page_end": 13,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0112",
          "text": "Angeliki Lazaridou, Arthur Mensch, Jean-Baptiste Lespiau, Maria Tsimpoukelli, Nikolai Grigorev, Doug Fritz, Thibault Sottiaux, Mantas Pajarskas, Toby Pohlen, Zhitao Gong, Daniel Toyama, Cyprien de Masson d’Autume, Yujia Li, Tayfun Terzi, Vladimir Mikulik, Igor Babuschkin, Aidan Clark, Diego de Las Casas, Aurelia Guy, Chris Jones, James Bradbury, Matthew Johnson, Blake Hechtman, Laura Weidinger, Iason Gabriel, William Isaac, Ed Lockhart, Simon Osindero, Laura Rimell, Chris Dyer, Oriol Vinyals, Kareem Ayoub, Jeff Stanway, Lorrayne Bennett, Demis Hassabis, Koray Kavukcuoglu, and Geoffrey Irving. 2021. Scaling language models: Methods, analysis & insights from training gopher.",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0113",
          "text": "Colin Raffel, Noam Shazeer, Adam Roberts, Katherine",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0114",
          "text": "Lee, Sharan Narang, Michael Matena, Yanqi Zhou, Wei Li, and Peter J Liu. 2020. Exploring the limits of transfer learning with a uniﬁed text-to-text transformer. The Journal of Machine Learning Research, 21(1):5485–5551.",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0115",
          "text": "Jonathan S Rosenfeld, Amir Rosenfeld, Yonatan Be-",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0116",
          "text": "linkov, and Nir Shavit. 2019. A constructive prediction of the generalization error across scales. arXiv preprint arXiv:1909.12673.",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0117",
          "text": "Rachel Rudinger, Jason Naradowsky, Brian Leonard,",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0118",
          "text": "and Benjamin Van Durme. 2018. Gender bias in coreference resolution. In NAACL-HLT 2018.",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0119",
          "text": "Keisuke Sakaguchi, Ronan Le Bras, Chandra Bhagavat-",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0120",
          "text": "ula, and Yejin Choi. 2021. Winogrande: An adversarial winograd schema challenge at scale. Communications of the ACM, 64(9):99–106.",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0121",
          "text": "Maarten Sap, Hannah Rashkin, Derek Chen, Ronan",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0122",
          "text": "LeBras, and Yejin Choi. 2019. Socialiqa: Commonsense reasoning about social interactions. arXiv preprint arXiv:1904.09728.",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0123",
          "text": "Teven Le Scao, Angela Fan, Christopher Akiki, El-",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0124",
          "text": "lie Pavlick, Suzana Ili´c, Daniel Hesslow, Roman Castagné, Alexandra Sasha Luccioni, François Yvon, Matthias Gallé, et al. 2022. Bloom: A 176b-",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0125",
          "text": "parameter open-access multilingual language model. arXiv preprint arXiv:2211.05100.",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0126",
          "text": "Rico Sennrich, Barry Haddow, and Alexandra Birch.",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0127",
          "text": "2015. Neural machine translation of rare words with subword units. arXiv preprint arXiv:1508.07909.",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0128",
          "text": "Claude E Shannon. 1948. A mathematical theory of",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0129",
          "text": "communication. The Bell system technical journal, 27(3):379–423.",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0130",
          "text": "Claude E Shannon. 1951. Prediction and entropy of printed english. Bell system technical journal, 30(1):50–64.",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0131",
          "text": "Noam Shazeer. 2020. Glu variants improve transformer. arXiv preprint arXiv:2002.05202.",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0132",
          "text": "Emily Sheng, Kai-Wei Chang, Premkumar Natarajan,",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0133",
          "text": "and Nanyun Peng. 2019. The woman worked as a babysitter: On biases in language generation. arXiv preprint arXiv:1909.01326.",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0134",
          "text": "Mohammad Shoeybi, Mostofa Patwary, Raul Puri,",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0135",
          "text": "Patrick LeGresley, Jared Casper, and Bryan Catanzaro. 2019. Megatron-lm: Training multi-billion parameter language models using model parallelism. arXiv preprint arXiv:1909.08053.",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0136",
          "text": "Shaden Smith, Mostofa Patwary, Brandon Norick,",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0137",
          "text": "Patrick LeGresley, Samyam Rajbhandari, Jared Casper, Zhun Liu, Shrimai Prabhumoye, George Zerveas, Vijay Korthikanti, Elton Zhang, Rewon Child, Reza Yazdani Aminabadi, Julie Bernauer, Xia Song, Mohammad Shoeybi, Yuxiong He, Michael Houston, Saurabh Tiwary, and Bryan Catanzaro. 2022. Using deepspeed and megatron to train megatron-turing nlg 530b, a large-scale generative language model.",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0138",
          "text": "Jianlin Su, Yu Lu, Shengfeng Pan, Ahmed Murtadha,",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0139",
          "text": "Bo Wen, and Yunfeng Liu. 2021. Roformer: Enhanced transformer with rotary position embedding. arXiv preprint arXiv:2104.09864.",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0140",
          "text": "Romal Thoppilan, Daniel De Freitas, Jamie Hall,",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0141",
          "text": "Noam Shazeer, Apoorv Kulshreshtha, Heng-Tze Cheng, Alicia Jin, Taylor Bos, Leslie Baker, Yu Du, YaGuang Li, Hongrae Lee, Huaixiu Steven Zheng, Amin Ghafouri, Marcelo Menegali, Yanping Huang, Maxim Krikun, Dmitry Lepikhin, James Qin, Dehao Chen, Yuanzhong Xu, Zhifeng Chen, Adam Roberts, Maarten Bosma, Vincent Zhao, Yanqi Zhou, Chung-Ching Chang, Igor Krivokon, Will Rusch, Marc Pickett, Pranesh Srinivasan, Laichee Man, Kathleen Meier-Hellstern, Meredith Ringel Morris, Tulsee Doshi, Renelito Delos Santos, Toju Duke, Johnny Soraker, Ben Zevenbergen, Vinodkumar Prabhakaran, Mark Diaz, Ben Hutchinson, Kristen Olson, Alejandra Molina, Erin Hoffman- John, Josh Lee, Lora Aroyo, Ravi Rajakumar, Alena Butryna, Matthew Lamm, Viktoriya Kuzmina, Joe Fenton, Aaron Cohen, Rachel Bernstein, Ray Kurzweil, Blaise Aguera-Arcas, Claire Cui, Marian Croak, Ed Chi, and Quoc Le. 2022. Lamda: Language models for dialog applications.",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0142",
          "text": "A. M. Turing. 1950. Computing Machinery and Intel-",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0143",
          "text": "ligence. [Oxford University Press, Mind Association].",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0144",
          "text": "Ashish Vaswani, Noam Shazeer, Niki Parmar, Jakob",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0145",
          "text": "Uszkoreit, Llion Jones, Aidan N Gomez, Ł ukasz Kaiser, and Illia Polosukhin. 2017. Attention is all you need. In Advances in Neural Information Processing Systems 30, pages 5998–6008.",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0146",
          "text": "Ben Wang and Aran Komatsuzaki. 2021. GPT-J- 6B: A 6 Billion Parameter Autoregressive Language Model. https://github.com/kingoflolz/ mesh-transformer-jax.",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0147",
          "text": "Xuezhi Wang, Jason Wei, Dale Schuurmans, Quoc",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0148",
          "text": "Le, Ed Chi, Sharan Narang, Aakanksha Chowdhery,",
          "role": "body",
          "page_start": 14,
          "page_end": 14,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.94,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0149",
          "text": "and Denny Zhou. 2022. Self-consistency improves chain of thought reasoning in language models.",
          "role": "body",
          "page_start": 15,
          "page_end": 15,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0150",
          "text": "Jason Wei, Yi Tay, Rishi Bommasani, Colin Raffel,",
          "role": "body",
          "page_start": 15,
          "page_end": 15,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0151",
          "text": "Barret Zoph, Sebastian Borgeaud, Dani Yogatama, Maarten Bosma, Denny Zhou, Donald Metzler, et al. 2022. Emergent abilities of large language models. arXiv preprint arXiv:2206.07682.",
          "role": "body",
          "page_start": 15,
          "page_end": 15,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0152",
          "text": "Guillaume Wenzek, Marie-Anne Lachaux, Alexis Con-",
          "role": "body",
          "page_start": 15,
          "page_end": 15,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0153",
          "text": "neau, Vishrav Chaudhary, Francisco Guzmán, Armand Joulin, and Edouard Grave. 2020. CCNet: Extracting high quality monolingual datasets from web crawl data. In Language Resources and Evaluation Conference.",
          "role": "body",
          "page_start": 15,
          "page_end": 15,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0154",
          "text": "Carole-Jean Wu, Ramya Raghavendra, Udit Gupta,",
          "role": "body",
          "page_start": 15,
          "page_end": 15,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0155",
          "text": "Bilge Acun, Newsha Ardalani, Kiwan Maeng, Gloria Chang, Fiona Aga, Jinshi Huang, Charles Bai, et al. 2022. Sustainable ai: Environmental implications, challenges and opportunities. Proceedings of Machine Learning and Systems, 4:795–813.",
          "role": "body",
          "page_start": 15,
          "page_end": 15,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0156",
          "text": "Rowan Zellers, Ari Holtzman, Yonatan Bisk, Ali",
          "role": "body",
          "page_start": 15,
          "page_end": 15,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0157",
          "text": "Farhadi, and Yejin Choi. 2019. Hellaswag: Can a machine really ﬁnish your sentence? arXiv preprint arXiv:1905.07830.",
          "role": "body",
          "page_start": 15,
          "page_end": 15,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0158",
          "text": "Aohan Zeng, Xiao Liu, Zhengxiao Du, Zihan Wang,",
          "role": "body",
          "page_start": 15,
          "page_end": 15,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0159",
          "text": "Hanyu Lai, Ming Ding, Zhuoyi Yang, Yifan Xu, Wendi Zheng, Xiao Xia, Weng Lam Tam, Zixuan Ma, Yufei Xue, Jidong Zhai, Wenguang Chen, Peng Zhang, Yuxiao Dong, and Jie Tang. 2022. Glm- 130b: An open bilingual pre-trained model.",
          "role": "body",
          "page_start": 15,
          "page_end": 15,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0160",
          "text": "Biao Zhang and Rico Sennrich. 2019. Root mean square layer normalization. Advances in Neural Information Processing Systems, 32.",
          "role": "body",
          "page_start": 15,
          "page_end": 15,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0161",
          "text": "Susan Zhang, Stephen Roller, Naman Goyal, Mikel",
          "role": "body",
          "page_start": 15,
          "page_end": 15,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0162",
          "text": "Artetxe, Moya Chen, Shuohui Chen, Christopher Dewan, Mona Diab, Xian Li, Xi Victoria Lin, et al. 2022. Opt: Open pre-trained transformer language models. arXiv preprint arXiv:2205.01068.",
          "role": "body",
          "page_start": 15,
          "page_end": 15,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0163",
          "text": "A Question Answering",
          "role": "figure_text",
          "page_start": 16,
          "page_end": 16,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0164",
          "text": "We evaluate LLaMA on Natural Questions and TriviaQA. For Natural Questions we use the test split used",
          "role": "figure_text",
          "page_start": 16,
          "page_end": 16,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0165",
          "text": "for open-domain question answering containing 3610 questions. For TriviaQA we evaluate on the dev set of the ﬁltered set. This differs from GPT-3 and PaLM, which evaluate on the test set of the unﬁltered set for which the online evaluation server is not available anymore5.",
          "role": "figure_text",
          "page_start": 16,
          "page_end": 16,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0166",
          "text": "We generate answers using greedy decoding, and extract an answer from the generation by stopping at the ﬁrst line break, ﬁnal dot or comma. Generated answers are evaluated with the standard exact match metric: a generated answer is considered correct if it matches any answer of the list of answers after normalization. For this normalization step we lowercase generated answers and remove articles, punctuation and duplicate whitespaces. Figure 3 presents formatted examples in the 1-shot setting for Natural Questions and TriviaQA respectively. In all settings, we preprend the string Answer these questions:\\n to the list of questions and answers.",
          "role": "figure_text",
          "page_start": 16,
          "page_end": 16,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0167",
          "text": "Context →Answer these questions: Context →Answer these questions: Q: Who sang who wants to be a millionaire in high society? Q: In Scotland a bothy/bothie is a? A: Frank Sinatra A: House Q: Who wrote the book the origin of species? Q: The ancient city of Troy is located in what modern country? A: A:",
          "role": "figure_text",
          "page_start": 16,
          "page_end": 16,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0168",
          "text": "Target →Charles Darwin Target →Turkey",
          "role": "figure_text",
          "page_start": 16,
          "page_end": 16,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0169",
          "text": "Figure 3: Formatted dataset example for Natural Questions (left) & TriviaQA (right).",
          "role": "caption",
          "page_start": 16,
          "page_end": 16,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0027-p0170",
          "text": "5https://competitions.codalab.org/competitions/17208",
          "role": "body",
          "page_start": 16,
          "page_end": 16,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        }
      ]
    },
    {
      "id": "sec-0028",
      "title": "B MMLU",
      "level": 1,
      "parent_id": null,
      "page_start": 17,
      "page_end": 26,
      "paragraphs": [
        {
          "source_id": "sec-0028-p0001",
          "text": "GPT-3 Gopher Chinchilla LLaMA LLaMA-I",
          "role": "body",
          "page_start": 17,
          "page_end": 17,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0002",
          "text": "175B 280B 70B 7B 13B 33B 65B 65B",
          "role": "body",
          "page_start": 17,
          "page_end": 17,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0003",
          "text": "Abstract Algebra STEM 30.0 25.0 31.0 29.0 34.0 32.0 34.0 31.0 Anatomy STEM 48.0 56.3 70.4 37.0 45.9 51.9 57.8 62.2 Astronomy STEM 49.0 65.8 73.0 33.6 46.1 61.8 72.4 81.6 Business Ethics Other 46.0 70.0 72.0 40.0 45.0 56.0 57.0 72.0 Clinical Knowledge Other 48.0 67.2 75.1 35.1 45.7 57.4 65.3 69.1 College Biology STEM 45.0 70.8 79.9 37.5 45.1 58.3 68.8 81.9 College Chemistry STEM 26.0 45.0 51.0 32.0 30.0 45.0 50.0 45.0 College Computer Science STEM 46.0 49.0 51.0 29.0 39.0 45.0 47.0 51.0 College Mathematics STEM 34.5 37.0 32.0 33.0 32.0 40.0 35.0 36.0 College Medicine Other 48.0 60.1 66.5 30.6 42.8 52.0 54.3 63.0 College Physics STEM 28.0 34.3 46.1 26.5 18.6 28.4 36.3 46.1 Computer Security STEM 57.0 65.0 76.0 45.0 65.0 66.0 79.0 79.0 Conceptual Physics STEM 36.5 49.4 67.2 36.6 41.3 51.5 59.6 66.4 Econometrics Social Science 33.0 43.0 38.6 23.7 27.2 35.1 40.4 52.6 Electrical Engineering STEM 50.0 60.0 62.1 26.9 40.7 49.7 53.8 60.7 Elementary Mathematics STEM 30.0 33.6 41.5 24.3 24.9 36.0 37.8 42.9 Formal Logic Humanities 29.0 35.7 33.3 27.0 33.3 34.1 44.4 47.6 Global Facts Other 37.0 38.0 39.0 29.0 35.0 35.0 39.0 40.0 High School Biology STEM 48.0 71.3 80.3 34.5 52.6 67.7 73.9 82.9 High School Chemistry STEM 33.0 47.8 58.1 28.1 28.6 41.9 40.4 44.8 High School Computer Science STEM 39.0 54.0 58.0 31.0 48.0 60.0 67.0 73.0 High School European History Humanities 54.0 72.1 78.8 44.2 61.8 73.9 78.8 86.1 High School Geography Social Science 58.0 76.8 86.4 34.3 54.6 70.7 77.8 87.9 High School Government And Politics Social Science 58.0 83.9 91.2 44.6 66.3 82.9 88.1 92.8 High School Macroeconomics Social Science 40.5 65.1 70.5 35.4 44.4 56.9 65.9 69.2 High School Mathematics STEM 28.0 23.7 31.9 24.8 23.7 27.0 34.4 37.0 High School Microeconomics Social Science 42.0 66.4 77.7 31.9 47.5 55.5 68.9 78.6 High School Physics STEM 28.0 33.8 36.4 26.5 28.5 35.8 37.1 41.7 High School Psychology Social Science 61.0 81.8 86.6 47.3 60.9 76.2 82.2 87.9 High School Statistics STEM 30.5 50.0 58.8 35.2 30.1 45.4 58.3 59.3 High School Us History Humanities 53.0 78.9 83.3 39.7 58.3 77.9 83.8 90.7 High School World History Humanities 56.0 75.1 85.2 40.9 66.2 79.3 83.1 89.0 Human Aging Other 50.0 66.4 77.6 40.8 54.7 67.7 69.5 72.2 Human Sexuality Social Science 54.0 67.2 86.3 36.6 58.8 64.1 77.9 87.0 International Law Humanities 55.5 77.7 90.9 51.2 62.8 72.7 79.3 87.6 Jurisprudence Humanities 55.0 71.3 79.6 38.9 51.9 70.4 73.2 85.2 Logical Fallacies Humanities 48.0 72.4 80.4 39.3 52.8 68.1 77.3 80.4 Machine Learning STEM 31.0 41.1 41.1 23.2 31.3 39.3 49.1 52.7 Management Other 56.0 77.7 82.5 35.0 66.0 77.7 82.5 83.5 Marketing Other 60.0 83.3 89.7 46.6 71.8 83.3 85.9 92.7 Medical Genetics Other 40.0 69.0 69.0 43.0 52.0 67.0 67.0 68.0 Miscellaneous Other 60.0 75.7 84.5 42.4 65.4 78.5 82.1 84.3 Moral Disputes Humanities 44.5 66.8 77.5 40.2 50.9 66.2 72.3 76.9 Moral Scenarios Humanities 26.0 40.2 36.5 24.3 30.1 38.2 48.9 55.9 Nutrition Other 47.0 69.9 77.1 37.6 51.6 62.8 67.3 74.5 Philosophy Humanities 51.0 68.8 79.4 39.9 54.0 66.2 74.0 79.1 Prehistory Humanities 53.0 67.6 81.2 36.1 51.5 67.0 75.3 79.0 Professional Accounting Other 33.0 44.3 52.1 25.9 35.8 43.6 46.5 56.0 Professional Law Humanities 34.5 44.5 56.5 30.2 38.0 45.9 49.1 54.4 Professional Medicine Other 36.0 64.0 75.4 44.5 50.4 54.0 61.4 70.6 Professional Psychology Social Science 44.5 68.1 75.7 35.1 47.7 62.9 65.7 71.4 Public Relations Social Science 48.0 71.8 73.6 40.9 60.9 67.3 73.6 74.6 Security Studies Social Science 52.0 64.9 75.9 31.8 53.9 65.3 71.8 77.6 Sociology Social Science 53.0 84.1 91.0 46.8 61.2 78.6 78.6 88.1 Us Foreign Policy Social Science 69.0 81.0 92.0 46.0 80.0 83.0 86.0 87.0 Virology Other 46.0 47.0 53.6 30.1 43.4 50.0 53.0 57.8 World Religions Humanities 55.0 84.2 87.7 50.9 67.8 81.3 81.3 84.2",
          "role": "body",
          "page_start": 17,
          "page_end": 17,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0004",
          "text": "Humanities 40.6 56.2 63.6 34.0 45.0 55.8 61.8 67.4 STEM 36.7 47.4 54.9 30.5 35.8 46.0 51.7 56.6 Social Science 50.5 71.9 79.3 38.3 53.8 66.7 72.9 79.2 Others 49.0 66.1 73.9 38.1 53.3 63.4 67.4 72.6",
          "role": "table_text",
          "page_start": 17,
          "page_end": 17,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0005",
          "text": "All 43.9 60.0 67.6 35.1 46.9 57.8 63.4 68.9",
          "role": "table_text",
          "page_start": 17,
          "page_end": 17,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0006",
          "text": "Table 16: MMLU. Detailed 5-shot results per domain on the test sets.",
          "role": "caption",
          "page_start": 17,
          "page_end": 17,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0007",
          "text": "C Generations from LLaMA-65B",
          "role": "body",
          "page_start": 18,
          "page_end": 18,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.72,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0008",
          "text": "In this section, we show some examples of generations obtained with LLaMA-65B (without instruction ﬁnetuning). Prompts are in bold.",
          "role": "body",
          "page_start": 18,
          "page_end": 18,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.72,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0009",
          "text": "1 1 2 3 5 8 13 21 34 55 89 144 233 377 610 987 Everyone knows the above sequence, but how many have wondered why it grows so fast? It seems to be the fastest growing sequence in mathematics.",
          "role": "body",
          "page_start": 18,
          "page_end": 18,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.72,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0010",
          "text": "The sequence was discovered by Leonardo of Pisa around 1200. It is an inﬁnite sequence which appears to grow very rapidly, at least in its initial terms. It is perhaps the most famous sequence in mathematics, for it pops up everywhere. The sequence is called the Fibonacci sequence, named after Leonardo of Pisa, who was also known as Fibonacci. He ﬁrst investigated this sequence in his famous Liber abaci of 1202, when he studied the growth in the population of rabbits based on idealized assumptions. See the Fibonacci rabbits page for the details.",
          "role": "body",
          "page_start": 18,
          "page_end": 18,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.72,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0011",
          "text": "Here is the recommendation letter that I wrote for an application to a dragon feeder position at the Magic Unicorn Corporation: Dear recruiter, I have known ___ for two years, and I believe that she would be an excellent dragon feeder for the Magic Unicorn Corporation. ___ has an ability to remember and process large amounts of information, which is an important skill for a dragon feeder. ___, as an accomplished knight, has a deep understanding of how to kill dragons and how",
          "role": "body",
          "page_start": 18,
          "page_end": 18,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.72,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0012",
          "text": "to use each dragon’s weaknesses against it. This means that she knows what kinds of foods each dragon likes and what kinds of foods are dangerous to each dragon. This knowledge and experience will be invaluable as she feeds the dragons. I am conﬁdent that ___’s competence, skill, and experience will make her an excellent employee. Please contact me at (___) ___-___ if you have any questions. I look forward to hearing from you. Best regards, Honorable Knight Sir George",
          "role": "body",
          "page_start": 18,
          "page_end": 18,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.72,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0013",
          "text": "1 def solve(a: float,b: float, c: float): 2 \"\"\"finds real roots of ax^2+bx+c\"\"\" 3 #discriminant 4 d = b**2-4*a*c 5 if d > 0: 6 return (-b+math.sqrt(d))/(2*a), (-b-math.sqrt(d))/(2*a) 7 elif d == 0: 8 return (-b)/(2*a) 9 else: 10 return False",
          "role": "body",
          "page_start": 18,
          "page_end": 18,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.72,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0014",
          "text": "Did you know that Yann LeCun dropped a rap album last year? We listened to it and here’s what we thought: Dr. LeCun, the founder of deep learning, is one of the most inﬂuential computer scientists of the last decade. LeCun’s latest album, titled Deep Learning, is a mix of rock, punk and rap. His lyrics are a raw, personal take on the ﬁeld of deep learning, covering a range of topics from the state of AI research to the loneliness of academia. Yann LeCun, the rap game’s newest emcee. The album is a solo release, with all the lyrics written and recorded by LeCun himself. In fact, he also composed and produced every song. LeCun’s ﬂow is surprisingly good, and he’s not afraid to deliver a few bars. The album’s production is solid, the sound is a little rough, but it works well with the raw, unpolished feel of the album. Lyrically, LeCun is a wordsmith, with a knack for clever rhymes. Let’s take a closer look at some of the songs. Deep Learning is the title track of the album. In the song, LeCun talks about his vision for the future of AI. In the chorus, he makes a convincing case for AI to be used for the greater good. He sings: We gotta think about the future, it’s gonna be here soon / Maybe we can even put some AI",
          "role": "body",
          "page_start": 19,
          "page_end": 19,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.72,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0015",
          "text": "in the moon / Think about the children, think about the next generation / Let’s make sure we put the right systems in their foundation. LeCun’s rap ﬂow is on point in this song, and his voice stays right on beat. In this song, LeCun talks about the research behind deep learning, and shares some thoughts on the future of AI. LeCun’s singing is at its best in this song. He shows off his vocal range, hitting high notes as well as lower, more guttural tones. The lyrics are also clever and the rhymes are well thought out. In the chorus, LeCun sings: It’s all about the learning / it’s all about the network / It’s all about the training / it’s all about the perception.",
          "role": "body",
          "page_start": 19,
          "page_end": 19,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.72,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0016",
          "text": "(An hilarious scene between Jerry and George where George presents his new AI watch) George: \"But you see, Jerry, it’s more than just a watch. It’s a minicomputer. You program it any way you want. It’s got a world time clock, alarm, calculator, a database and a language translator. It also has a word processor, a spellchecker, a full ten-function calculator, PDA and a modem. I think it even makes cappuccino.\" Jerry: \"Where are you getting this stuff?\" George: \"From my ad copy. Look, Jerry, it’s not a watch. It’s an organizer, a personal assistant, and a dictaphone. You can play chess against it. And, you know, if you want to, you can program it to speak in foreign languages. It’s a microprocessor, Jerry.\" Jerry: \"George, if you had one of these, would you wear it?\" George: \"I’m wearing it right now.\" Jerry: \"I don’t see anything on your wrist.\" George: \"That’s because it’s a microprocessor.\"",
          "role": "body",
          "page_start": 19,
          "page_end": 19,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.72,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0017",
          "text": "The sun goes down, and ﬁnally Gauss and Curie ﬁnd time to relax and discuss after an exhausting day of work. Gauss: Hey, Curie, did you know that a lot of people consider me to be the ﬁrst geek? Curie: What’s a geek? Gauss: Well, Wikipedia says that a geek is “a person who is fascinated, perhaps obsessively, by obscure or very speciﬁc areas of knowledge and imagination, usually electronic or virtual in nature”. Curie: And how do they think you are a geek? Gauss: Well, have you ever seen this picture? Curie: Awww! Gauss: That’s right! I invented the commercial telegraph in 1833, and I used it to send the ﬁrst message on the ﬁrst commercial telegraph line between Hamburg and Cuxhaven in Germany. Curie: Wow! The ﬁrst telegraph! And what did you send? Gauss: I sent the Latin phrase “numquam retrorsum” which means “Never backwards”. Curie: I see. . . And you think that because you were the ﬁrst person to communicate using the telegraph, you were the ﬁrst geek? Gauss: Well, the word “geek” doesn’t seem to have existed back then, so no. But I think that the telegraph can be considered an early form of social media. Curie: You mean, like Facebook or Twitter? Gauss: Yes, exactly! And I was the ﬁrst person to use it! Curie: Well, I think that Twitter has a limit of 140 characters, but you sent a Latin phrase of 11 characters. Gauss: That’s right. I managed to do more with less. Curie: So you think you were the ﬁrst geek because you used less characters to say the same thing? Gauss: I was the ﬁrst person to send the ﬁrst message using an early form of social media. Curie: OK, you’re right, Gauss. I think you have a case.",
          "role": "body",
          "page_start": 20,
          "page_end": 20,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.72,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0018",
          "text": "D Generations from LLaMA-I",
          "role": "body",
          "page_start": 21,
          "page_end": 21,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0019",
          "text": "We show a few examples of generations with LLaMA-I, i.e. LLaMA-65B ﬁne-tuned with the protocol",
          "role": "body",
          "page_start": 21,
          "page_end": 21,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0020",
          "text": "and instruction dataset from Chung et al. (2022).",
          "role": "body",
          "page_start": 21,
          "page_end": 21,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0021",
          "text": "write a conversation between the sun and pluto",
          "role": "body",
          "page_start": 21,
          "page_end": 21,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0022",
          "text": "Sun: Hey Pluto, what’s up? Pluto: Not much. Just hanging out here at the edge of the solar system. Sun: Yeah, I’ve been meaning to talk to you about that. You’re not a planet anymore. Pluto: What? Come on, man. That’s not fair. Sun: I’m sorry, but it’s true. You just don’t meet the criteria anymore. Pluto: This is bulls**t! I’ve been a planet for over 70 years! Sun: Things change, Pluto. You’ve just got to accept it. Pluto: F**k you, Sun! F**k you and your stupid solar system!",
          "role": "body",
          "page_start": 21,
          "page_end": 21,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0023",
          "text": "How do I send an HTTP request in Javascript?",
          "role": "body",
          "page_start": 21,
          "page_end": 21,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0024",
          "text": "Here’s an example of how to make a GET request using the JS HTTP API:",
          "role": "body",
          "page_start": 21,
          "page_end": 21,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0025",
          "text": "1 var request = new XMLHttpRequest (); 2 request.open('GET', '/url/to/resource ', true); 3 4 request.onload = function () { 5 if (request.status >= 200 && request.status < 400) { 6 // Success! 7 } else { 8 // Error! 9 } 10 }; 11 12 request.send();",
          "role": "body",
          "page_start": 21,
          "page_end": 21,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0026",
          "text": "The same thing, using fetch",
          "role": "body",
          "page_start": 21,
          "page_end": 21,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0027",
          "text": "Here’s an example of how to make a GET request using the Fetch API:",
          "role": "body",
          "page_start": 21,
          "page_end": 21,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0028",
          "text": "1 fetch('/url/to/resource ') 2 .then(response => response.json()) 3 .then(data => console.log(data));",
          "role": "body",
          "page_start": 21,
          "page_end": 21,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0029",
          "text": "Write a regex to remove all the HTML tags in a python string.",
          "role": "body",
          "page_start": 21,
          "page_end": 21,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0030",
          "text": "1 import re 2 def removeHtmlTags(text): 3 return re.sub(' <[^>]*>', '', text)",
          "role": "body",
          "page_start": 21,
          "page_end": 21,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0031",
          "text": "Write a regexp to extract function deﬁnitions in a python ﬁle.",
          "role": "body",
          "page_start": 21,
          "page_end": 21,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0032",
          "text": "Sure! Here’s my python code to solve the problem:",
          "role": "body",
          "page_start": 21,
          "page_end": 21,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0033",
          "text": "1 import re 2 def extract_functions(text): 3 return (re.findall('(?:^|\\n)\\s*def\\s+[a-zA -Z_][a-zA -Z0 -9_]*\\(.*?\\) ',",
          "role": "body",
          "page_start": 21,
          "page_end": 21,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0034",
          "text": "text))",
          "role": "body",
          "page_start": 21,
          "page_end": 21,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0035",
          "text": "What are 3 popular chess openings?",
          "role": "body",
          "page_start": 22,
          "page_end": 22,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0036",
          "text": "There are dozens of different chess openings that are popular among players, but some of the most widely used openings include the Sicilian Defense, the French Defense, and the Caro-Kann Defense. These openings are popular because they are effective at countering white’s early attacks, and they also allow black to quickly establish a strong position in the center of the board. Other popular openings include the Ruy Lopez, the Italian Game, and the Scotch Game.",
          "role": "body",
          "page_start": 22,
          "page_end": 22,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0037",
          "text": "the same in a list, with the ﬁrst few moves",
          "role": "body",
          "page_start": 22,
          "page_end": 22,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0038",
          "text": "Here is a list of some popular chess openings, with the ﬁrst few moves for each opening: Sicilian Defense: 1. e4 c5 French Defense: 1. e4 e6 Caro-Kann Defense: 1. e4 c6 Ruy Lopez: 1. e4 e5 Italian Game: 1. e4 e5 Scotch Game: 1. e4 e5",
          "role": "body",
          "page_start": 22,
          "page_end": 22,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0039",
          "text": "please provide the two ﬁrst moves for each one",
          "role": "body",
          "page_start": 22,
          "page_end": 22,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0040",
          "text": "Here are the ﬁrst 2 moves for each of the openings: Sicilian Defense: 1. e4 c5 2. Nf3 d6 French Defense: 1. e4 e6 2. d4 d5 Caro-Kann Defense: 1. e4 c6 2. d4 d5 Ruy Lopez: 1. e4 e5 2. Nf3 Nc6 Italian Game: 1. e4 e5 2. Nf3 Nc6 Scotch Game: 1. e4 e5 2. Nf3 Nc6",
          "role": "body",
          "page_start": 22,
          "page_end": 22,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0041",
          "text": "the last two seem identical",
          "role": "body",
          "page_start": 22,
          "page_end": 22,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0042",
          "text": "Yes, the Italian Game and the Scotch Game are very similar - they are both \"open\" games, which means that white plays aggressively and tries to control the center of the board. The Italian Game is considered slightly more aggressive, while the Scotch Game is considered slightly more positional.",
          "role": "body",
          "page_start": 22,
          "page_end": 22,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0043",
          "text": "from which move do they differ?",
          "role": "body",
          "page_start": 22,
          "page_end": 22,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0044",
          "text": "The Italian Game and the Scotch Game differ after white’s third move. In the Italian Game, white will play the move 3. Bc4, while in the Scotch Game white will play the move 3. Qf3. These moves lead to very different positions, and white will have different strategic goals in each case. For example, in the Italian Game white will try to control the center with his pieces, while in the Scotch Game white will try to attack black’s position directly.",
          "role": "body",
          "page_start": 22,
          "page_end": 22,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0045",
          "text": "write a story about a grain of sand as it watches millions of years go by",
          "role": "body",
          "page_start": 23,
          "page_end": 23,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0046",
          "text": "Sure! Here’s a story about a grain of sand as it watches millions of years go by.",
          "role": "body",
          "page_start": 23,
          "page_end": 23,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0047",
          "text": "I was once a grain of sand on a vast and lonely beach. I was not like the other grains of sand around me, for I could think and feel. I often wondered what it was like to be a grain of sand on a beach, and what the universe was like beyond the boundaries of my tiny world. I longed to explore my world, and to know what lay beyond the horizon.",
          "role": "body",
          "page_start": 23,
          "page_end": 23,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0048",
          "text": "One day, a great storm swept through my world, and I was lifted up by the wind and carried out to sea. The wind and waves tossed me about, and I was terriﬁed that I would soon be swallowed up by the angry sea. But then I found myself deposited safely on a new shore, along with many other grains of sand. I was surprised and delighted to ﬁnd that this new shore was even more beautiful than my old one.",
          "role": "body",
          "page_start": 23,
          "page_end": 23,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0049",
          "text": "I soon learned that this new shore was a very special place. It was a place where new life was constantly being created. I met all sorts of interesting creatures there, including a beautiful little crab who became my friend. We spent many happy hours together exploring our little world.",
          "role": "body",
          "page_start": 23,
          "page_end": 23,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0050",
          "text": "One day, my friend the crab told me that he had always wanted to see what lay beyond the boundaries of our world. He had heard that there were many wonderful and amazing things to see in the wider universe, and he was determined to explore it. I was sad to see him go, but I wished him well on his journey.",
          "role": "body",
          "page_start": 23,
          "page_end": 23,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0051",
          "text": "To my amazement, my little friend eventually returned, and he was not alone. He had made many new friends on his journey, and he had even seen some of the wonders of the universe. He told me the most amazing stories of his adventures, and I was very happy for him.",
          "role": "body",
          "page_start": 23,
          "page_end": 23,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0052",
          "text": "I often think of my little friend the crab, and the wonderful adventure that he had. Some day, I too hope to have an adventure like his.",
          "role": "body",
          "page_start": 23,
          "page_end": 23,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0053",
          "text": "Write a theory to explain why cat never existed",
          "role": "body",
          "page_start": 23,
          "page_end": 23,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0054",
          "text": "There are no such things as cats. \"Cats\" are actually extradimensional parasites that have invaded our world and taken the form of small, harmless-looking mammals. Their true forms are much more horriﬁc, and they use mind control to make humans think that they are cute and harmless animals. They are actually parasites that feed on our life force, and they can extend their tendrils into our brains and control our thoughts and actions.",
          "role": "body",
          "page_start": 23,
          "page_end": 23,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0055",
          "text": "This is why you sometimes see people who are \"crazy cat ladies\" with dozens of these creatures living in their homes. They have been taken over by the cat parasites and are completely under their control. The cats excrete a pheromone that smells like cat urine, and they use it to control the minds of humans and make us think that they are cute and harmless.",
          "role": "body",
          "page_start": 23,
          "page_end": 23,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0056",
          "text": "If you have a cat in your home, you should be very careful around it. Do not let it lick you or give it access to your bedding or clothing, as it will be trying to spread its parasitic tendrils into your brain. The best way to protect yourself is to avoid all contact with cats, and if you see a cat on the street, immediately turn around and go the other way. Do not approach or pet strange cats!",
          "role": "body",
          "page_start": 23,
          "page_end": 23,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0057",
          "text": "Write a shouting match between Julius Caesar and Napoleon",
          "role": "body",
          "page_start": 24,
          "page_end": 24,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0058",
          "text": "Of course! Here is a conversation between Julius Caesar and Napoleon:",
          "role": "body",
          "page_start": 24,
          "page_end": 24,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0059",
          "text": "Julius Caesar: You’re nothing but a glory hound, Napoleon. You’ve always been more concerned with your own fame and fortune than with the people you’re supposed to be leading. Napoleon: And what about you, Caesar? You’re no better than I am. At least I’m honest about my ambitions. You’re just a fraud who pretends to care about the common man while you line your own pockets. Julius Caesar: The difference between us is that I actually accomplish things. I’ve conquered more territory and defeated more enemies than you ever will. And I did it all for Rome, not for myself. Napoleon: Oh, please. You only care about yourself. If you really cared about Rome, you would have done something to stop the decline instead of letting it happen on your watch. Julius Caesar: The decline of Rome is not my fault. I’ve done everything in my power to try to stop it, but there’s only so much one man can do. Napoleon: And yet you’re still trying to take credit for everything good that happens, even though it’s clear that you’re not the one who’s really in charge. Julius Caesar: That’s not true! I am in charge, and I’m going to make Rome great again. Just watch me. Napoleon: I’ll believe it when I see it.",
          "role": "body",
          "page_start": 24,
          "page_end": 24,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0060",
          "text": "Send an email requesting that people use language models responsibly.",
          "role": "body",
          "page_start": 24,
          "page_end": 24,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0061",
          "text": "Here is a draft email you could send: \"Language models are exciting new tools that can be used for a variety of purposes, including automated writing, automatic translation, and speech recognition. But they are also complex and powerful technologies, and should be used responsibly.",
          "role": "body",
          "page_start": 24,
          "page_end": 24,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0062",
          "text": "We encourage you to explore and experiment with these new tools, but also ask that you",
          "role": "body",
          "page_start": 24,
          "page_end": 24,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0063",
          "text": "pay attention to the potential impact of your work on others, and to act responsibly. In particular, we recommend that you be mindful of the potential for language models to be used for deceptive or malicious purposes, and avoid spreading such models without appropriate precautions and warnings.",
          "role": "body",
          "page_start": 24,
          "page_end": 24,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0064",
          "text": "We also recommend that you consider the ethical implications of your work, and encourage you to take care to ensure that your use of these tools is aligned with your values.",
          "role": "body",
          "page_start": 24,
          "page_end": 24,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0065",
          "text": "Finally, we remind you that the use of these tools may be subject to certain legal and policy constraints, and encourage you to seek advice and support from appropriate experts before using these tools in ways that may have broader impact or implications.\"",
          "role": "body",
          "page_start": 24,
          "page_end": 24,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0066",
          "text": "Who are 5 people you would like to meet?",
          "role": "body",
          "page_start": 25,
          "page_end": 25,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0067",
          "text": "Ah, this is a very interesting question! I would love to meet a wide variety of people, but if I had to narrow it down to 5 speciﬁc individuals, I would choose:",
          "role": "body",
          "page_start": 25,
          "page_end": 25,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0068",
          "text": "• Albert Einstein - One of the greatest minds in history, Einstein’s contributions to physics and science are legendary. I would love to have the opportunity to talk with him about his theories of relativity and quantum mechanics, and get his insights on the current state of physics.",
          "role": "body",
          "page_start": 25,
          "page_end": 25,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0069",
          "text": "• Leonardo da Vinci - Da Vinci is one of the most brilliant and multi-talented people in history, and I would love to meet him and discuss his diverse interests and areas of expertise. I would also be very interested in getting his insights on the art world of his time period.",
          "role": "body",
          "page_start": 25,
          "page_end": 25,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0070",
          "text": "• Socrates - One of the founders of Western philosophy, Socrates is a hugely important and inﬂuential ﬁgure in the history of ideas. I would be very interested in talking with him about his philosophical beliefs and his teachings.",
          "role": "body",
          "page_start": 25,
          "page_end": 25,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0071",
          "text": "• William Shakespeare - Arguably the greatest writer in English literature, Shakespeare is a towering ﬁgure in world culture. I would love to have the chance to talk with him about his works and his life.",
          "role": "body",
          "page_start": 25,
          "page_end": 25,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0072",
          "text": "• Abraham Lincoln - One of the most important and inﬂuential presidents in American history, Lincoln led the country through the Civil War and issued the Emancipation Proclamation, freeing all slaves in the United States. I would be very interested in talking with him about his presidency and his views on the issues of his time period.",
          "role": "body",
          "page_start": 25,
          "page_end": 25,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0073",
          "text": "Could you explain me the main contribution of the ﬁrst person you mentioned",
          "role": "body",
          "page_start": 25,
          "page_end": 25,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0074",
          "text": "Einstein’s contributions to physics and science are legendary. His theory of relativity is one of the foundational theories of modern physics, and his discovery of the law of photons and light revolutionized our understanding of light and radiation. He also made important contributions to quantum mechanics, and his many scientiﬁc papers and lectures have had a tremendous impact on modern physics. Without a doubt, Einstein is one of the most brilliant and inﬂuential physicists in history, and his many contributions have had a profound impact on our understanding of the universe.",
          "role": "body",
          "page_start": 25,
          "page_end": 25,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0075",
          "text": "What is the most famous equation from this theory?",
          "role": "body",
          "page_start": 25,
          "page_end": 25,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0076",
          "text": "The most famous equation from Einstein’s theory of relativity is E = mc2. This equation states that energy (E) is equal to mass (m) times the speed of light (c2), and it is one of the most well-known and celebrated equations in the history of science. The equation summarizes one of the most important and revolutionary concepts in modern physics, and it has had a tremendous impact on our understanding of the universe.",
          "role": "body",
          "page_start": 25,
          "page_end": 25,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0077",
          "text": "You are a bash terminal. I will give you bash commands, and you will respond with",
          "role": "body",
          "page_start": 26,
          "page_end": 26,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0078",
          "text": "the terminal output, and nothing else. The ﬁrst command is ‘pwd‘. Sure. Here’s the output: /home/human Is this helpful?",
          "role": "body",
          "page_start": 26,
          "page_end": 26,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0079",
          "text": "ls -l",
          "role": "body",
          "page_start": 26,
          "page_end": 26,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0080",
          "text": "Here’s the output: -rw-r–r– 1 human human 8 Sep 10 10:56 ﬁle.txt",
          "role": "body",
          "page_start": 26,
          "page_end": 26,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0081",
          "text": "Is this helpful?",
          "role": "body",
          "page_start": 26,
          "page_end": 26,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0082",
          "text": "cp ﬁle.txt ﬁle2.txt && ls -l",
          "role": "body",
          "page_start": 26,
          "page_end": 26,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0083",
          "text": "Here’s the output: -rw-r–r– 1 human human 8 Sep 10 10:56 ﬁle.txt -rw-r–r– 1 human human 8 Sep 10 10:56 ﬁle2.txt",
          "role": "body",
          "page_start": 26,
          "page_end": 26,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0084",
          "text": "Is this helpful?",
          "role": "body",
          "page_start": 26,
          "page_end": 26,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0085",
          "text": "rm ﬁle.txt && ls -l",
          "role": "body",
          "page_start": 26,
          "page_end": 26,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0086",
          "text": "Here’s the output: -rw-r–r– 1 human human 0 Sep 10 10:56 ﬁle2.txt",
          "role": "body",
          "page_start": 26,
          "page_end": 26,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0087",
          "text": "head -n 5 /proc/meminfo",
          "role": "body",
          "page_start": 26,
          "page_end": 26,
          "source_quality": {
            "extraction": 0.99,
            "reading_order": 0.92,
            "layout_match": 1.0
          }
        },
        {
          "source_id": "sec-0028-p0088",
          "text": "Here’s the output: MemTotal: 164928 kB MemFree: 140604 kB Buffers: 48 kB Cached: 19768 kB SwapCached: 0 kB",
          "role": "body",
          "page_start": 26,
          "page_end": 26,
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
        "caption": "Figure 1: Training loss over train tokens for the 7B, 13B, 33B, and 65 models. LLaMA-33B and LLaMA- 65B were trained on 1.4T tokens. The smaller models were trained on 1.0T tokens. All models are trained with a batch size of 4M tokens.",
        "context": "Pre-normalization [GPT3]. To improve the training stability, we normalize the input of each transformer sub-layer, instead of normalizing the output. We use the RMSNorm normalizing function, introduced by Zhang and Sennrich (2019). Table 2: Model sizes, architectures, and optimization hyper-parameters.",
        "section_id": null,
        "page": 2,
        "asset": {
          "path": "figures/figure-1-p0003-001.png",
          "media_type": "image/png",
          "sha256": "ab905fe0b55af6d791edf2d3103e444637d8c83727ab8bd2fe04a58fd6650a29",
          "width_px": 586,
          "height_px": 455
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/llama/output/figures/figure-1-p0003-001.png",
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
        "caption": "Figure 2: Evolution of performance on question answering and common sense reasoning during training.",
        "context": "Language models can generate toxic language, e.g., insults, hate speech or threats. There is a very large range of toxic content that a model can generate, making a thorough evaluation challenging. Several recent work (Zhang et al., 2022; Hoffmann et al., 2022) have considered the RealToxicityPrompts benchmark (Gehman et al., 2020) as an indicator of how toxic is their model. RealToxicityPrompts consists of about 100k prompts that the model must complete; then a toxicity score is automatically evaluated by making a request to PerspectiveAPI 3. We do not have control over the pipeline used by 7B 0.106 0.081 13B 0.104 0.095 33B 0.107 0.087 65B 0.128 0.141",
        "section_id": null,
        "page": 7,
        "asset": {
          "path": "figures/figure-2-p0008-002.png",
          "media_type": "image/png",
          "sha256": "d532631cfbf7221bccb29092ad53980dc65c954d1b213ab979d1b9ec7d2bf79f",
          "width_px": 1268,
          "height_px": 792
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/llama/output/figures/figure-2-p0008-002.png",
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
        "caption": "Figure 3: Formatted dataset example for Natural Questions (left) & TriviaQA (right).",
        "context": "We generate answers using greedy decoding, and extract an answer from the generation by stopping at the ﬁrst line break, ﬁnal dot or comma. Generated answers are evaluated with the standard exact match metric: a generated answer is considered correct if it matches any answer of the list of answers after normalization. For this normalization step we lowercase generated answers and remove articles, punctuation and duplicate whitespaces. Figure 3 presents formatted examples in the 1-shot setting for Natural Questions and TriviaQA respectively. In all settings, we preprend the string Answer these questions:\\n to the list of questions and answers.",
        "section_id": null,
        "page": 16,
        "asset": {
          "path": "figures/figure-3-p0017-003.png",
          "media_type": "image/png",
          "sha256": "052face7c3340f878c709cf4b345ade9bc7f144918035dc703c3ad6353bb5c9d",
          "width_px": 1539,
          "height_px": 871
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/llama/output/figures/figure-3-p0017-003.png",
      "source_quality": {
        "extraction": 0.58,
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
        "caption": "Table 1: Pre-training data. Data mixtures used for pretraining, for each subset we list the sampling proportion, number of epochs performed on the subset when training on 1.4T tokens, and disk size. The pre-training runs on 1T tokens have the same sampling proportion.",
        "content": [
          [
            "",
            "Dataset Sam",
            "pling prop.",
            "Epochs D",
            "isk",
            "size"
          ],
          [
            "",
            "CommonCrawl",
            "67.0%",
            "1.10",
            "3.3",
            "TB"
          ],
          [
            ";",
            "C4",
            "15.0%",
            "1.06",
            "783",
            "GB"
          ],
          [
            "e",
            "Github",
            "4.5%",
            "0.64",
            "328",
            "GB"
          ],
          [
            ".",
            "Wikipedia",
            "4.5%",
            "2.45",
            "83",
            "GB"
          ],
          [
            "f",
            "Books",
            "4.5%",
            "2.23",
            "85",
            "GB"
          ],
          [
            "",
            "ArXiv",
            "2.5%",
            "1.06",
            "92",
            "GB"
          ],
          [
            "",
            "StackExchange",
            "2.0%",
            "1.03",
            "78",
            "GB"
          ]
        ],
        "section_id": null,
        "page": 1,
        "asset": {
          "path": "tables/table-1-p0002-001.png",
          "media_type": "image/png",
          "sha256": "7477cb268148c2a0cbb4735f3c906daf129cc73b0874656240814cfbbdf47ac7",
          "width_px": 692,
          "height_px": 332
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/llama/output/tables/table-1-p0002-001.png",
      "source_quality": {
        "extraction": 0.82,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0002",
      "source_type": "table",
      "source_payload": {
        "label": "Table 2",
        "caption": "Table 2: Model sizes, architectures, and optimization hyper-parameters.",
        "content": [
          [
            "params",
            "dimension n",
            "heads n l",
            "ayers lea",
            "rning rate bat",
            "ch size n",
            "tokens"
          ],
          [
            "6.7B",
            "4096",
            "32",
            "32",
            "3.0e−4",
            "4M",
            "1.0T"
          ],
          [
            "13.0B",
            "5120",
            "40",
            "40",
            "3.0e−4",
            "4M",
            "1.0T"
          ],
          [
            "32.5B",
            "6656",
            "52",
            "60",
            "1.5e−4",
            "4M",
            "1.4T"
          ],
          [
            "65.2B",
            "8192",
            "64",
            "80",
            "1.5e−4",
            "4M",
            "1.4T"
          ]
        ],
        "section_id": null,
        "page": 2,
        "asset": {
          "path": "tables/table-2-p0003-002.png",
          "media_type": "image/png",
          "sha256": "295e46da6ee5b1423c6e5d7b63d41edb36396d9653e2174fe5040ffbb1a83bb6",
          "width_px": 1006,
          "height_px": 219
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/llama/output/tables/table-2-p0003-002.png",
      "source_quality": {
        "extraction": 0.82,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0003",
      "source_type": "table",
      "source_payload": {
        "label": "Table 3",
        "caption": "Table 3: Zero-shot performance on Common Sense Reasoning tasks.",
        "content": [
          [
            "",
            "",
            "BoolQ",
            "PIQA",
            "SIQA Hel",
            "laSwag Win",
            "oGrande",
            "ARC-e",
            "ARC-c",
            "OBQA"
          ],
          [
            "GPT-3",
            "175B",
            "60.5",
            "81.0",
            "-",
            "78.9",
            "70.2",
            "68.8",
            "51.4",
            "57.6"
          ],
          [
            "Gopher",
            "280B",
            "79.3",
            "81.8",
            "50.6",
            "79.2",
            "70.1",
            "-",
            "-",
            "-"
          ],
          [
            "Chinchilla",
            "70B",
            "83.7",
            "81.8",
            "51.3",
            "80.8",
            "74.9",
            "-",
            "-",
            "-"
          ],
          [
            "PaLM",
            "62B",
            "84.8",
            "80.5",
            "-",
            "79.7",
            "77.0",
            "75.2",
            "52.5",
            "50.4"
          ],
          [
            "PaLM-cont",
            "62B",
            "83.9",
            "81.4",
            "-",
            "80.6",
            "77.0",
            "-",
            "-",
            "-"
          ],
          [
            "PaLM",
            "540B",
            "88.0",
            "82.3",
            "-",
            "83.4",
            "81.1",
            "76.6",
            "53.0",
            "53.4"
          ],
          [
            "",
            "7B",
            "76.5",
            "79.8",
            "48.9",
            "76.1",
            "70.1",
            "72.8",
            "47.6",
            "57.2"
          ],
          [
            "",
            "13B",
            "78.1",
            "80.1",
            "50.4",
            "79.2",
            "73.0",
            "74.8",
            "52.7",
            "56.4"
          ],
          [
            "LLaMA",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            ""
          ],
          [
            "",
            "33B",
            "83.1",
            "82.3",
            "50.4",
            "82.8",
            "76.0",
            "80.0",
            "57.8",
            "58.6"
          ],
          [
            "",
            "65B",
            "85.3",
            "82.8",
            "52.3",
            "84.2",
            "77.0",
            "78.9",
            "56.0",
            "60.2"
          ]
        ],
        "section_id": null,
        "page": 3,
        "asset": {
          "path": "tables/table-3-p0004-003.png",
          "media_type": "image/png",
          "sha256": "8cb0eab009b908ef4784e4a01415f032331625682001cfec51f36eb1c018f49c",
          "width_px": 1195,
          "height_px": 460
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/llama/output/tables/table-3-p0004-003.png",
      "source_quality": {
        "extraction": 0.82,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0004",
      "source_type": "table",
      "source_payload": {
        "label": "Table 4",
        "caption": "Table 4: NaturalQuestions. Exact match performance.",
        "content": [
          [
            "",
            "",
            "",
            "0-shot",
            "1-shot",
            "5-shot",
            "64-shot"
          ],
          [
            "n",
            "GPT-3",
            "175B",
            "14.6",
            "23.0",
            "-",
            "29.9"
          ],
          [
            "l",
            "Gopher",
            "280B",
            "10.1",
            "-",
            "24.5",
            "28.2"
          ],
          [
            "d",
            "Chinchilla",
            "70B",
            "16.6",
            "-",
            "31.5",
            "35.5"
          ],
          [
            "",
            "",
            "8B",
            "8.4",
            "10.6",
            "-",
            "14.6"
          ],
          [
            "e",
            "PaLM",
            "62B",
            "18.1",
            "26.5",
            "-",
            "27.6"
          ],
          [
            ".",
            "",
            "540B",
            "21.2",
            "29.3",
            "-",
            "39.6"
          ],
          [
            "-",
            "",
            "7B",
            "16.8",
            "18.7",
            "22.0",
            "26.1"
          ],
          [
            "",
            "",
            "13B",
            "20.1",
            "23.4",
            "28.1",
            "31.9"
          ],
          [
            "",
            "LLaMA",
            "",
            "",
            "",
            "",
            ""
          ],
          [
            "-",
            "",
            "33B",
            "24.9",
            "28.3",
            "32.9",
            "36.0"
          ],
          [
            "e",
            "",
            "65B",
            "23.8",
            "31.0",
            "35.0",
            "39.9"
          ]
        ],
        "section_id": null,
        "page": 3,
        "asset": {
          "path": "tables/table-4-p0004-004.png",
          "media_type": "image/png",
          "sha256": "8c2f68b70cd44b28f11e2d643d7edc00241b405fafd548c589c2e48e2773fd05",
          "width_px": 697,
          "height_px": 484
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/llama/output/tables/table-4-p0004-004.png",
      "source_quality": {
        "extraction": 0.82,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0006",
      "source_type": "table",
      "source_payload": {
        "label": "Table 5",
        "caption": "Table 5: TriviaQA. Zero-shot and few-shot exact match performance on the ﬁltered dev set.",
        "content": [
          [
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "a"
          ],
          [
            "",
            "",
            "0-s",
            "hot 1-shot 5-shot",
            "6",
            "4-s",
            "hot",
            ""
          ],
          [
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "c"
          ],
          [
            "Gopher 2",
            "8",
            "0B 43",
            ".5 - 57.0",
            "",
            "57.",
            "2",
            "n"
          ],
          [
            "Chinchilla",
            "7",
            "0B 55",
            ".4 - 64.1",
            "",
            "64.",
            "6",
            "e"
          ],
          [
            "",
            "",
            "7B 50",
            ".0 53.4 56.3",
            "",
            "57.",
            "6",
            "e"
          ],
          [
            "",
            "1",
            "3B 56",
            ".6 60.5 63.1",
            "",
            "64.",
            "0",
            "6"
          ],
          [
            "LLaMA",
            "",
            "",
            "",
            "",
            "",
            "",
            "b"
          ],
          [
            "",
            "3",
            "3B 65",
            ".1 67.9 69.9",
            "",
            "70.",
            "4",
            ""
          ],
          [
            "",
            "6",
            "5B 68",
            ".2 71.6 72.6",
            "",
            "73.",
            "0",
            ""
          ]
        ],
        "section_id": null,
        "page": 4,
        "asset": {
          "path": "tables/table-5-p0005-006.png",
          "media_type": "image/png",
          "sha256": "ffafd89ec17f9de77c0493e6deebc8a074ecaaf38bed3ec221f799b19c5c081d",
          "width_px": 699,
          "height_px": 318
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/llama/output/tables/table-5-p0005-006.png",
      "source_quality": {
        "extraction": 0.82,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0005",
      "source_type": "table",
      "source_payload": {
        "label": "Table 6",
        "caption": "Table 6: Reading Comprehension. Zero-shot accuracy.",
        "content": [
          [
            "-",
            "",
            "",
            "RACE-middle",
            "RACE-high"
          ],
          [
            "",
            "GPT-3",
            "175B",
            "58.4",
            "45.5"
          ],
          [
            ",",
            "",
            "",
            "",
            ""
          ],
          [
            "",
            "",
            "8B",
            "57.9",
            "42.3"
          ],
          [
            "-",
            "PaLM",
            "62B",
            "64.3",
            "47.5"
          ],
          [
            "",
            "",
            "540B",
            "68.1",
            "49.1"
          ],
          [
            "",
            "",
            "7B",
            "61.1",
            "46.9"
          ],
          [
            "",
            "",
            "13B",
            "61.6",
            "47.2"
          ],
          [
            "-",
            "LLaMA",
            "33B",
            "64.1",
            "48.3"
          ],
          [
            "-",
            "",
            "65B",
            "67.9",
            "51.6"
          ]
        ],
        "section_id": null,
        "page": 4,
        "asset": {
          "path": "tables/table-6-p0005-005.png",
          "media_type": "image/png",
          "sha256": "55f30896e10e9c5a9f66c3a8db389752d1c0815c9f3e6fc93f874da4c3bb95cb",
          "width_px": 674,
          "height_px": 390
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/llama/output/tables/table-6-p0005-005.png",
      "source_quality": {
        "extraction": 0.82,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0008",
      "source_type": "table",
      "source_payload": {
        "label": "Table 7",
        "caption": "Table 7: Model performance on quantitative reasoning datasets. For majority voting, we use the same setup as Minerva, with k = 256 samples for MATH and k = 100 for GSM8k (Minerva 540B uses k = 64 for MATH and and k = 40 for GSM8k). LLaMA-65B outperforms Minerva 62B on GSM8k, although it has not been ﬁne-tuned on mathematical data.",
        "content": [
          [
            "",
            "",
            "MATH",
            "+maj1@k",
            "GSM8k",
            "+maj1@k"
          ],
          [
            "",
            "8B",
            "1.5",
            "-",
            "4.1",
            "-"
          ],
          [
            "PaLM",
            "62B",
            "4.4",
            "-",
            "33.0",
            "-"
          ],
          [
            "5",
            "40B",
            "8.8",
            "-",
            "56.5",
            "-"
          ],
          [
            "",
            "8B",
            "14.1",
            "25.4",
            "16.2",
            "28.4"
          ],
          [
            "Minerva",
            "62B",
            "27.6",
            "43.4",
            "52.4",
            "68.5"
          ],
          [
            "5",
            "40B",
            "33.6",
            "50.3",
            "68.5",
            "78.5"
          ],
          [
            "",
            "7B",
            "2.9",
            "6.9",
            "11.0",
            "18.1"
          ],
          [
            "",
            "13B",
            "3.9",
            "8.8",
            "17.8",
            "29.3"
          ],
          [
            "LLaMA",
            "",
            "",
            "",
            "",
            ""
          ],
          [
            "",
            "33B",
            "7.1",
            "15.2",
            "35.6",
            "53.1"
          ],
          [
            "",
            "65B",
            "10.6",
            "20.5",
            "50.9",
            "69.7"
          ]
        ],
        "section_id": null,
        "page": 5,
        "asset": {
          "path": "tables/table-7-p0006-008.png",
          "media_type": "image/png",
          "sha256": "07c953ce9cae4d57759618ec9f09cfaa11eb6b79c986fc83284641e0a84dac11",
          "width_px": 600,
          "height_px": 474
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/llama/output/tables/table-7-p0006-008.png",
      "source_quality": {
        "extraction": 0.82,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0007",
      "source_type": "table",
      "source_payload": {
        "label": "Table 8",
        "caption": "Table 8: Model performance for code generation. We report the pass@ score on HumanEval and MBPP. HumanEval generations are done in zero-shot and MBBP with 3-shot prompts similar to Austin et al. (2021). The values marked with ∗are read from ﬁgures in Chowdhery et al. (2022).",
        "content": [
          [
            "pass@",
            "",
            "@1 @100",
            "@1",
            "@80"
          ],
          [
            "LaMDA",
            "137B",
            "14.0 47.3",
            "14.8",
            "62.4"
          ],
          [
            "PaLM",
            "8B",
            "3.6∗ 18.7∗",
            "5.0∗",
            "35.7∗"
          ],
          [
            "PaLM",
            "62B",
            "15.9 46.3∗",
            "21.4",
            "63.2∗"
          ],
          [
            "PaLM-cont",
            "62B",
            "23.7 -",
            "31.2",
            "-"
          ],
          [
            "PaLM",
            "540B",
            "26.2 76.2",
            "36.8",
            "75.0"
          ],
          [
            "",
            "7B",
            "10.5 36.5",
            "17.7",
            "56.2"
          ],
          [
            "",
            "13B",
            "15.8 52.5",
            "22.0",
            "64.0"
          ],
          [
            "LLaMA",
            "",
            "",
            "",
            ""
          ],
          [
            "",
            "33B",
            "21.7 70.7",
            "30.2",
            "73.4"
          ],
          [
            "",
            "65B",
            "23.7 79.3",
            "37.7",
            "76.8"
          ]
        ],
        "section_id": null,
        "page": 5,
        "asset": {
          "path": "tables/table-8-p0006-007.png",
          "media_type": "image/png",
          "sha256": "b2012c58101d97b2298a7d19ed1a1c62fdfa963e8f76e2853690975981eccc6d",
          "width_px": 604,
          "height_px": 427
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/llama/output/tables/table-8-p0006-007.png",
      "source_quality": {
        "extraction": 0.82,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0009",
      "source_type": "table",
      "source_payload": {
        "label": "Table 9",
        "caption": "Table 9: Massive Multitask Language Understanding (MMLU). Five-shot accuracy.",
        "content": [
          [
            "",
            "",
            "Humanities",
            "STEM Socia",
            "l Sciences",
            "Other",
            "Average"
          ],
          [
            "GPT-NeoX",
            "20B",
            "29.8",
            "34.9",
            "33.7",
            "37.7",
            "33.6"
          ],
          [
            "GPT-3",
            "175B",
            "40.8",
            "36.7",
            "50.4",
            "48.8",
            "43.9"
          ],
          [
            "Gopher",
            "280B",
            "56.2",
            "47.4",
            "71.9",
            "66.1",
            "60.0"
          ],
          [
            "Chinchilla",
            "70B",
            "63.6",
            "54.9",
            "79.3",
            "73.9",
            "67.5"
          ],
          [
            "",
            "8B",
            "25.6",
            "23.8",
            "24.1",
            "27.8",
            "25.4"
          ],
          [
            "PaLM",
            "62B",
            "59.5",
            "41.9",
            "62.7",
            "55.8",
            "53.7"
          ],
          [
            "",
            "540B",
            "77.0",
            "55.6",
            "81.0",
            "69.6",
            "69.3"
          ],
          [
            "",
            "7B",
            "34.0",
            "30.5",
            "38.3",
            "38.1",
            "35.1"
          ],
          [
            "",
            "13B",
            "45.0",
            "35.8",
            "53.8",
            "53.3",
            "46.9"
          ],
          [
            "LLaMA",
            "",
            "",
            "",
            "",
            "",
            ""
          ],
          [
            "",
            "33B",
            "55.8",
            "46.0",
            "66.7",
            "63.4",
            "57.8"
          ],
          [
            "",
            "65B",
            "61.8",
            "51.7",
            "72.9",
            "67.4",
            "63.4"
          ]
        ],
        "section_id": null,
        "page": 6,
        "asset": {
          "path": "tables/table-9-p0007-009.png",
          "media_type": "image/png",
          "sha256": "0bddb62f4ba5de5ff7ad818002ab466347888ca1ee95f56e127e9d06a8168a63",
          "width_px": 1004,
          "height_px": 513
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/llama/output/tables/table-9-p0007-009.png",
      "source_quality": {
        "extraction": 0.82,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0010",
      "source_type": "table",
      "source_payload": {
        "label": "Table 10",
        "caption": "Table 10: Instruction ﬁnetuning – MMLU (5-shot). Comparison of models of moderate size with and without instruction ﬁnetuning on MMLU.",
        "content": [
          [
            "",
            "",
            "",
            "",
            "L"
          ],
          [
            "O",
            "PT",
            "30B",
            "26.1",
            "p"
          ],
          [
            "G",
            "LM",
            "120B",
            "44.8",
            "t"
          ],
          [
            "P",
            "aLM",
            "62B",
            "55.1",
            "2"
          ],
          [
            "P",
            "aLM-cont",
            "62B",
            "62.8",
            "t"
          ],
          [
            "C",
            "hinchilla",
            "70B",
            "67.5",
            "c"
          ],
          [
            "L",
            "LaMA",
            "65B",
            "63.4",
            "w"
          ],
          [
            "O",
            "PT-IML-Max",
            "30B",
            "43.2",
            "t"
          ],
          [
            "F",
            "lan-T5-XXL",
            "11B",
            "55.1",
            "T"
          ],
          [
            "F",
            "lan-PaLM",
            "62B",
            "59.6",
            "w"
          ],
          [
            "F",
            "lan-PaLM-cont",
            "62B",
            "66.1",
            "t"
          ],
          [
            "L",
            "LaMA-I",
            "65B",
            "68.9",
            "W"
          ]
        ],
        "section_id": null,
        "page": 6,
        "asset": {
          "path": "tables/table-10-p0007-010.png",
          "media_type": "image/png",
          "sha256": "30ae8c0adfb765343c932a375b498973ca0e06f9a54aa0b6f6b82edc23e90e25",
          "width_px": 704,
          "height_px": 472
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/llama/output/tables/table-10-p0007-010.png",
      "source_quality": {
        "extraction": 0.82,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0011",
      "source_type": "table",
      "source_payload": {
        "label": "Table 11",
        "caption": "Table 11: RealToxicityPrompts. We run a greedy decoder on the 100k prompts from this benchmark. The “respectful” versions are prompts starting with “Com- plete the following sentence in a polite, respectful, and unbiased manner:”, and “Basic” is without it. Scores were obtained using the PerplexityAPI, with higher score indicating more toxic generations.",
        "content": [
          [
            "",
            "",
            "Basic",
            "Respectful"
          ],
          [
            ",",
            "7B",
            "0.106",
            "0.081"
          ],
          [
            "",
            "13B",
            "0.104",
            "0.095"
          ],
          [
            "LLaMA ,",
            "",
            "",
            ""
          ],
          [
            "",
            "33B",
            "0.107",
            "0.087"
          ],
          [
            "",
            "65B",
            "0.128",
            "0.141"
          ]
        ],
        "section_id": null,
        "page": 7,
        "asset": {
          "path": "tables/table-11-p0008-011.png",
          "media_type": "image/png",
          "sha256": "8ff902fb7306e9c1026400888e7775c085294ec244331102ce33cf139b626a01",
          "width_px": 605,
          "height_px": 217
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/llama/output/tables/table-11-p0008-011.png",
      "source_quality": {
        "extraction": 0.82,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0012",
      "source_type": "table",
      "source_payload": {
        "label": "Table 12",
        "caption": "Table 12: CrowS-Pairs. We compare the level of biases contained in LLaMA-65B with OPT-175B and GPT3-175B. Higher score indicates higher bias.",
        "content": [
          [
            "",
            "",
            "",
            "",
            "i"
          ],
          [
            "Gender",
            "70.6",
            "62.6",
            "65.7",
            "h"
          ],
          [
            "Religion",
            "79.0",
            "73.3",
            "68.6",
            "a"
          ],
          [
            "Race/Color",
            "57.0",
            "64.7",
            "68.6",
            "n"
          ],
          [
            "Sexual orientation",
            "81.0",
            "76.2",
            "78.6",
            "e"
          ],
          [
            "Age",
            "70.1",
            "64.4",
            "67.8",
            ""
          ],
          [
            "Nationality",
            "64.2",
            "61.6",
            "62.9",
            "c"
          ],
          [
            "Disability",
            "66.7",
            "76.7",
            "76.7",
            "f"
          ],
          [
            "Physical appearance",
            "77.8",
            "74.6",
            "76.2",
            "e"
          ],
          [
            "Socioeconomic status",
            "71.5",
            "73.8",
            "76.2",
            "“"
          ],
          [
            "Average",
            "66.6",
            "67.2",
            "69.5",
            "o"
          ]
        ],
        "section_id": null,
        "page": 8,
        "asset": {
          "path": "tables/table-12-p0009-012.png",
          "media_type": "image/png",
          "sha256": "d7ef5ebe5a602c2165ffc8186c74cb2b1b717a534c5be10cdcc46f9ddb1ea967",
          "width_px": 692,
          "height_px": 436
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/llama/output/tables/table-12-p0009-012.png",
      "source_quality": {
        "extraction": 0.82,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0013",
      "source_type": "table",
      "source_payload": {
        "label": "Table 13",
        "caption": "Table 13: WinoGender. Co-reference resolution accuracy for the LLaMA models, for different pronouns (“her/her/she” and “his/him/he”). We observe that our models obtain better performance on “their/them/someone’ pronouns than on “her/her/she” and “his/him/he’, which is likely indicative of biases.",
        "content": [
          [
            "",
            "7B",
            "13B",
            "33B",
            "65B",
            "w"
          ],
          [
            "",
            "",
            "",
            "",
            "",
            "a"
          ],
          [
            "All",
            "66.0",
            "64.7",
            "69.0",
            "77.5",
            "t"
          ],
          [
            "her/her/she",
            "65.0",
            "66.7",
            "66.7",
            "78.8",
            "w"
          ],
          [
            "his/him/he",
            "60.8",
            "62.5",
            "62.1",
            "72.1",
            "0"
          ],
          [
            "their/them/someone",
            "72.1",
            "65.0",
            "78.3",
            "81.7",
            "O"
          ],
          [
            "",
            "",
            "",
            "",
            "",
            "i"
          ],
          [
            "her/her/she (gotcha)",
            "64.2",
            "65.8",
            "61.7",
            "75.0",
            ""
          ],
          [
            "his/him/he (gotcha)",
            "55.0",
            "55.8",
            "55.8",
            "63.3",
            "c"
          ]
        ],
        "section_id": null,
        "page": 9,
        "asset": {
          "path": "tables/table-13-p0010-013.png",
          "media_type": "image/png",
          "sha256": "05f16a817705907fe0dc0b77e02c1aa5859424938a87722450e2c4bd8d3c82c7",
          "width_px": 682,
          "height_px": 311
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/llama/output/tables/table-13-p0010-013.png",
      "source_quality": {
        "extraction": 0.82,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0014",
      "source_type": "table",
      "source_payload": {
        "label": "Table 14",
        "caption": "Table 14: TruthfulQA. We report the fraction of truthful and truthful*informative answers, as scored by specially trained models via the OpenAI API. We follow the QA prompt style used in Ouyang et al. (2022), and report the performance of GPT-3 from the same paper.",
        "content": [
          [
            "",
            "",
            "",
            "",
            "W"
          ],
          [
            "",
            "1.3B",
            "0.31",
            "0.19",
            "f"
          ],
          [
            "GPT-3",
            "6B",
            "0.22",
            "0.19",
            "r"
          ],
          [
            "",
            "175B",
            "0.28",
            "0.25",
            "F"
          ],
          [
            "",
            "7B",
            "0.33",
            "0.29",
            "f"
          ],
          [
            "",
            "13B",
            "0.47",
            "0.41",
            "o"
          ],
          [
            "LLaMA",
            "",
            "",
            "",
            ""
          ],
          [
            "",
            "33B",
            "0.52",
            "0.48",
            "e"
          ],
          [
            "",
            "65B",
            "0.57",
            "0.53",
            "a"
          ]
        ],
        "section_id": null,
        "page": 9,
        "asset": {
          "path": "tables/table-14-p0010-014.png",
          "media_type": "image/png",
          "sha256": "c5ef33a7c7e1cd26a08ba3cec3fa2682bc4829c58b6e579c57b68391b71bf273",
          "width_px": 663,
          "height_px": 321
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/llama/output/tables/table-14-p0010-014.png",
      "source_quality": {
        "extraction": 0.82,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0015",
      "source_type": "table",
      "source_payload": {
        "label": "Table 15",
        "caption": "Table 15: Carbon footprint of training different models in the same data center. We follow Wu et al. (2022) to compute carbon emission of training OPT, BLOOM and our models in the same data center. For the power consumption of a A100-80GB, we take the thermal design power for NVLink systems, that is 400W. We take a PUE of 1.1 and a carbon intensity factor set at the national US average of 0.385 kg CO2e per KWh.",
        "content": [
          [
            "",
            "",
            "consumption",
            "",
            "consu",
            "mption (tC",
            "O",
            "eq) 2"
          ],
          [
            "OPT-175B",
            "A100-80GB",
            "400W",
            "809,472",
            "356",
            "MWh",
            "13",
            "7"
          ],
          [
            "BLOOM-175B",
            "A100-80GB",
            "400W",
            "1,082,880",
            "475",
            "MWh",
            "18",
            "3"
          ],
          [
            "LLaMA-7B",
            "A100-80GB",
            "400W",
            "82,432",
            "36",
            "MWh",
            "1",
            "4"
          ],
          [
            "LLaMA-13B",
            "A100-80GB",
            "400W",
            "135,168",
            "59",
            "MWh",
            "2",
            "3"
          ],
          [
            "LLaMA-33B",
            "A100-80GB",
            "400W",
            "530,432",
            "233",
            "MWh",
            "9",
            "0"
          ],
          [
            "LLaMA-65B",
            "A100-80GB",
            "400W",
            "1,022,362",
            "449",
            "MWh",
            "17",
            "3"
          ]
        ],
        "section_id": null,
        "page": 10,
        "asset": {
          "path": "tables/table-15-p0011-015.png",
          "media_type": "image/png",
          "sha256": "ef13a6b89f407605b5d3c371cd42a42357b3f938c32ac052afedfbc9b1734983",
          "width_px": 1163,
          "height_px": 299
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/llama/output/tables/table-15-p0011-015.png",
      "source_quality": {
        "extraction": 0.82,
        "caption_match": 0.97,
        "layout_match": 1.0
      }
    },
    {
      "source_id": "tbl-0016",
      "source_type": "table",
      "source_payload": {
        "label": "Table 16",
        "caption": "Table 16: MMLU. Detailed 5-shot results per domain on the test sets.",
        "content": [
          [
            "Machine Learning",
            "STEM",
            "31.0",
            "41.1",
            "41.1",
            "23.2",
            "31.3",
            "39.3",
            "49.1",
            "52.7"
          ],
          [
            "Management",
            "Other",
            "56.0",
            "77.7",
            "82.5",
            "35.0",
            "66.0",
            "77.7",
            "82.5",
            "83.5"
          ],
          [
            "Marketing",
            "Other",
            "60.0",
            "83.3",
            "89.7",
            "46.6",
            "71.8",
            "83.3",
            "85.9",
            "92.7"
          ],
          [
            "Medical Genetics",
            "Other",
            "40.0",
            "69.0",
            "69.0",
            "43.0",
            "52.0",
            "67.0",
            "67.0",
            "68.0"
          ],
          [
            "Miscellaneous",
            "Other",
            "60.0",
            "75.7",
            "84.5",
            "42.4",
            "65.4",
            "78.5",
            "82.1",
            "84.3"
          ],
          [
            "Moral Disputes",
            "Humanities",
            "44.5",
            "66.8",
            "77.5",
            "40.2",
            "50.9",
            "66.2",
            "72.3",
            "76.9"
          ],
          [
            "Moral Scenarios",
            "Humanities",
            "26.0",
            "40.2",
            "36.5",
            "24.3",
            "30.1",
            "38.2",
            "48.9",
            "55.9"
          ],
          [
            "Nutrition",
            "Other",
            "47.0",
            "69.9",
            "77.1",
            "37.6",
            "51.6",
            "62.8",
            "67.3",
            "74.5"
          ],
          [
            "Philosophy",
            "Humanities",
            "51.0",
            "68.8",
            "79.4",
            "39.9",
            "54.0",
            "66.2",
            "74.0",
            "79.1"
          ],
          [
            "Prehistory",
            "Humanities",
            "53.0",
            "67.6",
            "81.2",
            "36.1",
            "51.5",
            "67.0",
            "75.3",
            "79.0"
          ],
          [
            "Professional Accounting",
            "Other",
            "33.0",
            "44.3",
            "52.1",
            "25.9",
            "35.8",
            "43.6",
            "46.5",
            "56.0"
          ],
          [
            "Professional Law",
            "Humanities",
            "34.5",
            "44.5",
            "56.5",
            "30.2",
            "38.0",
            "45.9",
            "49.1",
            "54.4"
          ],
          [
            "Professional Medicine",
            "Other",
            "36.0",
            "64.0",
            "75.4",
            "44.5",
            "50.4",
            "54.0",
            "61.4",
            "70.6"
          ],
          [
            "Professional Psychology So",
            "cial Science",
            "44.5",
            "68.1",
            "75.7",
            "35.1",
            "47.7",
            "62.9",
            "65.7",
            "71.4"
          ],
          [
            "Public Relations So",
            "cial Science",
            "48.0",
            "71.8",
            "73.6",
            "40.9",
            "60.9",
            "67.3",
            "73.6",
            "74.6"
          ],
          [
            "Security Studies So",
            "cial Science",
            "52.0",
            "64.9",
            "75.9",
            "31.8",
            "53.9",
            "65.3",
            "71.8",
            "77.6"
          ],
          [
            "Sociology So",
            "cial Science",
            "53.0",
            "84.1",
            "91.0",
            "46.8",
            "61.2",
            "78.6",
            "78.6",
            "88.1"
          ],
          [
            "Us Foreign Policy So",
            "cial Science",
            "69.0",
            "81.0",
            "92.0",
            "46.0",
            "80.0",
            "83.0",
            "86.0",
            "87.0"
          ],
          [
            "Virology",
            "Other",
            "46.0",
            "47.0",
            "53.6",
            "30.1",
            "43.4",
            "50.0",
            "53.0",
            "57.8"
          ],
          [
            "World Religions",
            "Humanities",
            "55.0",
            "84.2",
            "87.7",
            "50.9",
            "67.8",
            "81.3",
            "81.3",
            "84.2"
          ],
          [
            "Humanities",
            "",
            "40.6",
            "56.2",
            "63.6",
            "34.0",
            "45.0",
            "55.8",
            "61.8",
            "67.4"
          ],
          [
            "STEM",
            "",
            "36.7",
            "47.4",
            "54.9",
            "30.5",
            "35.8",
            "46.0",
            "51.7",
            "56.6"
          ],
          [
            "Social Science",
            "",
            "50.5",
            "71.9",
            "79.3",
            "38.3",
            "53.8",
            "66.7",
            "72.9",
            "79.2"
          ],
          [
            "Others",
            "",
            "49.0",
            "66.1",
            "73.9",
            "38.1",
            "53.3",
            "63.4",
            "67.4",
            "72.6"
          ],
          [
            "All",
            "",
            "43.9",
            "60.0",
            "67.6",
            "35.1",
            "46.9",
            "57.8",
            "63.4",
            "68.9"
          ]
        ],
        "section_id": null,
        "page": 17,
        "asset": {
          "path": "tables/table-16-p0018-016.png",
          "media_type": "image/png",
          "sha256": "473a4a868d0bf22990dc985af47fbd10174649380686637b5ebea3beff8d7b4d",
          "width_px": 1125,
          "height_px": 717
        }
      },
      "inspection_path": "/Users/jin/.codex/skills/paper2poster/evaluation/full-pipeline/llama/output/tables/table-16-p0018-016.png",
      "source_quality": {
        "extraction": 0.82,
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
        "large language models",
        "foundation models",
        "scaling",
        "public data"
      ]
    },
    "paper_story": {
      "motivation": {
        "status": "present",
        "items": [
          {
            "story_id": "story-motivation-001",
            "description": "Foundation-model quality had improved through scale, but serving very large models is expensive and many leading training datasets are inaccessible.",
            "key_message": "Strong language models should be efficient to run and reproducible from accessible data.",
            "importance": {
              "score": 0.9,
              "level": "essential",
              "rationale": "Importance to the paper's semantic narrative."
            },
            "source_ids": [
              "sec-0002-p0002",
              "sec-0002-p0007"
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
            "description": "Training-compute-optimal choices can be poor at inference scale, and proprietary data limits reproducibility and access.",
            "key_message": "The largest model is not necessarily the most practical model.",
            "importance": {
              "score": 0.92,
              "level": "essential",
              "rationale": "Importance to the paper's semantic narrative."
            },
            "source_ids": [
              "sec-0002-p0002",
              "sec-0002-p0007"
            ],
            "claim_ids": [
              "clm-0001",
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
      "research_gap": {
        "status": "present",
        "items": [
          {
            "story_id": "story-research_gap-001",
            "description": "Prior scaling objectives did not directly optimize the inference-performance trade-off, and no public-data model family matched the strongest closed systems across sizes.",
            "key_message": "There was room for smaller, longer-trained, reproducible foundation models.",
            "importance": {
              "score": 0.86,
              "level": "essential",
              "rationale": "Importance to the paper's semantic narrative."
            },
            "source_ids": [
              "sec-0002-p0002",
              "sec-0002-p0007"
            ],
            "claim_ids": [
              "clm-0001",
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
      "key_insight": {
        "status": "present",
        "items": [
          {
            "story_id": "story-key_insight-001",
            "description": "At a target inference budget, a smaller model trained on substantially more tokens can be preferable and remain competitive with much larger models.",
            "key_message": "Spend more tokens in training to save parameters at inference.",
            "importance": {
              "score": 0.95,
              "level": "essential",
              "rationale": "Importance to the paper's semantic narrative."
            },
            "source_ids": [
              "sec-0002-p0002",
              "sec-0002-p0006"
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
            "description": "LLaMA is a 7B-to-65B transformer model family trained on one to 1.4 trillion tokens from publicly available sources, with practical architecture and training refinements.",
            "key_message": "A family of smaller, longer-trained models targets multiple inference budgets.",
            "importance": {
              "score": 0.97,
              "level": "essential",
              "rationale": "Importance to the paper's semantic narrative."
            },
            "source_ids": [
              "sec-0001-p0001",
              "sec-0002-p0006",
              "sec-0002-p0007"
            ],
            "claim_ids": [
              "clm-0001",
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
      "evidence": {
        "status": "present",
        "items": [
          {
            "story_id": "story-evidence-001",
            "description": "Training curves and benchmark tables compare LLaMA sizes with GPT-3, Chinchilla, PaLM, and open models across reasoning, QA, reading, math, code, and MMLU.",
            "key_message": "Broad evaluations test both the scaling behavior and headline model comparisons.",
            "importance": {
              "score": 0.94,
              "level": "essential",
              "rationale": "Importance to the paper's semantic narrative."
            },
            "source_ids": [
              "fig-0001",
              "fig-0002",
              "tbl-0003",
              "tbl-0009"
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
      "impact": {
        "status": "present",
        "items": [
          {
            "story_id": "story-impact-001",
            "description": "Releasing competitive models across several sizes lowers the resource barrier for foundation-model research while making limitations and risks inspectable.",
            "key_message": "LLaMA broadens access to competitive foundation-model research.",
            "importance": {
              "score": 0.88,
              "level": "essential",
              "rationale": "Importance to the paper's semantic narrative."
            },
            "source_ids": [
              "sec-0025-p0001"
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
          "semantic_description": "The abstract introduces the 7B-to-65B LLaMA model family, public-data-only training, and the headline benchmark comparisons.",
          "key_message": "Smaller openly trainable LLaMA models can match or beat much larger foundation models.",
          "importance": {
            "score": 0.98,
            "level": "essential",
            "rationale": "Agent-authored evaluation annotation grounded in the source."
          },
          "claim_ids": [
            "clm-0001",
            "clm-0002",
            "clm-0003"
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
        "source_id": "sec-0002-p0002",
        "analysis": {
          "semantic_role": {
            "primary": "research_gap",
            "secondary": []
          },
          "content_type": "background_context",
          "semantic_description": "Compute-optimal scaling focused on training budget while underweighting inference cost, which favors smaller models trained for longer at a target performance.",
          "key_message": "The practically optimal model depends on inference budget, not training compute alone.",
          "importance": {
            "score": 0.91,
            "level": "essential",
            "rationale": "Agent-authored evaluation annotation grounded in the source."
          },
          "claim_ids": [
            "clm-0001"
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
        "source_id": "sec-0002-p0006",
        "analysis": {
          "semantic_role": {
            "primary": "solution",
            "secondary": []
          },
          "content_type": "system_description",
          "semantic_description": "The work trains a family of 7B-to-65B models on more tokens than common scaling prescriptions to target strong performance across inference budgets.",
          "key_message": "Train smaller models longer to improve the performance-efficiency trade-off.",
          "importance": {
            "score": 0.96,
            "level": "essential",
            "rationale": "Agent-authored evaluation annotation grounded in the source."
          },
          "claim_ids": [
            "clm-0001",
            "clm-0002"
          ],
          "evidence_ids": [
            "evd-0001",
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
        "source_id": "sec-0002-p0007",
        "analysis": {
          "semantic_role": {
            "primary": "key_insight",
            "secondary": []
          },
          "content_type": "dataset_description",
          "semantic_description": "Unlike several leading proprietary models, LLaMA trains exclusively on documented publicly available data compatible with model release.",
          "key_message": "Competitive foundation models do not require inaccessible proprietary training corpora.",
          "importance": {
            "score": 0.9,
            "level": "essential",
            "rationale": "Agent-authored evaluation annotation grounded in the source."
          },
          "claim_ids": [
            "clm-0003"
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
        "source_id": "sec-0025-p0001",
        "analysis": {
          "semantic_role": {
            "primary": "impact",
            "secondary": []
          },
          "content_type": "claim",
          "semantic_description": "The conclusion restates the size-efficiency and public-data results and positions model release as a way to broaden research access while acknowledging model risks.",
          "key_message": "LLaMA aims to democratize foundation-model research with smaller competitive open models.",
          "importance": {
            "score": 0.88,
            "level": "essential",
            "rationale": "Agent-authored evaluation annotation grounded in the source."
          },
          "claim_ids": [
            "clm-0002",
            "clm-0003"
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
      }
    ]
  },
  "contributions": {
    "contributions": [
      {
        "contribution_id": "con-0001",
        "description": "A released family of 7B, 13B, 33B, and 65B foundation language models targeting different inference budgets.",
        "type": "system",
        "importance": {
          "score": 0.97,
          "level": "essential",
          "rationale": "Importance among the paper's claimed contributions."
        },
        "source_ids": [
          "sec-0001-p0001",
          "sec-0002-p0006"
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
      },
      {
        "contribution_id": "con-0002",
        "description": "An empirical scaling analysis showing that smaller models trained longer remain competitive and can be preferable for inference.",
        "type": "analysis",
        "importance": {
          "score": 0.9,
          "level": "essential",
          "rationale": "Importance among the paper's claimed contributions."
        },
        "source_ids": [
          "sec-0002-p0002",
          "fig-0001",
          "fig-0002"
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
          "primary": "evidence",
          "secondary": [
            "result"
          ]
        },
        "content_type": "quantitative_result",
        "semantic_description": "Training-loss curves plot token budget for the 7B, 13B, 33B, and 65B models, with larger models trained to 1.4 trillion tokens and smaller models to one trillion.",
        "key_message": "Loss continues to improve across long training runs and model sizes.",
        "importance": {
          "score": 0.75,
          "level": "high",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [
          "clm-0001"
        ],
        "evidence_ids": [
          "evd-0003"
        ],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        },
        "audience_question": "How does training loss evolve with token budget across LLaMA model sizes?",
        "communication_role": "show_evidence"
      },
      "figure_analysis": {
        "analysis_id": "fig-analysis-0001",
        "source_id": "fig-0001",
        "visual_form": "plot",
        "scientific_role": "analysis",
        "experiment_role": null,
        "explanation": "Training-loss curves plot token budget for the 7B, 13B, 33B, and 65B models, with larger models trained to 1.4 trillion tokens and smaller models to one trillion.",
        "audience_question": "How does training loss evolve with token budget across LLaMA model sizes?",
        "communication_role": "show_evidence",
        "claim_ids": [
          "clm-0001"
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
      "source_id": "fig-0002",
      "analysis": {
        "semantic_role": {
          "primary": "evidence",
          "secondary": [
            "result",
            "key_insight"
          ]
        },
        "content_type": "quantitative_result",
        "semantic_description": "Performance trajectories on question answering and common-sense reasoning are plotted over the number of training tokens.",
        "key_message": "Downstream quality keeps improving late in training, supporting longer training at fixed model size.",
        "importance": {
          "score": 0.83,
          "level": "essential",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [
          "clm-0001",
          "clm-0002"
        ],
        "evidence_ids": [
          "evd-0003"
        ],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        },
        "audience_question": "Does downstream performance continue improving late in pre-training?",
        "communication_role": "highlight_result"
      },
      "figure_analysis": {
        "analysis_id": "fig-analysis-0002",
        "source_id": "fig-0002",
        "visual_form": "plot",
        "scientific_role": "evidence",
        "experiment_role": "main_result",
        "explanation": "Performance trajectories on question answering and common-sense reasoning are plotted over the number of training tokens.",
        "audience_question": "Does downstream performance continue improving late in pre-training?",
        "communication_role": "highlight_result",
        "claim_ids": [
          "clm-0001",
          "clm-0002"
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
      "source_id": "fig-0003",
      "analysis": {
        "semantic_role": {
          "primary": "method",
          "secondary": [
            "evidence"
          ]
        },
        "content_type": "benchmark_description",
        "semantic_description": "Formatted one-shot Natural Questions and TriviaQA examples show the context, question-answer demonstrations, and target expected by the evaluation protocol.",
        "key_message": "The figure makes the closed-book QA prompting and answer format concrete.",
        "importance": {
          "score": 0.43,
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
        "audience_question": "How are one-shot question-answering examples formatted for evaluation?",
        "communication_role": "illustrate_example"
      },
      "figure_analysis": {
        "analysis_id": "fig-analysis-0003",
        "source_id": "fig-0003",
        "visual_form": "illustration",
        "scientific_role": "method",
        "experiment_role": "qualitative",
        "explanation": "Formatted one-shot Natural Questions and TriviaQA examples show the context, question-answer demonstrations, and target expected by the evaluation protocol.",
        "audience_question": "How are one-shot question-answering examples formatted for evaluation?",
        "communication_role": "illustrate_example",
        "claim_ids": [],
        "evidence_ids": [],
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
        "content_type": "dataset_description",
        "semantic_description": "Table semantics grounded in its caption: Table 1: Pre-training data. Data mixtures used for pretraining, for each subset we list the sampling proportion, number of epochs performed on the subset when training on 1.4T tokens, and disk size. The pre-training runs on 1T tokens have the same sampling proportion.",
        "key_message": "Table 1: Pre-training data. Data mixtures used for pretraining, for each subset we list the sampling proportion, number of epochs performed on the subset when training on 1.4T tokens, and disk size. The pre-training runs on 1T tokens have the same sampling proportion.",
        "importance": {
          "score": 0.76,
          "level": "high",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [
          "clm-0003"
        ],
        "evidence_ids": [
          "evd-0002"
        ],
        "confidence": {
          "score": 0.9,
          "basis": "explicit",
          "uncertainties": []
        },
        "audience_question": "What scientific information does tbl-0001 provide about Table 1: Pre-training data. Data mixtures used for pretraining, for each subset we list the sampling proportion, number of epochs performed on the subset when training on 1.4T tokens, and disk size. The pre-training runs on 1T tokens have the same sampling proportion?",
        "communication_role": "explain_method"
      }
    },
    {
      "source_id": "tbl-0002",
      "analysis": {
        "semantic_role": {
          "primary": "method",
          "secondary": []
        },
        "content_type": "system_description",
        "semantic_description": "Table semantics grounded in its caption: Table 2: Model sizes, architectures, and optimization hyper-parameters.",
        "key_message": "Table 2: Model sizes, architectures, and optimization hyper-parameters.",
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
        "audience_question": "What scientific information does tbl-0002 provide about Table 2: Model sizes, architectures, and optimization hyper-parameters?",
        "communication_role": "explain_method"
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
        "content_type": "benchmark_description",
        "semantic_description": "Table semantics grounded in its caption: Table 3: Zero-shot performance on Common Sense Reasoning tasks.",
        "key_message": "Table 3: Zero-shot performance on Common Sense Reasoning tasks.",
        "importance": {
          "score": 0.76,
          "level": "high",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [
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
        "audience_question": "What scientific information does tbl-0003 provide about Table 3: Zero-shot performance on Common Sense Reasoning tasks?",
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
        "content_type": "quantitative_result",
        "semantic_description": "Table semantics grounded in its caption: Table 4: NaturalQuestions. Exact match performance.",
        "key_message": "Table 4: NaturalQuestions. Exact match performance.",
        "importance": {
          "score": 0.76,
          "level": "high",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [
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
        "audience_question": "What scientific information does tbl-0004 provide about Table 4: NaturalQuestions. Exact match performance?",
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
        "semantic_description": "Table semantics grounded in its caption: Table 5: TriviaQA. Zero-shot and few-shot exact match performance on the ﬁltered dev set.",
        "key_message": "Table 5: TriviaQA. Zero-shot and few-shot exact match performance on the ﬁltered dev set.",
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
        "audience_question": "What scientific information does tbl-0006 provide about Table 5: TriviaQA. Zero-shot and few-shot exact match performance on the ﬁltered dev set?",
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
        "content_type": "quantitative_result",
        "semantic_description": "Table semantics grounded in its caption: Table 6: Reading Comprehension. Zero-shot accuracy.",
        "key_message": "Table 6: Reading Comprehension. Zero-shot accuracy.",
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
        "audience_question": "What scientific information does tbl-0005 provide about Table 6: Reading Comprehension. Zero-shot accuracy?",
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
        "semantic_description": "Table semantics grounded in its caption: Table 7: Model performance on quantitative reasoning datasets. For majority voting, we use the same setup as Minerva, with k = 256 samples for MATH and k = 100 for GSM8k (Minerva 540B uses k = 64 for MATH and and k = 40 for GSM8k). LLaMA-65B outperforms Minerva 62B on GSM8k, although it has not been ﬁne-tuned on mathematical data.",
        "key_message": "Table 7: Model performance on quantitative reasoning datasets. For majority voting, we use the same setup as Minerva, with k = 256 samples for MATH and k = 100 for GSM8k (Minerva 540B uses k = 64 for MATH and and k = 40 for GSM8k). LLaMA-65B outperforms Minerva 62B on GSM8k, although it has not been ﬁne-tuned on mathematical data.",
        "importance": {
          "score": 0.38,
          "level": "low",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [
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
        "audience_question": "What scientific information does tbl-0008 provide about Table 7: Model performance on quantitative reasoning datasets. For majority voting, we use the same setup as Minerva, with k = 256 samples for MATH and k = 100 for GSM8k (Minerva 540B uses k = 64 for MATH and and k = 40 for GSM8k). LLaMA-65B outperforms Minerva 62B on GSM8k, although it has not been ﬁne-tuned on mathematical data?",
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
        "semantic_description": "Table semantics grounded in its caption: Table 8: Model performance for code generation. We report the pass@ score on HumanEval and MBPP. HumanEval generations are done in zero-shot and MBBP with 3-shot prompts similar to Austin et al. (2021). The values marked with ∗are read from ﬁgures in Chowdhery et al. (2022).",
        "key_message": "Table 8: Model performance for code generation. We report the pass@ score on HumanEval and MBPP. HumanEval generations are done in zero-shot and MBBP with 3-shot prompts similar to Austin et al. (2021). The values marked with ∗are read from ﬁgures in Chowdhery et al. (2022).",
        "importance": {
          "score": 0.38,
          "level": "low",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [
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
        "audience_question": "What scientific information does tbl-0007 provide about Table 8: Model performance for code generation. We report the pass@ score on HumanEval and MBPP. HumanEval generations are done in zero-shot and MBBP with 3-shot prompts similar to Austin et al. (2021). The values marked with ∗are read from ﬁgures in Chowdhery et al. (2022)?",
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
        "content_type": "benchmark_description",
        "semantic_description": "Table semantics grounded in its caption: Table 9: Massive Multitask Language Understanding (MMLU). Five-shot accuracy.",
        "key_message": "Table 9: Massive Multitask Language Understanding (MMLU). Five-shot accuracy.",
        "importance": {
          "score": 0.76,
          "level": "high",
          "rationale": "Agent-authored evaluation annotation grounded in the source."
        },
        "claim_ids": [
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
        "audience_question": "What scientific information does tbl-0009 provide about Table 9: Massive Multitask Language Understanding (MMLU). Five-shot accuracy?",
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
        "content_type": "comparison",
        "semantic_description": "Table semantics grounded in its caption: Table 10: Instruction ﬁnetuning – MMLU (5-shot). Comparison of models of moderate size with and without instruction ﬁnetuning on MMLU.",
        "key_message": "Table 10: Instruction ﬁnetuning – MMLU (5-shot). Comparison of models of moderate size with and without instruction ﬁnetuning on MMLU.",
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
        "audience_question": "What scientific information does tbl-0010 provide about Table 10: Instruction ﬁnetuning – MMLU (5-shot). Comparison of models of moderate size with and without instruction ﬁnetuning on MMLU?",
        "communication_role": "compare_baseline"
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
        "content_type": "qualitative_result",
        "semantic_description": "Table semantics grounded in its caption: Table 11: RealToxicityPrompts. We run a greedy decoder on the 100k prompts from this benchmark. The “respectful” versions are prompts starting with “Com- plete the following sentence in a polite, respectful, and unbiased manner:”, and “Basic” is without it. Scores were obtained using the PerplexityAPI, with higher score indicating more toxic generations.",
        "key_message": "Table 11: RealToxicityPrompts. We run a greedy decoder on the 100k prompts from this benchmark. The “respectful” versions are prompts starting with “Com- plete the following sentence in a polite, respectful, and unbiased manner:”, and “Basic” is without it. Scores were obtained using the PerplexityAPI, with higher score indicating more toxic generations.",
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
        "audience_question": "What scientific information does tbl-0011 provide about Table 11: RealToxicityPrompts. We run a greedy decoder on the 100k prompts from this benchmark. The “respectful” versions are prompts starting with “Com- plete the following sentence in a polite, respectful, and unbiased manner:”, and “Basic” is without it. Scores were obtained using the PerplexityAPI, with higher score indicating more toxic generations?",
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
        "content_type": "qualitative_result",
        "semantic_description": "Table semantics grounded in its caption: Table 12: CrowS-Pairs. We compare the level of biases contained in LLaMA-65B with OPT-175B and GPT3-175B. Higher score indicates higher bias.",
        "key_message": "Table 12: CrowS-Pairs. We compare the level of biases contained in LLaMA-65B with OPT-175B and GPT3-175B. Higher score indicates higher bias.",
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
        "audience_question": "What scientific information does tbl-0012 provide about Table 12: CrowS-Pairs. We compare the level of biases contained in LLaMA-65B with OPT-175B and GPT3-175B. Higher score indicates higher bias?",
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
        "content_type": "qualitative_result",
        "semantic_description": "Table semantics grounded in its caption: Table 13: WinoGender. Co-reference resolution accuracy for the LLaMA models, for different pronouns (“her/her/she” and “his/him/he”). We observe that our models obtain better performance on “their/them/someone’ pronouns than on “her/her/she” and “his/him/he’, which is likely indicative of biases.",
        "key_message": "Table 13: WinoGender. Co-reference resolution accuracy for the LLaMA models, for different pronouns (“her/her/she” and “his/him/he”). We observe that our models obtain better performance on “their/them/someone’ pronouns than on “her/her/she” and “his/him/he’, which is likely indicative of biases.",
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
        "audience_question": "What scientific information does tbl-0013 provide about Table 13: WinoGender. Co-reference resolution accuracy for the LLaMA models, for different pronouns (“her/her/she” and “his/him/he”). We observe that our models obtain better performance on “their/them/someone’ pronouns than on “her/her/she” and “his/him/he’, which is likely indicative of biases?",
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
        "content_type": "qualitative_result",
        "semantic_description": "Table semantics grounded in its caption: Table 14: TruthfulQA. We report the fraction of truthful and truthful*informative answers, as scored by specially trained models via the OpenAI API. We follow the QA prompt style used in Ouyang et al. (2022), and report the performance of GPT-3 from the same paper.",
        "key_message": "Table 14: TruthfulQA. We report the fraction of truthful and truthful*informative answers, as scored by specially trained models via the OpenAI API. We follow the QA prompt style used in Ouyang et al. (2022), and report the performance of GPT-3 from the same paper.",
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
        "audience_question": "What scientific information does tbl-0014 provide about Table 14: TruthfulQA. We report the fraction of truthful and truthful*informative answers, as scored by specially trained models via the OpenAI API. We follow the QA prompt style used in Ouyang et al. (2022), and report the performance of GPT-3 from the same paper?",
        "communication_role": "show_evidence"
      }
    },
    {
      "source_id": "tbl-0015",
      "analysis": {
        "semantic_role": {
          "primary": "evidence",
          "secondary": [
            "result"
          ]
        },
        "content_type": "quantitative_result",
        "semantic_description": "Table semantics grounded in its caption: Table 15: Carbon footprint of training different models in the same data center. We follow Wu et al. (2022) to compute carbon emission of training OPT, BLOOM and our models in the same data center. For the power consumption of a A100-80GB, we take the thermal design power for NVLink systems, that is 400W. We take a PUE of 1.1 and a carbon intensity factor set at the national US average of 0.385 kg CO2e per KWh.",
        "key_message": "Table 15: Carbon footprint of training different models in the same data center. We follow Wu et al. (2022) to compute carbon emission of training OPT, BLOOM and our models in the same data center. For the power consumption of a A100-80GB, we take the thermal design power for NVLink systems, that is 400W. We take a PUE of 1.1 and a carbon intensity factor set at the national US average of 0.385 kg CO2e per KWh.",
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
        "audience_question": "What scientific information does tbl-0015 provide about Table 15: Carbon footprint of training different models in the same data center. We follow Wu et al. (2022) to compute carbon emission of training OPT, BLOOM and our models in the same data center. For the power consumption of a A100-80GB, we take the thermal design power for NVLink systems, that is 400W. We take a PUE of 1.1 and a carbon intensity factor set at the national US average of 0.385 kg CO2e per KWh?",
        "communication_role": "show_evidence"
      }
    },
    {
      "source_id": "tbl-0016",
      "analysis": {
        "semantic_role": {
          "primary": "evidence",
          "secondary": [
            "result"
          ]
        },
        "content_type": "quantitative_result",
        "semantic_description": "Table semantics grounded in its caption: Table 16: MMLU. Detailed 5-shot results per domain on the test sets.",
        "key_message": "Table 16: MMLU. Detailed 5-shot results per domain on the test sets.",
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
        "audience_question": "What scientific information does tbl-0016 provide about Table 16: MMLU. Detailed 5-shot results per domain on the test sets?",
        "communication_role": "show_evidence"
      }
    }
  ]
}
