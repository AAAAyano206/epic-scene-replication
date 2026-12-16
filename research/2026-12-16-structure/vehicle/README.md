# 可变形 SUV 实网格与侧翻绑定

本目录交付一辆可公开再分发的通用 SUV 实网格，以及把结构求解结果绑定到该网格的可复算接口。它用于统一三维场景中的车辆表现层，不是生成模型凭提示词临时猜出的车体。

## 资产与许可

- 源资产为 Tevy `Mid-Size SUV v1 LOD0`：`https://tevy.dev/models/suv/v1/lod0.glb`。
- 官方页面标注 `CC0-1.0`；固定源文件 SHA-256 为 `f18997c19ba8220f0870456eda66c788b48db29b221113ee75fc57dc56771e41`。
- 原始 LOD0 有 **44,605 个三角面**，含车壳、四轮、四个制动卡钳、玻璃、左右后视镜、内饰、方向盘、车顶行李轨和尾翼。构建脚本保留灯、玻璃、轮胎、饰条、内饰和金属的材料语义，只把车漆改为无商标黑色金属漆。
- 为提高 36 节点结构笼传到表面的采样密度，九个外部对象只做不平滑、不改轮廓的等形细分。派生网格有 **81,239 个顶点、125,992 个三角面、19 个对象**。这一步不会凭空增加扫描细节，不能把 44k 源资产宣称成车厂数字孪生。

坐标统一为 `+X` 向右、`+Y` 向车头、`+Z` 向上，单位为米。外包络为 **1.96 × 4.90 × 1.72 米**，`Z=-0.62..1.10`，与结构求解器约定一致。`outputs/canonical-mesh.npz` 记录零件、材料、顶点与三角面损伤区；`outputs/chase-suv.glb` 和 `outputs/chase-suv.blend` 供渲染器使用。

## 结构绑定

`bind.py` 读取 `structure_nodes_rest [36,3]`、`structure_nodes_xyz [frame,36,3]` 与 `structure_body_matrix [frame,4,4]`。先用车体矩阵应用大范围刚体运动，再把节点相对刚体的结构残余以八节点稀疏权重传到表面。这避免把 180° 旋转误插值成顶点平移而压塌车壳。纯刚体单元测试的表面误差门槛为 `2e-5 m`。

若求解包含 `wheel_matrix [frame,4,4,4]` 与 `wheel_centres_rest`，四轮和四个制动卡钳按中心最近邻分别匹配到 `RL/RR/FL/FR` 矩阵。当前轮矩阵只是结构层提供的刚体挂接，**不包含轮胎形变、悬架行程和车轮自转**；不得把它们记成已验证效果。

最终侧翻求解固定为 24 fps、144 帧。绑定记录为：

- 求解输入：`research/2026-12-16-structure/solver/outputs/rollover.npz`
- 求解 SHA-256：`ab58c244bf623884426d4053e24d99f9056f0547380686086f05cb230710d4b4`
- 表面结构残余峰值：`0.763508 m`
- 连续预览：[rollover-suv.mp4](outputs/rollover-suv.mp4)，960 × 540，24 fps，144 帧，6.0 秒
- 旧绑定把刚体旋转当平移且随车照明不足，失败抽帧保存在 [rollover-dark-failure.jpg](outputs/rollover-dark-failure.jpg)，不作为合格结果。

连续预览只证明真实网格可跟随同一结构求解完成侧翻、车顶着地和终态保持；它不是电影级最终镜头。结构笼仅 36 节点，局部折皱的空间频率和量产车材料响应没有制造商数据标定。

## 底盘可见性

源车体在底部区域有约 **3,062 个三角面**的封闭哑光护板，仰视不会直接露空；但没有近景所需的排气、传动轴、差速器、副车架、悬架连杆或真实焊点。动态中远景可以使用，底盘慢放特写必须另补机械表现层并保持同一结构绑定，不能把现有护板描述成高精度底盘。

## 复算

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 \
  .runtime/gl/bin/python \
  research/2026-12-16-structure/vehicle/build.py

OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 \
  PYTHONPATH=research/2026-12-16-structure/vehicle \
  .runtime/splats/env/bin/python \
  research/2026-12-16-structure/vehicle/bind.py \
  research/2026-12-16-structure/solver/outputs/rollover.npz \
  --output .runtime/structure9/vehicle/rollover-surface.npz \
  --weights .runtime/structure9/vehicle/rollover-weights.npz

OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 \
  .runtime/gl/bin/python \
  research/2026-12-16-structure/vehicle/render.py \
  .runtime/structure9/vehicle/rollover-surface.npz \
  --output research/2026-12-16-structure/vehicle/outputs/rollover-suv.mp4 \
  --frames .runtime/structure9/vehicle/rollover-frames

OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 \
  PYTHONPATH=research/2026-12-16-structure/vehicle \
  .runtime/splats/env/bin/python -m unittest \
  research/2026-12-16-structure/vehicle/test_vehicle.py \
  research/2026-12-16-structure/vehicle/test_bind.py
```

`rollover-surface.npz` 和逐帧 PNG 是可由固定输入重建的运行缓存，不进入公开交付；保留构建脚本、固定源哈希、求解文件、测试和 MP4 即可复算。
