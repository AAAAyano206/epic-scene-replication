# 中间结果 · 外板格点的损伤锁定

**本页只记录中间试验。** 下文隔点抽查只覆盖变形格点，未包含铰链联动。实际着色器仍有 18.20 毫米局部位移。最终复核与修正版见 [完整着色器审计](../rigid/README.md)。

## 可直接观看

- [24 fps 交付版](locked.mp4)，**96 帧，4.000 秒，1344 × 624**
- [原生 120 Hz 版](locked-120.mp4)，**480 帧，4.000 秒，1344 × 624**
- [接触时序抽帧](review.jpg)
- [最终外板顶点时序](vertex-audit.png)
- [格点缓存修正时序](deformation.png)

交付版 SHA-256 为 `a5809be237ccb9c030f634c9eb2fd97edb05fd10998eb5a7352b83632588fca5`。原生版 SHA-256 为 `aba5eb6dc0f0fbc28c135679788bc989690c14a2f8d6b14e1604a7c592ba1304`。

## 本轮只回答的问题

同一 D 镜头里，金库脱离以后，Rivet Taurus 的车辆自身左侧外板能否停止继续皱缩，同时保留车顶、窗柱、玻璃、钢索和刚体轨迹的后续物理事件。

否决项如下。

- 第 81 个物理帧以后，左侧外板在车辆局部坐标里继续产生塑性位移。
- 为冻结外板而同时冻结车顶或窗柱的接地压溃。
- 改动车辆、金库、钢索或摄影机轨迹来掩盖问题。
- 24 fps 版插帧、光流补帧或改速。
- 翻滚后尾灯继续呈现为脱离车身的红色悬浮椭球。

## 输入与不变量

输入沿用 D 镜头及其统一 120 Hz 物理时间轴。

| 输入 | SHA-256 |
| --- | --- |
| `.runtime/rivet/path.npz` | `87f4aa810e90380d5df5aea3c1d79dd2afd3705f04de0d27e7a1445b100319d2` |
| `.runtime/rivet/taurus/all.npz` | `ebb4ecc95bc5a5a6524a512bd346da952b4cd4883eeea402b9731d4f7b3ed254` |
| `.runtime/rivet/structure.npz` | `08ab48bdaef573b9309e11978ed44007170ebb9f520e4896b0618ba9b8f0f080` |

车辆、金库、两辆拖车、钢索、碎片、相机及道路的 D 轨迹均未修改。修正后的格点缓存位于 `.runtime/ratchet/lock/buckle-locked.npz`，SHA-256 为 `c98e5857325318dfd29a2699bed7c6e2bdf1333d239538973cc102afb94157ce`。

本轮没有使用原参考影片像素作为生成输入。环境合成沿用 D 的 Málaga Urban Dataset 实拍板，授权口径为 CC BY 4.0。

## 接触时序

车辆自身左侧定义为 **负局部 X**。本轮实际事件为下表。

| 物理帧 | 时间 | 事件 |
| ---: | ---: | --- |
| 72 | 0.600 秒 | 金库首次撞击左侧外板 |
| 81 | 0.675 秒 | 最后一个金库直接接触样本，随后冻结外板残余形变 |
| 124 | 1.033 秒 | 车辆侧向接地事件 |
| 177 | 1.475 秒 | 车顶接地，车顶与窗柱独立压溃开始 |
| 203 | 1.692 秒 | 车辆倒置 |

24 fps 交付版直接选择物理帧 `0, 5, 10, …, 475`，没有插值。

## 修正方法

旧版把金库侧撞、车顶接地和后续翻滚载荷混在同一个三维格点位移场中。修正分为三层。

1. `lock_cache.py` 在第 81 帧保存负局部 X 侧外板的塑性状态，第 82 帧起复用这一状态。锁区增加一个 **0.1 米格点晕圈**，避免图形处理器三线性采样从相邻未冻结格点重新混入位移。
2. `prepare_shader.py` 隔离已撞外板和内部车门槛。后续接地可以继续驱动车顶、车顶纵梁与窗柱，但不会再让已脱离金库的外门皮跟随门槛继续折叠。
3. 翻滚后两只尾灯原为纵向厚 **134 毫米** 的独立椭球，倒置时像悬浮在车外。本轮只在私有 Taurus 视图中改为厚 **60 毫米** 的贴合镜片，没有改动车身或碰撞顶点。

玻璃仍使用独立碎裂事件。四秒内同时存活的玻璃碎片最大值为 **626**，全部碎片三角形最大值为 **873**。钢索使用原 D 修正路径，弯曲、绷紧和接触关系均未改动。

## 实测结果

`vertex_audit.py` 在最终着色路径对应的车辆局部坐标中抽测 **48,152 个**左侧涂装外板顶点，基准为第 81 帧。

| 指标 | 旧版 | 锁定版 |
| --- | ---: | ---: |
| 金库脱离后的最大格点采样漂移 | **59.858 mm** | **0.000 mm** |
| 格点层脱离后的最大单帧新增位移 | **44.052 mm** | **0.000 mm** |
| 车顶与窗柱保留的最大独立响应 | 不适用 | **117.080 mm** |
| 世界坐标路面非穿透修正最大值 | 不适用 | **0.0746 mm** |

格点修正前第 81 帧以前的数据逐样本相同，锁区以外的数据逐样本相同。路面非穿透修正是渲染时的世界坐标接触限位，不写回塑性损伤，且本次对抽测外板的最大量小于 0.1 毫米。

完整数值见 [deformation.json](deformation.json)、[deformation.tsv](deformation.tsv)、[vertex-audit.json](vertex-audit.json) 与 [vertex-audit.tsv](vertex-audit.tsv)。

## 两个 H3 输入版本

第二次 H3 已使用尾灯修正前的外板锁定版，文件由上层流程另存为 `shell-input.mp4`。该版本 SHA-256 为 `2ac371d731231695bd76973c3edb4a4ac27d4fb657fe65aa1dc817ea4321698`。

当前最终 `locked.mp4` 与该版本共用相同的物理轨迹、外板冻结缓存、车顶响应、玻璃、钢索、相机、实拍板和编码参数。**唯一内容差异是尾灯从外凸椭球改为贴合薄镜片**。最终输出完成后不再修改。

## 复跑

```bash
.runtime/gl/bin/python research/2026-12-21-ratchet/lock/lock_cache.py \
  .runtime/rivet/taurus/buckle.npz \
  .runtime/ratchet/lock/buckle-locked.npz \
  research/2026-12-21-ratchet/lock/deformation.json \
  research/2026-12-21-ratchet/lock/deformation.png

.runtime/gl/bin/python research/2026-12-21-ratchet/lock/vertex_audit.py \
  .runtime/rivet/taurus/all.npz \
  .runtime/rivet/taurus/buckle.npz \
  .runtime/ratchet/lock/buckle-locked.npz \
  .runtime/rivet/path.npz \
  .runtime/rivet/structure.npz \
  research/2026-12-21-ratchet/lock/vertex-audit.json \
  research/2026-12-21-ratchet/lock/vertex-audit.png

.runtime/gl/bin/python research/2026-12-21-ratchet/lock/render.py
```

最终渲染器实测为 Apple M5。最后一次 480 帧渲染耗时 **114.048 秒**。本轮共做三次完整本地渲染，先后处理格点冻结、最终顶点通道和尾灯穿帮。另有一次在渲染前被资产替换锚点校验终止，没有产生成片。没有模型 API 提交和实付费用。

## 校验与限制

- `py_compile` 已通过 `lock_cache.py`、`prepare_shader.py`、`vertex_audit.py` 和 `render.py`。
- `ffprobe` 实测原生版为 H.264、120 fps、480 帧、4.000 秒。交付版为 H.264、24 fps、96 帧、4.000 秒。
- 两个视频逐帧校验没有完全重复帧。
- [review.jpg](review.jpg) 已复核首次碰撞、起翻、倒置、滑行和尾灯修正后的关键时刻。
- 本轮是可复跑的减阶结构与顶点着色物理，不是同车型完整有限元分析。格点冻结通过数值抽查，完整外板未通过，但最终真人观感仍需上层联合审片。
- 四秒片段没有声音。跨模板迁移未验证。
