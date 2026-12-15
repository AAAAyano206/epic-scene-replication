---
name: splat-dlss
description: 从现有三维高斯资产重新生成颜色、深度和运动向量，用 Linux Vulkan 与 NVIDIA NGX 实测 DLSS 超分辨率、原生 DLAA 和同滤波对照。
---

# 三维高斯与 DLSS 复跑

**输入**　需要上一轮可重渲染的高斯场景、相机与车辆时间线。只有视频文件时缺少真实的视深和运动对应关系。执行步骤针对本项目的两个场景，其他高斯场景需要实现 `geometry.scene(i)`。普通直接渲染仍调用原来 `draw`，本工具单独调用 `draw_temporal`。

**依赖**　使用自己有权使用的 [NVIDIA DLSS SDK](https://github.com/NVIDIA/DLSS/tree/9981c6350dc58c0ce21f024fd65e31e851c31689)，包括 `include/`、`lib/Linux_x86_64/libnvsdk_ngx.a` 和 `lib/Linux_x86_64/rel/libnvidia-ngx-dlss.so.310.9.16`。SDK 二进制、主机配置和登录信息均不入库。实际试验环境见 [host.json](../../research/2026-12-14-splat-dlss/logs/host.json)。使用 Ubuntu 22.04 x86_64、g++、Python 3.10、可用的 NVIDIA Vulkan 驱动。无需桌面会话。

## 仅复制实验依赖

在服务器的个人临时目录中保留下列相对路径。不要从项目根目录整包同步。完整跑法会保留多个版本的原始平面，预留约 40 GiB 空间。此次分批验证后提前释放已消费的输入，实际工作目录约 25 GiB。

```text
skills/splat-dlss/
skills/vehicle-splats/{field,scans,arcade,crossing,studio}.py
skills/vehicle-splats/splat.cpp
.runtime/splats/{chevy,dodge-durango,toyota-camry}.ply
research/2026-12-14-vehicle-splats/outputs/{street,viaduct,intact,lead,wreck}.ply
research/2026-12-14-vehicle-splats/logs/alignment.json
research/2026-12-14-harbor-cascade/logs/pileup.json
sdk/include/
sdk/libnvsdk_ngx.a
sdk/lib/Linux_x86_64/rel/libnvidia-ngx-dlss.so.310.9.16
```

若依赖尚未安装，按本轮方法在临时目录下解包，系统已有 Vulkan 时可以跳过 apt 命令。完整实验不依赖常驻服务。

```sh
mkdir -p pkg deps
apt download libvulkan1 libvulkan-dev vulkan-tools libwayland-client0
for f in *.deb; do dpkg-deb -x "$f" pkg; done
python3 -m pip install --target "$PWD/deps" numpy==2.2.6 scipy==1.15.3 plyfile==1.1.3 opencv-python-headless==4.12.0.88 pillow==11.3.0 imageio-ffmpeg==0.8.2
bash skills/splat-dlss/run-linux.sh 0 probe
```

根据输出和当前负载选择空闲 Vulkan 设备。下列命令只选一种。本轮三条完整序列用索引 7，滤波小样用索引 6。不同主机 Vulkan 的序号与其他工具的序号不一定相同。

```sh
bash skills/splat-dlss/run-linux.sh 7 quality
bash skills/splat-dlss/run-linux.sh 7 full
```

- `probe` 仅检查硬件和推荐分辨率。命令返回不代表所有画面已处理，需要检查 `feature_create_result` 和每帧 NGX 状态码。
- `quality` 仅跑修订后的 DLSS Quality 和同滤波 Lanczos，生成两条无声 MP4。
- `full` 运行初版、原生、DLAA 和修订分支，编码 5 条无声 MP4，导出配对指标、镜头清单、日志与局部图。封装脚本按顺序执行本轮命令，本轮实际分批运行并另做了偏移符号和滤波小样。Linux 外层脚本做过语法检查，未在空机器整套重跑。
- 有效的 DLSS 状态为 0x1。主镜头切点和每个独立片段第一帧设 reset，禁止跨镜头累积。颜色 RGBA16F，深度 R32F，近 0 远 1。位移 RG16F，单位为输入像素，记录从当前指向上一帧的未抖动位移。采样点采用 32 相位 Halton，提交的是投影实际位移。对应的颜色、深度、速度文件须逐帧同名。切点以外分批重启推理会损失历史。
- 每个像素选贡献最大的高斯提供深度和速度。运动向量覆盖相机、刚体运动、压缩、车轮、对齐平移。反射和粒子按静态点处理，不包括自身运动。更换资产后需复核行身份和时序，不能直接配对可变裁剪表。

## 本地收尾

把完整模式的 `result/*.mp4` 带回本机 `.runtime/dlss/raw/`，`result/shots/` 对应 `.runtime/dlss/crops/`，`matched/` 中的 035 和 190 的 jitter、z、velocity 三类 PNG 放在 `.runtime/dlss/samples/`。把 `result/logs/` 复制到本轮实验的 `logs/`。本机需有上一轮两条 WAV 和相同的 Python 环境。运行

```sh
.runtime/splats/env/bin/python skills/splat-dlss/test-temporal.py
.runtime/splats/env/bin/python skills/splat-dlss/deliver.py
```

`deliver.py` 用哈希核实传输，直接复用 H.264 画面，拼接原音轨，验证 360 帧和音频，生成抽帧。只选 quality 时可直接查看无声片。确认结果已回传后，回收本次独立临时目录，退出连接。详见[对照结论](../../research/2026-12-14-splat-dlss/README.md)。
