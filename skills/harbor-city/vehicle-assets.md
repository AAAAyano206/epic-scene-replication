# 车辆资产记录

## CarConcept

- 来源　Khronos Group 的 [`glTF-Sample-Assets/Models/CarConcept`](https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/CarConcept)
- 本地缓存　`.runtime/harbor-vehicles/CarConcept.glb`
- SHA-256　`c272098089d78c5cd9fd9f24ff50ee8acf8d932c55f2d55fc10adb6c8998966b`
- 许可证　Creative Commons Attribution 4.0 International。原始概念车来自公有领域模型，Khronos 的整理和改进以 CC BY 4.0 提供。许可证另存为 `.runtime/harbor-vehicles/CarConcept-LICENSE.md`。
- 使用方式　只用于 `sport` 的 `detailed=True`。导入后删除车牌、方向盘徽记及带商标名称的对象，不沿用源图片纹理。使用项目自己的无品牌物理材质，保留网格、车内和轮组结构。
- 归属　“Car Concept” model from Khronos glTF Sample Assets, original model by Unity Fan, cleanup and conversion contributors documented by Khronos Group, licensed under CC BY 4.0.

## ToyCar

- 来源　Khronos Group 的 [`glTF-Sample-Assets/Models/ToyCar`](https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/ToyCar)
- 本地缓存　`.runtime/harbor-vehicles/ToyCar.glb`
- SHA-256　`01a60862de55cd4b9f3acfab0b0def86451800f9c42467fcd61052c16cb9838c`
- 许可证　CC0-1.0。此次只用于资产候选检查，正式接口没有引用，因为它的敞篷玩具车比例不适合作为写实追逐主车。

## 原创程序车辆

`sedan`、`suv`、`bus` 以及所有 `detailed=False` 车辆由 `vehicles.py` 构建。几何、无品牌材质和轮组为本项目原创，不依赖外部网格。详细车辆用于近中景，背景车辆复用网格数据，适合大规模交通预演。
