# Recoil 车辆模型导出

本目录只保存可复跑的导出脚本。生成的三角流留在本地
`.runtime/recoil/models/`，不进入公开发行包。输出采用 **X 向右、Y 向前、Z 向上**，
车辆几何中心位于原点，轮胎最低点为名义车高的负一半。`vertices` 与 `normals` 为
`float32 (N,3)`。`mat` 和 `wheel` 按展开后的顶点逐项对应，每三个连续顶点组成一个
三角形。`centers (5,3)` 的第 0 项为车体原点，第 1–4 项依次是 FL、FR、RL、RR
轮轴中心。

## 复跑

```bash
.runtime/gl/bin/python research/2026-12-21-recoil/models/export_models.py -- police
.runtime/gl/bin/python research/2026-12-21-recoil/models/export_models.py -- pickup
.runtime/gl/bin/python research/2026-12-21-recoil/models/validate_models.py
```

警车由 Switchyard 的 `fleet.make("police")` 建立，保留 Tevy 轿车的独立轮组、
黑白涂装、顶灯、前防撞架，并复用 Forge 的底盘、悬挂和传动细节。皮卡使用 Harbor
为 Blender 4.5 解码的 Tevy Crew-Cab Pickup，再复用 Forge 的货斗与轮圈细节。
黄车与蓝车共用 `pickup.npz` 几何，渲染时将材质 2 设为各自车漆。

## 来源

- 警车基础：[Tevy Motors Family Sedan LOD0](https://tevy.dev/models/family-sedan/v1/lod0.glb)，
  CC0 1.0，项目归档 SHA-256
  `8e1980cd33a60310f8511aee6bd774c08e7f338989e0c161c3541a3d013bf35c`。
- 皮卡基础：[Tevy Crew-Cab Pickup v1 LOD0](https://tevy.dev/models/pickup-truck/v1/lod0.glb)，
  CC0 1.0，SHA-256
  `aad5d59ed3c8dc914a42957f7b40d031b04d69cf33921e41c7f24b6381024d89`。
- 黑白警用套件、车辆绑定来自 Switchyard。底盘、轮圈与货斗增强为 Forge 项目原创
  程序几何。导出不包含参考影片画格、纹理或音频。

皮卡原文件使用 `EXT_meshopt_compression` 与 `KHR_texture_basisu`。本机 Blender 4.5
读取的是 `research/2026-12-18-harbor/trucks/pickup-legacy.glb`。它由 Harbor 的
`trucks/decode.js` 和 meshoptimizer 1.3.0 展开网格，几何层级、材质和轮轴不变，移除
旧 Blender 不能解码的 KTX2 贴图。完整来源和转换记录仍以 Harbor、Switchyard 和
Forge 原报告为准。

## 材质与轮组

材质编号严格沿用 Recoil 的 0–15 约定，没有新增编号。无法单独着色的内饰、标线、
黑色饰板与防撞架归入 8。卡钳与刹车盘共同归入 14。驾驶员代理未写入车辆 NPZ，避免
把皮肤或服装错误塞入车辆材质表。轮组 1–4 的所有轮胎、轮圈、刹车盘和随轮细节均
挂在对应轮轴组。固定在车身上的卡钳仍属于车体组 0。
