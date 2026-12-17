# Breakline 实拍测量街区 3DGS

本组件把上一轮已经训练并留出验证的三块街区高斯接入 Breakline。远景资产含 **1,185,143 个三维高斯**，由 City of Helsinki 的 Helsinki 3D+ 2017 航空摄影测量网格训练而来。近景另用 PandaSet 道路双机位实拍训练出的 019 和 024 两段临街立面，原始数量分别为 **145,044** 和 **164,302**。上游均采用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 许可。组件不复制已有资产，直接引用 Keel 与 Slipstream 的跟踪文件。来源、哈希和训练结果见 [manifest.json](manifest.json)。

这不是平面贴图。每一帧都使用当前镜头的外参、焦距和成像尺寸重新投影各向异性高斯，摄影机横移会产生可量测的多视角视差。远景两岸只做独立刚体平移，不缩放建筑，并保持在道路中线外 **75 米**，避免摄影机穿进航空测量的粗粒度球云。两块街面实拍立面位于 `X≈-44..-35 m` 与 `X≈35..43 m`。所有超过 1.2 米的高斯轴长都会剔除，`X=±18 m` 内始终留给车辆、钢索、金库和警车。

## 接入主场景

在 `stage/capture.py` 已设置帧、摄影机矩阵和焦距后写出相机包。建议把包放到不提交的 `.runtime/rollgs/cameras/`。

```python
from gaussian import write_camera_packet

write_camera_packet(
    cam,
    s,
    PROJECT / ".runtime/rollgs/cameras" / f"{fr:04d}.npz",
    fr,
)
```

在包含 PyTorch、CUDA 和 `gsplat==1.5.3` 的环境批量投影。传相机目录时只载入和上传一次高斯，输出连续 RGBA 序列。伴随的 `*.depth.npz` 保留期望深度和覆盖率。NPZ 输出保留预乘 RGB、覆盖率和深度，适合按深度合成。

```sh
CUDA_VISIBLE_DEVICES=3 python research/2026-12-17-breakline/gaussian/render.py \
  .runtime/rollgs/cameras \
  .runtime/rollgs/frames --start 768 --end 1536 \
  --depth-frames 768,1152,1535
```

目录批处理默认不写逐帧深度，只保留 RGBA PNG。`--start` 含起点、`--end` 不含终点，便于先出后半段。只有 `--depth-frames` 点名的少数帧会附带深度和覆盖率 NPZ，避免 1,536 份浮点深度占用磁盘。
抽样审片可用 `--frames 1065,1087,1323,1347` 只投影点名的机位。
纯航拍使用 `--no-facades --depth-all`，关闭近景 PandaSet 立面并为每格保留期望深度。

若代码与资产在远端临时目录分开，使用 `BREAKLINE_GAUSSIAN_ASSET` 和 `BREAKLINE_GAUSSIAN_STREET_ROOT` 指向远景 NPZ 与两段街面 NPZ 所在目录，不需要改代码。

优先在 Blender 内调用 `blender_plane.install_background_plane` 一次性加载连续序列，并在每次 `frame_set` 后调用 `update_background_plane`。平面跟随当前焦距覆盖成像面，位于摄影机前 700 米，RGBA 外透明，对镜面和透射光线可见，对阴影和漫反射不可见。这样车辆玻璃和车漆能在 Cycles 内取得背景颜色，不需要后期手工套贴。三维高斯层应位于天空之前、车辆和街道近景之后。若保留 Twinspan 程序化建筑，需要在约 `Y=615..1680 m` 的动作区隐藏 `|X|>18 m` 的重复立面，避免两套街区相互穿插。碰撞约在 `Y=1,200..1,400 m`，正落在道路实拍立面的中段。

## 验证

本机无需载入 PyTorch 即可验证资产哈希、道路净空、四元数、坐标约定和视差。

```sh
python research/2026-12-17-breakline/gaussian/validate.py
python -m unittest research/2026-12-17-breakline/gaussian/test_gaussian.py -v
```

CUDA 投影需要在 5090 的现有 gsplat 环境运行。本机没有 PyTorch 和 gsplat，因此本轮本机只验证了输入、放置和相机投影数学，不能把 `validation.json` 当作最终画面验收。原资产的 24 个同源留出视角平均为 27.66 dB PSNR 和 0.9946 IoU，但没有独立街面摄影留出集，不能据此声称达到真人实拍观感。

远端 RTX 5090 已完成真实 gsplat 投影，环境、帧段、存储和退回原因见 [GPU 验证](gpu-validation.json)。初版把远景移得过近，在 0768 出现粗大色块，已退回。最终放置的 1100 至 1535 已全部重投。定版 `skycam2` 的 930 至 994 共 65 帧使用 164 至 136 米、20 毫米超广角连续航拍轨迹，只投影 982,792 个 Helsinki 航空高斯，全部保留 RGBA 与深度。航空底片中央由同一时间的道路和车队填充。最终先生成有三排以上支路楼宇、屋面风机和天窗的 Cycles 底片，再按深度合入实测资产。见 [航拍实际覆盖](../evidence/aerial.json)。

机位导出以 [packets.py](../camera/packets.py) 为准。1100 至 1535 帧只在主机位设置背景平面，近景程序化大楼大量挡住了它，玻璃反射贡献尚未单独测量。航拍段的楼房按航拍机位降低了高度，透视和阴影与路面机位不能完全对应。底片四周是独立的三维街巷，已淘汰过渡版的屏幕空间楼房复制。
