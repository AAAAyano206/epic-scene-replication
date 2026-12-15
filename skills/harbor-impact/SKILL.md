---
name: harbor-impact
description: 在港城直路上计算四车碰撞、翻滚和碎片，烘焙可编辑的 Blender 工程，检查实车网格接触，按镜头补渲并交付 16 秒有声短片。
---

# 港城连环碰撞

[研究记录](../../research/2026-12-14-harbor-impact/README.md)　·　[本地成片](../../research/2026-12-14-harbor-impact/outputs/breakaway.mp4)　·　[修订工程](../../research/2026-12-14-harbor-impact/outputs/breakaway-final.blend)

## 输入和输出

- 在仓库根目录运行。输入为[港城工程](../../research/2026-12-14-harbor-city/outputs/port.blend)、三个原始及解码后的车辆文件、[初始条件](../../research/2026-12-14-harbor-impact/logs/take.json)、[本次接地校准](../../research/2026-12-14-harbor-impact/logs/contact-preliminary.json)和两条声音素材。场景米制，沿街前进为 +Y，+Z 向上。动作用秒，成片以 0 为首帧，Blender 帧号加 1。
- `logs` 保存输入、求解记录、检查和指纹。`outputs` 保存本地工程、碎片轨迹、分镜帧、声音和成片。终片 1280 × 576，24 帧/秒，384 帧，H.264 与双声道 AAC。单看工程用 `breakaway-final.blend`。工程包含动画、镜头、材质和纹理，最终调色与混音在工程外完成。
- 在已有交付目录中，只读核验可执行 `.runtime/gl/bin/python skills/harbor-impact/verify.py`，会刷新检查报告和抽帧。下面的重建步骤会覆盖同名结果，复跑时使用独立副本，连同上一轮的本地工程一并复制。

## 环境与车辆

实测 Python 3.11.15、Blender 4.5.3 LTS、Cycles Metal、MuJoCo 3.4.0、FFmpeg 9.1。已配好 [harbor-city](../harbor-city/SKILL.md) 的机器可沿用渲染环境。重装时可采用以下命令。

```sh
s=skills/harbor-impact
r=research/2026-12-14-harbor-impact
p=.runtime/gl/bin/python
m=.runtime/impact/physics/bin/python
mkdir -p .runtime/impact "$r/outputs" "$r/shots" "$r/logs"
uv venv --python 3.11 .runtime/gl
uv pip install --python "$p" bpy==4.5.3 numpy==1.26.4 opencv-python-headless==4.11.0.86 pillow==13.0.0 requests==2.34.2
uv venv --python 3.11 .runtime/impact/physics
uv pip install --python "$m" numpy==1.26.4 mujoco==3.4.0
curl -fLsS https://tevy.dev/models/suv/v1/lod0.glb -o .runtime/impact/motors-suv.glb
curl -fLsS https://tevy.dev/models/family-sedan/v1/lod0.glb -o .runtime/impact/motors-family-sedan.glb
curl -fLsS https://tevy.dev/models/city-bus/v1/lod0.glb -o .runtime/impact/coach-city-bus.glb
```

按[黑车、银车解码](motors-sources.md)和[公交解码](coach.md)准备 glTF Transform 4.5.1 与 KTX 4.4.2，保留三个原始 GLB 供校验。所需文件为 `motors-suv-import-full.glb`、`motors-family-sedan-import-full.glb`、`coach-city-bus-import.glb`。解码后检查座舱、轮组与尺寸。母文件不参与形变。音效由 `sound_mix.py` 首次执行时缓存，哈希不符会停止。

## 重现求解和声音

```sh
"$m" "$s/search_take.py"
"$m" "$s/solve.py" --duration 7.65 --params "$(cat "$r/logs/take.json")" --write
"$m" "$s/dynamics_test.py"
"$m" "$s/fracture.py"
"$p" "$s/sequence.py"
"$p" "$s/score.py" "$r/logs/timeline.json"
"$p" "$s/sound_mix.py"
```

`search_take.py` 默认复查第 469 号。完整搜索用 `--scan .runtime/impact/recheck.jsonl --jobs 1`，输出路径须未占用。从 0 到 899 依次用 34532 加序号作种子，每组计算 3.8 秒。筛选黑车局部向上轴在世界 Z 轴的分量最低值 ≤ −0.78。该阈值只筛候选。成片的翻覆由 7.65 秒重算、两次以上横滚过侧、末姿态及移开黄车的对照一起验证。[声音层说明](score-README.md)只描述合成底轨，最后混音还叠加引擎录音与碰撞拟音。

## 工程和接触检查

```sh
"$p" "$s/build.py"
"$p" "$s/contact_check.py" scene
"$p" "$s/longitudinal.py" --initial
"$p" "$s/pickups.py"
"$p" "$s/contact_check.py" final
"$p" "$s/longitudinal.py"
"$p" "$s/panel_check.py"
"$p" "$s/traffic_check.py"
PYTHONPATH="$s" "$p" -c 'from verify import verify_assets, summarize_contacts, check_geometry; print(verify_assets(), summarize_contacts(), check_geometry())'
```

`build.py` 将力学结果按变速时间映射到 14 台相机和车身关键帧。求解代理比实车轮廓简单，校准分三层。

1. `contact_check.py` 读取形变后的顶点。黑车、银车和公交含车身、轮组，红车和黄车只查轮组，剔除水雾。黑车翻转后按校准记录让可见车身落地。
2. `longitudinal.py` 在主撞击前后沿 +Y 移动后车的网格副本，二分定位首个三角面相交边界。正数是接触前尚可前移的距离，负数是解除相交所需的后退量，空值表示区间内未找到边界。这是局部轴向检查，不能解读为最短欧氏距离。根据结果在 `pickups.py` 修正显示位置与牌照回缩，单独另存工程。复跑本镜头可沿用数值，换车或换街必须重新测量。
3. `panel_check.py` 用包围体层次结构（Bounding Volume Hierarchy，BVH）抽查变形后三角面的相交。静态采样无法覆盖快门内每一瞬间。`traffic_check.py` 对主碰撞组以外的配对逐帧做有向包围盒分离轴测试。其余车辆用统一较大的 SUV 盒，两项检查分开记账。

## 渲染和交付

```sh
"$p" "$s/render.py" --tag take --width 1280 --spp 5 --resume
"$p" "$s/render.py" --pickup --tag pickups --width 1280 --spp 5 --resume
"$p" "$s/print_film.py"
"$p" "$s/verify.py"
"$p" "$s/proof.py"
```

每个命令按需运行后退出。两次渲染顺序执行。第一遍读取主工程，第二遍读取修订工程和 `pickup.json` 指定的补拍帧，包含修订点左右的快门邻帧。`--resume` 比对工程、画幅、采样数、快门、机位及图像哈希。中断时保留两个工程，重跑对应渲染命令即可。重建工程后旧指纹会失效。试看片可用 `print_film.py --partial`，只处理完整回执的帧，不封片。

`verify.py` 核对成片输入的逐帧 SHA-256、帧数、剪辑相机、两条流的时长、响度和完整解码。最后七帧主动淡出。输出 `logs/delivery.json`、`logs/video-meter.json` 和从编码成片回抽的 `shots/film.jpg`、`shots/impact.jpg`。`proof.py` 从成片再取同刻对照和连续画面。简模对照需要初版 640 像素取景稿。检查通过后仍须看撞击前后、侧翻和片尾。修改初始条件时要重新选取事件、算碎片、安排机位、校准接触并重制声轨。没有在其他路型上验证固定参数可用。
