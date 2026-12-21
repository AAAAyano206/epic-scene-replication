# 车顶压溃与翻滚的降阶双向接触

本实验在 Grit 已接受的 120 Hz、13 体轨迹上，只修改两辆事故警车。它从基线质心和翻滚角加速度恢复地面法向力与接触力矩，把载荷分配到左右车顶纵向承载路径，再通过双线性弹塑性压溃得到永久缩短。缩短量同时进入 225 节点材料壳和车身支承高度，滚转差通过带惯性的二阶响应反馈到刚体姿态。

水平路线、金库两次接触时刻、拖车和金库运动保持冻结。输出 `state.npz` 保留原状态缓存的键和形状，`strain.npz` 保留 Forge 材料壳接口。Blender 可直接用新状态驱动车身根节点，并用新材料缓存驱动外板、门框和玻璃周边。

这不是同车型标定的整车有限元模型。左右车顶纵梁用降阶双线性承载路径表示，地面反力从接受轨迹反算，轮胎和悬挂没有重新求解。它能检验“压溃改变支承高度，支承高度改变翻滚姿态”的画面级耦合，不能用于乘员伤害或车辆安全判断。

`build_v2.py` 在每个 120 Hz 样本内运行四个子步。每个子步用更新后的车身高度、滚转角、左右纵梁总压缩和压缩速率重新计算接触力，再推进不可逆塑性缩短，把左右接触力相对基线的差值反馈给车身竖向和滚转惯性。`history.npz` 保留左右总压缩、塑性压缩、反力和刚体修正，可直接做无反馈消融。

第一版闭环曾把倒扣姿态下的广义滚转力符号写反，形成正反馈，车身高度发散到 362.7 米。该版已退回，数值保存在 `rejected-positive-feedback.json`。接受版按虚功关系修正符号，两个车身的最终支承高度分别下降 6.57 和 6.41 厘米，新增竖向速度峰值不超过 1.61 米/秒。

```bash
.runtime/gl/bin/python research/2026-12-21-foundry/coupling/build.py \
  --state research/2026-12-18-grit/solve/physics/state.npz \
  --strain research/2026-12-18-forge/solve/strain.npz \
  --output .runtime/foundry/coupling

.runtime/gl/bin/python research/2026-12-21-foundry/coupling/test_coupling.py

.runtime/gl/bin/python research/2026-12-21-foundry/coupling/build_v2.py \
  --state research/2026-12-18-grit/solve/physics/state.npz \
  --strain research/2026-12-18-forge/solve/strain.npz \
  --output .runtime/foundry/coupling-v2

.runtime/gl/bin/python research/2026-12-21-foundry/coupling/test_v2.py

.runtime/gl/bin/python research/2026-12-21-foundry/coupling/validate.py \
  --source-state research/2026-12-18-grit/solve/physics/state.npz \
  --source-strain research/2026-12-18-forge/solve/strain.npz \
  --coupled .runtime/foundry/coupling \
  --output research/2026-12-21-foundry/coupling/validation.json
```
