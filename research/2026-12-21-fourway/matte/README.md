# B：最小灰模结构引导

本目录只改变 Rivet Taurus 碰撞镜头的成像层，不改变相机、车体和金库的刚体轨迹、轮胎旋转与接地变形、Taurus 车身压溃场、两根钢索曲线、路岛及街区几何。

灰模采用少量中性灰阶区分主体车身、车窗、车轮、金库、钢索、路岛和建筑轮廓。它不读取车漆与街景照片纹理，不计算光源、阴影、反射或雾，因此适合作为四组实验中 B 组的最小结构条件，不应被当作最终画面。

- `guide.mp4`：1344×624、24 fps、96 帧、4 秒。逐帧取自 120 fps 母片的第 `0,5,…,475` 帧；无补帧、无帧混合。
- `manifest.json`：输入区间、输出探针结果、逐五帧原始 RGB 哈希与渲染开关。
- `render.py`：复跑脚本。必须使用仓库的 `.runtime/gl/bin/python`。

120 fps、480 帧母片位于 `.runtime/fourway/matte/guide.mp4`。

复跑：

```bash
.runtime/gl/bin/python research/2026-12-21-fourway/matte/render.py
```
