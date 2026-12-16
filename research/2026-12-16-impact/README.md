# 《第二轨》第八版 · 连续动作复剪

**[播放五分钟完整版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-impact/outputs/watch.mp4)**　·　[高清版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-impact/outputs/impact-screen.mp4)　·　[动作原速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-impact/outputs/action.mp4)　·　[动作半速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-impact/outputs/half.mp4)

[本版放映台本与逐镜画格](timeline.md)　·　[声音与对白](sound/captions.tsv)　·　[文件校验表](files.md)　·　[返修前的五分钟对照片](inspection.md)　·　[第七版](../2026-12-16-rail/README.md)

**本轮问题**　静音时，观众能否看清五次动作的起因、接触或分路、车辆反应和后果？换机位后能否认出同一辆受损车？只要靠省略接触帧、换成另一台残骸、把维修前的无伤镜头剪回来或靠对白交代去向，就不能判为通过。

片长 **300 秒，24 帧每秒，7,200 帧**。每个核心动作从一个连续镜头取用，按原帧序和速度播放。原速检查片另取桥面和码头两个观察段，七段共 1,036 帧，43.17 秒。半速版静音，每帧显示两次，共 86.33 秒。不生成中间运动。五分钟正片仍有常规机位切换。生成素材内部的物体变形不能通过剪辑表排除。

## 故事与镜头

父亲在赛道上身亡，车队将事故归咎于车手。女儿从拍回的旧车里发现双轨录音，失踪的第二轨录下维修席的回应。黄车带空箱引走白条车，蓝车抢过道口，红车把原始录音送给码头记者。片头的留饭录音在片尾接完。父亲早已无法回家，女儿终于能替他讲清事故。

[原放映台本](../2026-12-16-directors-cut/screenplay.md)保留故事来源。下面是本次动作意图和实际取用。时码格式为分、秒、帧，右端不含。全片帧号从零起算。

| 时间 | 画面可核对的动作 | 证据与边界 |
| --- | --- | --- |
| 01:58:06–02:05:12 | 红灯亮起。蓝车尾部离开铁轨，机车通过，黑车停在道板外。 | [信号镜头](outputs/signal.mp4)接[138 帧道口主镜](crossing/brake-v4.mp4)。第 50 帧起完全回到同帧原画。[原片、第三版与第四版对照](crossing/review-v4.jpg)。俯仰幅度小，无法据此测出制动力。 |
| 02:48:16–02:55:06 | 灰车从红车右侧挤过来，两车接近、贴合、分离。 | [连续 158 帧](damage/grind-corrected.mp4)。取消前一个机位里重复逼近的动作。第 74 帧起配摩擦声，镜壳有受力声。门板从前到后持续刮过的路径仍不够清楚。[擦痕位置修正](damage/evidence/grind-corrected.jpg)。 |
| 03:11:18–03:18:08 | 白条车压向黄车，黄车靠近路边后向前脱离。 | [连续 158 帧](press/push-held.mp4)。分离后，黑车右门有黄漆。[同帧对比](press/shots/door-ab.jpg)。近侧车身和水雾挡住部分接触面，无法从漆痕反推出撞击力度。 |
| 03:20:06–03:29:16 | 前轮碰上斜角，车身侧落，玻璃散开，倒扣后滑行。 | [全高翻滚 226 帧](outputs/roll-wide.mp4)。源帧 19、61、129 对应成片 4825、4867、4935 帧。整个动作没有换车、切镜或加速。底盘、护栏和玻璃仍有形变，翻至车顶朝下，并未完整滚一圈。 |
| 03:59:23–04:06:03 | 蓝黄两车拉开，红车右转，灰车从分隔墩另一侧错过出口。 | [分路逐帧抽查](shots/feature-fork.jpg)。保持同一机位 148 帧。第 5885 帧才出现“错过出口”的对白。追兵向右试探再回正的幅度偏小。 |

**伤痕复核**　[隧道](shots/feature-scrape.jpg)、[桥面](shots/feature-bridge.jpg)和[码头](shots/feature-quay.jpg)按时间顺序对照。桥面使用 [span-c](outputs/span-c.mp4) 的 0–71 帧与 72–225 帧，中间是 76 帧车内通话，回到车外没有重放上一段。码头通过[逐帧门板标定](damage/README.md)修正原条停车时突然完好的车门。三处均可辨右侧受损，伤痕边界与部件姿态还不能逐点对应。

## 从要求到成片

1. 独立 **GPT-6.3-Astra** 导演读[上版问题与连续机位设计](director/brief.md)，写各镜首帧和动态词。主审在浏览器打开[四条 B 站样例](reference/README.md)抽看特定时码，从近景参照、结构、速度、受力与空间关系五方面比较。未下载或复用这些视频的像素，也没有把外部片段交给生成器。
2. MiniMax-H3-Image 生成 41 张原始参考图，MiniMax-H3 生成 27 条动态。见[逐条词、种子、起止图、任务与摘要](logs/receipts.json)、[输入配对](prompts/pairs.list)和[追加提示词](prompts/)。本轮有 21 条只用首帧，6 条用首尾帧。无纯文本动态或参考视频条件。三张尾帧从本轮生成结果[提取](endpoints.py)。挤压还沿用上版原创首帧。
3. [首轮五条](director/first-review.md)没有一条完整表达目标动作。[第二批](director/second-review.md)保留倒扣主镜，否决重影与不合理分路。后续又对挤压、分流和门板位置做[入剪复审](director/lock-review.md)。典型失败包括[侧卧未翻到车顶](outputs/roll-side-b.mp4)、[门板自行恢复](outputs/quay.mp4)、[车头被遮罩切掉](crossing/brake.mp4)与[擦痕越过轮拱](damage/grind-held.mp4)。
4. [整片复审](director/master-review.md)按五分钟试映片的 SHA-256 指认了遮挡错误、白条车身份、镜壳和车距问题，随后返回对应素材和相邻机位修订。所有模型抽帧判断与计算校验都单独记录。没有进行真人试映。
5. [连续主镜表](replacements.json)覆盖上版对应时段，[逐镜数据](edit.json)保留其余既有画面。声音按[成片帧号](sound/cues.tsv)定位，压低旧撞击声后重建摩擦、前轮、侧面、车顶和拖地。保留既有配音、音乐与结尾。每帧对应 2,000 个采样，[混音校验](sound/validation.json)为 −16.61 LUFS、−1.49 dBTP。声音无法证明玻璃或镜座真的断裂。

## 三维和时域重建实际用在哪里

- **三维高斯泼溅（3D Gaussian Splatting，3DGS）**。道口信号灯用[上版深度估计](../2026-12-16-rail/logs/estimation.json)与同一张项目原创图，按深度反投影 1,032,192 个高斯，改变相机位置和灯光。它是单视角的短距离视差镜头。另用[车辆扫描与程序化路面](geometry/README.md)做 144 帧侧翻预演，70,814 个固定点，跟踪行身份、重心、最低点、路肩和损伤递增。替身是 Durango，与故事车不同，不能当作故事车的结构模型。
- **深度学习超级采样（Deep Learning Super Sampling，DLSS）**。在 GeForce RTX 5090 上通过 Vulkan 和 NVIDIA NGX 实跑 Quality 模式，输入 1280×720 颜色、深度、抖动与前后帧运动，输出 1920×1080。检查[设备](logs/device.log)、[翻滚 144 帧](logs/roll-ngx.log)和[信号灯 36 帧](logs/train-ngx.log)。进入正片的直接渲染结果是信号灯。翻滚预演用于检查动作设计，正片翻滚来自 H3 的整条 [pin](outputs/pin.mp4)，没有把 H3 视频当作有真实深度缓冲的渲染序列。
- [原生渲染](outputs/native.mp4)、[Lanczos 放大](outputs/lanczos.mp4)、[DLSS](outputs/dlss.mp4)与[深度学习抗锯齿（Deep Learning Anti-Aliasing，DLAA）](outputs/dlaa.mp4)均保留。取[十帧](logs/frames.json)，对两倍宽高采样后缩小的图算峰值信噪比，均值依次为 53.899、50.104、46.486、[48.118](logs/dlaa.json) 分贝。DLAA 对照使用不同空间滤波核，不能把差值单独归因于算法。此测试没有证明 DLSS 更像真人实拍。早期近裁剪设置产生无效运动向量，修后最大运动约 153.75 像素。
- 车身侧落后的[24 粒附加玻璃](fragments/README.md)依照重力、阻力、路面碰撞、反弹、遮挡与停止计算，首次侧面接触前不生成。原条自带的大块破损保留。[横向扩幅](open-matte.py)保住原始 768 行和中央主体，画面两侧存在一定拉伸。没有有限元车壳解算、实测材料断裂参数或经标定的高速度碰撞数据。

## 这次整片复审后改了什么

[五分钟试映版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-impact/outputs/inspection-screen.mp4)保留第一次整片复查使用的 122 段。新版共 **121 段**。同一段擦碰、挤压和翻覆都保留原速原长。在[第七版与第八版左右对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-impact/outputs/compare.mp4)中，两边使用相同的成片帧号。对照包含蓝车掠过时段和分路前的三车关系。时码会随取样区间跳转，声音关闭，完整片有声。

- 第 59 镜的黑车先制动再进入原片的列车遮挡关系。第一版轮拱消失，第二版前后景交错，第三版在车头前出现重复的黄灯。第四版取消复制车身，保留同一幅画面中的车轮和阴影。接近速度来自局部投影调整，不能用这段证明全片轮速。
- 第 75–78 镜撤下隧道里第二次并行逼近。选用灰车驾驶员侧窗外能看见横向墙面的 52–115 帧，保留首次追近和驾驶员加力，随后在同一长镜内看到压线、接触及分开。两车接近前的灯具亮度仍受不同素材影响。
- 第 88 镜原本是纯黑车头，下一镜才出现白条。按每帧机盖和车顶的轮廓[修正车身识别标志](stripe/README.md)，保留蓝车近距离通过的全部 46 帧。[放大检查](stripe/final-stripe-detail-board.jpg)。白条在车顶和机盖首次露出时分别进入画面。车身结构、灯组、气候和护栏并非同一三维场景连续渲染。
- 第 100 镜改用前后连贯的三车镜头。蓝黄车驶过画面两侧，灰车留在主路中央，后接第 101 镜的红灰分流。分隔墩附近[右镜多余的黑片](mirror/evidence/compare.jpg)按同帧路面透视修复，镜壳的角度仍有变化。

[第二次五分钟试片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-impact/outputs/side-window-screen.mp4)及[导演返修单](director/retake-review.md)保留了重复黄灯、侧窗路景和白条延迟。码头的[折镜测试](quay/README.md)把镜壳边缘重复了一次，车门像被掀开。这条已否决。入剪版本只保留原条的镜壳和修复后的门板，镜壳角度不完全连续。最新整片复查见[独立导演的放映记录](director/release-review.md)。

## 数据与复验

| 项目 | 记录 |
| --- | --- |
| 任务 | 图像 41/41，视频 27/27 均返回文件并校验，技术失败 0。请求动态 178 秒，实际解码 4,606 帧，合计 191.92 秒。按解码帧数计，不以申请秒数推算。 |
| 取用 | 新动态中 grind、press、pin、span-c、divide、quay 六条通过原片或修订版进入正片，共 1,052 帧，即 43.83 秒。另 21 条未入剪，含构图、动作、连续性失败及同题备选，不能都记为技术失败。其他段落复用和修订项目旧片。 |
| 执行 | 首个图像任务至末个动态任务经过 2,726 秒，含并发和中途看片。实际支出未知。额外合成、声轨、三维工位和返工未折入生成耗时。未做真人盲测，按整片接近实拍的标准，确认合格秒数未知。 |
| 配置 | 远端 RTX 5090，SGLang，MiniMax-H3-Image 和 MiniMax-H3 的 fl2va 路径，1344×768，24 帧每秒，4 步。见[启动参数](logs/launch.sh)、[静帧](logs/stills.sh)、[动态](logs/motion.sh)、[任务记录](logs/jobs.txt)与[回执](logs/receipts.json)。 |
| 复核 | [连续主镜的来源、帧数与逐帧抽查](logs/screen.json)、[母版分卷还原检查](../2026-12-16-rail/masters/verified.json)、[合成时间与源文件](logs/finish.json)。[跨版本帧序与解码检查](logs/playback.json)按源帧索引比较流畅版、母版、原速片与半速片。自动结果只涵盖记录中的指标。 |

工作站复跑需要项目之前各轮的原创影片、图形缓存、音频和这次的全量媒体。部分静帧、视频生成及 NVIDIA 运行库依赖执行环境，仓库不含服务密钥或模型权重。三维预演见[搭建方法](geometry/README.md)及 [render.sh](render.sh)、[dlaa.sh](dlaa.sh)、[signal.sh](signal.sh)。从已存镜头复剪时，先生成[声轨](sound/README.md)，再在仓库根目录按下列顺序运行。播放对照默认使用 macOS 的 Arial Unicode 字体，也可以通过环境变量 CJK_FONT 指定中文字体。

```sh
python3 research/2026-12-16-impact/conform.py
python3 research/2026-12-16-impact/screen.py
python3 research/2026-12-16-impact/compare.py
ffmpeg -v error -i research/2026-12-16-impact/outputs/impact.mp4 -vf scale=1024:480:flags=lanczos -c:v libx264 -threads 2 -preset veryfast -crf 21 -maxrate 2000k -bufsize 4000k -pix_fmt yuv420p -c:a aac -b:a 160k -movflags +faststart research/2026-12-16-impact/outputs/watch.mp4
python3 research/2026-12-16-impact/playbook.py
python3 research/2026-12-16-impact/verify.py
```

[母版还原说明](../2026-12-16-rail/masters/README.md)适用于 `research/2026-12-16-impact/outputs/impact.mp4` 和 `research/2026-12-16-impact/outputs/inspection.mp4` 两份文件。普通观看无需下载分卷。

**结论**　可以在连续镜头中看清车身翻到倒扣和分路结果，右门受损后没有在码头突然恢复干净。仍未达到真人实拍验收。主要限制是接触面被遮、车壳和玻璃破坏没有同一套几何约束，镜壳和其他车辆细节跨镜仍有差异。下一次有效的对照应冻结车辆、路面和摄影机，用同一台带分件及损伤状态的车输出多机位遮挡、深度和接触轨迹，再比较贴身机位和远景的形变。**跨模板待验证。**
