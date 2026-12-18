# 终弯局部塑性压溃耦合试验

本轮只回答一个问题：不整体缩小警车碰撞盒、不写车体姿态，只让真实接触到的局部结构发生塑性行程和吸能，能否同时保留 56 至 59 秒的两次金库直接撞击、两次翻覆、双车道路出口与 64 秒滑停？停止条件为任一直接撞击消失、任一目标车倾角小于 90 度、牵引车与金库重新接触、出口越界、没有局部塑性区实际屈服，或结果不是从零秒连续求解。

## 结论

**是，但只在局部碰撞块代理的定义下通过，不等于有限元车身仿真。**

完整 0 至 64 秒 MuJoCo 4.2.0 求解保留两次直接撞击。警 8 在 56.5333 秒被撞，警 9 在 58.9042 秒被撞；最大倾角为 115.006 度和 180 度，两车在 64 秒均静止。51 秒以后牵引车与金库没有接触，出口仍在道路范围内。权威汇总见 `validation.json`，局部耦合检查、刚体动作门和下游结构缓存门均通过。

本轮还发现此前“金库撞警车车身”的描述不准确。原生直接接触对实际是：

- `skid3` 撞 `police8_trip_0`
- `skid0` 撞 `police9_trip_2`

也就是金库底部滑靴先命中外侧轮胎／轮拱悬架探针，而不是先撞车门或翼子板。最初建立的 32 个车门、前后围和侧围塑性分块没有收到任何原生接触，因此行程全部为零。最终版本保留这些未激活分块作为否定证据，只把两个真实命中的轮位设为局部塑性区。它们各自向车体内侧移动，另一侧轮位和整车碰撞盒保持不变。

## 输入

- 冻结刚体对照：`.runtime/harbor/dynamics/pickup-final-turn-wide-rejoin/pack/full-remapped/state.npz`
- 对照状态 SHA-256：`b0b576de3e10cca20e58e548c2e40d4b5a7c3263be08c8c8ebdf666627bd5194`
- 本轮配置：`config.json`
- 窗口：绝对时码 51 至 64 秒
- 解算：从零秒连续运行到 64 秒，240 Hz 子步，120 Hz 输出
- 两台牵引车仍使用上一批最终实测尺寸、质量、质心和拖点
- 未使用原片、参考视频、远端工位、生成模型或人工关键帧

## 塑性模型

目标警车外壳被分为局部侧围、前后围、上部侧板、刚性内核与四个轮位压溃区。每个局部几何体携带五个参数：移动轴、向内方向、初始中心、最大塑性行程和等效塑性阻力。只有该几何体实际出现在 MuJoCo 接触对中，且单步冲量超过 1,200 牛秒，才会计算局部行程。

本轮使用的吸能近似为：

```text
E = (J² - Jy²) / (2 meff)
dx = min(剩余行程, E / Fplastic)
```

其中屈服冲量 `Jy=1,200 N·s`，等效质量 `meff=1,350 kg`。真实命中的两个轮位最大行程均为 0.18 米，等效塑性阻力为 260 千牛。几何体在本次接触后向车体内侧移动，因此会参与下一 MuJoCo 子步的接触求解。没有给车体施加附加翻滚力，没有修改 `qpos`，也没有整体缩小上、下车身盒。

这些参数是用于验证耦合方向的工程代理值，没有材料试片、悬架台架或实车碰撞标定，不能当成特定车型的材料参数。

## 结果

| 指标 | 刚体对照 | 局部耦合 | 差值 |
| --- | ---: | ---: | ---: |
| 警 8 首次直接接触 | 56.5333 s | 56.5333 s | 0 s |
| 警 8 冲量 | 10,633.62 N·s | 10,633.62 N·s | 0 N·s |
| 警 8 最大倾角 | 114.478° | 115.006° | +0.528° |
| 警 9 首次直接接触 | 58.9042 s | 58.9042 s | 0 s |
| 警 9 冲量 | 32,745.33 N·s | 32,532.51 N·s | -212.82 N·s |
| 警 9 最大倾角 | 180° | 180° | 0° |
| 两车最终速度 | 0 / 0 m/s | 0 / 0 m/s | 0 / 0 m/s |

局部塑性结果：

| 局部区 | 塑性行程 | 行程上限 | 代理吸能 |
| --- | ---: | ---: | ---: |
| `police8_crush_wheel_0` | 0.159023 m | 0.18 m | 41.346 kJ |
| `police9_crush_wheel_2` | 0.180000 m | 0.18 m | 46.800 kJ |
| 合计 | — | — | 88.146 kJ |

56 秒以后的轨迹差异：

- 警 8 位置均方根差 0.01017 米，最大差 0.02338 米。
- 警 9 位置均方根差 0.18986 米，最大差 0.33223 米。
- 最终黄车约为 `(388.668, 636.767)`，蓝车约为 `(392.302, 644.625)`，出口车距约 8.658 米。
- 51 秒以后牵引车与金库接触数为零。

警 9 的第二个接触子步消失，总冲量降低约 0.65%，并产生 0.33 米以内的碰撞后轨迹差；这证明局部行程确实反向影响了后续刚体运动，而不只是渲染形变。警 8 的首个冲量不变，因为塑性区是在该真实接触子步结束后更新，并从下一个子步开始反馈。

## 结构缓存

按耦合状态和事件重算的下游结构缓存验证通过：

- 警 8 最大节点位移 0.26035 米，12 个构件屈服。
- 警 9 最大节点位移 0.29643 米，17 个构件屈服。
- 没有 NaN、Inf、位移越界或缓存 Schema 错误。

下游结构缓存仍是渲染结构模型。本轮真正回馈 MuJoCo 的只有两个局部碰撞区行程，不能把结构缓存本身算作双向有限元。

## 运行成本

- 提交数：1 次最终连续求解；另保留 3 次诊断运行，用于确认车门分块未被接触及定位真实接触几何体。
- 成功数：最终求解 1 次，验证通过 1 次。
- 技术失败：0。
- 内容失败：初始车门／翼子板分块方案 1 类，原因是原生接触实际命中轮胎探针。
- 付费模型调用：0。
- 远端调用：0。
- 最终 64 秒求解墙钟时间：3.52 秒。
- 最终求解最大常驻内存：248,938,496 字节，约 237.4 MiB。
- CPU 限制：所有数值库均固定为 1 线程，低于本轮最多 2 CPU 的限制。

## 产物

- 完整耦合状态：`.runtime/harbor/coupled/final/pack/full-remapped/state.npz`
- 51 至 64 秒状态：`.runtime/harbor/coupled/final/pack/segment/state.npz`
- 接触事件：`.runtime/harbor/coupled/final/pack/full-remapped/events.json`
- 局部行程与吸能：`.runtime/harbor/coupled/final/source/coupled.json`
- 重算结构缓存：`.runtime/harbor/coupled/final/structure-cache.npz`
- 动作验证：`action-validation.json`
- 刚体对照：`comparison.json`
- 总验证：`validation.json`

关键 SHA-256：

- 耦合状态：`5c7f5ab7bf6d79fc9df618636dedbfdb70be55be4ab78a14e1f1d057c2e8caf7`
- 耦合事件：`d700c70b4d26204dec2772b563d80d6dc3a78dad6d17a40b422064c600608dd9`
- `coupled.json`：`13254770ea66b72265dc70a7d3bcbcb291c129042889f24410a5a9a0b983dce1`
- 结构缓存：`63ee12488e33f743f9202d085c304828e841a3b595bf8cedeb4f0ba991b86613`

## 复跑

在仓库根目录运行：

```bash
set -eu
P=.runtime/twindynamics/venv311/bin/python
C=research/2026-12-18-harbor/coupled
D=research/2026-12-18-harbor/dynamics
K=research/2026-12-17-switchyard
W=.runtime/harbor/coupled/final

OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 \
PYTHONPATH="$K/stunt:$K/physics" \
  "$P" "$C/coupled_solver.py" "$W/src" "$W/coupled.so"

OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 \
PYTHONPATH="$C:$D:$K/stunt:$K/physics" \
  "$P" "$C/run.py" "$W/coupled.so" "$C/config.json" "$W/source"

"$P" "$D/build.py" "$W/source" "$W/pack" \
  --allow-unlocked-source --start 51 --end 64

OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 \
  "$P" "$C/compare.py" \
  .runtime/harbor/dynamics/pickup-final-turn-wide-rejoin/pack/full-remapped \
  "$W/pack/full-remapped" "$W/source/coupled.json" "$C/comparison.json"
```

调试真实接触对时可给 `coupled_solver.py` 增加 `--trace-contacts`。最终无调试构建默认不向标准错误输出接触日志。

## 限制与下一步

这次结果证明“局部接触区塑性行程可以与现有双撞刚体解耦合，并保住动作连续性”，没有证明真实车型结构破坏。后续如果进入生产，应使用同车型的轮胎、控制臂、转向节、副车架和轮拱材料数据标定行程与力曲线，并把单段等效阻力改成分段屈服、压实和回弹模型。真实车门和车顶压溃仍要由会实际收到接触的车身结构模型解决，不能因为本轮轮位代理通过就声称整车钣金仿真通过。
