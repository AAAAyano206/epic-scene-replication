# Breakline 的 Cycles → DLSS 实测接口

这条路径复用项目中已经由 NVIDIA NGX 返回成功状态的 Vulkan 评测器，固定本轮测试为 **1280×560 → 1920×840**、DLSS Super Resolution Quality。它不是帧生成，也不把 Lanczos 或普通插值标成 DLSS。

九帧真实接口试验的机器回执、方向检查和时序对照见 [`pilot-results.json`](pilot-results.json)。它只通过 NGX 接口门槛，画质仍待长序列和原生分辨率参考验证。

## 交换格式

Cycles 每帧输出一个 OpenEXR MultiLayer。必须包含 `Combined.RGBA`、`Depth.Z`、`Vector.XYZW`。颜色是套 AgX 之前的场景线性值，运动模糊关闭。相机固定 `HORIZONTAL` sensor fit，横纵 jitter 都除以输入宽度。`blender_setup.py` 提供 8 相位 Halton 抖动和元数据记录。

`pack_exr.py` 生成评测器已有的四种输入。

- `*.rgba` 是 1280×560 RGBA16F 场景线性色
- `*.depth` 是 1280×560 R32F 非反转深度，近裁面为 0，远裁面为 1
- `*.mv` 是 1280×560 RG16F 稠密运动，单位为输入像素，方向为当前帧指向上一帧，并去除投影 jitter
- `frames.txt` 每行是 `stem jitter_x jitter_y reset`

Blender Vector 的 RG 表示上一帧到当前帧。X 向左为正、Y 向下为正。打包器转换方向和坐标，并从向量中扣除相机抖动。切镜头第一帧必须 `reset=1`。`validate.py` 会比较选定方向和反向运动对上一帧的重投影误差，动态物体方向未通过时不进入 NGX。

## 远端命令

SDK 头文件、静态库和 `libnvidia-ngx-dlss.so` 放在远端私有的 `.runtime/roll-dlss/sdk`。这些文件受 NVIDIA 许可约束，不进入 Git。

```sh
python3 -m pip install --target .runtime/roll-dlss/deps OpenEXR==3.4.3 numpy==2.2.6
PYTHONPATH=.runtime/roll-dlss/deps python3 research/2026-12-17-breakline/dlss/pack_exr.py \
  --input .runtime/roll-dlss/exr \
  --output .runtime/roll-dlss/input \
  --metadata .runtime/roll-dlss/camera.json
python3 research/2026-12-17-breakline/dlss/validate.py \
  .runtime/roll-dlss/input --report .runtime/roll-dlss/logs/input-validation.json
FPS=120 DLSS_RUNTIME="$PWD/.runtime/roll-dlss" \
  DLSS_SDK_ROOT="$PWD/.runtime/roll-dlss/sdk" \
  VULKAN_PREFIX="$PWD/.runtime/roll-dlss/pkg/usr" \
  bash research/2026-12-17-breakline/dlss/run-ngx.sh \
  "$PWD/.runtime/roll-dlss/input" 6
python3 research/2026-12-17-breakline/dlss/compare.py \
  .runtime/roll-dlss/input --report .runtime/roll-dlss/logs/temporal.json \
  --lanczos-dir .runtime/roll-dlss/lanczos
blender -b --python research/2026-12-17-breakline/dlss/grade_blender.py -- \
  .runtime/roll-dlss/input .runtime/roll-dlss/agx
```

最后一步把 NGX 的场景线性输出交回 Blender，用与主片相同的 AgX `Medium High Contrast` 和曝光 `+0.65 EV` 转换。这样不会把显示变换烘进 DLSS 输入，也不会用近似 sRGB 公式替代主片色彩管理。若主片修改 look 或 exposure，`grade_blender.py` 必须同步修改后重导。

### 长序列的流式跑法

420 帧不需要先落完所有 EXR。先生成完整 `frames.json`，让 Cycles 把帧依次写入监听目录，然后启动下面一条命令。`stream_pack.py` 只在 EXR 文件尺寸稳定后读取，三个 NGX 平面用临时文件原子改名。NGX 在一个持续进程里保持完整时序历史，不能把存储分块边界当成 reset。`CONSUME_EXR=1` 在平面写好后删除本轮生成的 EXR，`CONSUME_INPUTS=1` 在 NGX 输出回读成功后删除对应输入平面。最终主要占用是 1920×840 RGBA16F 输出，420 帧约 5.4 GiB。

```sh
CONSUME_EXR=1 CONSUME_INPUTS=1 FPS=120 \
DLSS_RUNTIME="$PWD/.runtime/roll-dlss" \
DLSS_SDK_ROOT="$PWD/.runtime/roll-dlss/sdk" \
VULKAN_PREFIX="$PWD/.runtime/roll-dlss/pkg/usr" \
PYTHONPATH="$PWD/.runtime/roll-dlss/deps" \
bash research/2026-12-17-breakline/dlss/run-stream.sh \
  .runtime/roll-dlss/exr .runtime/roll-dlss/frames.json \
  .runtime/roll-dlss/sequence 6
```

该命令只清理由自己消费成功的逐帧 EXR 和 NGX 平面，不删除远端任务目录，不关闭共享 SSH 连接。要跑时序指标和 Lanczos 对照的小样时将两个 `CONSUME_*` 设为 0。

## 运行依赖和边界

远端需要 `g++`、`libvulkan1`、`libvulkan-dev`、NVIDIA Vulkan ICD、OpenEXR 3.4.3、NumPy 2.2.6，以及有权使用的 DLSS SDK。当前评测器使用 Vulkan 低分辨率运动向量、自动曝光、Preset K。运行脚本把上一版写死的 24 fps 在私有构建副本中改为本轮 120 fps，公共评测器不被修改。

NGX 成功只由每帧 `ngx=0x1` 和成功帧计数认定。它不等于画质合格。`compare.py` 在场景线性域对 DLSS 和同输入 Lanczos 计算运动补偿后的相邻帧残差与拉普拉斯锐度。残差仍会受到遮挡、光照变化和错误向量影响，不能单独证明没有拖影。必须另做同帧原生 1920×840 Cycles、同输入 Lanczos 与 DLSS 的并排比较，并检查车轮、钢索、碎片、玻璃和遮挡边缘的拖影。没有这组留出比较时，结论写“DLSS 已运行，画质待验证”。


## 正式慢放

第一组原生 120 Hz 画面编号 6276 至 6605，范围为 52.300 至 55.050 秒，右端不含。用 [shot-manifest.py](shot-manifest.py) 记录 330 帧的镜头和抖动。所有帧在同一份时域历史中处理，仅首帧重置。[330 帧返回码](../evidence/ngx-frames.txt)全部成功，运动方向检查通过 329 对。[处理统计](../evidence/ngx-success.json)记录实际输入与输出。第二组翻车独立采样，不经过 NGX。

[五处并排细节图](../evidence/detail-comparison.jpg)从左至右为 1920 × 840 的 Cycles 独立渲染、同输入 Lanczos、DLSS Quality、最终合成。原生为每像素 48 个样本，低分辨率输入为 18 个。初版警灯边沿和门字发软，因此用 [resolve.py](resolve.py) 在场景线性域校正当前帧的亚像素偏移，按颜色差异控制 DLSS 占比，反差大处降低旧帧贡献。没有插入新时刻。

[五块裁切](../evidence/detail-metrics.json)相对高采样原生图的平均峰值信噪比（Peak Signal-to-Noise Ratio，PSNR）分别是 Lanczos **30.00 dB**、单用 DLSS **28.31 dB**、最终混合 **30.86 dB**。这批图参与了参数调整，且含 JPEG 编码误差。它们只能反映本段回修结果，缺少独立留出测试。不能据此断言全部画面没有重影。
