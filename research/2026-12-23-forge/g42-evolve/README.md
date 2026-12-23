# G42　连续两次自动改写采样器，能否保住过去的收益？

[本地同步审片页](review.html) · [同种子四屏原速](outputs/paired-0.mp4) · [四屏慢放](outputs/paired-0-slow.mp4) · [B 单片](outputs/retain-3.mp4) · [B 慢放](outputs/retain-3-slow.mp4)

左上为重新生成的 G33 父版，右上为 G41 联合条件，左下为第一次自动修改，右下为系统读完第一次结果后的第二次修改。另有 A 的对照，其中左下是街景参考，右下是 A。审片页在拉取 Git LFS 大文件后本地打开，可切换种子、原速与慢放，暂停后用左右键走帧。

**未通过，继续保持四秒。** [C 单片](outputs/direct-3.mp4) · [C 慢放](outputs/direct-3-slow.mp4) · [B 与 C 的四屏对照](outputs/metal-0.mp4) · [四屏慢放](outputs/metal-0-slow.mp4) · [第 31–38 帧局部对照](outputs/direct-transfer.jpg)。这组对照左上是原父版、右上是 G38 目标结构、左下是 B、右下是 C。看第 34 帧的横梁和弯管，再看第 38 帧靠近车尾的轮胎边缘。

**能自动判退和连续改写两次，还没有实现持续正向改进。** 两次自动返工都把真实结构改动压回旧版。额外诊断 C 让底盘出现新的结构，同时扩大了翻滚区的差异。三组共提交并回收 18 条 H3 四秒片，72 秒样本，合格 0 秒。全部原速、慢放、逐条否决原因、技术和成本见下表与分组记录。

## 复验结果放在一起看

三条同种子复验的均值。动作单位为像素，接触外亮点为每条的累计数。最右列用全部六条检查上一代收益是否丢失。结构列是相对 G33 改变量的带通投影，详见 [G41 实验](../g41-bridge/README.md)。它不能解释为保留百分比。

| 版本 | 翻滚 ↓ | 落顶 ↓ | 滑行 ↓ | 接触外亮点 ↓ | 结构投影 | 原规则有否决 | 丢过旧收益 |
|---|---:|---:|---:|---:|---:|---:|---:|
| G33 父版 | 22.91 | 5.66 | 4.41 | 262.33 | 0 | — | — |
| G41 联合 | 24.37 | 6.19 | 4.74 | 154.00 | 0.0101 | 6/6 | 5/6 |
| G42 A | 25.10 | 5.40 | 5.62 | 262.67 | 0.0051 | 6/6 | 6/6 |
| G42 B | 24.58 | 5.88 | 5.07 | 252.67 | 0.0041 | 6/6 | 6/6 |
| G42 C | 30.01 | 6.37 | 5.00 | 230.33 | 0.2096 | 6/6 | 6/6 |

同刻底盘放大图可查看 [G41](../g41-bridge/outputs/bridge-transfer.jpg)、[A](outputs/adapt-transfer.jpg)、[B](outputs/retain-transfer.jpg)、[C](outputs/direct-transfer.jpg)。每张图按列依次为旧几何、新几何、同种子生成父版和本轮输出。逐帧投影见 [A 数据](evidence/adapt-transfer.json)、[B 数据](evidence/retain-transfer.json)、[C 数据](evidence/direct-transfer.json)。

## 自动改写与额外诊断的边界

- [A 的决策记录](evidence/adapt-choice.json) 在 432 组中保留 144 组，帕累托前沿 26 组，实际生成 1 组。执行算子为 `collar`、`conservative`、`slide-lock`、`late-only`。
- [B 的决策记录](evidence/retain-choice.json) 在 432 组中保留 108 组，帕累托前沿 26 组，实际生成 1 组。执行算子为 `collar`、`conservative`、`slide-lock`、`late-only`、`no-air`、`trim-motion`、`local-contact`。
- [C 的生成器](programs/structure.py) 是看过 G41 底盘失败后由执行代理增加的诊断。程序读取 G41 三个开发种子相对 G38 的结构投影，若其中位比值低于 0.1，就在 B 的预测上增加对可见金属结构的直接约束。[运行参数](evidence/direct-revision.json) 使用第 8 至 12 个潜时间格和真实可见底盘的交集，排除接触与旧伤区域，并按记忆置信度衰减。其他引导算子保持 B 的设置。此组不算为系统独立发明的第三次改进。
- [扩展历史核验](programs/direct-check.py) 对 C 应用同样规则，并逐项断言前面三轮的记录未变化。[完整结果](evidence/direct-history.json)
- A 首次本地合成测试只在滑行阶段提供可改区域，与刚生成的滑行锁互相排斥，因变化量为零在提交前中止。补充翻滚阶段的可见输入后重新验证 14 步，未修改采样算法或验收阈值。

### 如何理解两次自动返工

**A 没能守住滑行。** 每条配准均回到 0.5 像素以内，复验落顶均值优于父版，但滑行偏差从 4.41 升到 5.62，接触外亮点也回到原来的水平。第 31–38 帧底盘仍像同一块格栅。仅根据落顶或帧间配准选片会把这次退步放过去。

**B 仍被否决。** 在 A 的基础上继续压低翻滚阶段与运动同方向的修改，并重新约束触地。六条均消除了“接触前变化超限”这一项，但仍有翻滚区重绘超限。三个复验样本与父版的首个像素差延后到第 18 帧。翻滚、滑行误差优于 A，却仍差于原父版。第 35 帧排气和横梁没能分开，侧翻后的轮胎仍与底板混在一起。

两个版本都未过跨代检查。原父版只用于回归比较，原父版本身也没有达到实拍验收。小范围采样状态相同不保证解码像素相同，几何源上的左门损伤冻结也不证明模型输出的门板始终不变。

### C 改变了什么

在可见金属区域直接引导预测结果后，复验组的结构投影从 B 的 0.0041 上升至 0.2096。第 34 帧能看到原版规则格栅被管线和悬挂占据了一部分，第 38 帧仍有新旧结构交叠及轮胎边缘不清。三条复验配准峰值在 6.91 至 17.05 像素之间。替换零件本身也会改变特征点，因此不能把全部配准差解释为车辆位移。但独立的翻滚轮廓误差同样上升，车轮、车体或金库亦有否决。镜头连续播放，没有通过切镜隐藏翻滚或落地。

C 完成后，旧的原始像素核对程序因文件名前缀不在白名单中而停止。仅在 [C 的检查程序](programs/direct-pixels.py) 新增 direct 前缀，用同一批已生成的原始像素复核，未重新提交，数值计算和门槛不变。三轮所有客户端的非零退出和原返回文件的恢复情况均逐条保留。

**下一次重开的条件**　把车体外轮廓、车轮中心和接触点独立于正在替换的金属纹理跟踪。先在纯编码和解码往返中量出跨帧影响，再决定修正应进入哪一个时间格。在一致的轮廓和接触约束下，验证新零件是否仍可见，以及实拍外观能否保留。只有逐条无回退、旧伤没有继续生长、落顶压溃与滑行动作可信，才值得换场景复验。尚无证据证明真实街区重建、同车型钣金压溃或整套摄影外观已经解决。

## 为什么要做两次

上轮一旦改善局部亮点就有可能破坏翻滚。这次只验证一个问题，程序能否根据新生成画面的失败记录，修改下一轮的实际采样算法，并让第二次结果同时保住原父版和此前各版明确改善的项目。只要任一条配对触发原有否决项、复验落顶无效、旧收益丢失或视觉仍露出明显模型感，就保留旧版并拒绝扩片。

## 从证据到下一条片

1. [自动选择和改写](programs/evolve.py) 读取上一轮开发组 9652971–9652973 的逐条误差、配准、材质与否决项。A 读取 G41，B 读取 A。复验种子 9653171–9653173 只用于事后核验，以往已经用过，不能当作独立新镜头。
2. [源码生成器](../g41-bridge/programs/build.py) 将错误映射到具体算子，包括翻滚范围收缩、记忆区保护、接触区独立修正、锁定滑行、抑制运动方向的改写等。每次从 432 种权重组合起步，根据当前风险剔除不合适的配置，对剩下的组合比较运动偏离、过度回退和目标未满足程度，取帕累托前沿上归一化最坏项较小的一组。每次只有一套配置进入六次真实推理，代理评分没有充当视频验收。
3. 运行时每一步记录受控格数、记忆和预测变化量。每个新算子都要在相同输入与种子上重新生成。修改范围是 H3 内部的采样引导函数和参数，基础模型权重、物理轨迹、裁幅、首尾帧、[提示词](../rsi/shot.txt) 与[评估规则](../g41-bridge/evidence/frozen.txt)保持固定。
4. [跨代检查](programs/history.py) 除逐条复验原规则，还取 G34、G35 以及本次先前几版在同种子上获得过的单项进步。对照原父版确有改善、当前又掉出容差的项目单列在 [历史记录](evidence/history.json) 的 forgone 中。翻滚、落顶、滑行和各材质的容差为 0.5，接触外亮团峰值、累计为 24 和 40。局部最佳可能来自互不兼容的失败片，这是保守的防退步测试，不能把它理解成一条真实存在的完美父版。
5. 程序只负责受限搜索、写采样器、提交、核对、触发下一次修改和判退。问题定义、候选算子、代价公式、观察画面和结论由执行代理完成。本轮没有让系统自主发明新物理定律或重训基础模型，也未对生产分支自动替换父版。

## 同一镜头的运行条件

[完整环境、输入来源与阈值](../g41-bridge/README.md)。MiniMaxAI/MiniMax-H3，SGLang 研究服务，14 步，流偏移 3.8，锚定 0.62，六张空闲 RTX 5090 并行。每个任务原始像素 107 帧、1344 × 768，交付 96 帧、1344 × 624、每秒 24 帧，四秒无声。慢放 16 秒，按每秒 6 帧顺序播放同一批画面。未插帧。表内动作和配准单位为像素，低值较好。亮团统计为几何接触区之外的暖色像素代理值，材质为相对实拍参照的亮度分布偏差，无法单独判定真实感。

外部来源与改动沿用 [G37 资产说明](../g37-asset/README.md) 以及 Blanco-Claraco、Moreno-Dueñas 和 González-Jiménez 的 [Málaga Urban Dataset](https://www.mrpt.org/MalagaUrbanDataset)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，Extract 04 左目 549–644 裁切、重定时、重投影、调色和事故生成。路面摄影纹理来自 Poly Haven，CC0。没有输入外部电影画面。无用户额外操作，未独立调用外部导演模型，没有真人盲评。跨模板待验证。

### G42 A · 首次自动返工

[复验 1 四屏](outputs/rounda-0.mp4) / [慢放](outputs/rounda-0-slow.mp4) · [复验 2 四屏](outputs/rounda-1.mp4) / [慢放](outputs/rounda-1-slow.mp4) · [复验 3 四屏](outputs/rounda-2.mp4) / [慢放](outputs/rounda-2-slow.mp4)

| 种子 | 单片 | 翻滚 / 落顶 / 滑行误差 | 接触外亮团峰值 / 累计 | 配准峰值 | 首差帧 | 否决项 |
|---|---|---:|---:|---:|---:|---|
| 9652971 | [原速](outputs/adapt-0.mp4) / [慢放](outputs/adapt-0-slow.mp4) | 32.55 / 5.77 / 7.80 | 90 / 236 | 0.304 | 0 | roll, slide, roll-repaint, precontact-change |
| 9652972 | [原速](outputs/adapt-1.mp4) / [慢放](outputs/adapt-1-slow.mp4) | 19.91 / 5.00 / 4.00 | 159 / 402 | 0.284 | 0 | slide, roll-repaint, precontact-change, outside-peak |
| 9652973 | [原速](outputs/adapt-2.mp4) / [慢放](outputs/adapt-2-slow.mp4) | 43.72 / 5.39 / 4.10 | 209 / 484 | 0.332 | 0 | roll, roll-repaint, precontact-change, outside-peak |
| 9653171 | [原速](outputs/adapt-3.mp4) / [慢放](outputs/adapt-3-slow.mp4) | 34.19 / 4.20 / 4.36 | 27 / 62 | 0.287 | 0 | roll, roll-repaint, precontact-change, outside-peak |
| 9653172 | [原速](outputs/adapt-4.mp4) / [慢放](outputs/adapt-4-slow.mp4) | 17.24 / 7.00 / 7.50 | 43 / 219 | 0.234 | 0 | impact, slide, car, roll-repaint, precontact-change |
| 9653173 | [原速](outputs/adapt-5.mp4) / [慢放](outputs/adapt-5-slow.mp4) | 23.86 / 5.00 / 5.00 | 147 / 507 | 0.355 | 0 | roll, slide, car, roll-repaint, precontact-change |

提交 6 次，回收到 6 份完整输出。客户端非零退出 6 次，均按原任务恢复。六个任务合计 1477 秒，首个开始至最后完成共 250 秒，未计冷启动和审片。样本 24 秒，合格 0 秒。实付未知。

[逐条判定](evidence/adapt/gate.json) · [运动配准](evidence/adapt/motion.json) · [编码前摘要](evidence/adapt/rgb.json) · [细节对照](outputs/adapt-5.jpg) · [采样器](programs/adapt.py) · [源码差异](programs/adapt.diff)

复验种子的平均值如下。每项均保留逐条否决，降幅只描述本镜头。

| 指标 | 原父版 | 当前 | 差值 |
|---|---:|---:|---:|
| 翻滚 | 22.914 | 25.096 | +2.182 |
| 落顶 | 5.664 | 5.400 | -0.264 |
| 滑行 | 4.405 | 5.617 | +1.212 |
| 接触外亮点累计 | 262.333 | 262.667 | +0.333 |
| 接触区亮点累计 | 526.333 | 547.000 | +20.667 |
| 轮胎 | 2.473 | 2.453 | -0.019 |
| 玻璃 | 15.805 | 15.823 | +0.017 |
| 白漆 | 18.717 | 18.651 | -0.066 |
| 黑漆 | 1.883 | 1.905 | +0.023 |

### G42 B · 根据 A 的结果再次改写

[复验 1 四屏](outputs/paired-0.mp4) / [慢放](outputs/paired-0-slow.mp4) · [复验 2 四屏](outputs/paired-1.mp4) / [慢放](outputs/paired-1-slow.mp4) · [复验 3 四屏](outputs/paired-2.mp4) / [慢放](outputs/paired-2-slow.mp4)

| 种子 | 单片 | 翻滚 / 落顶 / 滑行误差 | 接触外亮团峰值 / 累计 | 配准峰值 | 首差帧 | 否决项 |
|---|---|---:|---:|---:|---:|---|
| 9652971 | [原速](outputs/retain-0.mp4) / [慢放](outputs/retain-0-slow.mp4) | 19.41 / 6.40 / 6.20 | 99 / 253 | 0.308 | 18 | roll, roll-repaint |
| 9652972 | [原速](outputs/retain-1.mp4) / [慢放](outputs/retain-1-slow.mp4) | 44.10 / 5.00 / 3.20 | 153 / 391 | 0.233 | 18 | roll, roll-repaint, outside-peak |
| 9652973 | [原速](outputs/retain-2.mp4) / [慢放](outputs/retain-2-slow.mp4) | 42.81 / 5.00 / 4.00 | 207 / 540 | 0.341 | 18 | roll, wheel, roll-repaint, outside-peak |
| 9653171 | [原速](outputs/retain-3.mp4) / [慢放](outputs/retain-3-slow.mp4) | 16.21 / 5.00 / 4.00 | 21 / 56 | 0.306 | 18 | vault, roll-repaint |
| 9653172 | [原速](outputs/retain-4.mp4) / [慢放](outputs/retain-4-slow.mp4) | 30.04 / 5.52 / 7.00 | 37 / 246 | 0.271 | 18 | slide, roll-repaint |
| 9653173 | [原速](outputs/retain-5.mp4) / [慢放](outputs/retain-5-slow.mp4) | 27.48 / 7.12 / 4.20 | 147 / 456 | 0.311 | 18 | roll, impact, vault, roll-repaint |

提交 6 次，回收到 6 份完整输出。客户端非零退出 6 次，均按原任务恢复。六个任务合计 1479 秒，首个开始至最后完成共 250 秒，未计冷启动和审片。样本 24 秒，合格 0 秒。实付未知。

[逐条判定](evidence/retain/gate.json) · [运动配准](evidence/retain/motion.json) · [编码前摘要](evidence/retain/rgb.json) · [细节对照](outputs/retain-5.jpg) · [采样器](programs/retain.py) · [源码差异](programs/retain.diff)

复验种子的平均值如下。每项均保留逐条否决，降幅只描述本镜头。

| 指标 | 原父版 | 当前 | 差值 |
|---|---:|---:|---:|
| 翻滚 | 22.914 | 24.579 | +1.665 |
| 落顶 | 5.664 | 5.877 | +0.213 |
| 滑行 | 4.405 | 5.066 | +0.661 |
| 接触外亮点累计 | 262.333 | 252.667 | -9.667 |
| 接触区亮点累计 | 526.333 | 497.667 | -28.667 |
| 轮胎 | 2.473 | 2.490 | +0.018 |
| 玻璃 | 15.805 | 15.809 | +0.004 |
| 白漆 | 18.717 | 18.667 | -0.050 |
| 黑漆 | 1.883 | 1.859 | -0.024 |

### G42 C · 结构直接约束验证

[复验 1 四屏](outputs/metal-0.mp4) / [慢放](outputs/metal-0-slow.mp4) · [复验 2 四屏](outputs/metal-1.mp4) / [慢放](outputs/metal-1-slow.mp4) · [复验 3 四屏](outputs/metal-2.mp4) / [慢放](outputs/metal-2-slow.mp4)

| 种子 | 单片 | 翻滚 / 落顶 / 滑行误差 | 接触外亮团峰值 / 累计 | 配准峰值 | 首差帧 | 否决项 |
|---|---|---:|---:|---:|---:|---|
| 9652971 | [原速](outputs/direct-0.mp4) / [慢放](outputs/direct-0-slow.mp4) | 30.68 / 7.59 / 6.39 | 100 / 276 | 6.877 | 18 | roll, roll-repaint, precontact-change, new-edges, roll-registration |
| 9652972 | [原速](outputs/direct-1.mp4) / [慢放](outputs/direct-1-slow.mp4) | 44.57 / 5.00 / 3.10 | 146 / 411 | 2.965 | 18 | roll, roll-repaint, precontact-change, outside-peak, new-edges, roll-registration |
| 9652973 | [原速](outputs/direct-2.mp4) / [慢放](outputs/direct-2-slow.mp4) | 35.62 / 5.26 / 4.20 | 206 / 532 | 2.252 | 18 | roll-repaint, precontact-change, outside-peak, new-edges, roll-registration |
| 9653171 | [原速](outputs/direct-3.mp4) / [慢放](outputs/direct-3-slow.mp4) | 34.19 / 4.20 / 4.00 | 19 / 52 | 12.575 | 18 | roll, wheel, vault, roll-repaint, precontact-change, lost-underbody-detail, roll-registration |
| 9653172 | [原速](outputs/direct-4.mp4) / [慢放](outputs/direct-4-slow.mp4) | 31.21 / 9.00 / 6.30 | 36 / 172 | 17.053 | 18 | impact, slide, car, roll-repaint, precontact-change, new-edges, roll-registration |
| 9653173 | [原速](outputs/direct-5.mp4) / [慢放](outputs/direct-5-slow.mp4) | 24.63 / 5.92 / 4.70 | 131 / 467 | 6.910 | 18 | roll, car, roll-repaint, precontact-change, new-edges, lost-underbody-detail, roll-registration |

提交 6 次，回收到 6 份完整输出。客户端非零退出 6 次，均按原任务恢复。六个任务合计 1482 秒，首个开始至最后完成共 251 秒，未计冷启动和审片。样本 24 秒，合格 0 秒。实付未知。

[逐条判定](evidence/direct/gate.json) · [运动配准](evidence/direct/motion.json) · [编码前摘要](evidence/direct/rgb.json) · [细节对照](outputs/direct-5.jpg) · [采样器](programs/direct.py) · [源码差异](programs/direct.diff)

复验种子的平均值如下。每项均保留逐条否决，降幅只描述本镜头。

| 指标 | 原父版 | 当前 | 差值 |
|---|---:|---:|---:|
| 翻滚 | 22.914 | 30.012 | +7.098 |
| 落顶 | 5.664 | 6.373 | +0.709 |
| 滑行 | 4.405 | 4.997 | +0.592 |
| 接触外亮点累计 | 262.333 | 230.333 | -32.000 |
| 接触区亮点累计 | 526.333 | 509.333 | -17.000 |
| 轮胎 | 2.473 | 2.468 | -0.005 |
| 玻璃 | 15.805 | 15.825 | +0.020 |
| 白漆 | 18.717 | 18.730 | +0.013 |
| 黑漆 | 1.883 | 1.851 | -0.031 |
