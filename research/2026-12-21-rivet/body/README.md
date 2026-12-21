# 真实车身结构数据接入

本组件从美国国家公路交通安全管理局（NHTSA）公开的 2001 Ford Taurus 详细有限元模型中读取车顶加强件、A/B/C 柱、门槛、车门防撞梁和一层夹层玻璃。来源模型由 George Washington University National Crash Analysis Center（NCAC）开发和验证。项目保留来源与原始散列，不在公开仓库重新分发 101 MB 的 LS-DYNA 文件。

- 官方入口为 <https://www.nhtsa.gov/crash-simulation-vehicle-models>。
- 本轮下载地址记录在 `shell.py`。原始 `TaurusBL.tar.gz` 的 SHA-256 为 `df116e5980b929b0e491b639020cb478d64ffd2c1f96bd7c1e3317e0fc1f3785`。
- 官方模型长度单位为毫米。`shell.py` 将 Taurus 的纵、横、高轴映射到项目车辆局部坐标，再把结构缩入既有可见车壳。
- `apply(mesh, world)` 输入和输出均为项目既有的 16 浮点顶点布局。附加结构读取原有四通道安全舱形变，但不改车辆刚体轨迹、车轮轨迹、接触时刻或 120 赫兹时间轴。

## 接口

```python
from shell import apply
police_mesh = apply(police_mesh, world)
```

首次运行前，下载并解包官方归档，使关键字文件位于 `.runtime/rivet/body/TaurusBL/TaurusD_BL_V4d.key`。也可以通过 `RIVET_TAURUS_KEY` 指定文件。运行以下命令解析并缓存结构。

```bash
python research/2026-12-21-rivet/body/shell.py \
  --audit research/2026-12-21-rivet/evidence/body.json
```

## 适用边界

项目中的警车没有品牌和精确车型来源，因此 Taurus 是公开、可追溯的中型四门轿车结构代理，不能写成同车型数字孪生。导入层提供真实车辆的构件拓扑和相对位置。碰撞响应仍由项目降阶安全舱状态驱动，没有运行完整 LS-DYNA 材料失效、焊点断裂和接触求解。玻璃层能随门框和顶梁变形，碎粒飞散仍由项目现有的解析碎片系统生成。

NHTSA 提醒这些模型只针对特定碰撞条件验证。NCAC 的发布说明希望使用者报告发现的问题和改进，并在研究成果中保留开发单位说明。

## 正片装配修订

以上是未装配缓存的部件统计。试拍发现警车窗框外露，原始内层风挡遮住玻璃。正片由 [project.py](../stage/project.py) 在车内收窄并降低上舱，将纵向尺寸调整为原拟合的 76%，同时内移 [steel.py](../stage/steel.py) 的窗沿和残片。内层风挡按玻璃着色。[对照](../evidence/retakes.jpg)中保留修订前后图像。

[buckle.py](../worker/buckle.py) 从拟合缓存的钢结构三角形提取邻接关系，按 10 厘米分箱，把位移场施加给装配后的车壳和附加结构。粗网格与二次收窄的内层不是节点一一对应。每张曝光计算四个子步，沿用外部给定接触载荷。超过设定弹性区间后更新静长。数值为近似，未对照真车材料曲线或焊点失效试验。细部变形没有反向修改原刚体轨迹。
