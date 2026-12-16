# 第二轨 · 第七版复剪

**[五分钟放映](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-rail/outputs/watch.mp4)**　·　[高清版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-rail/outputs/revision-screen.mp4)　·　[一分钟重点片段](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-rail/outputs/revision-minute.mp4)　·　[初剪](outputs/rail-screen.mp4)　·　[上轮十一处问题](../2026-12-16-directors-cut/outputs/eleven-cuts.mp4)

**结论为部分通过。** 蓝车驶离、列车占道的先后能从同一高位镜头看清。追车接近静止，原速下缺少可读的急刹和前悬压缩，未达到预先规定的主镜标准。整片是原创虚构追逐短片，包含生成画面、合成声音和局部三维渲染。尚未达到真人实拍级，没有做真人试映。下文记录的是具体画面、工程测量和模型意见。

播放链接直达 MP4，部分浏览器会下载文件。高清版为 1280×600，轻量版为 1024×480，母版为 1920×900，三者同为 24 帧每秒、300 秒。

## 从一句需求到成片

主角要在渡轮开走前把一段被删掉的维修席录音交给记者。红车运送证据，蓝车把双灯追兵引向道口，黄车把白条追兵拖在施工道。录音第一轨是车手报告刹车失灵，第二轨是主管让人把事故写成车手失误。听完录音，再看三年前那张报告，观众才知道为什么要抢这段证据。

| 查看环节 | 交付和验证 |
| --- | --- |
| 需求和否决项 | [上轮原始问题](../2026-12-16-directors-cut/README.md)与[本轮主镜问题](plan.md)。静音能否在同一连续画面看到完整过轨、机车紧随进入、追车在近侧刹停。出现主体变形、轨外列车或关键事件被剪掉即退回 |
| 剧本和导演 | [剧情基线](../2026-12-16-directors-cut/screenplay.md)、[独立导演设计](director/director.md)、[复剪版实录对白](sound/captions.tsv)。对话时间以实录为准，已撤掉救护车台词，结尾能听到主管要求删证据 |
| 分镜、镜头与运镜 | [最终 132 段逐镜表](timeline.md)、[剪辑数据](revision.json)、[第一遍 133 段](edit.json)。每个源文件、入点、帧数、裁幅与画面位置可查 |
| 提示词和执行 | [导演原词](director/)、[补拍原词和种子](prompts/)、[21 张首帧与 16 条视频的生成记录](logs/evidence.json)、[任务标识](logs/jobs.txt)。模型用 MiniMax H3 首帧引导，未传入电影和四条外部参考视频 |
| 画面与声音 | [初剪实现](cut.py)、[复剪实现](revise.py)、[侧窗处理](tunnel.py)、[混音与字幕](sound/README.md)、[混音校验](sound/validation.json) |
| 审片与复验 | [B 组审片](director/review-b.md)、[九条候选复查](director/review-next.md)、[初剪独立审片](director/feature-review.md)、[复剪解码](logs/revision-decode.json)、[母版归档校验](masters/verified.json) |

独立导演由单独指定的 `gpt-6.3-astra` 代理参与，负责道口与分流设计、提示词、候选复核和初剪意见。该标识来自代理调度，缺少外部服务商签名回执。主执行代理承担补拍、剪接、技术校验和末次画面复检。影片复用了前版的原创镜头、对白、配乐和图形。自然语言输入到交付由执行代理串联，当前还需要代理选片、调整裁幅和回退，没有验证一次无人值守运行。

## 画面变化和剩余问题

[开场与道口](shots/revision-1.jpg)　·　[车内与隧道](shots/revision-2.jpg)　·　[施工区和翻滚](shots/revision-3.jpg)　·　[分流、靠港和采访](shots/revision-4.jpg)

| 观看片段 | 复剪决定 | 尚未通过的内容 |
| --- | --- | --- |
| 01:12 至 01:22 | 仓库弯道只取追兵逼近，超过红车留在后一个机位 | 街区、轴线和车型仍有跳变风险 |
| 01:58 至 02:06 | 先见红灯，再用 [B 组](outputs/rail-b.mp4) 第 20 至 157 帧。蓝尾在源帧约 69 至 70 离开，机车约 80 至 82 到达。去掉从草地突切暗色货场的反打 | 高位看不清轮胎打滑，双灯车进入画面时速度已低。未达到两秒内完成交会与刹停的要求。前后景观色调仍有差异 |
| 02:15 和 02:31 | [原首轮舱内视频](outputs/cab-c.mp4)把隧道正前方画进侧窗。追踪头发和面部边缘，保留驾驶者与门框，给窗外单独合成横向墙体与依次掠过的暖光。[返修后](outputs/tunnel.mp4) | 侧角无法单独确认驾驶座与中控的横向距离。合成墙体简化，雨滴、后视镜和皮肤反光仍需复核 |
| 02:50 | [剐擦](outputs/shear.mp4)保留折镜和左门剐痕。灰车同一端车灯从白变红，接触处切早，返看伤处收紧裁幅 | 正侧完整受力过程不足，分流镜头的镜壳和门板状态未持续。不能声称结构破坏仿真 |
| 03:05 和 03:14 | 取消两处额外加速，保留[施工道逼近](outputs/wedge.mp4)，在锥桶异常腾空前切走 | 雨雾和车体遮挡导致接触面不可核验。没有证明两车真的发生持续挤压 |
| 03:20 至 03:29 | 取消中途切驾驶员的反应镜，保留原速 144 帧连续翻转，接残骸 | 爬墩起点有突变，玻璃大块剥离、白条标记和残骸细节不连续。[新拍侧翻](outputs/crush.mp4)未能接到倒扣状态，弃用 |
| 03:37 | 用黄车松一口气的回答接蓝车报平安 | 复用原录音，未重做全部声线 |
| 04:05 | [高位分路](outputs/split.mp4)保持 148 帧，灰左红右，分隔墩出现后才听见“错过出口” | 两车开场已经各占一路，无法证明追兵曾试图并入右侧 |
| 04:15 | [直线驶入码头](outputs/arrival.mp4)以原速接驾驶员和制动灯 | 仍缺同一机位的完全停稳与人物下车 |
| 04:39 至 04:51 | 原重影远景改为[摄像机、记者和女儿同框](outputs/tv-b.mp4)。主管录音响起时切三人背影，避开递麦错配 | 镜头有设备不等于全段口型同步。人物跨镜头一致性仍需盲审 |

## 技术证据

- 三维高斯泼溅（3D Gaussian Splatting，3DGS）和深度学习超级采样（Deep Learning Super Sampling，DLSS）都实际执行。成片使用的是[红灯镜头](outputs/signal.mp4)的 **36 帧**。Depth Anything V2 Small 从原创单张首帧估深，反投影为 1,032,192 个高斯，沿虚拟相机路径重投影。颜色、光栅深度和逐点上一帧位置作为时序输入。在 RTX 5090 上用 Vulkan 和 NVIDIA NGX 从 1280×720 渲染到 1920×1080，后续按片幅裁切。[深度与权重摘要](logs/estimation.json)、[几何记录](logs/signal-geometry.json)、[36 帧回执](logs/signal-result.log)。单目深度存在尺度和遮挡误差，没有多视角实地扫描。
- [独立道口预演](geometry/README.md)的替身车与货列在同一坐标内运动，蓝尾第 61 帧离开，车头第 69 帧到达，净空 8 帧。这个数字只属于预演。三路对比有[原生](outputs/native.mp4)、[Lanczos](outputs/lanczos.mp4)、[DLSS](outputs/dlss.mp4)和[144 帧 NGX 结果](logs/rail-ngx.log)。对十个高采样参考帧的平均峰值信噪比（Peak Signal-to-Noise Ratio，PSNR）分别为 55.778、51.017、52.007 dB。[分帧表](outputs/frames.json)。几何预演的车和列车仍像模型，未直接剪入追逐主镜。没有对全片做 DLSS。
- [Bosch HEE 公开车辆轨迹](https://github.com/boschresearch/hee_dataset)按 CC BY-SA 4.0 使用。设定阈值与留出分别用 160 个窗口。人工注入跳帧与横移的召回率均为 100%，干净帧误报率 0.386%。[复验报告](benchmark/README.md)和[原始指标](benchmark/results.json)。对本地几何，[蓝车](logs/blue-check.json)未报错，[黑车](logs/black-check.json)却把正常刹停前后都标出。另按实际位置差分核对，黑车 29 帧起单调减速，75 帧后静止。不能把轨迹检测换算成观众满意度。
- [Real2Sim](https://arxiv.org/abs/2605.13591)给出车辆实例和场景分开编辑的研究方向。[PVBench](https://arxiv.org/abs/2610.26711)和[VideoPhy-2](https://videophy2.github.io/)启发了按物体测量和把动作是否出现与物理是否可信分开记录的做法。这里只借鉴方法，未运行三篇论文的完整实现或官方评分器。

## 记录和复跑

输入为本项目已有的原创素材和新写提示词。没有重新下载、剪入或公开分发四条外部样片。风格目标沿用[此前的参考审查](../2026-12-14-reference-review/README.md)。未对本轮进行四条样片逐秒同步评分。扫描替身的出处和使用范围见[既有高斯实验](../2026-12-14-vehicle-splats/README.md)。

1. 将 [director](director/) 和 [prompts](prompts/) 的文本按文件名放入隔离的 H3 作业目录。图像脚本与视频脚本在 [logs](logs/)，以 [events.txt](logs/events.txt) 的任务名、种子和校验值为准。视频客户端请求 6 秒、4 步、首帧引导，实际回传 158 帧，1344×768，24 帧每秒。cab-c 复用 cab-b 的首帧。首图 21 次成功，视频 16 次成功，回传 105.33 秒。两路过量并发的模型加载因主机内存压力撤回，未重复提交已取得标识的任务。图像作业累计约 127 秒，视频作业累计约 2,097 秒，平行执行时间有重叠。记录以完成回执为准。实付未知。
2. 按 [3DGS 技能](../../skills/vehicle-splats/SKILL.md) 与 [DLSS 技能](../../skills/splat-dlss/SKILL.md) 配置本地依赖、渲染库、独立缓存、SDK 和模型权重。运行 [render.sh](render.sh) 做预演，运行 [rail-signal.py](rail-signal.py) 的 estimate，再将视差和首图移至同级工作目录，用 [signal.sh](signal.sh) 做信号灯镜头。首次运行修正了共享库相对路径、Python 模块重名和旧版哈希接口，保留成功回执。
3. 准备前版混音所用原始分轨和图形目录，按 [声音制作](sound/README.md) 构建音轨。用 Python 依次运行 [cut.py](cut.py) 的 --render、[tunnel.py](tunnel.py)、[revise.py](revise.py)，再运行 [check-film.py](check-film.py) 的 --revision --reel --watch。第一次复剪发现灰车异常尾灯仍在画左，第二次收至镜壳和门板。三个完整导出的本地执行时间约为 112、50、51 秒。片内新增和返修镜头共 820 帧，其中 36 帧为高斯信号，135 帧为侧窗返修，余下 649 帧来自七条新 H3 动态。未达标的动态也保留。新增主镜满足全部物理否决项的时长为 0 秒。
4. [evidence.py](evidence.py) 检查源范围、输出规格、媒体哈希、渲染回执与轨迹。高清放映片已全帧解码，声音为 48 kHz 双声道。低亮度差抽查标记了 27 个相邻帧，包含黑场、静止图形和刹停，不能据此排除局部重影。生成依赖、模型和中间缓存未随公开仓库分发，无法只靠 Git 从零训练或生成。观看只需点击影片。需要逐字节还原各版母版时按[分卷说明](masters/README.md)操作。

本轮暂停沿用同一首帧反复改词。下一次主镜复验要求同一辆车从接触前到停车后在同一场景留有可核验的位姿，损伤位置、玻璃断裂和外镜状态能跨机位复用。跨模板待验证。
