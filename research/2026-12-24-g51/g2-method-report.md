# G51 方法报告：G1 实际失败与 G2「参考优先减枚举＋速度范数稳幅」组合包

冻结与提交顺序：G2 补充预注册 `g2-prereg.md`（14:10 冻结；不改 G1 原 `README.md` 的哈希或任何门槛）→ 控制器 `--allow-g2` 实际运行新旧脚本 → 六条 G2 各提交一次。本报告先记录改前证据与方法，**不预填出片结论**。

## 1. 为什么改：来自 G1 盲审而非自动器

G1 三对同输出种子比较物理接地火花参考（rebound）与同几何无粒子参考（nospark）。协调端六条盲审（`evidence/g1/director-blind-review.md`）保留的方向/单滚和倒扣长滑是正向观察；归并的真实失败为：

| failure key | 实际失败证据（协调端盲审） |
| --- | --- |
| `ground_spark_readout` | rebound v03、v05、v06 车底出现上喷式亮点，不能逐帧对应低位参考的接地接触；v01/v02/v04 火出现在对应时刻 unknown。nospark v04 后段下缘有真实滚动摩擦划火，v06 下缘火光，不能说“全是接地火”，也不能把后段接地火冒充 F40–50 首触证据。 |
| `nospark_control_toggle_not_confirmed` | 同一 nospark 物理参考下六条仍有巨大上喷或下缘亮痕；v05/v06 更早更猛，v03 多段悬空上喷。粒子层开关没有被成片读出为清晰反事实分离；不能把 rebound 的较克制亮点宣称为因果控制有效。 |
| `photographic_appearance_preserved` | 低机位见证 v01/v02/v04 的非预期橙色光爆可见；v03/v05/v06 低位构图失配至不可判。源视近场几何可证翻转，但生成片摄影结构在此组有可见失败；不丢失败样本。 |

旧计量 `unknown_keys`（left-door old-injury local preservation、roof contact timing、roof plastic residual persistence）保持 unknown，不冒充通过。G2 只针对上述三项实际失败，不改变任何验收门槛。几何/物理源视的接地火花可从独立低位看到，但**源视可见不等于生成片可见**；这正是本轮必须保留的阅读鸿沟。

## 2. 从研究到本轮实际代码：不是系数旋钮

- **Imagen 的 dynamic thresholding**（Saharia et al., 2022）显示：预测 x0 的少数组件可以离群并伤害后续去噪，故按范数/百分位截断，而不是把离群幅度原样注入。我们把它迁移成视频速度的逐行鲁棒缩尾（RFVW）。它是通用输出稳幅器，不是已知的火焰定位网络。
- **FreeControl**（Mo et al., CVPR 2024）揭示训练无关控制中结构/appearance control 与文字指令竞争，提醒“输入里没写”不等于模型不生成。我们借这一冲突诊断，实际没有实现其主成分 guidance；对应动作是去掉暴露的显式火花文字枚举并加 RFVW。
- 原生 H3 denoise loop 可经 `model_forward` 注入每步 `v_video`。修改仅在推断返回之后、Euler 更新之前，**不改上游代码、模型权重、LoRA、步数、flow shift、CFG、种子、目标分辨率/帧数/时长，不后期编辑光效**。

### 2.1 RFVW 精确定义与尺度

对 `v_video ∈ ℝ^{...,D}` 的每个末轴向量，取本步非零行范数的中位数 `m`，上限 `c = 3.0 m`；若该行范数超过 c，仅把该行缩到长度 c，方向不变；其余行、零行、非有限输入不强行覆盖（fail-open）。默认 `cap_mult=3.0` 是冻结的鲁棒尺度，不按输出效果调参。每个进程的 `logs/rfvw-runtime.jsonl` 记录 pid/step/shape/median/max/clipped/cap；`boot` 日志在 worker 加载时已经看到三条 `g51-reference-first-rfvw-v2.0.0 wrapped`，证明打过进程级补丁；**是否实际减少成片火光只由后续盲审和运行时截断记录决定，boot proof 不是效果证据**。

### 2.2 真实执行过的测试与旧行为反例

`controller/loop.py --allow-g2` 真跑并写 `evidence/g2-test-executed.json`：`allowed=true`, `reasons=[]`。新测试 `tools/test_reference_first_sampling.py` 返回0：固定随机张量（单行植入离群速度）旧最大范数 **214.209**、旧中位范数 **2.69593**、鲁棒上限 **8.08779**、新最大 **8.08779**、被缩行数 **1**、离群行前后方向余弦 **0.99999994**、普通行最大差 **0.0**。旧行为反例 `tools/test_legacy_no_winsorization.py` 确实返回1：`OLD identity output max norm 214.209 vs robust cap 8.088`。这证明“有可测量的速度保护”而非只声称换了算法；并不证明它就是生成片合格的充分条件。

### 2.3 文本条件：去掉显式亮迹枚举

G2 文本只把 G1 的 “Broken glass, water spray and brief orange metal friction sparks from the roof rails.” 改成 “Broken glass and water spray. Any brief contact effects must be visibly supported by the supplied reference footage; otherwise keep the body panels dark and unchanged.”；其余动作/摄影词、模型、图与原生视频输入保持同一。G2 是「去枚举文本 + RFVW」组合包，没有第三臂独立拆出二者贡献；这是明确混杂。若效果好，可以说该组合缓解了先验/失控速度的失败，不能说单独 RFVW 或纯模型时序理解变强。若仍失败，则组合假说被证伪，保持失败并停止 G2（不 G3）。

## 3. 待结果回答的唯一问题与预判

在B生成机保持模型/步数/种子/两臂源视不变（A只做独立测量，不提交生成）下，是否看到：① nospark 相对 G1 同条件不再容易上喷，rebound 与 nospark 出现可读反事实差异；② rebound 活跃火位置更依附接地/后滑而非上喷，同时不丢回弹后倒扣；③ 摄影结构未被换算法破坏，尤其低机位见证不因动画烟火掉真实感。若只有“完全没火”但构图/结构更差，或仍 under-/over-fire 不可读，均不能报为支持。四秒上限、未知 abstain、六条一起报告与不挑种子沿用原预注册。实际结果另行追加，不由本方法报告代替。
