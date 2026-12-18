# 复跑双撞街区实验

需要上一轮 [Switchyard](../2026-12-17-switchyard/README.md) 的原片、低机位、物理和街区资产，以及 [Breakline](../2026-12-17-breakline/street/) 的街区依赖。先在仓库根目录还原 Git Large File Storage 对象。以下在 macOS 使用 Node.js 24.18.1、FFmpeg、Python 3.11、Blender 4.5.3 Python 模块和 Blender 5.3.1。投影器使用 Apple Clang 21、C++17、Eigen 5.0.1 和 pkg-config。其他平台将 `CJK_FONT` 设为支持中文的字体文件。复跑输出写进此轮目录，使用独立检出以保留已有结果。

## 本地准备

```bash
set -eu
K=research/2026-12-18-atlas
D=.runtime/atlas-cli
mkdir -p "$D"
npm install --prefix "$D" --ignore-scripts --no-audit --no-fund @worldlabsai/cli@0.7.0
uv venv --python 3.11 .runtime/atlas-geometry
uv pip install --python .runtime/atlas-geometry/bin/python bpy==4.5.3 numpy==1.26.4 opencv-python-headless==4.11.0.86
uv venv --python 3.11 "$D/.venv"
P="$D/.venv/bin/python"
uv pip install --python "$P" numpy==2.4.6 opencv-python-headless==5.1.0.95 pillow==13.0.0 jsonschema==4.26.0
"$P" "$K/baseline.py"
"$P" "$K/compare.py"
.runtime/atlas-geometry/bin/python "$K/street-depth.py"
.runtime/atlas-geometry/bin/python "$K/street-depth.py" --audit-all --output .runtime/atlas-audit
"$P" "$K/inspect-inputs.py"
"$P" "$K/test-atlas.py"
"$P" "$K/atlas.py" verify
```

首次校验会取 [Atlas 开发接口文档](https://docs.atlas.worldlabs.ai/api-reference)，只按接口定义校验请求，不提交生成。后续任务的格式测试使用占位标识，提交时从实际回执提取素材。检查 24 张深度的路面高度和天空值，再检查建筑遮罩、树木和信号杆的边缘。保留 96 张本地深度只做运动检查。

## 生成与恢复

费用以执行时 [开发者计费页面](https://atlas.worldlabs.ai/settings/credits/developer) 为准。下列每个带 `--submit` 的命令都会使用开发者额度，应逐条检查上一步输出再继续。此轮分组费用参数来自当时的报价，脚本只在本地累计传入的估价，不在服务端设置消费上限。使用官方命令行在自己的终端完成登录，不要把密钥或回执中的临时地址写进项目。

```bash
"$D/node_modules/.bin/worldlabs" auth login
"$D/node_modules/.bin/worldlabs" auth status
# 重现被退回的石墙版本时才需要这行
"$P" "$K/atlas.py" chisel --submit --usd-ceiling 0.28
# 选用的多窗街景
"$P" "$K/atlas.py" chisel --windows --submit --usd-ceiling 0.28
```

先检查 24 个视角是否保持路网、楼角和首层店面，避免重影。如果出现大面积缺失、遮挡车辆或无法确定转角位置就停止。通过后才运行下面的独立任务。

```bash
"$P" "$K/atlas.py" path --windows --submit --usd-ceiling 0.80
"$P" "$K/atlas.py" path --windows --witness --submit --usd-ceiling 0.08
"$P" "$K/atlas.py" splat --windows --submit --usd-ceiling 5
```

请求和未脱敏的结果只写在受忽略的 `.runtime/atlas-jobs/`。提交前写请求摘要，取得任务编号后再等待。任务编号已知时原命令可恢复查询。若提交结果不明且编号缺失，先去开发平台核对，不另起任务。单张下载失败时，用 `retrieve.py windows-chisel`、`retrieve.py windows-path` 或 `retrieve.py witness-path` 补取缺图。过期地址会尝试通过已授权素材编号重新下载。局部重跑保留原目录及原任务记录。

## 出片与检验

```bash
"$P" "$K/plates.py" path
"$P" "$K/shutter.py"
"$P" "$K/plates.py" shutter
ffmpeg -v error -y -framerate 24 -i .runtime/atlas-jobs/windows-path-rgb/frames_%02d_image.jpg \
  -vf 'scale=in_range=full:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p' \
  -color_primaries bt709 -colorspace bt709 -color_trc bt709 -c:v libx264 -crf 14 -threads 3 -movflags +faststart "$K/outputs/path-empty.mp4"
# 将 BLENDER 设为 Blender 5.3.1 可执行文件
R=.runtime/atlas-splat
mkdir -p "$R"
"$BLENDER" -b --factory-startup --python-exit-code 1 --python "$K/export-points.py"
clang++ -O3 -std=c++17 $(pkg-config --cflags eigen3) "$K/project.cpp" -o "$R/project"
"$P" "$K/test-projection.py"
"$P" "$K/project.py"
"$P" "$K/plates.py" splat
"$P" "$K/compare.py" --three
"$P" "$K/filter-points.py"
"$P" "$K/project.py" --cull
"$P" "$K/plates.py" culled
"$P" "$K/diagnostic.py"
"$P" "$K/motion.py" base splat path shutter culled
"$P" "$K/verify.py"
```

检查回放时优先看 51 秒入弯、52.17 秒首撞、53.06 秒次撞和 54.67 秒滑行。比较各路线时保持机位、裁幅、动作、声音相同。低机位从未加入 Chisel，仅用作同场景的视角留出。不要把相机参数精度、像素验证、灰度差或脚本执行成功当作实拍验收。

打开同目录的 `viewer.html`，它会读取本地 `outputs/three.mp4`，支持拖动、逐帧和原声。投影器只读取当前资产的基色、透明度、旋转与尺度，不支持含高阶球谐系数的视角着色。单独复核 EEVEE 时可调用 `render-splat.py --self-test --output .runtime/atlas-splat/check`，或提供 `--spz` 和独立的 `--output`。这些选项应放在 Blender 的 `--` 后面。
