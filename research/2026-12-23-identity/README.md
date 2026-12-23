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
| g005 | LSMA 潜变量 MSE 损失项（只进优化目标） | [g005-3](g005/outputs/g005-3.mp4) / [4](g005/outputs/g005-4.mp4) / [5](g005/outputs/g005-5.mp4) | REJECTED（等价失败） | gain 1.497/1.635/1.683 px；橙光 15/468/203 px；单手轮仍失、F24/F56 双手轮、F84 亮斑；与 g003 逐粒增益差 ≤0.081 px → policy v6 冻结潜空间参考距离锚点家族 |
| g006 | 诊断：LRAG 的参考行平坦索引 `t→min(t+12,31)`（**误称 12 帧/0.5 s，实为 32 个 latent 时间格**；保留原算法/sha） | [g006-3](g006/outputs/g006-3.mp4) / [4](g006/outputs/g006-4.mp4) / [5](g006/outputs/g006-5.mp4) | REJECTED（等价失败，policy v7） | gain 1.424/1.517/1.705 px；橙光 16/350/189 px；[F56 双手轮](g006/outputs/g006-3-f56.jpg)、[F24 双手轮](g006/outputs/g006-4-f24.jpg)、[F84 亮斑](g006/outputs/g006-5-f84.jpg)；因果父代为 g003（不含 g005 的 MSE），修正见 [g006/README.md](g006/README.md) |
| g007 | Chunk-17 LRAG 时间对齐对照：局部锚点取同 in-chunk 位置的下一个 encoder chunk（17 源帧→5 tokens，107→32 含补齐与 token_drop=3；末端 index[29]=31→index[30]=30 回退，影响未知） | [3](g007/outputs/g007-3.mp4) / [4](g007/outputs/g007-4.mp4) / [5](g007/outputs/g007-5.mp4) | REJECTED（等价失败，policy v8；预算耗尽） | gain 1.340/1.473/1.738 px；橙光 16/389/250 px；[F56 双手轮](g007/outputs/g007-3-f56.jpg)、[F24 双手轮](g007/outputs/g007-4-f24.jpg)、[F60 二手轮](g007/outputs/g007-5-f60.jpg)、[F84 亮斑](g007/outputs/g007-5-f84.jpg)；时间对齐对照非新算法；见 [g007/README.md](g007/README.md) |

- 控制器：`controller/loop.py record --obs controller/evidence/obs-<round>.json`；`controller/loop.py next` 按真实失败键给出下一假设；`controller/policy.json` v6（v5 退役 LSRA，v6 等价失败升级为 research-strategy 指令）、`controller/state.json`、`controller/README.md`。新增远端提交回执校验（SSH rc + LAUNCHED 标记 + receipt/sampled 才成功，未知存 `launch_unknown` 不重提）；`python3 -m unittest discover -s controller/tests` 含 7 项循环测试全部通过（详见 controller/README）。
- 对比与慢放：[media/README.md](media/README.md)（每轮三列原速/4× 同轨慢放 `media/rounds/`，全轮次同种子三列 `media/all-rounds-seed3cols-orig.mp4` 与 `-slow4x.mp4`）。
- 可重复执行：`controller/bounded_loop.py` 非驻留有界循环入口（状态 `controller/loop_state.json`；实际经此启动 g006；预算 2 轮/0.5 h；`NEEDS_AGENT` 明示候选编写、逐粒目检与独立人工复核不由入口完成）。
- 关键证据：g003 [F54](g003/outputs/g003-3-f54.jpg)、[F24](g003/outputs/g003-4-f24.jpg)、[F81](g003/outputs/g003-5-f81.jpg)；g004 [F36](g004/evidence/g004-3-f36.jpg)、[双车 F48](g004/evidence/g004-5-f48.jpg)。
- 仍需代理/人工的部分：逐粒审片（实例唯一、手轮唯一、翻滚方向/底盘可见性、时序）和最终是否值得做产品级候选，不能由 MAE、橙光阈值或自动门替代；本族尚未做留出模板/跨模板验证。G44 参考的生成条件只用于研究题面，不是本族输出许可材料。
