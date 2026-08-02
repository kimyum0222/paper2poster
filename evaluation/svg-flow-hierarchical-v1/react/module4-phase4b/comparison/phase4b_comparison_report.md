# react Phase 4B-2 确定性对比报告

本报告只陈述 hash、结构、几何、Typography 与可读性信号；未自动判断哪个版本更美观。所有比较图左侧为冻结 Baseline，右侧为 Hierarchical。

## Preview 与对比图

- Baseline：`evaluation/svg-flow-hierarchical-v1/react/module4-phase4b/comparison/baseline_preview.png`
- Hierarchical：`evaluation/svg-flow-hierarchical-v1/react/module4-phase4b/comparison/hierarchical_preview.png`
- Side-by-side：`evaluation/svg-flow-hierarchical-v1/react/module4-phase4b/comparison/side_by_side.png`
- Header/Left/Center/Right crops 均在同一相对 Canvas 区域生成，没有单边调整。

## 模板不变量

- Template Selection 新旧均为 `central_hero_v2`。
- Source Template SHA-256：`b2210d428646991700446e29edc85072641024544e4951876ca6e68b96cfc63e`；Canvas、蓝色主色、Header、白色三栏、边框和圆角契约保持。

## 内容层级

- Baseline：4 legacy Sections / 11 unified blocks；长 prose 1。
- Hierarchical：4 Macro / 14 Subsection / 20 Primitive；长 prose 0。
- 独立 Bullet 11，平均 12.3636 words；Steps 3；Comparison items 4。

## Visual Assignment

- `fig-0001`：`Reason, Act, Observe` → `Method / ReAct Trajectory`；面积比 `1.787955`；readable `True / True`。
- `tbl-0001`：`What the Evidence Supports` → `Experiments & Results / Knowledge Tasks`；面积比 `0.972883`；readable `True / True`。
- `tbl-0002`：`Use the Loop, Keep the Limits` → `Discussion / Failure Modes`；面积比 `0.97203`；readable `True / True`。

## Geometry 与 Typography

- `left-flow` used/remaining：Baseline `690.0 / 0.0`；Hierarchical `581.0627 / 108.9373` mm。
- `center-flow` used/remaining：Baseline `580.1551 / 109.8449`；Hierarchical `648.9228 / 41.0772` mm。
- `right-flow` used/remaining：Baseline `401.0673 / 288.9327`；Hierarchical `418.3821 / 271.6179` mm。
- 最低字号：Baseline `28.0 pt`；Hierarchical `20.0 pt`。Authors 自适应为 `62.0 pt`。
- Alignment contract：`passed`；overflow/overlap checks 由 Phase 2/4A reports 透传为 passed。

## Warnings

- `SOURCE_OWNED_STROKE_PAINTED_BOUNDS`：Immutable blue-v2 column strokes extend 0.75 unit past the A0 bottom edge; Phase 4A preserved the validated runtime skeleton and added no strokes. 

## 人工必须判断

是否仍像 Abstract、层级是否利于扫读、Visual 内部文字在 A0 距离是否可读、中央 Hero 与两侧栏是否平衡、是否产生 Dashboard 感，以及底边 stroke warning 是否肉眼可见。

## 阶段边界

未修改 Poster/Layout/Typography/Runtime/模板 SVG 或 Frozen Baseline；未运行 Visual Critic、Revision Plan、Refinement Loop 或 Module 5；未开始 LLaMA。
