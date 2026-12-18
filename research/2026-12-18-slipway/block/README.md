# Slipway 实测街区高斯层

本目录把获得许可的 Helsinki 3D+ 航空摄影测量街区与 PandaSet 019、024
道路多相机立面统一到 Switchyard 米制坐标，供最终碰撞镜头使用。三份源
资产合计 1,494,489 个高斯。源文件不在本目录复制，由脚本按哈希读取既有
实验资产。

高斯层负责静态建筑、屋顶和道路两侧立面。摄影机在 7446 至 7500 帧掠过
碰撞区上方，因此中央摄影机走廊内的整栋 Helsinki 测绘建筑被清除。019
立面位于南侧 525 米线上，超出全段摄影机包络，
车辆、金库、钢索、碎片、路面、车辙、接触阴影和可破坏街具由 Blender
统一渲染。这样既保留实测环境，也避免二维背景遮住真实接触。

PandaSet 只重建了两段临街立面。Helsinki 数据来自带纹理测绘网格，缺少
近地玻璃内外反射和完整街拍路面，不能把这套资产描述为整条街的真人相机
采集。`validation.json` 分别记录三种来源的保留点数和每个主镜机位覆盖。

```sh
python3 packets.py .runtime/slipway/camera.npz .runtime/slipway/block/cameras \
  --frames 0,180,360,540,720,900,1080,1260,1559

python3 validate.py --cameras .runtime/slipway/block/cameras

PYTHONPATH=.runtime/harbor/sdk CUDA_VISIBLE_DEVICES=7 python3 render.py \
  .runtime/slipway/block/cameras .runtime/slipway/block/rgba --device cuda:0 --depth-all
```

远端没有 CUDA Toolkit 时，`gsplat` 的自定义核无法编译。可用现成 PyTorch
CUDA 执行明确标记的预演后端。它保留高斯中心、颜色、不透明度和投影尺度，
用 3 × 3 深度感知前向泼溅出图，但不计算完整各向异性协方差。

```sh
CUDA_VISIBLE_DEVICES=7 python3 render.py .runtime/slipway/block/cameras \
  .runtime/slipway/block/rgba --device cuda:0 --backend torch-points --depth-all
```

最终合成应读取高斯期望深度并与 Blender 深度逐像素比较。只把 RGBA 放在
相机平面会造成车窗、街灯和建筑遮挡关系错误。

`composite.py` 提供同尺度深度合成。默认给 Blender 12 厘米的遮挡偏置，
并接受车辆、钢索、金库、碎片和接触区的保护遮罩。保护区域始终保留
Blender 结果，防止近景高斯越过动态物体。

正式本地投影器为 `anisotropic.cpp`。它把三维四元数和三轴尺度投影成二维
协方差，按中心轴向深度排序，再逐像素进行前到后的 alpha 合成。输出直通
RGBA，另存轴向深度的 16 位 PNG，数值 65535 对应 650 米。该路径计算完整
各向异性椭圆，不使用上述 3 × 3 GPU 预演近似。
