# 从状态文件复拍

取得 Git Large File Storage（Git LFS）大文件后，进入本实验目录。下方命令写入自行指定的临时帧目录。Blender 4.5.18 LTS 自带 NumPy，渲染使用 Cycles 与 NVIDIA OptiX。另备带 NumPy、OpenCV 和 [物理依赖](physics/requirements.txt) 的 Python 3.11、FFmpeg 与 ffprobe。验证时使用 FFmpeg 9.1。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
mkdir -p frames
python physics/validate.py
python camera/check.py
WIDTH=1536 HEIGHT=672 SPP=32 HZ=24 START=0 END=1536 DEST=frames/joined \
  blender -b --factory-startup -t 7 --python-exit-code 1 -P stage/capture.py
WIDTH=1152 HEIGHT=504 SPP=24 HZ=120 PROOF=1 START=2280 END=2496 DEST=frames/detail \
  blender -b --factory-startup -t 7 --python-exit-code 1 -P stage/capture.py
WIDTH=1152 HEIGHT=504 SPP=24 HZ=120 PROOF=1 START=6204 END=6516 DEST=frames/sweep \
  blender -b --factory-startup -t 7 --python-exit-code 1 -P stage/capture.py
WIDTH=1152 HEIGHT=504 SPP=36 HZ=120 PROOF=corner START=6252 END=6468 DEST=frames/corner \
  blender -b --factory-startup -t 7 --python-exit-code 1 -P stage/capture.py
python stage/finish.py frames
python camera/review.py
```

起始帧计入，结束帧不计入。可指定 FRAMES=1264,1265,1266 试拍静帧。复用目录默认跳过已有文件，改过参数后用空目录或 OVERWRITE=1。没有 OptiX 时可以设 CPU=1，耗时待验证。单卡复拍和多卡拆批的画面噪声会有差异。

实际生产以 0、270、540、810、1080、1232、1384、1536 为主片拆批边界。每批额外读两侧相邻时刻用于运动模糊。前 45 秒先用冻结版缓存起拍，后续完整重解时对比至 46 秒的 5,521 个状态，13 个物体的全部通道、索距与张力逐值相同。后段腾空了右侧拦截车的停车带，修正了大角度转索和末段运镜。退回的主片和最终替换帧使用相同帧号、时间、机位。水雾透明反弹上限初拍为 28，1076–1112、1260–1295、1434–1454 帧用 96 重拍，近景慢放也用 96。复拍脚本默认全程 96。相机与物体没有重置。

如果需要重新求解或重混，先另存现有交付，从仓库根目录执行以下命令。声音复用本项目上轮生成的七段低电平道路声音和已归档的五段 CC0 音效，详见 [声音来源](sound/SOURCES.md)。直接从交付的混音合成时不依赖这些原始声音。

```sh
d=research/2026-12-17-twinspan
python "$d/physics/simulate.py"
python "$d/physics/validate.py"
python "$d/sound/build.py"
python "$d/sound/validate.py"
```

复拍不需要参考影片、网页账户或视频模型接口。若只做私有审片，可将有权查看的本地 MP4 路径和仓库外的临时目录依次传给 [study.py](camera/study.py)。脚本仅按画面差异给出候选时刻，不能把差异峰值当作准确切镜数。
