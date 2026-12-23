# 2026-12-23-identity · G47 身份/结构引导

本轮唯一问题：给 H3 同一提示与时序参考时，逐种子加入身份/结构引导能否在**不制造双影、重复手轮、错翻**的前提下，让同一辆警车撞同一只钢制金库并完成倒扣滑行？结论：目前**没有一轮通过验收**；所有原片、参考片、探针、代码、审片与慢放均在仓库。

| 轮次 | 机制/角色 | 原片（Git LFS） | verdict | 关键数字 |
| --- | --- | --- | --- | --- |
| G44 参考 | 几何条件生成参考 `identity.mp4` | `.runtime/g47/stage/clips/identity.mp4`（仅运行目录不入库） | 参考，不是本族产物 | 24 fps，1344×768→裁 1344×624，96 帧 4 s |
| bare | 零更新 H3 对照 | [bare-3](bare/outputs/bare-3-96.mp4) / [4](bare/outputs/bare-4-96.mp4) / [5](bare/outputs/bare-5-96.mp4) | ABLATION_ONLY_NOT_FOR_PROMOTION | vs 参考 MAE 48.750/51.446/58.452；橙光峰值 23/470/183 px |
| g001 | IECG 原型对比身份引导 | [g001-3](g001/outputs/g001-3.mp4) / [4](g001/outputs/g001-4.mp4) / [5](g001/outputs/g001-5.mp4) | REJECTED（协调端复核+控制器） | gain over bare 0.033/0.038/0.150 px <1.0 → 无因果增量感；双手轮、翻滚时序/方向、亮斑 |
| g002 | g001 强度消融 | [g002-3](g002/outputs/g002-3.mp4) / [4](g002/outputs/g002-4.mp4) / [5](g002/outputs/g002-5.mp4) | ABLATION_ONLY_NOT_FOR_PROMOTION | gain 0.033/0.008/0.115 px；画面几乎与 g001 相同 |
| g003 | LRAG 逐格局部参考特征余弦锚定 | [g003-3](g003/outputs/g003-3.mp4) / [4](g003/outputs/g003-4.mp4) / [5](g003/outputs/g003-5.mp4) | REJECTED（协调端独立复核+控制器） | gain 1.539/1.554/1.708 px；橙光峰值 20/430/320 px；双手轮（F54）、开门+双手轮（F24）、上方亮斑（F81）、翻滚仍错 |
| g004 | LSRA 连续直接拉潜变量参考 | [g004-3](g004/outputs/g004-3.mp4) / [4](g004/outputs/g004-4.mp4) / [5](g004/outputs/g004-5.mp4) | REJECTED（重影/双车双金库） | gain 7.676/9.043/9.695 px 但双车+双金库（F48）、金库双面重影；橙光 14/45/39 px<120“低橙通过”不能救几何否决 |
| g005 | LSMA 潜变量 MSE 梯度锚定（不做速度替换） | 见 [g005/README.md](g005/README.md) | 待填 | 见下轮 |

- 控制器：`controller/loop.py record --obs controller/evidence/obs-<round>.json`；`controller/loop.py next` 按真实失败键给出下一假设；`controller/policy.json` v5、`controller/state.json`、`controller/README.md`。18 个反例测试 `python3 -m unittest discover -s controller/tests` 全过。
- 对比与慢放：[media/README.md](media/README.md)（含 `compare-bare-vs-g003-slow4x.mp4`、`compare-bare-vs-g003-seed5-frames.jpg` 及复现命令）。
- 关键证据：g003 [F54](g003/outputs/g003-3-f54.jpg)、[F24](g003/outputs/g003-4-f24.jpg)、[F81](g003/outputs/g003-5-f81.jpg)；g004 [F36](g004/evidence/g004-3-f36.jpg)、[双车 F48](g004/evidence/g004-5-f48.jpg)。
- 仍需代理/人工的部分：逐粒审片（实例唯一、手轮唯一、翻滚方向/底盘可见性、时序）和最终是否值得做产品级候选，不能由 MAE、橙光阈值或自动门替代；本族尚未做留出模板/跨模板验证。G44 参考的生成条件只用于研究题面，不是本族输出许可材料。
