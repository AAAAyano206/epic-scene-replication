# 雨后城市主干道

`street.py` 为连续双车拖库镜头建立静态城市环境。主路沿 `+Y`，`+X` 向右，`Z` 向上，路面为 `Z=0`。道路从 `Y=-130` 延伸至 `Y=1830`，路缘在 `X=±16`，动态车辆应保持在 `X=±15.5` 内。

脚本不创建摄影机、灯光、天空、车辆、金库、钢索、警车、碎片或声音。主程序负责这些内容。`build()` 可重复调用，每次只替换名为 `CITY_STATIC` 的集合。

```python
from street.street import build
build()
```

场景包含六个十字路口、连续湿路、车道线、路缘、人行道、前排街区、商店橱窗、远景天际线、路灯、路口信号、行道树和街道家具。主路上没有物理隔离带和横跨车道的构件，信号灯支架全部在道路净空外。

## 素材来源

近景路面使用 Poly Haven 的 [Asphalt 01](https://polyhaven.com/a/asphalt_01) 2K 漫反射、OpenGL 法线和粗糙度贴图。作者为 Charlotte Baglioni 与 Dario Barresi。石质立面使用 [Stone Brick Wall 001](https://polyhaven.com/a/stone_brick_wall_001)，作者为 Dimitrios Savva 与 Rico Cilliers。现代街区使用 [Concrete Tile Facade](https://polyhaven.com/a/concrete_tile_facade)，作者为 Charlotte Baglioni。行道树使用 [Tree Small 02](https://polyhaven.com/a/tree_small_02) 的 1K LOD1，作者为 Rico Cilliers。四项素材均使用 CC0 许可。建筑几何、街道设施和其余材质由本项目程序生成。

上传服务器需要 `street.py` 与 `assets/` 下九张 JPG 和一份树木 `.blend`。若贴图缺失，脚本会退回程序化湿路或纯色立面材质；若树资产缺失，只跳过树木，场景仍可构建。

## 性能边界

建筑窗格和街道设施按类别合并成网格，建筑外壳也合并渲染。场景保留立面凹凸、屋顶机电、树冠和路边家具，同时避免每个窗户、路灯和树各占一个对象。脚本面向 Blender 4.5，并为远端 Cycles 渲染保留车辆和碰撞碎片资源。
