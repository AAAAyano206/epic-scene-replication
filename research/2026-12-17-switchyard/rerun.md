# 《双索·十字封锁》复跑

使用仓库根目录作为启动目录，先取得本轮和依赖路径的 Git Large File Storage 对象。以下命令以 bash 为例。选择已授权、可用的显卡，Vulkan 枚举的设备编号需另行核对。所有命令为单次作业，临时目录只放本轮文件。保留 [分镜与决策](direction.md)、[镜头裁切](evidence/cut-list.json) 和所有相机的全局帧号。

## 依赖

- 动力学使用 Python 3.11、[锁定依赖](physics/requirements.txt)、C++17 编译器和 MuJoCo。最终解不依赖搜索过程中的检查点或随机种子。
- 渲染使用 Blender 4.5.18 LTS、Cycles、OptiX、GeForce RTX 5090。街道使用[上轮静态资源](../2026-12-17-breakline/street/)，实测远景使用[北欧城市高斯](../2026-12-16-keel/city/district.npz)和[两条实拍街面](../2026-12-17-slipstream/street/)。图像序列与剪辑脚本还需要 NumPy、带 H.264 解码的 OpenCV 以及带 libx264 的 FFmpeg。
- 3D Gaussian Splatting（3DGS）使用 PyTorch 2.14.1、CUDA 13 与 gsplat 1.5.3。独立环境另备 NVIDIA DLSS SDK、Linux 运行库、Vulkan 开发包和 OpenEXR。详见 [DLSS](dlss/README.md)。按各自许可取得依赖。仓内附可直接使用的原始生成短片，复剪无须再调用模型。
- 实际短片通过 [worker/take.sh](worker/take.sh) 在已部署的 MiniMax H3 视频工位生成。输入为已核准的原创首帧、对应的提示文本和参数文件。脚本接收模式、本地工位端口和镜头名，配置由调用环境提供。缺失自托管模型时直接读取 [takes](takes/)。[混音来源](sound/SOURCES.md)单列。

## 一次物理回放

```bash
set -eu
K="$PWD/research/2026-12-17-switchyard"
W="$PWD/.runtime/switchyard-repro"
mkdir -p "$W"
export PYTHONPATH="$K"
PYTHON=python3 bash "$K/stunt/build.sh" "$W/sim.so"
python3 "$K/stunt/replay.py" "$W/sim.so" "$W/replay"
python3 "$K/physics/validate.py" --state "$W/replay/state.npz" \
  --events "$W/replay/events.json" --audit "$W/replay/audit.json" \
  --output "$W/physics-validation.json"
```

渲染器默认读发布的 [physics](physics/) 和从它派生的结构、路边设施缓存。验证时应先在独立目录复跑，比较数值和事件。跨平台的浮点和接触求解可能分叉，特别是连续翻滚的第二次命中。重新求解后需要联动重做 [结构](structure/)、[设施](impact/)、[声音](sound/) 和所有机位。不要把新的刚体状态与旧的破坏或混音直接拼接。本轮确认过相同平台重算三份输出逐字节一致。

## 远景、主片与 B 机

设置 B 为 Blender 可执行文件路径，下列命令在项目机位和发布状态上运行。

```bash
python3 "$K/stage/powder.py" "$W/powder"
python3 "$K/gaussian/packets.py" "$W/packets" --width 1024 --height 448
python3 "$K/gaussian/render.py" "$W/packets" "$W/gs"
export B POWDER="$W/powder" WIDTH=1344 HEIGHT=588 HZ=24 SPP=18
capture_switchyard() {
  env "$@" "$B" -b --factory-startup -t 9 --python-exit-code 1 -P "$K/stage/capture.py"
}
for a in 0 512 1024; do
  capture_switchyard DEST="$W/reel-$a" DISTRICT="$W/gs" START="$a" END="$((a+512))"
  python3 "$K/stage/stock.py" "$W/reel-$a" "$W/joined"
done
for pair in "0 560" "560 1000" "1000 1536"; do
  read -r a b <<< "$pair"
  selection=$(python3 "$K/stage/negative.py" frames "$a" "$b")
  capture_switchyard DEST="$W/second" PROOF=second SPP=20 FRAMES="$selection"
done
```

所有区间左闭右开。主片三段分别取前后相邻样本计算快门，按绝对帧号合并。B 机切换在选取区间外完成。实际试拍了 687 个 B 机画格，剪辑阶段缩短首路口航拍，复跑脚本只需渲染保留帧。第 970 至 1010 格航拍单独重拍时使用 22 采样，替换对应原件。主机的远景序列按机位投影贴在 700 米处，视差来自逐帧高斯光栅，近街仍用三维网格。渲染远景与主机使用的街具冲击项权重略有不同，近景震动可能引起微小投影偏移。

## 同一段撞击的慢放

```bash
python3 "$K/dlss/shot-manifest.py" "$W/sweep.json"
capture_switchyard DEST="$W/collision" PROOF=impact HZ=120 WIDTH=1280 HEIGHT=560 \
  SPP=18 NGX=1 START=6098 END=6655 RESET=6098
CONSUME_EXR=1 CONSUME_INPUTS=1 FPS=120 bash "$K/dlss/run-stream.sh" \
  "$W/collision" "$W/sweep.json" "$W/linear" "$GPU"
python3 "$K/dlss/grade-stream.py" "$W"
python3 "$K/stage/stock.py" "$W/resolvejpg" "$W/slowgrade"
python3 "$K/camera/detail.py" "$W"
```

实际生产时三个步骤在同一暂存盘并行，按帧到达顺序消费文件。顺序复跑应预留足够磁盘，或把 CONSUME_EXR 设为 0 留存原始分层文件。每张 1280 × 560 多层 EXR 约 28 MB。计算节点出现透明大页内存整理阻塞，部分任务以禁用本进程大页的方式续算，保留已写成的画格。慢放第 6307 格接续原有投影相位，NGX 进程和时间历史不中断。全片以预先导出的 sweep.json 为交换清单。

## 合成、解码和检查

```bash
capture_switchyard DEST="$W/witness" PROOF=witness START=1212 END=1332 SPP=24 SHUTTER=.42
python3 "$K/stage/stock.py" "$W/witness" "$W/witnessgrade"
python3 "$K/stage/negative.py" "$W"
python3 "$K/stage/finish.py" "$W"
python3 "$K/camera/review.py"
```

[stock.py](stage/stock.py) 对整条片使用固定明暗曲线和轻微高光扩散，轮边两机位另有固定暗部补偿。没有按帧追曝光、插帧、视频倒放和局部加速。完整音效使用 48 kHz 双声道，慢放另取 557 帧专轨。近看版从同一批画格裁出 1024 × 448，原像素一对一。检查画面不连续、遮挡及主体材质仍需回看影片。
