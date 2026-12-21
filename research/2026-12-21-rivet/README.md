# 《双索 · 河口》五分钟重拍

**更新**　[同车型新版与验收报告](taurus/README.md)使用一份 Taurus 模型提供内外车身和轮组。下文记录首版，保留旧片供前后对照。

[完整观看版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-rivet/outputs/rivet.mp4) · [原生 120 帧全片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-rivet/outputs/rivet-120.mp4) · [五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-rivet/outputs/slow.mp4) · [碰撞母片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-rivet/outputs/impact-120.mp4)

**实拍验收未通过。** 全片从同一条 300 秒车辆时间线重新渲染。碰撞动作可以在一个镜头内看完，但仍能看出数字制作。警车倒扣时车门轮廓保留过多，远处店面和高架立柱重复，牵引钢索在远景不够醒目。和用户样片相比，中段人物动机缺失，单辆警车追逐与连续多车围堵的压力有明显差距。

## 观看顺序和验收

- [剧情与镜头表](story/README.md)涵盖全片 97 镜。取消原先不同批次的剧情片拼接，跟随一对黄蓝皮卡和一辆黑白警车。没有复制前版的成片镜头。这一取舍保住车辆身份，但删去了检查站人物支线，叙事没有达标。
- 04:28.042 至 04:33.792 是 690 帧连续碰撞。04:28.642 接触、04:28.758 抬轮、04:29.075 侧翻、04:29.517 触顶、04:29.733 倒扣、04:32.667 停稳。04:37.542 双车松索，04:37.833 两索头落地。慢放只重标时间戳，静音，时长 28.75 秒。
- [正片交付校验](evidence/delivery.json)逐帧解码视频，检查所有显示时间戳和声轨。五分钟原生版是 36,000 个曝光，24 帧观看版是 7,200 帧。观看版在非碰撞段用同一快门窗口的三次曝光限制高反差重边，碰撞段每五帧选第一帧。原生版、碰撞母片和慢放对应的碰撞区间共用相同的 690 帧解码画面。分辨率为 1344 × 624。
- [各镜中帧一](evidence/coverage-1.jpg) · [二](evidence/coverage-2.jpg) · [三](evidence/coverage-3.jpg) · [四](evidence/coverage-4.jpg) · [碰撞同刻三列](evidence/roll.jpg)。三列依次是最初测试、最终物理画面和最终调色。多项同时改动，只作制作记录。
- 用户提供的本地参考 BV1W6yHzhEDa，852 × 480，670.33 秒，SHA-256 为 `2ee8658cd58c83166d0b53c8514c866254d1dd6cd57928173a866530a22a0982`。重点抽看 02:38–03:18，比较人物反应、撞击遮挡、景别及街景层次。仅供比对，未复制画面、原声或对外发布。代理复核参考抽帧及多轮同刻画面，没有真人盲评或逐帧人工验收。

## 返工与测量

1. **车辆。** 两辆主车都由项目原有 [Tevy Pickup](https://tevy.dev/models/pickup-truck) 加同一套拖架、尾门、排气、格栅与轮组产生，车色和车牌各自固定。沿用[既有轿车外形](../2026-12-18-forge/README.md)，增加[三种实物比例交通车](fleet/SOURCES.md)。初版警车的内风挡按钢材着色，附加窗框伸出车身，皮卡共用车牌。内移支架，收窄上舱，按玻璃反射重新着色，拆分号牌，再跑六卷。[左旧右新](evidence/retakes.jpg) · [动态对照](takes/retake.mp4) · [车队检查](evidence/fleet-verify.json)。
2. **实车结构。** 从 [NHTSA 车辆仿真库](https://www.nhtsa.gov/crash-simulation-vehicle-models) 取 2001 Ford Taurus，读取 65 个构件、79,881 个节点，生成 146,404 个三角形。[装配与限制](body/README.md) · [三视图](evidence/body-review.jpg)。原警车缺少对应的量产车型编号，未能确认同车型。用 937 个节点、2,620 条连接形成粗化弹塑性模型，接触驱动下节点最大位移 11.57 厘米，终帧有 464 条边的静长改变量超过 0.2%。[逐帧响应](evidence/buckle.tsv)。该值不能当作真车压溃深度。载荷单向驱动，仍欠同车实测材料、断裂和焊点解耦。玻璃用裂纹场、局部脱落和碎片粒子近似。
3. **动作。** [轨迹](evidence/trajectory.json)沿用 [Recoil](../2026-12-21-recoil/README.md) 的 480 Hz 积分、120 Hz 采样数据及 [Braid](../2026-12-21-braid/README.md) 每根 37 点钢索修正，保留 17 秒仿真窗口。前段按路形、拖点和索长构造运动，后段延续出桥速度。周边车流独立行驶，路障桶有次生运动，未实现全片多车双向碰撞。对接时发现第一个子步造成 3.62 厘米差值，原接缝单步速度 21.75 米/秒。将偏移分配到进入前一秒，重跑该卷，修后 17.401 米/秒，下一步 17.398 米/秒。碰撞之后的状态没改。
4. **摄影。** 低位固定机位、轮毂随车、俯拍和尾追交替。主镜用车速差和车顶反力激发阻尼振动，摄影机和目标点分别响应。不做全局随机抖动。[相机轨迹](evidence/camera.tsv) · [几何检查](evidence/clearance.json)。每帧取 202,913 个变形后警车顶点检查金库盒及地面，690 帧未测到侵入，最低约 1.05 毫米。[逐帧数据](evidence/clearance.tsv)。渲染器包含接触限位，不能证明力学正确。普通车流按每五帧检查一次包围盒。另对进入碰撞主镜前的所有有效时刻检查[四个主体的有向矩形](evidence/spacing.json)，最小分离轴间隙约 0.396 米。
5. **街景。** [Málaga Urban Dataset](https://w3.ual.es/~jlblanco/datasets/malaga-urban-dataset/)，Blanco-Claraco、Moreno-Dueñas 和 González-Jiménez，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。实测彩色双目重建 1,066,944 个高斯，按主镜投影 690 次。三维高斯泼溅（3D Gaussian Splatting，3DGS）高位视角有孔洞，只用作局部色光，实拍摄影板提供远处细节。受支持路线约 58.5 米，未覆盖约 7.2 公里的全片行程。没有训练完成整街可自由移机的辐射场。[受控对照](evidence/background.jpg) · [来源、转换与许可](city/README.md)。其余为程序建造和项目已有纹理，包含 [Poly Haven 城市环境](https://polyhaven.com/a/urban_street_02)、[混凝土](https://polyhaven.com/a/concrete)和 [Emulsion](../2026-12-21-emulsion/README.md) 的生成纹理。
6. **光色和声音。** 采用上一轮用 MiniMax H3 画面训练的[三帧残差网络](worker/student.py)，复用 `firm.npz` 权重，残差系数 0.68，输入不跨切点。比较[调色前](outputs/physics-120.mp4)与成片碰撞段，在 689 对相邻帧、465,915 个高置信移动图块中，估计位移差不超过 4 像素的占 96.66%，平均差 0.713 像素。[原始记录](evidence/impact-motion.tsv)。这仅衡量后处理是否带偏运动。本轮没有新调用 H3 大模型、独立 GPT-6.3-Astra 或深度学习超级采样（Deep Learning Super Sampling，DLSS）。新声轨用 48 kHz 双声道，金属和玻璃实录瞬态与[物理事件对齐](sound/timeline.json)。无对白与旁白。[音源](sound/SOURCES.md) · [声轨检查](sound/validation.json)。

## 复跑与成本

1. 准备 [车身](body/README.md)、[车队](fleet/SOURCES.md)、[城市](city/README.md)和 [Recoil 仿真缓存](../2026-12-21-recoil/README.md)。依赖 Python 3.11、NumPy、OpenCV、ModernGL、PyTorch、FFmpeg、Node.js 及支持 EGL 的显卡驱动。源包、既有模型和内部缓存不在本目录，公开树不能单独从零还原。[材质清单](evidence/assets.json)和[世界及钢索散列](evidence/trajectory.json)用于比对。
2. 以实验目录为代码根，依次运行 `stage/plates.py`、`stage/pack.py`、`fleet/prepare.py`、`body/shell.py`、`stage/structure.py`，用 `stage/contact_deformation.py` 读取警车和世界文件生成 contact.npz。再运行 `stage/route.py`、`stage/camera.py`、`stage/check.py`。按城市说明生成两套 690 帧数据并执行 `city/pack.py`。工作目录用项目内的 .runtime/rivet，材质额外需要 concrete.jpg。
3. 渲染工位以资产根为工作目录，设置 RIVET_ASSETS、GPU 与 CUDA_VISIBLE_DEVICES。执行 `python worker/buckle.py` 生成形变场，开启 BUCKLE=1。按[渲染回执](evidence/renders.json)的 name、first、end 逐卷执行 `python stage/expose.py 名称 起帧 结束帧 120`，只在 impact 卷设置 PLATE=1。随后 `python worker/finish.py 名称`。调色网络由同目录权重加载。运动校验运行 `GUIDE_PATH=outputs/impact.mp4 python worker/flow.py impact-native`。
4. 回传影片与回执，保留 impact.mp4 为 outputs/physics-120.mp4。用 `sound/build.py` 构建母带，按顺序运行 `edit/build.py`、`edit/retakes.py`、`edit/verify.py`。中间试片 [路面测试](takes/probe.mp4)、[入桥测试](takes/pilot.mp4)、[首版碰撞](takes/control.mp4)已保留，早期试片只清理了容器中的无关署名，未修改压缩画面。

使用五张当时空闲的 NVIDIA GeForce RTX 5090，其他三张已有任务。三个短测试与十四次分卷渲染均有输出，十四卷都完成后处理。初版六卷和接缝修订前的一卷被替换。短测试 1,633 次场景采样，分卷共 74,675 次，最终采用 36,000 次。各卷渲染与后处理用时合计分别为 699.90 秒和 1,487.24 秒，短测试另 17.27 秒。并发工位时间相加，不等同实际等待时间，未计数据下载、建图、审片和上传。[统计](evidence/cost.json)。新片 300 秒，按看不出三维痕迹的标准，已确认合格 0 秒。服务器、存储、网络和既有资产实付未知，无法作每秒成本比较。

用户本轮只提供目标。代理完成选材、镜头设计、代码、画面复核及返工，脚本完成轨迹生成、渲染、声音合成和文件检查。没有要求用户制作遮罩或逐镜选择，也未验证无人干预自动出片。没有新增真人评价。**跨模板待验证**。优先重开条件为可核验的同车外壳和结构装配、标定的材料失效与双向接触，以及沿实际拍摄机位覆盖的彩色多视角街区。下一次先对照无切镜的碰撞，再决定能否用于整片。
