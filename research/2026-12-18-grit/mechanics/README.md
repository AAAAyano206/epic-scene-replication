# Slipway 多步接触与结构屈服实验

## 本轮问题

在不写死刚体位姿、不追加碰撞脉冲的前提下，能否把 Slipway 的两次单步
“弹射”改成由 MuJoCo 原生接触反馈驱动的多步碰撞，同时保留双车翻滚滑停、
双索牵引、侧街边界、街亭事故和后援警车停点？

否决项：任一碰撞仍只占一个 240 Hz 子步；峰值子步等于总冲量；车辆未翻过
90 度或 64 秒仍未停；渲染态有可见穿模；事故车再次穿过双车、金库或其他
警车；街亭未由第一辆事故车触发；双索卸载；派生缓存与源状态不一致。

停止条件：同一候选从零时刻重算并重新生成 remapped、结构、玻璃、压溃、
街亭碎片和 mechanics 缓存，全部自动门禁通过。

## 输入与根因

- MuJoCo 原模型：`.runtime/slipway/mechanics/weak03/src/world-pickup.cpp`
  （SHA-256 `a4efa9de2b2c3f100731479b24e8bc98dde5d4e6fa0868a96739027ff8e081d8`）。
- 接触配置：`research/2026-12-18-harbor/contact/config.json`
  （SHA-256 `92a48da25c1a4fe82e6bab77d4086c7de0219e9977faa8250ea9b6bc3f8271fe`）。
- 运行环境：`.runtime/twindynamics/venv311`，本机 CPU，MuJoCo 240 Hz，
  输出 120 Hz，0–64 秒从初态完整求解。
- 未调用远端、付费模型或常驻进程。

带 `COUPLED_TRACE_CONTACTS` 的旧模型实测表明，两次直接碰撞都只打到事故车的
可压溃轮：

| 时刻 | 接触几何体 | 旧单步冲量 |
| --- | --- | ---: |
| 56.53333 s | `police8_crush_wheel_0` / `skid3` | 10,681.676 N·s |
| 58.90417 s | `police9_crush_wheel_2` / `skid0` | 34,756.804 N·s |

旧 `local_panel_crush` 在命中当个子步直接把撞轮中心抬高 180 mm；它立刻结束
接触并把压溃行程表现成弹射。单独放软 `solref/solimp` 不能解决这个时序错误：
第一撞仍为 4.167 ms，并且部分候选无法翻滚或在片尾仍未停。

## 改动

`build_progressive_crush.py` 从 weak03 派生候选库：

1. 结构屈服量由原生接触冲量累计计算，不再按单步冲量一次完成。
2. 压溃前沿按给定物理速度封顶；每步最多移动 `speed / 240` 米。
3. 撞轮的垂向形变只增加当步真实压溃增量，不再瞬移 180 mm。
4. 事故后只增加有上限且不能反向推车的滚阻；线动量、角动量仍由原生接触
   决定。
5. 没有 reset 后位姿覆盖，没有额外碰撞力，没有为了落点写死坐标。

`solve_candidate.py` 从零时刻求解，并用 240 Hz 实际冲量重建逐步变化的撞轮局部
中心。这样 120 Hz 穿模检查不会把真实压溃行程误报成轮胎穿入金库。该检查仍
只是渲染时钟取样，不能替代子步接触力审计。

`build_pipeline.py` 从接受的源状态依次重建：

```text
source solve
  -> full-remapped / 51–64 s segment
  -> structure + glass cache
  -> street-furniture debris/events
  -> 13 s mechanics cache
  -> consistency/contact validation
```

## 候选对比

所有候选保持原始拦截车初态与派遣参数。接触柔度时间常数均为 0.048 s，滚阻
系数均为 0.008。

| 压溃速度 | 两撞接触时长 | 第二车最高点 | 第二车末态 XY | 结论 |
| ---: | --- | ---: | --- | --- |
| 8 m/s | 8.367 / 16.667 ms | 2.736 m | (321.982, 657.348) | 接触最缓，但第二车向东多走 13.2 m，不采用 |
| 12 m/s | 8.367 / 12.567 ms | 2.401 m | (317.859, 654.399) | 中间候选，第二车只翻到 176.87°，不采用 |
| **20 m/s** | **8.367 / 8.367 ms** | **2.912 m** | **(308.799, 651.562)** | 双车完整 180° 翻滚，街区后续构图可移动机位，采用 |

20 m/s 不是车身节点速度，而是降阶轮区压溃几何的最大传播速度。它的峰值子步
只占总冲量的 64.96% / 59.11%，已经不是旧模型 100% 冲量集中在单步的状态。

## 接受候选与证据

最终缓存目录：`.runtime/grit/mechanics/final-v3/`。

- 源求解：`.runtime/grit/mechanics/final-v3-source/`
- 完整重映射状态：`.runtime/grit/mechanics/final-v3/pack/full-remapped/`
- 51–64 秒渲染段：`.runtime/grit/mechanics/final-v3/pack/segment/`
- 结构和玻璃：`.runtime/grit/mechanics/final-v3/structure/structure-cache.npz`
- 街亭与街具破坏：`.runtime/grit/mechanics/final-v3/impact/`
- mechanics：`.runtime/grit/mechanics/final-v3/mechanics-cache.npz`
- 求解摘要：`.runtime/grit/mechanics/final-v3/solver.json`
- 验证报告：`.runtime/grit/mechanics/final-v3/validation.json`

实测结果：

| 指标 | police8 | police9 |
| --- | ---: | ---: |
| 命中时刻 | 56.5333 s | 58.8708 s |
| 接触时长 | 8.3667 ms | 8.3667 ms |
| 总冲量 | 4,944.96 N·s | 14,449.03 N·s |
| 峰值子步冲量占比 | 0.6496 | 0.5911 |
| 最大翻滚角 | 180° | 180° |
| 最高点 | 2.0984 m | 2.9119 m |
| 末态 XYZ | (310.4753, 635.4584, 1.4860) | (308.7991, 651.5615, 1.4860) |
| 末态速度 | 0.0000004 m/s | 0.0000002 m/s |
| 120 Hz 可见轮/金库穿入 | 0 | 0 |

两辆事故车在其直接接触窗结束后，对 gold、blue、vault、另一事故车和其余
police0–7 的 240 Hz 累计冲量全部为 0。此项只统计求解器接触，不能排除表面网格穿插。第一辆车在 57.06667 s 触发 `sweep_kiosk`，街具物理岛
记录的直接成因为全局刚体 11（`police8`）；当时街亭事件点最近主体也为
`police8`，中心距离 1.8628 m。第二辆车在命中后的街亭/街具物理岛中没有产生
接触，1/480 秒审计为 0 个接触步、最大穿入 0 m。后援警车本轮反打停点
(303.25, 635.59) 到两辆残骸中心的平面距离分别为 7.2265 m 和 16.9080 m。

双索均保持超过 20 kN 的载荷峰值，双端力最大残差不超过 0.02 N；结构缓存两
车最大节点位移为 0.26037 m / 0.26161 m，两车各记录 6 个玻璃破裂事件。
最终 19 项门禁全部通过。

关键缓存 SHA-256：

| 文件 | SHA-256 |
| --- | --- |
| full-remapped state | `d0ee5af78fd9384d71a828a578fcf6cbd861da6f4458b5aeaa37a85ad834bc79` |
| structure cache | `39fc8a2cdf08ebc0811d5cf12888af9b584e4f21e5dfeb9d7c7f8a2ee73b2b20` |
| debris cache | `ce10c15c69e2b7328d3a76fb8d9244b4285667387d5636e39e824a48657c1019` |
| mechanics cache | `7da943d9ac84c165394244e26478a5419669f193fd06f7d03769f6932a723c76` |

## 失败与限制

- 仅调接触柔度的候选无法消除旧模型的当步 180 mm 轮心瞬移，已否决。
- 搜索拦截初态可以改善个别落点，但有候选让第二撞回到单步接触；本轮接受候选
  没有使用搜索得到的位姿或速度偏移。
- 本实现是带原生接触反馈的降阶结构屈服代理，不是经碰撞标定的整车有限元分析
  （Finite Element Analysis，FEA）。它能修复当前镜头的单步弹射和缓存连续性，
  不能证明任意车型、任意碰撞速度下的材料真实性。
- 穿模门禁按 120 Hz 可渲染状态检查；240 Hz 子步层面用接触持续时间、冲量分布
  及命中后的全主体冲量审计补充，但没有输出连续碰撞几何的全时域最小距离。
- 后援警车是既有的后果阶段轨迹，不属于当前 13 刚体 MuJoCo 世界；这里只验证
  它与两辆新残骸的停点净距。

## 复跑

```bash
.runtime/twindynamics/venv311/bin/python \
  research/2026-12-18-grit/mechanics/build_progressive_crush.py \
  --source .runtime/slipway/mechanics/weak03/src/world-pickup.cpp \
  --output .runtime/grit/mechanics/final.cpp \
  --library .runtime/grit/mechanics/final.so \
  --mujoco-package .runtime/twindynamics/venv311/lib/python3.11/site-packages/mujoco \
  --crush-speed-mps 20 --rolling-resistance .008

.runtime/twindynamics/venv311/bin/python \
  research/2026-12-18-grit/mechanics/solve_candidate.py \
  --library .runtime/grit/mechanics/final.so \
  --config research/2026-12-18-harbor/contact/config.json \
  --output .runtime/grit/mechanics/final-v3-source \
  --tau .048 --crush-speed-mps 20

.runtime/twindynamics/venv311/bin/python \
  research/2026-12-18-grit/mechanics/build_pipeline.py \
  --python .runtime/twindynamics/venv311/bin/python \
  --candidate-source .runtime/grit/mechanics/final-v3-source \
  --output .runtime/grit/mechanics/final-v3
```
