# 《双索·放行》影像融合实验

[完整研究版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-emulsion/outputs/emulsion.mp4) · [五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-emulsion/outputs/slow.mp4) · [侧机位五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-emulsion/outputs/side.mp4) · [120 帧母片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-emulsion/outputs/impact-120.mp4) · [分镜和声音](timeline.md)

**运动保留，实拍感未通过。** 本轮只重做 [Recoil](../2026-12-21-recoil/README.md) 正片 31.375 至 37.125 秒。目标是用视频模型改善车体和街区的观感，同时保持原有的翻滚、压顶、滑停。主体数量、接触、钢索和运动时序任一失效就退回。完整剪辑为 63.33 秒，碰撞外的画面、配音和音效沿用上一轮。[前后镜头对照](evidence/cuts.jpg)可见街区纵深、路面粗糙度和车漆高光仍不够连贯。

## 5090 上的两条路线

1. 第 2 号 GeForce RTX 5090 运行 MiniMax-H3 视频模型。用上一版 120 帧母片的首尾两帧，上下各扩边 72 像素，按 1344 × 768 生成。直接生成的[碰撞对照](takes/transfer.mp4)中，路岛提前缩短，蓝车与路面分离，警车侧翻后重量感丢失。第 17、34 帧尤其明显。[前段](evidence/control-1.jpg)和[后段](evidence/control-2.jpg)按真实时间比对，最后一组只比末姿。该条未入正片。
2. 第 3 号卡运行 MiniMax-H3-Image，生成[六张素材](stills)。第 2 号卡继续生成[街区](takes/district.mp4)、[警车](takes/patrol.mp4)和[河岸](takes/river.mp4)。用稀疏光流跟踪街区，按偏移量从六帧各取一段，拼出 2201 × 768 的建筑立面。河岸素材的横向基线不足，只取第 52 帧。警车视频用第 84 帧采样尾灯，车门、轮毂、后窗、车底和湿沥青同时取自生成静帧。材质随三维表面和反射方向运动。没有把相邻帧混合，也没有让模型重新决定哪一帧撞地。[取样脚本](stage/plates.py) · [街区](evidence/district-strip.json) · [河岸](evidence/river-strip.json)

## 实际画面复核

以 120 帧母片的第 0 帧为起点。第 72 帧金库接触警车，第 86 帧抬轮，第 124 帧侧翻，第 177 帧压顶，第 203 帧倒扣，第 555 帧进入停稳窗口。拍摄轨迹和求解缓存与上版一致。此处主机位连续拍完，侧机位只用于复查。正片第 981 帧双索释放沿用桥面镜头。

| 检查项 | 返工和观察 | 结论 |
|---|---|---|
| 车漆、底盘、轮组 | 去掉[重复门字和黑洞](evidence/rejected-door.jpg)，减弱白漆过曝，按车轮转角取样轮毂，补发动机底板与排气细节。倒扣后仍能看出底板细节贴在较平的表面上。 | 部分改善 |
| 车身、玻璃和车顶 | 金库一侧的钣金凹陷持续保留。左右顶梁峰值分别为 12.45、10.51 厘米。侧窗与前后风挡分别做碎片脱落、裂纹扩散。警灯随顶梁压溃下沉并熄灭。[侧面初版](evidence/rejected-profile.jpg)与[修正版](evidence/profile.jpg)可对照。玻璃边缘和门框局部仍显规整。 | 未达实拍 |
| 城市及其反射 | 街区影像进入立面、车窗和清漆反射，补远岸楼群、拖车离开后的接地阴影和刮地水雾。高架桥墩节奏和空街仍显重复。 | 未达实拍 |
| 与 Crosshaul 衔接 | 保留撞断标志杆后的低位尘水，车轮沿已有轨迹扬起水雾。碰撞段的道具边缘、车漆和周边车辆密度仍与前后镜头有差距。 | 未通过 |
| 金库、警车与路面穿插 | 预处理后逐顶点读回发现轮组和灯罩仍有穿插。扩大接触范围，给金库侧面和路面增加连续的顶点约束。[690 帧复测](evidence/clearance.tsv)通过。 | 限定几何检查通过 |

[原版、修订版与侧机位同刻对照一](evidence/compare-1.jpg) · [对照二](evidence/compare-2.jpg) · [压溃与穿插的测量口径](evidence/deformation.md) · [源求解](../2026-12-21-recoil/solve/report.json)

原刚体碰撞代理仍允许局部压入。此轮的视觉约束不改变刚体反力。侧窗破碎由程序控制，玻璃裂纹没有独立的断裂求解。没有新增真实街区三维高斯泼溅（3D Gaussian Splatting，3DGS）重建或深度学习超级采样（Deep Learning Super Sampling，DLSS）。未做材料级双向破坏求解。本轮同时变化了材质、形变和湿路效果，不能把改善归因给单一变量。

## 输入与核验

沿用项目原创的 Crosshaul、Deadline、Tandem 和 Recoil。原始素材、时码、镜头选择和摘要见[清单](evidence/media.json)、[剪辑表](edit/cuts.tsv)和[上一轮模型来源](../2026-12-21-recoil/models/README.md)。外部参考 BV1W6yHzhEDa 只沿用[导演拆解](../2026-12-18-vault-study/script.md)第 10、14、24–26 场。历史记录为 852 × 480，30 帧/秒，约 670.34 秒，SHA-256 为 2ee8658cd58c83166d0b53c8514c866254d1dd6cd57928173a866530a22a0982。本轮没有用原片作为生成输入、剪入成片或重新分发。

- 沿用 480 赫兹物理积分缓存。两机位各渲染 690 个不同时刻，2016 × 936 采样后缩至 1344 × 624。主镜头 120 帧/秒，5.75 秒。五倍慢放逐帧复用母片，以 24 帧/秒播放 28.75 秒。完整剪辑为 24 帧/秒，取母片每第五帧。模型生成的视频为 24 帧/秒，原生 120 帧只指碰撞段的三维曝光。
- 核验[时码和事件](evidence/timing.json)、[声音负载摘要](evidence/audio.json)、[相机](evidence/camera.tsv)、[主机位](evidence/render.json)、[侧机位](evidence/side.json)。检查所有交付文件的解码帧与相邻重复，另查[上版运动](evidence/previous.tsv)与[本版运动](evidence/current.tsv)。自动检查不代表感知上完全没有穿帮。
- 全片各镜首、中、尾复核页 [一](evidence/proof-1.jpg) · [二](evidence/proof-2.jpg) · [三](evidence/proof-3.jpg) · [四](evidence/proof-4.jpg)。[慢放摘帧](evidence/slow.jpg)另列。

## 执行、成本和复跑

[任务回执](evidence/jobs.json)保留每项的种子、输入、时长及哈希。[提示词全文和参数](prompts)与[生成脚本](worker)一并保存。视频使用 MiniMax-H3 的 fl2va 模式，4 步。街区、河岸、警车使用首帧，直接碰撞对照另加尾帧。MiniMax-H3-Image 使用 6 步。远端用 SGLang 逐层卸载，单卡单任务，两个进程都已关闭。服务端权重的精确提交号未取得。

按完整回执计 10 项成功，6 张图和 4 条视频，未发现重复任务。视频请求 18 秒，实际 479 帧共 19.96 秒。视频任务用时合计 381 秒，静帧合计 44 秒，不含加载与传输。直接生成碰撞 1 条内容退回，另 3 条只作局部素材。两轮完整编码，中间另有局部返工。最终两机位渲染为 Apple M5，分别 32.89 和 33.25 秒。**新增实拍级通过 0 秒，实付未知。跨模板待验证。**

用户仅提供修改意见和已有计算资源。主代理设计实验、编写提示词、复核画面、选择素材及判断退回，另有独立代理参与形变实现。程序执行推理、取样、形变、渲染、剪辑与解码。没有单独调用 GPT-6.3-Astra 导演，也没有真人逐帧修图或观众验收。若能在同一几何轮廓上稳定生成多角度车底、钢化玻璃脱落和车顶折皱，且两机位接触时刻一致，再重开写实验收。

复用已提交生成素材可跳过远端推理。需要上一轮的车型缓存、光照、路面、砌体纹理、各镜头源文件和求解缓存。详见 [Recoil 依赖](../2026-12-21-recoil/README.md) 与 [场景代码](stage)。本机使用 Python 3.11、NumPy、OpenCV、ModernGL、Pillow 及 FFmpeg。接触缓存与场景资产由本机读取。运行以下命令会重新渲染并检查两个机位与整片。

```bash
bash research/2026-12-21-emulsion/edit/make.sh
```
