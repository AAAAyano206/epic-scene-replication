# 第三方素材与工具来源

这里汇总场景工程、素材原件、转换件和演示片使用的外部资源。各项保留各自许可，商标和品牌标识需单独核实。实验记录中保留了版本、校验值与处理过程。

## 车辆

- [Car Concept](https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/CarConcept) 来自 Unity Fan 的原始模型，由 Khronos Group 贡献者整理。模型文件署名 Eric Chadwick，Darmstadt Graphics Group GmbH，2024。按 [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/) 提供。场景去除部分标志、车牌和部件，重做材质与轮组动画。Khronos 与 3D Commerce 标识不在此许可内。见[模型记录](skills/harbor-city/vehicle-assets.md)和[原始声明](.runtime/harbor-vehicles/CarConcept-LICENSE.md)。
- [Toy Car](https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/ToyCar) 由 Guido Odendahl 创建，Eric Chadwick 修改材质，车辆模型按 [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) 发布。保留[原始声明](.runtime/harbor-vehicles/ToyCar-LICENSE.md)。
- [Ferrari 458 Italia](https://sketchfab.com/models/57bf6cc56931426e87494f554df1dab6) 署名 vicent091036，使用 [Three.js 发布的模型](https://github.com/mrdoob/three.js/blob/dev/examples/models/gltf/ferrari.glb)。[Three.js 许可记录](https://github.com/mrdoob/three.js/issues/23089)标为 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。保留来源模型及转换件，镜头重做玻璃、车漆、轮组和驾驶舱。原始页面与品牌使用范围未单独核实，详见[车辆实验](research/2026-12-15-tracking/README.md)。
- [Tevy](https://tevy.dev/) 的 SUV、Family Sedan、City Bus、Muscle Car 和 Supercar 模型文件标注 CC0 1.0。工程包含解码、分件、材质、灯光和碰撞调整。[车型来源与转换方法](skills/harbor-impact/motors-sources.md)
- Neel Gajera 的 [Beta Splatting Showcase](https://huggingface.co/neelgajera09/beta-splatting-showcase-models) 车辆扫描按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 提供。模型包括 Chevy Colorado、Toyota Camry 与 Dodge Durango。场景调整尺寸、姿态、轮组、底盘、形变和光照，另有浏览器展示版本。[模型卡](.runtime/splats/scan-card.md)和[改动记录](research/2026-12-14-vehicle-splats/README.md)

## 街区、光照与声音

- 地图数据 © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)，原始数据库与相应衍生数据库采用 [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/)。[原始查询与范围](research/2026-12-14-harbor-city/logs/geo-source.json)和[地图数据](.runtime/harbor-map/)可供核对。工程使用局部投影、旋转和街区裁剪。
- 场景使用 [Poly Haven](https://polyhaven.com/license) 的 CC0 环境光和表面材质。参考[港城](research/2026-12-14-harbor-city/logs/materials.json)、[街道](research/2026-12-14-harbor-aftershock/README.md)与[夜间弯道](research/2026-12-15-night-run/README.md)。
- 车辆声音来自 Beetlemuse 的 [Car Go Fast!](https://freesound.org/people/Beetlemuse/sounds/678961/) 和 squareal 的 [Car Crash](https://freesound.org/people/squareal/sounds/237375/)，按原记录标为 CC0。对声音做了剪辑、变速、事件对齐和混音。[原混音记录](research/2026-12-14-harbor-impact/logs/mix.json)

## 模型与开发工具

- [Depth Anything V2 Small](https://huggingface.co/depth-anything/Depth-Anything-V2-Small-hf) 与 [OpenCV Zoo YOLOX](https://github.com/opencv/opencv_zoo/tree/main/models/object_detection_yolox) 的模型文件按上游说明保留，附 [Apache License 2.0](licenses/apache-2.0.txt)。权重与配置见[深度模型](.runtime/splats/dav2/)和[车辆检测记录](skills/_shared/vehicle-visibility/SKILL.md)。
- NVIDIA 的开发套件和编程指南查阅[固定版本与实验步骤](research/2026-12-14-splat-dlss/README.md)。第三方软件环境和安装包请从上游取得。
- 四条外部参考影片只提供链接与时间码。项目自产的原速、慢放、失败样片与工程分别列在[素材清单](assets/manifest.md)中。

## 《潮汐线》与《破浪》

《潮汐线》采用原创画面和对白。九项[实车及环境参考](research/2026-12-15-redline/assets/manifest.json)只作目视研究，原图和外部影片均未放入本次归档。音轨采用[管弦乐采样](research/2026-12-15-redline/audio/SOURCES-v2.md)及[合成声线](research/2026-12-15-redline/voice/THIRD_PARTY.md)。模型权重与服务端部署不在交付范围内。

《破浪》[工程](research/2026-12-15-breakwater/optics/README.md)中使用的两辆车见[固定来源和哈希](skills/harbor-impact/motors-sources.md)，场景重做了动画、灯光、材质和局部变形。声音见[分轨说明](research/2026-12-15-breakwater/audio/README.md)。工程归档副本改用相对素材路径。

项目原创的后续修订影片和逐镜对照使用 Git LFS 分发。外部电影、参考视频与评测数据集保留来源说明，不随项目发布。
