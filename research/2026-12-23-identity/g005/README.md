# g005 — LSMA：把参考 latent 作为可回退的 MSE 损失项（policy v5 后实测）

## 问题与假设
g004 的 LSRA 直接潜空间拉拽造成重影/双车；v5 退役它后，本轮改试更温和的可回退梯度损失项：在 g003 LRAG 基础上加 `LATENT_MSE_WEIGHT = 0.20` 的参考 latent MSE（仅 owner cells），看能否消除双手轮、修正翻滚方向与延迟。

## 相对 g003 的唯一主变量
- 新增 `latent_mse = (((zr - ref_raw)**2).mean(-1) * owner).sum()/owner.sum()`，`total += 0.20 * latent_mse`；只进优化目标，不直接改 velocity；原型/对比项/LRAG 全部保留。
- `ALGORITHM="lag-v4-lsma"`，constraint sha256 `73592c576c11e5a7a7ca6dbf52cc86440142ba13983b5f6c5ca971043f0a9807`；门禁 `gate-g003-to-g005.json` PASS_MECHANISM_DIFF。
- 同一冻结输入与三粒种子 9653171/2/3，H3；四秒 96 帧；验收门不变。

## 实测（探针 + 代理目检）
- 探针 `probe-g005.json`：vs bare MAE 5.389/6.851/6.830 px；vs ref MAE 47.253/49.811/56.769；gain_vs_bare **1.497/1.635/1.683 px**（>1 过控制门）；晚段橙光 15/468/203 px @71/85/74（粒 4/5 触发橙光门；粒 3 低橙不能掩盖其它门）。
- 目检（`reviews/agent-g005.json`；证据 `outputs/g005-3-f56.jpg` 金库相邻两面各一个手轮、`g005-4-f24.jpg` 双手轮且开门、`g005-5-f84.jpg` 倒扣底盘上方亮橙斑）：与 g003 定性相同——时序仍延迟、翻滚/底盘朝向不正确、双手轮仍在；三粒皆 `identity_unique_car_vault=true`（单车单金库），但手轮/翻滚/时序三门全 false。
- 控制器裁决：**REJECTED**（未因 3/5 普通门或低橙放宽任何门）。`policy v6` 原会因 `no_unsourced_glow` 追加 glow 规则，但重放后识别本轮的失败键集与增益与 g003 等价（max gain delta 0.081 px），改为发 **research-strategy-v6**：冻结参考潜空间距离锚点家族（LRAG 梯度、latent-MSE、LSRA 直接拉拽都不再调参），下一轮必须换控制时刻表。

## 结论
LSMA 是等价失败，不是更强机制：多了一个潜空间损失项没有换来任何一个门通过，且增益与 g003 几乎逐粒相同。保留为阴性证据；不再继续 latent-MSE 权重扫描。下一步由 g006 经有界循环入口自动生成任务书后实测。
