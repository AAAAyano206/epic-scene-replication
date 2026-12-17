# Switchyard 实测 3DGS 远景

本目录把 Helsinki 3D+ 和 PandaSet 的实测三维高斯泼溅（3D Gaussian
Splatting, 3DGS）放到 Switchyard 物理街区外侧，用于 A 机远景。它不是把
二维背景随意贴进街区：所有保留点都经过世界坐标刚体或相似变换，并被
强制留在 `x=-205..885 m, y=-185..845 m` 保护矩形外。Helsinki 两半互斥，
同一源点不会复制；PandaSet 019/024 根据各自 capture calibration 对齐。

许可、来源、哈希和变换见 `manifest.json`。Helsinki 与 PandaSet 均按
CC BY 4.0 署名。源重建已有的 24 视角指标只代表 Helsinki 源资产，不冒充
本片合成画面的评分。

## 接口

- `district.load_placed_numpy()`：返回 Switchyard 米制世界坐标中的
  `p/q/scale/a/rgb`。
- `packets.packet(state, events, frame, width, height)`：返回与
  `stage/capture.py` 相同 A 机的 OpenCV `view`、`K` 和可追溯 Blender
  `matrix_world`。约定为相机 `+Z` 前、`+X` 右、`+Y` 下。
- `district.GaussianDistrict.render()`：在 CUDA/gsplat 上输出预乘 RGB、
  alpha 和期望深度。
- `blender_plane.install_background_plane()`：把逐帧 RGBA 装到 Cycles
  相机锁定远景平面；附近楼体、车辆和破坏仍由真实三维场景遮挡。

## 本地离线验证

```bash
PYTHONPATH=research/2026-12-17-switchyard \
python3 research/2026-12-17-switchyard/gaussian/validate.py

PYTHONPATH=research/2026-12-17-switchyard \
python3 -m unittest -q gaussian.test_gaussian
```

`validate.py` 核对三份源资产哈希、唯一点数、四元数、街区和路线净空，
再把锁定 A 机的 9 个代表帧投影到合并资产。急转弯时镜头俯向近处街面，
远景 3DGS 可以很少；这部分由程序化三维街区承担。验证门槛因此是至少
7/9 代表帧有 10,000 个以上远景点且中位覆盖超过 50,000，而不是为了凑
覆盖把实测几何移进碰撞区。

## 5090 渲染

先导出与最终 A 机完全相同的 1536 个 24fps packet：

```bash
mkdir -p .runtime/switchyard/gs
PYTHONPATH=research/2026-12-17-switchyard \
python3 research/2026-12-17-switchyard/gaussian/packets.py \
  .runtime/switchyard/gs/cameras --width 1280 --height 560
```

然后在已安装 PyTorch 与 `gsplat==1.5.3` 的 GPU 环境渲染透明序列。可先
跑 9 帧冒烟测试，再跑全片：

```bash
cd research/2026-12-17-switchyard/gaussian
CUDA_VISIBLE_DEVICES=0 python3 render.py \
  ../../../.runtime/switchyard/gs/cameras \
  ../../../.runtime/switchyard/gs/rgba \
  --frames 0,180,354,600,861,1100,1373,1500,1535 \
  --depth-frames 354,861,1373

CUDA_VISIBLE_DEVICES=0 python3 render.py \
  ../../../.runtime/switchyard/gs/cameras \
  ../../../.runtime/switchyard/gs/rgba --start 0 --end 1536
```

最后让 `stage/capture.py` 读取透明序列。尺寸必须与 packet 和 Cycles 一致：

```bash
DEST=.runtime/switchyard/a-camera DISTRICT=.runtime/switchyard/gs/rgba \
WIDTH=1280 HEIGHT=560 HZ=24 START=0 END=1536 \
blender -b --python research/2026-12-17-switchyard/stage/capture.py
```

若只渲染片段，背景序列仍须从 `0000.png` 开始；否则 Blender 的 image
sequence 时间基准会错位。GPU 光栅和最终 Cycles 合成须在远端另行目视验收，
本地验证只证明资产放置、相机矩阵和离线投影正确。
