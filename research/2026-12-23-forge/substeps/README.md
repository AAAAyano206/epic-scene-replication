# Forge Substeps · 修正车顶可微物理的驱动力与时间积分

[四秒完整正向复算对照](outputs/substep-sync.mp4) · [四倍慢放](outputs/substep-sync-slow.mp4) · [5,760 子步记录](evidence/substeps.csv) · [返回映射对照](evidence/integration.json) · [双向反馈复算](evidence/feedback.json)

## 这一轮改了什么

上一轮 [physics](../physics/README.md) 把路面对顶柱的接触法向力直接当成塑性驱动力。原始 Sheave 求解器的实际做法不同。它在每个 1/1,440 秒子步先计算顶柱位移和弹簧内力，再用路面接触作为是否允许产生永久形变的门控。上一轮还把一个 120 Hz 窗口的子步压成统计量，不能还原子步顺序。

本轮从相同四秒父版重新记录 5,760 个子步的四根顶柱位移、弹簧内力、接触门控、塑性增量和永久状态。修正后的算法保持完整时间顺序，并用原求解器的返回映射作单元对照。

```text
spring = stiffness × (post_position - previous_plastic_state)
delta_plastic = clip(
    (spring - yield_force - hardening × previous_plastic_state)
    / (stiffness + hardening),
    0,
    0.24 - previous_plastic_state
) × contemporary_contact_gate
```

## 结果

| 方法 | 留出塑性增量 RMSE | 累积状态 RMSE | 最大累积误差 | 结论 |
|---|---:|---:|---:|---|
| 上一轮接触力代理，1,440 Hz 输入 | 不同指标 | 约 48.16 mm 塑性状态误差 | 约 80.94 mm 总行程误差 | 驱动力错误，否决 |
| 修正驱动力，平滑 Softplus 返回映射 | 7.59 μm | 0.0935 mm | 0.2855 mm | 适合连续优化，但保留小偏差 |
| 修正驱动力，分段可微原生返回映射 | **0 μm** | **0 mm** | **0 mm** | 与原求解器的 5,760 子步逐值一致 |

训练和留出按活动 tick 的奇偶拆分，分别包含两次落顶。分段可微版本恢复了父版的四根顶柱塑性状态和总位移，最大绝对差均为零。它证明新的可微实现忠实于原计算，仍未证明父版材料参数等同于真实车辆。

`evidence/roof-state-480.csv` 是新的下游接口。它固定为 480 行，包含 `tick`、父版 `door_m`、四根顶柱总行程和四个永久塑性状态。左门 tick 120 之后峰峰值为零。

## 双向反馈验证

只重建状态仍然是单向流程。为验证车顶状态能否改变整车运动，本轮在完整 Sheave 场景中做了三次真实正向复算。父版第一次车顶接触之后的下一个子步开始，将四根顶柱的恢复力分别设为父版的 90%、100% 和 110%。接触前所有输入和积分完全相同，门板弹簧与塑性规则不变。

| 组别 | 接触前最大位置差 | 接触后最大位置差 | 接触后最大横滚差 | 最大永久车顶差 | 左门冻结 |
|---|---:|---:|---:|---:|---:|
| 90% 对 100% | **0 mm** | 22.04 mm | 1.02° | 23.44 mm | 通过 |
| 110% 对 100% | **0 mm** | 32.82 mm | 1.32° | 18.79 mm | 通过 |

这证明车顶恢复力已经能通过同一个求解器反向影响车辆姿态和滑行。它没有证明 90% 或 110% 更真实。两组扰动都没有实车顶压曲线作为标定依据，所以不晋级为主镜。同步视频下半部仍是未改写的 Rebar F，只用来提供同一时刻的画面，避免把曲线候选误写成已经重渲染的视觉结果。

## 明确结论

- **算法问题已修正。** 塑性驱动力改回顶柱内部弹簧状态，完整保留 1,440 Hz 时间顺序。分段可微版本逐值复现原生返回映射。
- **双向反馈已验证。** 接触前轨迹逐值相同，接触后结构恢复力改变了整车位置、横滚和永久压溃，左门旧伤继续冻结。
- **物理真实性仍未通过。** 当前参数来自代理模型。没有同车型顶压、材料和连接失效数据，无法判断哪个恢复力更接近真实车辆，也没有新的视觉重渲染通过审片。
- **下一步接口已明确。** RSI 可以把实测顶压曲线或有许可的碰撞数据加入损失，优化刚度、屈服和硬化，再把候选参数送回完整求解器做相同的三组正向复算。验收继续看接触前零差、接触后能量、第二次落顶、滑行和主镜观感。

## 复跑

```bash
PYTHONPATH="$PWD/.runtime/keel15/rigid/lib/python3.11/site-packages" \
  .runtime/splats/env/bin/python \
  research/2026-12-23-forge/substeps/programs/integrate.py
.runtime/keel15/rigid/bin/python \
  research/2026-12-23-forge/substeps/programs/feedback.py
python3 research/2026-12-23-forge/substeps/programs/make-video.py
python3 research/2026-12-23-forge/substeps/programs/check.py
```

### 复算接触表

[恢复力 90%](evidence/contacts-roof-090.csv)、[100%](evidence/contacts-roof-100.csv)、[110%](evidence/contacts-roof-110.csv) 各有 480 × 4 行顶柱接触记录，与对应的 forward-roof 状态表配合。运行 [feedback.py](programs/feedback.py) 时同时导出两张表。G20 和 G24 重渲染读取的就是这些文件。请用各次渲染凭据中的 contacts_sha256 检查是否取到了相同版本。
