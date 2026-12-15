---
name: harbor-cascade
description: 在港城直道场景中联合求解两列事故车、烘焙局部弹塑性车损与可脱离面板，按统一时钟渲染、混音、复算对照组和检查成片。
---

# 港城追逐 · 连锁

## 输入与输出

从仓库根目录运行。依赖 [上一轮封装工程及模型清单](../../research/2026-12-14-harbor-cascade/logs/files.json)、[先前碰撞参数](../../research/2026-12-14-harbor-impact/logs/take.json)和同级的 harbor-aftershock、harbor-impact、harbor-city 脚本。大文件按本机相对路径存放，Git 不包含原视频、生成视频、音频、三维工程和渲染缓存。输入缺失时要先恢复本地资产。源起文档只读。

本轮输出位于 research/2026-12-14-harbor-cascade。成片为 outputs/cascade.mp4，主场景为 outputs/locked.blend，独立对照场景为 outputs/control-locked.blend。日志见 logs，审片抽帧见 shots。所有帧号从零计，Blender 帧号加一。坐标以米为单位，+Y 为车头，+Z 向上。

## 复现主流程

MuJoCo 3.4.0 与 Blender 4.5.3 LTS 分属两个 Python 环境。渲染使用 Apple Metal，单进程顺序执行。正式输出会覆盖同名日志和模型，再实验时先换研究目录。二进制 Blender 工程跨运行可能有不同摘要。每轮内部用文件哈希检查上下游是否一致。

```sh
set -eu
export VECLIB_MAXIMUM_THREADS=1
unset CASCADE_REMOVE
s=skills/harbor-cascade
p=.runtime/gl/bin/python
m=.runtime/impact/physics/bin/python
"$m" "$s/test_pileup.py"
"$p" "$s/test_shell.py"
"$m" "$s/pileup.py" --write
"$m" "$s/breakup.py"
"$p" "$s/assemble.py" --name cascade
"$p" "$s/refit.py"
"$p" "$s/inspect_take.py" locked --mesh
"$p" "$s/inspect_take.py" locked
"$p" "$s/foley.py"
sh "$s/render.sh"
sh "$s/additional.sh"
sh "$s/pickups.sh"
```

查看 [碰撞联合解](pileup.md)、[车身结构](shell.md)及[街区](avenue.md)。关键检查如下。

- 碰撞主解对每辆新增车排除外吸能轨跟本车固定壳体之间的自接触，保留车与车、轮胎与路面的接触。以去掉 a1 后其余车辆的轨迹变化验证因果。累计法向冲量是各接触段的标量和，不能解释为净动量或能耗。
- 车损驱动集中在前后吸能结构。结构位移映射到渲染网格，二次碎件以运动中的车体作碰撞代理。面板与碎片不会反向改变主解。原有损伤件与部件装配的局部修订见 fleet.py 和 refit.py。
- 背景根节点逐帧检查包围盒。联合求解组内的接触另按实际网格抽样检测，结果不能扩大成每个子帧均无穿插。复核主车是否出画时同时看实际帧、摄影机位置和投影。
- render.sh 先出审片帧再补齐全片。已有完整帧只在工程摘要、取景、分辨率、采样、快门和图片摘要均相符时复用。额外机位和去车对照在主渲结束后运行。附加机位是否入片由本轮报告和选片记录确定。

完整复跑保留 [selection.json](../../research/2026-12-14-harbor-cascade/logs/selection.json) 的选段。首次试镜时可只跑到 additional.sh。对比主机位和补拍后，修改取舍再运行 pickups.sh。unit.blend 仅包含试拍时段的有效相机运动，勿作为独立整片渲染。

## 合成与验片

```sh
s=skills/harbor-cascade
p=.runtime/gl/bin/python
"$p" "$s/finish_reel.py"
"$p" "$s/audit_film.py"
"$p" "$s/conform.py"
"$p" "$s/inspect_take.py" final
"$p" "$s/split.py"
"$p" "$s/evidence.py"
```

合成前须有选中帧的全套收据。用 FFmpeg 解码检查视音频，再从压缩成片抽帧。conform.py 以两路取帧记录合并相机和快门，重新打开打包的 outputs/final.blend 验证 480 帧。工程内只含调色与混音前的三维时间线。对照帧沿用主机位和原片物理时刻，重新求解去车世界，结果见 shots/control.jpg 和 outputs/control.mp4。单路、单初始条件下的成功不能直接外推到弯道或夜景。
