# Fulcrum 第二轮 · 左门稳定性为什么在生成后丢失

[C 原速](outputs/panel.mp4) · [C 四倍慢放](outputs/panel-slow.mp4) · [D 原速](outputs/lock.mp4) · [D 四倍慢放](outputs/lock-slow.mp4) · [B/C/D 同步](outputs/retake.mp4) · [同步慢放](outputs/retake-slow.mp4) · [局部慢放](outputs/retake-detail-slow.mp4)

**加大左门潜空间修正强度无效。** [原检查](plan.md)要求左门最少五次可靠配准。输入有七次，输出只剩两次和一次。F35–38 门皮的亮褶和窗线仍在变，无法确认旧伤冻结。继续保留较轻的 C 作实验基线。整镜未通过。

| 同镜同刻 | [B](outputs/load.mp4) | C | D |
| --- | ---: | ---: | ---: |
| F31–38 可靠配准数／7 | 4 | 2 | 1 |
| F84–95 车尾相对路面位移，像素／帧 | 10.64 | 10.49 | 10.28 |
| 另一台机器同段复测 | 10.69 | 10.35 | 10.27 |
| 有载支点附近可测橙光帧数 | 28 | 29 | 28 |
| 最近受力支点到最亮橙光的距离中位数，像素 | 3.92 | 4.82 | 5.02 |
| 橙光超过 30 像素／全卸载仍亮，帧 | 2 / 0 | 2 / 0 | 2 / 0 |

## 变量、观察与复跑

- 两个版本共用[同一引导](outputs/panel-guide.mp4)。[车门](programs/panel.py)在 F31 记录车门表面，后续逐帧投影四角，向五个车体锚点的相似变换收敛 77%，保留局部低频光照并避开暗部遮挡。[街景](programs/bay.py)从 F38 起重投影桥面线条和护栏，沿用上轮金库深度层与车顶支点。B 到 C 包含多项修正。
- [唯一的 C/D 变量](programs/newshot.py)是 D 将左门 180 个潜空间位置的修正系数乘以 1.85。其余沿用[第一轮](README.md)的原创输入、首帧、四秒截取、曝光、时钟、采样参数、提示词和模型。没有新外部素材。两个引导文件逐字节相同。[输入检查](evidence/panel-guide-surface.json) · [C 成片](evidence/panel-surface.json) · [D 成片](evidence/lock-surface.json)
- [窗框测量](evidence/panel-lock-roof.json)显示 C、D 在 F49–56 的上下相对位移差低于 0.1 像素。两版倒扣后均持续移动，最后一帧间隔还有 5.63、5.79 像素的车路相对运动。接地火光偏暗，车顶形变读起来仍像整体起伏。远处金库离开警车，但轮胎后的金库底边缺少可信接地影。湿路反光保留，不能通过材质和遮挡验收。
- 运行 `python programs/newshot.py`，按上一轮工位流程以 panel、lock 为任务名生成，之后按原方式运行 measure.py、motion-check.py、aperture.py 和 `python programs/review.py retake`。时间从 F0 起。所有慢放只改时间戳，96 帧，24 降至 6 帧／秒。[C 原始流转码](takes/panel.mp4) · [D 原始流转码](takes/lock.mp4) · [核验](evidence/retake-audit.json)
- 两张空闲 RTX 5090 并行运行 MiniMax H3，另一台服务器用中央处理器复算，未占用其他任务的卡。两次提交，各 266 秒，均在产出完整像素后客户端报错，逐一按原任务回收 107 帧，无重提。两条有效文件共 8 秒，内容失败 2 条，合格 0 秒，实付未知。代理决定投影、阈值和保留哪一版，脚本生成与量测。用户无需额外操作。无人工验收，未调用独立 Astra，跨模板待验证。
