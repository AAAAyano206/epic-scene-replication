# 从已有深度重跑静态实验

所有命令在本次研究目录的私有运行副本执行。原图在 frames 下，用不同的输出目录保留每次试验。无需下载实车相册。公开仓库仅包含实验实现和派生条件，未打包模型权重、厂商运行环境或第三方资产。没有已配置的 Krea 运行时，可直接用浏览器离线打开 [review.html](review.html) 核对图像。

## 环境

- 推理机需有空闲 RTX 5090 和预先配置的 Krea 2 Turbo BF16、Qwen3-VL 4B BF16、Qwen 图像 VAE、深度适配器、ComfyUI 和对应 Python 运行环境。已有的 runtime 模块需导出 render_jobs、encoder、conditioning、release、pixels、encode_depth、KreaControl、sd、comfy、MODELS、PROFILES、ENCODERS、VAE、ADAPTER。模型名见 [单张配置](frames/cabin4/sample/04.json)。该接口依赖已有部署，未验证普通机器从零安装。
- 条件转换用 Python 3.13、OpenEXR 3.5.5、Pillow 13、NumPy 2.5.5、SciPy 1.18.1。审片和测量用 Python 3、OpenCV 5.1、NumPy。浏览器查看无需安装 Python。源模型重算用 Blender 4.5.3、Cycles 和 CUDA。
- 指定 KREA_HOME 指向已有部署，GPU 指向当前空闲物理卡编号。脚本只读取本地权重，遇到忙卡会退出。前一批次已存在时不会用同名覆盖。先把上一轮的 k1-depth、k3-depth 放在 conds 下。实际运行在两台机器上，下面为单卡依次复跑。

```sh
set -eu
: "${KREA_HOME:?}" "${GPU:?}"
mkdir -p conds out
ln -s "$(cd ../2026-12-24-p1/k1-depth && pwd)" conds/k1-depth
ln -s "$(cd ../2026-12-24-p1/k3-depth && pwd)" conds/k3-depth
sample_p1 () { bash code/launch.sh "$GPU" "$@"; }
sample_p1 code/independent.py identity fixed 123456 1287
sample_p1 code/independent.py holdout fixed 246 2039
sample_p1 code/engine.py lock-a lock legacy 4235 1287 1 1
sample_p1 code/engine.py lock-b lock legacy 4235 2039 1 1
sample_p1 code/engine.py lock-c lock fixed 4235 1287 1 1
sample_p1 code/engine.py sun light fixed 123456 1287 1 0.52
sample_p1 code/engine.py brake brake fixed 2346 1287 1 0.85
sample_p1 code/engine.py boost brake fixed 2346 1287 1 1.55
sample_p1 code/engine.py combined both fixed 123456 1287 1 0.85
sample_p1 code/engine.py pulse pulse fixed 2346 1287 1 0.42
sample_p1 code/engine.py pulse-b pulse fixed 2346 1287 1 0.82
sample_p1 code/engine.py pulse-c pulse fixed 2346 1287 1 1.25
sample_p1 code/engine.py soft fshade fixed 123456 1287 1 0.95
sample_p1 code/engine.py feedback fbrake fixed 2346 1287 1 0.95
sample_p1 code/engine.py desk fboth fixed 123456 1287 1 0.95
sample_p1 code/engine.py cross-a share fixed 123456 1287 1 0.12
sample_p1 code/engine.py native share fixed 123456 1287 2 0.10
sample_p1 code/engine.py yard-a plain yard 123 1287 2 0
sample_p1 code/engine.py yard-b plain yard 456 1287 2 0
sample_p1 code/engine.py yard-gl guided yard 2346 1287 2 0.78
sample_p1 code/engine.py east fboth yard 123 1287 2 0.95
sample_p1 code/engine.py west fboth yard 456 1287 2 0.95
for j in 2 3 4 6; do
  sample_p1 code/retry.py "loop$j" "$j" fixed 1
  sample_p1 code/retry.py "fine$j" "$j" yard 2
done
sample_p1 code/detail.py region-p 23 1287 2 3.6
sample_p1 code/detail.py region-q 46 1287 2 3.6
sample_p1 code/detail.py region-r 5 1287 2 3.6
for j in 1 2 3 4 5 6; do
  sample_p1 code/detail.py "cabin$j" "$j" 1287 2 3.6 interior exhaust
done
for j in 1 2 3 4 6; do
  sample_p1 code/detail.py "rays$j" "$j" 1287 2 3.6 interior exhaust rays
done
```

## 重算条件

已有 maps 与 conds 时可以跳过。指定 ASSETS 为包含同哈希 huracan.glb 的本地目录，先指定可用 CUDA 设备。若需要重建旧轮深度，参照[上一轮代码](../2026-12-24-p1/code/)。

```sh
blender -b --factory-startup --python-exit-code 1 --python code/geometry.py -- --root "$ASSETS" --out out/geo --samples 12
python3 code/plates.py .
blender -b --factory-startup --python-exit-code 1 --python code/yard.py -- --root "$ASSETS" --out out/yard --samples 8 --w 2048 --h 1152
python3 code/yard-png.py out/yard conds/yard-depth
blender -b --factory-startup --python-exit-code 1 --python code/interior.py -- --root "$ASSETS" --out out/rays --samples 1 --w 2048 --h 1152 --views 12346
python3 code/rays.py .
```

## 复核

[archive.py](code/archive.py) 只拷贝 PNG 与允许公开的参数。批次另存后使用 [blind.py](code/blind.py) 将顺序打乱，按 [blind.md](blind.md) 先记录观察再读映射。归档哈希相同表示重现同一文件，不计作额外独立证据。用 [gallery.py](code/gallery.py) 检查所有 PNG 解码、长宽、哈希、基线引用和反馈源，再写出页面。不要将新试验覆盖在当前 frames 目录。

## 车窗局部去噪复跑

保留透窗与原始两份深度。每个机位一次启动内部连续重采两张，第一张记录基准预测，第二张限制车内变化。使用同一份权重，退出采样上下文即恢复原函数。

```sh
for j in 1 2 3 4 6; do
  sample_p1 code/detail.py "sealed$j" "$j" 1287 2 3.6 interior exhaust rays envelope
done
```

在公开副本中执行 python3 code/verify.py 可离线核对图片文件、尺寸、深度、区域次数、审片序号和 Markdown 链接。对照图由 sets.py、window-check.py 生成，轮内检查使用 position-check.py。参考原图和计算结果分别保留。
