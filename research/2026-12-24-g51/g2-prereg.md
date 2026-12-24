# G51 G2 补充预注册：Reference-First Velocity Winsorization（RFVW，参考优先速度缩尾）

冻结时间：2026-12-24 14:10 +08:00（首条 G2 提交前）。本文件是 G1 `README.md` 之后另行补充的 G2 预注册，**不改动 `README.md` 的既有硬门槛、四秒时长、两臂三配对种子、盲评字段或 G1 冻结哈希**。G2 只执行一次，不授权 G3。

## 1. 唯一问题与 G1 实际失败

固定原生 24 fps 物理参考与同一批三对种子，是否能用一种不依赖加亮源视、也不只调系数的推断时机制，定量减少 G1 的“参考里没有显式亮迹、文本/时间先验却合成大面积上喷或晚发火”的失败？

G1 实际失败（协调端盲审 `evidence/g1/director-blind-review.md`，已逐条转录并由控制器归并）：`ground_spark_readout`（v03/v05/v06 上喷、无对应接地；v01/v02/v04 对应时刻 unknown）、`nospark_control_toggle_not_confirmed`（六条均有火，nospark 也喷/划火，不能归因于粒子层开关）、`photographic_appearance_preserved`（v03/v05/v06 fail）。这不是把泛化否决 `coordinator_not_pass` 改名成通过；G1 的测量失败和不明项均保留。方向/单滚、倒扣长滑是可保留的旧优点，不是 G2 要修复的失败项。

机制假说：G1 的 `inputs/timing.txt` 显式枚举 “brief orange metal friction sparks from the roof rails”，而真实源视的主体是暗表面之间的差异、低位见证与接触；Ref2VA 的文本语义先验相对视觉证据过强，去噪速度在少数空间 token 产生离群更新，表现为无须支撑的上喷/爆亮。G1 nospark 仍见火是该假说的直接反例动机。待验证，不预判成立。

## 2. 研究来源与本轮实际改编（并不冒称照搬论文）

- Imagen（Saharia et al., 2022, arXiv:2205.11487）的 dynamic thresholding：对预测 x0 按百分位截断，再继续采样；超限值不应以原幅度直接注入。G2 把“鲁棒截断预测”的思想改编到 H3 **视频速度** `v_video` 的逐 token 范数：每步取所有末轴向量 L2 范数的中位数 m，超过 `cap_mult=3.0 × m` 的行按模长缩至上限，方向不变，其余行不改；零输入、非有限/非正 cap fail-open。相对原预测的改动是选择性的、可量测的，而不是重新调基模权重或步数。它是输出侧通用稳幅机制，并非已知的面部特效定位器；能否改善热亮痕是待验假说。
- FreeControl（Mo et al., CVPR 2024）把 appearance guidance 与文本/空间条件的竞争作为训练无关控制的核心，提醒控制信号与文字冲突时不能假定条件忠实。我们借鉴这个冲突诊断，**不声称实现其主成分 guidance**；本轮真实改动是上条 RFVW + 下条文本条件减枚举。
- G1 H3 本地源码审计（只读）：官方 denoise loop 仅正分支 distilled，`model_forward` 是原生每步插口；我们仅在该进程 monkeypatch 助手，不改上游文件、不加 LoRA、不换权重、不改 flow shift/steps/seed/分辨率/时长，不编辑输出视频。

### 2.1 代码改动与可执行反例

公开 `tools/reference_first_sampling.py`（`g51-reference-first-rfvw-v2.0.0`）：Numpy 参考算术 `winsorize_numpy` + Torch 运行时 `wrap_denoise_loop`，只改每步 `v_video` 的行范数。与 G1 无保护快照的真实源哈希差异保存在 `controller/g2-plan.json` 的 `code_changes`。`tools/test_reference_first_sampling.py` 在固定随机张量中植入一行为 60 倍离群：旧最大范数约214.209、鲁棒上限8.088，新实现正是 cap=8.088、clipped_rows=1、离群方向余弦≈0.99999994、普通行数值差0；旧行为反例 `tools/test_legacy_no_winsorization.py` 在同样植入上因214.209>8.088退出1。控制器不是读声明，而是实际运行两脚本并校验返回码/哈希，结果写 `evidence/g2-test-executed.json`。

**生效层：**B 机三个本轮自有 G51 worker 由私有 `worker/sitecustomize.py` 加载公开模块并包 `minimax_h3_denoise_loop`；`worker/launch.sh` 显式 `G51_RFVW=1 G51_RFVW_CAP=3.0`，日志 `logs/rfvw-boot.log` 与 `logs/rfvw-runtime.jsonl` 记录 pid、step、形状、截断数、中位/最大范数；每条任务记录另抓自身 guard 证据。没有实际 boot 日志或运行时步次证据则不称“已实际启用”。

### 2.2 文本条件：去掉显式特效枚举（此为上一轮诊断出的暴露变量）

`inputs/timing.txt` 是 G1 实际输入（sha `b149ebde…02de3`）。G2 冻结 `inputs/timing-rfvw-g2.txt`（sha `11bd30ac…57930`）只把 “Broken glass, water spray and brief orange metal friction sparks from the roof rails.” 改为 “Broken glass and water spray. Any brief contact effects must be visibly supported by the supplied reference footage; otherwise keep the body panels dark and unchanged.” 其余动作、车型、机位、摄影词、海量钢砖、门、暗色描述保持原文；新文本不出现 sparks/flames/fire 等会直接启动亮痕的枚举词。**这是有意改变文本条件**，不是把 G1 原词偷偷混入算法；所以 G2 是组合包（文本去泄露 + RFVW），没有第三臂分解两者的独立贡献。若 G2 有改善，不能把全部功劳单独归给缩尾，也不能报成纯模型能力。若没有改善，则这个组合假说被证伪。

## 3. 固定输入/变量与停止条件

- 模型 MiniMax-H3 `fl2va+ref2va`（Ref2VA 请求），14 steps，flow shift 3.8、audio flow shift 3.0，短边768、16:9、4 s、24 fps、原图三张锚/参考布局完全沿用 G1。`/health` 后等待自启，不把加载慢当模型效果。
- G2 六任务 = 同 G1 的 rebound（物理接地火花参考）与 nospark（同一物理变形、粒子层关）两臂 × seed 9653171/2/3，仍以三组同卡对配对；不选种子、不重跑挑好结果。两臂源参考视频哈希仍为 G1 冻结值（rebound `ee346072…01c1d`，nospark `56b1c0ba…9192`），hero/end 同 G1。源视不改、不增亮；本轮不重渲染。
- 唯一新算法包是文本条件去枚举+RFVW。步数、CFG、模型权重、目标时长、帧数、输入视频、种子均不变。G2请求名 `g2-{rebound,nospark}-s{1,2,3}`。
- 停止条件：每任务一次提交；若超时/失败不静默重试，先查原任务，只有证据显示未开始/明确可归属才决定；G2 结束后不启动 G3。以证据实际存在为准，不自宣通过。

## 4. 盲评沿用与辅助诊断（不降门槛）

协调端仍盲审六条原始成片（单警车/单车库、单次顺滚、可辨摄影、接地火时窗/位置、倒扣长滑、左门旧伤和新车顶残余等原字段）。G2 只看**是否实际改善了所针对的失败分布**：1) 无火反事实是否可读出更少/无悬空上喷，和 rebound 是否可区分；2) 上喷是否减少，亮迹是否贴近接地/后滑帧窗；3) 摄影结构是否保持。上喷消失但火完全不出现仍不等于参考开关成功；时序 unknown 不写 pass。主视若仍不可测，要如实归 unknown，不能把低位见证的物理结果当生成片通过。四秒/原门槛不改；末帧不作特效编辑。

自动辅助（不参与控制器判定）：沿用 G51 `tools/roll_eval.py` 对96帧成片作尾灯方向审计；计算每帧画面、特别是车底/车顶下缘暖色高亮簇的数量/面积/时刻分布并与 G1 同臂对照，用于核对假说，不是视觉验收替代。最终 G2 可允许结果含 unsupported/部分失败；报告三对的方向差、火像素/上喷窗口、截断计数及来源，明确组合包混杂。

## 5. 来源可追溯
- G1 协调端盲审与审片转录：`evidence/g1/director-blind-review.md`、`evidence/g1/review-table.json`。
- 机制研究原始工具输出证据：`evidence/g2/g2-test-executed.json`、正式推断运行时私有日志待实际出片后回传；不预填。
