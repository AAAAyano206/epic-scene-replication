# Foundry 实测街区重建

## 问题

在不移动 Forge 的路口、摄影机、车辆和碰撞轨迹的前提下，恢复被全局清理掉的同址
Helsinki 实测高斯，并提高最终合成中真正可见的实测立面比例，能否让主镜与贴地翻滚
机位获得更连续的街区背景？否决项是实测层盖住车辆、钢索、碎片、接触阴影或路面，
以及复制一个立面填多个盲区。

## 场重建改动

Forge 场把摄影机完整路径周围 5.5 米内的所有高斯删除，同时把尺度大于 1.55 米的
实测高斯全部丢弃。Foundry 从原始 Helsinki 场重新构建，把摄影机近裁保护缩到 3.2 米，
保留两个车道的完整清空范围，并恢复尺度 1.55–2.46 米的实测立面高斯。最终场有
**1,199,004** 个高斯，其中 Helsinki **889,658** 个，PandaSet 019 **145,044** 个，
024 **164,302** 个。相比 Forge 恢复 **10,489** 个 Helsinki 实测高斯。最接近摄影机
路线的保留高斯距离为 3.20095 米。

Helsinki 始终只有一个连续相似变换。PandaSet 019 和 024 各放置一次。没有使用 Blender
RGBD、复制立面、生成纹理或视频补全。来源、许可与散列见 [manifest.json](manifest.json)，
场参数见 [field.json](field.json)。

## 投影与合成

新场重新投影到三套冻结摄影机：

- `final` 为 6120–7679 共 1,560 帧，原生 120 帧/秒。
- `groundside` 使用 `.runtime/forge/groundside.npz`，7020–7619 共 **600 帧**，从旧版
  每五帧采一张升级为逐帧投影。
- `witness` 为 6720–7675，每五帧一张，共 192 帧。

每个时刻输出 RGBA 与 16 位轴向深度。`grade.compose(...)` 在投影后使用 7×7 的渲染深度
腐蚀保护动态前景，再用世界坐标车道门禁、局部高斯密度和颜色差异选择实测辐射。新门禁
保留密集立面，继续拒绝孤立屋顶边缘和近景深度边缘。

复用 Forge 深度试算时，完整主镜的实测层有效覆盖率从 Forge 的 **6.1478%** 提高到 **8.8565%**，平均混合权重
从 **1.6630%** 提高到 **3.0156%**。原始投影的最少非空像素从 3,117 提高到 4,820。
1,560 帧均有实测投影和有效合成像素，16 米近景保护区没有检出权重大于 0.001 的渗漏。
逐帧数据见 [validation.json](validation.json)。低机位 600 帧的原始投影最低有 129,639 个
非空像素，固定远景 192 帧最低有 69,944 个，分别见
[groundside-validation.json](groundside-validation.json) 和
[witness-validation.json](witness-validation.json)。这两项只检查投影完整性，最终合成比例要
在父流程用更新后的车辆深度重新统计。

[预览](preview.jpg)每行依次为三维底片、Foundry 合成、放大七倍的合成差异。主镜实测层
主要补充玻璃楼面、橱窗和远处街谷，没有越过车辆与金库。

## 复跑

```bash
py=.runtime/gl/bin/python
street=research/2026-12-21-foundry/street
run=.runtime/foundry/street

"$py" "$street/build.py" "$run/field.npz" --binary "$run/points.bin"

# 运行 render.py 时，--frames 使用相机数组的局部索引。
SLIPWAY_THREADS=2 "$py" research/2026-12-18-forge/survey/render.py \
  .runtime/slipway/block/complete/anisotropic "$run/points.bin" \
  research/2026-12-18-slipway/solve/camera.npz "$run/final"

"$py" "$street/test_grade.py"
```

运行资产散列：

- `field.npz` 为 `ad3d65cfab779c2643cad8cd1e886a0b58af298410d7e80df9cec2acf2a29a66`。
- `points.bin` 为 `b390b8d9bca3b7cc11dd236ae9bfe58e3288694604a60ee76ccc513acc98f376`。

## 限制

Helsinki 部分仍以航空摄影测量为主。PandaSet 的两个立面来自不同街道，所以这是一套由
多个实测来源组成的影视街区，不是同一个物理路口的完整地面环绕采集。临街玻璃内部、
店铺内部、树冠后方和低位遮挡仍没有对应观测。新增的 10,489 个高斯恢复了原场已有观测，
没有创造新的相机视点。当前结果不能称为完整真实街区 3DGS，本轮另行补算远景 6720–7019 中的 240 个帧间时刻。新底片统计见[最终剪辑](../evidence/edit.json)。
