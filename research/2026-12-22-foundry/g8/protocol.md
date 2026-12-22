# 同一镜头的配对方法

只看四秒。看车顶接地是否有先后、倒扣是否压实、离载后旧伤是否继续变形、车轮及后围能否在遮挡后辨认。保留 [Light](../../2026-12-22-negative/outputs/final.mp4) 的摄影质感。所有研究片都是项目自己的生成输出，未剪入外部电影素材。历史实拍参考只用于定义要求，没有作为此批输入，也未分发。

## 来源与时间

- [首帧](../../2026-12-22-keelson/inputs/hero.png)、[尾帧](../../2026-12-22-keelson/inputs/end.png)、[引导](../../2026-12-22-keelson/inputs/held.mp4)、[载荷](../../2026-12-22-rsi/g1/inputs/load/gates.npz)和[提示词](../worker/timing.txt)共同定义基线。[输入清单](evidence/inputs.json)包含尺寸、散列与来源。G10 单独改变引导时钟，同步移动对应的载荷条件。
- 三维物理回放 120 Hz，时间相位见 [phase.csv](../../2026-12-22-keelson/evidence/phase.csv)。生成帧为 24 FPS。前 96 帧从 0.000 至 3.958 秒，不含末尾 11 帧。统一从 1344×768 上下各切去 72 行边界。慢放只改播放时钟。H3 的时间块标记约为其对应输入画格，不代表逐帧定位精度。
- 四宫格按左上 Light、右上 G4 原载荷、左下本轮对照、右下本轮候选排列。局部双画面共用从对照提取的移动裁框。以全画面判断镜头和运动，局部片帮助找穿帮。

## 计算与验收

```mermaid
flowchart TD
    A[同一首尾帧、提示词、随机种子] --> B[原载荷重复采样]
    A --> C[跨帧部件关系写入注意力输出]
    C --> D[同一算子换成学习权重]
    B --> E[换成连续相位引导]
    C --> F[诊断与论文特征]
    D --> F
    E --> F
    F --> G[合成车顶边缘修正程序]
    G --> H[与重跑的固定权重父版配对]
    H --> I{机器筛选与独立审片均通过}
    I -->|通过| J[三个留出种子再验证]
    I -->|失败| K[保留失败影片与诊断 禁止扩片]
```

按[预登记](plan.md)只改单一主变量。每轮沿用[诊断和比较规则](../judge/README.md)，保留 [G4](../g4/README.md) 原始对照。以画面帧号 0、8、13、17、21、25、31、36、38、40–45、47、50、54、60、66、75、84、90、95 做匿名帧表。独立代理不读文件名映射与分数。抽帧不能代替连续播放。共同点统计使用第 40 帧起的固定网格，只保留两片均能连续跟踪至第 55 帧的点，算仿射拟合后各帧第 90 百分位残差的中位数。图像光流不反映力学真值。部分表面不可见时记作不可判。

## 复跑

依赖和上游开源范围见[工位说明](../worker/README.md)。使用独立副本，将本目录的 video-defaults.py、guidance.py、constraint.py、intervention.py 和 test-hook.py 置于 worker。部署前检查 SGLang 入口和张量布局。具体版本见[运行记录](evidence/runtime.json)。

1. 在 foundry 目录运行 `python g8/bind.py g8 anchor`。将 programs 里的同名 .py 和 .attn.npz 放入 clips。其 .npz 和视频及解码流分别沿用 load.npz、held.mp4 与 held.rgb。先在空闲设备运行 `python worker/test-hook.py anchor`。真实生成使用 `bash worker/job.sh 空闲卡号 ref8 load 9652242` 与 `bash worker/job.sh 另一空闲卡号 anchor anchor 9652242`。
2. G9 保持 Python 算子相同，绑定额外的 learned.npz 作为最后一个参数。G10 只提供同名的运动引导及同步条件，不带注意力算子。G11 用带分项计量的 intervention.py，生成前检查编译结果。所有轮次按原任务标识恢复和导出，无回执或不完整的任务不得计成功。
3. 先复算双向光流、视频完整性、区域测量与诊断，再按轮次用 `python g8/media.py g8 ref8 anchor` 和 `python g8/audit.py g8 ref8 anchor` 复核。光流文件均放在同一临时目录，含 Light 及 held 的 light-flow.npz 和 guide-flow.npz。运行 `python g8/kinematics.py g8 临时目录 ref8 anchor` 与 `python g8/common.py 临时目录 g8 ref8 anchor` 复算运动。其他轮次将最后的轮次及两路文件主名按表替换。
