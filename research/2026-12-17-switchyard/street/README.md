# 十字街区静态布景

`street.py` 建立五纵五横的连续城市街区。道路中心线 X 为 0、170、340、510、680 米，Y 为 0、150、300、470、640 米。主路线从南侧沿 X=0 北上，在三个路口连续右、左、右转。道路半宽 14 米，建筑正面距道路中心线至少 19 米。关键转角的前排建筑额外退让，供车辆分绕和摄影机观察完整动作。

模块只生成静态布景。移动的主车、警车、金库、钢索和可破坏设施由各自模块生成。沿线停车与行人避开关键路口及 `reserved_zones`。`parked_car_placements()` 返回供 `fleet.make` 使用的真实轿车位姿，默认约四个槽位取一个，可用 `SWITCHYARD_PARKING_STRIDE` 调密度。主路线在远离转弯的位置保留稀疏路边车，最终占用检查不允许时可设置 `SWITCHYARD_ROUTE_PARKING=0`。建筑、玻璃、店面、车道线、修补路面、信号灯、树木、街灯、停车和次要道路管线按材质合批，以减少 Cycles 场景开销。调用接口为 `street.build()`，集合名为 `SWITCHYARD_CITY_STATIC`。远端若采用不同目录，可用 `SWITCHYARD_LEGACY_STREET` 指向上一轮的 `street.py`，同时取得其已发布素材。

路面和立面贴图、树木复用上一轮已发布的素材库。`asphalt_01`、`concrete_tile_facade`、`stone_brick_wall_001` 和 `tree_small_02` 来自 [Poly Haven](https://polyhaven.com/)，按 CC0 使用。新街区布局、建筑组合、道路标记、停车与家具由本项目程序化生成。这里不含参考影片、截图或声音。
