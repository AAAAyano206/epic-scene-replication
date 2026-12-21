# 《双索·放行》H3 碰撞全段重绘研究版

[完整故事，63.33 秒](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/h3.mp4) · [碰撞五倍慢放，28.75 秒](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/h3-slow.mp4) · [碰撞 120 帧母片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/h3-120.mp4) · [主镜和俯视同步慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/sync.mp4) · [连续高位核查](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/high.mp4) · [D 版对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/parallax.mp4)

**动作有连续的物理来源，实拍验收未通过。** 故事里两台皮卡拖着空金库把警车从路检口引开，真正需要放行的是货车。只更换正片 **31.375–37.125 秒** 的碰撞。新画面覆盖这一整镜，前后段、对白和音效沿用 Recoil 剪辑。原片仅作参考。这里不把约一分钟的研究剪辑算作五分钟长片。

| 要查的事 | 对应画面和记录 |
|---|---|
| 双车和金库的相对位置 | [高位机位](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/high.mp4)跟随车群连续拉高，橙色加粗显示两根索。这个视角是物理预演，未插入正片。[抽帧](evidence/high.jpg) |
| 金库侧撞、抬轮、压顶、倒扣 | [主镜慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/h3-slow.mp4)的 3.00、3.58、7.38、8.46 秒。滑停观察区从 23.13 秒开始。时刻取自物理场。[侧机位](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/side.mp4) |
| 生成模型实际改了什么 | 同一时刻从左至右为物理引导、条件网络 D、正片 H3 的[翻滚](evidence/h3-comparison-1.jpg)和[滑停](evidence/h3-comparison-2.jpg)。[进入和离开长镜头](evidence/h3-cuts.jpg) |
| 一帧来自哪里 | [每帧来源](evidence/h3-frame-map.tsv)、[重叠区](evidence/handoffs.json)、[物理轮廓、运动及接缝统计](evidence/metrics.md)、[时间戳、音轨与文件哈希](evidence/h3-media.json) |

## 从逐帧运动到生成画面

1. 用同一份 480 赫兹求解缓存取 690 个连续物理时刻，生成 RGB、物体编号、深度、近地程度和轮廓。主、侧和高位机位复用相同世界状态。高位额外渲染用时 21.19 秒，主镜出现黄色牵引车被挡的情况，可以移到高位核对相对位置。
2. 分五窗提交 MiniMax-H3 fl2va。2 号卡生成第 1、4 窗，3 号卡生成第 2、3、5 窗并复测翻滚。另三张空闲卡训练候选和复核输出。0、1、4 号卡原有进程未动。主机共享内存压力下，停掉重复模型副本后串行完成余窗。每窗 158 张曝光，重叠 25 张，共 790 张重绘结果对应 690 个物理时刻。首尾图固定，在 6 个去噪步骤中加入同一时段的物理约束。[服务端代码与执行设置](worker/README.md) · [逐窗配置](prompts/segments.json)
3. 每个时间窗内，模型将 158 帧压缩到 47 个潜在时刻后重新解码。**120 赫兹指每秒有 120 个连续物理样本，不能由此推断 H3 的训练帧率或宣称每个生成像素受刚性约束。** 以原生 120 帧的运动时间线组装母片，正片每五帧取一帧，慢放逐帧保留。没有跨时刻插值、重放帧或内部切镜。
4. 第一处原交接在第 145 帧，湿路出现反光突变。整幅校色没有解决，已撤掉。现仅在同一时刻的两份 H3 结果之间校准色差，轮廓分歧处选单窗。第一处改在第 141 帧。每个物理帧号只输出一次。H3 正片未掺入 D 版或原片画面。
5. 保持相同种子、提示词、首尾帧和条件，另跑[低约束翻滚](takes/film2.mp4)。末步约束下限从 0.56 放宽到 0.12，位移差在 4 像素内的置信运动块占比从 90.76% 降到 89.01%。侧窗没有长出玻璃断面，底盘仍缺少分层，放弃替换。[翻车前半](evidence/film2-review-0.jpg) · [后半](evidence/film2-review-1.jpg)

## 俯视暴露的钢索问题

[同步慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/sync.mp4)上方为 H3 主镜，下方为增加索长约束的复核机位。两路按第 0–689 帧对齐。警车和金库速度来自同一轨迹的中心差分，索力直接读自简化模型。[双画面解码核验](evidence/sync.json) · [分段图](evidence/sync.jpg)

对照[原始高位](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/high.mp4)发现蓝车索力为零时，旧求解器始终只画 7 厘米的下垂，绳长最多短了 1.113 米。第 177 帧尤其明显，黄车索力为 22.1 千牛、蓝车为零。新[俯视复核](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/slack.mp4)固定挂钩，先向地面下垂，在路面支撑下向外弯曲。逐点求解折线长度，沿索插点采样，距警车包围盒最近约 0.416 米。[计算记录](evidence/slack.json) · [计算方法](stage/slack.py)。侧弯方向是假设，未求解绳内波动、路面摩擦和反作用。**主镜及原始高位仍用旧引导，只有修正俯视和双画面下半部采用新索形。** 复跑同步对照另需 Pillow、fontconfig 和中文字体。

## 审片结论与成本

**为何保留两版。** H3 在湿路和天空的整体色调比 D 更中性，但遮挡后的车底材质并没有明显变真。置信运动块的位移偏差不超过 4 像素的比例由 D 的 97.28% 降至 H3 的 88.54%，两次统计的样本量分别为 421,531 和 415,639。H3 的警车近地带轮廓命中率是 96.28%。这组结果不足以支持重绘后接触关系逐像素无误的结论。解码确认 H3 母片的 690 张图各不相同，五倍慢放逐张一致，正片的 138 张碰撞画面全部对应母片，音轨有效载荷哈希与前版相同。

与参考片的路岛段比较，生成结果能看到侧翻、压顶、倒扣和拖痕延续。正片约 **32.4–32.9 秒** 侧窗仍像青色平板，**33.1–33.8 秒** 车底呈平面贴图感，之后街边立柱、楼面重复。独立复核覆盖 D 版和前两窗，后续由执行代理对照解码结果复查。没有观众盲测。自动检查只能发现部分偏差。**实拍级新增通过 0 秒，跨模板待验证。**

H3 共 6 个成功窗口，含 1 个未选用的弱约束版本，累计请求耗时 1,558 秒，按服务返回的 24 帧每秒共 39.50 秒，按物理曝光折算 7.90 秒，其中包括重叠和对照。最终去重运动为 5.75 秒。另有两次窗口尝试在编码或读入阶段中断，未出片，核对回执后重跑。模型预热、失败等待、三维渲染、审核、传输和剪辑均不计入成功请求耗时。实付未知。全程使用既有参考片，用户无需再提供引导帧。代理负责选镜、筛选与判断，脚本执行仿真数据读取、生成、剪辑与自动核查。尚未取得同车型结构实测和真人观众评价。

复跑 H3 剪辑可在项目根目录执行 `bash research/2026-12-21-parallax/edit/h3.sh`，所需五窗在 [takes](takes)，引导片在 [outputs](outputs)。完整复跑两版见 [make.sh](edit/make.sh)。[下方的 D 版](#条件网络-d-的独立对照)保留第一次合成结果。后续要改变写实判断，需要可见底盘和玻璃断面的同车型资产、对刚体有反作用的变形结构和覆盖近景的多视角街区场，并重新核对动作。

## 条件网络 D 的独立对照

[完整研究版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/parallax.mp4) · [五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/slow.mp4) · [120 帧母片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/impact-120.mp4) · [物理侧机位](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/side.mp4) · [分镜](timeline.md)

**实拍验收未通过。** 本次只改 31.375–37.125 秒的同一个碰撞长镜头。正片保留 63.33 秒、1,520 帧的完整故事。其余画面和音轨沿用前版。审片发现，倒扣后车底的细节仍像贴在平面上，侧玻璃的缺口缺少厚度，路边桥墩与立面的重复也能辨认。[碰撞前后切点](evidence/cuts.jpg) · [同刻对比一](evidence/compare-1.jpg) · [同刻对比二](evidence/compare-2.jpg)

### 第一次合成

[上轮](../2026-12-21-emulsion/README.md)让生成的参考素材参与三维材质。本次先渲染独立的[逐帧引导片](outputs/guide-120.mp4)，再让模型计算整段输出。引导片、生成结果和侧机位分开验收。沿用 Recoil 的 480 赫兹刚体缓存和 690 个相机时刻。第 72 帧侧撞、86 帧抬轮、124 帧侧翻、177 帧压顶、203 帧倒扣、555 帧进入停稳窗口。上述帧号指物理引导，不能用来声明生成模型复现了每个顶点。第 981 帧双索松脱仍取自原桥面长镜头。

**完整对照版使用自行训练的三帧条件网络 D。** A、B、C 三版先跑完 690 帧，再因白色车门偏蓝、湿路偏红返工 D、E。D 保留 B 的对抗损失和最大改动幅度，同时压低色差分量。它保留了倒扣车门字样和路面擦痕，但没有生成真实的车内结构。各次结果见 [前半段](evidence/variants-1.jpg)、[后半段](evidence/variants-2.jpg)、[完整推理文件](takes)及[权重和数据来源](neural/README.md)。

| 版本 | 平均亮度绝对偏差 | 低运动区残差帧差 | 未在 2 像素内匹配的高梯度样本 |
|---|---:|---:|---:|
| A | 3.65 | 1.20 | 28 |
| B | 9.23 | 1.27 | 68 |
| C | 12.57 | 1.32 | 295 |
| D | 4.32 | 1.21 | 26 |
| E | 5.70 | 1.23 | 48 |

亮度按 0–255 计。分母是 16,060,356 个高梯度样本，低运动区排除首帧。边缘附近另一个梯度也会算作匹配，无法将该数值解释成观众满意度、真实性或物理正确率。[全量汇总](evidence/variants.json) · [D 逐帧记录](evidence/d-qa.tsv)

### 三维场景和结构

1. **城市。** 对 City of Helsinki 的 [Helsinki 3D+ 2017](https://www.hel.fi/en/decision-making/information-on-helsinki/maps-and-geospatial-data/helsinki-3d) 影像测量网格衍生的 889,658 个高斯重新投影，保留 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 署名。改动包括高斯重采样和训练、固定世界平移、按相机投影、深度衰减、遮挡与神经重绘。原场来自 Foundry，未重新采集整个街区。排除两组车载数据。690 个时刻投影用时 28.506 秒，641 帧非空，遮挡前平均覆盖 15.68%，峰值 22.34%。前 49 帧没有实测场贡献。因[直接覆盖会盖住车身](evidence/city-raw-overlay-rejected.jpg)，最终只允许建筑材质接收该层，靠主场景深度测试保留车辆、金库、道路和近景构件。实际画面贡献小于原始覆盖率。详见[城市证据](evidence/city.md)和[投影方法](splat/README.md)。
2. **安全舱。** 从警车表面分出 134,390 个承力路径顶点。左右顶梁下挠峰值为 11.71、9.85 厘米，立柱缩短 8.70、7.23 厘米。车窗边框、内侧加强件和门槛按分段弹塑性响应移动。[结构模型](evidence/structure.md)由原始压溃状态驱动，缺少同车型材料、截面、焊点和实车标定，反力没有回写刚体求解。玻璃仍使用程序裂纹和碎片。没有完成同车型有限元或完整双向破坏仿真。
3. **接触。** [顶点读回](evidence/clearance.tsv)在每个时刻核查 121,424 个按位置与形变通道去重的顶点，警车车壳及轮组进入金库旋转外包围盒的测量值均为零。最小路面间距约 1.05 毫米。此检查不覆盖所有三角形、路岛、附件和模型重绘后的像素。
4. **神经控制。** [第 177 帧示例](evidence/contact-mask.jpg)左侧用颜色表示车辆编号、相机距离与近地程度，右侧表示去噪约束。车顶、轮胎、金库边界和近地带权重较高。H3 一次编码 158 帧，压到 47 个潜在时刻。控制信息逐帧取自物理场，时间压缩仍可能造成局部偏移。

### H3 首个窗口

先用 MiniMax-H3 fl2va 在第 133–290 帧做完整的降噪条件实验。给首尾帧和全部 158 个连续曝光，使用额外的区域与深度条件，6 步、视频流偏移 3.8、原画布 1344 × 768。第一条成功窗耗时 230 秒。[原始输出](takes/pass2.mp4)按 24 帧/秒播放，对应约 1.32 秒运动的五倍慢放。[同刻一](evidence/pass2-review-0.jpg) · [同刻二](evidence/pass2-review-1.jpg) · [每步约束](evidence/pass2.txt)

其中 98.69% 的被测强边缘在 3 像素内有对应梯度，最弱帧为窗内第 19 帧。151,957 个置信度达标的移动块中，90.76% 的整块位移差不超过 4 像素。它保住了翻覆主要方向和倒扣姿态，仍有高光简化和底盘塑料感。该窗单独通过解码，不替代整段 690 帧验收。见[边缘](evidence/pass2-test.json)、[运动](evidence/pass2-motion.tsv)、[配置与过程](worker/README.md)、[提示词及种子](prompts)、[任务记录](evidence/jobs.json)。

### 复跑与验收边界

- [原片拆解](../2026-12-18-vault-study/script.md)的路岛段为 02:40–03:09.767，本轮在本地复核了 02:43–03:08 的若干画面。参考剪辑 BV1W6yHzhEDa 的历史记录为 852 × 480、30 帧/秒、约 670.34 秒，SHA-256 为 2ee8658cd58c83166d0b53c8514c866254d1dd6cd57928173a866530a22a0982。参考片仅作动作观感比较，未进入模型训练、合成或公开仓库。
- 本地 Apple M5 经 ModernGL 生成主、侧引导各 690 帧，用时 35.62 和 24.41 秒。远端 5、6、7 号 RTX 5090 分别训练 A、B、C，5、6 号再训练 D、E。每次 1,001 步，训练累计 177.8 秒，生成累计 78.24 秒，输出 3,450 帧，共 28.75 秒不同候选。每轮从完整的 120 帧每秒轨迹推理，侧机位只保留物理渲染。0、1、4 号卡已有任务，未占用。模型副本启动遇到端口冲突和共享内存压力。一次 H3 视觉编码无进展，终止后改为在进程外预解码。没有调用独立 GPT-6.3-Astra 导演或 DLSS，实付未知。
- 运行 `bash research/2026-12-21-parallax/edit/make.sh` 可从 D 版生成视频和原影片依赖重组对照版。当前工作区的 Python 3.11、NumPy、OpenCV、ModernGL、FFmpeg，以及前几轮生成和求解材料是依赖。模型侧使用 PyTorch 2.14.1+cu130。完整音轨直接沿用原版。[剪辑列表](edit/cuts.tsv) · [逐帧映射](evidence/frame-map.tsv) · [音频摘要](evidence/audio.json) · [媒体摘要](evidence/media.json) · [事件核查](evidence/timing.json)。
- 用户仅提供目标和既有计算资源。主代理负责编排、采样、训练、复核和退回。结构和城市投影由独立代理参与。程序执行渲染、解码和测量。无人工作画或观众验收。正片 24 帧/秒，逐五取一，五倍慢放与碰撞母片 690 帧解码一致。检查全部镜头的首中尾画面 [一](evidence/proof-1.jpg) · [二](evidence/proof-2.jpg) · [三](evidence/proof-3.jpg) · [四](evidence/proof-4.jpg)。**新增实拍级通过 0 秒，跨模板待验证。** 后续只有在同一曝光上取得更细的车底、门框和玻璃外观，且解码后仍通过动作、接缝和遮挡复核，才升级写实结论。
