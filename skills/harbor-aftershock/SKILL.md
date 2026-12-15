---
name: harbor-aftershock
description: 在港城四车碰撞工程上换车，重算独立车流并按实测损伤和街景问题逐镜补拍。
---

# 港城追逐 · 余震

[实验记录与成片](../../research/2026-12-14-harbor-aftershock/README.md)　·　[事故底稿](../harbor-impact/SKILL.md)　·　[车流](traffic.md)　·　[街区](district.md)　·　[局部破损](wreck.md)

适用于保留港城事故时间线、改变演员外观、车流反应和光照的任务。当前只验证过这一条直街。道路轴线、事故坐标、车身尺寸、场景物体名和街角坐标是输入的一部分。

## 输入和运行环境

在项目根目录调用。Python 3.11.15、Blender Python 模块 bpy 4.5.3 LTS、NumPy 1.26.4、OpenCV 4.11.0、Pillow、FFmpeg 9.1 和可用的 Apple Metal 设备。默认单进程执行，关闭常驻服务。对照图使用 macOS 字体。

- 需要上一轮的 `research/2026-12-14-harbor-impact/outputs/breakaway-final.blend`、`mix.wav` 和对照片 `breakaway.mp4`，以及同轮的碰撞状态和修订记录。代码复用 `skills/harbor-impact` 与 `skills/harbor-city`。
- [本轮输入清单](../../research/2026-12-14-harbor-aftershock/logs/sources.json)记录本地路径和 SHA-256。[来源及处理](../../research/2026-12-14-harbor-aftershock/README.md#素材与署名)包含新车、环境光和墙地材料。两种已转换车模与扫描贴图位于 `.runtime/aftershock/`。开发阶段的傍晚光照只用作失败对照。工程文件自身已打包。
- 执行新实验时，先为新目录设置 `core.py` 的 BASE，并同步 `reaction.py`、`traffic.py` 与 `wreck.py` 的日志输出。下列命令是本轮的原位复跑，会写入同名工程和报告。仅重做成片时执行最后一行，免去重建。

## 运行

```sh
set -eu
export VECLIB_MAXIMUM_THREADS=1
s=skills/harbor-aftershock
p=.runtime/gl/bin/python
"$p" "$s/reaction.py"
"$p" "$s/stage.py" --build aftershock --modules traffic district wreck hardware weather director clearance
"$p" "$s/corner.py"
"$p" "$s/press.py"
"$p" "$s/contact.py"
sh "$s/render-reel.sh"
```

1. `reaction.py` 在 96 Hz 产生有事故和无事故的两个状态文件。`traffic.py` 使用关联场景中的原始车道横向偏移与轮径，按行程重算轮速。若车辆中心跳转、车距为负或转角超限，先检查初始状态、车道与时间映射。
2. `stage.py` 按顺序更换红黄两车、更新清漆玻璃、改写机盖斜折线并标定黄车首个接触区域。随后加载车流、店铺、窄折痕、车灯与牌照、扫描材质、摄影机及驾驶员。两级包围盒检查不通过时流程停止，保留日志。
3. `corner.py` 从主工程制作街口版。它剔除路口上方的悬空附属件，以变形后的网格定位裂纹、擦伤。再由 `press.py` 从两个工程各制作一个小件修订版。不要把一个工程的摘要套到另一个工程。
4. `contact.py` 按最终选用的工程检查接触网格和两个指定镜头的黑车边距。检查 [contacts.json](../../research/2026-12-14-harbor-aftershock/logs/contacts.json) 的相交对象和边距。它采样车体网格和摄影机视锥，不能判定玻璃裂纹是否离面、观察者是否能看见所有碎片。
5. `render-reel.sh` 逐镜渲染，`finish.py` 调用 `selection.py` 补渲 25 帧，再调色、加拟音与封装。以工程摘要、帧号、分辨率、采样、快门及 PNG 摘要核实续跑条件。没有补帧和慢动作插帧。可用 `finish.py --partial` 先处理已经到齐的帧。只制作声音时用 `finish.py --sound`。
6. `screen.py` 对成片完整解码，校验镜头、参数、帧数、声音与图片哈希。用上一版 MP4 和本版解码帧生成同刻比较。开发过程的试拍图可选，若不存在则跳过对应失败示例。项目收录的是本次实测图。

## 回归检查

在已经生成四份工程和接触记录后，运行 `.runtime/gl/bin/python skills/harbor-aftershock/test_motion.py`。它从头积分有事故与无事故两种情形，检查速度、转角、停车、逐帧取景边界和所用工程摘要。

## 输出和限制

最终交付位于 `research/2026-12-14-harbor-aftershock/outputs/aftershock.mp4`。以 [edit.json](../../research/2026-12-14-harbor-aftershock/logs/edit.json) 标识每一帧的来源工程。主工程 198 帧、街口版 161 帧、牌照与灯腔版 15 帧、饰条版 10 帧。成片顺序以帧号为准。媒体、原始模型、场景与中间 PNG 保留在被忽略的本地目录。

四车的物理解算继承自主工程。表面折线、部分碎片、裂纹和街角配置依赖此次接触位置。换成弯道或不同路口时应先重建路径与障碍坐标，并重新求解事故车。在没有新的几何、相机与盲看证据前，不能把本轮验证外推到其他影片。
