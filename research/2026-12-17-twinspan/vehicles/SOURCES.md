# 车辆资产来源

| 用途 | 来源与许可 | 提交文件 SHA-256 | 规模 |
| --- | --- | --- | ---: |
| 黄、蓝性能越野车 | Ddiaz Design 的 [2025 G63](https://sketchfab.com/3d-models/2025-mercedes-benz-g-class-amg-g-63-f583b5bfc17346c08573dc4f1edebefe)，[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) | `01f76d3c94eaf1c2c30dec183ce33c6ba21eb8096d552b3ece58265a2f8195f4` | 5,802,272 字节 |
| 黑白警车 | [Tevy Motors Family Sedan LOD0](https://tevy.dev/models/family-sedan/v1/lod0.glb)，[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | `8e1980cd33a60310f8511aee6bd774c08e7f338989e0c161c3541a3d013bf35c` | 149,996 三角面 |

G63 文件自身的 `asset.extras` 包含作者、原始页面和许可元数据，本目录按原字节
归档为 `assets/g63.glb`，完整署名与运行时修改见 [ATTRIBUTION.md](ATTRIBUTION.md)。
也可用 `TWINSPAN_G63_SOURCE` 指向同一文件的绝对路径。

Tevy 原始文件 SHA-256 为
`0f5f333d67d76db1d4d39d3e19a21313206a32b81573691d378fb5698cfb7671`，使用
`EXT_meshopt_compression` 和 `KHR_texture_basisu`。`assets/sedan.glb` 是项目既有
导入兼容转换件，只解码网格和纹理，不改变许可；也可用
`TWINSPAN_SEDAN_SOURCE` 指定路径。

主车运行时缩放到 5.20 × 2.10 × 2.04 米。警车缩放到 5.05 × 1.98 米，并由
程序添加黑白门板、警牌、推杠和红蓝警灯。当前压溃是镜头级视觉代理形变，没有
制造商材料、焊点或碰撞试验参数，不能用于工程碰撞分析。
