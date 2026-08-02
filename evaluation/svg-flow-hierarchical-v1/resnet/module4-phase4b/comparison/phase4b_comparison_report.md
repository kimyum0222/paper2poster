# ResNet Phase 4B-2 完整确定性对比报告

本报告只陈述 hash、结构、几何、Typography 与可读性信号。程序未自动判断哪个版本更美观。所有比较图左侧为冻结 Baseline，右侧为 Hierarchical。

## 1. Preview 与对比图

- Baseline Preview：`evaluation/svg-flow-hierarchical-v1/resnet/module4-phase4b/comparison/baseline_preview.png`
- Hierarchical Preview：`evaluation/svg-flow-hierarchical-v1/resnet/module4-phase4b/comparison/hierarchical_preview.png`
- Side-by-side：`evaluation/svg-flow-hierarchical-v1/resnet/module4-phase4b/comparison/side_by_side.png`
- Header：`evaluation/svg-flow-hierarchical-v1/resnet/module4-phase4b/comparison/header_comparison.png`
- Left column：`evaluation/svg-flow-hierarchical-v1/resnet/module4-phase4b/comparison/left_column_comparison.png`
- Center column：`evaluation/svg-flow-hierarchical-v1/resnet/module4-phase4b/comparison/center_column_comparison.png`
- Right column：`evaluation/svg-flow-hierarchical-v1/resnet/module4-phase4b/comparison/right_column_comparison.png`

新旧源 Preview 均为 7022×4967。所有 crop 使用相同 Canvas 相对区域；没有单独裁剪、缩放、留白、锐化或重渲染。

## 2. 模板不变量

- Template Selection：新旧均为 `method_heavy_v2`，selection changed=`false`。
- Source Template SHA-256：`186ac28b731fd13b70c6a1cac928a91a93c37476a6b83710d5a0d63f91e59b8a`，新旧一致。
- Canvas `1189×841 mm`、蓝色主色 `#244f88`、Header 基础表面、白色三栏正文面板、三栏 topology、边框和圆角契约一致。
- Runtime Template 是派生 artifact，新旧 hash 不同不代表 source template 改变。

## 3. Alignment 修复结果

- Poster Title：1/1 `center/middle`；Authors：1/1 `center/middle`。
- 4/4 Macro Section 标题为 `center/middle`。
- 12/12 Subsection 标题为 `left/start`。Bullet、short lede、body 和 Annotation 均为 `left/start`。
- 4/4 Caption 使用 `caption` token，alignment 为 `center/middle`。
- Authors 为 `72.0 pt`，没有旧 `88 pt` patch。
- Renderer 对 `52` 个 Text Layout block 的 alignment override 数量为 `0`；全部使用 `flow_text_layout_verbatim`。

## 4. 内容层级差异

- Baseline：4 个 legacy Section、12 个统一 Content Block；没有 Subsection 或 Structured Primitive。
- Hierarchical：4 Macro、12 Subsection、24 Primitive。
- Macro 标题：`Background; Method; Experiments & Results; Discussion`。
- Primitive types：`{"bullet_list": 3, "comparison": 1, "evidence_interpretation": 2, "example_box": 1, "figure": 4, "figure_annotation": 3, "figure_caption": 4, "numbered_steps": 1, "short_lede": 4, "takeaway": 1}`。
- 长 prose `2 → 0`；独立 Bullet `0 → 7`，新版平均 `12.1429` words。
- Numbered Steps `0 → 2`；Comparison `0 → 1 primitive / 2 items`；Example Box `0 → 1`；Evidence Interpretation `0 → 2`。
- Caption/Annotation/Interpretation 独立性 validator：`passed`。是否提供足够不同的信息仍需人工判断。

## 5. Visual Assignment 差异

- `fig-0001`：`Transfer, Scope, Takeaway` → `Background / The Degradation Problem`；面积 `37182.4042 → 36241.1080 mm²`；display aspect `2.651684 → 2.651685`；bundle height `147.5171 → 157.1534 mm`；readable `true / true`。
- `fig-0002`：`Learn the Residual` → `Method / Residual Block`；面积 `141420.4122 → 139043.6720 mm²`；display aspect `1.588710 → 1.588709`；bundle height `315.4062 → 327.6176 mm`；readable `true / true`。
- `fig-0004`：`Evidence: Optimization and Accuracy` → `Experiments & Results / Optimization`；面积 `30287.3514 → 29466.0354 mm²`；display aspect `2.834484 → 2.834484`；bundle height `132.4716 → 145.5186 mm`；readable `true / true`。
- `tbl-0003`：`Evidence: Optimization and Accuracy` → `Experiments & Results / ImageNet Benchmarks`；面积 `74083.8194 → 72074.8660 mm²`；display aspect `1.158809 → 1.158809`；bundle height `281.9476 → 264.7073 mm`；readable `true / true`。

四个新版 assignment 均匹配指定 Macro/Subsection。每个 Visual 的新旧 caption、annotation、bbox、display/source aspect ratio、readable size 与 Figure bundle bbox 已写入 `deterministic_comparison.json`。

## 6. Geometry 与 Typography

- `left-flow` used/remaining：Baseline `690.0 / 0.0`；Hierarchical `546.7808 / 143.2192 mm`。
- `center-flow` used/remaining：Baseline `582.7155 / 107.2845`；Hierarchical `615.1947 / 74.8053 mm`。
- `right-flow` used/remaining：Baseline `647.9419 / 42.0581`；Hierarchical `689.568 / 0.432 mm`。
- 最低字号：Baseline `28.0 pt`；Hierarchical `20.0 pt`。
- Title `96/96 pt`；Authors `88/72 pt`；legacy/Macro title `48/48 pt`；新版 Subsection `30 pt`。
- Macro bbox 数 `4`，Subsection bbox 数 `12`，Primitive bbox 数 `24`。
- 两者 overflow=0、overlap=0、Canvas geometry check passed。Flow Layout 继续是新版最终几何真值。

## 7. 两项 warning

- `COLUMN_NEAR_CAPACITY`：Hierarchical right-flow `689.568 / 690.0 mm`，remaining `0.432 mm`。本阶段未修复。
- `SOURCE_OWNED_STROKE_PAINTED_BOUNDS`：冻结蓝色 v2 列面板原始 `1.5` stroke 在底边理论外扩 `0.75` unit。新旧 source template 相同，本阶段未修复。

## 8. 自动检查不能判断

- 是否仍像 Abstract，是否存在信息重复，Bullet/Steps/Comparison 是否真正改善扫读。
- Visual 内部文字在实际 A0 观看距离下是否可读；面积略有变化是否可接受。
- 左栏剩余 143.2192 mm 与右栏仅余 0.432 mm 是否造成失衡或拥挤。
- Macro/Subsection 分割是否过密、是否产生小卡片或 Dashboard 感。
- Caption、Annotation 和 Interpretation 虽已结构分离，语义信息是否真正互补。
- 底边 stroke warning 是否肉眼可见，以及是否需要回到 Phase 2 增加安全余量。

完整 37 题可填写清单见 `human_review_checklist.md`。

## 9. 阶段边界

- 未修改任何 SVG、Layout、Typography、Runtime Template、Renderer、source template 或冻结 Baseline。
- 未重新渲染正文或调整 Preview。
- 未运行 Visual Critic、Revision Plan 或 Refinement Loop。
- 尚未推广到 ReAct/LLaMA；Module 5 尚未开始。
