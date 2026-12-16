# 港桥两岸的三维高斯重建

**这个场景覆盖事故主镜能够看见的港区两岸。** 以六张原创立面生成多视点合成观测，训练三维高斯泼溅（3D Gaussian Splatting，3DGS）。没有真实城市环拍、激光扫描或整城实测重建。桥面、车辆、坡鼻、护栏、吊机、船和水面保留单独的几何与材质，远天沿用[上一版远景](../art)。这份资产离开当前航道视域的背面和街巷尚未验收。

## 原图和测量

[六份提示词、种子与原图](photography)按货运仓、船舶车间、玻璃楼、住宅、铸造车间和箱区组织。MiniMax-H3-Image 输出 1,792 × 640，种子 914001–914006。六张图分别是独立立面纹理，未把它们当成同一地点的六个实拍视点。分布随机种子 314159。[表面与相机生成器](survey.py)铺设 4,465 个四边形，渲出 262 个 768 × 384 的彩色和深度视点。编号模 11 余 4 的 24 个位置在融合前排除，也不进入拟合。其余 238 个视点给出 5,273,835 个有效采样，融合为 1,759,578 个初始高斯。[相机文件](cameras.npz)保留标定。

[拟合脚本](fit.py)在 NVIDIA GeForce RTX 5090 上运行 PyTorch 2.14.1+cu130、gsplat 1.5.3。随机种子 4478，Adam 优化位置、各向异性尺度、旋转四元数、不透明度和颜色，颜色绝对误差加 0.24 倍覆盖误差。采用 [gsplat 光栅化接口](https://docs.gsplat.studio/main/apis/rasterization.html)。最终一次训练与评估计时 26.9 秒，不含建图、编译和素材准备。

| 同一批留出视点 | 前景峰值信噪比（Peak Signal-to-Noise Ratio） | 覆盖交并比（Intersection over Union） |
| --- | ---: | ---: |
| [初始化](initial.jpg) | 20.42 dB | 0.96920 |
| [950 步](pass-950.jpg) | 25.75 dB | 0.99493 |
| [6,700 步](heldout.jpg) | 29.94 dB | 0.99751 |

每对图左侧为虚拟观测，右侧为对应渲染。[初试](fit-950.json)和[终次](reprojection.json)有每个视点的分值。该测量回答模型能否还原布景，无法衡量与真人实拍的相似度。立面花纹仍有重复，码头背面缺乏真实视差观测。跨模板待验证。

## 成片调用和复跑

[训练结果](district.npz)由[场景模块](../scene/district.py)每格按当时相机绘制，得到预乘颜色、覆盖率及期望深度，参与遮挡与前一帧坐标回投。镜面、远景和折射仍有近似。重建时使用另一份工作副本，以免覆盖已存成果。复用已入库立面即可跳过出图。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
cd research/2026-12-16-breakwater
survey=$(mktemp -d)
python city/survey.py "$survey"
python city/fit.py "$survey" 6700
```

源照片式光照环境取自 Poly Haven [Docklands 02](https://polyhaven.com/a/docklands_02)，4K Radiance 文件 MD5 为 9fe458e846b9948151cd3c9e868b5510。对线性值 f 采用 (f / (f + 0.55 × P83)) 的 0.56 次幂，再转为 8 位环境图。P83 取每 16 行、列下采样后的第 83 百分位。路面采用 [Aerial Asphalt 01](https://polyhaven.com/a/aerial_asphalt_01) 的漫反射、高度与粗糙度。两者均采用 [CC0](https://polyhaven.com/license)。素材与已有远景的摘要见[输入核对表](../evidence/negative.json)。
