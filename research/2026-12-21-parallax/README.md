# 《双索·放行》物理条件重绘实验

[完整研究版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/parallax.mp4) · [五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/slow.mp4) · [120 帧母片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/impact-120.mp4) · [物理侧机位](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/side.mp4) · [分镜](timeline.md)

**实拍验收未通过。** 本次只改 31.375–37.125 秒的同一个碰撞长镜头。正片保留 63.33 秒、1,520 帧的完整故事。其余画面和音轨沿用前版。审片发现，倒扣后车底的细节仍像贴在平面上，侧玻璃的缺口缺少厚度，路边桥墩与立面的重复也能辨认。[碰撞前后切点](evidence/cuts.jpg) · [同刻对比一](evidence/compare-1.jpg) · [同刻对比二](evidence/compare-2.jpg)

## 第一次合成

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

## 三维场景和结构

1. **城市。** 对 City of Helsinki 的 [Helsinki 3D+ 2017](https://www.hel.fi/en/decision-making/information-on-helsinki/maps-and-geospatial-data/helsinki-3d) 影像测量网格衍生的 889,658 个高斯重新投影，保留 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 署名。改动包括高斯重采样和训练、固定世界平移、按相机投影、深度衰减、遮挡与神经重绘。原场来自 Foundry，未重新采集整个街区。排除两组车载数据。690 个时刻投影用时 28.506 秒，641 帧非空，遮挡前平均覆盖 15.68%，峰值 22.34%。前 49 帧没有实测场贡献。因[直接覆盖会盖住车身](evidence/city-raw-overlay-rejected.jpg)，最终只允许建筑材质接收该层，靠主场景深度测试保留车辆、金库、道路和近景构件。实际画面贡献小于原始覆盖率。详见[城市证据](evidence/city.md)和[投影方法](splat/README.md)。
2. **安全舱。** 从警车表面分出 134,390 个承力路径顶点。左右顶梁下挠峰值为 11.71、9.85 厘米，立柱缩短 8.70、7.23 厘米。车窗边框、内侧加强件和门槛按分段弹塑性响应移动。[结构模型](evidence/structure.md)由原始压溃状态驱动，缺少同车型材料、截面、焊点和实车标定，反力没有回写刚体求解。玻璃仍使用程序裂纹和碎片。没有完成同车型有限元或完整双向破坏仿真。
3. **接触。** [顶点读回](evidence/clearance.tsv)在每个时刻核查 121,424 个按位置与形变通道去重的顶点，警车车壳及轮组进入金库旋转外包围盒的测量值均为零。最小路面间距约 1.05 毫米。此检查不覆盖所有三角形、路岛、附件和模型重绘后的像素。
4. **神经控制。** [第 177 帧示例](evidence/contact-mask.jpg)左侧用颜色表示车辆编号、相机距离与近地程度，右侧表示去噪约束。车顶、轮胎、金库边界和近地带权重较高。H3 一次编码 158 帧，压到 47 个潜在时刻。控制信息逐帧取自物理场，时间压缩仍可能造成局部偏移。

## H3 独立检验

先用 MiniMax-H3 fl2va 在第 133–290 帧做完整的降噪条件实验。给首尾帧和全部 158 个连续曝光，使用额外的区域与深度条件，6 步、视频流偏移 3.8、原画布 1344 × 768。第一条成功窗耗时 230 秒。[原始输出](takes/pass2.mp4)按 24 帧/秒播放，对应约 1.32 秒运动的五倍慢放。[同刻一](evidence/pass2-review-0.jpg) · [同刻二](evidence/pass2-review-1.jpg) · [每步约束](evidence/pass2.txt)

其中 98.69% 的被测强边缘在 3 像素内有对应梯度，最弱帧为窗内第 19 帧。151,957 个置信度达标的移动块中，90.76% 的整块位移差不超过 4 像素。它保住了翻覆主要方向和倒扣姿态，仍有高光简化和底盘塑料感。该窗单独通过解码，不替代整段 690 帧验收。见[边缘](evidence/pass2-test.json)、[运动](evidence/pass2-motion.tsv)、[配置与过程](worker/README.md)、[提示词及种子](prompts)、[任务记录](evidence/jobs.json)。

## 复跑与验收边界

- [原片拆解](../2026-12-18-vault-study/script.md)的路岛段为 02:40–03:09.767，本轮在本地复核了 02:43–03:08 的若干画面。参考剪辑 BV1W6yHzhEDa 的历史记录为 852 × 480、30 帧/秒、约 670.34 秒，SHA-256 为 2ee8658cd58c83166d0b53c8514c866254d1dd6cd57928173a866530a22a0982。参考片仅作动作观感比较，未进入模型训练、合成或公开仓库。
- 本地 Apple M5 经 ModernGL 生成主、侧引导各 690 帧，用时 35.62 和 24.41 秒。远端 5、6、7 号 RTX 5090 分别训练 A、B、C，5、6 号再训练 D、E。每次 1,001 步，训练累计 177.8 秒，生成累计 78.24 秒，输出 3,450 帧，共 28.75 秒不同候选。每轮从完整的 120 帧每秒轨迹推理，侧机位只保留物理渲染。0、1、4 号卡已有任务，未占用。模型副本启动遇到端口冲突和共享内存压力。一次 H3 视觉编码无进展，终止后改为在进程外预解码。没有调用独立 GPT-6.3-Astra 导演或 DLSS，实付未知。
- 运行 `bash research/2026-12-21-parallax/edit/make.sh` 可从 D 版生成视频和原影片依赖重组对照版。当前工作区的 Python 3.11、NumPy、OpenCV、ModernGL、FFmpeg，以及前几轮生成和求解材料是依赖。模型侧使用 PyTorch 2.14.1+cu130。完整音轨直接沿用原版。[剪辑列表](edit/cuts.tsv) · [逐帧映射](evidence/frame-map.tsv) · [音频摘要](evidence/audio.json) · [媒体摘要](evidence/media.json) · [事件核查](evidence/timing.json)。
- 用户仅提供目标和既有计算资源。主代理负责编排、采样、训练、复核和退回。结构和城市投影由独立代理参与。程序执行渲染、解码和测量。无人工作画或观众验收。正片 24 帧/秒，逐五取一，五倍慢放与碰撞母片 690 帧解码一致。检查全部镜头的首中尾画面 [一](evidence/proof-1.jpg) · [二](evidence/proof-2.jpg) · [三](evidence/proof-3.jpg) · [四](evidence/proof-4.jpg)。**新增实拍级通过 0 秒，跨模板待验证。** 后续只有在同一曝光上取得更细的车底、门框和玻璃外观，且解码后仍通过动作、接缝和遮挡复核，才升级写实结论。
