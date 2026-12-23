# g007 — 按真实 encoder chunk 对齐的时间锚点（Chunk-17 LRAG，修正 g006 单位错误后的唯一下一代）

## 先更正 g006 的时间轴解释（保留实测与原哈希）
- **g006 原算法未改动**，`g006/constraint.py` sha256 仍为 `45da9b679b929ae83d42c6f003189dcae79140b5143e506918aa3f487e5f1d88`；三个成片 sha/种子/探针/评审均保留。g006 实际做的是对 `f_ref`（`encoded.shape=[32,24,42]` 的 32 个 latent 时间格）取 `t→min(t+12, 31)`；末 12 格全部钳到最后一格。**12 个 latent 格不是 12 个放映帧，不能写成“提前 12 帧/0.5 s”**。v6 任务书把 12 latent 格误当 12 帧，属代理作者错误，不是模型输出。
- **因果父代更正**：g005 = g003 + latent-MSE；g006 从 g003 复制且不含 MSE，所以 g006 相对 g005 同时撤掉 MSE 并加时间平移，不是单变量。正确的因果对比是 **g003→g006**（gate-g003-to-g006.json，PASS_MECHANISM_DIFF；g006 sha 不变）。g006 的等价失败重算以 g003 为基准（增益差 ≤0.115 px），policy v7 `research-strategy-v7`。
- g006 实测（REJECTED）：探针 gain over bare **1.424/1.517/1.705 px**；晚段橙光 **16/350/189 px @71/85/77**（种子4/5超120）；代理目检 `g006-3 F56`、`g006-4 F24` 双手轮，`g006-5 F84` 橙色亮斑，翻滚仍晚/朝向不达标；三粒 `identity_unique_car_vault=true`。如实记录：v6 任务书的索引 +12 假设（曾被误称为“提前”）并未让形状/时序门改善；但该次测试本身在时间单位与因果父代上不合格，只能作为“索引 +12 的 g003 变体”诊断，不足以单独否定按源帧对齐的时间控制。

## 实际查到的 H3 编码结构（不是臆测）
读了 worker 实际加载的 H3 源码：
- `.../minimax_h3/reference_encoding.py::minimax_h3_encode_reference_video_rows`：VAE `clip_length=17`、`token_drop=3`；**17 个源帧一组 → 5 个 latent token**；文档明言 `107 frames -> 32 latents`，并提示该次 encode 采样固定 seed 42。
- `.../minimax_h3_video_vae/klvae.py::setup_forward/encode_temporal`：默认 `clip_length=17`、`vae_ratio_t=4`、`tokens_chunk_size=ceil(17/4)=5`、`token_drop=3`；`pad_size=(-107)%17=12`（补 12 帧，复制最后一帧），`num_chunks=119/17=7`，7×5=35 tokens，`z=z[:, :, :-3]` → 32；`clip_x` 按 chunk 划分 `start=i*17`。
- 因此**已知**：32 tokens 是 17-frames-per-5-tokens 的 chunk 排布，尾部 12 帧是重复末帧，最后 3 个 token 被删；**不能推出每格精确对应哪个显示帧/多少秒**。输出审片是 96 帧（1344×624）而探针源记录 raw_frames=107，二者截取关系（哪 11 帧被裁）本轮未实测，不能声称 5 tokens=0.5 s 或与 96 帧严格同步。

## g007 的单一变量（相对 g006）
- 用 `_chunk_forward_ref_unit(f_ref, tokens_per_clip=5, chunks=1)` 取代 g006 的平坦索引 +12：**同一 in-chunk 位置、下一个 encoder chunk**；超过末尾的 token 仍钳到最后一格。即局部几何锚点的读取顺序在 latent token 排布上前进 **一个完整 17-源帧 encoder clip**（在 chunk 边界上），语义原型 `pc/pv` 仍同刻，不加 MSE（与 g006 相同），LRAG 其余全部一致。
- **末端回退（必须如实记录）**：32 格上的实际选择索引为 t=0..26 → 5..31；t=27→31、t=28→31、t=29→31、**t=30→30**、t=31→31。因最后一个 chunk 经 `token_drop=3` 只剩 token 30,31，t=25/26 到 30/31、t=27..29 已 clamp 到 31，而 t=30 落在最后一个 chunk 的 pos 0 读回 30 → **index[29]=31 → index[30]=30 的末端回退/非单调**。该 5 格末端的单独影响**未知**（本轮无逐格消融）；不能说它无害，也不能把整体失败归咎于它。这是对选取时间对齐的对照，不是“新算法发现”；AST 门禁 PASS 仅因新增了该选择函数。
- 这不是“0.5 秒对齐”；它只固定 chunk 次序。`ENCODER_CLIP_FRAMES=17, VAE_RATIO_T=4, LATENT_TOKENS_PER_CLIP=5, TEMPORAL_WARP_CHUNKS=1` 写进源码与日志；硬编码 17 改为与源码一致的显式常量；`ALGORITHM="lag-v4-twa-chunk17"`。candidate sha256 `f812df4d144c0d2921a0eaff496bec3a90a97065d62099749b6ca4081b2b3a98`；门禁 g006→g007 PASS_MECHANISM_DIFF（新增 `_chunk_forward_ref_unit`，非仅调常数）。
- 同一冻结 G44 identity、三粒种子 9653171/2/3、H3、prompt、时间锚定与全部验收门；未改验收标准。

## 事前预测与停止条件
- 若 LRAG 的晚翻滚确由“参考锚点相对运动太晚”导致：按 encoder chunk 前进一个 clip 后，局部几何应更早靠近参考的翻滚段，`timing_within_tolerance` 改善或翻滚起势提前；`identity_unique_car_vault` 不得退化，橙光门不得变差（任一粒 >120 px 或目检无源亮斑即失败）。
- 若 g007 仍与 g006/g003 同失败集（双手轮/翻滚/时序至少三门 false，增益差 ≤0.25 px/粒）：**整个参考潜空间距离锚点+LRA 时间偏移家族停止**，不再改 W/损失/权重；下一步换条件轴（源帧域显式遮挡/实例一致性，而非潜空间距离项）。

## 有界循环与远端提交
- g007 由 `bounded_loop.py` 的 `tick` 自动过门禁并启动；入口改为：SSH rc→必须有 `LAUNCHED:<pid>` 标记→远端必须观察到 receipt/sampled 才记 `launched`；任一失败/未知→持久化 `launch_unknown`、返回 `needs_agent_unknown_submission`、**不扣成功轮次也不自动重提**，下次 tick 只重查远端回执，直到 receipt/sampled 出现才恢复。
- 代理仍需编写候选/逐粒目检；人工验收、独立复核、跨模板验证不由循环完成。全程只跑本会话入口启动的三卡任务。

## 实测结果（23:17:23 回收，23:18:05 记录）
- 成片（原速 1344×768，96 帧/24 fps 审片）：[g007-3](outputs/g007-3.mp4) sha256 `a7389621982599ca09eb6ef7cdae17facaf5d6390341c79d4f36bf1b603294a3`；[g007-4](outputs/g007-4.mp4) `40addde6e925e2739a954c2c40a10809f16820e28d7f40960e6d14d656bb8b88`；[g007-5](outputs/g007-5.mp4) `d5554b8ae4a5d281c13af7bb70394ce97f6582af0c6e077768dce052bedf63cc`。三片均由同一 `bounded_loop.py tick` 入口启动/回收/探针，`evidence/obs-g007.json` 绑定视频哈希、种子（9653171/2/3）与代理评审。
- 自动探针：vs bare MAE 5.354/7.489/8.020 px；vs ref MAE 47.410/49.973/56.714；**gain over bare 1.340/1.473/1.738 px**；晚段橙光 **16/389/250 px @71/85/74**。
- 代理目检（`controller/reviews/agent-g007.json`；全分辨：`outputs/g007-3-f56.jpg`、`outputs/g007-4-f24.jpg`、`outputs/g007-5-f60.jpg` 双侧手轮，`outputs/g007-5-f76.jpg`/`g007-5-f84.jpg` 倒扣底盘亮橙斑）：三粒 `identity_unique_car_vault=true`；`vault_handwheel_unique=false`、`flip_direction_and_roof_chassis_visibility_correct=false`、`timing_within_tolerance=false`（三门皆不及格；种子4/5 另失 `no_unsourced_glow`，种子3 橙光 16 px 不代表其他门通过）。全程单车单金库，但仍晚滚/错向、相邻面双手轮，无源橙色亮斑。
- `loop.py record`：**REJECTED**，失败键 `['flip_direction_and_roof_chassis_visibility_correct','no_unsourced_glow','timing_within_tolerance','vault_handwheel_unique']`；g007 与 g003/g006 同失败键，逐粒增益差≤0.199 px（与 g006 差 −0.084/−0.044/+0.033 px）→ 等价失败、policy **v8**，预算 2/2 用完、`budget_exhausted`。

## 结论与停止/重开
- **结论**：按实际选取 latent 时间对齐的对照没有带来实质控制进展；画面与 g001/g003/g006 同质。这是代理目检的阴性结果，不是人工验收，也未做跨模板。此前 g002（强度消融）、g005（加 MSE）同样 REJECTED；g004（LSRA 拉参考潜向量）虽像素增益高但破坏几何、出现双车/多手轮重影，更差。**g001–g007 无通过轮次。**
- **停止**：同类 LRAG（局部参考 latent 锚点）及参考潜空间距离/时间锚点续调立即停止，不再改 η、权重、时间索引/偏移或重跑同质组合，不把总像素增益或 AST 门禁当画质/算法发现。
- **重开条件（同时满足才开新轮）**：(1) 换控制轴——解码帧/源帧域的显式遮挡、实例一致性或几何条件，而不是继续拉参考 latent 行；(2) 先实测 H3 潜编码、107 原始帧、96 审片帧与显示时码的映射（含补齐/裁剪/token_drop 与末端回退）再定时序目标；(3) 新机制代码门禁 PASS + 事前逐门可证伪预测（唯一实例、手轮唯一、翻滚朝向与底盘可见性、时序、无源光），保持验收标准不变。当前会话不自动重开。

## 收工核验（23:22，协调端代理审计；本轮用户未审片或代码接力）
- 推送 `02f5df3b..e7bf6930` 成功（18 LFS objects/83 MB）；`git ls-remote origin refs/heads/main` 与本地 HEAD 同为 `e7bf6930a3de6b0220ffa10dcbd4ad83785eafa3`。
- 对 `media/rounds/<round>-seed3cols-{orig,slow4x}.mp4` 逐轮（bare,g001..g007 共 16 条）用 `media.githubusercontent.com/...?...download=1` 实际下载：**16/16 HTTP 200，下载文件 sha256 与本地一致**（原速 4.000 s、慢放 15.958 s 逐轮可点开）。
- `python3 -m unittest discover -s controller/tests`：**28 tests OK**。g007 三粒原片/审片/日志/receipt 与 g006 新证据均已提交；g007/g006 的 `constraint.py` 原字节与 sha256 保留未改。审片为代理目检，非人工验收；未做跨模板验证。
