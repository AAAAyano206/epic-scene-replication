# 从统一场景到放映拷贝

用户输入为中文自然语言和反馈。导演选机位与剪辑区间，执行端在同一物理时间上求解、拍摄、调色和配音。下面是已确定的本轮参数。脚本能复跑镜头，导演复核、返工和取舍仍由代理负责。原片不参与生成和混音。

## 环境与输入

先取得 Git Large File Storage 中本轮资产、[上游城市网格高斯](../2026-12-16-keel/city/district.npz)、[两段街面](../2026-12-17-slipstream/street/)及[声音依赖](sound/SOURCES.md)。脚本使用 Python 3.11、NumPy、SciPy、OpenCV、MuJoCo 4.2.0 和 FFmpeg。制作使用 Blender 4.5.18 LTS、Cycles、OptiX、NVIDIA GeForce RTX 5090。高斯投影环境与主渲染环境分开，见 [GPU 记录](gaussian/gpu-validation.json)。DLSS 另需 Vulkan、NVIDIA SDK 和 OpenEXR，详见 [DLSS 实测](dlss/README.md)。可直接使用 [生成素材](takes/) 复剪，重新发起视频请求参见 [worker](worker/README.md)。

以下示例在仓库根目录执行。将 W 设置到可写的空目录，B 设置为 Blender 可执行程序，GPU 设置为单个已确认空闲的设备号。不要在已有结果上混用不同的动力学缓存。既有物理、结构、设施和声音缓存都随仓库提供，单纯重拍可跳过前五行。

```bash
K=research/2026-12-17-breakline
python "$K/physics/simulate.py" --output "$K/physics/state.npz"
python "$K/physics/validate.py"
python "$K/structure/build.py" && python "$K/structure/validate.py"
python "$K/impact/solve.py"
python "$K/sound/build.py" && python "$K/sound/validate.py"
python "$K/camera/check.py"
python "$K/stage/powder.py" "$W/powder"
python "$K/camera/packets.py" "$W/gs/cameras" 1152 504
python "$K/camera/packets.py" "$W/gs/skycam2" 1536 672 sky
CUDA_VISIBLE_DEVICES="$GPU" python "$K/gaussian/render.py" "$W/gs/cameras" "$W/gs/frames" --start 1100 --end 1536
CUDA_VISIBLE_DEVICES="$GPU" python "$K/gaussian/render.py" "$W/gs/skycam2" "$W/gs/sky2" --no-facades --depth-all
```

## 正片机位

```bash
function capture_breakline() {
    env CUDA_VISIBLE_DEVICES="$GPU" WIDTH=1536 HEIGHT=672 SPP=32 POWDER="$W/powder" "$@" \
        "$B" -b --factory-startup -t 7 --python-exit-code 1 -P "$K/stage/capture.py"
}
capture_breakline DEST="$W/reel0" START=0 END=1100
capture_breakline DEST="$W/reel4" START=1100 END=1536 DISTRICT="$W/gs/frames"
frames=$(cd "$K/camera" && python -c 'from insert import CUTS; print(",".join(str(i) for n,a,b in CUTS if n!="sky" for i in range(a,b)))')
capture_breakline DEST="$W/second" PROOF=second SPP=24 FRAMES="$frames"
capture_breakline DEST="$W/air3" PROOF=second AERIAL=1 ALLEYS=1 FAR=2500 SKY=1.1 EV=.57 SPP=22 ZOUT=1 START=930 END=995
python "$K/stage/district.py" "$W"
python "$K/stage/negative.py" "$W"
python "$K/stage/finish.py" "$W" master main
```

实际 A 机按 0、294、575、830、1100、1328、1536 分批，最后一批按 1431 分段重拍。拍摄 B 机的首末帧会含邻接机位的运动模糊，选片用闭开区间，剔除边界帧。钢索、地标、车辆均沿用同一时钟，驾驶员反应镜头单独生成。A 机的手持响应受冲量驱动，快门 0.5 帧，B 机 0.43 帧。视图变换 AgX，常规曝光 +0.94。

## 两段碰撞

```bash
python "$K/dlss/shot-manifest.py" "$W/manifest-330.json"
capture_breakline DEST="$W/ngx330" PROOF=impact HZ=120 SPP=18 NGX=1 START=6276 END=6606
CONSUME_EXR=0 CONSUME_INPUTS=1 FPS=120 bash "$K/dlss/run-stream.sh" "$W/ngx330" "$W/manifest-330.json" "$W/linear330" "$GPU"
python "$K/dlss/resolve.py" "$W"
JPEG=1 "$B" -b --factory-startup -t 5 --python-exit-code 1 -P "$K/dlss/grade_blender.py" -- "$W/resolved" "$W/resolvejpg"
capture_breakline DEST="$W/roll" PROOF=roll HZ=120 SPP=20 WIDTH=1344 HEIGHT=588 START=7140 END=7644
python "$K/stage/finish.py" "$W" slow
python "$K/camera/review.py"
```

NGX 的设备号按 Vulkan 枚举选择，复跑前核对实际设备和 [运行依赖](dlss/README.md)。首段保留 330 个 1280 × 560 线性颜色、深度与速度输入，重建至 1920 × 840。第二段的 504 次独立曝光用常规空间放大至相同尺寸。慢放从两段相同原速时间截取音轨，五分之一速度播放并滤去过低的隆隆声。两段之间有一次明确的时间跳转，未声称它们是同一时刻。全部数字校验以 [交付记录](evidence/delivery.json) 为准，生成中间文件不进入公开仓库。
