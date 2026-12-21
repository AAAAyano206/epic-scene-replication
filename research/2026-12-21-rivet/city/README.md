# 近地真实街区数据与投影

本目录接入许可允许公开衍生画面的实测街区数据。原始包只进入
`.runtime/rivet/city/source/`，公开树保留来源、署名、转换和投影程序。
本轮最终机位来自 `research/2026-12-21-rivet/evidence/camera.tsv`，文件
SHA-256 为 `b70e4e22395d5bd35d03877f509169bff62e0a00b3bfc94a67d80252577555cc`。

## 可用交付

主合成推荐使用 `.runtime/rivet/city/final/frames/`。它含 690 张
`1344 × 624` BGRA 实拍摄影板和 690 张对应的 16 位双目深度图，完整映射
见同目录上层的 `photoplates.tsv` 与 `photoplates.json`。120 帧每秒预览为
`.runtime/rivet/city/final/preview.mp4`。摄影板覆盖 0–58.50 米实测路线，使用
源序列第 0–363 帧。它保留真实建筑、道路、树木、天空和采集时的交通，
适合消除主画面的三维渲染感。

这组摄影板是按路线距离、目标镜头焦距和目标相机高度注册的实拍画面，
**不是**目标相机横向偏移和俯仰角的三维新视角。双目深度适合粗遮挡，不
适合车体接触处的亚像素判定。源画面中的车辆和行人也不是主物理场的一部分。

低权重几何层位于 `.runtime/rivet/city/gaussian/frames/`。它含 690 张 BGRA
和 690 张深度图，来源为 1,066,944 个彩色高斯。最终机位统计为平均覆盖
82.79%，最低 15.08%，最高 100%。高机位和偏离采集轨迹的位置存在明显
软斑与天空空洞，视觉验收未通过，只建议低权重用于色调、光照和粗遮挡参考，
不能单独作为主画面。

## 数据来源与许可

彩色交付来自 Málaga Urban Dataset Extract 04。它是一段 134 米的真实
环岛路线，含 645 对 800 × 600 校正双目图、五组激光扫描、惯导和 GPS，
以 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 发布。署名为
“The Málaga Urban Dataset, Blanco-Claraco, Moreno-Dueñas and
González-Jiménez, CC BY 4.0.” 来源为
[官方说明与下载](https://w3.ual.es/~jlblanco/datasets/malaga-urban-dataset/)。
本地下载包 MD5 为 `386816fa1205b52ddead7c03fd6b88a7`，与官方页面一致。

`oak_161834` 是 Necessity Robotics 发布的 1.02 公里真实街道高斯图，含
1,999,998 个高斯，以 CC BY 4.0 发布。署名为 “3-D map by Necessity
Robotics (xclean).” 来源为[数据页](https://huggingface.co/datasets/Pyassahu/xclean-maps)
和[街区说明](https://necessityrobotics.github.io/maps.html)。原始 OAK-D-Lite
画面为灰度，位姿没有外部真值，原作者记录最大回环修正 9.3 米。本轮抽样
出现灰度、软表面与重影，因此未进入最终彩色交付。

Helsinki Kalasatama 数据来自
[Zenodo 5578198](https://zenodo.org/records/5578198)，由 Leica RTC360 地面
激光扫描与无人机摄影测量构成，以 CC BY 4.0 发布。本轮只做了对齐样本，
没有下载和训练 13.17 GB 完整 LAS。抽样可见道路和交通岛，但建筑立面覆盖
不足，未进入最终交付。

UrbanScene3D 因官方条款禁止商业使用和分发修改版，本轮明确排除。

## 接口与复跑

`convert-ply.py` 把标准二进制小端 3DGS PLY 转成已有投影器使用的 14 个
`float32`。字段依次为位置三维、正尺度三维、`wxyz` 四元数、线性 RGB 和
不透明度。`build-malaga.py` 用双目半全局匹配（Stereo Semi-Global Block
Matching，SGBM）和 GPS 构建彩色点高斯。第一版没有融合五路激光，也没有
优化训练协方差。

`render.py` 将高斯场投影到冻结机位，输出与
`.runtime/braid/quay/frames/` 一致的 BGRA PNG 和 16 位轴向深度 PNG。
`render-photoplates.py` 输出同接口的实拍摄影板。深度值 65535 代表 650 米
或无效深度。

```bash
py=.runtime/gl/bin/python
dataset=.runtime/rivet/city/malaga/malaga-urban-dataset-extract-04

$py research/2026-12-21-rivet/city/build-malaga.py \
  "$dataset" .runtime/rivet/city/malaga.bin \
  --archive .runtime/rivet/city/source/malaga-extract-04.zip

$py research/2026-12-21-rivet/city/render.py \
  --points .runtime/rivet/city/malaga.bin --already-aligned \
  --output .runtime/rivet/city/gaussian/frames

$py research/2026-12-21-rivet/city/render-photoplates.py \
  "$dataset" .runtime/rivet/city/final/frames
```

要把高斯层升级为可作主画面的完整 3DGS，需要融合五路激光、使用全量
校准位姿训练各向异性协方差，并补采高机位与路线侧向视角。当前数据不能证明
这三个条件已经满足。

## 正片实际使用范围

[pack.py](pack.py) 将双目摄影板与深度有效的彩色高斯投影组合。远处立面采用裁切后的影像，限制在 [print.frag](../stage/print.frag) 的建筑材质内，保留近景车辆、道具、路面和高架几何。高斯层只贡献低频颜色，混合前系数最多 0.23，随后还有景物遮挡与透明度衰减。没有在其余路段重复循环这段摄影板。遮挡前的点场投影覆盖率不等于正片画面占比。首尾 18 帧淡入淡出，八个时刻的[同机位对照](../evidence/background.jpg)左侧关闭本层，右侧开启。中间六个抽样时刻里，最大通道相差超过 5 灰阶的像素占全画面 5.17% 至 9.84%。

实测数据署名为 The Málaga Urban Dataset, Blanco-Claraco, Moreno-Dueñas and González-Jiménez, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。[源数据](https://w3.ual.es/~jlblanco/datasets/malaga-urban-dataset/)经过双目视差估计、场景定位、三维投影、裁切、重采样和色调混合。该许可适用于对应的实测数据。Helsinki 和 xclean 的试投影没有进入本片。
