# 《双索》 · 四秒碰撞递归改进试验

[预登记](plan.md) · [完整方案](../../docs/production-plan/rsi.md) · [基线](../2026-12-22-keelson/README.md)

| 轮次 | 实际工作 | 判定 |
| --- | --- | --- |
| [G0](g0/README.md) | [旧片复查](g0/outputs/semantic-calibration.mp4)、[故障注入](g0/outputs/detector-calibration.mp4)、[碰撞慢放](g0/outputs/collision-slow.mp4)、[匿名抽帧复核](g0/blind.md) | 脚本与视觉复核分工。六条旧片均未通过。 |
| [G1](g1/README.md) | [后围、载荷、旧伤原速](g1/outputs/screen.mp4) · [四倍慢放](g1/outputs/screen-slow.mp4) | 系统选择载荷分支做配对复验，落顶未通过。 |
| [G1 复验](g1/README.md#复验结果) | [第一对](g1/outputs/pair-0.mp4) · [第二对](g1/outputs/pair-1.mp4) · [第三对](g1/outputs/pair-2.mp4) | 三对均未通过。两对落顶残差改善，侧门误差也增加。 |
| [G2](g2/README.md) | [两个亮度条件与两种策略](g2/outputs/comparison.mp4) · [慢放](g2/outputs/comparison-slow.mp4) | 程序变了，首选没变。两组逐字节相同，均未通过。 |
| [G2 补测](g2x/README.md) | [移除共同首选](g2x/outputs/comparison.mp4) · [慢放](g2x/outputs/comparison-slow.mp4) | 两个后备选择确实不同。落顶残差一升一降，均未通过。仅作诊断。 |
