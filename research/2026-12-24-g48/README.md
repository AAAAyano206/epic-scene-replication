# G48：离散实例与源帧物理条件的前向控制——第一轮负结果与实测时间轴

## 一句话结论（2026-12-24 01:10 +08）

**本轮没有得到可播出的通过片，停止继续沿着 LRAG / CPFA 做同样思路的微调。** 冻结配置下：裸基线 b1×3 仍有金库第二只手轮、晚段饱和橙光候选和翻滚偏慢；PRS 三次都在生成前因推理张量不能反向求导而技术失败；真正跑完 14 步的 CPFA c1×3 经独立门全部 **FAIL**（严重噪点/重影/结构破碎，s3 另有 271 px 橙光候选；API 任务回执 status=failed, progress=99，随后从恢复入口取回完整 107 帧成片，只能作失败证据）。同时，本轮的**独立脉冲实测**发现 107 个源帧到 32 个 latent 时间格是**非均匀、且尾部塌缩到 cell 31**，先前训练用的均匀 `t_map` 与时间 roll 假设都不成立（见下节）。

## 本轮唯一问题

在冻结的 4 秒镜头生成里，**独立的显式实例掩码、部件、深度、可见性和源帧事件条件**，能否通过**实际训练的小型前向物理条件适配器**注入 H3 去噪过程，相对同种子无适配器基线降低金库重复手轮、橙光候选与翻滚时序偏差，同时不被生成画面当作像素锚点照抄？本轮同时先验证三件事：条件是否真的可学、前向注入是否非零且不破坏画面、源帧到内部时间格如何对应。

## 输入与冻结配置

- 同一 G47 4 秒镜头、同一批 seeds（9653171/9653172/9653173，下文 s1/s2/s3），同机同生成设置：H3 fl2va，14 步，time shift 3.8，seconds=4，首尾帧 hero/end，提示词 `prompts/timing.txt` 未改，anchor 0.62 early=true；生成 1344×768×107 帧 / 24fps。**审片**从生成结果裁到 96 帧 1344×624（保留每帧原分辨率）；原始 107 帧文件保留在 `takes/`。
- 条件图 `h3/atlas_24x42.npz`：从 G47 显式几何 atlas 降采样得到 owner3（背景/警车/金库）、part5、depth1、events3（contact/damage/impulse）；owner 另保留软概率权重。**不含任何源帧 RGB 像素或生成画面像素**。
- 生成器/版本/提示词/参考 hash 与各成片 SHA-256 见 `takes/*`、`artifacts/c1/hashes.json` 和各 `evidence/eval-*.json`。

## 裸基线、独立评价器（先行发布）

- 三片 bare：`takes/b1-s1.mp4`、`takes/b1-s2.mp4`、`takes/b1-s3.mp4`；审片裁切 96 帧：`media/bare-s{1,2,3}-96.mp4`；严格 4× 慢放：`media/bare-s{1,2,3}-slow4x.mp4`；抽帧图：`review/b1-s*-sheet.jpg`、`review/b1-s*-first44.jpg`、`review/bare-s2-f85.jpg`、`review/bare-s3-f76.jpg`。独立探针（仅量测，不判定）：`evidence/eval-bare-s*.json`。
- 代理目检（生成代理的目检，**不是**用户验收、也不是真人验收）：三片均只有一辆警车、一个金库全段未出现整对象复制；但 s1 的 F48/56、s2 的 F24 金库侧面出现**第二只手轮**；s2 的 F85（车底接触处）与 s3 的 F76（车顶附近）出现**饱和橙色高亮候选**；翻滚相对 G44 几何预演时序偏慢（G44 F24 已近翻正，s1–s3 的 F24 仍侧碰）。基线不是通过样本。
- 独立评价器 `tools/evaluate.py`（冻结参数 `g48-eval-1`，只用解码视频）：检查解码完整性（96 帧），并在第 70–95 帧计算**饱和橙色高亮候选像素数**（ROI x∈[0.30,0.92]W、y∈[0.18,1.0]H；R>225,G>110,B<120,R−G>30；阈值 ≥120 px）。这是候选检出，不是语义裁判；阈值来自 G47 已使用的先验，**未在标签上调参**。
- 评价器反例/验证 `tools/validate_evaluator.py` → `evidence/evaluator-validation.json`：11 条真实解码片段（按视觉标签预登记）6 正 5 负，检出 **TP=6, FP=0, TN=5, FN=0**（recall=precision=1.0，**只覆盖橙光候选，不代表整片验收**）。状态机单测全部通过：有完整独立复核才可 PASS；未知字段→ABSTAIN；任一结构失败→FAIL；橙光候选不能被复核分数覆盖（仍 FAIL）。
- **结构检查没有自动检测器**（单只手轮、翻滚方向、车顶落地时序）：`structural_detector_coverage=0.0`，无审片记录时一律 **ABSTAIN/FAIL，绝不默认通过**。机器只报 Candidate/ABSTAIN，不冒充漏报为零。裸基线评估：s1 `late_orange_max_px=19`（无橙光候选，但结构未知→ABSTAIN）；s2 `435`@F85→FAIL；s3 `169`@F76→FAIL。代理复核与自动门分开记录，不把协调意见写成用户目检。

## 方法（实际实现的机制）

1. **前向条件编码器** `h3/encoder.py`（只服务 PRS 诊断）：5D 条件 `[B,12,T=32,24,42]` 经 3D 卷积（3 类 owner、5 类 part、深度、3 种 events）→ owner/part/depth/events 头与 64 维条件 token。时间嵌入用显式 `t_idx` gather（修复 variable-batch 与前缀错位）。训练种子 4801、240 轮；**留出块表现弱**：train owner_acc 0.996，holdout owner_acc 0.833、前景 owner_acc 0.495、金库 IoU 0.337、加噪前景 0.493；能量 train 0.051→holdout 3.136。它只作逆向读出诊断，不当作高保真物理真值。
2. **适配器 CPFA** `h3/adapter.py`：条件图卷积（12→64→64），与 H3 latent（96→64）投影、去噪步 σ 与时间嵌入融合，轻量头输出 96 通道 **velocity 预测**；基础模型冻结不训练。训练脚本 `tools/train_adapter.py`，种子 4842、160 轮，只用单条参考序列的 24 个 latent 时间格（8 个留出）。
3. **注入** `h3/constraint.py`：每步读当前采样状态 `x_t`（即 `video_target`）与速度 `v`；适配器前向 `rv = model(x_t, cond, σ)`，`v ← v + β(step)·(rv − v)`，其中 `β(step)=βmax·(0.35+0.65·sin(π(step+1)/14))`，βmax=0.35。纯前向无梯度，不读目标 latent rows、不读源 RGB。计划对照：`bare` / `cpfa` / `cpfa-shuffle`（条件时间 roll7）/ `cpfa-zero`（条件置零），同权重同种子；本轮仅实跑了 `bare` 与 `cpfa`（c1）。
4. **训练目标核实与更正**：H3 源码 `denoise_loop.py` 为 `x0 = x + σ·v`，`x_next=(1−σ_next)x0+σ_next·noise`。因此适配器训练用 `x_t=(1−σ)x0+σ·ε`、目标 `v=(x0−x_t)/σ=x0−ε`。**更正上一版 README 的误写**：`h3/adapter.json` 中 holdout 的 `x0_rmse` 从 0.268（σ=0.226）到 1.283（σ=0.98）是**不同 σ 的误差，不是从 1.283 降到 0.268 的训练进展**；其 `v_cos` 在 train 仅 0.53–0.62、holdout 仅 0.43–0.58，`pred_rms` 0.60–0.77。它只是一个弱速度预测器，离线拟合≠生成有效。
5. **PRS（逆向读出诊断）**：以冻结 encoder 将 `x0_hat` 反读出 owner/part/depth/events 的物理能量，对 `x0_hat` 梯度下降再换算回 velocity。修复了加载/推理张量问题后的代码版本没有在本轮取得有效生成：`p1-s1/s2/s3` 三次都在采样前报 `RuntimeError: Inference tensors cannot be saved for backward`（失败回执保留），所以 **PRS 只记技术失败，不宣称其物理效果成立或不成立**。

## 实测时间轴（独立单源帧脉冲，非源码猜测）

- 方法：灰底 107 帧作 baseline；对每个探针源帧 f，仅将该源帧置 255（其余与 baseline 逐字节相同），**独立完整 encode**，对每个 latent 时间格计算 `probe − baseline` 的响应幅值（此处只记正响应 diff_max/diff_mean）。脚本 `tools/pulse_mapping.py`，输入 `artifacts/pulse-7.npz`（3,395,525 B，sha256 `784b2b32…b3c7f9`），输出 `evidence/pulse-mapping.json`。cap2b 的 pulse 采集与 bare 无关，仅为探测时间轴；编码输出 `artifacts/encoded-7.npz`（sha256 `f1ec31ea…` 见日志）。
- 8 个源帧探针 → 受影响的 latent 时间格（阈值 diff_max > 1e-3）：

| 源帧 | 受影响的 latent cell（峰值 diff_max） |
| --- | --- |
| 0 | 0,1,2,3,4（4.61 / 4.20 / 4.00 / 2.78 / 2.01） |
| 24 | 7,8,9（3.66 / 1.77 / 1.28） |
| 34 | 10,11,12,13,14（4.23 / 4.65 / 4.02 / 2.77 / 2.01） |
| 40 | 12,13,14（3.39 / 2.05 / 1.49） |
| 49 | 14（3.57） |
| 96 | 28,29（3.66 / 1.80） |
| 103 | 31（3.11） |
| 106 | 31（2.75） |

- **结论与限制**：① 一个源帧会同时影响连续 1–5 个 latent 格，映射不是「1 格 = N 个源帧」的一一对应，也不是均匀 4 帧步进；② 尾部探针 F103、F106 都只落在 **cell 31**（与源码的尾部重复帧 padding 一致，但不能由 8 个点补齐全部 107 帧的精确响应表）；③ 旧 `t_map=[0,4,8,...,106]` 是未经验证的假定，和实测明显不符（例：cell 14 被假定对应 F51，但实测 F34/F40/F49 都影响 cell 14；cell 31 被假定对应 F106，但实测 F103 也影响它）；④ 该实测说明的是**源帧→latent 的时间条件对齐**，不能直接当作「某一源帧等于某一输出审美帧」或「翻正发生在第几帧」的语义判据。下一步若要重开，应改为源帧域条件对齐（按实测响应表/分块对齐），不要再用均匀 `t_map` 或固定 latent roll。
- 为什么旧的 LRAG 时间对齐也不可信：G47 的 warp 用「+12 latent 格 ≈ 0.5 秒」的均匀假设，已证明没有源码或实测支持；本轮尾帧塌缩进一步否定均匀平移。G48 的训练端 `t_map` 也未修正，所以 CPFA 的失败同时包含**时间条件错位**与**适配器能力不足**两个混淆因素。

## CPFA c1 结果与失败分析（唯一完成的引导生成）

- 提交：节点 B GPU4–6，`run48.sh` 的 `cpfa` 模式，seeds 9653171/72/73 → c1-s1/c2/c3；00:59:28–40 提交，01:03:56–01:04:16 三片落盘。每片检查到 `guide` 事件（`CPFA-forward-v1`, βmax=0.35, adapter_sha256 `d481d968…`）和 **14 条 step 事件**（step 0..13 都有有限 `applied_rms`：s1 0.2566→…→0.1336，velocity rms 从 1.276→1.071、…、1.237→1.142），证明前向注入确实非零且跑完了全部步。
- 技术回执：三片客户端均非零退出；回执 JSON `status: "failed", progress: 99`，但恢复后的 `takes/c1-s*.mp4` 为完整 1344×768×107 帧 / 4.458s（10.3–10.8 MB），96 帧审片裁切均可解码，故**只把成片作为失败证据**，不记为成功任务。
- 成片与哈希：`takes/c1-s1.mp4` sha256 `bb35e242961807963f26fffb4923cc9c921e2a9f12e29af848a970706051c1d6`（10,339,039 B）；s2 `5bffda90a279f045aac0acc98440470d2ef90cec7b83128d1266bd8ad5563144`（10,570,216 B）；s3 `b483298456ef93f7fb326a7c241594757e60ebb7b6566215d4fe69cbd37a1ba6`（10,833,453 B）。审片版 `media/c1-s*-96.mp4`，慢放 `media/c1-s*-slow4x.mp4`（383 帧 / 15.958s，PTS×4；与 bare 慢放同方法，慢放帧数差 1 来自 ffmpeg 输出，不隐藏），对照图 `review/compare-bare-c1-s*.jpg`（左 bare、右 c1，F0/12/…/95）。
- 代理目检失败证据（非真人盲审）：`review/c1-s*-first44.jpg`（F0–44 每 4 帧）、`review/c1-s*-sheet.jpg`（9 帧）。三片 F0 尚可辨认，F4 起即出现蓝白饱和椒盐噪点、双轮廓/重影和糊化纹理；F24–36 金库/警车轮廓融合，F48–84 出现多辆幽灵车/多重金库结构（s1 F84 尤为明显：路面撕裂、车体周围重复碎片）；s3 还出现 271 px 晚段橙光候选。四字段（单车辆/单金库、单只手轮、翻滚方向、落顶时序）在三片均判 **fail**，记录 `review/c1-review.json`（reviewer=autonomous research agent，非 human）。
- 独立门输出：`evidence/eval-c1-s1.json`（FAIL，reasons=`review_fail:*`，orange_max=3@F76）、`eval-c1-s2.json`（FAIL，`review_fail:*`，29@F84）、`eval-c1-s3.json`（FAIL，`orange_candidate_px=271>=120` + `review_fail:*`，峰值 F79）。橙光检测只覆盖饱和橙色候选；结构字段目前无自动检测器，FAIL 的结构依据来自代理目检，不能冒充实机/真人盲审。
- 失败原因（据实记录，不把猜测写成结论）：**① 适配器留出能力弱**：`v_cos` holdout 0.43–0.58、`x0_rmse` 0.268→1.283 随 σ 增大；仅单镜头 24 个时间格训练，泛化差（训练/留出 gap 大）；**② 时间条件错位**：训练/推理都用假定的 `t_map=[0,4,8,…]` 与静态 32 格条件，而实测脉冲显示映射非均匀、尾帧塌缩至 cell 31，条件和当前 latent 不同步；**③ 注入幅度过大且无可靠性门**：14 步每步把速度向弱预测拉 βmax 0.35，step0 的 `applied_rms≈0.26–0.28`（约原始速度 RMS 的 20%），s1 的 step0 后速度 RMS 由 1.276 降到 1.071，随即产生肉眼可见的噪声/重影；**④ 这是 CPFA 当前实现的失败，不是“所有前向适配器/ControlNet 不可行”的证明**。

## 已排除假设、停止线与重开条件

- **本轮停止线**：冻结 seeds 下不继续做 CPFA 同线微调，也不再改 LRAG 的权重/热度；不把「修掉一个橙光像素」当通过，不用平均分掩盖单项退步，不改评价阈值与结构字段。当前判定：裸基线 FAIL/ABSTAIN；CPFA c1 三片 FAIL；PRS 技术失败未产生有效成片。
- **已排除/降级（针对当前实现与证据强度）**：
  1. **LRAG（G47 g003–g007）**：在 G46 基础上确实把身份/对象复制问题改善为“单警车、单金库”且 vs-bare 像素差缩小，但**单个退步**仍在：金库侧脸出现第二只手轮、晚段橙光候选、翻滚时序偏慢；G47 独立复核全部 REJECTED。G47 g004 的像素差增益最大但出现系统性重影，证明“更靠近参考像素/更高增益”≠通过。
  2. **PRS（learned decoder gradient）**：当前只到技术失败；加上 encoder 留出前景 IoU 低，不能靠训练集准确率说服人，故暂不投入生成。
  3. **CPFA-forward-v1（本轮 c1）**：如上有明确成片失败证据与弱离线验证；不再用同 `t_map`/同单镜头适配器直接重试。
- **重开条件（必须同时满足才值得再花生成）**：
  - CPFA 重开：先用**实测源帧响应表/更密的单源帧探针**得到可信的 source→latent 时间条件；在留出数据上先达到可信的 velocity 预测（而非只降训练损失；阈值需预注册），并在离线检查中证明 `x0_rmse` 显著优于 0 残差基线；注入改为**小步、有置信度门控**的残差（如仅高置信单元/步注入），先在单种子做 β 阶梯校准并与同 seed bare 盲对照；只有独立门在 3 个预注册种子上结构四字段全过、无橙光候选且无新退步才进成片。否则只保留为排除记录。
  - PRS 重开：先在 CPU/GPU 做最小梯度单元测试并验证无推理张量异常，再用留出 IoU 达标的 encoder（或直接可微渲染几何，不靠学到的 encoder）跑 3 种子；任何一步失败即停，不把技术失败当负结果，也不把训练集拟合当成功。
  - LRAG 重开：需新的可验证失败证据（如自动检测重复手轮的独立门 + 遮挡感知实例掩码 + 能覆盖侧脸/翻转的时序），并满足“不新增退步”的硬门；禁止在 G44 同一模板上继续扫权重。
- **仍需真人/独立代理**：结构字段（单只手轮、翻滚方向、落顶时序）没有自动检测器，本报告全部结构 FAIL/PASS 仅是研究代理目检；正式验收仍需独立盲审（非同一生成代理）。CPFA 的失败原因分解（时间错位 vs 适配器能力 vs β 过大）未做逐个单变量消融，只能作为下一步重开假设，不能宣称已精确归因。

## 执行与成本台账（截至 01:10 +08）

| 项 | 节点/卡 | 名称 | 状态 | 结果 |
| --- | --- | --- | --- | --- |
| bare ×3 | B / GPU4–6 | b1-s1/s2/s3 | 完成 | `takes/b1-s*.mp4`、`media/bare-s*-96.mp4`、`media/bare-s*-slow4x.mp4` |
| 采集 cap1 | B / GPU7 | cap1 | 失败：pulse 形状错误，encoded 已写 | `artifacts/encoded-7.npz`；失败回执保留 |
| 采集 cap2 | B / GPU7 | cap2 | 空等：旧入口端口错，零请求；已终止留 aborted | 无回执；superseded |
| 采集 cap2b | B / GPU7 | cap2b | 完成（client code=1，API 回执单独存在）：产出 pulse_independent + captured 成片 6,271,617 B | `artifacts/pulse-7.npz`、`artifacts/cap2b/`、`evidence/pulse-mapping.json` |
| PRS ×3 | B / GPU4–6 | p1-s1/s2/s3 | 失败：Inference tensors cannot be saved for backward；修复后未再发有效生成 | 失败回执保留；不计入有效结果 |
| CPFA ×3 | B / GPU4–6 | c1-s1/s2/s3 | 完成 14 步引导；API status=failed(progress 99)，恢复出完整成片但独立门 FAIL | `takes/c1-s*.mp4`、`media/c1-s*-96.mp4`、`media/c1-s*-slow4x.mp4`、`evidence/eval-c1-s*.json` |

- 资源与归属：本地仅轻量 MPS 训练、ffmpeg 与文档；远端用授权空闲 GPU。节点 A 不承担生成；其自有加载进程与专属缓存已按资源要求结束/清理，未动他人进程、未清系统缓存。节点 B 自有 4 路生成/采集已结束，收尾时只回收本轮自有进程与临时缓冲。机器地址、端口、专属目录与用户名不进公开仓库。
- 费用：授权空闲 GPU，无新增付费服务；生成为 0 增量账单；人工/代理时间未货币化；训练仅本地电费级别。
- 复现入口：`tools/evaluate.py`（冻结评价器）、`tools/validate_evaluator.py`（反例/阈值验证）、`tools/pulse_mapping.py`（时间轴实测证据）、`h3/constraint.py`（前向注入实现）、`h3/adapter.py`、`h3/encoder.py`、`tools/train_*.py`；训练权重 `h3/adapter.pt`、`h3/encoder.pt` 均已提交。

## 文献与原始来源

- ControlNet：Lvmin Zhang, Anyi Rao, Maneesh Agrawala. *Adding Conditional Control to Text-to-Image Diffusion Models*. ICCV 2023. arXiv:2302.05543（https://arxiv.org/abs/2302.05543）。可训练条件支路加在冻结生成主干上，是本轮「冻结 H3 + 外接条件适配器」的直接类比；本轮条件为自研离散实例/物理事件而非其空间控制原版。
- T2I-Adapter：Chong Mou et al. *T2I-Adapter: Learning Adapters to Dig out More Controllable Ability for Text-to-Image Diffusion Models*. arXiv:2302.08453（https://arxiv.org/abs/2302.08453）。小而轻的适配器桥接外部结构条件，支持「条件编码器 + 主干冻结」的可行性。
- SparseCtrl：Yuwei Guo et al. *SparseCtrl: Adding Sparse Controls to Text-to-Video Diffusion Models*. ECCV 2024, arXiv:2311.16933（https://arxiv.org/abs/2311.16933）。在预训练 T2V 上用稀疏时刻条件支路控制；提示条件稀疏、覆盖不均与分布外会带来失败，不能把「接了控制」当成必然改善本镜头。
- 以上仅定位；本轮所有 H3 源码事实、训练、实测脉冲、成片与失败均在自有环境完成。按实拍结果，本轮**不进入** CPFA 的下一轮生成；原计划的「改一个计算机制再生成」改为先修正时间轴、提升离线留出与门控后再决定是否重开（见重开条件）。

## 审片与责任边界

- 分项分别记录：机器门（解码/橙光候选）、代理目检（结构四字段）、独立盲审（尚未进行）、用户验收（未进行）；**从不做平均分**。任一硬项失败即拒，缺证据 ABSTAIN。
- 本轮只有代理目检 + 机器橙光门完成；未做真人评审，未完成外部独立盲审。本报告不把代理目检写成用户/真人验收。

## 文件索引

- 成片与材料：`takes/`（原始 107 帧，Git LFS）、`media/`（96 帧观看版与 slow4x）、`review/`（首44帧、9帧表、全分辨率证据帧、bare↔c1 对照图、`c1-review.json`）。
- 机器证据：`evidence/eval-bare-s*.json`、`evidence/eval-c1-s*.json`、`evidence/evaluator-validation.json`、`evidence/pulse-mapping.json`。
- 实测输入：`artifacts/pulse-7.npz`、`artifacts/encoded-7.npz`、`artifacts/cap2b/`（脱敏日志/回执）、`artifacts/c1/`（脱敏日志/回执与 `hashes.json`）。
- 代码/权重：`h3/{constraint.py,adapter.py,encoder.py,adapter.pt,encoder.pt,adapter.json,encoder.json,run48.sh}`、`tools/`。
