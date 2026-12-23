# g004 · 潜变量参考锚定（LSRA）

- 问题：在 g003 已有局部特征余弦锚定（LRAG）上，把“软身份损失”升级为**对主导格子的显式潜变量投影**（Latent-Space Reference Anchoring，LSRA：预测干净潜变量按 0.35 权重向同帧参考潜变量拉），能否消除金库两面重复手轮、校正翻滚方向与时序、并抑制倒扣后的无源橙白亮斑？
- 机制与代码：`constraint.py` 相对 `g003/constraint.py` 新增 `LATENT_ANCHOR_BETA=0.35`、缓存原始参考潜变量 `ref_rows`（`[t,h,w,96]`，仅前景 owner 格 `clamp(car_dom+vault_dom,0,1)`）、在每步 LRAG 梯度更新后对 `velocity` 加 `β·owner·(ref−x̂₀)/σ`，随后重新评估 `_loss_terms` 诊断。不是常量/标识符重命名：`controller/gate.py` → `PASS_MECHANISM_DIFF`，证据 `../controller/evidence/gate-g003-to-g004.json`；`sha256sum constraint.py = a6096cda15f32118a195333cbf1beb77d2cf0f2c89f0fc19cf16e63cd8d88309`。
- 配置：H3 / MiniMax-H3，`GUIDE_DEVICE` 0/1/2，种子 9653171/9653172/9653173（与 g001/g002/g003/bare 相同），identity 任务 id 52290/52360/52430 同一 clip `prompts/timing.txt`、`identity.mp4`（G44 参考生成，1344×768 裁切 1344×624，96 帧 4 s）；约束与探针不读取参考像素进输出，只读其引导时编码。
- 结果：**待本文件后续更新**（g004 于 22:53:23 启动，预计 ~4.5 min；完成后写 verdict、探针 JSON 与协调端复核引用）。
