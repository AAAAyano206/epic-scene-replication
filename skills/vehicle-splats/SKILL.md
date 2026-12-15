---
name: vehicle-splats
description: 用独立三维高斯车辆、街景和既有事故姿态，直接渲染海港与高架下两个场景，导出单帧 PLY、交互检视器、去车对照和成片。
---

# 三维高斯车辆与街景

适用于重拍本轮机位、检查扫描车辆和验证高斯在已知姿态下的投影。没有实测碰撞参数时只把它用于外观。新车型、新道路必须重新核对尺寸、坐标、地面和接触。不要把样片用的单图场景当成完整街区。

## 输入和输出

- 根目录是本工程。实验目录为 `research/2026-12-14-vehicle-splats/`。所有命令从工程根目录执行。输出放在实验的 `outputs/`，日志和审片图放在 `logs/`、`shots/`。复跑同名输出会覆盖旧版本，需保留时先另存。
- 首次在本机复跑可直接使用 `outputs/inputs/` 下的四张原始 PNG。异机按 [输入和提示词](../../research/2026-12-14-vehicle-splats/README.md#输入和提示词)恢复相同文件，校验 [摘要](../../research/2026-12-14-vehicle-splats/logs/files.json)。换图要重新标定 `scaffold.py` 的轮廓、焦距和地平线。重新生成的图不保证和本机输入相同。
- 三组原始多视角扫描、深度权重和两段音效由 `prepare.py` 按固定地址下载，逐项校验 SHA-256。已有不同的文件时停止并保留原文件。动力学输入是 [上一轮的 96 Hz 姿态和接触记录](../../research/2026-12-14-harbor-cascade/logs/pileup.json)。另依赖同工程 `skills/harbor-impact` 的音效和配乐代码。
- 交付 `splat-reel.mp4`、`breakwater.mp4`、`arcade.mp4`、`turntable.mp4` 和 `inspect.html`。完整首选路径需保留输入和生成的 PLY。浏览器检视器内嵌原车数据，离线打开，只需 WebGL 2 和 gzip 解压支持。

## 一次性执行

实测为 Apple Silicon、macOS 27.2.1、Python 3.11.15、Apple clang 21、FFmpeg 9.1。脚本按 macOS 动态库和冬青黑体路径编写。环境记录见 [environment.txt](../../research/2026-12-14-vehicle-splats/logs/environment.txt)。首次运行先安装 uv、命令行编译器及带 libx264 的 FFmpeg。

```sh
set -e
export VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=3
s=skills/vehicle-splats
d=.runtime/splats
b=research/2026-12-14-vehicle-splats
p="$d/env/bin/python"
uv venv --python 3.11 "$d/env"
uv pip install --python "$p" -r "$b/logs/environment.txt"
"$p" "$s/prepare.py"
"$p" "$s/test-splat.py" -v
"$p" "$s/estimate.py" junction clear approach viaduct
"$p" "$s/scaffold.py" intact lead wreck street viaduct
"$p" "$s/studio.py"
"$p" "$s/viewer.py"
"$p" "$s/audio.py"
"$p" "$s/film.py" capture encode
"$p" "$s/check.py" reload
"$p" "$s/align.py"
"$p" "$s/measure.py"
"$p" "$s/arcade.py"
"$p" "$s/arcade.py" encode
"$p" "$s/review.py"
"$p" "$s/check.py" join
"$p" "$s/prepare.py" index
```

如果环境已存在，跳过创建虚拟环境。只重看三车可从准备资产直接运行 `viewer.py`，不需要街景、深度推理、动力学和渲染。只做一帧检查，可用 `crossing.py 35 116` 或经过配准后调用 `arcade.frame(62)`。正式渲染期间不要替换动态库。渲染温度和并发会影响耗时。程序退出时无需保留服务。

## 数据约定

1. `field.py` 读取与写入标准高斯 PLY。磁盘上旋转为 WXYZ 四元数，尺度存自然对数，透明度存 logit，颜色为球谐（Spherical Harmonics，SH）系数。内存中的尺度与透明度已还原，矩阵最后为三通道直流分量和按基函数排列的高阶系数。
2. 原车局部轴为 Y 向上、车头指向负 Z。按纵向第 0.1 至 99.9 百分位的距离归一。世界投影按 X 向右、Y 向下、Z 向前。相机数组前 12 个数是按行排列的三行四列世界到相机变换，其余为 fx、fy、cx、cy、近裁面和远裁面。海港 1440×720，高架下 1280×640。
3. `splat.cpp` 在三维局部坐标求视向颜色，将各向异性协方差投影到像平面，按距离在每个图块内从前往后合成。独立场景快照为了混合不同来源，已固定该机位的颜色。转车请用原始 SH3 车辆文件或检视器。
4. `arcade.py` 通过 `TIMES` 将输出帧映射到物理秒。使用记录中车头、车尾压缩行程驱动局部坐标，再用形变的雅可比矩阵更新协方差。扫描轮胎局部旋转，底盘为补建。先用 `align.py` 根据指定接触求小范围平移曲线，再用 `measure.py` 独立核对高斯中心距离。所有修正只改视觉位置。换有实体形状或受力变化的车要回原求解器重算。
5. `inspect.html` 将高阶球谐存成半精度，拖动期间复用上一视向的颜色，松开后重新求值和排序。鼠标或单指拖动，滚轮或双指缩放，双击复位。采集外的仰视不可当作车底资料。

## 验收与返工

- 先跑七项底层测试，检查透明度合成、深度、各向异性、视角颜色、裁剪和缓冲区尺寸。抽查 PLY 回读误差，检查同机位局部移除和受影响区域。
- 对所有正式帧核验透明度覆盖、逐帧摘要和物理时间。低于 0.01 的透明度像素会中止正片导出。对照原始输入检查建筑边界和缺面，无黑边也可能发生重复纹理、遮挡错误和车壳变形。
- 编码后逐帧解码，并用 FFmpeg 验证轨道、帧数、音频时长与响度。转载资产时保留 [作者和许可](https://huggingface.co/neelgajera09/beta-splatting-showcase-models)及改动说明。视频、原始扫描和内嵌扫描的 HTML 只存本机。
