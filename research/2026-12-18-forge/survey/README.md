# Forge 连续实测街区层

本轮只检查一件事。保持 Grit 的 120 Hz 摄影机、物理世界和动态路面，缩小旧版
实测层的清空范围后，连续的 Helsinki 3D+ 摄影测量街区能否覆盖四个街角，同时
不让静态高斯越过车辆、金库、钢索和接触阴影。

主资产是 City of Helsinki 的 Helsinki 3D+ 2017 reality mesh，经 262 个已知
相机视点拟合为 1,185,143 个高斯，按 CC BY 4.0 使用。另各使用一次 PandaSet
019 和 024 的道路多相机立面，补足两个低位街角。本轮没有新增合成 RGBD，没有
复制某一面建筑到多个街角，也没有把 Blender 补层计为实测。`build.py` 对 Helsinki
只做一个相似变换，把真实街谷和路口对齐到既有米制世界；随后清空十字形行车道和
相机扫掠管。道路、车辆、碎片、接触阴影和轮胎印仍由 Blender 深度优先。

```sh
.runtime/gl/bin/python research/2026-12-18-forge/survey/build.py \
  .runtime/forge/survey/field.npz --binary .runtime/forge/survey/points.bin

SLIPWAY_THREADS=2 .runtime/gl/bin/python research/2026-12-18-forge/survey/render.py \
  .runtime/slipway/block/complete/anisotropic .runtime/forge/survey/points.bin \
  research/2026-12-18-slipway/solve/camera.npz .runtime/forge/survey/final

.runtime/gl/bin/python research/2026-12-18-forge/survey/validate.py \
  .runtime/forge/survey/field.npz .runtime/forge/survey/final \
  research/2026-12-18-forge/survey/validation.json
```

源观测以航空摄影测量为主。两个低位立面来自不同的 PandaSet 街道，因此这是多个
实测来源组成的城市片场，并非一个物理路口的完整环绕街拍。玻璃内部、店铺内部和
低位遮挡仍缺少对应观测，本轮不能写成完整实拍街面扫描。最终结论必须同时引用
`validation.json` 的覆盖和真实成片视觉检查。

## 本轮结果

正式场包含 1,188,515 个高斯，其中连续 Helsinki 街区 879,169 个，PandaSet
019 立面 145,044 个，024 立面 164,302 个。三者的来源与许可见
`manifest.json`。固定的 Grit 摄影机在 120 Hz 下渲染 1,560 帧 RGBA 与轴向深度，
格式与 `.runtime/slipway/block/final-b` 相同。

旧版最终合成审计中，实测层达到 0.015 权重的画面比例平均为 1.08%。本轮高斯层
在进入最终合成前，alpha 大于 0.015 的原始覆盖平均为 20.72%，中位数 16.78%，
最低 0.39%，所有帧均有实测像素。两组统计的阶段不同，不能直接当成十八倍画质提升。
最终合成还会按 Blender 深度、动态保护区和颜色差异继续剔除，必须另做成片审计。

本轮试过六个真实街区坐标原点。正式选择源坐标 `(82, 389)`，它在十二个留出
机位上的非空像素最低为 52,152，修复了早期方案在 7200、7440、7679 帧完全空白的
错误。摄影机到保留高斯的最近平面距离为 5.5004 米。输出散列、逐帧覆盖和门禁见
`validation.json`。
