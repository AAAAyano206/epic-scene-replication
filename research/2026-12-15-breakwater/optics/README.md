# 《破浪》偏置追撞的双机位渲染

[双机位与解算读数](../outputs/telemetry.mp4)　·　[14 秒侧跟慢放](../outputs/structure-final.mp4)　·　[6 秒轮胎慢放](../outputs/tire.mp4)　·　[场景文件](impact-optics.blend)　·　[结构数据](../physics/README.md)

## 从结构数据到镜头

时间范围为碰前 1 秒到碰后 2.5 秒，模型采用米制，沿 +Y 行驶，+X 指向车辆右侧。每秒 96 个时刻，序号 97 为接触零点。银车左后与黑车右前相撞。侧跟摄影机从车身左侧拍摄，近侧黑车前轮是左前轮。机械示意中能正面看清轮胎径向压缩和抬升，不能由这个机位直接量出远侧受撞车轮的形变。

- [build.py](build.py) 读取 [impact-96.npz](../physics/impact-96.npz)，生成车体、轮心、悬架、梁和碎片的动画。场景保留两个原型模型，黑色越野车 44,605 个三角形，银车 149,996 个三角形。两件资产均来自 [Tevy 的 CC0 模型](../../2026-12-15-night-run/pursuers.py)，[固定来源及原始文件哈希](../../../skills/harbor-impact/motors-sources.md)可供核对。环境光为 Poly Haven 的 [Modern Evening Street](https://polyhaven.com/a/modern_evening_street)，另用项目中已有的沥青、砖墙和铺地纹理。场景文件已打包素材。
- [wharf.py](wharf.py) 在渲染时重建仓库立面，添加砌体、门、梁、栏杆和窗棂，调整湿路反光、轮胎材质与侧逆光。首版缺少建筑细节，路灯还会挡住接触点。修改后窗格仍有重复感。
- [response.py](response.py) 把求解器的横轴旋转转成车辆局部坐标。每一帧先把胎面换到世界坐标，再按路面高度压平下缘并展宽。轮毂、轮圈和卡钳不随胎侧压缩。第二次渲染将胎面半径补至解算输入的 0.390 和 0.345 米。保险杠与尾灯附近的外板随损伤折叠，未直接显示原先像厚板的代理零件。
- [axle.py](axle.py) 使近景机位随黑车车身而动，焦点在轮胎外缘。相同物理时刻的两台摄影机均按 24 帧每秒播放。时序对照图由 [telemetry.py](../telemetry.py) 生成，读取接触力、五条承载路径累计塑性压溃、连梁断裂数和左前轮高度。

## 复跑

Blender 4.5.3 LTS，Cycles 与 NVIDIA OptiX，每进程一张卡，输出 1344×768、16 位 PNG。侧跟采样上限 32，轮胎 24，快门 0.42，使用 Open Image Denoise。场景内保留构建时的预览设置，正式输出请走 [render.py](render.py) 加载以上脚本。开始前确认所选显卡空闲，使用新的输出目录。

在本目录运行下列命令可用单卡复跑。多卡脚本 [batch.sh](batch.sh) 采用本轮的 1、2、3、5、6、7 号卡，帧步长为 6。本轮另用 0 号卡跑轮胎，4 号卡始终由原任务占用。

```bash
CUDA_VISIBLE_DEVICES=1 blender -b impact-optics.blend -P render.py -- render-main --camera main --first 1 --last 337 --width 1344 --samples 32 --shutter .42
CUDA_VISIBLE_DEVICES=0 blender -b impact-optics.blend -P render.py -- render-wheel --camera wheel --first 25 --last 168 --width 1344 --samples 24 --shutter .42
ffmpeg -framerate 24 -start_number 1 -i render-main/%04d.png -frames:v 336 -pix_fmt yuv420p -c:v libx264 -crf 13 -preset veryfast -movflags +faststart ../outputs/structure-final.mp4
ffmpeg -framerate 24 -start_number 25 -i render-wheel/%04d.png -frames:v 144 -pix_fmt yuv420p -c:v libx264 -crf 13 -preset veryfast -movflags +faststart ../outputs/tire.mp4
```

337 帧含终点，14 秒版使用前 336 帧。首轮侧跟的第 37 至 180 帧另存为 [视频生成的运动参考](../outputs/motion.mp4)。重渲后的 144 帧双机位从侧跟第 25 帧开始对齐。原始帧与场景哈希见[首轮](../logs/renderer.jsonl)、[重渲](../logs/second.jsonl)和[轮胎](../logs/tire.jsonl)。生成片保留了渲染的规则反光与重复窗格，未进入电影剪辑。

## 仿真限度

结构层只模拟两辆车的偏置接触、塑性压溃与失效阈值。面板折痕由损伤驱动的形态键及补充曲线控制。七个分件槽中四件达到脱离阈值，画面没有逐件重建其独立脱落网格。轮缘压缩取决于简化载荷和地面投影。未做实车标定、焊点断裂或玻璃裂纹传播仿真，也没有从同一套结构解算推导后续的翻滚与公交碰撞。
