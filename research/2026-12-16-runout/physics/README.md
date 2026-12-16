# V13 三车连续运动与翻滚物理

本目录给渲染、结构破坏和声音模块提供同一个 **120 Hz、2150 格、17.9167 秒**的世界状态。世界轴与车辆局部轴均为 `+x` 车右、`+y` 前、`+z` 上；车辆顺序固定为 `black / yellow / blue`。`rot` 是局部坐标到世界坐标的列向量旋转矩阵。

## 实跑结论

- 前 6.575 秒沿用 V12 的 2400 Hz 双车轮胎—车身侧向接触解，并在 120 Hz 网格输出；之后黑车切换到同一世界坐标中的 6 自由度刚体、四轮悬挂、轮胎接触、坡鼻/竖面接触、八点车壳—地面接触。
- **9.2646 秒**黑车左前轮接触黄墩坡鼻，**9.4271 秒**底缘局部擦地，**10.1000 秒**在大倾角下发生真正侧落，**10.7771 秒**车顶首次接地，累计滚转峰值 **192.54°**，**13.5167 秒**速度降到 0.8 m/s 以下，结尾速度 **0.0120 m/s**。
- 黄车从 `y=169 m` 开始走独立右侧匝道，到 `y=231.58 m` 时中心已到 `x=9.25 m`，结尾中心 `x=16.90 m`；蓝车保持 `x=1.65→1.95 m`，未越过 `x=2.1 m`。黑车倒扣停在 `x=-4.44 m, y=269.81 m`。
- 姿态由刚体角动量、接触力矩、重力和转动惯量逐子步积分并作旋转矩阵正交化；没有欧拉角关键帧或翻滚姿态插值。

这轮回答的是“侧挤—分流—爬墩—单次翻滚—倒扣滑停能否在统一时间轴和场景中连续求解”。答案为是。这里没有完成真实有限元车身塑性变形；结构代理应使用逐帧接触冲量驱动车笼破坏。跨模板待验证。

## 运行

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  .runtime/splats/env/bin/python research/2026-12-16-runout/physics/solve.py
.runtime/splats/env/bin/python research/2026-12-16-runout/physics/validate.py
```

积分为单进程、内部 2400 Hz，每 20 子步采样一次。`solve.py` 会覆盖下列生成物。

## 数据接口

- `motion.npz`
  - `pos[F,3,3]`, `rot[F,3,3,3]`, `lin_vel`, `ang_vel`
  - `wheel_centres[F,3,4,3]`, `wheel_compression`, `wheel_phase`, `steering`
  - `contact_impulse/contact_force/contact_point/contact_normal/contact_kind`
  - `barrier_impulse/barrier_force`, `body_ground_impulse/body_ground_force`, `scrape_impulse/scrape_force`
  - `vehicle_contact_impulse/vehicle_contact_force`：前段黑黄车侧挤的逐格通道
- `events.json`：`yellow_side / split / barrier_left_front / bottom_edge_touch / ground_side / slide / roof_impact / rest`；底缘初擦和大倾角侧落分开记录，避免把刚起坡误报成侧翻落地。
- `road.json`：道路、右分流中心线、黄墩坡和碰撞种类字典。黄墩实体墙在 `y=234.5 m` 终止，并于 `y=236.5 m` 视觉收尾；倒扣滑停区必须保持净空，不能把无限长墙穿过最终黑车。
- `summary.json`：关键数值与 `motion.npz` 的 SHA-256。

`contact_kind` 固定为：1 轮胎/路面支撑，2 黄墩坡，3 黄墩竖面，4 车身侧面/地面，5 车顶/地面，6 车辆/车辆。`contact_impulse` 是当前 120 Hz 格内累计冲量，不是从片头累计量；各 `*_force` 是该格平均力，通用 `contact_force` 是该格峰值接触力。

## 已知边界

- 黄车和蓝车在分流后是驾驶器闭环轨迹，不参与后段黑车的刚体碰撞；三车仍共享同一世界、采样时钟和道路几何。
- 车身接触使用刚性车壳八点代理，能给出可信翻滚和滑停载荷，但不能替代可破坏网格或有限元求解。
- 轮胎压缩上限达到 0.20 m，代表撞坡瞬间悬挂/胎侧合成行程；渲染应把 `wheel_compression` 分配给轮胎形变与悬挂，不应把轮心向地面压入。
