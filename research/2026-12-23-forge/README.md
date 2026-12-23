# Forge · 同一四秒碰撞镜头的六项实验

**四秒联合验收未通过，不扩片。** [父版原速](../2026-12-23-rebar/outputs/support.mp4) · [父版受力慢放](../2026-12-23-rebar/outputs/loads-slow.mp4) · [验证方案](../../docs/08-后续研究方向.md)

## G16　车门冻结时，车顶能否独立运动

[部件高斯与刚体对照](splats/outputs/comparison.mp4) · [四倍慢放](splats/outputs/comparison-slow.mp4) · [原生 120 帧诊断](splats/outputs/bound-surface-120.mp4) · [手绘规则和学习权重对照](outputs/condition.mp4) · [权重慢放](outputs/condition-slow.mp4)

以 Rebar F 的 4 秒、480 个状态和同一台主机为输入。以下两组是诊断片，不能作为新拍的实景镜头。没有新增用户操作。脚本计算，代理核对图像与方向，未做真人盲评。合格时长 0 秒，实付未知，跨模板待验证。

| 对照 | 固定项与唯一变量 | 结果与否决 |
|---|---|---|
| [表面绑定](splats/README.md) | 840 个高斯中心、相机和遮挡相同。将刚体跟随切换为门板和顶框的局部绑定 | 第 84 个记录时刻后门板局部位置漂移为零，两组最大投影差 27.29 像素。F39 时两个局部在检查画面都不可见，无法以此证明落顶时的车损外观 |
| [物理条件编码](encoder/learn.py) | 基准保留原身份、接触与结构图。候选只增强结构保护通道。两组的 24 帧每秒权重示意使用相同底片 | 学习的模型覆盖更多车身区域。它能预测历史重绘误差，是否会把渲染感一并锁死要用新生成片检查 |

### 学习实验如何复核

监督来自上一轮的 [Nested](../2026-12-23-rebar/outputs/nested.mp4)、[弱约束](../2026-12-23-rebar/outputs/loose.mp4)和[强约束](../2026-12-23-rebar/outputs/locked.mp4)。目标取三者两两亮度差的均值除以 36 后截断至 0–1。训练使用第 0–25 和 57–95 帧，留出 31–51 帧，两边留缓冲。它们属于同一镜头，不具有跨场景泛化证据。输入包括可见区域、接触、深度、部件、门板凹陷、顶柱永久压缩、窗口峰值载荷、横滚和前后帧变化。

固定种子 20261223，PyTorch 小卷积网络 3,057 个参数，AdamW 学习率 0.008，180 次更新，每次 8 帧。留出前景平均绝对误差为 0.13462，常数基线 0.14936。推理时移除损伤记忆为 0.14272，移除事件为 0.13490，后者变化极小。**这只衡量误差预测。不能推断 H3 已学会碰撞力学。** 小网络提供空间控制权重，H3 主模型没有经过微调。

[训练与消融](evidence/fit.json) · [权重](evidence/weights.npz) · [基准条件](evidence/base.npz) · [候选条件](evidence/learned.npz) · [诊断片制作](encoder/view.py)

复跑使用 [Rebar 复现手册](../2026-12-23-rebar/reproduce.md)导出的 nested 和 support 两组逐帧编号、可见性与深度图。用 Rebar 的 controls.generate 以 support 为名重投影生成基准，或直接使用这里的 base.npz。在本目录执行 `python encoder/learn.py <两组缓存的父目录>` 和 `python encoder/view.py`。依赖 NumPy、OpenCV、PyTorch、FFmpeg。首尾图由相同的 support.mp4 解码后上下各延展 72 像素，物理条件尾部重复 11 帧只用于适配 H3 编码窗口。权重图慢放仅放慢 96 帧，不插帧。
