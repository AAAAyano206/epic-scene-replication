# 十四版耦合车身与汽车玻璃

本目录只回答玻璃破坏和车身破坏是否来自同一条 120 Hz 状态轨道。刚体运动和 225 节点车身笼由 physics 的双向耦合求解器唯一负责；这里不再次压溃车身，只把耦合笼用于玻璃和外饰件安装点，并在玻璃脱落后求解独立世界运动。

## 直接渲染接口

场景渲染器使用：

```python
from pathlib import Path
from structure.glass import Glass

glass = Glass(Path("research/2026-12-16-breakwater"))
triangles = glass.mesh(frame_index)
```

`mesh(i)` 返回 `np.float32 (N,10)`，每三个连续行是一枚三角形，列固定为：

```text
x y z  nx ny nz  r g b  tag
```

坐标已经在世界空间，不能再乘黑车的 `pos/rot`。标签为：

- `31`：实际裂纹带几何；
- `32`：仍在安装孔内的完整或留存玻璃；
- `33`：已经从安装孔释放的自由碎片。

构造函数一次性把压缩 NPZ 预载入字典，逐帧不会重复解压。320 碎片终版初始化约 313 毫秒；完整侧窗帧约 0.51 毫秒，破裂密集帧本机 50 次平均约 2.3 毫秒，低于 10 毫秒预算。

## 玻璃模型

前风挡和后窗是 **6.5 毫米夹层玻璃**。它们以连续厚板保留，不再生成会像纸片一样飞走的三角碎片。裂纹由 96 条有固定身份的世界空间线段组成，另有单调增加的裂纹透明度和脱层量。

左右前后四块侧窗分别切为 80 块尺寸不一的不规则 Voronoi 单元，共 320 块。每块是带内外表面和封闭侧壁的凸多面体，名义厚度 **4.5 毫米**。未破时渲染器只画一块合并厚板和统一法线，不暴露 Voronoi 内壁；裂纹按冲击点距离和逐片阈值向外延迟传播，裂纹量达到释放门槛后才切换到分片表面，只有真正释放的碎片才画封闭侧壁。同一稳定编号同时控制：

- 安装孔内的留存玻璃；
- `side_aperture_hole` 的孔位；
- 释放后的世界空间碎片；
- `side_piece_release_frame` 和声音事件。

因此释放哪一块，原安装面上就只空出同一块，不会在别处另造一枚形状不相干的碎片。释放瞬间继承安装点线速度和角速度，之后接受重力、阻力、旋转、地面反弹与摩擦。验证器要求碎片有厚度、释放不可逆、孔位和碎片身份一致、世界顶点不穿地，并检查片尾低位沉降。

## 车身耦合

正式输入的 `coupled_cage_local[2150,225,3]` 已经包含瞬态和永久变形。结构输出中的：

- `cage_local`
- `cage_displacement_local`
- `cage_plastic_local`
- `cage_damage`
- `cage_edge_broken`

全部直接来自 dynamics13 的唯一耦合解，不再叠加十三版结构求解。物理刚体已经查询这条变形包络，因此 91 条断边、接触力矩和车身外形互相影响，而不是渲染后贴上的第二层变形。

## 原资产玻璃过滤

新玻璃替代原黑车资产中 `surface_id=2` 的六块车窗，最终需删除 part `66、67、68、69、70、73`，共 216 个展开顶点。**不能裸删所有 `surface_id=2`**。最终资产还有 2,736 个 `surface_id=2` 顶点不在六面替代范围内：后窗和风挡边框 part `40–43、54–57`，左右后视镜 part `64、65`，以及尾部侧玻璃 part `71、72`。这些必须保留。part id 来自最终资产安装表，构建器不会假设旧版编号。

推荐条件：

```python
remove = (surface_id == 2) & np.isin(part_id, [66, 67, 68, 69, 70, 73])
```

安装面来自 asset 的 `glass-surfaces.json`。构建时逐面校验四角、`surface_id` 和 part id；资产或结构任一方漂移都会停止构建。

## 正式结果

输入 physics `motion.npz` SHA-256：

```text
6e82f0ed5a23f82fe8e7a6729ae1f1376e6a6daec14caa145cf5d9673fe9ab9c
```

输出：

- [glass-120hz.npz](glass-120hz.npz)，SHA-256 `bce27e915d8ad58f2efaf04d1e28bec757ac8c091df18fb2b9441aec66cdb5dd`；
- [events.json](events.json)，SHA-256 `06b370697e11478c5896dc2f7c0468ba9ec33f16d74d8888985ff584e918fca1`；
- [manifest.json](manifest.json)，SHA-256 `9ac59eb02c8d75305f998cdfc957b0c29e5a263e78bd56b8ae7fb8ea635794ad`；
- [validation.json](validation.json)，SHA-256 `fe91a69e9fb76ad4bc5fcb29202b38dfa87577a0249889a94d2cc7a826a2b392`。

实跑结果为 **2150 格、120 Hz、17.917 秒**。耦合车身最终断裂 34 条边，最大永久变形 0.140 米。320 块侧窗碎片中 272 块释放、48 块留存在孔边。实际逐帧厚度范围为 4.480–4.520 毫米。释放碎片最低世界顶点为数值误差范围内的 0 米，片尾最高碎片质心为 0.094 米。前后两块夹层玻璃始终保持完整母片。六个外饰件均保留并发生可溯源脱落。

声音模块直接消费 [events.json](events.json)。其中 `laminated_crack`、`side_window_crack`、`side_window_failure` 和 `component_detach` 都带 120 Hz `sample`、秒时点和来源部件；文件内的 `source_motion_sha256` 与正式 physics 完全一致。首次右前侧窗裂纹在第 120 格出现，第一块实际释放在第 149 格，延迟 29 格，即约 0.242 秒。

## 复跑

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
.runtime/splats/env/bin/python research/2026-12-16-breakwater/structure/build.py
.runtime/splats/env/bin/python research/2026-12-16-breakwater/structure/validate.py
.runtime/splats/env/bin/python -m unittest -v \
  research/2026-12-16-breakwater/structure/test_structure.py
```

十三版回归可用 `build.py --v13-baseline`，但该结果只用于开发测试，不能交给十四版声音或成片。

## 范围

这是镜头连续性用的降阶破坏模型，不是法规碰撞或乘员安全模型。没有实车玻璃配方、聚乙烯醇缩丁醛夹层拉伸、边缘预应力和温度标定。夹层裂纹与侧窗碎片身份、厚度、重力、接地和安装孔对应关系已经实跑验证；真实裂纹微观分叉和粉化仍需更高分辨率近景才能判定。

## 第二次全长镜头之后的返工

[支撑面](support.py)引入坡鼻、墩顶和末端下坡。脱开的长门槛除了角点还检查长边内点，侧窗碎片也读取相同高度和法线。门槛碰撞代理的半长由 1.25 米改为 0.945 米，车轮边界采用含变形余量的实心圆柱。[同刻对照](../evidence/sill.jpg)及[采样结果](../evidence/sill.json)可复核。运动轨道与破坏事件表未变，旧版外饰和玻璃轨迹不能拿来复用。

未脱片的侧窗保留一整块透明面，只按损伤和局部反光选择部分裂边。第一片脱离后切换为带厚度和来源的单元。另设[窗高机位](../scene/window.py)，从 1062 到 1277 读取原始时刻。仅该机位对游离玻璃增加[屏幕空间平板折射](../scene/optical.glsl)，折射率取 1.52。背板来自同一帧同一机位，未模拟玻璃多次内反射、所有碎片间碰撞或整套座舱和乘员。主镜使用角度相关反射和边缘高光。碎片粒径和破裂分叉仍偏规则。
