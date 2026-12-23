# 原始文献来源与本研究假设的关系（2026-12-24）

本文件只记录公开原始来源、可核对链接，以及它们如何约束/修正 G48 的假设；不把论文结论当成本项目实测结论。

## 1. Flow Matching / Rectified Flow（流匹配 / 整流流）
- Lipman et al., **Flow Matching for Generative Modeling**, ICLR 2023. arXiv:2210.02747. https://arxiv.org/abs/2210.02747 （检索到公开摘要页/学术索引，原始 PDF/abs 以 arXiv 为准）
- Liu, Gong, Liu, **Flow Straight and Fast: Learning to Generate and Transfer Data with Rectified Flow**, arXiv:2209.03003. https://arxiv.org/abs/2209.03003
- 与 G48 的关系：本地 H3 源码 `denoise_loop.py`（项目 `.runtime/...` 只读引用，不入库）采用 `x_t=(1-σ)x0+σeps`、`v=(x0-xt)/σ=x0-eps` 的直线流参数化；CPFA 训练目标据此为速度残差 `v`。这一参数化本身并不意味着“训练一个小网络做一步前向替换”就可靠——CPFA 的失败是我们的训练/注入问题，不是上述论文结论的反例。

## 2. 分类器梯度引导（gradient guidance）
- Dhariwal & Nichol, **Diffusion Models Beat GANs on Image Synthesis**, NeurIPS 2021. arXiv:2105.05233. https://arxiv.org/abs/2105.05233
- 与本项目关系：PRS（Physics Readout Supervision，物理读出监督）在预测的干净样本 `x0_hat = x_t + σ·v` 上对外部可微能量 `E_θ(x0_hat)` 做梯度下降；这是把“外部条件/分类器梯度引导”的思想用于显式物理读出器，而不是从参考视频 latent 拉近。论文只支撑‘梯度引导可影响生成’这一思路，不保证本任务物理场准确或改善视觉。

## 3. 从实测反推的假设修订（非文献结论）
- CPFA（前向残差融合）的验证：留出时间块上 `v_cos` 0.43–0.58、`pred_rms` 0.60–0.77（见 `h3/adapter.json`），远不足以做开环一步替换；`c1` 三片四结构项全失败、蓝白噪点/重影。结论：**先验假设“学到正向残差即可替代/引导模型”在本数据规模下不成立**，我们不再用更强 β 或同线微调续命。
- 脉冲实测（cap2b `pulse-7.npz`, 8 个源帧单帧脉冲，见 `evidence/pulse-mapping.json`）：源帧→latent 不是均匀 1 格=N 帧，而是约每 17 源帧一块、每块 5 个 latent 格（尾块被 token_drop=3 截成 2 格），块内偏置非均匀，尾部 F103/F106 都只影响 cell 31。默认 `t_map=[min(106,17*(i//5)+4*(i%5))]` 是块对齐的粗近似（cell14→50 vs 实测 F49 影响 cell14），因此 **不能把 CPFA 失败简单归罪为 t_map 完全错了**；真正需要修正的是前向弱监督假设与注入方式。
- 据此改写机制：**CPFA（前向残差）→ PRS（冻结显式物理读出器的反向能量监督，梯度只改速度，不读参考 latent/RGB）**；必须做同种子 zero/shuffle 消融与独立评价，判断条件是否真的有非零且方向正确的影响（见 controller/policy 历史与实测报告）。
