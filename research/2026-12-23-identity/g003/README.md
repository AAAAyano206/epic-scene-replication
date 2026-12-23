# G47 / g003 · LRAG 局部参考锚点引导（新计算机制）

日期：2026-12-23　状态：三卡完成、96/96 帧可解码；**控制器裁决 REJECTED（不晋级）**；人工验收未做。

## 问题与假设

- 问题：把 g002 的全局类原型匹配换成**逐空间格、逐参考帧的局部参考锚点**（LRAG, Local Reference-Anchor Guidance）后，能否消除协调端否决的重复手轮（金库相邻两面各一个轮盘）、翻转方向/时点错（参考 F31–38 已见底盘，生成 F36 还直立）、以及倒扣后段的无源橙色亮斑？
- 停止条件：三粒种子任一失败即整轮失败；只有全部七项门禁（见 `../controller/loop.py`）都过且相对零更新 bare 有可测增益才可晋级；本实验不无条件调参，也不拿 latent loss 或总分代替画面门禁。

## 唯一改动（对 g001 的有效机制；g002 仅强度消融）

在 `_build_cache` 保存每步、每格、每通道的单位参考特征 `ref_unit = f_ref.detach()`；`_loss_terms` 对车/金库 owner-mask 格计算 `sim_ref = <fz, ref_unit>`，`anc_car = ((1 − sim_ref)·cm).sum()/cm.sum()`，`anc_vault` 同理，`anchor_loss = 0.5·(anc_car + anc_vault)`，`total += ANCHOR_WEIGHT · anchor_loss`（`ANCHOR_WEIGHT=5.00`，`ALGORITHM="lag-v4"`，ETA 恢复 g001 的 `0.06` 与锯齿 14 步调度）。这不是调 η/名称：归一化 AST 真实变化，`gate.py` 返回 `PASS_MECHANISM_DIFF`（`controller/evidence/gate-g002-to-g003.json`）；diff `evidence/constraint-v3-to-v4.diff`。`constraint.py` sha256=`93ddfcd56a6c361a8b501081b2560fefa48a4c1858631de899eca7815b3dfb57`。测试改为固定点反例 `test_anchor_term_is_fixed_point_on_reference_layout`，8/8 通过。

## 配置与执行

- 远端：`worker/constraint.py` 校验同 sha；提示 `timing.txt`、anchor=0.62、steps=14、首帧/末帧摄影、三卡 GPU0/1/2 种子 9653171/72/73 → g003-3/4/5。22:46:03 提交，22:50:17 三片全部 `sampled`；耗时约 4–4.5 min/卡；三片 107 帧可解码，裁切 96 帧×4.000 s，1344×624/24 fps。服务技术失败 0；封装客户端非零退出但回传完整，不重提。
- 本地成片：`outputs/g003-{3,4,5}.mp4`（哈希写入 `controller/evidence/probe-g003.json` 与 `controller/state.json`），`*-96.mp4`、`*-first44.jpg`、`*-sheet.jpg`、`*-f56.jpg`、`*-f24.jpg`、`*-f84.jpg`、`*.jsonl`。
- 逐帧日志（14 步）含 `anchor_loss / anchor_car / anchor_vault`；latent `clean_loss` 与逐种子数值见 `outputs/g003-*.jsonl`。

## 实测结果（自动探针 + 代理目检，非人类验收）

| 种子 | 解码帧 | 与 bare 同种子 MAE | 到 G44 参考 MAE | bare 到参考 MAE | 参考改善 px（门禁≥1.0） | 晚段橙色最大像素@帧（阈值120） |
|---|---:|---:|---:|---:|---:|---:|
| 3 | 96 | 5.133 | 47.211 | 48.750 | **+1.539** | 20 @71 |
| 4 | 96 | 5.656 | 49.892 | 51.446 | **+1.554** | 430 @85（触发评审） |
| 5 | 96 | 8.397 | 56.744 | 58.452 | **+1.708** | 320 @75（触发评审） |

- **相对 bare 的因果变化第一次达到门槛**：三粒参考改善 +1.54/+1.55/+1.71 px，均 ≥1.0；`beats_zero_update_ablation=true`。较 g002（0.008–0.115 px）有真实增量，说明 LRAG 把生成往 G44 拉近了一点；但幅度仍小（MAE 仅降约 1.5–1.7/255），**不等于成功**。
- **重复手轮仍在**：g003-3 F56 金库正面与右侧相邻面各有一个手轮；g003-4 F24 左侧面与正面各有一个；`vault_handwheel_unique=false`（全分辨率 `outputs/g003-3-f56.jpg`、`g003-4-f24.jpg`）。
- **翻转方向/时点仍错**：三片仍约 F24–32 才接触抬起、F48 左右侧立、F52–64 倒扣；G44 参考 F31–38 已见底盘/翻转，g003-3 在对应时点仍直立，-4/-5 只看到车顶侧立；`flip_direction_and_roof_chassis_visibility_correct=false`、`timing_within_tolerance=false`。
- **倒扣无源亮斑仍在**：g003-5 F84 倒置底盘中央有明亮橙白光团，无可跟随摩擦源（`outputs/g003-5-f84.jpg`，自动探测 320 px@75 且 F84 仍高）；g003-4 F85 橙色簇 430 px 也触发评审，人工判断为侧滑火花/亮斑但不能作为过闸依据；`no_unsourced_glow=false`（种子4/5 自动+评审否决，种子3 通过）。
- 方体/主车数量在抽帧中仍各一个（`identity_unique_car_vault=true` 仅为代理目检子项，**不足以晋级**）。

## 控制器裁决（`controller/state.json` 的 `g003`）

- verdict：**REJECTED**；`failed_gates=["vault_handwheel_unique","flip_direction_and_roof_chassis_visibility_correct","timing_within_tolerance","no_unsourced_glow"]`；自动门禁 `frames_96=true`、`beats_zero_update_ablation=true`，其余身份子项 true 但被上述四项单粒否决（全种子 AND）。
- 代码门禁 `PASS_MECHANISM_DIFF`；评审文件 `controller/reviews/agent-g003.json` 与三片 sha256 绑定；探针 `controller/evidence/probe-g003.json`；observation `controller/evidence/obs-g003.json`。
- 记录触发策略修订 **v4**：因 `no_unsourced_glow` 失败，新增 `late-glow-v4` 规则（priority 15）；`loop.py next` 现在从实际失败键给出：`late-glow-v4 / vault_handwheel_unique / flip_direction_and_roof_chassis_visibility_correct / timing_within_tolerance`，不再继续沿用 g001/g002 的“增益不足”主因。未把 LRAG 的最大失败（手轮/方向/时点）淡化，也没有用 +1.5 px 的分数掩盖单项退步。

## 结论

- LRAG 是**首个相对零更新 H3 有可测因果增量的机制**（+1.5–1.7 px，三粒同号），但仍是**失败候选**：空间锚点权重不足以压住手轮复制、方向/时点错和倒扣亮斑；视觉上仍与 bare 很接近（同种子 MAE 5–8/255）。
- 直接原因：5.0 的余弦锚点 loss 只轻微拉动去噪轨迹，不足以改变离散的“金库面数/哪面朝镜头”与“何时翻到车顶/底盘”；需要更结构化的控制（逐帧可见性/朝向/暗区约束，或更强/显式的局部特征投影）而非继续加 η。
- 下次重开：由 `controller/loop.py next` 给出下一机制；先聚焦 `late-glow-v4`（倒扣后段暗区/亮斑）与手轮唯一性；不得把本轮的 +1.5 px 宣称为成片提升；人工验收仍未做。

## 协调端独立复核（2026-12-23 22:51:32，否决，已复核对应帧）

- g003-3 **F54** 金库相邻两面各一个手轮（`outputs/g003-3-f54.jpg`，较 F56 更早）；g003-4 **F24** 双手轮且左前门打开（`outputs/g003-4-f24.jpg`）；g003-5 **F81** 倒置底盘上方出现橙白亮团（`outputs/g003-5-f81.jpg`，早于 F84 的亮斑）；翻滚方向/过程仍不对。代理此前引用的 F56/F84 不是最早或唯一证据，以协调端 F54/F81 复核为准。
- 协调端同时要求：探针统一相对路径并重算依赖哈希；回执删除内部绝对路径；loop 不能用第一粒帧数代其它种子、不能以低橙色阈值覆盖审片否决、无完整探针列表/代码实物/探针种子不匹配须拒绝（已在本轮修复并加反例测试，见 `../controller/README.md`）。
