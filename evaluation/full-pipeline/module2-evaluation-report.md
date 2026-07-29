# Module 2 Figure/Table 语义传播评测报告

生成时间：2026-07-28T12:38:56.197095+00:00

## 评测范围

使用三篇真实论文的 Module 1 产物，完整回放 Module 2 的 prompt → save → build → validate 工作流。语义响应快照由运行 Skill 的 Agent 基于原文与图像编写；未调用任何外部 LLM API。本轮重点验证 `visual_form`、`scientific_role`、`experiment_role`、`audience_question` 和 `communication_role`。

测试论文：

- Agent 论文：[REACT: SYNERGIZING REASONING AND ACTING IN LANGUAGE MODELS](https://arxiv.org/abs/2210.03629)
- CV 论文：[Deep Residual Learning for Image Recognition](https://arxiv.org/abs/1512.03385)
- LLM 论文：[LLaMA: Open and Efﬁcient Foundation Language Models](https://arxiv.org/abs/2302.13971)

## 结果摘要

| 类型 | 论文 | Schema | Artifact status | Figure 覆盖 | 语义检查 | Poster 就绪度 |
|---|---|---:|---:|---:|---:|---:|
| Agent 论文 | REACT: SYNERGIZING REASONING AND ACTING IN LANGUAGE MODELS | PASS | degraded | PASS | 2/2 | 100.0/100 |
| CV 论文 | Deep Residual Learning for Image Recognition | PASS | degraded | PASS | 2/2 | 100.0/100 |
| LLM 论文 | LLaMA: Open and Efﬁcient Foundation Language Models | PASS | complete | PASS | 1/1 | 100.0/100 |

总计：3/3 份输出通过 Schema 与跨引用校验；5/5 个代表图的视觉、科学、实验与传播语义联合检查通过；3/3 份边界探针被正确拒绝。

## Figure 语义检查

| 论文类型 | Source | visual_form | scientific_role | experiment_role | communication_role | content_type | 结果 |
|---|---|---|---|---|---|---|---:|
| Agent 论文 | fig-0001 | illustration | key_insight | qualitative | illustrate_example | qualitative_result | PASS |
| Agent 论文 | fig-0002 | plot | analysis | ablation | show_evidence | ablation | PASS |
| CV 论文 | fig-0002 | diagram | key_insight | null | explain_method | method_description | PASS |
| CV 论文 | fig-0004 | plot | evidence | main_result | compare_baseline | comparison | PASS |
| LLM 论文 | fig-0002 | plot | evidence | main_result | highlight_result | quantitative_result | PASS |

各项分别检查：

- visual_form：5/5 通过。
- scientific_role：5/5 通过。
- experiment_role：5/5 通过。
- communication_role：5/5 通过。
- audience_question 非空：5/5 通过。

代表性组合包括：

- ReAct 消融曲线：`plot / analysis / ablation / show_evidence`。
- ResNet 残差块：`diagram / key_insight / null / explain_method`。
- ResNet 主结果曲线：`plot / evidence / main_result / compare_baseline`。
- ReAct 轨迹示例：`illustration / key_insight / qualitative / illustrate_example`。

## Poster Planning 唯一输入检查

- Agent 论文：PASS；22 个重要内容元素，15 个重要视觉元素。
- CV 论文：PASS；27 个重要内容元素，21 个重要视觉元素。
- LLM 论文：PASS；24 个重要内容元素，19 个重要视觉元素。

三份输出都能仅凭 `semantic_representation.json` 解析 paper story、contributions、重要内容、视觉资产、claim 和 evidence 关系，不需要 Module 3 重新打开 `paper_representation.json`。因此作为 Poster Planning 输入总体合格。Module 2 提供重要性、观众问题和传播作用，Module 3 再独立决定最终呈现方式。

## 主要发现

- 3/3 输出通过 JSON Schema、source reference、claim/evidence reference 和本地资产完整性校验。
- Agent 与 CV 输入继承了 Module 1 的 `CORRUPT_TEXT_BLOCKS_DROPPED` warning，因此 artifact status 为 `degraded`；LLM 输入为 `complete`。该 warning 未破坏本次引用、图像或 Poster Planning contract。
- 15/15 figures 与 40/40 tables 都进入统一 `content_elements`；所有 figure 都有对应 `figure_analysis`。
- Validator 已检查 scientific role 与统一 semantic role 的兼容性，并检查 experiment role 与 content type 的一致性。
- Figure/Table 均包含 `audience_question` 与 `communication_role`；Validator 还检查传播作用与统一语义角色是否兼容。
- 向每份语义输出注入 `poster_layout`、`columns` 和 `font_size` 的边界探针均被 `MODULE_BOUNDARY_VIOLATION` 拒绝。
- `content_type=ablation` 必须对应 `experiment_role=ablation`，避免同一实验类型在不同字段中互相矛盾。
- 7 个 paper story 槽位均有 source_id；贡献与 claims 也均有可解析的原文或视觉来源。
- `importance`、`key_message`、`audience_question`、`communication_role` 和本地 asset 引用足以让 Module 3 选择候选并自行规划呈现方式。

## 后续建议

1. 为 `graph`、`table`、`image`、`equation` 和 `comparison_chart` 补充专门的真实论文回归样本。
2. 继续积累 experiment_role 为 `robustness`、`error_analysis` 和 `dataset_statistics` 的金标图。
3. 增加真正只读取 `semantic_representation.json` 的 Module 3 contract regression test，固定检查 story、重要视觉、claims 与 evidence 是否可独立解析。
4. 如果需要兼容旧 artifact，应提供显式迁移器；不要在 validator 中静默猜测 `visual_type` 或 `poster_usage` 的迁移语义。

## 限制

这是一次有原文依据的单次 Agent 评测，不是跨模型、跨随机种子的统计基准。表格已检查协议覆盖和 source grounding；细粒度人工语义审查集中在 figures。`experiment_role=null` 表示当前枚举没有可靠适用标签，不代表该 Figure 完全不涉及实验。
