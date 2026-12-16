# 码头镜头车损延续

## 结论

[`quay-held.mp4`](quay-held.mp4) 把第 0 帧已有的右侧剐痕保留到第 157 帧。镜头仍是原来的 158 帧连续运动，没有裁切、补帧、切镜或改速。第 0 至 39 帧保持原画，第 40 至 54 帧平滑接管，第 54 至 157 帧使用同一块车身表面上的重投影车损。

这项修复解决的是“同一辆车的既有伤痕在连续镜头里恢复”这一项。它没有把生成画面变成结构破坏仿真，也没有增加钣金凹陷。原片后半段的车身几何、轮组和环境仍来自 MiniMax H3 生成结果。

## 方法

[`hold_damage.py`](hold_damage.py) 从第 0 帧分离银灰色掉漆和深色漆面转移，只重投影这些像素。车门缝、黑色腰线、进气口、车轮、车窗和镜壳都不进入源遮罩。

四个面板锚点在十个时刻人工复核。相邻锚点之间连续插值，局部单应性完成透视变化。稀疏 Lucas–Kanade 光流使用车身的稳定角点估算小范围残差，修正量限制在 2.5 像素以内。每帧再根据目标面板亮度调整银灰色车损，因此朝阳反光可以变化，剐痕的位置和形状保持附着。

完整参数、逐帧锚点、有效光流点、遮罩范围和文件哈希在 [`tracking.json`](tracking.json)。

## 直接审片

- [`compare-slow.mp4`](evidence/compare-slow.mp4) 左边原片，右边修复片，完整 158 帧以 0.5 倍速度并排播放。
- [`compare.jpg`](evidence/compare.jpg) 选取第 0、40、50、60、80、100、120、140、157 帧的同刻对照。
- [`metrics.json`](evidence/metrics.json) 记录审片帧数、接管后的遮罩面积范围和相邻帧遮罩质心最大位移。

## 复跑和验证

从仓库根目录运行。

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  .runtime/gl/bin/python research/2026-12-16-impact/damage/hold_damage.py

.runtime/gl/bin/python research/2026-12-16-impact/damage/review.py

PYTHONPATH=research/2026-12-16-impact/damage \
  .runtime/gl/bin/python -m unittest \
  research/2026-12-16-impact/damage/test_hold_damage.py
```

输出为 **1344×768、24 帧每秒、158 帧、6.583333 秒**。编码器限制为两个线程。修复视频无音轨，入剪时继续使用整片的逐帧同步混音。

## 边界

这是一块近似平面的局部重投影。当前三分之四后侧机位、有限视角变化下成立。若车门大幅开合、另一辆车遮挡车门、镜头绕到左侧或车身出现新的三维凹陷，需要改用带深度的网格或三维高斯表面，不能沿用当前锚点。跨模板待验证。

## 隧道正面擦碰

[`grind-held.mp4`](grind-held.mp4) 把同一伤势延续到正面跟拍的隧道擦碰。第 74 至 97 帧发生接触，灰车遮住红车右门时不绘制车损。第 98 帧车门开始露出后，擦带在 13 帧内随可见面积建立，并保持到第 157 帧。

正面机位只复用码头伤势中狭长的门板擦带。后翼子板的大块掉漆没有被投到该镜头，避免在强透视下形成大面积灰黑贴片。每帧遮罩还会与原画的红色可见面求交，因此不会画到灰车、破损车窗、折镜区域或前灯上。原片已有的碎窗、镜座损伤和侧围变形均被保留。

- [`hold_grind.py`](hold_grind.py) 是正面机位的投影脚本。
- [`grind-tracking.json`](grind-tracking.json) 记录逐帧可见像素和投影范围。
- [`grind-compare-slow.mp4`](evidence/grind-compare-slow.mp4) 以 0.5 倍速度并排播放原片和修复片。
- [`grind-compare.jpg`](evidence/grind-compare.jpg) 对照接触、遮挡解除和镜头末帧。

独立导演复核旧版后发现，第 126–129 帧和第 154–157 帧的擦带前端越过前轮拱，进入前灯上方。旧版 `grind-held.mp4` 留作失败证据。修正版 [`grind-corrected.mp4`](grind-corrected.mp4) 使用双重约束。

1. 新的车损四边形只覆盖前轮后缘以后的侧围可见带。
2. 另一块独立侧围遮罩硬性截断前轮、前灯和机盖，即使投影锚点有偏差也不会把灰条画到这些区域。

修正前后对照见 [`grind-corrected.jpg`](evidence/grind-corrected.jpg)。逐帧边界和有效像素见 [`grind-corrected-tracking.json`](grind-corrected-tracking.json)。
