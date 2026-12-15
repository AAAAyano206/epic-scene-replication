---
name: harbor-city
description: 在可编辑的 Blender 港城街区复测公交并线、两次制动、相邻车道超越和独立侧翻镜头，检查构图、资产接地、局部编辑与视频生成漂移。
---

# 港城多车实验

适用范围为两条共用机动车道中心线的原创直路。建筑、车辆、摄影机与时间线通过 bpy 构建。输入为本地授权资产、地图摘录、配置和动作函数。输出为原生工程、逐帧位置、PNG、媒体、哈希、耗时和失败记录。过往实测见[审片台](../../research/2026-12-14-harbor-motion/screening.html)。

## 先检查环境

仅从工程根目录执行。实测 Apple M5、Python 3.11、Blender 4.5.3 LTS、FFmpeg 9.1。渲染默认 Metal。其他显卡可以尝试设置 HC_DEVICE 为 Cycles 设备类型，CPU 复核用 render.py 的 --device CPU。画面对照使用带 drawtext 的 FFmpeg 完整版和系统中文字体。

以下命令适用于独立的复现实验副本。实验脚本以本轮日期目录为目标，重建会替换同名本地工程和画面。复用已生成的文件时直接运行检查或换一个输出目录，保留原回执。H3 提交检查会阻止同一组合重复提交。

```sh
uv venv --python 3.11 .runtime/gl
uv pip install --python .runtime/gl/bin/python bpy==4.5.3 numpy==1.26.4 requests==2.34.2 opencv-python-headless==4.11.0.86
p=.runtime/gl/bin/python
s=skills/harbor-city
d=research/2026-12-14-harbor
"$p" "$s/materials_fetch.py"
"$p" "$s/car_fetch.py"
"$p" "$s/geography-fetch.py" harbor
"$p" "$s/geography-fetch.py" market
```

[车辆许可和改动](vehicle-assets.md) · [地图来源](../../research/2026-12-14-harbor-city/logs/geo-source.json) · [贴图许可](../../research/2026-12-14-harbor-city/logs/materials.json)。地图服务返回当前数据，精确重放依赖相同缓存哈希。已有原生工程的贴图已经打包，直接打开无需联网。

## 快速检查和复现

```sh
"$p" "$s/traffic_tests.py" -q
"$p" "$s/stage.py" .runtime/check.blend .runtime/check.json --seed 137 --count 20
"$p" "$s/render.py" .runtime/check.blend .runtime/check --views street low rain --width 960 --samples 6 --shutter 0
"$p" "$s/contact.py" .runtime/check.blend .runtime/check-contact.json
"$p" "$s/frame_check.py" .runtime/check.blend .runtime/check-camera.json
```

检查图中红车的轮胎、车漆、窗线与公交位置。contact 对 16 个轮组检查 144 帧的实际顶点，超出 15 毫米退出。frame_check 只做名义车身包围盒投影。相机和物体同时发生运动时用 --video，帧从 0 开始，--end 不含右端点。--resume 核对工程和图像哈希及渲染设置。

### 四阶段的本地过程

```sh
sh "$s/direct.sh"
sh "$s/variants.sh"
"$p" "$s/audit.py"
sh "$s/views.sh"
sh "$s/action.sh" build
sh "$s/action.sh" sample
sh "$s/action.sh" edit
sh "$s/action.sh" incident
sh "$s/transfer.sh" count
sh "$s/transfer.sh" frames
sh "$s/transfer.sh" movie
sh "$s/compare.sh" views
sh "$s/compare.sh" transfer
sh "$s/compare_edits.sh"
```

- stage.py 可选 --hero code、--hero swap、--delay 1、--count 120、--variant market --seed 271 或 --setup incident。天气通过 render.py 的 --weather day、wet、night 选择。单车改色的实测命令见 [transfer.sh](transfer.sh)。
- 轨迹始终按世界坐标和米制生成，主街指向正 Y。后车制动跟随公交事件偏移。不是实时自动驾驶和刚体事故模拟。
- [人群工具](../harbor-crowd/SKILL.md) 生成两份工程后，分别运行以下检查。初版输入命名为 crowd-initial.blend，修订版为 promenade.blend。

```sh
"$p" skills/harbor-crowd/visible.py --device CPU --samples 3
sh "$s/scale.sh"
```

### H3 和剪辑

[运行入口与工位检查](h3-README.md)独立于上述本地步骤。只有准备、预检和查询不生成新任务。四个正式任务均已有回执，复查时使用 status 和已有输出。本轮原高机位测试两组，剪辑版只做整段，市场街只做首尾帧。下面的合成和质检不提交新任务。

```sh
sh "$s/compare.sh" models
sh "$s/conform.sh"
sh "$s/market_compare.sh"
sh "$s/compare.sh" reel
"$p" "$s/tracker.py"
"$p" "$s/cuts_check.py"
"$p" "$s/report.py"
```

[验片脚本](report.py) 全量解码输出，核对帧回执、正式模型返回与 SHA-256，更新清单。不同种子的模型效果和主观画质没有确定性。发现丢车或切点变化时，先保留三维母版，再从现有候选选段。未验证的组合不能以别组的成功回执代替。
