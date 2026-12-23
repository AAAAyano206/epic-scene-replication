# G44　真实材质统计能否减轻车辆建模感？

[H3 同种子四屏](outputs/paired-0.mp4) · [碰撞慢放](outputs/paired-0-slow.mp4) · [H3 单片](outputs/finish-3.mp4) · [单片慢放](outputs/finish-3-slow.mp4) · [逐帧对照](outputs/finish-3.jpg)

**真实材质监督给视频带来的改善有限，六条都未通过。** 上排为 G42 C 和 G43，下排为本轮三维条件和最终模型输出。三维条件的白漆和轮胎改善没有等幅进入生成片，底盘仍像几块平板，倒扣着地时缺少受力变形。下列第一组链接展示三维条件本身，文末是实际 H3 视频及逐种子评估。

[选择版原速](outputs/surface.mp4) · [原生 120 时刻](outputs/surface-120.mp4) · [四倍慢放](outputs/surface-slow.mp4) · [G38 与选择版对照](outputs/compare.mp4) · [对照慢放](outputs/compare-slow.mp4) · [六个时刻与六倍差值](outputs/review.jpg)

**材质子实验通过，四秒联合验收未通过。** 弱版将五类可见表面的验证误差均值从 **10.526 降到 10.169**，相邻时刻变化的第 95 百分位从 **15.963 降到 13.794**。真实钢制底盘的误差从 9.703 增到 10.442，仍在预先设定的 0.8 容差内。强版的平均误差也下降，但底盘误差升到 11.410，超过保护门槛，因而判退。

选择版只改变车身材料内部的亮度与低频环境色。车辆、金库、路面、接触、翻滚和滑行像素位置来自 G38 同一条 480 时刻物理源。原速及慢放能看出轮胎硬高光减弱，白漆和底盘反射略有方向，整片仍有明显三维渲染感。玻璃缺少同车同步透射监督，黑漆在最终验证上退步，车顶压溃也没有因此变真实。本轮不晋级为完整四秒父版，`surface.mp4` 只作为下一轮 H3 的外观条件。

## 单一问题与否决项

本轮只回答一个问题。在 G37 真实底盘和 G38 光照版的几何、时间、机位与编码尺寸固定时，使用实拍材质统计学习的部件响应，能否改善可见车辆材料，同时不损伤真实底盘与时序。

以下任一项成立就拒绝该强度。

- 五类表面的验证误差均值没有下降。
- 真实钢制底盘误差相对 G38 增加超过 0.8 个 8 位亮度级。
- 相邻时刻变化第 95 百分位超过 G38 的 1.12 倍再加 0.2。
- 改动落到材料掩码之外，或原速出现可见轮廓漂移、闪烁、过曝和新结构熔合。
- 实际画面仍无法通过四秒联合摄影与物理验收。

H.264 会改变未选中宏块，解码后的材料外平均差约 1.32，因此只作编码诊断。生成前的逐帧检查要求材料外字节最大变化为零。它由 [训练与渲染程序](programs/learn.py) 内部断言。

## 真实监督与训练方法

教师统计沿用 [G26 冻结观测](../g26-material/evidence/observations.json)。来源是用户提供的金库追逐参考片，只在本地读取。公开仓库保留时码、区域、分位数与哈希，没有分发原片或像素。训练样区来自多个车辆、角度和光照，影片本身经过调色和特效，不能当作实验室反射率测量。

| 表面 | 训练样区 | 验证样区 | 训练内留一误差，基准 → 模型 | 是否进入模型 | 冻结验证误差，基准 → 模型 |
|---|---:|---:|---:|---|---:|
| 黑漆 | 7 | 1 | 5.399 → 4.146 | 是 | 2.785 → 4.975 |
| 玻璃 | 6 | 2 | 15.665 → 20.459 | 否 | 11.150 → 14.950 |
| 轮胎 | 4 | 2 | 6.753 → 1.053 | 是 | 5.577 → 1.773 |
| 白漆 | 2 | 3 | 23.129 → 1.886 | 是 | 22.369 → 11.346 |

材料是否启用仅由训练样区内部的留一交叉验证决定。验证样区在确定启用项之后才计算，属于冻结验证集，未声称独立盲测。黑漆在训练内通过、验证退步，完整保留为泛化失败。玻璃在训练内就失败，模型使用恒等亮度响应，只允许视角相关的低频环境色进入。

[训练程序](programs/learn.py) 在每个样区去掉自身中位亮度，学习 65 节点的单调分位响应。这样保留当前镜头的曝光，只改变材料内部的对比度形状。G31 的四类投影缓冲提供黑漆、玻璃、轮胎和白漆位置。G37 的真实底盘可见性和视角缓冲覆盖其上的旧底盘标签，将其单独记为第五类。

低频环境色取自 [G41 实拍街景物理源](../g41-bridge/outputs/street-120.mp4)。程序先把画面缩到八分之一，再低通并恢复尺寸，只将色度按 3.5% 至 10% 的视角权重送入反射材料内部。没有复制街景纹理、车辆像素或参考片局部。街景摄影来自 Blanco-Claraco、Moreno-Dueñas 和 González-Jiménez 的 [Málaga Urban Dataset](https://www.mrpt.org/MalagaUrbanDataset)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。Extract 04 左目 549–644 已在 G41 裁切、重投影和调色。地面摄影纹理来自 Poly Haven，CC0。

## 两个强度的实际结果

| 版本 | 强度 | 五类误差均值 ↓ | 黑漆 | 玻璃 | 轮胎 | 白漆 | 钢制底盘 | 时序 P95 ↓ | 结论 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| G38 基准 | 0 | 10.526 | 1.278 | 13.948 | 5.842 | 21.859 | 9.703 | 15.963 | 基准 |
| [弱版](outputs/weak.mp4) | 0.38 | **10.169** | 1.723 | 12.086 | 5.443 | **21.151** | **10.442** | 13.794 | 选择 |
| [强版](outputs/strong.mp4) | 0.70 | 10.262 | 2.517 | **10.179** | **5.212** | 21.992 | 11.410 | **12.379** | 底盘超限 |

[弱版慢放](outputs/weak-slow.mp4) · [强版慢放](outputs/strong-slow.mp4) · [首次未分离选型的失败记录](evidence/initial-audit.json) · [最终验证](evidence/audit.json) · [训练、哈希与逐帧范围](evidence/training.json) · [选择记录](evidence/selection.json) · [交付媒体哈希与完整解码](evidence/delivery.json)

首轮直接使用冻结验证来决定是否启用材料，方法不成立。返工后改为训练内留一交叉验证，再用冻结验证报告泛化结果。[首次训练记录](evidence/initial-training.json) 保留这个失败过程。弱版和强版均重新渲染，没有复用首轮画面。

## 输出、运行与限制

输入是 1344 × 624、120 时刻每秒、四秒的 G38 真实底盘光照版。弱版和强版各重新计算 480 个时刻，运行约 66 秒。选择版 `surface-120.mp4` 保留 480 帧。`surface.mp4` 每五帧取一帧，得到 96 帧、每秒 24 帧。`surface-slow.mp4` 将同一批 480 帧按每秒 30 帧播放，时长 16 秒，没有插帧。输出无声。

以上材质训练和渲染在本地完成，联合视频推理另计。用户没有准备掩码、选强度或逐帧操作。代理编写模型、运行训练、检查验证结果和选择弱版。没有独立真人盲评，跨模板待验证。

当前监督不能恢复空间变化的高光形状、玻璃后的真实街景、同车型漆层参数或真实钢材双向反射分布。白漆只有两个训练样区，交叉验证很容易乐观。`surface.mp4` 可以帮助 G43–G46 隔离外观条件，不能证明建模感已经解决。

## 复跑

在仓库根目录运行以下命令。

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=3 python3 research/2026-12-23-forge/g44-surface/programs/learn.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=3 python3 research/2026-12-23-forge/g44-surface/programs/audit.py \
  research/2026-12-23-forge/g44-surface/outputs/weak-120.mp4 \
  research/2026-12-23-forge/g44-surface/outputs/strong-120.mp4
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=3 python3 research/2026-12-23-forge/g44-surface/programs/deliver.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=3 python3 research/2026-12-23-forge/g44-surface/programs/verify.py
```

## 把选择版当成外观条件，验证能否传到视频

与 [G43](../g43-motion/README.md) 的六个种子一一配对。两次采样器内容哈希相同，继承其 14 步、0.62 锚定、3.8 流偏移、首尾图、[全文提示词](../rsi/shot.txt)、0–4 秒时码、受保护区、同种子父状态、物理条件和裁切方案。唯一输入变更是将 G38 替换为本轮弱档，保留每张卡上的原 G38 编码，二者差值作为独立材质增量。六份缓存逐一核对，实际写入日志见 evidence 下每条同名记录。[生成规则](evidence/finish-revision.json) · [对照规则](../g43-motion/evidence/split-revision.json)

三条复验对比 G43。黑漆误差 1.878 → 1.736，白漆 18.698 → 18.614，轮胎反而从 2.470 增至 2.510。生成片和材质训练分别使用原视频评价器与分材质统计，不直接比较两套误差的绝对值。落顶从 5.464 降至 4.864 像素，翻滚却从 16.805 升至 19.270，结构投影从 0.0896 降至 0.0658。第 31–38 帧管路边缘不稳定，第 45–51 帧车顶离地感仍明显。滑行段连续 41 个帧间隔都能跟踪，但运动在持续并不代表滑行轨迹对齐。[相邻帧核验](evidence/finish-velocity.json)

继续条件为控制器能在采样时保住底盘和车顶接触，同时在生成片上降低材质误差。训练与材质预览成本见上，六张 RTX 5090 上的 MiniMaxAI/MiniMax-H3 任务单列如下。模型输出每秒 24 帧，慢放用相同 96 帧播放，无插帧。代理复核，未经人工验收。跨模板待验证。

### G44 材质进入 H3

[复验 1 四屏](outputs/paired-0.mp4) / [慢放](outputs/paired-0-slow.mp4) · [复验 2 四屏](outputs/paired-1.mp4) / [慢放](outputs/paired-1-slow.mp4) · [复验 3 四屏](outputs/paired-2.mp4) / [慢放](outputs/paired-2-slow.mp4)

| 种子 | 单片 | 翻滚 / 落顶 / 滑行 | 外缘 / 轮心 / 接触 / 滑行偏移 | 结构投影 | 首差帧 | 原规则否决项 |
|---|---|---:|---:|---:|---:|---|
| 9652971 | [原速](outputs/finish-0.mp4) / [慢放](outputs/finish-0-slow.mp4) | 15.51 / 6.39 / 7.00 | 0.896 / 0.407 / 3.505 / 0.840 | 0.105 | 18 | slide, vault, roll-repaint, precontact-change, outside-peak, roll-registration |
| 9652972 | [原速](outputs/finish-1.mp4) / [慢放](outputs/finish-1-slow.mp4) | 35.91 / 4.39 / 4.00 | 1.083 / 0.587 / 2.904 / 0.757 | 0.071 | 18 | roll, slide, roll-repaint, precontact-change, outside-peak, outside-total, new-edges, roll-registration |
| 9652973 | [原速](outputs/finish-2.mp4) / [慢放](outputs/finish-2-slow.mp4) | 35.52 / 5.00 / 4.30 | 1.032 / 0.736 / 4.216 / 0.909 | 0.049 | 18 | roll-repaint, precontact-change, outside-peak, outside-total, new-edges, roll-registration |
| 9653171 | [原速](outputs/finish-3.mp4) / [慢放](outputs/finish-3-slow.mp4) | 15.28 / 4.20 / 5.00 | 1.335 / 0.664 / 5.819 / 0.739 | 0.080 | 18 | slide, vault, roll-repaint, precontact-change, outside-peak, outside-total, lost-underbody-detail, roll-registration |
| 9653172 | [原速](outputs/finish-4.mp4) / [慢放](outputs/finish-4-slow.mp4) | 29.13 / 5.00 / 5.20 | 1.223 / 0.441 / 3.023 / 0.755 | 0.048 | 18 | roll-repaint, precontact-change, outside-peak, outside-total, lost-underbody-detail, roll-registration |
| 9653173 | [原速](outputs/finish-5.mp4) / [慢放](outputs/finish-5-slow.mp4) | 13.39 / 5.39 / 5.00 | 1.144 / 0.429 / 4.657 / 0.748 | 0.069 | 18 | slide, car, roll-repaint, precontact-change, roll-registration |

6 次提交全部回收到完整的模型像素和记录。封装客户端非零退出 6 次，检查原始任务后原地回收。六个任务合计 1592 秒，第一条开始到最后一条完成 268 秒，不含冷启动、传输和审片。样本 24 秒，合格 0 秒，实付未知。

[同刻放大](outputs/finish-3.jpg) · [底盘专查](outputs/finish-transfer.jpg) · [结构](evidence/finish-transfer.json) · [局部运动](evidence/finish-anchors.json) · [原规则](evidence/finish/gate.json) · [跨代否决](evidence/finish-guard.json) · [原始帧](evidence/finish/rgb.json) · [实际采样器](programs/finish.py) · [修改内容](programs/finish.diff)

原规则命中否决的样本 6/6。额外检查中有 5/6 丢失过往单项收益，0/6 可进入下一步。三个复验样本的均值如下。

| 指标 | G33 | G42 C | 这次 |
|---|---:|---:|---:|
| 翻滚 | 22.914 | 30.012 | 19.270 |
| 落顶 | 5.664 | 6.373 | 4.864 |
| 滑行 | 4.405 | 4.997 | 5.065 |
| 轮胎 | 3.938 | 4.181 | 3.931 |
| 门板 | 2.565 | 2.465 | 2.465 |
| 金库 | 9.728 | 9.761 | 9.588 |
| 接触外亮点 | 262.333 | 230.333 | 303.000 |
| 接触区亮点 | 526.333 | 509.333 | 631.333 |
| 轮胎分布 | 2.473 | 2.468 | 2.510 |
| 玻璃分布 | 15.805 | 15.825 | 15.851 |
| 黑漆分布 | 1.883 | 1.851 | 1.736 |
| 白漆分布 | 18.717 | 18.730 | 18.614 |
