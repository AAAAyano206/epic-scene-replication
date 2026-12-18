# 《双索·留一条路》十三秒连续动作解算

## 最终标定皮卡候选

按 Tevy Crew-Cab Pickup 资产实测尺寸重新建立牵引车代理。每车质量 2,950 千克，车身 5.70 × 2.17 × 2.03 米，轴距 3.4415 米，轮距 1.571 米，轮胎半径 0.39993 米，局部质心为 `(0, 0.05, 0.84)`。外露拖点位于车尾 `(±0.67, -2.88, 0.55)`。全程从零秒以 240 Hz 求解，输出为 120 Hz，没有从搜索检查点拼接动作。

最终高潮窗口改为 51 至 64 秒。终弯前两车目标线各外开 1.5 米，第二次撞击后从 59.05 秒开始施加有上限的转向执行器辅助，使两车回到道路范围。它只改变目标线和转向扭矩，不直接写车体位置或翻滚姿态。金库在绝对时码 56.5333 秒和 58.9042 秒直接命中警 8、警 9，接触点分别约为 `(343.157, 635.165, 0.103)` 与 `(348.675, 645.072, 0.135)` 米，冲量约 10.63 与 32.75 千牛秒。两辆警车最大倾角为 114.5 度和 180 度，窗口结束时速度均为零。

双索映射经过几何复核。重映射后的黄车使用左后拖点 `x=-0.67` 接金库右耳 `x=+1.22`，蓝车使用右后拖点 `x=+0.67` 接金库左耳 `x=-1.22`。缓存绳长和端点几何的最大误差为 0.000058 米，两索最小间距 0.3272 米，没有交叉。51 秒以后牵引车与金库没有碰撞，牵引车也没有碰到两辆目标警车。急转收油阶段金库相对两车中点短时领先，持续约 1.558 秒，最大约 1.90 米；它没有伴随穿透或接触，因此单列为镜头复核项，不再作为动作否决项。

64 秒出口时黄车约在 `(388.69, 636.77)`，蓝车约在 `(392.34, 644.63)`，横向道路范围均在 630 至 650 米内，车距 8.66 米。`pickup-final-turn-wide-rejoin-validation.json` 的刚体动作检查全部通过。总状态仍为不通过，因为“车身结构变形反向影响碰撞”没有实现。试验过的碰撞盒缩小代理会把第二辆车的翻滚从 180 度压到不足 30 度，已明确弃用，不能把下游形变缓存冒充双向结构求解。

可接入的运行产物为：

- 完整渲染状态：`.runtime/harbor/dynamics/pickup-final-turn-wide-rejoin/pack/full-remapped/state.npz`
- 51 至 64 秒检查状态：`.runtime/harbor/dynamics/pickup-final-turn-wide-rejoin/pack/segment/state.npz`
- 直接接触事件：`.runtime/harbor/dynamics/pickup-final-turn-wide-rejoin/pack/full-remapped/events.json`
- 重算结构缓存：`.runtime/harbor/dynamics/pickup-final-turn-wide-rejoin/structure-cache.npz`

这份候选解决了终弯时空位置、两次直接撞击、两次翻滚、双索交叉、牵引车与金库终段接触以及出口越界。它没有解决真实钣金有限元、碰撞后结构对接触面的双向反馈，也没有证明影视级实拍观感。

本轮只回答一个问题。在不改 Switchyard 双撞物理结果的前提下，能否得到一份符合新台本车道身份、可由原渲染器读取的 46 至 59 秒连续状态？停止条件为双车未完成可见分流、金库未直接连续撞击两辆警车、撞击相隔超过一秒、翻滚结局相同、车损复原、跨帧跳变或蓝车未处在终弯外线。

## 结果

使用 Switchyard 的 MuJoCo 4.2.0 求解器和锁定参数，从 0 秒以 240 Hz 完整复跑至 64 秒，得到与发布缓存逐字节相同的 `state.npz`、`events.json` 和 `audit.json`。没有拼接检查点或人工写入翻滚姿态。随后将动态参数相同的两台牵引车身份互换，使右转前从司机方向看蓝车在左、黄车在右，转弯后蓝车处在外线。两根索的张力、距离和松弛字段一并交换。

13 秒状态包含 1,561 个 120 Hz 时刻。两车间距从 6.24 米扩大到 11.05 米。库体与两车平均朝向的最大差约 53.5 度。金库在片内 6.1667 秒和 7.0583 秒直接命中两辆警车，相隔 0.8916 秒，两次冲量约 15.75 和 14.47 千牛秒。第一辆累计滚转约 367.3 度后回到四轮，第二辆约 189.0 度后倒扣。两车在十三秒窗口结束前静止，牵引车继续脱离。

验证通过状态格式、有限数、蓝车车道、可见分流、惯性朝向差、两次直接撞击、持久车损、两种翻滚结局、事故车滑停和跨帧连续性。机器结果见 `validation.json`。

## 渲染接口

- `full-remapped/state.npz` 保持原来的 7,681 × 13 × 11 格式和绝对世界时钟。向 Switchyard `stage/capture.py` 设置 `PACK` 指向这个目录，在 24 Hz 下渲染 `[1104, 1416)` 即得到 46 至 59 秒。
- `segment/state.npz` 是重设为零时刻的十三秒检查包。摄影机脚本使用绝对时码，因此正式渲染读取完整包。
- 车身结构缓存必须从新状态和事件重建，并通过 `BODY` 传给渲染器。旧缓存的输入散列不匹配。
- `stage/chassis.py` 仍从原轮次的固定事件路径读取警灯和轮组破坏。正式渲染若使用新事件路径，需要先让该模块支持 `PACK`，或复核两个事件文件中的警 8、警 9 时码相同。本轮时码相同。

## 限制

这次身份交换利用两台牵引车拥有相同动力学参数的事实，解决新台本的车道身份问题，不是新车型的车辆动力学求解。换成高质量皮卡资产后，必须按真实轴距、质量、悬架和拖点重新解算。

车损状态与同一碰撞事件连续并驱动下游结构渲染，但变形后的外壳没有反向改变 MuJoCo 的刚体碰撞面。本轮因此证明了动作连续性和持久车损状态，没有证明真实车型结构的双向破坏。原 Switchyard 还存在库体代理盒瞬时下探约 17 厘米和牵引车与库体软接触等已知限制。

最终标定候选在 51 至 64 秒高潮内已经消除牵引车与金库接触。完整 64 秒旧叙事段仍保留更早的刚体软接触记录，本批没有重做此前段落，不能把终段通过外推为全片通过。

## 复跑

在仓库根目录运行：

```bash
set -eu
K=research/2026-12-17-switchyard
H=research/2026-12-18-harbor/dynamics
W=.runtime/harbor/dynamics
P=.runtime/twindynamics/venv311/bin/python
mkdir -p "$W"
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  PYTHON="$P" bash "$K/stunt/build.sh" "$W/solver.so"
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  "$P" "$K/stunt/replay.py" "$W/solver.so" "$W/full"
"$P" "$H/build.py" "$W/full" "$W/finale"
"$P" "$H/validate.py" "$W/finale/segment" "$H/validation.json"
"$P" "$K/structure/build.py" --state "$W/finale/full-remapped/state.npz" \
  --events "$W/finale/full-remapped/events.json" \
  --output "$W/finale/structure-cache.npz"
```

本轮实际重新编译仓库内 `world.cpp` 并完整复跑。复跑后必须由 `build.py` 检查三个源文件散列，再开始结构缓存和渲染。

最终皮卡候选单独复跑，不覆盖上述锁定旧包：

```bash
set -eu
K=research/2026-12-17-switchyard
H=research/2026-12-18-harbor/dynamics
W=.runtime/harbor/dynamics/pickup-final-turn-wide-rejoin
P=.runtime/twindynamics/venv311/bin/python
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  PYTHONPATH="$K/stunt:$K/physics" \
  "$P" "$H/pickup_solver.py" \
  .runtime/harbor/dynamics/pickup-rejoin-src \
  .runtime/harbor/dynamics/pickup-rejoin.so
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  PYTHONPATH="$H:$K/stunt:$K/physics" \
  "$P" "$H/solve-pickup.py" \
  .runtime/harbor/dynamics/pickup-rejoin.so \
  "$H/pickup-contact-config.json" "$W/source"
"$P" "$H/build.py" "$W/source" "$W/pack" \
  --allow-unlocked-source --start 51 --end 64
PYTHONPATH="$K/structure" "$P" "$K/structure/build.py" \
  --state "$W/pack/full-remapped/state.npz" \
  --events "$W/pack/full-remapped/events.json" \
  --output "$W/structure-cache.npz"
"$P" "$H/validate-pickup.py" "$W/pack/full-remapped" \
  "$H/pickup-final-turn-wide-rejoin-validation.json"
```

最后一条命令按设计返回非零，因为总门包含尚未完成的双向结构反馈。检查 JSON 中 `action_passed: true` 与 `bidirectional_structural_feedback: false`，不能只看进程退出码判断刚体动作是否可接摄影。
