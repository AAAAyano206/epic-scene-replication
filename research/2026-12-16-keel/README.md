# 《第二轨》十五版 · 桥上的十七秒

**[五分钟正片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-keel/outputs/keel-screen.mp4)**　·　[低带宽版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-keel/outputs/keel-watch.mp4)　·　[碰撞原速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-keel/outputs/action.mp4)　·　[五分之一速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-keel/outputs/slow.mp4)　·　[十四版在上、十五版在下](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-keel/outputs/compare.mp4)

**动作连续性通过本轮复核，真人实拍观感未通过。** 从正片 **03:11.750** 或慢放开头看。黑车两次侧挤，黄车在岔口脱身。黑车左前轮爬上坡鼻，右侧落地、翻到车顶并滑停。整段保留一台连续运动的摄影机。慢放 **00:46.333** 开始爬墩，**00:53.875** 看到顶角接地，**01:13.958** 进入停稳阶段。

[导演台本与四条参考](director/design.md) · [全片 141 段分镜](timeline.md) · [独立审片和淘汰原因](director/review.md) · [复跑、依赖和母版还原](reproduce.md)

![同刻返工，第五次在左，第六次在右](evidence/rails.jpg)

左侧图中，车灯和保险杠越过护栏后仍在水面上方滚跳。右侧是修复后的第六次出样。最后一排看前舱上沿，整条边梁的中段已经受压弯曲，折痕保留到影片离开这一机位。

## 同一秒，从其他机位看

| 影片 | 长度 | 检查内容 |
| --- | ---: | --- |
| [整段第二机位](outputs/detail.mp4) | 89.583 秒 | 跟踪黑车和黄车的相对位移、车侧接触和翻滚 |
| [港桥全景](outputs/estuary.mp4) | 17.917 秒 | 原速俯瞰两岸、主路和岔路，定位三车走向 |
| [驾驶舱](outputs/seat.mp4) | 12 秒 | 左座、一个方向盘和双手的同侧关系 |
| [车架剖视](outputs/frame.mp4) | 20 秒 | 隐去部分外皮，检查底架、立柱、乘员和落地顺序。该视图未剪进正片 |
| [侧窗](outputs/window.mp4) | 9 秒 | 第 61–80 格附近，保留的窗边和脱离的颗粒分开运动 |
| [轮胎](outputs/tyre.mp4) | 16 秒 | 左前轮上坡时的胎侧、接触斑与伸长 |
| [片段集锦](outputs/reel.mp4) | 34.583 秒 | 快速查看原片段和新动作衔接 |
| [120 帧底片](screen/native.mp4) | 17.917 秒 | 1,920 × 900，无声，保留全部 2,150 个采样时刻 |

## 这轮问什么

把承载结构、车顶和门框、钢化玻璃、驾驶舱乘员和实拍测绘街区接入同一场景，能否保住动作，并让这段看起来像真实摄影？输入是已获授权的自有第十四版母版、公开许可资产和原有剧情。整车求解、渲染、声音、剪辑均由脚本衔接。未使用四条参考原片的画面、声音或派生素材生成影片。

关键动作缺失、非预期切镜、黑车出框、车损复原、双舵盘、头顶穿出、可见落件悬空为否决项。任一出现就回到对应模块返工。可逐帧定位的错误修复后，由独立审片区分连续动作样片与真人实拍质感。现有结构和输入没有实车材料与真实街面多机位标定，停止条件为本轮能复核的动作与几何问题关闭，保留未通过项。**本轮不能作为实拍质感通过的证据。**

## 输入和技术如何进入画面

| 环节 | 本轮实施与证据 | 仍有限制 |
| --- | --- | --- |
| 白车身与底盘 | [NVIDIA SimReady 供体与新上舱](frame/README.md)合计 8,059 个三角形。换入底架、门槛、顶梁、立柱、[传动与护板](scene/chassis.py)。[车辆与许可](asset/README.md)保留黄车、黑车、蓝车来源 | 供体为轿车，黑色运动型多用途车的上舱按外壳重建，缺少同款原厂断面、焊点及材料试验 |
| 双向作用 | [2,400 Hz 结构解算](physics/README.md)以 225 节点、560 条格构边和 94 条显式承载构件与整车相互作用。10 条承载构件屈服，显式构件未断，27 条格构边断开。顶层最大竖向压溃 224.5 毫米，向内 83.9 毫米。最大侧滚 196.95 度 | [冻结形变](physics/summary.json)使轨迹最大相差 1.166 米、姿态 19.30 度。单独禁用断边反馈则最大只差 8.66 毫米。车身采用降阶求解，不能解释为足尺有限元碰撞试验 |
| 车顶与门框 | [长面细分](scene/refine.py)让中段受力。顶梁运动传给边梁和门框，留存[接地误差](evidence/contact.csv)。压溃后车顶未在切镜时复原 | 细分、边梁外皮绑定及最后 2 毫米地面容差属于渲染，未二次反馈给整车 |
| 乘员 | [座舱与驾驶员](cabin/README.md)共 121,592 个三角形。单左舵、副驾空，手随方向盘。按最终形变对 1,024 个移动头顶点核对所有帧，[最小顶衬间距](evidence/headroom.json) 76.7 毫米 | 乘员为绑定和受约束运动。肩颈反应偏僵，座舱过透，无生物力学伤害判断 |
| 玻璃与脱落件 | [四片钢化侧窗](structure/README.md)由 320 个载体细分为 33,280 粒，实际释放 28,288 粒。前后两片夹层留框。修正远坐标横线后抽样边长中位数为 6.99 毫米。[六个脱落总成](evidence/landing.json)使用 MuJoCo 3.17.0 每秒 1,440 步解算，按灯罩、踏板等实际几何接续离车运动 | 微粒有独立弹道、旋转、首次碰撞和滑移。没有逐粒间接触与真实夹层剥离。散件落地单向接续整车运动 |
| 港区 | [赫尔辛基市 2017 实拍航测](city/README.md)中选约 1 平方公里，纹理网格转 262 个标定视角，再训练 1,185,143 个三维高斯。24 个留出视点的前景峰值信噪比从 17.92 增至 27.66 dB | 属于航测网格二次重建。桥、护栏和近岸有合成结构。没有原始街拍多机位监督，局部窗带扭曲 |
| 影像 | 三维高斯泼溅（3D Gaussian Splatting，3DGS）和车辆共用相机。深度学习超级采样（Deep Learning Super Sampling，DLSS）质量模式从 1,280 × 600 重建到 1,920 × 900，[2,150 次成功、仅首帧重置](screen/engine.txt)。正片采用运动矢量引导的 21 点快门 | 120 为每秒实际渲染的时刻数。正片按 24 帧播放。单独的慢放重设底片时间戳，无插值或重复补帧 |
| 声音 | [48 kHz 双声道](sound/README.md)把玻璃、门框、顶梁和刮擦与同一时钟对齐，叠加五个 CC0 实录声音。整片综合响度 −16.4 LUFS，真峰值 −1.4 dBTP | 本次保留旧对白。玻璃声按事件分组。落地声估算没有逐粒回录，仍听得到合成啸声 |

## 输入、成本和复核

[输入来源和哈希](evidence/negative.json) · [画面范围](evidence/assembly.json) · [逐文件解码与哈希](evidence/picture.json) · [底片时序](evidence/motion.json) · [原始帧与慢放逐帧相等性](evidence/identical.json) · [拍摄机位检查](evidence/camera.json) · [实拍航测留出](city/reprojection.json)

- 第十四版母版 1,920 × 900、24 帧、300 秒。第十五版在 7,200 帧中重拍第 4,602 至 5,031 帧，其他 6,770 个视频包与上版相同。三段分镜共用同一连续底片。[全片抽样](evidence/print.jpg)、[主镜](evidence/native.jpg)、[第二机位](evidence/detail.jpg)、[驾驶舱](evidence/seat.jpg)、[破窗](evidence/window.jpg)和[全景](evidence/estuary.jpg)可逐项查阅。
- 独立 GPT-6.3-Astra 导演承担画面复审。主执行端负责制作、计算与返工。沿用 MiniMax H3 既有生成镜头和三张环境图，提示词见[码头](art/dock-image.txt)、[河口](art/estuary-image.txt)、[岸线](art/quay-image.txt)及[种子](art/stills.list)。本轮新增 H3 推理请求 0 次，新增生成模型视频 0 秒。路面与环境照明沿用 Poly Haven 的 [Aerial Asphalt 01](https://polyhaven.com/a/aerial_asphalt_01) 与 [Docklands](https://polyhaven.com/a/docklands)，许可为 CC0。
- 静帧、局部机位试拍后，全长主机位提交 4 次，4 次渲染完成，0 次全长技术失败。前三次因内容问题退回，第四次进入正片。分别耗时 188.49、184.94、181.90 和 180.34 秒，合计 735.66 秒，覆盖 8,600 原生帧。另有一次高斯优化 203.15 秒。计时未含并行机位、下载、预处理、早期环境编译、编码及复审。实付未知。按连续动作标准采用 17.917 秒，按真人实拍质感通过 0 秒。
- [上版对照](outputs/compare.mp4)涉及多项同时修改，不能据此分摊单项收益。原生输出检查黑车 2,150 格均在框内。[审片记录](director/review.md)将自动检查、独立模型意见与尚未取得的真人评价分开。**跨模板待验证。**
