# 十二版复跑顺序

## 先看已有文件

[五分钟 1280 × 600](outputs/apex-screen.mp4)与[五分钟 1024 × 480](outputs/apex-watch.mp4)均有双声道和字幕。母版在[还原清单](../2026-12-16-rail/masters/index.json)中按相对路径索引。下载 Git Large File Storage（Git LFS）中的卷后，按[母版还原说明](../2026-12-16-rail/masters/README.md)校验。母版为 550414615 字节，SHA-256 为 `d61f5e7448bc8e26495598bd9a0e130fd262ab3c1acf08dcfb166314f4073257`。

## 生成与场景

执行命令从工程根目录开始。本轮使用 Python 3.11.15。三维环境使用 ModernGL 5.13、NumPy 1.26.4、OpenCV 4.11、Pillow 与 FFmpeg 9.1。求解器使用 NumPy 2.3.5 和 SciPy 1.17.1。必须有可用的桌面 OpenGL 3.3 上下文。脚本引用的是本地环境相对路径，需在各机器上安装依赖。复核现有成片无需运行模型。

1. 新底片在 [takes](takes/) 中，包含原始提示词、种子、返回图片和动态视频。可用现有文件直接重剪。重生成需有 MiniMax-H3-Image 和 MiniMax-H3 权重及对应的 SGLang 运行环境。在独立目录配置 H3_BASE 和端口，先按 [launch.sh](takes/launch.sh) 启用空闲设备，再使用 [stills.sh](takes/stills.sh) 配合 [stills.list](takes/stills.list)，随后用 [motion.sh](takes/motion.sh) 配合 [shots.list](takes/shots.list)。启动脚本按一次性工位设计。视频模式通过 [video-defaults.py](takes/video-defaults.py) 为本轮未启用的可选实验参数提供空值。输出目录不得混入同名旧结果。原始下载链接、运行凭据和模型权重不随片分发。
2. 先复用[第十版](../2026-12-16-contact/README.md)的车体、纹理和旧积分输入，再在当前轮重新计算 632 个状态。独立高斯检测另走 [splats](splats/README.md)，需要前轮本地生成的高斯资产。上游点云、旧镜头缓存、图层和字体不由下面的剪辑命令自动安装。
3. 图形工作站先输出彩色、深度、位移及相机抖动。GPU 工位用项目 [NGX 驱动程序](../../skills/splat-dlss/ngx.cpp)、Vulkan 开发文件和本地 NVIDIA 软件开发包。构建和库路径见 [render.sh](screen/render.sh)，工作目录放入 `plate`、`temporal.py`、`render.sh` 和其中规定的依赖，参数一传入空闲设备号。实际工位使用 OpenCV 4.10 和 FFmpeg 4.4.2。单次输出为 [highspeed.mp4](screen/highspeed.mp4) 与 [expose.mp4](screen/expose.mp4)。返回 screen 目录，按 [回执](screen/engine.txt) 所示保留设备、特性和逐格状态，不归档包含机器目录的原始日志。
4. 两个机位都用同一组车体材料点。近机位原生采样 96 Hz，编码时间轴为 24 fps。主镜采用每秒 96 次求解输出，[temporal.py](screen/temporal.py) 产生正常放映曝光和慢放用源。初版的平板件已退回，只保留[左旧右新复查图](evidence/lamp.jpg)。其中左图来自第一次渲染，单独复跑最终版不会恢复它。

```bash
a=research/2026-12-16-apex
py=.runtime/gl/bin/python
mkdir -p .runtime/apex12 "$a/outputs" "$a/evidence"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
.runtime/splats/env/bin/python "$a/physics/run.py"
.runtime/splats/env/bin/python -m unittest "$a/physics/test_physics.py"
"$py" "$a/cinema/rig.py" proof
"$py" "$a/cinema/rig.py" track
"$py" "$a/cinema/rig.py" witness
```

## 放映与验证

合片需要[上一轮](../2026-12-16-velocity/README.md)的 141 项剪辑表和相同字幕及图形缓存。原有镜头按哈希核验，编解码版本、字体、旧底片或图层不同均可能导致校验失败。局部返工可用本轮已发布的画面和音轨。要重制翻滚及混音，分别执行[翻滚修复](roll/README.md)和[声音构建](sound/README.md)。无对白慢放是另做的声音，不直接把演员声线拉长。

```bash
"$py" "$a/edit/record.py"
"$py" "$a/edit/edition.py" --fragment
"$py" "$a/edit/edition.py"
"$py" "$a/edit/timeline.py"
"$py" "$a/edit/deliver.py" feature reel action compare quarter pair whole
"$py" "$a/edit/contact-curve.py"
"$py" "$a/edit/proof.py"
"$py" "$a/edit/check.py"
```

接触曲线示意片可用环境变量 CJK_FONT 指向本地中文字体。成片检查覆盖整段解码、帧数、音画时长、修订区间和两路投影的重复格。运行时若存在本地 430 格动作中间片，也校验它与母版逐包相符。已发布数据见[解码清单](evidence/verify.json)。三维状态与视觉抽查共同判断动作，校验通过只说明交付文件完整。
