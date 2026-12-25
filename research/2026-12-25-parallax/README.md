# P1 · 从第六轮开始验证实车观测和静态受载

## 第六轮 · 只改轮胎受载，轮辐和接地边界能否同时保住

[六张主图](proof/r6.jpg) · [局部前后对照](proof/r6-details.jpg) · [全部原图和参数](frames/r6) · [匿名复核](blind.md) · [打乱顺序](proof/grade6.jpg) · [揭示编号](proof/grade6.json) · [原尺寸局部](proof/grade6-detail.jpg)

![第六轮六个固定机位](proof/r6.jpg)

沿用[上轮](../2026-12-25-helios/README.md)同一份已署名的 Galaxy Car Showroom [2019 Huracán EVO](https://skfb.ly/pBZKS)（[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)）和 [Poly Haven 机库实拍高动态范围全景](https://polyhaven.com/a/hanger_exterior_cloudy)（CC0）。源 GLB 的 SHA-256 为 `7414ca134f854086f91d829f1b96bdf01d16f6d5b06d8ad0382989b862871f68`，16K HDR 的 MD5 为 `1d2777c4c882ab58757dded45e4ab4fc`。未使用影片、时码或声音。保留原网格、硬顶、灯腔、五组分叉、卡钳和方向盘。只更改静态载荷下的几何。若出现穿地、轮圈变形、胎面断裂或部件跳位，退回本项。缩图相似不能通过整体验收。

DSH 网页会话实现 [contact-load.py](code/contact-load.py)。当前 Codex 会话负责集成、派发、检查画面及否决。给定前后下沉 11 和 13 毫米，车身平移 12 毫米，轮圈保持刚体。胎面和胎肩底部用连续一阶导数的 Hermite 曲线压平，胎侧横向鼓出，距轮圈的保护区不参加形变。最小离地数值容差从试运行 0.5 毫米收至主组 0.003 毫米。无胎压、轴荷、内部帘布或橡胶本构实测，压缩量是设定值。未做有限元求解。

[网格检查](load.json)记录四轮约 131、131、138、138 毫米的纵向接地范围。这是满足接触判据的顶点跨度，不能当作真实接触压力图。底部变平，没有动到刚体轮辋。原尺寸能辨认微小变化，整车图上的轮胎仍偏光滑。保留几何，材质返工。原相机 0、38、90、142、180、270 度，318 和 221 度只作诊断。

Blender 4.5.3 Cycles，CUDA，48 样本，50 毫米 f/8，天空偏航 −18°，2048 × 1152。8/8 正式底图合计 88.58 秒，8/8 Krea 2 Turbo BF16 采样合计 259.50 秒。采用第五轮[全部提示词](../2026-12-25-helios/cues.json)和[生成程序 optics](../2026-12-25-helios/code/photo.py)，8 步 Euler，simple，种子 1287。相机、深度、材质、实例及来源哈希保留在 [pxload](frames/pxload) 和相应输出下。时间按任务相加，排除下载、加载和排队。无人工选片，跨模板待验证。无 P2。

## 复跑

沿用[第五轮的私有运行环境](../2026-12-25-helios/README.md)和[运行时依赖](../2026-12-24-p1-steps/replay.md)。在隔离运行目录把两个实验的 code 文件合并，复制上轮 cues.json 与本轮 cameras.json、inverse.json 到工作目录。第三方资产和模型权重不入库。R6 的目录为 pxload，生成时遍历八个机位，输出按机位归并至 frames/r6。复验前用独立的新输出目录。

```bash
blender -b --factory-startup --python-exit-code 1 --python code/rig6.py -- --root assets --out out/base6 --samples 48 --w 2048 --h 1152 --views 12345678 --edition 3 --yaw -18 --env assets/sky16.hdr
python3 code/buffers.py pxload base6
for i in 1 2 3 4 5 6 7 8; do bash code/launch.sh "$GPU" code/photo.py "pxr6$i" pxload "$i" optics 1287; done
python3 code/evidence.py
```
