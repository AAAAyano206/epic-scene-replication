# 十四版复跑顺序

[成片与结论](README.md) · [画面和声音逐文件核验](evidence/picture.json) · [同一时刻的车窗返工](evidence/sill.jpg)

## 观看和校验

普通播放用 [1,280 × 600 版本](outputs/breakwater-screen.mp4)。从 Git 拉取大文件需要 Git Large File Storage（Git LFS）。高码率母版分卷去重保存，分卷包含前两次改片需要的历史数据。以下命令从仓库根目录运行。完整校验会顺序读入历史分卷。还原时使用空目录，避免覆盖已存影片。

```sh
git lfs pull --include='research/2026-12-16-rail/masters/*.part,research/2026-12-16-breakwater/**'
b=research/2026-12-16-breakwater
m=research/2026-12-16-rail/masters
python3 "$m/restore.py" --check-only "$b/outputs/breakwater.mp4"
python3 "$m/restore.py" --output-dir "$(mktemp -d)" "$b/outputs/breakwater.mp4"
```

母版索引中的 breakwater-first.mp4 对应返工前第一次完整合片。第二次主机位全长渲染进入该版，第三次进入 breakwater.mp4。保留[旧放映版](evidence/pass2/outputs/breakwater-screen.mp4)和[旧底片](evidence/pass2/screen/native.mp4)。第一轮主镜因车头和外饰错误淘汰，只保留[错误对照](evidence/repairs.jpg)。

## 从已存状态重算

以下步骤在单独的工作副本运行。编辑器需要把第 13 版 runout.mp4 母版按原路径还原到副本内，并拉取先前各轮的依赖。Python 3.11，Blender Python 4.5.3 LTS，NumPy、SciPy、OpenCV、Pillow、ModernGL、FFmpeg 与 ffprobe。使用 Python 3.11 或更高版本的文件摘要接口。物理、结构与渲染建议分环境运行。下面的 python 指向相应步骤的环境。

- 转换好的基础车辆和高斯已经入库。需要重新转换时依 [车辆说明](asset/README.md) 和 [港区说明](city/README.md) 运行，蓝车沿用旧版。黄车保留原始授权模型、纹理和来源。新图全部使用原创提示词，需已有 MiniMax-H3-Image 权重和运行环境。重算现有视点不需要再次调用生成服务。
- [求解说明](physics/README.md)列出旧版初始轨道、消融与车架限制。玻璃和声音都要使用本次同一份运动文件。最终交付的 screen/glass-input.npz 是 structure/glass-120hz.npz 的同内容副本，便于对照旧渲染输入。
- 附加的窗高机位采用同帧背景折射。轮胎近景单独补光。两条均未剪进主镜。图中一格慢放对应一个 120 Hz 采样点，轮胎片从 846 开始，车窗片从 1062 开始。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
b=research/2026-12-16-breakwater
mkdir -p .runtime/breakwater14 "$b/outputs" "$b/evidence"
python "$b/asset/test_assets.py"
python "$b/physics/solve.py"
python "$b/physics/validate.py"
python "$b/structure/build.py"
python "$b/structure/validate.py"
python -m unittest discover -s "$b/structure" -p test_structure.py
python "$b/scene/seating.py"
python "$b/scene/audit.py"
python "$b/scene/clearance.py"
PYTHON_BIN=python sh "$b/sound/run.sh"
```

## 显卡工位与合片

Linux 渲染目录按本轮相对路径组织。工位使用 NVIDIA GeForce RTX 5090、EGL、Vulkan、PyTorch 2.14.1+cu130、gsplat 1.5.3 和独立 FFmpeg。先阅读 [DLSS 工具说明](../../skills/splat-dlss/SKILL.md)。需按许可另备 NVIDIA SDK、开发头文件和共享库，仓库不含厂商运行库和模型服务凭据。把 [ngx.cpp](../../skills/splat-dlss/ngx.cpp) 放到渲染目录的 skills/splat-dlss 下，用 [启动脚本](screen/start.sh) 的 build 选项编译与探测。应用程序、动态库和 .run 目录需在运行目录可见。只有商定的空闲设备可用于该步骤。GPU 参数采用 Vulkan 设备编号，CUDA 设备独立指定。

```sh
cd research/2026-12-16-breakwater
source screen/start.sh setup
python scene/stage.py --destination screen --gpu "$VULKAN_GPU" --materials assets
python scene/shutter.py
python scene/witness.py --materials assets
python scene/patch.py --picture
python scene/window.py
cd ../..
```

返回剪辑工作副本执行下列步骤。脚本将重写相应输出及核验记录。原始时刻不可作光流插帧或速度重映射。

```sh
b=research/2026-12-16-breakwater
python "$b/edit/sources.py"
python "$b/edit/edition.py"
python "$b/edit/timeline.py"
python "$b/edit/closeups.py"
python "$b/edit/window.py"
python "$b/edit/deliver.py" slow action reel feature compare
python "$b/edit/review.py"
python "$b/edit/check.py"
```

[核验器](edit/check.py)逐个解码 15 个文件，按显示顺序比较两版母版的压缩画面包，同时检查双声道时长。工程检查不替代实拍质感验收。不同驱动、编码器和浮点库重新运行可能产生不同摘要，原始发布文件的 SHA-256 才用于下载校验。
