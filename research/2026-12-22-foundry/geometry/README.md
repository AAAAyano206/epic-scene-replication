# 三维结构目标接口

`build.py` 从 Bearing 的可变形车辆网格、Keelson 的永久损伤冻结状态、刚体轨迹和同一台冻结摄影机中导出 `target.npz`。它没有对二维画面做扭曲。

主要数组如下。

| 数组 | 形状 | 内容 |
| --- | --- | --- |
| `xyz` | 96×29×3 | 车轮中心与车身持久顶点的世界坐标，米 |
| `local_xyz` | 96×29×3 | 同一批点的车身局部坐标，用来检查旧伤冻结 |
| `uv` | 96×29×2 | 冻结摄影机投影到 1344×624 画面的坐标 |
| `depth` | 96×29 | 相机前向深度，米 |
| `visible` | 96×29 | 与物体编号底片交叉检查后的可见性 |
| `edge` | E×2 | 双轴、后围、两条车顶纵梁、横向车顶连杆和左门旧伤线 |
| `wheel_spin` | 96 | 原生 120 Hz 状态在交付时刻的车轮转角 |

`occlusion.py` 在同一批 96 个物理时刻重新投影全部 41 万个车身实体顶点，生成独立的 `occlusion.npz`。`score` 与 `visibility` 的形状为 96×29，`edge_score` 与 `edge_visibility` 的形状为 96×31。四个轮组的原始证据取轮胎投影外缘 30% 顶点的可见比例，保存在 `wheel_edge_visible_fraction`，再以 0.35 归一化成 0–1 的轮组分数。另存的 `wheel_radius_px` 给出投影半径。闭合轮胎表面约一半天然背向摄影机，因此不把原始比例直接当作完整可见度，也不会因被遮挡的轮心恰好落在前景上而误判。

这个遮挡估计没有使用物体编号图。它用离散顶点构造深度缓冲，在 3×3 邻域取最小深度以补稠密三角网的亚像素孔洞，深度容差为 85 毫米。容差用于覆盖顶点间距和降阶表面偏移，不能当成物理间隙。

29 个点包括四个轮组中心、车牌所在后围的四角、两侧各七个车顶纵梁点、七个左门旧伤点。车身点来自真实可变形网格的固定顶点编号。轮组中心由相应轮胎网格的静止顶点求中心，轮转状态单独输出，避免不对称三角网旋转时让轴心游走。物理第 234 格以后使用第 233 格的局部表面和结构状态，刚体位姿、道路单向支撑与车轮转动仍然继续。

该接口的意义是让视频生成侧获得一个明确的目标轮廓及遮挡顺序。它不是厂家 CAD，也没有悬架硬点和材料标定。`uv` 使用 CG 冻结机位，下一层还需把它注册到 Light 生成画面的警车轮廓。

[目标线框叠加](target-overlay.mp4)画在对应的三维底片上，用于检查投影、全车网格遮挡和持久点身份。绿色点是可见轮组，蓝色点是可见固定车身顶点，黄色线是可见结构段，紫色表示被全车深度缓冲挡住。它是控制证据，不是最终画面。

复跑与检查。

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 .runtime/gl/bin/python research/2026-12-22-foundry/geometry/build.py
.runtime/gl/bin/python -m unittest research/2026-12-22-foundry/geometry/test_build.py
.runtime/gl/bin/python research/2026-12-22-foundry/geometry/preview.py
.runtime/gl/bin/python research/2026-12-22-foundry/geometry/occlusion.py
```
