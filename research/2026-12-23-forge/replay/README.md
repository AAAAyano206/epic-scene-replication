# Forge Replay · 90% 顶柱反馈的同机位三维重渲染

[新四秒原生 120 fps](outputs/replay-090-120.mp4) · [四倍慢放](outputs/replay-090-120-slow.mp4) · [与 Rebar F 同刻对照](outputs/compare-090-100.mp4) · [对照慢放](outputs/compare-090-100-slow.mp4) · [像素差异记录](evidence/render-comparison.json)

## 问题与输入

在 [Substeps 双向反馈实验](../substeps/README.md)已经证明 90% 顶柱恢复力会改变完整整车轨迹后，能否把这份 480 tick 状态真正送回 Rebar F 的三维车身、车顶、轮胎、钢索、火星和摄影机流程，得到一条新的四秒原生 120 fps 影片？

本轮用 `forward-roof-090.csv` 驱动车辆、金库、牵引车、双索与车顶永久形变，用配套 `contacts-roof-090.csv` 驱动接触火星。车身资产、部件绑定、轮胎转动、Light 外观响应、Rebar F 支撑面处理和相机程序均未重写。三组比较固定父版摄影机，不让机身抖动差异掩盖结构差异。画面没有形变后期，也没有视频生成模型重绘。

100% 对照直接使用已发布的 [Rebar F 原生 120 fps](../../2026-12-23-rebar/outputs/support-120.mp4)。110% 已有完整正向状态和接触表，本轮没有重复占用本机内存与渲染时间生成第二条视觉片。

## 实际渲染链路

```text
90% 完整 Sheave 正向状态与接触
    ↓
Rebar F 部件网格与局部车损
    ├─ 车顶四支点总行程与永久塑性
    ├─ 左门冻结状态与表面法线
    ├─ 轮心速度、轮胎旋转与近地支撑
    ├─ 金库、两台牵引车、双索与火星
    └─ 固定的 Rebar F 相机、快门与 Light 响应
    ↓
480 张独立三维渲染帧 / 120 fps / 4 秒
```

`support` 变体中的支撑面解析属于 Rebar F 既有的三维顶点约束。它在每个 tick 的局部三维网格上执行，不是视频帧形变或后期贴片。

## 背景限制

背景来自 Málaga Urban Dataset Extract 04 的 **96 张实拍时间底片**。每张底片对应一个 24 fps 放映画格，原生 120 fps 的五个物理时刻共享同一张摄影底片，近地道路按 Rebar F 相机重投影。它提供真实摄影纹理和时间变化，仍然不是完整 3DGS 街区，也不支持任意横移机位的真实新视角。横向视差、窗面反射和新露出的立面继续属于近似项。

这意味着本轮可以判断相同机位下的车辆姿态、车顶、轮胎、钢索和接触变化，不能据此宣称完整实景城市重建已经通过。

## 对照结论

90% 状态在第一次车顶接触前与 100% 父版位置逐值相同。完整正向复算显示，接触之后最大车身位置差为 22.04 毫米、最大横滚差为 1.02 度、最大永久车顶差为 23.44 毫米。左门 tick 120 之后保持冻结。

新片确实使用了差异轨迹和差异顶梁状态，动作差异没有靠剪辑、变速或后期形变制造。90% 是敏感性扰动，没有同车型顶压数据支持它比 100% 更真实。因此本轮证明的是**正向状态可以完整进入最终三维渲染**，不是 90% 通过电影级实拍验收。

固定相机下，接触前 tick 0–189 与父版的平均 BGR 像素绝对差为 **0.0009**，接触后的 tick 190–479 为 **1.8264**。差异确实从结构反馈发生后出现。这个数同时包含姿态、车顶、火星和重新编码差异，只用于回归检查，不能当作实拍感分数。目视上 90% 与父版差别较小，原有的三维渲染感没有因此消失，本轮继续判为未通过。

## 复跑

```bash
REBAR_MALAGA_DATASET="$PWD/.runtime/rivet/city/malaga/malaga-urban-dataset-extract-04/malaga-urban-dataset-extract-04_rectified_800x600_Images" \
  .runtime/gl/bin/python \
  research/2026-12-23-forge/replay/programs/render-one.py --scale 090 --rate 120
python3 research/2026-12-23-forge/replay/programs/compare.py
python3 research/2026-12-23-forge/replay/programs/check.py
```
