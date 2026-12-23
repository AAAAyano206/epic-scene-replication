# Rebar 复现与验真手册

本文区分三种不同结论。下载后核验能够证明公开影片与审片记录相符。重新渲染能够证明已保存的物理状态可以再次形成相同结构的画面。重新求解能够检验上游动力学。三者不能互相替代。

## 1. 公共仓库内包含什么

| 层级 | 公共仓库中的输入 | 能够复现的结果 | 仍缺少的外部条件 |
|---|---|---|---|
| 交付核验 | 55 个 Git LFS 视频、逐片审计、SHA-256 清单 | 对所有原速、慢放、对照片和两条 H3 原始返回执行只读核验 | Python 3.11、Git LFS 和 ffprobe |
| 几何核验 | 车辆 GLB、480 行状态、480 × 4 接触表、车身程序 | 左门旧伤冻结、车顶位移、火星出生点、接地修正和独立机位 | Python、NumPy 与 OpenCV |
| 三维重渲染 | 上述几何、材质参数、着色器、两张 CC0 路面纹理 | `rigid`、`nested`、`natural`、`relit`、`support` 及三个机位 | Málaga Urban Dataset 的 96 张授权摄影帧、OpenGL 3.3 上下文 |
| H3 重生成 | 首尾帧、控制图、提示词、两次配置和每步日志 | 公开仓库只能审计历史提交，不能独立重新采样 | MiniMax H3 权重、SGLang 定制运行时和相应算力环境 |
| 动力学重求解 | Spindle 的模型、参数和复跑程序 | 原参数与参数扰动的 4 秒状态 | MuJoCo 4.2.0，浮点结果允许有平台差异 |

公开影片不是重新采样 H3 的替代品。`evidence/light.npy` 只是由两条 H3 结果估计出的少量分部件颜色参数，其中没有完整视频帧。

## 2. 只读核验发布影片

推荐使用 Python 3.11。先安装 Git LFS 与 FFmpeg。在公开检出的仓库根目录运行以下命令。

```bash
git lfs install --local
git lfs pull --include="research/2026-12-23-rebar/outputs/**,research/2026-12-23-rebar/takes/**"
python research/2026-12-23-rebar/programs/delivery.py
```

默认命令不改文件。它用录制时的解码审计对照当前文件摘要，执行以下检查。

1. 用 `ffprobe` 检查视频流、帧数、帧率和时长。
2. 比较编码文件的 SHA-256 与逐片审计。
3. 检查慢放与原速版的解码帧哈希相同。
4. 拒绝出现相邻重复帧的输出。
5. 检查两条 107 帧 H3 原始返回与流恢复凭据。
6. 将实时检查结果与 `evidence/videos.json` 完整比较。

安装下节依赖后，可用 `python research/2026-12-23-rebar/programs/delivery.py --decode` 重新解码 53 个展示文件，比对画格摘要与相邻重复帧。两条填充返回按 107 帧与回执另查。不同解码器版本可能出现像素差异。

只有在有意更换交付影片以后，才运行 `delivery.py --update` 重建清单。更新清单前仍会执行全部检查。

## 3. Python 环境

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r research/2026-12-23-rebar/requirements.txt
```

视频编码和探测依赖命令行中的 `ffmpeg` 与 `ffprobe`。三维渲染还需要可创建 OpenGL 3.3 独立上下文的驱动。无窗口 Linux 环境需提供可用的图形上下文，纯无头环境可能需要调整 ModernGL 后端。标题字体依次尝试 macOS 黑体、Noto Sans CJK 和 DejaVu Sans。缺少这些字体时会退回 Pillow 默认字体，中文标题可能显示为方框，但不会改变主画面或物理状态。

## 4. 恢复真实街景输入

从稀疏检出开始时，先补齐上游状态和资产。完整检出且已取回上一轮 S 的用户可以跳过。

```bash
GIT_LFS_SKIP_SMUDGE=1 git sparse-checkout add research/2026-12-23-spindle research/2026-12-17-switchyard/vehicles research/2026-12-17-twinspan/street/assets
git lfs pull --include="research/2026-12-23-spindle/outputs/seam.mp4,research/2026-12-17-switchyard/vehicles/assets/sedan.glb"
```

本实验使用 Málaga Urban Dataset Extract 04 左目第 549–644 张校正图像。授权和署名见实验首页。数据集原图未在仓库中再分发。

程序按文件名排序，要求目录中恰有 645 张 `*_left.jpg`，读取从零开始编号的 549–644。准备好[数据集与来源记录](README.md)后设置目录。

```bash
export REBAR_MALAGA_DATASET=/data/malaga-urban-dataset-extract-04_rectified_800x600_Images
export REBAR_LENS_RUNTIME=/tmp/rebar-lens
python research/2026-12-23-rebar/programs/lens.py
```

`lens.py` 会检查 96 张图像、物理状态与相机投影。`--build-preview` 会额外输出底片预览、相机表和署名文本。环境变量未设置时，程序兼容实验期间使用的仓库内 `.runtime` 默认位置。

## 5. 重渲染顺序

从仓库根目录执行。**请在独立工作副本重渲染。** `expose.py`、`telemetry.py`、`review.py` 与 `finalize.py` 会在实验目录中写入影片和审计记录。下列临时目录应当为空。只需核验现有影片时停在第 2 节。

```bash
python research/2026-12-23-rebar/programs/render.py nested 120 /tmp/rebar/nested
python research/2026-12-23-rebar/programs/expose.py nested /tmp/rebar/nested

python research/2026-12-23-rebar/programs/render.py natural 120 /tmp/rebar/natural
python research/2026-12-23-rebar/programs/render.py relit 120 /tmp/rebar/relit
python research/2026-12-23-rebar/programs/render.py support 120 /tmp/rebar/support

python research/2026-12-23-rebar/programs/high.py /tmp/rebar/high
python research/2026-12-23-rebar/programs/low.py /tmp/rebar/low
```

`high.py` 直接输出 `high.mp4` 和 `high-*.png`。这是被否决的高机位对照。`low.py` 输出 `low.mp4`，用于观察同一物理状态的车顶接地，用独立视角检查接触，主镜仍需单独验收。

`relit` 和 `support` 会读取已发布的 `evidence/light.npy`。如要重新估计这些参数，须先保留 B3 的可见性图，并确保 `outputs/nested.mp4`、`outputs/loose.mp4` 和 `outputs/locked.mp4` 已由 Git LFS 下载，

```bash
python research/2026-12-23-rebar/programs/light.py /tmp/rebar/nested research/2026-12-23-rebar/evidence
```

这条命令会更新 `light.npy` 与 `radiance.json`，属于实验变更。普通复跑应使用已发布参数。

## 6. 生成审片材料

`expose.py` 把 480 个 120 Hz 时刻整合成 96 帧主镜，并生成对应慢放。版本名必须与临时目录中的视频文件名一致。B3 的曝光步骤还会在临时目录 `nested/controls` 生成控制图，不会覆盖历史提示输入。

```bash
for name in natural relit support high low; do
  python research/2026-12-23-rebar/programs/expose.py "$name" "/tmp/rebar/$name"
done
python research/2026-12-23-rebar/programs/telemetry.py
python research/2026-12-23-rebar/programs/review.py physical
```

`review.py physical` 的三行固定为上一轮 S、H3 强约束 D 和三维部件版本 F。它不再使用旧的 B3/E 映射。`telemetry.py` 会创建带四项求解记录的 16 秒慢放。

`finalize.py` 是本轮专用的取证程序。完成上述步骤后执行 `python research/2026-12-23-rebar/programs/finalize.py /tmp/rebar`。需要 `high`、`natural`、`relit`、`support` 四组可见性缓冲以及 `support`、`low` 两机一致的接地表。重新渲染后的哈希可能变化，原版清单只能核验原版。

## 7. 重算上游动力学

若需要检验翻转对初值的敏感性，另在含 MuJoCo 4.2.0 的环境运行 `python research/2026-12-23-rebar/programs/replicate.py /tmp/rebar/replay`。它调用 [Spindle 参数实验](../2026-12-23-spindle/free/programs/hook.py)，将子例摘要打印到标准输出，基线表写入指定目录下的 evidence。它不会自动替换 Rebar 已收录的状态表。比较事件顺序、F48–95 的行程和左门停止增伤的时刻，区分数值微差和状态变化。

## 8. 已知限制和停止条件

- 街景是单目摄影帧和世界坐标路面的组合，不是可自由移动摄影机的完整 3DGS 城市。
- 车辆展示网格不参与完整双向碰撞。`surface.py` 的接地修正只改变渲染网格，不能把反向冲量传回刚体。
- 右侧部件曾需要最大约 292 毫米的残余退让。该数值意味着碰撞代理与可见车壳仍不匹配，不能据此宣称材料级车损已完成。
- H3 强约束降低了轮廓漂移，仍生成过悬空火光。H3 输出只作为失败对照和颜色响应来源。
- 车顶首次接地、二次落定和倒扣滑行连续，最终画面的重量感仍未通过。
- 所有结论限于这一条四秒镜头。没有留出场景验证时，必须写“跨模板待验证”。

只要上述任一否决项仍存在，就不应扩展为长片，也不能把自动指标写成真人验收。
