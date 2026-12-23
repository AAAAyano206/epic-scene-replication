# Rebar · 让车身网格决定碰撞画面

**最终记录**　[第三轮主镜与判断](physical.md) · [实际重绘片](neural.md) · [复现手册](reproduce.md) · [阶段总结](../../docs/07-阶段总结与技术实现.md)。下文是第一轮的原始实验记录。

[修正后主镜 B3](outputs/nested.mp4) · [120 Hz 前景慢放](outputs/nested-120-slow.mp4) · [三次门板修订同刻对照](outputs/doors-slow.mp4) · [旧伤检查机位](outputs/nested-side.mp4) · [开工约定](plan.md)

**第一轮未通过。** 两辆牵引车、钢索、金库、路缘和警车在一个场景里运动。几何已主导车身、轮胎、车窗、底盘和遮挡，未使用上一轮的车辆图像。主镜仍像计算机渲染，街区透视、车损力度和真实感不足。保留四秒。

## 原速、慢放和失败证据

| 实验 | 原速 | 四倍慢放 |
|---|---|---|
| A 固定外壳 | [24 帧](outputs/rigid.mp4) · [120 帧](outputs/rigid-120.mp4) | [原始状态慢放](outputs/rigid-120-slow.mp4) |
| B 只有外板和顶框压缩 | [24 帧](outputs/steel.mp4) · [120 帧](outputs/steel-120.mp4) | [原始状态慢放](outputs/steel-120-slow.mp4) |
| A 与 B 同步 | [比较](outputs/geometry.mp4) | [慢放](outputs/geometry-slow.mp4) |
| B 车体坐标，内衬穿出 | [检查](outputs/witness.mp4) | [慢放](outputs/witness-slow.mp4) |
| B2 内衬跟随外板 | [仍有黑斑](outputs/lining-side.mp4) | [慢放](outputs/lining-side-slow.mp4) |
| B3 内衬按最大入侵范围退让 | [检查](outputs/nested-side.mp4) | [慢放](outputs/nested-side-slow.mp4) |
| B3 修正后主镜 | [24 帧](outputs/nested.mp4) · [120 帧](outputs/nested-120.mp4) | [24 帧慢放](outputs/nested-slow.mp4) · [120 帧慢放](outputs/nested-120-slow.mp4) |

A 与 B 只改网格响应，均沿用同一已经受力的轨迹，A 用来判断看得到多少结构变化。B 的内门板穿出了外板。B2 的粗网格仍会穿出局部折线。B3 将门把手、门框、内饰和内门板一起带动，内饰按侵入包络退让。B3 同时切换了轮胎法线贴图和缩放法线修正，B 与 B3 不是单变量。B2 使用 [lining.py](programs/lining.py) 的几何，B3 使用 [body.py](programs/body.py)。A、B 首次主渲染在法线增强前启动，保留原始影片。检查机位只绘制警车，并把相机锁在车身坐标中，刻意移开世界遮挡，不能替代主镜验证。

## 证据和限制

- [第二台机器的 12 组 MuJoCo 4.2.0 复算](evidence/replicate.json)使用[上一轮无翻转辅助参数](../2026-12-23-spindle/free.md)。积分 1440 Hz，保存 480 个姿态。F48–95 两机复算滑行 18.23 米。重新计算有浮点差异。撤掉路缘后没有翻车。金库从 8700 降至 8475 千克时末角仅 135.3°，该动作对初值敏感。使用简化碰撞体和独立屈服支点，未做整车材料标定。
- [车身实现](programs/body.py)使用 61 个命名部件、110437 个顶点和 149996 个三角形。左门最外侧对齐求解表面，轮胎半径 0.31 米。车顶按四个支点总位移插值。碰撞代理的压溃会反馈到刚体，展示网格自身不参与接触求解。轮转由行进距离驱动，离地自由转动仍属近似。
- [B3 顶点哈希](evidence/nested-local.json)逐个时刻检查 3839 个旧伤顶点。从第 84 个物理采样点起，396 个状态的车体局部坐标逐字节相同。主镜[可见性表](evidence/visibility.json)显示 F28 仅剩 287 个左门漆面像素，F29–54 左门漆面不可见。F37、38 的旧伤只能在独立车身视图复核。F40 后警车和金库的横向包围框间距至少 243 像素。
- [相机](programs/boom.py)与[镜头记录](evidence/camera.npz)同步使用内外参，遮挡来自深度缓冲。远景来自摄影序列，地面按世界坐标投影，未完成街区重建。原始街景 20 Hz，96 连拍重新定时为 24 Hz。120 Hz 文件中的车辆、钢索和火星有独立的 480 份状态，街景底片每五个采样更新一次。24 Hz 版用 3 个子时刻近似曝光，慢放仅改变时间戳。[渲染](programs/render.py) · [粒子发射表](evidence/particles.csv) · [媒体核对](evidence/geometry-audit.json)
- 本轮为 3 组四秒主镜、3 个车体检查视图，零模型采样。两条初始主镜各约 59 秒，修正主镜约 56 秒。两次引导排队在提交前撤回，未记作模型推理。独立程序核查和代理审片，无用户额外操作，没有真人验收。合格 0 秒，实付未知，跨模板待验证。下一轮冻结 B3，比较不同强度模型重绘。

## 复现和来源

运行环境为 Python 3.11、NumPy、OpenCV、ModernGL、Pillow、FFmpeg。[程序依赖和复跑步骤](reproduce.md)中区分了只读核验与重新生成。渲染接受版本、每秒采样数和临时目录，例如 `python render.py nested 120 work`。帧表、相机和文件摘要留在 evidence 下。未发布原始外部街景库。

- 车型来自 [Tevy Motors Family Sedan LOD0](../2026-12-17-switchyard/vehicles/SOURCES.md)，CC0。改为警用涂装、部件变形、底盘补充及牵引车配色。
- 城市摄影来自 Blanco-Claraco、Moreno-Dueñas 和 González-Jiménez 的 [Málaga Urban Dataset](https://www.mrpt.org/MalagaUrbanDataset)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。Extract 04 左目 549–644，裁切、重定时、调色、更换地面，加入原创事故与生成式变体。全部衍生视频沿用本署名。
- 地面使用 Poly Haven [Asphalt 01](https://polyhaven.com/a/asphalt_01) 和 [Concrete Tile Facade](https://polyhaven.com/a/concrete_tile_facade) 摄影纹理，CC0。未输入外部电影镜头。

[第二轮 · H3 双样本重绘](neural.md)

[第三轮 · 四秒主镜、受力慢放与贴地对照](physical.md) · [直接播放主镜](outputs/support.mp4) · [受力慢放](outputs/loads-slow.mp4)
