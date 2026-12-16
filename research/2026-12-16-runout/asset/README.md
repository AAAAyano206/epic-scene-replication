# V13 车辆几何接口

本目录只负责把本地已有、许可明确的车辆资产转成 V13 的统一几何，不负责动力学或最终渲染。三辆车均使用局部坐标 **X 向右、Y 向车头、Z 向上、单位米、地面 z=0**。

## 选型

| V13 车辆 | 源资产 | 材质与 UV | 许可 | 限制 |
| --- | --- | --- | --- | --- |
| 黑色方盒越野车 | `.runtime/structure9/rebuild/chase-suv.glb`，来自 Tevy Mid-Size SUV LOD0 | UV0、24 个源材质；转换后合并为紧凑 PBR 调色板 | CC0 1.0 | 通用 SUV 改成方顶、平机盖、后备胎、圆灯、外扩轮拱、黑窗、格栅、金属饰条和双白条，不是 G 级数字孪生 |
| 黄色跑车 | `.runtime/aftershock/supercar-import.glb`，Tevy Supercar LOD0 | UV0/UV1、34 个源 PBR 材质、11 个源内嵌纹理；本接口保留 UV 和源材质编号 | CC0 1.0 | 通用无标跑车，不冒充特定厂牌 |
| 浅冰蓝跑车 | `.runtime/aftershock/hero-import.glb`，Ferrari 458 Italia 衍生高模 | UV0、17 个源材质；轮胎、轮圈、刹车显式分件 | CC BY 4.0，必要署名见 manifest | 仅作远景高模代理，不是 Porsche，不能在交付中标成 Porsche |

## ModernGL 契约

每车的 `outputs/<name>/render-mesh.npz` 是可一次提交的去索引三角形流：

- `position: float32[N,3]`、`normal: float32[N,3]`、`uv0: float32[N,2]`；每连续三个顶点是一面。
- `surface_id: uint8[N]` 对应 manifest 的 `semantic_tables.surface`。一个 VAO 和一个材质 shader 即可渲染；无需按原材质拆 draw call。
- `source_material_id: uint16[N]` 与 `materials.json/source_materials` 对应，保留回查和后续恢复源材质的能力。
- `part_id: uint16[N]` 对应 manifest 的 `mesh.parts`。轮组通过 `wheel=fl/fr/rl/rr` 独立，轮胎、轮圈和刹车由 `surface_id` 区分。
- `damage_zone_id: uint8[N]` 对应前后压溃、两侧、车顶、玻璃、四轮及结构侧指定的六个黑车可毁区。该字段只做几何绑定，不声称是材料破坏仿真。
- `pbr-palette.png` 是每类材质一个 8×8 色块的平素图集；`materials.json` 给出图集中心坐标、金属度和粗糙度。原 UV 仍保留。

车轴和轮心写在 `manifest.json/target`。黑车双白条既有实际机盖、车顶几何，也有 `shader_overlays.twin_white_stripes` 参数，渲染端可在变形后重算，避免贴片拉伸。黑车 `structure_interface` 对齐笼体 `x±0.96, y±2.22, z=.28–1.88`、车底受力面 `z=.28`；逐顶点稳定损伤标签可直接用于结构绑定，最多八节点的笼体权重由结构求解阶段生成。

## 复跑

```bash
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 .runtime/gl/bin/python research/2026-12-16-runout/asset/build.py black-suv
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 .runtime/gl/bin/python research/2026-12-16-runout/asset/build.py yellow-supercar
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 .runtime/gl/bin/python research/2026-12-16-runout/asset/build.py ice-blue-sports
python3 research/2026-12-16-runout/asset/test_assets.py
```

转换只读取 `.runtime` 中的源文件；输出 manifest 固定源文件 SHA-256。源模型不复制到本目录。冰蓝车的必要署名为：`Ferrari 458 Italia by vicent091036 via Three.js; modified geometry, materials and scale; CC BY 4.0`。
