# Bearing 双向降阶动力学

本目录只回答一个问题。车顶压溃改变支撑点之后，把接触冲量回传给警车的竖直位置、翻滚角和滑行速度，能否减少倒扣滑行的悬浮感，同时不让左门继续皱缩？

`solve.py` 在每秒 120 帧上运行三轮反馈，再锁定最终未压车顶的接触门。第一轮使用 Axle 接触驱动的变形网格求道路支撑和冲量。后两轮在修正后的位姿下，直接从原 Rivet 塑性响应库选择满足间隙的最小单调响应。相邻响应用五次二分得到连续插值，避免取整造成车顶跳起。最终未压车顶在第 198 帧达到 5 毫米，玻璃与二次碎片也从第 198 帧开始。塑性响应从第 195 帧开始，相差 3 帧，即 25 毫秒。

最终相对继承轨迹的最大改变量为竖直 86.7 毫米、沿道路 551.2 毫米和附加横滚 3.151 度。末帧道路方向速度从每秒 3.323 米降到 2.959 米。相机不动。第 81 至 479 帧的 16,836 个左门受检顶点在车身局部坐标中的最大漂移为 0。

## 渲染接口

- `motion.npz` 包含 480 帧 `delta_position_m`、`delta_roll_rad`、`delta_rotation`、`position_m` 与 `rotation`。
- `setup.py` 的 `apply(world)` 只改警车位姿。渲染器在 `production.init()` 返回后调用即可。
- `.runtime/bearing-motion/buckle-feedback.npz` 与 `structure-feedback.npz` 是反馈后的变形缓存。渲染时分别替代 Taurus 的 `buckle.npz` 与场景的 `structure.npz`。
- `contact-first.tsv`、`response-feedback.tsv` 和 `contact-final.tsv` 分别记录第一轮接触、塑性响应回算和最终接触。
- `depth.mp4`、`ids.npz` 与 `parts.npz` 是同机位 30 帧每秒控制，`base-120.mp4` 是 480 帧彩色底片。`controls.json` 和 `verify.json` 记录解码、编号与事件帧。

## 复跑

```sh
PYTHONDONTWRITEBYTECODE=1 python research/2026-12-22-bearing/dynamics/solve.py
PYTHONDONTWRITEBYTECODE=1 python research/2026-12-22-bearing/dynamics/render.py --controls
PYTHONDONTWRITEBYTECODE=1 python research/2026-12-22-bearing/dynamics/render.py
PYTHONDONTWRITEBYTECODE=1 python research/2026-12-22-bearing/dynamics/verify.py
```

这是可审计的降阶试验，车辆质量、横滚惯量、接触稳定项和摩擦量级属于明确假设。车顶结构响应来自已有塑性响应库，路面是平面，轮胎仍是渲染资产。它不能代替整车有限元、悬架多体动力学或实测材料标定。
