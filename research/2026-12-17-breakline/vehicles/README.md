# 同一场景车队接口

`fleet.py` 提供两类主车和一类警车。每次 `make` 返回 `Car`，调用方负责设置
`car.root.location` 和 `car.root.rotation_euler`。所有车辆共享静态网格，车漆、
红蓝警灯和车损状态独立。

```python
from vehicles import fleet

gold = fleet.make("gold", 0, with_damage=False)
police = fleet.make("police", 4)
fleet.pose(gold, travel=38.2, steer=0.18, t=2.1)
fleet.pose(police, travel=41.0, steer=-0.09, t=2.1, damage=0.65, side=0)
```

`with_damage=False` 跳过本模块的视觉形态键，供统一碰撞求解器接管车身结构；
此时 `pose` 仍可照常调用，`damage` 不会生成或修改形态键。

`travel` 是累计行驶距离，用于车轮相位。前轮转角上限为 0.62 弧度，正值向车身
左侧转。`damage` 取 0–1，同一方向只增不减，保证撞击后损伤持续。`side` 的
`-1 / 0 / +1` 分别表示左侧、前部、右侧。车辆坐标为 +X 向右、+Y 向前、+Z
向上，单位为米。源 GLB 路径和许可见 [SOURCES.md](SOURCES.md)。

黄、蓝主车使用同一高精度 G63 静态网格，通过链接数据减小多车内存。前轮转向
绕 +Z，车辆沿 +Y 前进时车轮绕 -X 自转。驾驶员固定在左座，玻璃保持可透视，
车牌、灯具和驾驶员均随车辆根节点运动。警车使用独立轿车网格和大面积黑白分色，
红蓝灯按 `t` 交替。`test_fleet.py` 会验证尺寸、接地、轮轴正负、驾驶员车顶间隙、
源模板隐藏和克隆引用隔离，并输出四张晴天低分辨率检查图。

G63 的许可为 **CC BY-NC-SA 4.0**，只用于本次非商业研究，衍生发布必须保留
署名、非商业和相同方式共享条件，详见 [ATTRIBUTION.md](ATTRIBUTION.md)。
