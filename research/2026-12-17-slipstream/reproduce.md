# 第十六版复跑与母版还原

可直接播放[五分钟放映版](outputs/slipstream-screen.mp4)与[轻量版](outputs/slipstream-watch.mp4)。高码率母版用 Git Large File Storage（Git LFS）分卷归档，参见[索引](../2026-12-16-rail/masters/index.json)和[校验](../2026-12-16-rail/masters/verified.json)。在仓库根目录运行。

```sh
b=research/2026-12-17-slipstream
m=research/2026-12-16-rail/masters
git lfs pull --include='research/2026-12-16-rail/masters/*.part,research/2026-12-17-slipstream/**'
python3 "$m/restore.py" --check-only "$b/outputs/slipstream.mp4"
python3 "$m/restore.py" --output-dir "$(mktemp -d)" "$b/outputs/slipstream.mp4"
```

## 重新训练街面

已提交两个高斯模型，可直接跳过训练。完整重跑需解码器、数据包访问及[数据条款](street/README.md)。使用 64 位 Python 和支持稀疏文件的临时文件系统。初始压缩包中央目录按原始偏移读取。命令对应本轮的固定归档大小和数据版本，归档更新后需重新确认。前处理依赖 NumPy、OpenCV、curl。拟合依赖兼容的 PyTorch、CUDA、gsplat 和可用 GPU。

```sh
set -e
b=research/2026-12-17-slipstream
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
s=$(mktemp -d)
python "$b/street/ranges.py" "$s" 019/license 019/right 019/front_right 024/license 024/right 024/front_right
python "$b/street/survey.py" "$s" 019 024
python "$b/street/seeds.py" "$s" 019 024
python "$b/street/fit.py" "$s/019" 4800
python "$b/street/fit.py" "$s/024" 4800
```

## 场景与输入

在独立的工程副本中重算。保留上一版的工程依赖，把[第十五版母版](../2026-12-16-keel/reproduce.md)按索引还原至原相对位置。Python 3.11、NumPy、SciPy、OpenCV、Pillow、ModernGL、FFmpeg 与 ffprobe。服装和机械几何使用已提交的[座舱](cabin/README.md)及[车体](asset/README.md)，未在本轮重新生成整车基础解或声轨。实测输入见[哈希表](evidence/negative.json)。分段权重和薄板驱动可按下列步骤单独重算。

```sh
b=research/2026-12-17-slipstream
mkdir -p .runtime/slipstream16 "$b/outputs" "$b/evidence"
python "$b/panels/build.py"
python "$b/panels/validate.py"
python "$b/occupant/solve.py"
python "$b/occupant/validate.py"
python "$b/structure/spall/supports.py"
python "$b/structure/spall/validate.py"
for f in controls audit clearance seating headroom; do python "$b/scene/$f.py"; done
for t in occupant structure/spall structure; do python -m unittest discover -s "$b/$t"; done
```

## 渲染与剪辑

渲染用 NVIDIA RTX 5090，PyTorch 2.14.1+cu130，gsplat 1.5.3，ModernGL 离屏渲染，NVIDIA 深度学习超级采样（Deep Learning Super Sampling，DLSS）质量模式。按[超分工具说明](../../skills/splat-dlss/SKILL.md)准备许可允许的 SDK、Vulkan 开发头与运行库，使用 [start.sh](screen/start.sh) 的 build 模式在独立工位编译程序，将技能文件按同样的相对路径放入该目录。需确认 Vulkan 物理设备号，不能只用 CUDA 的映射号代替。可执行文件和动态库从编译所在工作目录加载。

```sh
(
 cd research/2026-12-17-slipstream
 source screen/start.sh setup
 python scene/stage.py --destination screen --gpu "$VULKAN_GPU" --materials assets
 python scene/shutter.py
 python scene/witness.py --materials assets --destination screen
 python scene/seat.py seat
 python scene/seat.py frame
 python scene/patch.py --picture
 for f in estuary window response grains; do python "scene/$f.py"; done
)
b=research/2026-12-17-slipstream
for f in sources edition timeline; do python "$b/edit/$f.py"; done
python "$b/edit/deliver.py" slow action reel feature compare
for f in seat closeups window estuary response grains review cadence identical check; do python "$b/edit/$f.py"; done
```

剪辑继承历史项目中已经渲染的 MiniMax H3 画面、既有字幕和对白，保留第十五版图片包 6,770 格。第 4602 到 5031 格为新镜头。原生 120 帧底片每五格取中间时刻计算正片曝光。慢放只改时间戳与 H.264 时序参数。不同机器的编码、GPU 浮点归约和运行时间可能不同，完整文件哈希只对这一批发布物负责。
