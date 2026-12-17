# 照片测量街区与高斯重建

本镜头取用 [赫尔辛基市政府三维数据](https://www.hel.fi/en/decision-making/information-on-helsinki/maps-and-geospatial-data/helsinki-3d)（City of Helsinki，Helsinki 3D+，2017，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 署名）。[源压缩包](https://3d.hel.ninja/data/mesh/Helsinki3D-MESH_2017_OBJ_2km-250m_ZIP/Helsinki3D_2017_OBJ_672496x2.zip)内选 672496 的 16 块，原始网格和纹理由航空摄影测量得到。截取约一平方公里，转为本地坐标，沿虚构赛道重排岸线，重新采样、训练、着色。保留高斯、相机、来源与分块哈希。海港和追车路线经过改编，无法拿它当作该地区的实测行车路线。

## 复跑

从本实验根目录启动。raw 和 survey 使用独立临时目录。第一步要求主机支持按字节范围下载及稀疏文件。已有 district.npz 能直接跳至影片渲染。

```sh
scratch=$(mktemp -d)
python city/blocks.py "$scratch/raw"
python city/record.py build "$scratch/raw" "$scratch/survey"
python city/fit.py "$scratch/survey" 8700
```

1. [分块清单](blocks.json)记录来源字节区间和 SHA-256。逐项解压检查循环冗余校验码。以 20 级纹理网格的 2,124,615 个三角形重投影，平面局部原点再偏移 6,000 与 4,000 米。
2. [标定相机](cameras.npz)共 262 组，768 × 384。编号除以 11 余 4 的 24 个视点同时从初始点融合与训练中排除。余下 238 个视点提供 2,416,557 次有效观测，融合为 1,185,143 个高斯。
3. 三维高斯泼溅（3D Gaussian Splatting，3DGS）使用 gsplat 1.5.3、PyTorch 2.14.1+cu130 和 NVIDIA GeForce RTX 5090，种子 4478。优化中心、旋转、轴长、颜色和不透明度，8,700 步共 203.15 秒。渲染器在[同一相机投影](../scene/district.py)下按帧更新颜色与深度，桥面、车、吊机、近岸结构另用网格绘制。
4. [留出结果](reprojection.json)中前景峰值信噪比（Peak Signal-to-Noise Ratio，PSNR）由 17.92 提到 27.66 dB，轮廓交并比（Intersection over Union，IoU）从 0.9343 提到 0.9946。[训练前](initial.jpg)和[训练后](heldout.jpg)可同刻比较。分数测量同源测绘模型的新视点重现度。留出集没有独立街面摄影，不能用它证明真人实拍观感。

街景来自实拍数据的带纹理测绘网格。原始航空底片及路面同步多相机照片未取得。近处没有足够的玻璃倒影、行人和门脸细节，斜看岸边仍会软化。下一轮须有带内外参的近地摄影或可恢复位姿的连续多视角素材，另设真实街拍留出视角。跨模板待验证。
