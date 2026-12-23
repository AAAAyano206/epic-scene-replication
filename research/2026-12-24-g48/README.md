# G48：离散实例/源帧条件与可执行研究闭环——两轮机制否定、PRS 族实测与停止线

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
| p4-tr-zero ×3 | **policy-v4 证据驱动生成的 H-PRS-TR-v4 零梯度归因对照**（`plan --from-policy controller/policy-v4.json`，role=zero，梯度权重 0；不是修复候选） | **3/3 FAIL（与 p3-tr 同失败键）**：14/14 步 `zero_control=true`、applied_rms 非零 0 次；逐帧 MAE 对同种子 bare 仅 `1.574/1.636/1.578 px`、对 p3-tr `5.091/6.653/9.938 px`；橙光 `23px@F71`（无候选）/`446px@F85`/`165px@F76`（候选）；单警车单金库+翻滚方向 pass，单手轮/落顶时序 fail。证据 `evidence/round-p4-tr-zero.json` sha `b75e2e90462b6b8b41623c4d414ead1d838d1df0db16fd5a78055c9e919521a7` | [s1](media/p4-tr-zero-s1-96.mp4) [s2](media/p4-tr-zero-s2-96.mp4) [s3](media/p4-tr-zero-s3-96.mp4) | [s1](media/p4-tr-zero-s1-slow4x.mp4) [s2](media/p4-tr-zero-s2-slow4x.mp4) [s3](media/p4-tr-zero-s3-slow4x.mp4) | [原速](review/compare-bare-vs-p4-tr-zero.mp4) / [慢放](review/compare-bare-vs-p4-tr-zero-slow4x.mp4) |

所有原始 107 帧 1344×768 文件在 `takes/<name>.mp4`（Git LFS）；96 帧裁切与 4× 慢放在 `media/`。9 帧/首 44 帧图在 `review/<name>-sheet.jpg`、`first44.jpg`；失败证据帧如 `review/p3-tr-s1-f60.jpg`、`p3-tr-s2-f24.jpg`、`p3-tr-s2-f85.jpg`、`p3-tr-s3-f79.jpg`。

## 2. 实测结论：哪一步真的改善、哪一步没有

1. **裸 H3 本身已有语义错误**：金库相邻两面出现第二只手轮、倒扣时点相对 G44 几何预演偏慢（参考 G44：F12 震/斜碰、F24 侧翻、F36 已倒扣滑行）、部分种子晚段橙光。
2. **CPFA（c1/c2z/c2s）**：前向适配器 + 假定均匀 `t_map` 产生饱和噪点、重影、对象融合；三条件（完整/零/打乱）均崩溃，不支持继续当前 CPFA。独立单源帧脉冲（8 个源帧）实测 107→32 latent 映射非均匀且尾部塌缩到 cell 31；旧的 `+12 latent≈0.5s`、`t_map=[0,4,…]` 都不成立，已在 G47/G48 中作废。
3. **PRS 满步 p2b**：能从崩塌中恢复可辨摄影结构，但无约束梯度把 latent 推出流形：绿黄偏色块、点阵/网格纹理、局部条纹重影、只手轮仍重复、落顶仍晚、s2/s3 橙光候选。**像素更接近参考或总能量下降 ≠ 通过。**
4. **PRS-TR-v2 p3-tr**：信赖域 `TR_MAX_RMS=0.05`、`TR_MIN_DROP=0.005`、回溯 3 次 + 目标正确性 `elig=(1-own_p)*(1-0.5*part_p)` 门控，确实**消除了 p2b 的绿黄大块、点阵和对象复制**，三个候选全部保持单警车/单金库、翻滚方向正确；但三片仍双手轮、倒扣时点仍约 F60–80（比参考晚），s2/s3 仍出现橙光候选（s1 无）。用户独立复核确认 s1 F54 仍双手轮、s3 F84 底盘发光。→ **PRS 同族“调步长/权重/门控”不再继续；不盲调参。**
5. **手工 shuffle 对照（P3，三种子齐）**：`prs-tr-shuffle` 打乱目标-时间对应后三片仍能生成近似完整翻滚，且三片都以相同的双手轮+落顶偏晚 FAIL；种子9653172/9653173 另有橙光候选（386px@F85 / 648px@F76），种子9653171 无。它与候选一样 FAIL、只有离流形伪影与结构稳定性上的部分改善，不能证明这些改善依赖正确的时间对齐；也再次说明 PRS-TR 族没有修好动作。对照与 p3-tr 一样为 manual 规划（policy=null），不追认为策略发起，不改写历史归属。
6. **零梯度对照 p4-tr-zero（policy-v4 真实生成并发射）**：三片 14/14 步 `zero_control=true`、`applied_rms` 非零 0 次；同种子逐帧 MAE 对 bare 仅 `1.574/1.636/1.578 px`，对 p3-tr 为 `5.091/6.653/9.938 px`。审片三片仍 FAIL，失败键与 p3-tr 完全相同（`single_handwheel`、`roof_contact_timing`、`late_orange_candidate`；s1 无橙光候选，s2 446px@F85、s3 165px@F76 有）。这证明 **PRS-TR-v2 确实改了像素（相对零对照有 5–10 px 的逐帧差），但没修动作；残余单手轮/时序/晚段橙光属于 H3 基础先验 + 弱 adapter/encoder**，与 PRS 梯度无关。结合 shuffle 三 seed 同失败，PRS/PRS-TR 全族停止调参。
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
| **p4-tr-zero 零对照（policy-v4）** | 实例 pass；单手轮 fail；翻滚方向 pass；时序 fail | 23@71 / 446@85 / 165@76 | FAIL | 零对照复现 bare（MAE 1.6px）且同失败键→残余在基础先验/弱 encoder；PRS 族正式停止；policy-v5 无自动下一轮 |

所有案例的完整机器/审片数据：`evidence/round-*.json`；所有并排视频在 `review/compare-bare-vs-*.mp4` 与 `-slow4x.mp4`。

## 3. 实际实现的机制与文件

- `h3/constraint.py`：在原有 G47 constraint 接口上新增 `prs-tr`/`prs-tr-shuffle`/`prs-tr-zero`。`prs-tr` 在 `torch.inference_mode(False)+enable_grad` 下对 `clean = video_target.float() + sigma * velocity.float()` 求物理能量 `loss, parts = E.physics_energy(out, targets)` 的梯度；按目标正确性 `elig=(1-own_p)*(1-0.5*part_p)` 门控并归一化，截断到 ≤0.05 RMS；回溯最多 3 次，仅当 `va <= before - max(0.005, 0.01*before)` 才写入 `velocity.add_(-delta/sigma)`，否则回滚不更新并记 `rejected`。guide 事件带 `algorithm="PRS-TR-v2"`、mode、constraint/encoder SHA、trust-region 参数；每步 step 事件带 `applied_rms`/`accepted`/`rollback`。`prs-tr-zero` 不改 velocity（零梯度对照）。实测 B 上 worker 与本地 sha256 `d74a8544f9431cba1e91d0179c28d3fd29d94e5ce70abdc2c18070c11f2c2431`（p3 轮所用版本）一致；**p4-tr-zero 复用同一版 constraint**。
- `h3/encoder.py` + `encoder.pt`：固定尺寸 `[B,12,32,24,42]`，owner/part/depth/events 条件从显式几何 atlas 降采样（无源 RGB）。G47 的 encoder 留出前景 `fg_owner_acc≈0.495`、held-out vault IoU≈0.337（train 0.999/holdout 0.46 的重训版仍弱，见 `evidence/round-p2b.json` diagnostics）；本报告所有 PRS 结论都受该弱读出限制。
- `h3/run48.sh`、`tools/evaluate.py`（冻结 `g48-eval-1`：96 帧解码 + 晚段饱和橙光候选 ≥120px）、`tools/train_encoder.py`/`train_adapter.py`、`tools/pulse_mapping.py`、`tools/publish_gate.py`（发布门禁）、`tools/compare_rounds.sh`（生成每轮原速/慢放并排）。
- **批次状态持久化检查 `tools/batch_status.py`**：每批只认节点 B 的 `logs/<name>.done`（存在即可，常见 0 字节）+.code（真实退出码常为 1，仅记录不作为通过）+.sha（sha256sum 输出）与 `takes/<name>.mp4` 实物非空且 sha256 精确匹配；本地已有 takes 时再核对本地哈希；**从不等待/读取 `.sampled`**（先前误等 S3 标记曾导致漏检）。用法 `python3 tools/batch_status.py --round p4-tr-zero [--json]`，全 DONE 退出 0，否则 1。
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

资源：仅用授权节点 B 的空闲 GPU 与本地 CPU；不启动常驻服务；本轮自有进程收尾时回收；机器地址/端口/凭据/内网路径未入公开仓。费用：授权空闲资源，无新增付费服务；生成成本为 GPU 占用与本地电费，未货币化。

## 5. 停止线、未解决与仍需人/独立方

- **停止线（已由证据触发）**：不通过 PRS / PRS-TR 同族继续扫 η/权重/门控/步数/回滚/信赖域；不通过改冻结阈值、字段或平均分换“通过”；不把单个体素橙光消失当整体通过；不把 agent 目检写成真人盲审。**p4-tr-zero 三片全部复现 bare（MAE 1.57–1.64 px）并与 p3-tr 同失败键** → 残余问题在 H3 + 弱 adapter/encoder 先验，PRS 族正式停止。下一方向（policy-v5 H-G48-v5，仅待实现方向、`next_round_spec=null`）：显式实例/部件几何条件（单只手轮约束、实例/部件与遮挡掩码、接触与翻滚时刻表）或先换留出达标的更强 encoder，并做跨模板验证；在实现+离线留出门达标+新预注册前，不再发射同族或任何自动生成。
- **仍需代理/真人**：结构四字段无自动检测器，本次全部为研究代理目检；正式验收需独立盲审。橙光检测是候选检出（验证 TP=6/FP=0/TN=5/FN=0 仅覆盖已知橙光）；手轮重复、时序无已校准检测器。B 服务可回收；A 节点训练证据见 `artifacts/a-machine/`（脱敏副本；原训练日志含内网路径，不入库）。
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
