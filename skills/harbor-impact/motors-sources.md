# 黑车与银车资产来源

两台车使用 tevy 固定版本的原创通用车型，许可均为 **CC0 1.0**。本轮没有使用真实品牌商标、游戏拆包或影片资产。

| 车 | 固定来源 | 来源哈希 | 来源面数 |
| --- | --- | --- | ---: |
| 黑色跨界 SUV | <https://tevy.dev/models/suv/v1/lod0.glb> | `f18997c19ba8220f0870456eda66c788b48db29b221113ee75fc57dc56771e41` | 44,605 |
| 银色四门轿车 | <https://tevy.dev/models/family-sedan/v1/lod0.glb> | `0f5f333d67d76db1d4d39d3e19a21313206a32b81573691d378fb5698cfb7671` | 149,996 |

来源 GLB 使用 `EXT_meshopt_compression` 和 `KHR_texture_basisu`。本地 `bpy==4.5.3` 缺少这两项导入扩展，因此使用 glTF Transform 4.5.1 解码。KTX 4.4.2 从 Khronos 官方 Apple Silicon 安装包解到 `.runtime/impact/motors-ktx-tools/`，没有修改系统安装。

```sh
ktx_bin="$PWD/.runtime/impact/motors-ktx-tools/usr/local/bin"
PATH="$ktx_bin:$PATH" npx --yes @gltf-transform/cli@4.5.1 ktxdecompress \
  .runtime/impact/motors-suv.glb \
  .runtime/impact/motors-suv-import-full.glb
PATH="$ktx_bin:$PATH" npx --yes @gltf-transform/cli@4.5.1 ktxdecompress \
  .runtime/impact/motors-family-sedan.glb \
  .runtime/impact/motors-family-sedan-import-full.glb
```

执行时把 `.runtime/impact/motors-ktx-tools/usr/local/bin` 放入 `PATH`。转换只解码压缩网格和纹理，保留原节点与材质层级。`motors.py` 再统一坐标、尺寸、车漆与灯光材质。银车保留四门、可开机盖和完整座舱，黑车保留跨界车身、轮拱包围、行李架与完整座舱。两者均保留四个独立轮组。

限制如下。

- 资产达到近景道路镜头所需的面数和部件层级，尚未按汽车广告的内外饰 Class-A 曲面标准验收。
- 车身网格可做顶点变形，门、机盖和轮组为分件。碰撞变形仍需由事故模块实现。
- `.runtime` 中的原始与转换 GLB 不入 Git。固定 URL、许可、哈希和转换步骤保留在本文件。
