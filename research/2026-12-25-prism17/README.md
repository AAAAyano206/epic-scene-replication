# P1 · 从实车尺寸到八个机位下的材质与部件生成

## 第十七轮 · 公开轮距能否直接装到这辆车上

**不能直接装。修正装配后保留新几何，静态真实感未通过。** [六个主视角](proof/pr17fit.jpg) · [旧版、直接变更、再修正的同位置比较](proof/pr17fit-details.jpg) · [几何失败图](proof/pr17.jpg) · [打乱顺序看原版和直接变更](proof/order17.jpg) · [顺序表](log/order17.json) · [生成清单](inventory.json)

[0°](frames/pr17fit/01.png) · [38°](frames/pr17fit/02.png) · [90°](frames/pr17fit/03.png) · [142°](frames/pr17fit/04.png) · [180°](frames/pr17fit/05.png) · [270°](frames/pr17fit/06.png) · [318°](frames/pr17fit/07.png) · [221°](frames/pr17fit/08.png)

[试验范围与否决条件](protocol.md)。从上轮 [mould 版本](../2026-12-25-braid/frames/brstamp)起步。硬顶、左舵、轮辐和车尾道具一致。按 [EVO 四驱规格](https://www.auto-data.net/en/lamborghini-huracan-evo-facelift-2019-5.2-v10-640hp-awd-ldf-35384)和[道路测试](https://jordantimes.com/news/features/lamborghini-huracan-evo-evolution-alpha-predator)调整同一套模型。[实车外壳扫描](https://www.illumaesthetic.com/products/lamborghini-huracan-evo-3d-scan-2019-2024)找到产品页，未获得可用网格。未把模型、产品页或同款照片当作同一台车的实测点云。

| 分组 | 改动和检查 | 结果 |
| --- | --- | --- |
| [原版](log/before.json) | 轴距 2632.7 毫米，前后轮距 1632 和 1646 毫米 | 轮胎与漆面相交面数为零 |
| [直接调整](log/geometry.json) | [整组刚体平移](code/geometry.py)，轴距 2620，前后轮距 1668 和 1620 毫米。刹车、胎肩、凸字、轮毂随动。车壳顶点不变 | [包围体层次结构检测](code/clearance.py)发现左前轮 40 对、右前轮 2 对[相交面](log/after.json)。两张正侧图不易察觉。否决 |
| [返工](log/ride.json) | [全车静态高度搜索](code/ride.py)每次抬高 2 毫米，轮胎和接地点不动。候选 4 毫米刚脱开。为留出建模误差，另设最小采样间隙 6 毫米 | 首个满足条件的高度增量为 12 毫米。四胎对 9247 个漆面多边形[相交数均为零](log/clearance.json)。最窄顶点采样间隙 7.87 毫米。未验证悬挂行程、轮拱内衬或转向极限 |

模型审片时，侧面轮拱留白增加，轮子没有悬空。左右盘面钻孔仍像统一模板，辐条偏灰。正前挡发灰，两个斜角大块亮天空盖住座椅，正后下沿太黑。车身姿态改动只对当前静态装配有效。保留这版供光学对照，未获用户验收。

## 运行和来源

- 本地 DeepSeek Harness 的三个页面会话分工编写轮组、玻璃与神经采样的初稿。Codex 负责执行、改错、间隙搜索、拟合、看图和取舍。不是无人值守训练。没有新增人工标注工单。用户未额外提供资产。
- 原始网格为 Galaxy Car Showroom 的 [2019 Huracán EVO](https://skfb.ly/pBZKS)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，改动轮组、座舱、牌照、材质与静态高度。机场使用 [Poly Haven 16K](https://polyhaven.com/a/hanger_exterior_cloudy)（CC0）。[上游文件、许可和摘要](../2026-12-25-parallax/README.md)。[黑色硬顶同款相册](https://www.flickr.com/photos/79753790%40N07/albums/72157710730616407)取 26 张不同文件作观测，[编号、尺寸、哈希](log/photos.json)。外部照片和模型没有再分发。无原片、时码和音频。
- 运行目录按[第十一轮](../2026-12-25-braid/README.md)准备，合并各轮 code 和配置，使用 [rig17.py](code/rig17.py) 替代 rig6.py。Blender 4.5.3 Cycles CUDA，2048×1152，50 毫米，世界方位 −18°，曝光 +0.45，采样种子 42。正面 640 采样，其余 320。PRISM_GROUP 依次 geometry、ride。每张图旁有矩阵、采样数与秒数，使用上游 [buffers.py](../2026-12-25-helios/code/buffers.py) 导出深度、物体和材质图，[pack.py](code/pack.py) 生成缩略图与校验清单。原始 PNG 未经修图。
- 正式几何两组各 8/8。前置拼写错误两次、漆面材质判定错误两次，在渲染前终止并更正，诊断两次成功。另存提前并行试光的 [uncleared](proof/uncleared.jpg)，它仍有前轮穿插。试光与探针放在 checks，正式对照后续单列。GPU 锁忙未进入程序的不计为渲染。当前只做静帧，合格视频 0 秒。跨模板待验证。下一次几何重开条件是同车点云或带标尺的多机位实拍。
