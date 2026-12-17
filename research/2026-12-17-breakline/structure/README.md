# 警车白车身与玻璃破裂

本目录把警车损坏从随机形态键改为离线结构求解。`cache.py` 在每辆警车局部坐标内建立 **63 节点、轴向梁与对角支撑组成的白车身（Body-in-White，BIW）格构**。碰撞事件把冲量施加到接触点附近的节点；车顶或车侧触地由车辆完整姿态和地面接触决定。构件包含弹性、塑性静置、屈服和断裂状态。底板、门槛、A/B/C 柱、顶边梁和顶横梁共同传力，不再用随机顶点位移伪造压溃。

`blender.py` 将同一格构绑定到 sedan 的车身、前后盖、四门、门框、车窗、灯罩和外部饰件，明确排除车轮、制动器、座舱和底盘。玻璃与灯罩破裂后，原件只在断裂边界切换一次可见性；碎片沿原模型三角面生成，使用断裂瞬间的车辆速度、冲击方向、角速度、重力和一次地面反弹求位置。所有形变和碎片采样都只依赖当前 120 Hz 索引，因此能按任意顺序渲染，也能由 24/30/40/60/120 Hz 输出共用。

## 构建与验证

正式缓存默认读取 Breakline 物理包；物理包尚未定稿时可显式传入 Twinspan 旧版做同车验证：

```bash
.runtime/gl/bin/python research/2026-12-17-breakline/structure/build.py \
  --state research/2026-12-17-breakline/physics/state.npz \
  --events research/2026-12-17-breakline/physics/events.json

.runtime/gl/bin/python research/2026-12-17-breakline/structure/validate.py
.runtime/gl/bin/python research/2026-12-17-breakline/structure/validate_blender.py
.runtime/gl/bin/python research/2026-12-17-breakline/structure/test_structure.py
```

缓存保留来源 `names` 的 **13 车原顺序**，并用 `vehicle_indices` 映射 `police0..9`。`source_state_sha256` 和 `source_events_sha256` 固定输入版本；主要字段是 `node_displacement[frame, police, node, xyz]`、`node_damage`、`member_yield`、`member_break_frame`、`fracture_frame`、`fracture_impulse` 与 `fracture_point_local`。

## Blender 接口

建完 `cars` 后初始化一次；逐样本在 `fleet.pose` 之后、渲染之前调用：

```python
from structure.blender import StructureSystem

structure = StructureSystem(
    cars, state, data["names"],
    ROOT / "structure" / "structure-cache.npz",
)

# index 是原生 120 Hz state 索引，不是输出视频帧号。
structure.apply(index)
```

未损伤状态、与上次相同的格构状态和重复帧不会写 Mesh 数据；玻璃/灯罩显隐只在断裂前后切换。这避免正常行驶阶段无意义触发 Cycles 重建全部动态网格的边界体积层次（Bounding Volume Hierarchy，BVH）。

## 限制

这是影视用降阶结构动力学，不是整车有限元或法规认证模型。它依赖刚体求解提供可信的姿态、接触点和冲量；若车辆倒扣但刚体中心高度让完整车顶深埋地下，0.52 米节点位移上限会暴露上游碰撞外壳错误，`validate.py` 会把触顶车辆列在 `cap_contact_vehicles`。当前 sedan 资产没有天窗，系统不会虚构天窗碎片。碎片采用原玻璃网格的三角拓扑，近景仍应检查碎片尺度、原窗与碎片互斥、灯罩缺口及车顶和门框是否保持连接。
