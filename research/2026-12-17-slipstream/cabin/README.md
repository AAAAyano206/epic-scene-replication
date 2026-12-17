> 以下为基础座舱资产记录。第十六版改用[五组关节权重和翻转重力响应](../occupant/README.md)，以[最终顶衬检查](../evidence/headroom.json)为准。

# V15 黑色 SUV 座舱与驾驶员

本目录提供可直接接入主渲染器的座舱包。黑车采用左座左舵（车辆本地 `x < 0`），灰发成年男性面向车辆 `+Y`，副驾为空。座舱包含驾驶/副驾驶座椅、侧翼和缝线、头枕、三点式安全带、仪表台、中控、换挡机构、方向盘、转向柱、踏板、门卡和脚舱。

## 实际使用的在线资产与授权

- 资产：Innerscene，`Male Base Mesh - 3D Person Rigged A-Pose`
- 来源页：<https://www.innerscene.com/tools/library/3d-parts/male-base-mesh-3d-person-rigged-a-pose-380e6d89>
- 官方下载接口：<https://www.innerscene.com/api/library/male-base-mesh-3d-person-rigged-a-pose-380e6d89/download>
- 本地文件：`male-base.glb`
- SHA-256：`86c7cdfa989924b45e2e5110c131a4a4e6251ceb4e71246be68e468f3a32ca86`
- 授权：来源页明确标记 **CC0 1.0 / public domain**，说明模型改编自 MakeHuman 的 CC0 资产，并明确允许商业使用、修改及再分发；访问并复核于 2026-12-16。

本轮没有把原始纹理带入成片；服装、肤色、灰发和鞋面均由构建脚本重新分区赋色。曾下载比较过一个不带合适骨骼的静态候选，未被使用且已从目录删除。最终包只保留上述一个已用、可再分发的 CC0 外部资产。

## 接口

```python
from interior import build
parts = build(root)
```

`build(root)` 返回若干 `(mesh, transforms)`：

- `mesh` 是车辆本地坐标、`float32`、`N×10` 的展开三角形，列为 `[xyz normal RGB tag]`；
- 固定座舱 `transforms=None`，由主渲染器继承黑车变换；
- 驾驶员的 `transforms` 为 `(2150, 4, 4)`，120 fps，相对车身；如果最终 `physics/motion.npz` 存在，会用 NumPy 从该文件重新计算，避免引用旧运动；
- 标签：`40` 内饰哑光，`41` 人物，`42` 金属，`43` 自发光。

最终运行只依赖 NumPy。`build_asset.py` 是离线资产构建器，需要 Blender Python；本轮使用项目 `.runtime/gl/bin/python` 中的 Blender 4.5.3 LTS 模块。

## 本轮实测

最终运动输入 SHA-256 为 `c59fd27a1c58724b938116027f0be6cbe1088d605b31db96d9cc67e2473b4ae8`。`validation.json` 记录完整可机读结果，关键值如下：

- 锁定渲染包 `cabin.npz` SHA-256：`d4331bdbd8165fa75b2b21bcb9e9ec61f6707586dc55132f69c2523db58deb72`；

- 总计 **121,592 三角形**，小于 160,000 预算；驾驶员源身体为 107,024 三角形；
- 两侧门卡上沿为 **1.06 m**，`z ≥ 1.20 m` 的左右窗孔无门板三角形；
- 脚舱地板最低 **0.365 m**，驾驶员和鞋随 2,150 帧运动的最低点 **0.3993 m**；
- 最坏门框内缩 **0.08392 m** 后，驾驶员与左窗内缘仍有 **0.0917 m** 横向余量；
- 以 256 个真实头冠点绑定同一车顶形变笼逐帧复核，最小顶衬净空为 **0.07895 m**，发生在 sample 2149；
- 乘员相对车身最大平移 **0.01986 m**；三轴合成最大姿态角 **3.818°**，响应保持克制；
- 驾驶员始终在左侧，跨中线余量 **0.1407 m**，副驾没有人物网格。

该响应是影视级受约束乘员运动，不是人体有限元、Anthropomorphic Test Device（拟人碰撞假人，ATD）伤害或生存空间结论。固定内饰没有假装做软材料或车内结构碰撞求解；车顶变形净空检查使用的是主物理笼的逐帧位移。

## 材质建议

RGB 已按显示色保存，没有预先整体压黑。建议主渲染器按标签应用：

- `40`：金属度 `0.0–0.05`，粗糙度 `0.42–0.68`；皮革可叠加低幅法线，仪表台保持宽高光；
- `41`：金属度 `0`；皮肤粗糙度约 `0.48`、服装约 `0.58`、灰发约 `0.62`。若有次表面散射，仅对肤色范围启用；
- `42`：金属度 `0.75–0.92`，粗糙度 `0.22–0.38`；
- `43`：保留输入 RGB，并加低强度自发光，不要把屏幕和扣具当作主要照明。

## 重建与验证

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  .runtime/gl/bin/python research/2026-12-16-keel/cabin/build_asset.py

OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python3 -m unittest research/2026-12-16-keel/cabin/test_interior.py -v
```

`preview.png` 是前挡风检查，确认左座、空副驾和眼部可见；`preview-side.png` 是驾驶侧窗检查，确认人物面向车头、身体贴合座椅、手指收拢握轮及窗孔不被门卡遮挡。

## 合入影片后的修订

以上为独立座舱资产。电影中由 [controls.py](../scene/controls.py) 移除重复舵盘，将一个左舵轮心定在局部米制坐标 (-0.470, 0.347, 1.141)，并让手与方向盘同转。[握持复核](../evidence/grip.json)的左右手最短采样间隙由 19.566 和 31.171 毫米收至约 0.3 毫米。该测量用于发现明显离手，不能排除指间穿插。副驾驶为空。[驾驶舱短片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-keel/outputs/seat.mp4)与[翻滚剖视](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-keel/outputs/frame.mp4)是独立复核机位，正片保持外景长镜头。
