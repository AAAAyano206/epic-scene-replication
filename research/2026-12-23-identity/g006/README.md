# g006 — TW-LRAG：只把局部几何锚点的时间提前 12 帧（有界循环入口首轮）

## 唯一问题
在上一代 g003 的局部参考锚点机制上，**只改变控制时刻表**：语义原型（车/金库的对比特征）仍读取同刻参考，仅供车/金库 owner 像素使用的局部几何锚点改为读取未来 12 帧（约 0.5 s）的参考。假设：g001–g005 一直晚于 G44 参考发生的碰撞/翻滚会提前；若时序无改善或 uniqueness 退化，则该假设失败、LRAG 家族结束。

## 证据驱动的由来（不是固定建议）
- g003（LRAG 梯度）与 g005（latent-MSE 损失）在完全相同的四个门失败：`vault_handwheel_unique`、`flip_direction_and_roof_chassis_visibility_correct`、`timing_within_tolerance`、`no_unsourced_glow`；相对 bare H3 的像素增益仅 1.54/1.55/1.71 与 1.50/1.64/1.68 px，逐粒差 ≤0.081 px → 控制器判定为**等价失败**（policy v6 research-strategy 规则），不再给潜空间参考距离项加权/微调，不再追加同义的发光规则。
- g004 的 LSRA（直接潜空间拉拽）虽有 7.7–9.7 px 增益但重影/双车双金库被否决 → 禁止直接拉拽潜空间。
- g001/g002（更强 IECG）与 bare 都更早出现双手轮且时序晚 → 参考几何锚点不足够，改控制时刻表而不是加重权重。

## 相对父代（g005）的单一主变量
- 基线：g003 的 LRAG 梯度锚点（同刻）。**g006 删除 g005 的 latent-MSE 损失**（已退役），只引入一个机制：`TEMPORAL_WARP_FRAMES = 12`，`ref_unit[t] := ref_unit[min(t+12, 95)]`。对比特征 `pc/pv` 仍为同刻、不加时间平移；LRAG 只作用于 owner cells。
- 代码门禁：`gate-g005-to-g006.json` → PASS_MECHANISM_DIFF；candidate sha256 `45da9b679b929ae83d42c6f003189dcae79140b5143e506918aa3f487e5f1d88`。
- 输入/配置：冻结 G44 identity（同 96 帧，24 fps，1344×624）、H3、三粒种子 9653171/2/3（输出后缀 3/4/5 对应）、统一 prompt/时间锚点；不更换任何验收门。

## 事先写明的预测与否决
- 预测：16 个 owner 引导步中局部几何先动 → 碰撞/侧挤/翻滚相对 g003、g005 提前（目标 `timing_within_tolerance` 由 false 变 true），同时 `identity_unique_car_vault` 与 `vault_handwheel_unique` 不退化；`beats_zero_update_ablation` 增益 ≥1 px。
- 停止/否决：任一粒仍出现双手轮/多面、翻错方向、不可溯源橙光、未见时序提前、或出现重影 → 本轮仍否决；若与 g003/g005 再次等价失败，停止全部参考潜空间距离锚点，转向别的条件轴（如解码帧/显式遮挡一致性），不空转。
- 局限：这是代理目检，不是人工验收；全程序自动只覆盖探针/校验/记录/门禁；候选编写与逐粒审片仍需代理，独立复核/人工验收不在循环内。

## 结果
（待入口回收后填写）
