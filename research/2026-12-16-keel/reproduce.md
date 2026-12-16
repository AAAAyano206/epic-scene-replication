# 第十五版复跑与母版还原

观看用 [五分钟放映版](outputs/keel-screen.mp4) 或 [低带宽版](outputs/keel-watch.mp4)。文件较大的高码率母版用 Git Large File Storage（Git LFS）分卷归档。[索引](../2026-12-16-rail/masters/index.json)中保留历史版本，[校验结果](../2026-12-16-rail/masters/verified.json)记录还原哈希。以下命令从仓库根目录运行。

```sh
b=research/2026-12-16-keel
m=research/2026-12-16-rail/masters
git lfs pull --include='research/2026-12-16-rail/masters/*.part,research/2026-12-16-keel/**'
python3 "$m/restore.py" --check-only "$b/outputs/keel.mp4"
python3 "$m/restore.py" --output-dir "$(mktemp -d)" "$b/outputs/keel.mp4"
```

## 预制输入与验证

在独立副本内重算，保留上一版的工程依赖，将第十四版 breakwater.mp4 母版按索引还原到原相对路径。[输入摘要](evidence/negative.json)用于确认原片、机位素材、车辆、仿真和声音。已有运动、座舱、车架、玻璃与高斯文件可以直接渲染。重建从[车辆外形](asset/README.md)、[承载构件](physics/README.md)、[白车身网格](frame/README.md)、[驾驶员](cabin/README.md)、[安全玻璃](structure/README.md)、[街区](city/README.md)和[声音](sound/README.md)分别启动。先定运动文件，其他模块以它为准。

本轮 Python 3.11，Blender Python 4.5.3、NumPy、SciPy、Pillow、OpenCV、ModernGL、FFmpeg 与 ffprobe。落件解算使用独立 Python 环境的 MuJoCo 3.17.0、NumPy 2.2.6。其余步骤使用各模块列出的环境。控制本地线程，以下变量在同一 shell 内使用。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
b=research/2026-12-16-keel
mkdir -p .runtime/keel15 "$b/outputs" "$b/evidence"
python "$b/physics/validate.py"
python "$b/structure/validate.py"
python -m unittest discover -s "$b/structure" -p test_structure.py
python "$b/scene/landing.py"
python "$b/scene/seating.py"
python "$b/scene/headroom.py"
python "$b/scene/audit.py"
python "$b/scene/clearance.py"
python "$b/edit/particles.py"
python "$b/edit/sources.py"
```

## 放映

Linux 渲染端使用 NVIDIA GeForce RTX 5090、EGL、Vulkan、gsplat 1.5.3、PyTorch 2.14.1+cu130、OpenCV 4.10 和独立 FFmpeg。先按[超分工具说明](../../skills/splat-dlss/SKILL.md)准备许可允许的 NVIDIA SDK、Vulkan 开发头文件和运行库。将 [ngx.cpp](../../skills/splat-dlss/ngx.cpp) 放在渲染目录的 skills/splat-dlss 内，使用 [start.sh](screen/start.sh) 的 build 选项编译并探测设备。VULKAN_GPU 为该工位空闲的 Vulkan 设备编号，CUDA 设备独立指定。主镜有深度、运动矢量和抖动采样。辅助机位不走主镜的超分过程。

```sh
cd research/2026-12-16-keel
source screen/start.sh setup
python scene/stage.py --destination screen --gpu "$VULKAN_GPU" --materials assets
python scene/shutter.py
python scene/witness.py --materials assets --destination screen
python scene/seat.py seat
python scene/seat.py frame
python scene/window.py
python scene/patch.py --picture
python scene/estuary.py
```

回到仓库根目录，先核对 8 条画面和渲染回执。全片剪辑依赖历史的底片、字幕与脚本。成片只换同源的一段。诊断图由第 4、5 次未采用的样片与第 6 次底片生成，保留结果图。旧样片目录仅用于 [retakes.py](edit/retakes.py) 和 [railcheck.py](edit/railcheck.py) 的历史对比，不影响影片复跑。

```sh
b=research/2026-12-16-keel
python "$b/edit/edition.py"
python "$b/edit/timeline.py"
python "$b/edit/deliver.py" slow action reel feature compare
python "$b/edit/seat.py"
python "$b/edit/closeups.py"
python "$b/edit/window.py"
python "$b/edit/estuary.py"
python "$b/edit/review.py"
python "$b/edit/check.py"
```

相同场景的几何与事件可以核对。不同显卡、库和驱动下的训练与影片编码不保证逐字节一致。

## 慢放保真

慢放初版二次编码后，在车已停稳的末段有 11 个缩略图与邻帧难以区分，见[初版缩图](evidence/preliminary/cadence.json)和[初版全分辨率抽查](evidence/preliminary/settle.json)。定稿在封装层放慢五倍，同时更新 H.264 时间基，视频帧不重编码。再比较全部解码画面的亮度与色度，要求 2,150 帧均与对应底片逐字节相等，且彼此不同。见[全分辨率结果](evidence/identical.json)、[缩图复测](evidence/cadence.json)和[原 11 格复查](evidence/settle.json)。

```sh
b=research/2026-12-16-keel
python "$b/edit/identical.py"
python "$b/edit/cadence.py"
python "$b/edit/settle.py"
```
