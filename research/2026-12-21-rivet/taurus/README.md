# 《双索 · 河口》同车型车身版

[五分钟观看版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-rivet/outputs/taurus.mp4) · [五分钟原生 120 帧](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-rivet/outputs/taurus-120.mp4) · [五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-rivet/outputs/taurus-slow.mp4) · [左右同步对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-rivet/outputs/taurus-compare.mp4)

## 这轮验证什么

能否将同一辆实车模型的外板、内结构和轮组放进全部警车镜头，同时保住碰撞长镜头，消除数字制作痕迹？输入、故事、镜头表、世界坐标、黄色和蓝色皮卡、金库、钢索、街区、声音与[上一轮](../README.md)一致。从警车登场开始的四分钟重新生成，首分钟没有警车，保留本次河口重拍的原生画面。禁止用切镜、插帧、换车或重复前版警车影像掩盖问题。

**车型统一已实现。实拍质感未通过。** 同步对照左边是外壳加异车内构件的第一版，右边是整套 Taurus。车窗弧度、车顶、尾灯、门缝、轮圈及底部结构都变了。视觉判断仍可看出规则的灯具和反光，倒扣后保险杠、四门仍然太整齐。车顶的二次折线和金属撕裂不足，接触并没有表现为大片外板脱落。[同刻抽帧](../evidence/taurus-roll.jpg) · [早期无灯具版本](bare.jpg) · [加装后试拍](fitted.jpg) · [主镜过程](roll-check.jpg)。

## 同一型号车身与材料

- 源文件取自美国国家公路交通安全管理局（National Highway Traffic Safety Administration，NHTSA）的[车辆仿真模型库](https://www.nhtsa.gov/crash-simulation-vehicle-models)。National Crash Analysis Center 的 [2001 Ford Taurus 详细模型](https://static.nhtsa.gov/nhtsa/downloads/NRD/Research/pre-2026/TaurusBL.tar.gz)提供车身网格和材料。原始归档散列见[来源记录](../body/source.json)，原始数据没有重发。
- [提取程序](extract.py)读取 161 个有壳单元的部件，424,612 个源节点，813,305 个三角形。前后盖、车门内外板、车梁、轮拱、轮胎和轮圈、前后挡风和侧窗都来自同一份文件。为适配既有碰撞包围盒，三个坐标轴分别缩放。[灯具、后视镜、警灯和底部补件](trim.py)为另建装饰。没有复原全车内饰或乘员。对照[部件表](structure.json)逐项检查了部件、截面和材料编号。
- 例如左前门外板 1.1 毫米，屈服强度 240 兆帕，内板 1.4 毫米和 300 兆帕。车顶板 0.8 毫米和 210 兆帕。[求解器](metal.py)筛选出 121 个具有厚度和有效材料参数的钢构件。按 10 厘米单元聚合为 3,681 个节点、11,683 条连接，边刚度按弹性模量与厚度加权，试应变越过屈服应变时调整静长。每曝光四个子步。最大节点位移约 18.61 厘米，终帧 3,958 条连接的静长改变量超过 0.2%。[GPU 回执](metal.json) · [逐帧结果](metal.tsv)。
- 这是材料参数参与的降阶模型。碰撞冲量和地面反力驱动细部形变，先前求出的翻滚轨迹保持冻结。阻尼、塑性松弛和位移上限为制作参数，未做整车有限元重求解、焊点断裂或刚体双向反馈。最大位移包含侧壁及车顶，不能据此宣布车顶压溃达到实车试验精度。

## 接地、摄影与街区

第一轮装配把整车前后和上下方向不同的缩放比例也套在轮胎上。按碰撞前 72 次曝光记录，最低点高度波动 16.087 毫米。修正时以各自轮心为原点，使滚动平面等比例，重新生成所有警车镜头。复测波动 0.843 毫米，仍有 2.70 至 3.54 毫米的小间隙。检查每帧 430,902 个去重后的变形顶点，没有测出顶点进入金库包围盒或穿透地面。此结果包含渲染限位，无法证明接触力真实。[修正前](before-contact.tsv) · [修正后](clearance.tsv)。

沿用以速度变化和车顶载荷驱动的摄影机，主镜内没有切镜。碰撞段约 58.5 米的街区数据来自 [The Málaga Urban Dataset](https://w3.ual.es/~jlblanco/datasets/malaga-urban-dataset/)，Blanco-Claraco、Moreno-Dueñas 和 González-Jiménez，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。双目深度和彩色高斯经定位、裁切、投影和调色，限于远处建筑局部色光。其余路段为程序式场景。完整街区的三维高斯泼溅（3D Gaussian Splatting，3DGS）重建未达标。[实测覆盖与许可](../city/README.md)。

## 具体观感和时间码

用户提供的本地参考片 BV1W6yHzhEDa，852 × 480，670.33 秒，SHA-256 为 `2ee8658cd58c83166d0b53c8514c866254d1dd6cd57928173a866530a22a0982`。在上一轮抽查基础上，私下重看 02:42–02:57 的 32 个取样时刻。源画面和声音均未用于重生成或公开发布。

| 原片抽查时间 | 观察 | 本片复核 |
| --- | --- | --- |
| 02:42–02:45 | 低机位横掠，车轮、路沿、街边护栏在同一秒内交代速度 | 本片有固定路边机位和轮毂跟拍，缺少贴近车身瞬间破碎的街边物。 |
| 02:45–02:49 | 行人退避，司机互看，画面交代下一次选择的代价 | 本片仅通过警车接近和车距交代风险，没有驾驶舱反应。 |
| 02:49–02:54 | 金库压碎障碍，架空设备倾倒，警车进入破坏路径 | 04:28 附近只有轻质路障桶和隔离墩。粉尘、建筑与重物的连锁破坏仍不够。 |
| 02:54–02:57 | 警车翻滚时其他车辆继续通过，碰撞后仍有新的威胁 | 本片 04:28.042–04:33.792 用一镜跟随一辆警车，侧翻、触顶、滑停顺序保留。双车在 04:37.542 同时脱索。 |

[镜头和故事](../story/README.md) · [第 1 至 25 镜](coverage-1.jpg) · [26 至 50 镜](coverage-2.jpg) · [51 至 75 镜](coverage-3.jpg) · [76 至 97 镜](coverage-4.jpg)。帧号左闭右开，120 帧全片第 32,165 至 32,854 帧进入慢放。摄影机冲击受到碰撞速度变化和车顶反力驱动，不额外添加全片晃动。沿用[原混音](../sound/README.md)，两版全片有立体声，逐帧对照和慢放静音。

## 交付与复跑

- 本轮重新形成两个警车方案。试装六卷发现轮组变形，全部退回。修正六卷覆盖警车登场后的 28,800 个连续时刻。五张空闲 GeForce RTX 5090 逐卷并行，另外三张已有负载。保留[试装回执](rejected.json)、[完成回执](renders.json)、[技术验证与分项耗时](audit.json)和[全片校验](delivery.json)。模型与参数同[首版](../README.md)，使用已有 H3 训练残差网络，没有重新调用大模型或独立导演模型。没有新增文本生成提示词或抽种。车身和整段运动通过程序约束。
- [运动比较](motion.tsv)在 689 个相邻时刻检测到 467,485 个可信移动图块，调色前后估计位移之差不超过 4 像素的占 96.91%。该统计不衡量实拍感。原生母片、原速碰撞与五倍慢放逐帧解码比对，不从 24 帧插帧。
- 先完成首版缓存和声音，再运行 `taurus/extract.py`。它从本地官方关键字文件读取壳体，输出私有缓存 taurus/all.npz，公开目录只保留部件表与转换程序。工位加载 taurus/structure.json 和同名缓存，运行 `python taurus/metal.py`。如需复核试拍，设置 TAURUS=1 和 BUCKLE=1 后运行 `taurus/testcar.py` 与 `stage/clearance.py`。试装记录采用轮胎等比修正前的代码，保留了修改前的实测间隙表和渲染回执。
- 正片沿用首版渲染命令，新增 TAURUS=1，按 renders.json 中 v- 开头的六个名称及对应帧区间渲染，v-impact 单独开启 PLATE=1。首分钟直接使用 r-quay。用 `GUIDE_PATH=outputs/v-impact.mp4 python worker/flow.py v-impact-native` 生成运动表。把渲染结果与回执取回，v-impact.mp4 放入 outputs/taurus-physics.mp4，运动表存为 taurus/motion.tsv，再运行 `taurus/assemble.py` 与 `taurus/audit.py`。
- 本轮用户未额外操作。代理审片和选择，脚本执行提取、求解、渲染、音画装配和解码检查。没有真人盲评，不能据此代表观众评分。实付及机器折旧未知。按“看不出三维痕迹”统计，确认合格 0 秒。无独立留出场景，**跨模板待验证**。继续提高真实度需要让材料破坏反力参与车辆接触更新，并补全沿拍摄路径采集、相机姿态匹配的实景数据。

试装和修正合计渲染 57,600 次，十二卷均成功执行，六卷因轮胎接地问题淘汰。试装的渲染和后处理分别合计 274.86 秒与 527.52 秒，修正后分别为 275.12 秒与 602.06 秒。钢结构计算另用 7.93 秒。时间是各进程回执之和，不含素材准备、传输和评审，不能当作实付费用。

另用[独立解码程序](picture-lock.py)对原生全片对应区间、单独的碰撞母片和五倍慢放分别计算连续 690 帧原始 YUV 画面的 SHA-256，三者[散列完全一致](picture-lock.json)。FFmpeg 对编码后观看版测得综合响度 −17.0 LUFS、真峰值 −1.3 dBFS。帧和声轨校验不能替代主观审片。
