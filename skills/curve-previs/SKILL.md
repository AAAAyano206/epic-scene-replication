---
name: curve-previs
description: 用 Blender 生成原创海岸公路车队和逐帧真值，用相同输入比较 MiniMax H3 的首尾帧和视频参考，再检查密集队形的数量、运动及摄影机漂移。
---

# 海岸弯道预演、生成与验片

## 用途和边界

给定同向三车道、主车动作时刻和随行车数，生成 6 秒的可编辑三维场景、参考视频、深度图、车辆实例编号和边缘图。再用同一镜头测 H3 的结构保持。预演采用简化车模，未经写实资产验收。案例见 [R03](../../research/2026-12-14-curve-previs/README.md)、[R04](../../research/2026-12-14-curve-anchors/README.md)、[R05](../../research/2026-12-14-curve-reference/README.md)、[R06](../../research/2026-12-14-curve-scale/README.md)。

## 输入和输出

视频提交器也可独立使用。单首帧传 `--first first.png`，首尾帧传 `--frames first.png last.png`，视频传 `--video previs.mp4`，三选一。单首帧与首尾帧支持 4 或 8 步。已用[雨港追逐](../../research/2026-12-14-quayside/README.md)核验单首帧的工作流、任务回执与收片。模型工位沿用港城的已验证连接配置。`watch` 只凭原任务号读取结果，遇到连接中断最多连续重试两次，不重发生成请求。

- [导演分镜](direction.md)给出节拍。[layout.py](layout.py)定义米制轨迹、相机和车序。[cars.py](cars.py)和[terrain.py](terrain.py)直接建模。纯程序资产，无外部影片或网格。车辆原点位于地面车身中心，前方为局部 +Y，镜头朝车队后看。沿中心线弧长设置进度，在法向偏移 0、±3.7 米。红车 19 米/秒，银车落后 1.7 米，黑车用分段三次函数加速追近。仅计算运动学，不包括轮胎动力学和碰撞求解。
- [build.py](build.py)使用 Blender Python 模块生成带关键帧的 .blend，并将物体三角面、法线、材质、逐帧模型矩阵与视投影矩阵写入本地 NPZ。Blender 中帧范围为 1 至 144，报告和文件帧号为 0 至 143。普通相机高 4.2 米、焦距 32.5 毫米，高机位 22.5 米、24.8 毫米，传感器宽 36 毫米。
- [render.py](render.py)和[着色器](shade.frag)用 ModernGL 离屏渲染 Blender 导出的网格和矩阵。1.5 倍超采样，2048² 阴影图。逐帧输出 color 彩色 PNG、depth 相机纵深厘米值的 16 位 PNG、id 车辆编号单通道 PNG、edges 灰度亮度边缘。背景 ID 为 0，深度 0 代表天空。预览 .blend 时直接按渲染键不会得到同款材质，应按下述命令生成。
- [pack.py](pack.py)检查可见性、边距和输入哈希，导出无声 1344 × 768、24 帧/秒 MP4。所有重型文件在实验的 `outputs/`，本地保留。相机、朝向、接地点、进度、实例框和指纹分别见 `logs/*-scene.json`、`*-render.json` 与 `*-check.json`。
- [prompt.py](prompt.py)只填入[模板](cinematic.txt)的车数和后车排列，高机位另改摄影机高度描述，参考视频组增加 `<Video 1>`。实际请求用本轮 `prompts/` 的文本留证。

## 本地环境与复跑

本机 Python 3.11.15、bpy 4.5.3 LTS、NumPy 1.26.4、OpenCV 4.11.0、ModernGL 5.13.0、glcontext 3.0 以上、Pillow 13.0.0、FFmpeg 9.1。需要支持 OpenGL 3.3 的离屏上下文，本机实测 Apple M5 的 OpenGL 4.1。面板字体使用 macOS 系统黑体和 Helvetica。默认不启动服务。在仓库根目录用全新目录复跑，避免覆盖原证据。

```sh
uv venv --python 3.11 .runtime/gl
uv pip install --python .runtime/gl/bin/python bpy==4.5.3 numpy==1.26.4 opencv-python-headless==4.11.0.86 moderngl==5.13.0 glcontext==3.2.0 pillow==13.0.0
py=.runtime/gl/bin/python
t=skills/curve-previs
dev=research/YYYY-MM-DD-curve-previs
scale=research/YYYY-MM-DD-curve-scale
mkdir -p "$dev/shots" "$scale/shots"
"$py" "$t/build.py" "$dev"
"$py" "$t/render.py" "$dev" chase
"$py" "$t/pack.py" "$dev" chase
"$py" "$t/build.py" "$scale" --wide
for n in 3 5 10 20; do
  "$py" "$t/render.py" "$scale" "high-$n" --wide --count "$n"
  "$py" "$t/pack.py" "$scale" "high-$n"
done
```

高机位 .blend 含完整 20 车，`--count` 按编号过滤，不重排已有车。更换 Blender、驱动、字体或编码器可能改变逐像素哈希。[verify.py](verify.py)只复核本轮指定目录，重渲染时额外以名称 `repeat` 在开发目录重复 render 和 pack。

## 需要真实算力的步骤

依赖与 R01 相同的已部署工位、经核验的 SSH 环境变量和空闲双卡实例，见[运行前提](../../research/2026-12-14-h3-vehicle-baseline/REPRODUCE.md)。一次只提交一个片号。下例两次 submit 各产生一条新请求。

```sh
a=research/YYYY-MM-DD-curve-anchors
b=research/YYYY-MM-DD-curve-reference
mkdir -p "$a/prompts" "$b/prompts"
"$py" "$t/prompt.py" "$a" anchors
"$py" "$t/prompt.py" "$b" motion --video
python3 "$t/h3.py" submit "$a" anchors --seed 26121402 --steps 4 --frames "$dev/outputs/chase/color/000.png" "$dev/outputs/chase/color/143.png"
python3 "$t/h3.py" submit "$b" motion --seed 26121402 --steps 4 --video "$dev/outputs/chase.mp4"
python3 "$t/h3.py" watch "$a" anchors
python3 "$t/h3.py" watch "$b" motion
python3 skills/vehicle-chase-h3/review.py "$a" anchors
python3 skills/vehicle-chase-h3/review.py "$b" motion
python3 "$t/audit.py" "$a"
python3 "$t/audit.py" "$b"
```

规模组用 `prompt.py "$scale" "cars-$n" --high --count "$n"`，对应两图为 `high-$n/color/000.png` 和 `143.png`。仅选择空闲工位。提交中断时查看原请求和远端记录，已有 ID 只用 collect 或 watch 续取。若明确返回未提交，保留失败记录，确认无任务后等待空闲。检测到不明回执或哈希冲突就停，禁止盲目重新提交。不要修改共享服务。

## 评测

- [detect.py](detect.py)使用[已校验的 YOLOX-S 权重](../_shared/vehicle-visibility/SKILL.md)。本轮检测环境 OpenCV 5.1.0，位置框用交并比（Intersection over Union，IoU）至少 0.3 贪心一对一匹配。命令为 `python3 "$t/detect.py" 视频路径 预演-render.json 输出-detect.json`。对同一预演也运行以测漏检。[timing.py](timing.py)用低机位三车预演第 72 帧的左右车底部差值作参照，具体取画面左车和中央车，连续五帧达到该阈值才记为候选时刻。
- 高机位的通用模型及固定图块均有漏检。用 `"$py" "$t/flow.py" "$scale" 20 --source` 和去掉 `--source` 分别比较源与生成。首尾掩码只用于初始化，跟踪中间帧时未使用对应真值。两端分别使用稀疏金字塔 Lucas–Kanade 光流，前后追踪位置差小于首末较窄框宽的 35%，位移获至少 3 点支持且不挤占另一中心，才记为一致。该方法只能跟随已有特征，无法排除新车、局部变形或外观相似的替换。对照同刻图复核。保留 [track.py](track.py) 的固定图块负结果。
- [panel.py](panel.py)为本批次的四画面合成，默认比较 R02–R05，添加 `--scale` 比较各档规模。整片只保留右下角一路声音。对照面板不计入新生成秒数。
