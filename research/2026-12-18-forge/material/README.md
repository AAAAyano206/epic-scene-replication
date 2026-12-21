# 警车局部材料壳体实验

本目录只解决一个问题。保持 Grit 已接受的 120 Hz 刚体运动、双车、金库、钢索、
两次接触时刻和最终停位不变，能否为两辆事故警车提供比 63 节点视觉笼更细的永久
压溃、门框和车顶变形场？

## 模型边界

`solve.py` 把旧结构笼投影到每车 225 个节点，并以 708 个轴向、对角和点焊连接件
计算双线性弹塑性返回映射、累积塑性应变和连接失效。节点覆盖地板、左右门槛、
门框、立柱和车顶。求解只读取 Grit 的刚体与旧结构缓存，没有改动刚体轨迹，输出
1561 帧、每秒 120 帧的局部变形场。

采用的 DP600 强度点为屈服 380 MPa、抗拉 640 MPa，位于 Tata Steel 公布的
DP600 屈服 330–430 MPa、抗拉 590–700 MPa 范围内。杨氏模量统一取 210 GPa。
DP780 与 DP980 是车门框、立柱和纵梁的通用假设值。所有板厚均为本镜头假设，
没有冒充目标警车的实测数据。点焊连接用失效应变代理，参考车身白车身常用的
基于力或材料强度的简化点焊失效方法。

资料：

- Tata Steel，CR DP600 产品机械性能：<https://products.tatasteelnederland.com/products/automotive/metallic-coated/ahss-uhss>
- Seeger 等，碰撞仿真的点焊失效模型：<https://www.dynamore.de/de/download/papers/dynamore/de/download/papers/forum05/an-investigation-on-spotweld-modeling-for-crash>
- NHTSA，公开整车碰撞有限元模型索引：<https://www.nhtsa.gov/crash-simulation-vehicle-models>

这是**单向局部壳体子结构**，不是同车型标定的整车有限元模型。它没有把壳体反力
反馈给 Grit 的刚体轨迹，也没有连续壳单元的屈曲、焊点试样标定或应变率曲线。
因此只能用于改善这个镜头的可见压溃，不能用于车辆安全或乘员伤害判断。

## 构建与接入

```bash
.runtime/gl/bin/python research/2026-12-18-forge/material/solve.py \
  --state research/2026-12-18-grit/solve/physics/state.npz \
  --structure research/2026-12-18-grit/solve/structure/structure-cache.npz \
  --output .runtime/forge/material/material-shell.npz
```

Blender 创建旧 `StructureSystem` 后，用以下包装器替换 `body`。旧驱动继续处理玻璃
碎片和松脱板件，新驱动在同一帧末尾覆盖事故车外壳的细化变形。

```python
from blender_driver import wrap
body = wrap(body, cars, state, data["names"], ".runtime/forge/material/material-shell.npz")
```

`apply()` 接受完整物理状态的绝对索引。缓存外帧会夹到端点，批量、乱序及 24/120 Hz
渲染得到一致结果。

## 本轮实测

缓存从 Grit 已验收的两个输入散列构建。刚体状态 SHA-256 为
`d0ee5af78fd9384d71a828a578fcf6cbd861da6f4458b5aeaa37a85ad834bc79`，旧结构缓存
SHA-256 为 `39fc8a2cdf08ebc0811d5cf12888af9b584e4f21e5dfeb9d7c7f8a2ee73b2b20`。
新缓存 SHA-256 为 `d43c39afea18838a31f602ad835edc51ca1232509efe1b5fe20d59a3276d0a99`。

- police8 在绝对帧 6784 开始变形，最大位移 0.241211 米，释放 4 个点焊代理连接。
- police9 在绝对帧 7064 开始变形，最大位移 0.234375 米，释放 2 个点焊代理连接。
- 两车最大等效塑性应变分别为 0.161499 与 0.171753。
- 变形前所有 120 Hz 样本严格为零，末帧仍保存永久变形。

[侧视结构检查图](shell-review.jpg)依次展示开场、第一次碰撞后、第二次碰撞后和末帧。
自动测试检查缓存尺寸、有限值、两次起始帧、位移上限、永久变形和连接释放数量。

## 第二版带符号硬化解算

`hardening.py` 是独立第二版。它没有覆盖第一版缓存或 Blender 驱动。每个 1D 轴力
单元先计算带符号弹性试应力，再以等向硬化屈服面执行返回映射。截面积来自材料板厚
与有效板带宽度，点焊代理使用 6 毫米焊核截面。点焊达到独立的 13.5% 镜头标定
应变后释放，从下一次平衡迭代开始轴力严格为零。普通板带应力受材料抗拉强度限制，
不会被误当作断开的点焊。

每个 120 Hz 样本使用材料切线近似的节点柔度矩阵做最多 64 次动态松弛。输出
`.runtime/forge/material/strain.npz` 与原 `MaterialShellDriver` 接口兼容，同时增加轴向
应力、带符号塑性应变、点焊释放帧、节点平衡修正和力残差历史。

实测保持第一次变形帧 6784 / 7064，末帧最大永久位移 0.248901 / 0.208008 米。
两车分别释放 18 / 26 个点焊代理。95% 样本的最大节点不平衡力为 1.194 / 1.443 kN，
极端样本为 8.993 / 8.605 kN。后者说明局部大折叠仍未完全达到静力平衡，渲染时
必须继续按“降阶材料壳”描述，不能升级为收敛的整车有限元结果。

`test_hardening.py` 直接执行拉伸、卸载、反向压缩循环，检查应力符号反转、累积塑性
单调性、数值有限性以及连接释放后的零内力。
