# 《破浪》 · 偏置撞击结构数据

[侧俯视快速校验](quick-check.png)　·　[力、压溃与偏航时序](time-history.png)　·　[数据契约](contract.json)　·　[验证结果](validation.json)

## 问题与结论

这一步只回答一个问题。黑色大型 SUV 以前右角、约四分之一车宽重叠追撞银色四门车左后部时，能否得到一段连续、可传给渲染器、同时包含双车反作用和永久结构破坏的时序数据？

**可以作为渲染驱动和因果检查数据，不能作为实车碰撞结论。** 解算从首次接触前 1 秒开始，到接触后 2.5 秒结束。SUV 前右角与银车左后侧在 `t=0` 自然接触。峰值法向力约 278.8 千牛，累计冲量约 15.2 千牛秒。五条承载路径最终保留约 0.222 米总塑性压溃，稀疏结构图中 6 条连梁达到断裂阈值。SUV 和银车分别减速、加速并发生约 29.3 度和 62.4 度偏航。四个轮位分别输出悬挂压缩和轮胎三轴缩放。

![六个时刻的车体、结构损伤与碎片](quick-check.png)

## 输入与坐标

- 车辆比例来自 `.runtime/impact/motors-suv-import-full.glb` 和 `.runtime/impact/motors-family-sedan-import-full.glb`。源文件记录为 Tevy 的 CC0 通用车型。解算没有把网格顶点当成结构测量数据。
- 单位为米和秒。`+Y` 指向车辆初始前方，`+X` 向右，`+Z` 向上。四元数顺序为 `wxyz`。
- `t=0` 时银车质心为 `[0, 0, 0.56]`，SUV 质心为 `[-1.42, -4.795, 0.73]`，名义接触点为 `[-0.74, -2.34, 0.62]`。
- SUV 初速 21.5 米每秒，银车初速 8.5 米每秒。两车初始均沿 `+Y` 行驶。

质量、质心高度、结构刚度、屈服力、阻尼、轮胎和悬挂参数都是本轮工程假设，没有使用制造商碰撞或轮胎试验数据。

## 模型

解算频率为 1920 赫兹。两辆车是平面六状态刚体，接触点速度包含平移和偏航。法向力同时施加在两车接触臂上，因此线动量变化严格成对。分离后加入路面轮胎对偏航的阻尼，避免车辆以接触瞬间角速度无限自转。

结构层包含 SUV 前右吸能盒、右前纵梁、共享前横梁、银车左后纵梁和后横梁。每条路径有刚度、屈服力、最大行程和不可逆塑性量。稀疏节点图从这些压溃量计算局部屈曲、连梁应变、累计损伤和断裂。车灯、保险杠、机盖、行李厢盖、尾灯和后窗根据已解算损伤阈值决定变形或脱落。42 个固定碎片槽在断裂后激活并按弹道运动。

轮胎形变由各轮法向载荷计算。载荷包括静载、纵向和横向转移。输出包含四轮中心、滚动四元数、悬挂压缩和轮胎 `XYZ` 缩放。该部分用于让接地和受力方向一致，不代表特定轮胎的材料曲线。

## 数据契约

三个 NPZ 使用完全相同的键。

| 文件 | 时间采样 | 用途 |
| --- | ---: | --- |
| `impact-high.npz` | 1920 赫兹，6721 帧 | 结构、碎片和接触检查 |
| `impact-96.npz` | 96 赫兹，337 帧 | 慢放及运动模糊母帧 |
| `impact-24.npz` | 24 赫兹，85 帧 | 分镜和普通剪辑 |

主要数组如下。

| 类别 | 数组 |
| --- | --- |
| 双车刚体 | `vehicle_position`、`vehicle_quaternion_wxyz`、`vehicle_linear_velocity`、`vehicle_angular_velocity` |
| 轮组 | `wheel_center`、`wheel_quaternion_wxyz`、`wheel_spin_radians`、`tire_scale`、`suspension_compression` |
| 结构节点 | `nodes_rest`、`nodes_vehicle`、`nodes_xyz` |
| 连梁 | `member_pairs`、`member_strain`、`member_damage`、`member_broken` |
| 外覆盖件 | `part_name`、`part_position`、`part_quaternion_wxyz`、`part_detached` |
| 碎片 | `fragment_kind`、`fragment_position`、`fragment_quaternion_wxyz`、`fragment_active` |
| 接触与能量 | `contact_force`、`contact_penetration`、`contact_impulse`、`structure_plastic_crush`、`kinetic_energy`、`contact_work` |

完整形状、类型、时间轴和顺序见 `contract.json`。车辆顺序固定为 `suv, sedan`，轮组顺序固定为 `FL, FR, RL, RR`。

## 验证

- 接触解算的线动量相对漂移低于 `2e-5` 的门槛。
- 接触功与刚体动能损失的相对残差为 1.78%，低于 3% 门槛。
- 两辆车都有反作用，永久压溃、连梁断裂、部件脱落和碎片激活均通过。
- `verify.py` 重新解算并逐数组比较 42 个键，同时核对 96 和 24 赫兹重采样、数据契约及七项验收结果。

```sh
.runtime/splats/env/bin/python3 research/2026-12-15-breakwater/physics/solve.py
.runtime/splats/env/bin/python3 research/2026-12-15-breakwater/physics/verify.py
```

## 局限

这是一套稀疏、低阶的渲染驱动物理。它能保证碰撞前后顺序、双车反作用、塑性不可逆、部件脱落条件与轮胎载荷方向一致。它没有车厂材料卡、焊点模型、乘员舱有限元、轮胎实体有限元或实车标定。最终画面仍需要高精度网格、材质、玻璃层、灯光、街景和视频生成阶段共同验证。跨车型和跨撞击角度尚待验证。
