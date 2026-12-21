# 《双索·留一条路》路沿翻滚版

[五分钟正片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-foundry/outputs/foundry.mp4) · [中文字幕](outputs/foundry.zh.srt) · [碰撞五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-foundry/outputs/chase-slow.mp4) · [原速 120 帧](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-foundry/outputs/chase-120.mp4) · [碰撞原速 24 帧](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-foundry/outputs/impact-action.mp4)

[连续主镜](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-foundry/outputs/impact-master.mp4) · [连续主镜 120 帧](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-foundry/outputs/impact-120.mp4) · [连续主镜五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-foundry/outputs/impact-slow.mp4) · [固定远景](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-foundry/outputs/longview.mp4) · [路沿机位](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-foundry/outputs/curbside.mp4) · [路沿机位 120 帧](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-foundry/outputs/curbside-120.mp4) · [路沿机位五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-foundry/outputs/curbside-slow.mp4) · [同机位上旧下新](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-foundry/outputs/comparison.mp4)

**动作可读性改善，真人实拍感未通过。** 第一辆警车撞亭和第二辆警车翻滚现在都有完整的受撞过程。[主镜与正片同刻对照](evidence/edit-review.jpg)左边是原运动机位，右边是正片选择。慢放中底盘和门框仍过于规整，玻璃喷散有成团现象，低位扫过时相邻街角的橱窗和行道树过于相似。旧片段与新路口的材质和光线仍有落差。

## 这一轮的判断

同一辆警车的车顶被压低后，翻滚、回弹、滑停及下一镜的落位能否都随之变化，放在实测街区和原生 120 帧的原速与慢放中，能否达到实拍参考的可信度？[开拍条件](plan.md)与[项目验收标准](../../docs/03-实验设计与验收标准.md)。否决项包括跨镜损坏复原、撞击被切掉、车辆悬空、钢索穿过事故车、静态街景覆盖前景、慢放重复帧。保留 [Forge](../2026-12-18-forge/README.md) 的双车、双索、金库与 10 辆警车，重拍 **04:26–04:46**。其余 280 秒和声音沿用上一版。多项变量同时改变，只有取消反馈的数值实验和同一底片的底盘表面实验可单独归因。

### 机位与时钟

| 正片 | 五倍慢放 | 画面和意图 |
| --- | --- | --- |
| 04:26.00–04:31.00 | 00:00–00:25 | 连续运动机位交代分绕、两根钢索和金库转向 |
| 04:31.00–04:33.50 | 00:25–00:37.50 | 路口俯视。第一次接触在 04:31.53，保留警车偏转、撞亭、翻倒及街亭解体 |
| 04:33.50–04:38.00 | 00:37.50–01:00 | 蓝车近掠。04:33.87 第二次接触，随后连续跟住侧翻、擦地、再翻、倒扣与回弹 |
| 04:38.00–04:39.00 | 01:00–01:05 | 切回高位交代拖车脱围，没有回到碰撞前 |
| 04:39.00–04:46.00 | 另两镜，24 帧/秒 | 取解算末帧作事故车和废墟落位，后援车沿原有制动曲线停下 |

左闭右开。三个切点在世界帧 6720、7020、7560，切点两侧每个时刻只用一个机位。主镜、路沿与远景另存独立文件。原片由用户提供，BV1W6yHzhEDa，852 × 480、每秒 30 帧、约 670.34 秒，SHA-256 为 `2ee8658cd58c83166d0b53c8514c866254d1dd6cd57928173a866530a22a0982`。复看 **02:54–02:59** 中车身压向路面、底盘翻入前景、尘土和碎片遮挡及后车驶入的关系。成片沿用原创湿路街区，原片只作内部对照。

### 退回过的画面

1. 第一版警车外板材质覆盖了黑白车门，倒扣后还有独立标牌悬在车外。调整材质加载顺序，将白漆落到车门分件。变形超过阈值的车门撤下刚性文字，尚未实现随折痕扭曲的印刷标识。[退回与返修](evidence/retakes.jpg)
2. 旧主镜跟着拖车脱围，两次翻滚都会出画。第一遍改剪只补了第二次碰撞。复看发现第一次撞亭依然被遮住，补渲远景在第一处撞击前后的 240 个时刻，保留 60 个既有采样，无光流补帧。固定远景能交代全局，代价是第一次碰撞时单车在画面里较小。
3. 路沿机位暴露出过亮的底盘横梁。根据每个像素的相机深度反投到车身坐标，在底部加入有方向的泥污和擦痕。初版高频噪点太强，改为只滤除表面明暗修正里的高频噪点，保留遮挡边缘。[同刻三版](evidence/underbody.jpg)
4. 大片三角玻璃切分成长边受限的碎片，限制碎片半径至 29 毫米，落地后停止旋转。侧窗、前后窗仍用预设断裂时刻和弹道，挡风玻璃缺少夹层黏结。二次碎屑经深度测试，车顶擦地的水雾由接触力与滑速驱动。两者都不向整车反馈冲量。

## 做到了哪一层

**车身**　[Tevy Motors Family Sedan](https://tevy.dev/models/motors-family-sedan) 公开模型采用 CC0。两辆事故车沿用镜头中行驶的同一车型，每辆绑定 33 个分件，源模型 149,164 个三角面、75 个节点。门框、车顶、外板、灯具和玻璃周边受 225 节点材料壳驱动。局部褶皱附加振幅不超过 7.5 毫米。保留脱落面板的独立变换。不能当作该车型经实测标定的白车身、焊点与纵梁。[来源](body/manifest.json) · [绑定测试](body/validation.json) · [实现](body/README.md)

**压溃与翻滚**　沿用 [Grit](../2026-12-18-grit/README.md) 原来的水平方向运动和两个撞点。由基线接触反算初始载荷，左右顶梁按双线性弹塑性缩短，支承高度与滚转改变下一子步反力。每个 120 Hz 时刻内推进四次，内部 **480 Hz**。第一版把倒扣时的力矩符号写反，出现发散，已退回。[错误样本](coupling/rejected-positive-feedback.json) · [修正结果](solve/closed.json) · [取消反馈的对照](coupling/validation-v2.json)。两车最终支承高度分别降低 6.57、6.41 厘米，模型内部的支承高度误差从 58.67、57.28 毫米减到 7.00、6.83 毫米。没有实车碰撞试验标定，不代表实车误差。钢索张力、轮胎、悬架和金库冲量未与压溃一起全量重算。原轨迹中的最低点字段用于基线载荷估计，不能当作变形后的网格离地距离。

**街区**　基于 City of Helsinki 的 Helsinki 3D+ 2017 航空摄影测量和 PandaSet 019、024 两处道路观测重建三维高斯泼溅（3D Gaussian Splatting，3DGS）场。Helsinki 使用单一相似变换，另两处立面各放置一次，恢复 10,489 个旧版删去的高斯，共 1,199,004 个。来源、署名、CC BY 4.0 及数据集条款见[清单](street/manifest.json)。静态场投影后按深度和街道范围保护车辆与钢索。航空观测、两条不同街道与渲染道路不能构成同址的完整街面扫描。[重建与旧深度试算](street/README.md) · [本轮底片统计](evidence/composite.json) · [剪辑后统计](evidence/edit.json)

## 复跑与核验

本轮使用项目已有的原始资产、相机、求解缓存和合法本地副本。公开树保留程序、脱敏记录和输出，不能从空目录直接重建外部数据。运行依赖包括 Python 3、NumPy、OpenCV、FFmpeg、Blender 4.5.18 LTS、Cycles 和 OptiX。服务器使用空闲的五张 RTX 5090，生产镜头每像素 24 次采样，主镜和两个观察机位快门参数 0.76。反打关闭运动模糊。玻璃随机种子按 75031 加批次号生成，二次碎屑 872044，地面雾滴 81022，底盘纹理 51418。没有调用生成式视频模型、独立 Astra 导演或深度学习超级采样（Deep Learning Super Sampling，DLSS）。无模型提示词提交。用户提供方向、原片和服务器，当前执行代理负责摄影、对照、返工、剪辑和验收判断，脚本负责计算、渲染、合成与编码。本轮没有观众盲评或人工签收。

1. 按 [coupling](coupling/README.md) 生成第二版缓存，用 `state.npz`、`strain.npz`、`history.npz` 驱动。运行 [body](body/README.md) 的绑定测试和 [street](street/README.md) 的街区投影。世界时钟以第 6120 帧为本段起点。
2. 在项目已有的远端运行环境中用 `bash stage/units.sh <任务名>` 执行主镜八段、路沿三段、远景和两条反打。用 `bash stage/inserts.sh <任务名>` 补远景首撞的四个间隔帧，五个任务分别取 nw、ne、se、sw、end。远景新增投影用相机局部索引 600–899 中不能被 5 整除的值。收集颜色和深度，按 [renderlog.py](stage/renderlog.py) 的分组放置。只读每个任务的 SHOT、COMPLETE、FOUNDRY、FORGE BIND 与 CLEARANCE 记录。
3. 从仓库根目录按顺序运行 `bash research/2026-12-21-foundry/stage/dailies.sh`，参数依次为 native、angles、feature、check。使用配套 Python 环境另跑 `stage/renderlog.py` 和 `stage/sightlines.py`。原生慢放按每秒 24 帧展示相同的 120 帧负片，静音便于检查。正片以相邻真实采样混合模拟快门，反打每秒 24 帧。
4. [正片抽帧](evidence/feature.jpg) · [主镜](evidence/contacts.jpg) · [低机位](evidence/curbside.jpg) · [远景](evidence/longview.jpg) · [帧时钟、声音与哈希](evidence/conform.json) · [各任务记录](evidence/render.json) · [各机位深度抽查](evidence/sightlines.json)。钢索保护使用车底简化包络，并未逐个三角面测量轮胎与悬架间隙。

## 结果、成本与重开条件

- **看得到多少动作**　以车身包络和相机深度交叉抽样，首撞到切出的 236 帧中，远景里第一辆警车的包络全在画内。第二次接触到切出的 496 帧中，路沿有 446 帧的包络全在画内，近掠时有 50 帧边界超出，所有帧都有落在车身包络内的深度样本。同一时段原运动机位有 382 帧不足 10 条有效采样射线。这只是几何筛查，不能分辨遮挡物的身份。逐帧复看时，第一辆车与街亭接触的方位和第二辆车落地后的回弹都比剪辑前更清楚。
- **钢索和车损**　[连续主镜](evidence/clearance-rushes.json)的两个接触窗共 90 帧，简化包络交叠从 16 帧降为 0。修正后端点偏差为 0，额外弧长最大 18.70 厘米，原张力缓存保持不变。远景、补拍、路沿共享时刻的包络记录一致。事故车倒扣后保持损坏，刚性文字隐藏仍能看出变化。两个事故车共生成 25,566 个玻璃三角片，数量不能证明破碎符合真实材料。
- **街景**　在最终车辆深度下，未剪主镜中混合权重大于 0.015 的像素平均占 8.85%，剪辑后的 13 秒占 **5.95%**，平均混合权重为 2.04%。第 6533–6539 帧实测投影存在，但有效混合像素为 0。抽帧确认此处主要是路面和双车，底图完整。没有把这七帧记作实测街面，主镜预试与实片统计分开。近景保护阈值内没有检出渗漏。实测像素比例不能代表地理覆盖率。
- **工作量**　远端试拍 8 个任务，其中两次因材质节点链接失效而中止，修复后 6 个任务产出 54 张试片。两组各 18 张退回，最后一组用于选定参数。正式 19 个有限任务均完成，1,560 张运动主镜、600 张路沿、192 张固定远景、240 张首撞补拍和 168 张反打，共 **2,760 张**。逐帧计时合计 10,137 秒，约 2.82 个渲染进程小时，任务并发，不能换算为独占卡时。正片新画面 20 秒，重复机位和慢放不重复计时。视频模型提交 0 次。写实标准下合格秒数 0，服务器、素材和模型实付未取得。
- **下一轮**　先取得同一车型带截面、厚度、连接与变形试验数据的车身，以及同一个街区低位、转角、店面和高位的连续实拍与相机位姿。用首撞与倒扣两个最暴露模型感的镜头分别验证结构反力、车门标识和近景立面，再决定是否替换其余段落。**跨模板待验证**。

**交付校验**　最终 12 个 MP4 的时间戳均连续。正片 1344 × 588、每秒 24 帧、300 秒，共 7,200 个独立解码画面。与 Forge 比对，只有帧号 6384–6863 的 480 帧发生改变，解码声音散列相同。正片碰撞段和独立原速版逐帧相同。剪辑版、连续主镜、路沿机位分别有 1,560、1,560、600 张原生画面，三组 120 帧与对应的五倍慢放解码序列各自逐帧一致。
