# g006 — TW-LRAG 诊断运行：latent 时间索引 t→min(t+12,31)（实测保留，时间轴解释已更正）

> **纠错（2026-12-23 23:09，协调端代理复核；本轮用户没有审片或代码接力）**：本轮最初被写成“把局部几何锚点提前 12 帧（约 0.5 s）”，这是**错误的单位换算**。实际编码是 `encoded.shape=[32,24,42]` 的 **32 个 latent 时间格**，代码对 `f_ref` 取 `f_ref[t+12]`，末 12 格（t≥20）被钳到最后一格 31。**12 个 latent 格不是 12 个放映帧**，不能写“提前 0.5 s”。原始 `constraint.py` 一字未改以保留算法 hash `45da9b679b929ae83d42c6f003189dcae79140b5143e506918aa3f487e5f1d88`；其内联注释 `(~0.5 s)`/`W frames ahead` 是当时作者的误标，不应当作事实引用。更正说明与原始产物一起保留。

## 这一轮实际测了什么
- 代码基线从 **g003** 复制（LRAG 同刻局部锚点 + 原型对比，无 g005 的 latent-MSE），唯一新增变量：`TEMPORAL_WARP_FRAMES = 12`，`_build_cache` 中参考行 `ref_unit[t] = f_ref[min(t+12, 31)]`；语义原型 `pc/pv` 仍取同刻 `f_ref`。因此 **g006 相对 g003 是单变量（时间索引平移）；相对 g005 不是单变量**（g005 多了 MSE 而 g006 没有）。g005→g006 的门禁已保留作执行记录，但**因果对比与 policy 等价判定改用 g003→g006**（`controller/evidence/gate-g003-to-g006.json`，PASS_MECHANISM_DIFF；两者仅时间索引机制不同）。原错误 gate-g005-to-g006.json 仅作启动记录，不用于因果结论。
- 启动/回收：`bounded_loop.py` 于 23:05:45 启动三卡 g006-3/4/5（种子 9653171/2/3，H3、冻结 G44 identity、同 prompt/时间锚点），23:10:27 由入口自动回收 + 探针，`obs-g006.json` 绑定下三片 sha 与 `reviews/agent-g006.json`，23:11:48 经 `loop.py record` 判 **REJECTED**。

## 实测（保留）
- 三片 sha256：`0a97156b1c5ea24f6f2fa9c318f8be004db3a260e1de0355fb488c575a03f30f` / `9d5f3f6f4d9596ac8ec3b37fdec3fb309dcf943f43b815c5dba5cccf2c915472` / `e6dbda4448dcb65c9f4d95a5a5cbabe569177a9f4bb8fb34266f50b6ab6c4d49`；96 帧 24 fps 1344×768，原片 4.458 s。
- 探针 `controller/evidence/probe-g006.json`：vs bare MAE 5.013/6.188/8.538 px；vs ref MAE 47.326/49.929/56.747；gain over bare **1.424/1.517/1.705 px**；晚段橙光 **16/350/189 px @71/85/77**（种子4/5 >120）。
- 代理目检（`controller/reviews/agent-g006.json`；全分辨证据 `outputs/g006-3-f56.jpg` 金库相邻两面各一手轮、`g006-4-f24.jpg` 双手轮+开门、`g006-5-f84.jpg` 倒扣底盘上方亮橙斑）：三粒单车单金库 `identity_unique_car_vault=true`；手轮唯一、翻滚方向/底盘可见性、时序三门全 false；画面与 g003/g001 族近乎相同。
- 控制器：失败键 `vault_handwheel_unique / flip_direction_and_roof_chassis_visibility_correct / timing_within_tolerance / no_unsourced_glow`；与 g003 失败键相同、逐粒增益差 ≤0.115 px → `_equivalent_mechanism_revision` 触发 `g006:equivalent_failure_vs_g003`，policy 升 **v7**（`research-strategy-v7`：停止潜空间参考距离锚点的续调）。

## 能得出与不能得出的结论
- **能**：在 H3 的 latent-time 网格上直接做 `+12` 平坦索引平移（尾部钳位）没有带来任何门的改善；它与 g003 的等价失败是真实的阴性实测。
- **不能**：不能据此声称“提前源帧 12 帧/0.5 秒失败”，也不能用 g006 vs g005 声称“加时间平移的净效应”；这次运行的时间语义与因果父代都不合格，只能作为诊断对照。
- **真实编码证据**（`reference_encoding.py`、`klvae.py`）：`clip_length=17` 源帧一组经 VAE（`vae_ratio_t=4`）产生 `ceil(17/4)=5` 个 latent tokens；107 源帧补 12 帧（复制末帧）→7 chunks×5=35 tokens，`token_drop=3` 去尾 →32 tokens。所以每格不是固定放映帧数，末 12 格钳位也非时间提前。下一轮 g007 据此改为**同 in-chunk token 位置、下一个 encoder chunk**（前进一个 17 源帧 clip）并在源码/日志中显式写清单位；不再宣称精确秒数。
- 下一步由 policy v7/g007 执行；若 g007 仍等价失败，则按事先停止条件结束这一族的时间/距离锚点路线。审片是代理目检，不是人工验收；无跨模板验证。
