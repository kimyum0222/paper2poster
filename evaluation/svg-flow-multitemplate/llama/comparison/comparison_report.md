# LLaMA SVG Flow Pilot 对比报告

本报告只陈述确定性指标与可见结构差异，不对审美优劣作程序结论。

## 输入一致性

- 可直接核验的共享 LLaMA 输入一致：`true`。
- 正式 baseline 直接记录 `poster_spec`、`poster_content`、`poster_assets` hash；未直接记录 `poster_narrative` hash，该上游链路只能通过相同 `document_id` 与 `poster_spec` hash 核验。
- Figure source_id 一致：`true`。
- Figure 文件 hash 一致：`true`。

## 确定性指标

| 指标 | Current baseline | SVG Flow |
|---|---:|---:|
| Section 数量 | 5 | 5 |
| 文字词数 | 78 | 78 |
| Visual 数量 | 2 | 2 |
| Visual 实际面积 (mm²) | 161413.59 | 167662.73 |
| Hero focal ratio | 0.3940 | 0.6401 |
| Effective image coverage | 0.9234 | 0.8639 |
| 几何空白比例 | 0.5263 | 0.2953 |
| 近白像素比例 | 0.1396 | 0.7065 |
| 最低字号 (pt) | 18.0 | 28.0 |
| Overflow 数量 | 0 | 0 |
| Validation | passed | passed |

### Section occupancy

- Baseline：`{"poster-sec-001": 0.519293, "poster-sec-002": 0.34283, "poster-sec-003": 0.255065, "poster-sec-004": 0.219076, "poster-sec-005": 0.422644}`
- SVG Flow：`{"poster-sec-001": 0.7442, "poster-sec-002": 0.5154, "poster-sec-003": 0.6863, "poster-sec-004": 0.5866, "poster-sec-005": 0.6945}`

### Visual 实际面积

- Baseline：`{"fig-0002": 130738.3926, "tbl-0003": 30675.2002}`
- SVG Flow：`{"fig-0002": 77488.884, "tbl-0003": 90173.8464}`

## 受控内容压缩

- 无文字压缩。

未压缩内容保持原 `source_ids`、`claim_ids`、`evidence_ids` 与 content block lineage；Flow Full Validation 独立检查最终 SVG。

## 可能改善的指标或结构

- Hero Figure 在所属板块中的面积占比提高；需人工确认主视觉层级是否更清晰。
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

- Baseline：`{"manifest": "fd8aa509c857d902c72330cb8148ec8f345797f7bbd11843e28649360ac3eb08", "preview": "4698d407a65ca730b40430ec80561fb1a3e716a639b5c856aa46fba51f91ba5a", "report": "3022509386b3b6e67a2002b54f0e499589ece60c6217227e966686f89cca03dd", "svg": "38b5eb8caa6eae9ec831a1f477c2552befb08e83d12af6010ee01fb1488cc8f0"}`
- SVG Flow：`{"manifest": "004e39d68c0b2e1d003e11de679bf79e5e42f5ea722fd2adf5d292025cc237e7", "preview": "9e7a7bb239bfcb2e196206a158d0579de31535a2f7e9f90dfa6312180885a58c", "report": "10d181dc9e2f010bbc066079390baea2d707ac96495ba5852d1f0da168c74b7b", "svg": "94e58793736b7bfa6f9f3145327c488145d9d7b1c39b783013dd26dd29a2714e"}`
