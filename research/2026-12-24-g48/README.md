# G48：离散实例与源帧物理条件的前向控制（进行中）

## 本轮唯一问题

在冻结的 4 秒镜头生成里，**独立的显式实例掩码、部件、深度、可见性和源帧事件条件**，经**实际训练的小型前向物理条件适配器**注入去噪过程，能否比同种子无适配器基线降低金库重复手轮、橙光候选与翻滚时序偏差，同时不被生成画面当作像素锚点照抄？本轮先验证「条件是否真的可学、前向注入是否非零、时间轴如何对应」；**4 秒整段尚未通过独立验收，不扩片**。

## 输入与冻结配置

- 同一 G47 4 秒镜头、同一批 seeds（9653171/9653172/9653173，下文 s1/s2/s3），同机同生成设置：H3 fl2va，14 步，time shift 3.8，seconds=4，首尾帧 hero/end，提示词 `prompts/timing.txt` 未改，anchor 0.62 early=true；生成 1344×768×107 帧 / 24fps。**审片**从生成结果裁到 96 帧 1344×624（保留每帧原分辨率）；原始 107 帧文件保留在 `takes/`。
- 条件图 `h3/atlas_24x42.npz`：从 G47 显式几何 atlas 降采样得到 owner3（背景/警车/金库）、part5、depth1、events3（contact/damage/impulse）；owner 另保留软概率权重。**不含任何源帧 RGB 像素或生成画面像素**。
- 基线 bare（无适配器，同 seeds）；生成器/版本/提示词/参考 hash 以 `takes/*.sha256` 与文末哈希表为准。

## 裸基线与独立评价器（先发布，供后续每轮对照）

- 三片 bare：`takes/b1-s1.mp4`、`takes/b1-s2.mp4`、`takes/b1-s3.mp4`；审片裁切 96 帧：`media/bare-s{1,2,3}-96.mp4`；严格 4× 慢放：`media/bare-s{1,2,3}-slow4x.mp4`；抽帧图：`review/b1-s*-sheet.jpg`、`review/b1-s*-first44.jpg`、`review/bare-s2-f85.jpg`、`review/bare-s3-f76.jpg`。独立探针（仅量测，不判定）：`evidence/eval-bare-s*.json`。
- 代理目检（生成代理的目检，**不是**用户验收、也不是真人验收）：三片均只有一辆警车、一个金库全段未出现整对象复制；但 s1 的 F48/56、s2 的 F24 金库侧面出现**第二只手轮**；s2 的 F85（车底接触处）与 s3 的 F76（车顶附近）出现**饱和橙色高亮候选**；翻滚相对 G44 几何预演时序偏慢（G44 F24 已近翻正，s1–s3 的 F24 仍侧碰）。基线不是通过样本。
- 独立评价器 `tools/evaluate.py`（冻结参数 `g48-eval-1`，只用解码视频）：检查解码完整性（96 帧），并在第 70–95 帧计算**饱和橙色高亮候选像素数**（ROI x∈[0.30,0.92]W、y∈[0.18,1.0]H；R>225,G>110,B<120,R−G>30；阈值 ≥120 px）。这是候选检出，不是语义裁判；阈值来自 G47 已使用的先验，**未在标签上调参**。
- 评价器反例/验证 `tools/validate_evaluator.py` → `evidence/evaluator-validation.json`：11 条真实解码片段（按视觉标签预登记，本轮未参与调参）6 正 5 负，检出 **TP=6, FP=0, TN=5, FN=0**（recall=precision=1.0，**只覆盖橙光候选，不代表整片验收**）。状态机单测全部通过：有完整独立复核才可 PASS；未知字段→ABSTAIN；任一结构失败→FAIL；橙光候选不能被复核分数覆盖（仍 FAIL）。
- **结构检查没有自动检测器**（单只手轮、翻滚方向、车顶落地时序）：`structural_detector_coverage=0.0`，无盲化独立审片记录时一律 **ABSTAIN/FAIL，绝不默认通过**。机器只报 Candidate/ABSTAIN，不冒充漏报为零。裸基线评估：s1`late_orange_max_px=19`（无橙光候选，但结构待盲审→ABSTAIN）；s2 `435`@F85→FAIL；s3 `169`@F76→FAIL。代理复核与自动门分开记录，不把上一级协调意见写成用户目检。

## 方法

1. **前向条件编码器** `h3/encoder.py`：5D 条件 `[B,12,T=32,24,42]` 经 3D 卷积（3 类 owner、5 类部件、深度、3 种事件）→ owner/part/depth/events 头与 64 维条件 token。时间嵌入采用显式 `t_idx` gather，修复 variable-batch 和前缀错位；不使用硬编码 reshape。训练种子 4801、240 轮，结果见下；留出块表现是信号探针，不当作物理真值。
2. **适配器 CPFA** `h3/adapter.py`：条件图卷积下采样（12→64→64），与 H3 latent（96→64）投影、去噪步 σ 与时间嵌入融合，轻量头输出 96 通道 **velocity 修正**；基础模型冻结不训练。训练脚本 `tools/train_adapter.py`，种子 4842、160 轮。
3. **注入** `h3/constraint.py`：每步由 `clean_pred = target_rows + σ·velocity` 与显式条件图前向得 `rv`，`velocity ← velocity + β(step)·(rv − velocity)`，β(step)=βmax(0.35+0.65·sin(π(step+1)/14))，βmax=0.35。纯前向无梯度，不读目标 latent rows，不读源 RGB。对照规划：`bare` / `cpfa` / `cpfa-shuffle`（条件时间 roll7）/ `cpfa-zero`（条件置零），同权重同种子。
4. **训练目标核实**：原训练脚本误写 `xt=x0+σ·eps, v=−eps`；经查 H3 源码 `denoise_loop.py`（x0=x+σv；xnext=(1−σnext)x0+σnext·noise），应为 `xt=(1−σ)x0+σ·eps`，目标 `v=(x0−xt)/σ=x0−eps`。`time_request.py::minimax_h3_time_shift_sigmas`：base 从 1 到 0，shifted=shift·base/(1+(shift−1)·base)，14 步 shift=3.8 取前 14 个。修正后训练到 x0 RMSE：train 1.189→0.253、holdout(8,9,10,11,22,23,24,25) 1.283→0.268；v_cos 约 0.62(train)/0.43–0.58(holdout)。**离线拟合≠生成有效**，不能代替视频对照。
5. **PRS 只作逆向读出诊断**：固定一步 x0，梯度经冻结 encoder 还原 owner/part/depth/events（`tools/train_encoder.py`，种子 4801、240 轮）。train owner_acc 0.996 但 holdout owner_acc 0.833、fg 0.495、金库 IoU 0.337、加噪 fg 0.493——过拟合/泛化弱；因此 PRS 生成不计入前向物理条件模型，更不作为本轮成功证据。
6. **时间轴**：107 源帧进入编码器后形成 **32** 个内部时间格×24×42×96；审片为 **96** 帧（24fps=4 秒）。G47 把「1 内部格=1 审片帧」写错，本轮依据源码/测试否定该假设。`cap1` 首次成功写出 `captures/encoded-7.npz`（32256×96 fp16；sha256 f1ec31ea…995）后，旧脉冲探针因把 2D rows 当 4D 报 `axis 2 is out of bounds for array of dimension 2` 失败（失败回执保留）。探针重写为**独立单源帧白帧干预**：灰底 107 帧 baseline vs 仅某一源帧为 255，逐帧独立 encode（默认探针 F0/24/34/40/49/96/103/106），输出 `pulse_independent` 与 `captures/pulse-7.npz`；不把源码公式或猜测写成实测。`cap2` 启动时误用旧版客户端端口（健康等待空转、零请求），核对无请求后终止并留存 aborted 记录；`cap2b` 用本目录 `run48.sh` 正确入口提交。

## 执行与成本台账（截至 00:59 +08）

| 项 | 节点/卡 | 名称 | 状态 | 结果 |
| --- | --- | --- | --- | --- |
| bare ×3 | B / GPU4–6 | b1-s1/s2/s3 | 完成 | takes/b1-s*.mp4; media/bare-s*-96.mp4; 严格4×慢放 |
| 采集 cap1 | B / GPU7 | cap1 | 失败：pulse形状错误，encoded已写 | artifacts/encoded-7.npz；回执保留 |
| 采集 cap2 | B / GPU7 | cap2 | 空等：旧入口端口错，无请求；已终止留 aborted | 无回执；superseded |
| 采集 cap2b | B / GPU7 | cap2b | 已产生 pulse_independent+encoded（生成进行中） | captures/pulse-7.npz；日志/回执待下载；实测分析见下节 |
| PRS ×3 | B / GPU4–6 | p1-s1/s2/s3 | 失败：Inference tensors cannot be saved for backward；已定位修复，未再同名提交 | 失败回执保留 |
| CPFA ×3 | B / GPU4–6 | c1-s1/s2/s3 | 00:59:28–40 提交，运行中 | 约 1–2 分钟/片（不含约 6 分钟模型加载） |

- 资源与归属：本地仅轻量 MPS 训练与 ffmpeg；远端用授权空闲 GPU。节点 A 曾有三路加载不健康（内存余量 28 GiB、swap 满、负载高），按资源约束立即只结束自有加载进程、清理自有补丁缓存与专属临时缓冲（316 MiB），**未重启 A 三路、未动他人进程、未清系统缓存**；随后 A 可用内存约 108 GiB，A 不承担生成。节点 B 自有 4 路生成/采集。节点标识仅用于归属，机器地址、端口、专属目录与用户名不进公开仓库。
- 失败记录：`cap1`、`p1-s*`、`cap2`（aborted）回执/日志保留在运行记录；不重复同名提交，不把失败写成成功。费用：授权空闲 GPU，无新增付费服务；生成为 0 增量账单，人工/代理时间未货币化；训练仅本地电费级别。

## 独立审片与失败暴露

- 评价分项分别记录：机器门（解码/橙光候选）、盲化代理签核（结构四字段）、上一级复核；**从不做平均分**。任一硬项失败即拒，缺证据 ABSTAIN。
- 目前只有代理目检 + 机器橙光门完成验证；未做真人评审，未完成盲化独立复核。正式 PASS 结论只能由独立复核给出；本报告只写阶段性 FAIL/ABSTAIN 与原因。

## 文献与原始来源

- ControlNet：Lvmin Zhang, Anyi Rao, Maneesh Agrawala. *Adding Conditional Control to Text-to-Image Diffusion Models*. ICCV 2023. arXiv:2302.05543（https://arxiv.org/abs/2302.05543）。可训练条件支路加在冻结生成主干上，是本轮「冻结 H3 + 外接条件适配器」的直接类比；本轮条件为自研离散实例/物理事件而非其空间控制原版。
- T2I-Adapter：Chong Mou et al. *T2I-Adapter: Learning Adapters to Dig out More Controllable Ability for Text-to-Image Diffusion Models*. arXiv:2302.08453（https://arxiv.org/abs/2302.08453）。小而轻的适配器桥接外部结构条件，支持「条件编码器 + 主干冻结」的可行性。
- SparseCtrl：Yuwei Guo et al. *SparseCtrl: Adding Sparse Controls to Text-to-Video Diffusion Models*. ECCV 2024, arXiv:2311.16933（https://arxiv.org/abs/2311.16933）。在预训练 T2V 上用稀疏时刻条件支路控制；提示条件稀疏、覆盖不均与分布外会带来失败，不能把「接了控制」当成必然改善本镜头。
- 以上仅定位；本轮所有 H3 源码事实、训练、对照与失败均在自有环境实测。待 CPFA 实拍返回后按实测失败再读原始论文、修订机制并重生成，不把预设消融当自我研究结论。

## 待回结果

- CPFA/PRS 修复后的生成、c1 三片审片、pulse-7 实测、独立盲审、慢放/对照、公开推送与 ops 收尾尚未完成；本文件在结果返回后更新，不先写成通过。
