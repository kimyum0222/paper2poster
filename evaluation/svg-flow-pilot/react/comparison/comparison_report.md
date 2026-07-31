# ReAct SVG Flow Pilot 对比报告

本报告只陈述确定性指标与可见结构差异，不对审美优劣作程序结论。

## 输入一致性

- 可直接核验的共享 ReAct 输入一致：`true`。
- 正式 baseline 直接记录 `poster_spec`、`poster_content`、`poster_assets` hash；未直接记录 `poster_narrative` hash，该上游链路只能通过相同 `document_id` 与 `poster_spec` hash 核验。
- Figure source_id 一致：`true`。
- Figure 文件 hash 一致：`true`。

## 确定性指标

| 指标 | Current baseline | SVG Flow |
|---|---:|---:|
| Section 数量 | 4 | 4 |
| 文字词数 | 75 | 75 |
| Visual 数量 | 3 | 3 |
| Visual 实际面积 (mm²) | 58579.58 | 193607.71 |
| Hero focal ratio | 0.3738 | 0.6273 |
| Effective image coverage | 0.8000 | 0.9689 |
| 几何空白比例 | 0.5966 | 0.2304 |
| 近白像素比例 | 0.0890 | 0.7014 |
| 最低字号 (pt) | 18.0 | 28.0 |
| Overflow 数量 | 0 | 0 |
| Validation | passed | passed |

### Section occupancy

- Baseline：`{"poster-sec-001": 0.546205, "poster-sec-002": 0.140509, "poster-sec-003": 0.381612, "poster-sec-004": 0.325178}`
- SVG Flow：`{"poster-sec-001": 0.8448, "poster-sec-002": 0.5841, "poster-sec-003": 0.7559, "poster-sec-004": 0.6799}`

### Visual 实际面积

- Baseline：`{"fig-0001": 24729.4739, "tbl-0001": 31304.5416, "tbl-0002": 2545.5615}`
- SVG Flow：`{"fig-0001": 101631.979, "tbl-0001": 72376.634, "tbl-0002": 19599.0989}`

## 受控内容压缩

- 无文字压缩。

未压缩内容保持原 `source_ids`、`claim_ids`、`evidence_ids` 与 content block lineage；Flow Full Validation 独立检查最终 SVG。

## 可能改善的指标或结构

- Hero Figure 在所属板块中的面积占比提高；需人工确认主视觉层级是否更清晰。
- 平均图片有效覆盖率提高，超宽表格使用了更完整的可用宽度。
- 三个已选 Visual 的实际显示总面积增加。

## 可能退化的指标或结构

- 没有检测到确定性指标退化。

## 必须人工视觉判断

- 三栏阅读顺序、主次层级与扫读路径是否自然。
- 白色正文 surface 与论文截图白底的融合是否协调。
- Hero、结果表格与 Failure table 的相对尺度是否便于阅读。
- 空白是否形成有意的节奏，还是显得内容不足。
- 标题换行、Section bar、边框和配色是否符合目标展示环境。

## Artifact hash

- Baseline：`{"manifest": "619de3b639429cb02790526cb4a9b3f402278eca0a32d7558ec642430767d0f4", "preview": "1ca1705bddcce1b9b6176bdfcd2febbc8857f040b3af2cf716c30d6171cadb94", "report": "2553208ec905a099f9b2094a6978d8cb0a871157856a70bf86eacaf8a6f74e6b", "svg": "175126c6b8ae015b4b5abea99af4087108d5c5f03fd89652cc5e889b3b974373"}`
- SVG Flow：`{"manifest": "14b9f628a908017a5a62de0cbdf35bfccedfcf365165fc2303839927c1580b0f", "preview": "360ae91593bc14456cdf3a165967d73084d9d72a8cb139ca930d5aff62be5d0e", "report": "742c9caced3b6cf5a00e1e0e9e512059d4d0b0095ff13789ddddd9958040a20c", "svg": "eacd3c42b0ba078bcf7f81a39c9a370e544070cdbbfc618ce597c67b2b814bc3"}`
