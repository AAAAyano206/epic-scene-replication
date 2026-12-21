# Helsinki 实测来源 3DGS 投影

本组件只复用 Foundry 场中 `source == 0` 的 City of Helsinki、Helsinki 3D+
2017 高斯。原始三维网格由航空摄影测量建立。项目把它重新采样和训练成三维高斯。
City of Helsinki 将 Helsinki 3D Mesh 以 CC BY 4.0 发布，衍生影片需保留来源、
许可和本项目所做修改。PandaSet 019、024 没有进入本轮最终公开投影。

输入场为 `.runtime/foundry/street/field.npz`，SHA-256 是
`ad3d65cfab779c2643cad8cd1e886a0b58af298410d7e80df9cec2acf2a29a66`。
`extract-helsinki.py`按既有来源编号导出 889,658 个高斯，不改变位置、协方差、颜色
或不透明度。公开仓库不分发输入场和导出的高斯二进制。

`project-city.py`读取 Emulsion 的 690 个相机时刻，把相机和目标点统一平移
`[330, 590, 0]` 米到 Foundry 的世界坐标。相机朝向、焦距、逐帧时间和相邻关系均不变。
每帧输出 1344 × 624 RGBA 与 16 位轴向深度。输出位于
`.runtime/parallax/helsinki/frames/`，只供父流程做深度保护的城市背景、反射条件和视频模型
条件输入。

```bash
py=.runtime/gl/bin/python
mkdir -p .runtime/parallax/helsinki
"$py" research/2026-12-21-parallax/splat/extract-helsinki.py \
  .runtime/parallax/helsinki/points.bin
"$py" research/2026-12-21-parallax/splat/project-city.py \
  --points .runtime/parallax/helsinki/points.bin \
  --output .runtime/parallax/helsinki \
  --offset 330,590,0 \
  --keep-frames
```

690 帧的投影用时合计 28.506 秒，单帧平均 0.0413 秒。非空帧 641，平均有效像素
覆盖率 15.6785%，最大 22.3410%。前 49 帧没有此场的可见实测高斯，父流程必须保留原
城市底片，不能复制后段立面填补前段。

[原始 RGBA 抽帧](../evidence/city-raw-projection.png)显示实测层本身有空洞和航测模糊。
[未做深度保护的叠加](../evidence/city-raw-overlay-rejected.jpg)会覆盖金库和车辆，已明确退回。
最终只能按轴向深度、动态前景和道路门禁合成，或者作为视频模型的远景条件。投影结果
不能称为同一路口的完整地面实拍 3DGS 重建。
