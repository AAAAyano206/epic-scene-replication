# Rebar 第二轮 · 让 H3 按接触和结构约束重绘

[同刻三路原速](outputs/neural.mp4) · [四倍慢放](outputs/neural-slow.mp4) · [第一轮证据和素材署名](README.md)

**两条均否决。** 固定 B3 同一物理状态、同一摄影机、同一首尾帧和同一个种子，只调模型内部的结构约束系数。加强约束是否足以在保留车体与火星接触关系的同时恢复摄影感？F24 两条都把火光画到离地的底盘，单这一处就无法通过。控制系数不能充当物理正确性的保证。

| 试验 | 四秒 | 四倍慢放 | 解码器完整返回 | 过程 |
|---|---|---|---|---|
| B3 结构输入 | [引导片](outputs/nested.mp4) | [引导慢放](outputs/nested-slow.mp4) | [原生前景](outputs/nested-120.mp4) | [部件控制图](evidence/control.npz) |
| C 弱约束 0.26 | [原速](outputs/loose.mp4) | [慢放](outputs/loose-slow.mp4) | [107 帧](takes/loose.mp4) | [设置](evidence/loose-settings.json) · [步进](evidence/loose.ndjson) |
| D 强约束 0.94 | [原速](outputs/locked.mp4) | [慢放](outputs/locked-slow.mp4) | [107 帧](takes/locked.mp4) | [设置](evidence/locked-settings.json) · [步进](evidence/locked.ndjson) |

## 同一引导上的差异

- C 在 F17 左右车尾出现双层轮廓，F24–40 轮轴、排气与底板结构被重写，金库门盘隐去。F70 和尾帧车体上有无来源的亮斑。D 保住了较多底盘和锁盘特征，F24 仍出现孤立焰光。生成后没有贴回旧画面，也没有删去中间帧。
- [本机计算](programs/fidelity.py)使用 B3 的部件可见区域，逐帧求引导边缘到输出最近边缘距离的 90 分位数，表中取跨帧中位数，单位像素。局部特征位移用前后向一致的 Lucas–Kanade 光流中位数。它们反映细节丢失和偏移，不等于物体质心误差。左门只统计 F12–28 的 17 帧。F37–38 被挡，无法用最终画面证明旧伤冻结。

| 版本 | 警车外轮廓 | 金库内部及轮廓 | 左门 | 车轮 | 触地 F39–55 特征偏差 | 滑行 F56–95 |
|---|---:|---:|---:|---:|---:|---:|
| [C](evidence/match-loose.json) | 7.165 | 56.618 | 7 | 5 | 2.814 | 1.951 |
| [D](evidence/match-locked.json) | 3 | 12.897 | 3 | 4 | 1.469 | 0.817 |

另一台主机在中央处理器上用同一算法复算了 [B](evidence/second-steel.json)、[C](evidence/second-loose.json) 和 [D](evidence/second-locked.json)。C/D 的金库结果为 56.569/12.101 像素，方向一致，平台间并非逐值相等。这次没有留出新种子和新场景，跨模板待验证。

## 如何生成

[控制图构建](programs/controls.py)从 B3 最近表面、车轮与左门、深度跳变和五个相邻物理采样的实际接触位置得到三路引导。图中身份场为前景占据，损伤场为边界和敏感部件的并集，旧伤记忆来自三维网格。它们不足以单独区分每个零件。MiniMax H3 经 SGLang 的 fl2va 路径使用[首帧](evidence/hero.png)、[尾帧](evidence/end.png)、[完整提示词](programs/shot.txt)和 B3 视频。种子 9652259，14 步。[推理代码](programs/constraint.py)在每步按噪声水平估计清晰视频残差，分离低频和高频，在 32 × 24 × 42 的时空网格按三路控制修正速度预测，末步权重为零。未更新权重。输入摘要见 [C](evidence/loose-inputs.txt) 和 [D](evidence/locked-inputs.txt)。

第一台主机两张空闲 RTX 5090 各提交一次，两条各 269 秒，去噪约 228 秒。另一台八卡有既有负载，承担动力学复跑和指标复算。两次客户端均非零退出，核对原请求编号、14 条步进、每条 331333632 字节解码流及视频摘要后恢复两条，未重复采样。原始 1344 × 768、24 帧每秒，107 帧含尾部填充。展示取连续前 96 帧，去掉上下各 72 像素，1344 × 624。两条共展示 8 秒，无音轨。慢放只改时间戳，[逐帧解码哈希](evidence/neural-audit.json)一致。实付未知，内容失败两条，合格 0 秒。代理审片，未做真人盲评或独立 Astra 验收。

下一步只允许 H3 提供各类材料亮度和颜色响应，禁止生成端重画车身和火光。保持四秒，任何接触错误、原伤漂移或明显渲染感均停止扩片。
