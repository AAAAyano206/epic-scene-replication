# Bearing Seat 同帧连续接触修正

## 本轮只回答的问题

固定 Bearing Dynamics 已求得的四秒刚体位姿后，能否在不提前压溃的前提下，让真实车顶漆面首次接地与塑性响应在同一帧内闭合，并把反力反馈到后续刚体位姿？

## 方法

- 起点是 `../dynamics/motion.npz`；本实验不重算侧挤和翻滚路径。
- `f < 176` 完全沿用基线，不施加路面高度修正，避免改变入撞和侧挤。
- `f >= 176` 时先在同帧、同姿态下评估上一帧已保留的塑性场。只有车顶漆面低于 **1.5 mm** 时，才在当前场与一个足够的降阶结构响应场之间作空间线性插值，用 8 次二分找最小非穿透状态。
- 没有新接触力时，塑性场只保留、不继续变形。根求解后如仍有实心穿入，只施加单向竖直非穿透支撑。
- 左门不在本轮车顶响应掩码内，用顶点对齐检查它是否被误改。

## 实测结果

| 指标 | 结果 |
| --- | ---: |
| 首次车顶漆面 ≤ 5 mm | f198 |
| 首次塑性响应 | f199 |
| f199 车顶漆面 / 实心最低点 | 3.482 mm / 1.500 mm |
| f176 后最小漆面 / 实心余量 | 1.500 mm / 1.500 mm |
| 最大额外刚体支撑 | 10.439 mm |
| 最大单帧支撑变化 | 8.748 mm（f350） |
| 最大单帧位姿 z 变化 | 21.219 mm（f214） |
| 最大上车身塑性场单帧变化 | 53.904 mm（f218） |
| 独立顶点审计的 f218 车顶漆面最大单帧位移 | 约 96.8 mm |
| 左门局部顶点漂移 | 0 mm |
| 末帧车顶漆面 / 实心余量 | 8.123 mm / 8.123 mm |
| 最大纵向轨迹变化 | 0.551 m |

早于接地的 f195 压缩已消失，f199 也不再出现旧解的 89 mm 离地。但这一版仍保留一个明确失败证据：f218 附近降阶响应库对当前接地方向并非单调，最小根仍导致约 **96.8 mm** 的局部漆面顶点跃变。本轮因为要锁定 Cosmos 对照输入，不再更改参数；该跃变不应被记为已通过的真实结构破坏。

## 产物与复跑

`motion.npz`、`response-feedback.tsv`、`contact-final.tsv` 与 `solve.json` 是求解证据。`.runtime/bearing-seat/` 保存反馈后的形变和结构缓存。`depth.mp4`、`ids.npz`、`parts.npz` 与 `base-120.mp4` 使用与 Bearing Dynamics 相同机位和规格。

```bash
PYTHONDONTWRITEBYTECODE=1 .runtime/gl/bin/python research/2026-12-22-bearing/seat/solve.py
PYTHONDONTWRITEBYTECODE=1 .runtime/gl/bin/python research/2026-12-22-bearing/seat/render.py --controls
PYTHONDONTWRITEBYTECODE=1 .runtime/gl/bin/python research/2026-12-22-bearing/seat/render.py
```

## 边界

- 塑性幅度是从已有降阶响应库中插值，不是全尺寸有限元破坏解。
- 车顶的反作用只以单向 z 支撑反馈给刚体，未回写角冲量、路面摩擦或新的纵向减速。
- 求解使用固定的 Bearing Dynamics 位姿作起点，不能单独证明全双向碰撞收敛。
- f218 的局部几何跃变是已知否决项，后续需用接触法向单调的结构基函数或局部显式塑性求解替代当前响应库。
