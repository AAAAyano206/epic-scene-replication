# 港口铁路道口三维高斯动作主镜

本目录实现一个固定高位斜侧机位的六秒结构镜头。浅蓝色运动型轿车替身从画面右侧向左越过两条铁轨。货运机车从远处向摄影机驶来。蓝车车尾在第 61 帧完全离开机车横向包络，第 69 帧机车头进入同一个道路平面，时间差为 **8 帧，即 0.333 秒**。黑色越野车替身在近侧刹停。

## 资产和表达边界

- 蓝车使用项目已有 Toyota Camry 多视角扫描，黑车使用 Dodge Durango 多视角扫描。二者只作动作、遮挡和时序替身，不代表故事设定中的 Porsche 或 Mercedes。
- 两台扫描车保留真实各向异性高斯和视角相关颜色。程序增加四轮转动标记，让轮速可以逐帧核对。
- 铁路、信号、列车、湿路、灯光、货柜和雾由程序化各向异性高斯构成。列车不是实车扫描，缺少真实转向架、管线和表面旧化，不宜直接作为近景成片。
- 当前镜头用于 3DGS、原生渲染、Lanczos、DLSS Quality 和 DLAA 的同条件比较，也可作为 H3 的逐帧结构引导。它不证明替身车外观已经达到电影实拍质量。

## 接口

[rail_scene.py](rail_scene.py) 的 `scene(i)` 返回：

```text
(label, camera, width, height, splats, previous_xyz, previous_camera, reset)
```

共 144 帧、24 帧每秒、1344×756。所有动态对象保持固定点数和行顺序。`previous_xyz` 是当前点在上一帧中的真实三维位置，静态场景映射到自身。第 0 帧设置时序重置。

关键状态如下。

| 帧 | 事件 |
| ---: | --- |
| 29 | 蓝车接近轨道，黑车开始制动 |
| 61 | 蓝车车尾完全离开机车横向包络 |
| 69 | 机车头进入同一道路平面 |
| 75 | 黑车到达停止位置，车身从制动点头恢复 |
| 100 | 列车占据前景，蓝车已经退出主要动作区 |
| 143 | 黑车仍停在近侧，列车离开近景 |

## 复跑和检查

需要下列输入。

```text
skills/vehicle-splats/field.py
skills/vehicle-splats/splat.cpp
.runtime/splats/toyota-camry.ply
.runtime/splats/dodge-durango.ply
```

本机使用既有 `.runtime/splats/render.dylib`。Linux 服务器编译为共享库后，通过 `SPLAT_LIB` 指定路径。所有命令限制数值库线程数。

```bash
export VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=2
python_bin=.runtime/splats/env/bin/python
"$python_bin" research/2026-12-16-rail/geometry/rail_scene.py
"$python_bin" -m unittest research/2026-12-16-rail/geometry/test_rail_scene.py
"$python_bin" research/2026-12-16-rail/geometry/render_check.py
```

[八个时刻的审片板](outputs/review.jpg)包括建立、接近、车尾离轨、机车占位、黑车刹停和事件结束。静帧检查确认三个动态主体均在同一世界坐标中可见。当前画面仍是结构预演，容器和列车表面程序感明显。下一步应让 H3 重绘材质并让独立导演复查实画，不能把本轮结构检查当成人工成片验收。

跨模板待验证。
