# Prism 操作记录 · 从光照卡片到 H3 输出

[预登记](plan.md) · [项目技术架构](../../docs/virtual-production/workflow.md) · [画面控制](project.py) · [逐帧审片](review.html)

## 一个镜头用到了哪些棚拍能力

[东方影都五号棚](https://www.moviestudios.cn/place/detail/27.html)的虚拟拍摄、空间采集和现场监看给了这次试验三个具体问题。摄影机移动时，车身会收到街景的颜色吗？近物与远物反射的位移会分开吗？接触的时间、位置和损伤历史能不能跟到最终画面？

| 棚拍环节 | 这次做了什么 | 证据和边界 |
| --- | --- | --- |
| 虚拟拍摄与互动光 | 在同一引导里取建筑暗部和天空的颜色。用 13 个时刻的八点轮廓分离警车，排除强高光后给车身加冷暖扫光。 | [B 输入与差异](evidence/flat.jpg)。轮廓是执行代理设的粗遮罩。色彩来自 Light 衍生的生成画面，未采集真实灯场。 |
| 空间分层与回投 | 用等效焦距 1,120 像素和近车、路面、远景的相对距离求光带差分视差。湿路接收当前画面向下投影的模糊倒影。 | [C 输入与差异](evidence/depth.jpg)。横移为假设的虚拟光卡运动，仅投影光和倒影，主摄影机未另做运动。没有测量出街区绝对深度、隐藏面或新机位。 |
| 物体跟踪与三维接触 | 用同一时钟下的刚体旋转矩阵把车顶局部压溃量变成屏幕位移。近地网格接触点校正锚点，损伤历史驱动顶梁附近的位移场与接触暗部。旧伤保留首个可用视角的高频细节，重新计算照明。 | [D 输入与差异](evidence/shell.jpg)。沿用已有三维求解，胶片平面锚点为人工估计。车顶位移场有软边，并非材料有限元或完整车身重渲染。 |
| 数字影像管理和监看 | 记录 0 起算帧号、母片和条件散列、14 步修正值、全帧解码和原慢放一致性。 | [源文件散列](evidence/sources.json) · [输入预览](outputs/projection.mp4) · [成片检查](evidence/media.json)。只有一个观察角度，不能充当独立见证摄影机。 |
| 面捕、人体动捕、三维扫描与实景灯墙 | 本镜头没有可辨认的驾驶员表演，没有采集实景多视角和灯墙数据。 | 不给乘员、扫描、3DGS 重建、硬件延迟或 LED 屏色彩还原打分。 |

A 也保有先前的三维运动和门控。B、C、D 检验在相同基底上的增量。D 比 C 同时多了车顶与旧伤两项联动，不能据此分开归因。D 的旧伤约束只覆盖 F32–38 的可见四边形，最多借用 78% 的局部高频，不能保证模型在背面或片尾仍保持原有伤痕。原始侧损在物理时刻 81 后冻结。车顶表面在时刻 233 后冻结，世界位姿继续变化。F40–47 期间历史压溃量由约 1 厘米增加到约 19 厘米。这是控制量，不能当成从生成片中测得的厘米值。

## 接线与时钟

```mermaid
flowchart LR
  G["Light 衍生画面与 G10 时钟"] --> A["A 原引导"]
  A --> B["B 分离车身、采样环境光"]
  B --> C["C 分层反射、路面投影"]
  C --> D["D 局部接触投影与旧伤约束"]
  P["120 Hz 姿态、压溃、接触点"] --> D
  H["F31 左门与后柱坐标"] --> D
  A & B & C & D --> V["四次独立 H3 参考编码"]
  M["身份、接触、车损门控"] --> N["14 步条件采样"]
  V --> N --> Q["24 fps 实际输出"]
  Q --> R["同帧盲审、双向光流、旧伤检验"]
  R --> S["否决则留在 4 秒"]
```

每五个物理时刻对应一帧视频。H3 的输入有上下各 72 行边界和 11 帧尾部补齐，首尾锚点保持不变。B、C、D 的局部控制从 F25 开始平滑进入，在结尾淡出。因而本次没有为 F0–24 的金库和绊轮重新设计控制。视频模型会联合处理时间段，早期输出仍可能改变。

## 复跑

1. 使用[上代模型工位约定](../2026-12-22-foundry/worker/README.md)及 [G12 的控制器](../2026-12-22-foundry/g12/constraint.py)，沿用 G15 已部署工位中支持局部条件的版本。三路门控覆盖身份、接触、车损。此次没有载入 G14 的注意力干预配方。专用目录放在 H3 安装目录旁，保留同版软件与权重。完整提示词见 [timing.txt](../2026-12-22-foundry/worker/timing.txt)。
2. 按 [sources.json](evidence/sources.json) 核对输入。把 motion.mp4、gates.npz、hero.png、end.png 放入 clips，gates.npz 重命名为 motion.npz。将 timing.txt 放入 prompts。将 project.py、panels.npz、history.npz、hold-input.npz、hold.csv 放在工位根目录。使用 Python、NumPy、OpenCV 与 FFmpeg。先按原工位说明启动空闲卡服务，并执行 `bash worker/prepare.sh motion`。
3. 对 flat、depth、shell 各运行一次下列准备步骤。两个节点各有自己的 RGB 缓存。A 直接用 motion。其余组各自生成新 RGB 文件，输入的 MP4 软链接只用来定位主名。控制器的 frames 行记录基础 MP4 的散列，具体送入编码器的 RGB 散列见各组条件 JSON 的 result 字段。为防止误认，用采样日志中的逐步修正量交叉检查。

```bash
for name in flat depth shell; do
  ln -s motion.npz "clips/$name.npz"
  ln -s motion.mp4 "clips/$name.mp4"
  ln -s "$(cat ramdir)/$name.rgb" "clips/$name.rgb"
  python project.py "$name"
done
```

4. 每个任务运行一次 `bash worker/job.sh "$gpu" "$job" "$guide" 9652259`。任务和引导分别为 plain/motion、flat/flat、depth/depth、shell/shell。MiniMax H3 fl2va，SGLang 单卡推理，14 步，流偏移 3.8，锚定 0.96。输入 1344×768，输出前 96 帧中心裁到 1344×624。使用 `bash worker/export.sh "$job"`。保留同一任务的原流、采样日志与导出。封装失败按 [recover.sh](../2026-12-22-foundry/worker/recover.sh) 复核原始字节与步数，禁止重复提交。
5. [四条输入代理片](guides)可直接复制到缓存目录。重新制作的命令如下。输入和导出片各用 RAFT Large 计算 95 对双向光流，调用 [evaluate.sh](../2026-12-22-foundry/worker/evaluate.sh)。每个代理片放在缓存目录，光流文件放在其 test 子目录。计算时沿用两机的 FFmpeg 版本，重新编码的散列可能受编译版本影响。

```bash
ffmpeg -v error -nostdin -f rawvideo -s 1344x768 -r 24 -pix_fmt rgb24 -i "clips/$guide.rgb" \
  -vf crop=1344:624:0:72 -frames:v 96 -pix_fmt yuv420p -threads 2 -c:v libx264 -preset fast -crf 13 -movflags +faststart "$job-in.mp4"
```

6. 收回四组原流和原速片，日志分别放在 evidence、takes、outputs 对应位置。将 FONT 指向可用的中文字体。使用 Python 3.11 或更高版本、NumPy、OpenCV、Pillow、FFmpeg 与 ffprobe。在项目根目录按下列命令复核。原始光流和模型缓存不随仓库分发。输入预览用于对照，正式输入直接读取 RGB 文件。

```bash
d=research/2026-12-22-prism
python "$d/screen.py" "$CACHE"
python "$d/screen.py"
python "$d/inspect-shot.py" plain flat depth shell final
python "$d/gate.py"
python "$d/motion.py" "$CACHE"
python "$d/input-flow.py" "$CACHE"
```

实际运动测量比较输入与输出同位置的相邻帧光流。按全尺寸像素计，双向返回误差小于 2.5 像素的点才保留，一个窗口有效点不到 45% 时记缺测。每个有效时刻取误差中位数及第 90 百分位，再对时间取中位数。反光、消失与遮挡会影响测量。机械判定使用上一版的[局部配准规则](../2026-12-22-foundry/g12/old-surface.md)与[严重度对比](../2026-12-22-foundry/judge/compare.py)。本轮一个镜头一个种子，跨模板待验证。
