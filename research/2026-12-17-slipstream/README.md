# 《第二轨》第十六版 · 倒扣后的四秒

**[五分钟完整影片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-slipstream/outputs/slipstream-screen.mp4)**　·　[低带宽版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-slipstream/outputs/slipstream-watch.mp4)　·　[碰撞原速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-slipstream/outputs/action.mp4)　·　[五分之一速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-slipstream/outputs/slow.mp4)　·　[上十五版、下十六版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-slipstream/outputs/compare.mp4)

**动作连续性通过，真人实拍质感未通过。** 新镜头在 **03:11.750–03:29.667**。黑车从黄车左后方逼近，擦到黄车后轮拱。黄车驶入右侧支线，黑车左前轮爬上坡鼻，向右翻滚，倒扣后滑停。动作没有隐藏在切镜里。完整影片为 24 帧每秒，共 7,200 格。此轮重做 430 格，其他 6,770 格沿用原片。

| 看哪里 | 单独放映 | 能核对什么 |
| --- | --- | --- |
| 副驾肩部 | [20 秒舱内慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-slipstream/outputs/response.mp4) · [正面左舵](outputs/seat.mp4) | 窗外地平线翻转，头部偏转落后于躯干。看 09.08 秒的颈部转动和 16.58 秒的肩带承载 |
| 车门与地面 | [破窗](outputs/window.mp4) · [6.67 秒玻璃落地](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-slipstream/outputs/grains.mp4) | 侧窗裂开，两个落点依次形成小片飞散。单颗的再分裂难从全景辨清 |
| 承载结构 | [隐藏外板的剖视](outputs/frame.mp4) · [轮胎近看](outputs/tyre.mp4) · [低机位](outputs/detail.mp4) | 剖视用同一轨迹检查车顶边梁、门框和驾驶位置，未剪入正片 |
| 远景 | [两岸全景](outputs/estuary.mp4) · [高斯开关对照](evidence/facades.jpg) | 交代支路与主路关系。观察临街大门、拱窗和后方屋顶的视差 |
| 镜头接点 | [带前后文的 34.58 秒](outputs/reel.mp4) · [全片抽帧](evidence/print.jpg) | 检查前镜的青蓝湿路、暖灯和车身白条是否接得上 |

## 这一轮的一个问题

在保持已完成的整车运动和主相机时序不动时，新增的钣金、乘员、玻璃及街面能否同时经受原速、慢放和相邻镜头的实拍对照？判据为 2,150 格无丢帧或替代、黑车不出画、破坏有来因且保留、乘员在左座且头部不穿顶、碎片失去支撑就脱落、场景有真实视差。任何一项通过都不能替代最终视觉审片。车身规格和真人质感需要单独判定。

[上轮 15 版](../2026-12-16-keel/README.md)为基线。[逐镜台本](timeline.md)有 141 条剪辑指令，其中连续三条共用同一条底片。[导演记录](director/review.md)列出四条 B 站样例的实际复看点、三次出样、退回原因和独立模型复审。[复跑与归档](reproduce.md)含高码率母版的还原方法。

## 做到的部分与限制

| 方向 | 实际改动和证据 | 未达到的部分 |
| --- | --- | --- |
| 车身 | 保留原有 2,400 Hz 内部积分、225 节点和 94 根承载构件。第 120 格右前角受力，1211 格门皮受力，1293 格开始顶压。增加[不可逆外板驱动](panels/README.md)与局部折痕法线。实测[基础解](physics/summary.json)最大局部竖向压溃 224.48 毫米，27 条格构边断裂，10 根显式承载件屈服，显式构件断裂 0 根 | [黑车](asset/README.md)是改造的虚构 Tevy。继续用[轿车供体底架与自行搭建的上舱](frame/README.md)，相近 W463 公开资料仅供结构参考。没有同车型原厂断面、焊点或材料曲线。新增外板为单向视觉形变，不能用来证明同款实车碰撞 |
| 乘员 | [五组权重](occupant/README.md)混合骨盆、胸廓、头及两臂。翻转时加入重力方向变化和旋转惯性。头颈相对角峰值 18.17°，两肩峰值 4.66° 和 7.35°。[1,024 点逐格检查](evidence/headroom.json)的顶衬最小竖向间距 47.77 毫米 | 仅为几何代理。方向盘锁手偏强，倒扣后握姿过稳，头后有细线。无假人标定和伤害结论 |
| 玻璃 | [窗槽支撑搜索](evidence/channels.json)修正 37 个单元时刻。30,576 个释放微片中 4,852 个按首次落地速度和确定性编号二次解体。延迟 1–4 格分离，母片面积守恒。[验证](structure/spall/validation.json)和[贴地拼图](evidence/grains.jpg) | 局部残片仍像规则多边形。碎片之间和碎片与乘员之间没有接触解算 |
| 街区 | [实拍双机位训练](street/README.md)使用两段 PandaSet，320 张照片中 288 张训练、32 张留出。新高斯 309,346 个，与既有航测合计 1,494,489 个。共享摄影机、深度及运动矢量 | 两段街面立面与原有港区组合。斜视树影和窗带发糊。桥面、路面与岸线另行建模，场景不对应完整实拍城市 |
| 影像 | 三维高斯泼溅（3D Gaussian Splatting，3DGS）进入每个主镜时刻。深度学习超级采样（Deep Learning Super Sampling，DLSS）质量模式从 1280×600 重建到 1920×900。[执行回执](screen/engine.txt)记录 2,150 次成功，仅首帧重置 | DLSS 没有增加时间样本。影片每 5 个时刻取中间格及运动矢量计算曝光。慢放将全部原生帧依次按每秒 24 帧放映 |
| 声音 | [第十五版混音](sound/README.md)的节目和慢放声轴分别保留。原事件、对白和碰撞声随原生时钟对齐 | 本轮没重录人声，也没有给每一个新子片单独配音 |

## 再现证据与耗用

- [输入哈希](evidence/negative.json)记录基线、运动和资产。第十五版母版为 1920×900、300 秒，SHA-256 为 `25aaf222ad60e9318473b6c76fd0325734a23c5492d4f1629d418e90ab527e62`。两版整车状态文件均为 `c59fd27a1c58724b938116027f0be6cbe1088d605b31db96d9cc67e2473b4ae8`。用于本轮对照的外部影片只观看，不进入生成或分发。
- [原生底片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-slipstream/screen/native.mp4)共 17.9167 秒，五分之一速共 89.5833 秒。[解码比对](evidence/identical.json)逐帧核对亮度、两个色度平面的 SHA-256，2,150 格全部相同且彼此不同。[帧序](evidence/cadence.json)、[画面变化](evidence/motion.json)、[构图](evidence/camera.json)和[整片校验](evidence/picture.json)均为自动检查。包围框 2,150 格在画内，不代表没有遮挡。
- 两段街面训练均成功，合计 9,600 步。三遍连续主镜各 2,150 格，主渲染用时约 198.0、210.4、208.8 秒，合计 53.75 秒原生画面。前两遍退回，保留[工作底片](retakes/README.md)。编译时修过 CUDA 头文件路径。第三遍一次启动因动态库相对路径失败，改回编译目录后重跑成功。另计诊断机位、试渲、曝光、剪辑和上传时间，以上主渲染计时未含这些步骤。
- 独立 GPT-6.3-Astra 导演负责镜头建议和抽审。执行代理选材、调整模型、运行脚本、查看画面及返工。MiniMax H3 的既有生成片段和环境图继续使用，保留[岸线](art/quay-image.txt)、[河口](art/estuary-image.txt)、[码头](art/dock-image.txt)引导词与[种子](art/stills.list)。本轮新增 H3 请求 0 次，新增生成式视频 0 秒。没有将神经重绘或补帧混入碰撞底片。实际费用未知。
- 用户额外操作 0 次。制作和审片含代理判断，未验证全流程无人值守。真人观众验收 0 次，实拍标准合格时长暂计 0 秒。跨模板待验证。

## 结论与重开条件

连续动作和可追溯的慢放可以交给观众看。接近实拍的目标尚未完成。下一轮应先把可许可的同车外壳、白车身、焊点和相应实车碰撞记录配成同一套资产，再评估重算后对分流和滑停的影响。乘员需要可单独求解的握把和肩带接触。街面需要更密集的侧向机位和遮挡处理。现有四条样例可以支持镜头与材质判断，不能给出这辆虚构车的材料参数。
