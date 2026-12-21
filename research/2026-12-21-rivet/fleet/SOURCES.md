# 统一车辆来源

三种周边车辆采用 Tevy 的固定 v1 版本，均标为 CC0 1.0。原始 GLB 只缓存
在 `.runtime/rivet/fleet/`，公开目录保留来源、转换器和哈希，不重新分发上游文件。

| 键名 | 车型 | 固定来源 |
|---|---|---|
| `van` | High-Roof Delivery Van | https://tevy.dev/models/delivery-van/v1/lod0.glb |
| `city_taxi` | City Taxi | https://tevy.dev/models/city-taxi/v1/lod0.glb |
| `yellow_taxi` | Yellow Taxi Cab | https://tevy.dev/models/yellow-taxi/v1/lod0.glb |

`decode.js`只解开 `EXT_meshopt_compression`，移除外部纹理和动画。`glbmesh.py`
应用节点层级、法线逆转置和坐标系转换，再把三角形展开为项目渲染器的 16 浮点
顶点格式。车身使用项目内的程序化湿漆、玻璃和灯具材质。此处理保留形体和可动
轮组，未保留上游贴图外观。

主角车辆继续使用项目已有的 Tevy Crew-Cab Pickup。`kit.upgrade`给两辆主角
车追加完全相同的床架、车身护杠、格栅、拖钩、尾门框、排气和五个车顶标志灯。
新增件位于原灯组和车轮之外，未改变原车顶点、轮心、离地高度和物理时间轴。
