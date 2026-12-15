# 精细低地板公交接口

`coach.py` 默认导入 Tevy 的 `Low-Floor City Bus` LOD0。源资产为 **CC0 1.0**，含 34,909 个三角形、独立四轮、车内座椅、车门、玻璃和灯组。项目增加路线屏和车牌，并将 12 米源车适配为既有交通系统使用的 10.5 米车身。程序生成版本保留为 `make_procedural()`，仅供故障对照。

## 调用

```python
from pathlib import Path
import sys

sys.path.insert(0, str(Path("skills/harbor-impact").resolve()))
import coach

bus = coach.make(paint="159A9C", name="Drive.bus")
```

- 根节点位于轮胎接地点中央，车头朝 `+Y`，`+Z` 朝上。
- 外廓目标为长 10.50 米、宽 2.50 米、高 3.15 米。
- 四个车轮空节点是根节点的直接子级。每个节点都带 `vehicle_wheel = true`、`wheel_radius = 0.49` 和 `axle_axis = local-X`。
- 材质继续使用 `vehicle_role`，供既有刹车灯和替换逻辑检索。
- 导入模块不重置场景。`make()` 只向当前集合添加一辆公交。

## 内容与限制

正式车身包含连续窗带、独立窗框、双组低地板车门、扶手、车内座椅与栏杆、仪表台、灯组、后视镜、轮胎、轮毂和车顶设备。它是通用专业模型，未声称具备原厂 CAD 精度。当前接口保留完整层级用于车轮旋转，碰撞变形应在副本上应用，不应改写母资产。

## 获取与转换

源文件与许可元数据来自 `https://tevy.dev/models/city-bus/v1/lod0.glb`。源文件 SHA-256 为 `179db489f1b35c6413f08a676385f86d37478ae4089f204ece1c3fbfd009841c`。Blender 4.5 的 glTF 导入器不能直接读取源文件的 Meshopt 与 KTX2 扩展，正式本地输入为 `.runtime/impact/coach-city-bus-import.glb`。转换命令如下。

```sh
npx --yes @gltf-transform/cli@4.5.1 copy \
  .runtime/impact/coach-city-bus.glb \
  .runtime/impact/coach-city-bus-plain.glb

PATH="$PWD/.runtime/impact/motors-ktx-tools/usr/local/bin:$PATH" \
  npx --yes @gltf-transform/cli@4.5.1 ktxdecompress \
  .runtime/impact/coach-city-bus-plain.glb \
  .runtime/impact/coach-city-bus-import.glb
```

独立预览与检查命令如下。

```sh
.runtime/gl/bin/python skills/harbor-impact/coach-preview.py
```

输出四张 720×480 预览图、压缩 Blender 工程和 JSON 检查记录。预览用于资产接口和造型复核，不代表成片碰撞验收。
