# 翻滚碎片标定

本目录只回答一个问题。连续翻滚镜头在第一次侧面触地后，能否补入克制、落地和停留都成立的玻璃及饰件碎片，同时保持原片的全部画格、构图和速度？

最终镜头用 `../outputs/pin.mp4` 标定。第 61 帧是侧围第一次接触路面，也是首个允许出现新增玻璃的画格。程序在该画格以前逐像素返回原图，不做预飞散。源片在碰撞前后已经出现黑色车身碎件，因此本次只补 24 粒小玻璃，不再新增饰件。输出仍是 1344×768、24 帧每秒、226 帧。声轨直接复制，未重定时、裁切、镜像或插帧。

## 方法

[`calibration.json`](calibration.json) 记录针孔相机、触地点、种子、数量和车辆遮挡轮廓。模拟在每个成片画格内部计算五个物理子步，包含重力、空气阻力、向前惯性、地面碰撞、反弹、摩擦和静止判定。透视相机把三维位置及上一时刻位置投影到原片，二者形成短运动模糊。离地高度控制接触阴影，贴地玻璃只保留微弱倒影。

车辆遮挡轮廓按 128、150、180 和 225 帧标定并线性插值。仍在车体后方的碎片不会透过车身显示。该轮廓是同机位专用标定。换用另一个 H3 翻滚镜头时，必须重新写入接触画格、触地点和四个轮廓，不得把本次参数直接记为通用能力。

## 复跑

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  .runtime/gl/bin/python research/2026-12-16-impact/fragments/compose.py

.runtime/gl/bin/python \
  research/2026-12-16-impact/fragments/review.py

.runtime/gl/bin/python \
  research/2026-12-16-impact/fragments/validate.py

PYTHONPATH=research/2026-12-16-impact/fragments \
  .runtime/gl/bin/python -m unittest \
  research/2026-12-16-impact/fragments/test_fragments.py
```

最终输出片为 [`outputs/pin-fragments.mp4`](outputs/pin-fragments.mp4)。[`shots/pin-fragments-event-board.jpg`](shots/pin-fragments-event-board.jpg) 检查接触前、触地、散落和静止，[`shots/pin-fragments-closeup-ab.jpg`](shots/pin-fragments-closeup-ab.jpg) 并排展示原片与合成片。`validate.py` 完整解码两条视频，检查画格数、接触前转码质量、接触后差异及复制声轨的压缩数据哈希。早期 `roll.mp4` 标定片保留为失败方法证据，不进入成片。

## 边界

这是基于单目画面标定的三维弹道合成，不是玻璃材料断裂求解。它只补足可独立追踪的碎片运动，不能修复底片里的车身折叠、轮轴或接触关系。原片本身已有碎片时，应减少本工具的粒子数量。审片若出现碰前飞散、穿车、过亮闪点、尺度像泡泡、地面以下运动或大团遮挡，整条效果退回。当前只在一个同机位标定片上验证，跨模板待验证。
