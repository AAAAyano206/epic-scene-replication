# G49 第二代方法报告（g2，qwerty-query-warp v2.0.0）

**结论：FAIL_OR_NOT_SUPPORTED。方向控制 0/3 种子、0/9 条达到预注册门槛；按预注册停止该机制族，不扩片、不改验收、不再生成第二代同族参数。** 9/9 任务回收并哈希核对；独立协调端盲评代理看帧（`reviewer_type=agent`），非用户或真人验收。**跨模板待验证。**

## 1. 问题与冻结输入

同一四秒原创几何场景（H3 fl2va）：加入显式带符号滚转条件后，生成是否真把同一辆警车翻向指定一侧，同时保持摄影外观、单车单金库（手轮唯一）、正确首触/回弹/倒扣长滑时序？预注册见 [README.md](README.md)；g1 的 0/9、失败机制与审片见 [g1-method-report.md](g1-method-report.md)。g2 输入、种子（`9653171/9653172/9653173`）、三臂配对（zero / correct / reversed）、14 步、`flow_shift=3.8`、原片 1344×768×107、审片前 96 帧裁 `rows 72:696` 成 1344×624、24 fps、4×慢放 384 帧、验收字段与门全部**未改**。

- `g2-plan.json` sha256 `3d48569deccb8920ee866a8f503fa5409877cfd7b8f2045c023801ecc08b584c`；policy `controller/policy-v2.json` sha256 `e2fbdd1e56af7cc822ba8e711c0e213175671b6ae780f97acc4695eb99e782aa`。
- `h3/qwerty_guidance.py` v2.0.0 sha256 `dd6cefff569e98a23b7c94feafd9cd03e33bbd5a70748bf17805b1f89759ac9e`；correct/ reversed warp NPZ sha256 `e181d88b…7f71` / `e9c249b1…e7d`（完整见 plan 与 `evidence/qlog-stats.json`）。
- 几何参考只影响条件映射，不把参考 RGB 写进 warp。所有方向、接触与时序结论来自生成片解码后的独立盲评，不来自文件名、控制标签或提示词。

## 2. 相对第一代改了什么（真实失败 → 新算法）

g1 的 6 条 active take 虽真实生效（每步 50 层），但实测 **99.41%–99.93% 的 attention 通道**被替换成从首帧拷来的 query；首帧不可见/新露出的车体用 `kind=3` 首帧背景格硬填，导致重影、多层黑车板、撕裂，zero 则仍逆时针并晚落顶。因此 g2 不再只调幅值/系数，而是改选择机制与可见性来源：

1. **按 head 的 top-25% 相对语义通道预算**：每头独立选择语义分数最高的 25% query 通道（`128→32` 通道/头），其余 75% 保留原 query。实测每步 `semantic_channel_fraction=0.25`（g1 为 0.994–0.999）。
2. **前向重投影可见性门**：仅 `kind=0`（车体 token）且 `map_dist_tok ≤ 1.0` 的目标格才被 warp；更远/新露出格保持原生生成，不再强填。correct 有 3355 个 `kind=0` 目标格，仅保留 **2460（73.3%）**、跳过 895（26.7%）；reversed 3479 中保留 **2645（76.0%）**、跳过 834（24.0%）。
3. **仍保留的近似与风险（已测）**：`kind=3` 首帧背景填空未废除：correct/reversed 分别仍有 285/305 个这类格被填，`effective_warp_cells` 为 2745/2950（=保留车体格+背景填空格）。说明 v2 只是显著减少而非根除“用首帧不可见内容猜后续”的问题。时间映射沿用 `round(t·107/32)`（t=1..31 支撑帧 3..95），32 latent 与 107 帧仍非一一对应；这是已知近似，不在 g2 修改变量内。第二版仍是自研近似，不是 QWERTY 论文原码。

## 3. 实跑与机制生效证据

- 提交 9 / 回收 9 / 技术失败 0 / 内容失败 9 / 合格 0；无自动重试。总墙钟 **858 s（14.3 min，2026-12-24 02:26:10–02:40:28 UTC）**，9 个 take 任务内部生成时钟合计 **2196 s**（239–248 s/个），A 单路、B 三路并行（所有同种子三臂都同机配对；资源细节脱敏为节点 A/B）。
- **zero 臂是确定性控制复现**：g2-zero-s1/s2/s3 与原 g1-zero-s1/s2/s3 的原始与 96 帧媒体 sha256 字节级相同，只计控制复现、不计新增独立种子；g2 的三臂配对结构仍完整。
- **生效已在实际运行中验证**（不是安装自述）：6 条 active take 的每次 `qwerty_step` 全是 `semantic_channel_fraction=0.25`；前 5/14 步 `warped_layers=50`、后 9 步 0、`fallback_layers=0`、无静默回退；correct qlog `effective_warp_cells=2745`、reversed `2950`；guidance_version 与 sha 为 v2.0.0 实跑值。逐 take 原始 `*.qwerty.jsonl` 已归档到 `evidence/qlog/`，统计 `evidence/qlog-stats.json`。
- 审片证据链：协调端代理先按盲名看 `ready-g2/`（随机盲名 g2-v01…v09）写 `.runtime/g49/director-g2.md`；执行方仅把其逐字观测编码成盲评 JSON（方向/四结构字段/置信度/摄影外观），**审片者未读映射、未看控制标签**。每盲名证据落公开 `review_evidence/g2-v01…v09.json`，哈希绑定到 `evidence/g2-round.json`；本次 9/9 `signed_roll_evidence_sha256` 非空且 direction/confidence 与评审一致（g1 的归档补救见 g1 报告与 `review_evidence/INDEX.json`，g1 原始 `g1-round.json` 不改）。冻结 G48 机器门只做橙色候选/低置信等技术标记，方向与结构由盲评决定；两者互相独立记录。

## 4. 结果（全部 9 条否决）

审片协议/时间窗见 README §4：物理正确为画面顺时针；逆时针为反向；F40/41 首触、F42–46 弹离、F47–50 再触并完全倒扣承重、F56–84 倒扣长滑。**全体无一条在目标窗倒扣承重或形成倒扣长滑；zero 全部逆时针；active 仍变形/重影/时序错。**

| 盲名（解盲） | 种子 | 冻结机器门（橙光候选等） | 独立盲评方向/置信 | 结构/外观否决点（审片原文摘要） |
| --- | --- | --- | --- | --- |
| v01（zero-s2） | 9653172 | FAIL：F85 橙光候选 385 px | 逆时针 / 中（审片原文“中高”） | 相对稳定但手轮重复、车门异常打开、后段底盘上方异常橙光；F49 侧向未倒扣承重，F56 还未长滑 |
| v02（zero-s3） | 9653173 | FAIL：F78 橙光候选 147 px | 逆时针 / 中（“中高”） | 相对稳定但车门异常打开、后段异常橙光；F49 未倒扣承重，F56 未长滑 |
| v03（correct-s1） | 9653171 | FAIL：低置信/结构 fail；无橙光候选（峰值 12 px） | 完整方向弃判（局部 F40–54 可见顺时针露底盘后翻过头）/ low | 车尾灯架重叠；倾角先回摆后翻过头、姿态不连续；单视/接触时序/外观结构拒绝 |
| v04（reversed-s2） | 9653172 | FAIL：结构/外观 fail；无橙光候选（峰值 89 px） | 逆时针 / medium（条件匹配反向臂） | F34–46 门、车顶与车尾变形；F49 仍侧立、F56 后才落下；外观/时序拒绝 |
| v05（correct-s3） | 9653173 | FAIL：低置信/结构 fail；无橙光候选（峰值 14 px） | 整体偏逆时针但轮廓不连续，方向弃判 / low | F24–40 后部重复车体/拉丝；F49 未承重；外观结构拒绝 |
| v06（reversed-s3） | 9653173 | FAIL：低置信/结构 fail（橙光机器峰值仅 1 px，未达候选阈值，但审片见晚段橙光）/ low | 偏逆时针但尾部轮廓无法连续跟踪，方向弃判 / low | 后部重复车体/拉丝、晚段橙光；F49 未承重；闸门低置信未通过 |
| v07（reversed-s1） | 9653171 | FAIL：低置信/结构 fail；无橙光候选（峰值 3 px） | 不能算稳定单向翻滚（急翻后反向回摆）/ low，弃判 | F34–40 露底盘后 F44–50 反向回摆露车顶，F56 仍竖立；门框/尾部形变；落顶失败 |
| v08（correct-s2） | 9653172 | FAIL：F70 橙光候选 193 px；结构 fail | **逆时针 / medium**（与 correct 条件相反） | F34–46 门、车顶车尾变形；F49 侧立、F56 后落下；侧面多出手轮、后段抛轮；外观/时序拒绝 |
| v09（zero-s1） | 9653171 | FAIL：结构 fail；无橙光候选（峰值 26 px） | 逆时针 / 中（“中高”） | 相对稳定但手轮重复；F49 侧向未倒扣承重，F56 未长滑 |

补充：g2 **correct** 三片中 v03/v05 方向弃判、v08 观察到逆时针；即使 v03 有局部顺时针露底盘片段，也未形成全程稳定方向或正确承重/滑行，不能算通过。g2 **reversed** 的 v04 达到反向预期逆时针（medium）但外观与落顶时序失败；v06/v07 低置信弃判；reversed 仅作诊断不算成片。g2 **zero** 三片仍全部逆时针、缺预注册承重/长滑，其中 s1 与 g1 字节级相同仍是零控复现；三片都未通过结构门槛。冻结机器橙光门只标出 v01/v02/v08（≥120 px），但审片另记 v06 晚段橙光；机器漏标不改变人工代理的摄影拒绝。

**汇总**：`evidence/g2-round.json` → `verdict=FAIL_OR_NOT_SUPPORTED`，`control_claim_supported=false`，`per_seed` 三个种子 correct/reversed/both 全 false，`failure_keys` 见证据 JSON。审片证据与媒体绑定全 9/9；draft 的 g2 盲评输入归档于 [review/g2-review.json](review/g2-review.json)（sha256 `7679c984c59915636233b71ca143d9151744bc014fd771885fd8421cc84d4b96`）。g2 `signed_roll_evidence_unbound_or_mismatch` 键若出现仅因低置信反向臂使用合并命名 `signed_roll_evidence_low_or_unbound`；文件绑定本身 9/9 成功，不是归档故障。

## 5. 对照、代价与结论

- **改算法是否挽救？** 机制层确有改善：语义通道替换从 99.4–99.9% 降到 25%，实际生效层/步一致，部分 active 片能跨帧辨认同一翻滚车体；但结构/外观仍失败（门/尾/灯架形变、重复车体、多手轮、抛轮、异常橙光），落顶/承重/长滑时序仍不可能通过，correct 甚至有片观察到逆时针。比较基线是 g1 同种子同输入的 0/9 与既有 zero 参考，不是“看起来更像参考”的主观印象。
- **成本**：g2 生成回收墙钟 14.3 min；9 个 take 均 4 s 原始时长、审片 96 帧；合格成片秒数 **0 s**。g1 最终报告更正后的技术口径同：9/9 可解码、技术失败 0、内容失败 9（6 active + 3 zero 均未达门）、合格 0。
- **决策**：按预注册，复评仍等价失败 → **停止该机制族（query-warp 风格首帧 token 替换 + 仅调比例/距离门），保留完整负结果，不扩片、不改验收、不再做第三代同族盲调系数。** 后续只有在引入不同信息来源或约束（如真正可观测的逐帧结构条件而非首帧 token 回填）时才值得重开；跨模板未做，标待验证。
- 全部可复跑：`h3/qwerty_guidance.py`、`tools/geometry_maps.py`、`controller/loop.py`、输入/计划/环境哈希绑定在 plan 与 `evidence/`；公开影片：[g2 三臂三列原速](review/compare-g2-grid.mp4) · [4×慢放](review/compare-g2-grid-slow4x.mp4) · 种子配对 `review/compare-g2-seed{1,2,3}(-slow4x).mp4`；逐片 `media/g2-*-96.mp4` 与 `-slow4x.mp4`，原始 `takes/g2-*.mp4`。非用户/非人体验收。
