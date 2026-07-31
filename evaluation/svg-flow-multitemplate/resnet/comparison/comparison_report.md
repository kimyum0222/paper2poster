# ResNet SVG Flow Pilot 对比报告

本报告只陈述确定性指标与可见结构差异，不对审美优劣作程序结论。

## 输入一致性

- 可直接核验的共享 ResNet 输入一致：`true`。
- 正式 baseline 直接记录 `poster_spec`、`poster_content`、`poster_assets` hash；未直接记录 `poster_narrative` hash，该上游链路只能通过相同 `document_id` 与 `poster_spec` hash 核验。
- Figure source_id 一致：`true`。
- Figure 文件 hash 一致：`true`。

## 确定性指标

| 指标 | Current baseline | SVG Flow |
|---|---:|---:|
| Section 数量 | 4 | 4 |
| 文字词数 | 112 | 112 |
| Visual 数量 | 4 | 4 |
| Visual 实际面积 (mm²) | 105180.60 | 220121.88 |
| Hero focal ratio | 0.4773 | 0.6518 |
| Effective image coverage | 0.8650 | 0.8880 |
| 几何空白比例 | 0.4591 | 0.2400 |
| 近白像素比例 | 0.2625 | 0.7235 |
| 最低字号 (pt) | 18.0 | 28.0 |
| Overflow 数量 | 0 | 0 |
| Validation | passed | passed |

### Section occupancy

- Baseline：`{"poster-sec-001": 0.544073, "poster-sec-002": 0.449203, "poster-sec-003": 0.352702, "poster-sec-004": 0.529519}`
- SVG Flow：`{"poster-sec-001": 0.8395, "poster-sec-002": 0.7921, "poster-sec-003": 0.5252, "poster-sec-004": 0.6766}`

### Visual 实际面积

- Baseline：`{"fig-0001": 4522.7386, "fig-0002": 79844.6194, "fig-0004": 6039.7712, "tbl-0003": 14773.4689}`
- SVG Flow：`{"fig-0001": 37182.4042, "fig-0002": 121859.892, "fig-0004": 35006.391, "tbl-0003": 26073.195}`

## 受控内容压缩

- 无文字压缩。

未压缩内容保持原 `source_ids`、`claim_ids`、`evidence_ids` 与 content block lineage；Flow Full Validation 独立检查最终 SVG。

## 可能改善的指标或结构

- Hero Figure 在所属板块中的面积占比提高；需人工确认主视觉层级是否更清晰。
- 平均图片有效覆盖率提高，超宽表格使用了更完整的可用宽度。
- 已选 Visual 的实际显示总面积增加。

## 可能退化的指标或结构

- 没有检测到确定性指标退化。

## 必须人工视觉判断

- 三栏阅读顺序、主次层级与扫读路径是否自然。
- 白色正文 surface 与论文截图白底的融合是否协调。
- Hero 与其他已选 Figure/Table 的相对尺度是否便于阅读。
- 空白是否形成有意的节奏，还是显得内容不足。
- 标题换行、Section bar、边框和配色是否符合目标展示环境。

## Artifact hash

- Baseline：`{"manifest": "d1ed851aa375e0dbb0a4d369cc878943b67963682945775490819ee62f6bf1cd", "preview": "264786df2b82fc95b239849b83d7039501fd52b5a2c3024032b2ee5eae77417c", "report": "6561d748e93d19d0c2e25c961a2dd627ca113733c6503bec3f25e74589fba106", "svg": "2d2849d8b918de1aef83132acf251e4165575da8aa10890657ef6db817e83d06"}`
- SVG Flow：`{"manifest": "9e8a6cdff55abf184070e9481001bc7abef2cf52ce4e393ef79c8dd7f5cb504b", "preview": "62ae5d1b18eeb69609dde06cb346bad39abcc29a40ae35c7ebf9e6751841b50f", "report": "8d0287df4382b7e980a34463a311ed5fde71e16603c26421014220029a8d36d7", "svg": "503b4f88c8282e0a7883db8d43fbaea11275413ca9297399ab4001f1459e9efb"}`
