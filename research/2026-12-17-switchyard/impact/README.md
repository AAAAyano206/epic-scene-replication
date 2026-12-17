# Switchyard 街区连锁破坏

`solve.py` 在主物理解算的同一 120 Hz 时间线上重放全部车辆和金库。路障、转角岗亭、市场货架、施工水马、钢化玻璃、候车棚和散货先保持固定，首次被车辆或已经释放的构件撞到时，按实际接触解除所在安装组。之后的飞散、翻滚、落地与二次撞击由独立 MuJoCo 刚体岛继续计算。

设施覆盖六个动作区，分别位于第一段分流、第一右转外沿、侧街市场、第二转弯施工带、北段侧街封锁和最终横甩岗亭。大块街面玻璃被拆成可独立碰撞的钢化玻璃块，避免整面窗像刚性板一样飞走。

```bash
python research/2026-12-17-switchyard/impact/solve.py \
  research/2026-12-17-switchyard/physics/state.npz
python research/2026-12-17-switchyard/impact/validate.py
```

`events.json` 为声音和摄影提供 `t`、`end`、`name`、`material`、`point`、`count`、`bay` 和 `impulse`。二次刚体层不会把反作用力写回主车轨迹，因此它适合表现可破坏街具，建筑主体倒塌仍需更高阶双向耦合。
