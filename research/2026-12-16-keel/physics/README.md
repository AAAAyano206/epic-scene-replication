# 十五版白车身压溃与翻滚求解

本目录回答一件事：保持 V14 从侧挤、分流、爬墩到翻滚滑停的连续运动时，车顶、门框和显式承载路径能否在接触反力中发生肉眼可见且不可逆的局部压溃，并反过来改变车身运动。

## 方法

[solve.py](solve.py) 以 V13/V14 的 225 节点形变笼和六自由度刚体为兼容接口，新增 **94 条显式白车身承载构件**：左右顶边梁、门槛梁，A/B/C 柱，三道顶横梁和地板横梁，中央通道及顶棚对角支撑。构件应变持续累积到 `frame_member_yield`；本轮显式构件屈服但未达到断裂门槛。原有 560 条格构边仍保存断裂状态，并通过节点柔度反馈接触求解。

屋顶撞地后，冲击点附近的上部节点按纵向、横向距离分配塑性位移：撞击侧下陷更大，对侧由顶横梁保留部分高度，门框同时向内收窄。压溃后的顶边梁和横梁作为接触面继续参与法向力、摩擦力和力矩；没有在碰撞前后切换到另一条手工轨迹。倒扣后采用分布式库仑滑移合力，补偿稀疏点接触低估整片车顶摩擦的问题。

这仍是影片用降阶结构动力学，不是实车有限元分析。公开的 [IIHS 车顶强度程序](https://www.iihs.org/media/46940e89-46cb-4e6e-81ee-8230bb3b5dd9/Qk3tzg/Ratings/Protocols/current/test_protocol_roof.pdf) 与 [NHTSA FMVSS 216a 程序](https://www.nhtsa.gov/sites/nhtsa.gov/files/2023-06/TP-216a-01.pdf)只用于确认 127 毫米是公开试验里可观察的压板行程尺度；本轮 224 毫米动态局部位移不能解释成合规成绩、实车强度或乘员伤害结论。

## 定稿结果

- `motion.npz`：2,150 帧，120 fps；SHA-256 `c59fd27a1c58724b938116027f0be6cbe1088d605b31db96d9cc67e2473b4ae8`。
- 事件顺序：侧挤、分流、护墩左前接触、底边接触、侧面落地、车顶落地、倒扣滑停；`rest` 为第 1,775 帧。
- 最大滚转 196.953 度；末速 0.00278 米/秒；最终上向量 z 为 -0.999993，稳定倒扣。
- 上部最大竖向永久压溃 0.22448 米，门框最大向内压溃 0.08392 米。
- 560 条格构边中 27 条断裂；94 条显式白车身构件中 10 条屈服、0 条断裂。
- 冻结形变反事实与耦合结果最大位置差 1.166 米、最大姿态差 19.30 度，证明形变状态参与了运动求解；关闭断裂柔度反馈的最大位置差为 0.00866 米。
- 可见车顶最低接地残差 -0.0180002 米，等于求解器允许的 18 毫米接触容差，没有额外沉入地面。

`motion.npz` 兼容 V14 的全部字段，并增加 `frame_member_names`、`frame_member_edges`、`frame_member_yield`、`frame_member_broken`。`ablation.npz` 保存冻结形变和关闭断裂反馈两个反事实；`events.json`、`road.json`、`contact.csv`、`summary.json` 和 `validation.json` 是同一次定稿求解的证据。

## 复跑与验证

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
BREAKWATER_PHYSICS_OUTPUT_DIR=.runtime/keel15/replay \
  .runtime/splats/env/bin/python research/2026-12-16-keel/physics/solve.py
BREAKWATER_PHYSICS_OUTPUT_DIR=.runtime/keel15/replay \
  .runtime/splats/env/bin/python research/2026-12-16-keel/physics/validate.py
```

验证覆盖字段尺寸和有限值、姿态矩阵正交性、车轮相位连续性、损伤/断裂单调性、事件顺序、倒扣末态、停车速度、车顶接地、显式构件屈服、压溃量和两组反事实。它验证数据和求解一致性，不代替最终合成画面的人工审片。
