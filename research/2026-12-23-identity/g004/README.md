# g004 · 潜变量参考锚定（LSRA）——代理/几何被否决

- 问题：在 g003 LRAG 上把软特征余弦升级为**对主导格子的显式潜变量投影**（LSRA：每步把预测干净潜变量按 β=0.35 向同帧参考潜变量拉），能否修好重复手轮、翻滚方向/时序、并压掉倒扣亮斑？
- 代码实物：`constraint.py` sha256 `a6096cda15f32118a195333cbf1beb77d2cf0f2c89f0fc19cf16e63cd8d88309`；相对 g003 新增 `LATENT_ANCHOR_BETA=0.35`、缓存 `ref_rows`、在每步 LRAG 梯度后对 `velocity` 加 `β·owner·(ref−x̂₀)/σ` 并重算 `_loss_terms`。代码门禁 `../controller/evidence/gate-g003-to-g004.json` = `PASS_MECHANISM_DIFF`（新增控制点而非常量重命名）。
- 配置：H3 / MiniMax-H3，卡 0/1/2，种子 9653171/9653172/9653173，identity 任务 52290/52360/52430，同一 96 帧 1344×624 4 s 片型，参考 G44（`../g003/evidence` 对照）。三片原片 sha256 见 `../controller/evidence/probe-g004.json`。
- 结果（自动探针，真实解码 96 帧）：
  - vs bare H3 的 RGB MAE：**14.226 / 16.566 / 17.882 px**（g001 为 4.642/5.662/6.248，g003 为 5.133/5.656/8.397）——LSRA 确实大幅把像素拉近参考。
  - 参考改善 `gain_vs_bare_px`：**7.676 / 9.043 / 9.695 px**（门槛 1.0 全部通过）；vs 参考 MAE 41.074/42.403/48.757（bare 48.750/51.446/58.452）。
  - 橙色探针峰值像素 14/45/39（@F78/F70/F77，均 <120 因此自动 no_unsourced_glow=true；只是“未触发亮斑探针”，绝不是通过或画质好）。
- 验证画面（代理，非人工验收）：**严重重影/双重曝光，直接否决**。g004-3 F0 金库左缘已有双份边/重影；F24–F36 金库出现两三份相邻面板和多个手轮（`evidence/g004-3-f36.jpg`、`outputs/g004-3-first44.jpg`）；g004-4 F24–F36 车体/车门重影拖影；g004-5 F48 **同时出现两辆车（一辆竖直一辆横向）和两个金库**（`evidence/g004-5-f48.jpg`）；后段车身拖影、翻滚方向无法判定为正确。`outputs/g004-*-sheet.jpg` 为 0/12/24/36/48/60/72/84/95 九帧。
- 审片 `../controller/reviews/agent-g004.json`：三粒 `identity_unique_car_vault=false`、`vault_handwheel_unique=false`、`flip_direction_and_roof_chassis_visibility_correct=false`、`timing_within_tolerance=false`（重影使命中/方向难以成立，按未知不放行）；`no_unsourced_glow` 由探针 <120 自动置 true。`controller/loop.py record` → **REJECTED**，failed=`['identity_unique_car_vault','vault_handwheel_unique','flip_direction_and_roof_chassis_visibility_correct','timing_within_tolerance']`；`beats_zero_update_ablation` 与 `frames_96` 通过也不改变否决。
- 结论与方向：**高像素相似度不是画质达标**——LSRA 用连续直接拉潜变量买到 7.7–9.7 px 的 MAE 改善，却把单实例运动撕裂成双影，且亮斑探针还“低橙通过”。已按证据把该机制退役（policy v5，见 `../controller/README.md`），回到 g003 LRAG 做父本，改试“只在可回退损失里加参考潜变量 MSE 梯度、不做速度替换”的 g005（见 `../g005/`）。**翻滚方向/物理合理性、手轮单实例、时序容差仍全部由代理目检判定，自动化只覆盖帧数/像素距离/橙光候选。** 未做留出模板。
