# G48：离散实例/源帧条件与可执行研究闭环——两轮机制否定、PRS 族实测与停止线

> **G49 显著勘误（2026-12-24；历史原文与旧标签原样保留，本条优先）**：本报告及 `evidence/round-p3-tr.json`、`round-p3-tr-shuf*.json`、`round-p4-tr-zero.json` 等历史记录中 `roll_direction_matches_geometry = pass` / “翻滚方向正确/PASS”**均为错判，现更正为 FAIL（翻滚方向与物理参考相反）**。按解码后可见事实：物理参考 `identity.mp4` F24–34 底盘朝镜头，车尾连线按画面坐标**顺时针**立起；F40/41 首次局部触地，F42–46 弹离，F47–50 再次触地并完全倒扣承重，F56–84 倒扣长滑；**F40 不能当作已平躺**。G48 `p3-tr-s1` F40–56 车顶朝镜头、车尾连线**逆时针**，F49 仍露出金库两个手轮，故其方向字段应为 fail；`p3-tr-shuf`、`p4-tr-zero` 同线。由此原结论“PRS-TR 仅余单手轮/落顶时序/橙光”须补为“**同时翻滚方向错误**”；PRS / PRS-TR 停止线不变且证据更强。旧数据文件为绑定历史证据不改写，本勘误作为现行解读。G49 已按导演补充独立重判并实跑，见 [G49 预注册与结果](../2026-12-24-g49/README.md)。

**截至 2026-12-24 01:53 +08，本轮没有得到达到验收的成片；PRS / PRS-TR 族停止，policy-v5 只剩下一方向/停止线，无自动可执行下一轮。** 全部通过判据仍是 `tools/evaluate.py` 的冻结机器门 + 人工可复核的结构四字段（`single_vehicle_single_vault`、`single_handwheel`、`roll_direction_matches_geometry`、`roof_contact_timing`）+ 晚段橙光候选；任一硬项失败即 FAIL，证据不足 ABSTAIN，不做平均分。**结构字段没有自动检测器，下列结构判断全部是研究代理目检（reviewer_type=agent），不是用户验收、不是真人盲审。** 用户已独立看过 p3-tr，确认黄绿块减弱但旧动作未改。

## 1. 直接可看的结果（每轮原速 / 4×慢放 / 并排）

并排视频：左列 = 同种子无适配器裸 H3（bare），右列 = 该轮成片；每行一个种子。图来自审片同款 96 帧 1344×624 裁切版（由原始 1344×768×107 帧 `takes/` 的下 72 px 生成，原始文件保留）。

| 轮 | 机制 / 规划来源 | 结果（独立门） | 原速成片（96 帧） | 4× 慢放 | 并排（原速 / 慢放） |
| --- | --- | --- | --- | --- | --- |
| bare b1 ×3 | 冻结 H3 无适配器 | s1 无橙光候选；s2 435 px@F85、s3 169 px@F76 FAIL；非通过样本 | [s1](media/bare-s1-96.mp4) [s2](media/bare-s2-96.mp4) [s3](media/bare-s3-96.mp4) | [s1](media/bare-s1-slow4x.mp4) [s2](media/bare-s2-slow4x.mp4) [s3](media/bare-s3-slow4x.mp4) | 作为左列 |
| c1 | CPFA 前向速度适配器（agent 规划，manual） | 3/3 FAIL：全段噪点/重影/结构破碎，三片结构字段全 fail；s3 271 px@F79 | [s1](media/c1-s1-96.mp4) [s2](media/c1-s2-96.mp4) [s3](media/c1-s3-96.mp4) | [s1](media/c1-s1-slow4x.mp4) [s2](media/c1-s2-slow4x.mp4) [s3](media/c1-s3-slow4x.mp4) | [原速](review/compare-bare-vs-c1.mp4) / [慢放](review/compare-bare-vs-c1-slow4x.mp4) |
| c2z ×3 | CPFA 零条件对照（manual） | 3/3 FAIL，时间轴/适配器无有效改善，崩溃重影持续 | [s1](media/c2z-s1-96.mp4) [s2](media/c2z-s2-96.mp4) [s3](media/c2z-s3-96.mp4) | [s1](media/c2z-s1-slow4x.mp4) [s2](media/c2z-s2-slow4x.mp4) [s3](media/c2z-s3-slow4x.mp4) | [原速](review/compare-bare-vs-c2z.mp4) / [慢放](review/compare-bare-vs-c2z-slow4x.mp4) |
| c2s ×3 | CPFA 打乱条件对照（manual） | 3/3 FAIL，与 c2z/c1 同类噪点/重影/结构破碎 | [s1](media/c2s-s1-96.mp4) [s2](media/c2s-s2-96.mp4) [s3](media/c2s-s3-96.mp4) | [s1](media/c2s-s1-slow4x.mp4) [s2](media/c2s-s2-slow4x.mp4) [s3](media/c2s-s3-slow4x.mp4) | [原速](review/compare-bare-vs-c2s.mp4) / [慢放](review/compare-bare-vs-c2s-slow4x.mp4) |
| p2b ×3 | H-PRS 满步逆向能量梯度（manual，policy-v3 之前的旧规则） | 3/3 FAIL：摄影结构可辨但出现绿黄偏色块、点阵/网格纹理、条纹重影；双手轮、落顶偏晚；s2/s3 晚段橙光候选 | [s1](media/p2b-s1-96.mp4) [s2](media/p2b-s2-96.mp4) [s3](media/p2b-s3-96.mp4) | [s1](media/p2b-s1-slow4x.mp4) [s2](media/p2b-s2-slow4x.mp4) [s3](media/p2b-s3-slow4x.mp4) | [原速](review/compare-bare-vs-p2b.mp4) / [慢放](review/compare-bare-vs-p2b-slow4x.mp4) |
| p3-tr ×3 | **H-PRS-TR-v3：PRS 信赖域 + 目标正确性门控 + 伪影回滚**；agent 实现，人工 `plan --round p3-tr --mode prs-tr`，**planned_spec role=manual、policy=null，不是策略自主发起** | **3/3 FAIL**：黄绿块/点阵/重影显著减少；`single_vehicle_single_vault`、`roll_direction_matches_geometry` PASS；`single_handwheel`、`roof_contact_timing` 仍全 fail；s2 409 px@F85、s3 553 px@F79 橙光候选，s1 无 | [s1](media/p3-tr-s1-96.mp4) [s2](media/p3-tr-s2-96.mp4) [s3](media/p3-tr-s3-96.mp4) | [s1](media/p3-tr-s1-slow4x.mp4) [s2](media/p3-tr-s2-slow4x.mp4) [s3](media/p3-tr-s3-slow4x.mp4) | [原速](review/compare-bare-vs-p3-tr.mp4) / [慢放](review/compare-bare-vs-p3-tr-slow4x.mp4) |
| p3-tr-shuf（种子9653171，s1）+ p3-tr-shuf-bc（种子9653172/9653173，本文件名 s1/s2） | P3 时间打乱 TR 梯度对照；**manual 规划（policy=null）**；不追认为 policy 发起 | **3/3 FAIL**：三片均单警车/单金库、翻滚向右；但均双手轮、落顶偏晚。橙光：种子9653171 无候选(29px@F71)；9653172 `386px@F85` 候选；9653173 `648px@F76` 候选。证据 `evidence/round-p3-tr-shuf.json`（sha `c2af4c9b…`）与 `evidence/round-p3-tr-shuf-bc.json`（sha `22b23e1e…`），均 reviewer_type=agent、policy=null | [9653171](media/p3-tr-shuf-s1-96.mp4) [9653172](media/p3-tr-shuf-bc-s1-96.mp4) [9653173](media/p3-tr-shuf-bc-s2-96.mp4) | [9653171](media/p3-tr-shuf-s1-slow4x.mp4) [9653172](media/p3-tr-shuf-bc-s1-slow4x.mp4) [9653173](media/p3-tr-shuf-bc-s2-slow4x.mp4) | 9653171 [原速](review/compare-bare-vs-p3-tr-shuf.mp4) / [慢放](review/compare-bare-vs-p3-tr-shuf-slow4x.mp4)；9653172/73 [原速](review/compare-bare-vs-p3-tr-shuf-bc.mp4) / [慢放](review/compare-bare-vs-p3-tr-shuf-bc-slow4x.mp4)（并排左列已按真实种子对齐 bare s2/s3） |
| p4-tr-zero ×3 | **policy-v4 证据驱动生成的 H-PRS-TR-v4 零梯度归因对照**（`plan --from-policy controller/policy-v4.json`，role=zero，梯度权重 0；不是修复候选） | **3/3 FAIL（与 p3-tr 同失败键）**：14/14 步 `zero_control=true`、applied_rms 非零 0 次；原始 takes 与同种子 bare **字节级相同**（sha256 2ee4e957…/77116d8a…/ec451bbe…；raw MAE=0、SSIM=1）；raw 对同种子 p3-tr MAE `4.1646/5.5656/8.2940 px`、SSIM `0.9217/0.8829/0.8341`；审片 media 副本次编码的 1.57–1.64/5.09–9.94 px 仅导出差异，不算生成误差；橙光 `23px@F71`（无候选）/`446px@F85`/`165px@F76`（候选）；单警车单金库+翻滚方向 pass，单手轮/落顶时序 fail。证据 `evidence/round-p4-tr-zero.json` sha `b75e2e90462b6b8b41623c4d414ead1d838d1df0db16fd5a78055c9e919521a7` | [s1](media/p4-tr-zero-s1-96.mp4) [s2](media/p4-tr-zero-s2-96.mp4) [s3](media/p4-tr-zero-s3-96.mp4) | [s1](media/p4-tr-zero-s1-slow4x.mp4) [s2](media/p4-tr-zero-s2-slow4x.mp4) [s3](media/p4-tr-zero-s3-slow4x.mp4) | [原速](review/compare-bare-vs-p4-tr-zero.mp4) / [慢放](review/compare-bare-vs-p4-tr-zero-slow4x.mp4) |

所有原始 107 帧 1344×768 文件在 `takes/<name>.mp4`（Git LFS）；96 帧裁切与 4× 慢放在 `media/`。9 帧/首 44 帧图在 `review/<name>-sheet.jpg`、`first44.jpg`；失败证据帧如 `review/p3-tr-s1-f60.jpg`、`p3-tr-s2-f24.jpg`、`p3-tr-s2-f85.jpg`、`p3-tr-s3-f79.jpg`。

## 2. 实测结论：哪一步真的改善、哪一步没有

1. **裸 H3 本身已有语义错误**：金库相邻两面出现第二只手轮、倒扣时点相对 G44 几何预演偏慢（参考 G44：F12 震/斜碰、F24 侧翻、F36 已倒扣滑行）、部分种子晚段橙光。
2. **CPFA（c1/c2z/c2s）**：前向适配器 + 假定均匀 `t_map` 产生饱和噪点、重影、对象融合；三条件（完整/零/打乱）均崩溃，不支持继续当前 CPFA。独立单源帧脉冲（8 个源帧）实测 107→32 latent 映射非均匀且尾部塌缩到 cell 31；旧的 `+12 latent≈0.5s`、`t_map=[0,4,…]` 都不成立，已在 G47/G48 中作废。
3. **PRS 满步 p2b**：能从崩塌中恢复可辨摄影结构，但无约束梯度把 latent 推出流形：绿黄偏色块、点阵/网格纹理、局部条纹重影、只手轮仍重复、落顶仍晚、s2/s3 橙光候选。**像素更接近参考或总能量下降 ≠ 通过。**
4. **PRS-TR-v2 p3-tr**：信赖域 `TR_MAX_RMS=0.05`、`TR_MIN_DROP=0.005`、回溯 3 次 + 目标正确性 `elig=(1-own_p)*(1-0.5*part_p)` 门控，确实**消除了 p2b 的绿黄大块、点阵和对象复制**，三个候选全部保持单警车/单金库、翻滚方向正确；但三片仍双手轮、倒扣时点仍约 F60–80（比参考晚），s2/s3 仍出现橙光候选（s1 无）。用户独立复核确认 s1 F54 仍双手轮、s3 F84 底盘发光。→ **PRS 同族“调步长/权重/门控”不再继续；不盲调参。**
5. **手工 shuffle 对照（P3，三种子齐）**：`prs-tr-shuffle` 打乱目标-时间对应后三片仍能生成近似完整翻滚，且三片都以相同的双手轮+落顶偏晚 FAIL；种子9653172/9653173 另有橙光候选（386px@F85 / 648px@F76），种子9653171 无。它与候选一样 FAIL、只有离流形伪影与结构稳定性上的部分改善，不能证明这些改善依赖正确的时间对齐；也再次说明 PRS-TR 族没有修好动作。对照与 p3-tr 一样为 manual 规划（policy=null），不追认为策略发起，不改写历史归属。
6. **零梯度对照 p4-tr-zero（policy-v4 真实生成并发射）**：三片 14/14 步 `zero_control=true`、`applied_rms` 非零 0 次；**原始 takes 与同种子 bare 字节级相同**（sha256 `2ee4e957…`/`77116d8a…`/`ec451bbe…`；raw MAE=0、SSIM=1），证明零对照生成零差异；raw 对 p3-tr 同种子为 MAE `4.1646/5.5656/8.2940 px`、SSIM `0.9217/0.8829/0.8341`。**更正**：此前用 `media/*-96.mp4`（二次编码审片副本）算出的 1.57–1.64 / 5.09–9.94 px 只是导出编码差异，不能算生成误差；takes raw 才是判据。审片三片仍 FAIL，失败键与 p3-tr 完全相同（`single_handwheel`、`roof_contact_timing`、`late_orange_candidate`；s1 无橙光候选，s2 446px@F85、s3 165px@F76 有）。这证明 **PRS-TR-v2 确实改了像素（相对零对照有 5–10 px 的逐帧差），但没修动作；残余单手轮/时序/晚段橙光属于 H3 基础先验 + 弱 adapter/encoder**，与 PRS 梯度无关。结合 shuffle 三 seed 同失败，PRS/PRS-TR 全族停止调参。
7. **证据驱动策略改写（policy-v4 → policy-v5）**：我依据 p4 三 seed 真实证据写 `controller/rule_packs/p4-tr-zero-confirms-base-prior-failures.json`；`controller/loop.py revise --round p4-tr-zero` 机械匹配事实（mode=prs-tr-zero、family=control_ablation、失败键含 handwheel+timing、不含 vehicle/vault/roll、adapter/encoder holdout_weak）后生成 `controller/policy-v5.json`（sha `4349427cf08a70b683689b22c724ade0794444adab569777eae46580e1b26ae4`）：决定 `targeted_hypothesis`→H-G48-v5 `explicit_geometry_conditioning`（显式实例/部件几何或更强留出 encoder），`next_round_spec=null`、`claimed_success=false`、`status=pending_validation`，不再有任何同族可执行轮。其 `mode="bare"` 只是控制器白名单占位，计划器不得据此自动发射。测试增到 **34 项全 OK**，含 policy-v5 绑定 p4 实证据/不冒充成功及三条规则反例（少一个失败键、增加单实例失败、非零对照）与证据无 ABSTAIN 断言。

### 2.1 不同案例的代际对比（同种子 9653171/72/73，同冻结门）

| 案例 / 机制 | 结构四字段（优→劣） | 橙光三 seed（max px@F；≥120 或饱和判定为候选） | 轮判定 | 主要结论 |
| --- | --- | --- | --- | --- |
| bare 无适配器（G47/G48 基线） | 单警车/单金库 pass；翻滚方向 pass；单手轮 fail；落顶时序 fail | 19@71 / 435@85 / 169@76 | 非通过样本 | 基础模型已有双手轮、晚翻、晚橙光 |
| c1 CPFA 前向速度 | 四字段全 fail（噪点/重影/结构破碎） | s3 271@79 | FAIL | 第一个被实测淘汰的机制：前向适配器崩坏 |
| c2z / c2s CPFA 零/打乱 | 四字段全 fail（噪点/重影/结构破碎） | 多片橙光候选 | FAIL | 零/打乱不改善，CPFA 停止 |
| p2b PRS 满步能量梯度 | 实例/遮挡、单手轮、时序 fail，伴随绿黄块/点阵/条纹 | 0.1% 阈值命中（s2/s3 候选） | FAIL | 改像素/离流形伪影，没修动作 |
| p3-tr PRS-TR-v2（候选，manual） | 实例 pass；单手轮 fail；翻滚方向 pass；时序 fail | 31@71 / 409@85 / 553@79 | FAIL | 伪影明显减少，但动作失败原样 |
| p3-tr-shuf + bc-shuf（打乱，manual，三种子） | 实例 pass；单手轮 fail；翻滚方向 pass；时序 fail | 29@71 / 386@85 / 648@76 | FAIL | 打乱目标仍同失败键→PRS-TR 的局部变干净不依赖正确时间对齐，也不证明能修动作 |
| **p4-tr-zero 零对照（policy-v4）** | 实例 pass；单手轮 fail；翻滚方向 pass；时序 fail | 23@71 / 446@85 / 165@76 | FAIL | 零对照 raw 与 bare 逐字节相同（MAE=0、SSIM=1）且同失败键→残余在基础先验/弱 encoder；PRS 族正式停止；policy-v5 无自动下一轮 |

所有案例的完整机器/审片数据：`evidence/round-*.json`；所有并排视频在 `review/compare-bare-vs-*.mp4` 与 `-slow4x.mp4`。

### 2.2 收尾核验更正（02:10，raw / 慢放 / GPU 资源）

- **raw vs 二次导出（更正）**：`takes/p4-tr-zero-s{1,2,3}.mp4` 与 `takes/b1-s{1,2,3}.mp4` 原始文件逐字节相同（SHA256 前缀 `2ee4e957bd3c`/`77116d8af655`/`ec451bbe95fa`，raw MAE=0、SSIM=1）；`media/*-96.mp4` 是裁切+重编码的审片副本，其 1.57–1.64 px 是二次导出差异。此前 README/报告、控制器的 policy-v5/rule_pack 文本把该数当生成误差，现予更正；controller 的 policy-v5 文件与 rule_pack 是已绑定 sha 的历史证据，冻结不改写（其结论“零对照复现 bare”更严格地由 raw 字节相同成立）。`p3-tr` raw vs `p4` raw 同种子 MAE `4.1646/5.5656/8.2940 px`、SSIM `0.9217/0.8829/0.8341`。
- **4× 慢放逐帧四次（已修复并全验）**：旧 24 个单片 `media/*-slow4x.mp4` 是重定时导出的 383 帧/15.958333 s（并排视频原本 384 帧/16 s）。`tools/make_slow4x.py` 用逐帧四次重建全部 24 个原单片慢放（另为额外捕获附件 `cap2b` 生成同规格 96 帧观看版与 4× 慢放，合计 25 个）：每片 **384 帧、24 fps、16.000 s**；每源帧 N 的 4 份连续输出对应同一帧，最后源帧 95 填满末 4 帧，无插帧/无重定时舍入；96 帧原速 `media/*-96.mp4` 与 raw `takes/` 未动。QA 见 `evidence/slow4x-qa.json`（25/25 PASS，含 cap2b；`argmin` 与期望在全静帧 s1 有 4–29 处近邻并列，最大期望-最优 MAE 差 ≤0.35/255，阈值判为 AMBIG；无硬错位）。并排 slow4x 也全部改为由 96 帧并排原速**逐帧四次**重建（`tools/make_compare_slow4x.py`，`compare_rounds.sh` 已同步调用）：**8/8 PASS、384 帧/16.000 s**；二次 H.264 解码相对原并排帧最大 MAE 2.24/255，组内最大差 ≤0.08/255，见 `evidence/compare-slow4x-qa.json`。
- **A GPU 资源纠正**：不是“仅 B 与本地 CPU”；实际 = B 4×5090 生成 + 本地 MPS 训 adapter/encoder + A CPU 重训 encoder + A 空闲 5090（GPU6）独立轻量复验（不加载 H3、不生成视频）。详情见 §4 资源账与 `artifacts/a-gpu/comparison.json`：GPU encoder(350ep) 5.702 s/78.62 MB→holdout fg 0.4715/iou_vault 0.3406，与 A CPU(350ep) 0.4600/0.3304 接近、远低于 train（fg 1.0/iou ~0.99），显示过拟合；GPU adapter(160ep) 2.261 s/116.68 MB→holdout mean x0 RMSE 0.83606，与本地 MPS 0.83591 可比；条件打乱训练 0.83627（差 −0.00021）、推理打乱 0.83721（+0.14%）、零条件 0.84176（+0.68%）→ **条件贡献可忽略**，不能当成运动因果证据。
- **样本/成本账单列（24 组标准内 + 额外）**：标准 24 组 = 8 批×3 种子：bare b1×3、CPFA c1/c2z/c2s 各×3（9）、PRS p2b×3、PRS-TR p3-tr×3、时间打乱 shuffle×3、零对照 p4×3。**重复输出 4** = p4 3（策略生成的零对照重跑，raw 与同种子 b1 字节相同）+ 额外捕获 `takes/cap2b.mp4` 1（raw 与 b1-s1 字节相同，不在 24 标准内）；B `takes/` 实有 25 个 raw mp4，去重后 21 份不同原始视频（字节级）。**失败/未通过**：24 组标准 **0 PASS、24 非通过**（21 组干预样本全部审片 FAIL；3 组 bare：s2 435px@F85、s3 169px@F76 橙光 FAIL，s1 无橙光候选但结构失败与 raw 相同的 p4-s1 一致）；额外 cap2b 1 份也非通过。无其它未披露的生成样本；额外捕获为 1，重复输出 4，技术失败/重试不混入 21 个唯一原始成片。

## 3. 实际实现的机制与文件

- `h3/constraint.py`：在原有 G47 constraint 接口上新增 `prs-tr`/`prs-tr-shuffle`/`prs-tr-zero`。`prs-tr` 在 `torch.inference_mode(False)+enable_grad` 下对 `clean = video_target.float() + sigma * velocity.float()` 求物理能量 `loss, parts = E.physics_energy(out, targets)` 的梯度；按目标正确性 `elig=(1-own_p)*(1-0.5*part_p)` 门控并归一化，截断到 ≤0.05 RMS；回溯最多 3 次，仅当 `va <= before - max(0.005, 0.01*before)` 才写入 `velocity.add_(-delta/sigma)`，否则回滚不更新并记 `rejected`。guide 事件带 `algorithm="PRS-TR-v2"`、mode、constraint/encoder SHA、trust-region 参数；每步 step 事件带 `applied_rms`/`accepted`/`rollback`。`prs-tr-zero` 不改 velocity（零梯度对照）。实测 B 上 worker 与本地 sha256 `d74a8544f9431cba1e91d0179c28d3fd29d94e5ce70abdc2c18070c11f2c2431`（p3 轮所用版本）一致；**p4-tr-zero 复用同一版 constraint**。
- `h3/encoder.py` + `encoder.pt`：固定尺寸 `[B,12,32,24,42]`，owner/part/depth/events 条件从显式几何 atlas 降采样（无源 RGB）。G47 的 encoder 留出前景 `fg_owner_acc≈0.495`、held-out vault IoU≈0.337（train 0.999/holdout 0.46 的重训版仍弱，见 `evidence/round-p2b.json` diagnostics）；本报告所有 PRS 结论都受该弱读出限制。
- `h3/run48.sh`、`tools/evaluate.py`（冻结 `g48-eval-1`：96 帧解码 + 晚段饱和橙光候选 ≥120px）、`tools/train_encoder.py`/`train_adapter.py`、`tools/pulse_mapping.py`、`tools/publish_gate.py`（发布门禁）、`tools/compare_rounds.sh`（生成每轮原速/慢放并排）。
- **批次状态持久化检查 `tools/batch_status.py`**：每批只认节点 B 的 `logs/<name>.done`（存在即可，常见 0 字节）+.code（真实退出码常为 1，仅记录不作为通过）+.sha（sha256sum 输出）与 `takes/<name>.mp4` 实物非空且 sha256 精确匹配；本地已有 takes 时再核对本地哈希；**从不等待/读取 `.sampled`**（先前误等 S3 标记曾导致漏检）。用法 `python3 tools/batch_status.py --round p4-tr-zero [--json]`，全 DONE 退出 0，否则 1。
- **脱敏审计摘要（02:19，入库）**：原始 `logs/`（含 loopback 端点/提交元数据）与 `artifacts/a-machine/train/`（含内网训练输出路径）已移出公开树，私有保存在本地 `.runtime/g48-audit/`（不入库）；公开入库的是 `evidence/executed-tasks-p3-p4.json`（P3/P4 共 12 个真实任务：round/name/seed/mode/算法与 eta/信赖域参数/encoder-shas、每次提交 UTC 时间与状态、逐步 sigma/eta/applied_rms/energy/grad_rms/accepted/eligible_fraction、raw take sha256/字节数、私有日志 sha256；失败提交 3 次均为 P3-tr 首提 SSH 中断，3 次重提成功，步内重试/错误 0；P3 126 步全 accepted，P4 42 步全 zero_control=true；含 P3-tr-shuf-s1 的 encoded/pulse_independent 非步事件标记）与 `artifacts/a-machine/train-summary.json`（A CPU encoder：PhysicsEncoder, channels64/hidden96/grid 32×24×42, seed4801, epochs350, train24 holdout8=indices 8/9/10/11/22/23/24/25, final elapsed 27.3s, checkpoint 1,676,237 bytes; sha256 `6087545d…`/`cf1d85ae…`/`39ed6e9f…`；train 与 holdout 指标；**未用于生成任何 H3 视频**）。生成器 `tools/summarize_audit.py` 只从私有目录读并输出上述脱敏字段。`cap2b` 作为额外复核附件补齐 `media/cap2b-96.mp4` 与 `media/cap2b-slow4x.mp4`。`tools/publish_gate.py` 修正 LFS pointer 正则多行匹配（`re.M`），避免把合法 LFS 指针误报为无 oid。
- **收尾/复验工具**：`tools/make_slow4x.py`（OpenCV 解码 96 帧，bgr24 rawvideo 管道给 ffmpeg，每帧写 4 次；输出 384 帧/24 fps/16.000 s；末帧填满末 4 帧）、`tools/verify_slow4x.py`（逐项核对 384 帧/16 s、quad 内误差与源帧映射；静态种子近邻并列以 MAE 0.5/255 容差判 AMBIG，不冒充精确 argmin）、`tools/make_compare_slow4x.py`（并排慢放逐帧四次重建+逐帧 verified，`evidence/compare-slow4x-qa.json`）、`tools/cond_infer_probe.py`（推理期条件 intact/shuffle/zero 探针）；`tools/train_encoder.py`/`train_adapter.py` 输出 `runtime`（device、device_name、torch/cuda、elapsed_s、peak_mem_mb）；`train_adapter.py --shuffle-cond` 为训练期条件打乱消融。A GPU 原始 JSON/日志/对比在 `artifacts/a-gpu/`（`comparison.json`、`recheck.log`、`encoder-gpu6-e350.json`、`adapter-gpu6-true.json`、`adapter-gpu6-shuffle.json`、`infer_cond.json`、`cleanup.txt`）；A CPU 与本地 MPS 旧证据在 `artifacts/a-machine/`、`h3/encoder.json`、`h3/adapter.json`。
- **控制程序 `controller/loop.py`**：`plan`/`submit`/`collect`/`review-check`/`revise`/`replay`。证据记录不信任外部 summary：`collect` 只从真实成片/冻结评估器、审片 JSON、三份绑定哈希（round spec/review/code/evaluator）重算；字符串布尔真值在审片中拒收；未知结构/低置信→ABSTAIN；`planned_spec` 原样保留 `role`/`policy`/`policy_sha256`。`tests/` 由 16 增至 **34 项**（`python3 -m unittest discover -s tests -p 'test_*.py'`），含外部 7 个 true 伪造、`"false"` 字符串、失败键不匹配、未知字段、证据不回写，以及 policy-v5 绑定/反例测试。
- **策略版本**：`controller/policy-v3.json`（源自 p2b 证据、`controller/rule_packs/p2b-mixed-residual.json`）→ H-PRS-TR-v3；我编写了 h3 算法与 p2b/p3 规则包条件/下一假设文本，**控制器机械匹配事实并生成 policy-v4**：`evidence/round-p3-tr.json`（sha256 `b36d08a76a08fa1211f993001c06a9cd3f310389881a375f4e316d9d8af7e7e0`）→ `controller/rule_packs/p3-tr-handwheel-timing-persist.json` → `controller/policy-v4.json`（H-PRS-TR-v4 零引导归因对照）。p4-tr-zero 是 **controller `plan --from-policy` 实际生成**的绑定轮（`planned_spec.policy=controller/policy-v4.json`），不是手工包一层标签；p3-tr/p3-tr-shuf/p3-tr-shuf-bc 仍是 manual/policy=null，**绝不改历史归属**。p4 回收后 `controller/rule_packs/p4-tr-zero-confirms-base-prior-failures.json` 经 revise 生成 **policy-v5**（sha `4349427c…`；见 §2 第 7 条），把 PRS/PRS-TR 全族写入停止线，下一方向 `explicit_geometry_conditioning` 仅待实现假设、`next_round_spec=null`。

## 4. 执行与成本台账（关键新增）

| 时间(+08) | 轮/任务 | 节点/卡 | 方式 | 结果 |
| --- | --- | --- | --- | --- |
| 01:08–01:12 | c2z/c2s（CPFA 零/打乱）各 3 | B GPU4–7 分批 | manual | 全部 FAIL |
| 01:14–01:19 | p2b（PRS 满步）×3 | B GPU4–6 | manual | 全部 FAIL |
| 01:33–01:39 | p3-tr ×3 + p3-tr-shuf s1 | B GPU4–7 | manual plan（policy=null） | 4 片技术完成；全 FAIL；PRS-TR 实测有效降伪影但旧失败未除 |
| 01:40–01:46 | p3-tr-shuf-bc s2/s3（种子9653172/73） | B GPU4–5 | manual plan（policy=null） | 均技术完成（.done/.code=1/.sha 与实际文件哈希一致，经 SSH cat 取回）；独立门 FAIL：双手轮/时序/橙光386px@F85与648px@F76 |
| 01:42–01:46 | policy-v4 → plan → p4-tr-zero ×3（串行等 shuffle-bc 结束/释放 GPU） | B GPU4 端口53390 / GPU5 53460 / GPU6 53530 | **controller from-policy** | 01:46:13 真实发射（PIDs 3382315/3382326/3382342）；01:50:54 `.done/.code=1/.sha`+实物三粒全 DONE；3/3 FAIL 同 p3-tr 失败键 |
| 01:51–01:53 | p4 回收/复评/规则修订/v5/对比视频 | 本地 CPU | 代理目检 + controller collect/revise | 三条 96 帧/慢放/并排生成；round-p4-tr-zero sha `b75e2e90…`；policy-v5 生成；34 tests OK；本轮预算内没有新生成 |
| 02:00–02:02 | slow4x 逐帧四次修复（24 单片） | 本地 CPU | `tools/make_slow4x.py` 管道每帧写 4 次 | 24/24 通过：384 帧/24fps/16.000 s；`evidence/slow4x-qa.json` |
| 02:04:02–02:04:44 | A 空闲 5090 GPU6 独立轻量复验（encoder/adapter/条件打乱；不加载 H3） | A GPU6 新专属目录 | 人工脚本 `recheck.sh` + `tools/cond_infer_probe.py` | 3 个训练产物 + 1 推理探针；GPU 与 CPU/MPS 可比；条件贡献可忽略；目录已清理 |

**资源账（按机器/设备核实，更正旧说法）**：
- **B 节点 4×RTX 5090（GPU 4–7，空闲卡）真正执行全部 H3 视频生成**：25 个 raw mp4 = 24 个标准 takes + 1 个额外捕获 `cap2b.mp4`；另含 cap2b 等额外捕获的 1 次，不虚增标准样本。B 上 G48 的 4 个 sglang serve 进程已 TERM 退出，B scratch 已删且端口空闲。
- **本地 Mac（MPS）**：`h3/adapter.pt`（160 epoch, seed 4842）与 `h3/encoder.pt`（240 epoch, seed 4801）的训练/推理均为本地 PyTorch MPS；**不是 CPU**。
- **A 节点 CPU**：做过一次 encoder 独立重训 `a-encoder-retrain.json`（350 epoch, seed 4801, args.device=cpu）。
- **A 节点空闲 RTX 5090（GPU 6）**：02:04:02–02:04:44 仅在新专属小目录做一次独立轻量复验，**未加载 H3、未生成任何视频、不得冒充 A 机生成**：encoder 350ep CUDA 用时 5.702 s、峰值显存 78.62 MB，holdout `fg_owner_acc=0.4715`、`iou_car=0.3502`、`iou_vault=0.3406`（A CPU 350ep：0.4600/0.3536/0.3304；本地 MPS 240ep：0.4953/0.3297/0.3370）；adapter 160ep 真条件 CUDA 用时 2.261 s、峰值 116.68 MB，holdout mean x0 RMSE `0.83606`（MPS `0.83591`）；训练期条件打乱 mean x0 RMSE `0.83627`（与真条件差 −0.00021），推理期条件打乱 `0.83721`（+0.14%）、零条件 `0.84176`（+0.68%）。结论：GPU 与 CPU/MPS 复现值可比；**条件打乱/置零的影响极小，不能证明 adapter 有效利用物理条件**；encoder 训练/留出差距大（过拟合），留出弱。权重 sha256 与逐 sigma 指标见 `artifacts/a-gpu/comparison.json`。A 专属目录用完已删，GPU 6 回到 4 MiB/0%。
- SSH master 保留供核验；其它任务进程未动；无新增付费服务；费用为授权空闲 GPU 占用与本地电费，未货币化；机器地址/端口/凭据/内网路径不入公开仓。

## 5. 停止线、未解决与仍需人/独立方

- **停止线（已由证据触发）**：不通过 PRS / PRS-TR 同族继续扫 η/权重/门控/步数/回滚/信赖域；不通过改冻结阈值、字段或平均分换“通过”；不把单个体素橙光消失当整体通过；不把 agent 目检写成真人盲审。**p4-tr-zero 三片 raw 与 bare 字节级相同（MAE=0、SSIM=1）并与 p3-tr 同失败键** → 残余问题在 H3 + 弱 adapter/encoder 先验，PRS 族正式停止。下一方向（policy-v5 H-G48-v5，仅待实现方向、`next_round_spec=null`）：显式实例/部件几何条件（单只手轮约束、实例/部件与遮挡掩码、接触与翻滚时刻表）或先换留出达标的更强 encoder，并做跨模板验证；在实现+离线留出门达标+新预注册前，不再发射同族或任何自动生成。
- **仍需代理/真人**：结构四字段无自动检测器，本次全部为研究代理目检；正式验收需独立盲审。橙光检测是候选检出（验证 TP=6/FP=0/TN=5/FN=0 仅覆盖已知橙光）；手轮重复、时序无已校准检测器。B 的 G48 4 个 sglang 服务已 TERM、B scratch 已删、端口空闲；A scratch 已删；SSH master 保留供核验。A 节点训练证据见 `artifacts/a-machine/`（CPU 重训）与 `artifacts/a-gpu/`（GPU6 复验；原目录已清理，只留脱敏 JSON/日志/哈希；原始训练日志含内网路径，不入库）。
- **下一步若重开**：先把“单只手轮/手/方向/时序”做成可复核的自动或独立标注检测器（否则无法避免弱目检）；再做解码域或显式几何约束的独立机制，同种子三片 + 同种子零/打乱对照，预注册门槛后再生成；不得把本次 p3 的“视觉更干净”写成动作问题已解决。

## 6. 复现（脱敏可执行示例）

```bash
cd research/2026-12-24-g48
# 1) 只读校验：冻结评价器（单文件）与状态机/反例
python3 tools/batch_status.py --round p4-tr-zero   # 只读 .done/.code/.sha+实物；不读 .sampled
python3 tools/evaluate.py --video media/p4-tr-zero-s1-96.mp4 --out /tmp/eval.json
python3 -m unittest discover -s tests -p 'test_*.py'
# 2) 控制器：核对 p3-tr 绑定并重算 gates（只读）
python3 controller/loop.py review-check --round p4-tr-zero
# 3) 控制器：从真实证据重放策略修订（幂等，不改结果）
python3 controller/loop.py revise --round p4-tr-zero   # 幂等：已处理返回 no_new_policy；不会覆盖 v5
python3 controller/loop.py replay --fixtures tests/fixtures
# 4) 生成计划（不提交）：由 policy-v4 的 next_round_spec 生成零引导对照轮规格
python3 controller/loop.py plan --from-policy controller/policy-v4.json --round p4-tr-zero --dry-run
# 5) 真正提交需设置节点 B 提交命令（凭据与地址不在仓库）
#    G48_SUBMIT_CMD='<submission wrapper with {gpu} {name} {mode} {seed}>' \
#      python3 controller/loop.py submit --round <round> --mode <mode> --gpu 0
# 6) 回收后：审片 JSON 放 review/<round>-review.json（必填 reviewer_type=agent/human/model）
python3 controller/loop.py collect --round <round>
python3 controller/loop.py revise --round <round>
# 7) 发布门禁（先 git fetch origin main；只读）
python3 tools/publish_gate.py
```

审片 JSON 模板（reviewer_type 必须为 `agent`/`human`/`model`；字段只接受字符串 `pass`/`fail`；未知/缺证据不得 pass）：

```json
{"<round>-s1":{"reviewer":"autonomous research agent","reviewer_type":"agent","confidence":"high",
 "single_vehicle_single_vault":"pass","single_handwheel":"fail",
 "roll_direction_matches_geometry":"pass","roof_contact_timing":"fail"}}
```

原始训练/审片/日志与内部节点信息不公开；公开仓库只含脱敏结果、脚本、哈希与可复核证据。文献参考：ControlNet（arXiv:2302.05543）、T2I-Adapter（arXiv:2302.08453）、SparseCtrl（arXiv:2311.16933），仅作方法定位。
