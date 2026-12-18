# 连续双撞机械缓存

本目录把正式入剪的 51–64 秒碰撞状态转换成一个可由 Blender 逐帧读取的 120 Hz 缓存。缓存同时包含两台受撞警车的 63 节点车身骨架、四轮接地压缩与旋转，以及两根钢索的空间节点、张力和两端等大反向力。

```bash
python3 research/2026-12-18-slipway/mechanics/build.py \
  --state .runtime/harbor/bend10/physics/state.npz \
  --events .runtime/harbor/bend10/physics/events.json \
  --structure .runtime/harbor/bend10/structure/structure-cache.npz \
  --output .runtime/slipway/mechanics/mechanics-cache.npz

python3 research/2026-12-18-slipway/mechanics/validate.py \
  .runtime/slipway/mechanics/mechanics-cache.npz \
  research/2026-12-18-slipway/mechanics/validation.json
```

渲染器用 `absolute_start_frame_120hz + local_frame` 与原动作对齐。`structure_displacement_local` 施加到 `structure_rest_local`，`structure_edges` 用于车身内骨架或外壳蒙皮。轮胎根据 `tyre_compression_m` 缩放竖直半径，根据 `tyre_contact_half_length_m` 扩大接地斑。钢索曲线直接读取 `cable_nodes_world`，绞股半径和材质留在渲染层处理。

Blender 通过 `driver.py` 集成。创建车辆和钢索后、调用 `at()` 前执行 `install(cars, rigs, state, frames, track)`，每帧在 `body.apply`、`chassis.apply`、`rigs.update` 与场景更新之后执行 `apply(index, cars, rigs)`。缓存路径由 `SLIP_CACHE` 提供。

这不是同车型的有限元碰撞模型。车身使用可屈服、可断裂的简化梁格，轮胎输出由正式刚体轨迹驱动，钢索曲率是对正式双向弹簧阻尼张力的渲染重建。报告必须保留这些边界。

## weak03 双向钢索接触候选

在旧实验的 60 kN/m、2.5 kNs/m、45 kN 上限下，警车 9 的终点偏移超过 16 米。重新搜索后保留 `weak03`，钢索接触车身的惩罚刚度为 1.8 kN/m、阻尼为 75 Ns/m、反力上限为 1.35 kN。该力同时反作用于警车、皮卡车钩和金库吊耳。正式映射包位于 `.runtime/slipway/mechanics/cable-contact-weak03/`，对应渲染缓存是 `.runtime/slipway/mechanics/mechanics-cache-weak03.npz`。

与 `bend10` 比较，金车和蓝车的终点分别偏移 0.086 米和 0.096 米，两辆翻覆警车分别偏移 0.272 米和 0.213 米。接触时刻仍为 56.5333 秒和 58.9042 秒，两车均倒扣并在 64 秒前静止。完整差异见 `cable-contact-comparison.json`。
