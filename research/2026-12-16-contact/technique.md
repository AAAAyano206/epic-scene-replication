# 从三车追近到白条车侧翻

## 这次改变的是接触的拍法

9.4 版的低机位画面里，白条车最靠近黄车的部位在第一格就消失在黄车车尾后面。这个机位让人知道两辆车挨得很近，却看不到哪一辆车主动压线。10 版把这个过程完整放在第 87 镜内。第 86 和 88 镜分别交代前后车序。第 89 镜保留从爬墩到倒扣滑停的全长。

### 生成与取舍

[设计](director/README.md)和[选片记录](director/notes.md)由独立的 GPT-6.3-Astra 导演模型完成。用 MiniMax H3 生成资产及视频，执行和选片分开。输入只来自原创提示词、项目内已生成的画面与项目三维渲染。没有把四条外部影片作为视频条件，也没有导入其图像、声音或人物。

| 提案 | 如何生成 | 看到的结果和取舍 |
| --- | --- | --- |
| [前跟](takes/advance.mp4) | 取上轮 [approach](../2026-12-16-structure/outputs/approach.mp4) 的解码第 0 帧作为[首帧](takes/advance.png)，[完整提示词](takes/advance.txt) | 从第 26 格用到第 91 格。蓝车在第 73 格完全离画，后面留出 18 格给白条车露出两个圆灯。玻璃不能证明驾驶侧。 |
| [斜吊臂](takes/contact-c.mp4) | [首帧词](takes/contact-c-image.txt) → [首帧](takes/contact-c.png) → [运动词](takes/contact-c.txt) | 轮拱被前车挡住，黄车后窗和发动机盖格栅随距离改变，车身碰上时轮廓融合。[原片抽样](review/crane.jpg)保留作失败证据。 |
| [首尾引导](takes/squeeze.mp4) | [起点](takes/squeeze.png)及[终点](takes/squeeze-end.png)取自三维开发中间版，按中心裁出 1344 × 768。[完整提示词](takes/squeeze.txt) | [中段](review/squeeze.jpg)黄车尾部收缩、右边线拉花，白条扭曲，退回。两张条件图完整保存，后续的渲染源已修改过镜壳和灯光。 |
| [连续几何](aerial/aerial.mp4) | [双车求解](physics/README.md) → [车身断面](aerial/coachwork.py) → [相机与碎屑](aerial/camera.py) → [灯光材质](aerial/surface.frag) | 固定相对车序，原时间轴上连续生成 158 格。用同一几何再走 DLSS，采用 [1920 × 900 版](screen/sampled.mp4)。 |

图像调用的原始文本在 [takes](takes/)，列表里每个名字对应同名的 `-image.txt`。种子、源帧哈希、文件哈希、时长和任务标识见 [jobs.json](takes/jobs.json)。图像服务未提供异步编号时，使用文件名与种子作为本地标识。[首帧全表](review/photos.jpg)末格是已有的起始素材。escape 是备用构图，选取新前跟后未送入视频服务。图像、视频的调用参数和兼容项分别保存在 [启动脚本](takes/launch.sh)、[图像客户端](takes/stills.sh)、[视频客户端](takes/motion.sh)与 [H3 兼容项](takes/video-defaults.py)。

### 车辆、摄影机和道路

[第一次构图](aerial/first/study-028.jpg)的两台车几乎平行，黄车还缺尾翼。这个目录保留当时的源代码快照，若复跑，先把它放回一份独立副本的 aerial 层级。第二遍补上独立翼板、翼端、支架，收回车镜，重投影机盖和车顶条纹。第三遍加入接触区的轮拱边、漆屑、头灯在湿地上的两处光斑和路肩分缝。

- 车壳使用一组纵向断面与曲面截面，车轮、后视镜、尾翼和备胎是独立网格。使用[正俯参考](takes/contact.png)投影车漆与窗玻璃，[另一张](takes/contact-b.png)提供部分路面纹理。光照、路标、路肩、阴影和轮后水雾在世界坐标中计算。两辆车的速度、位置与偏航来自同一份[动力学记录](physics/shot-087-contact.json)。车轮滚动纹理由前行距离与半径驱动，俯拍无法检验轮辐相位和接地形变。侧倾采用受撞后的衰减函数，悬架未做独立实车标定。
- 丢弃仅检测两个锚点的初版，以及黄车横漂超过 23 米的中间版。最终用整车有向矩形做分离轴测试（Separating Axis Theorem，SAT），两车均按轮胎侧偏力、反馈转向、角速度和接触力积分。仍有约 16.7 毫米的局部压入，符合本次代理压溃模型的设置。求解中的永久压溃合计 6.74 毫米，外观上只能读到擦痕。材质和车体参数未经实车数据标定。
- 右前角沾漆和左后轮拱深色擦痕由接触后的变形量控制。漆屑只在受力时从世界接点产生，按阻力与重力前进，落地即停止绘制。[逐格记录](aerial/run.json)中的 visible_paint_chips 是可见数。第 88、89 镜按[重新标定的位置](transfer/README.md)延续黄痕，远景与遮挡时不画。画面连续性仍依赖跨机位标注。
- 原先的 [7 次停车修补](mirror/README.md)会留下浅色竖条。接着改用同帧镜面和邻域映射，[第一遍](hinge/rejected.jpg)会把下方门缝拉弯，收紧影响半径、减小角度，才得到[剪入版](hinge/comparison.jpg)。各组上图为原片，下图为修改结果。镜座和反光仍在，不能凭此证明真实铰链的角度。

### 两套 DLSS 输出的不同用途

1. [三维高斯泼溅（3D Gaussian Splatting，3DGS）双视角复核](splats/README.md)复用同一组车位，真实 NVIDIA 深度学习超级采样（Deep Learning Super Sampling，DLSS）输出 2 × 158 格。正上方高斯车体仍有小缝，未拿来伪装实拍。
2. 正片第 87 镜单独渲染。[采样程序](screen/inputs.py)输出颜色、非反转深度与当前到上一帧的刚体运动向量，投影加入 32 相位 Halton 抖动，向量不含抖动。输入平面以无损文件传输，运动向量量化到 1/64 输入像素，深度 16 位，送入 NGX 前恢复到双通道半精度和单精度。渲染器通过 Vulkan 调用 NVIDIA NGX DLSS Quality，1280 × 600 → 1920 × 900，首帧复位，之后保持历史。[158 格回执](screen/ngx.log)均为 0x1。[逐格统计](screen/planes.json)与[采样偏移](screen/frames.txt)保留。细小漆屑使用所在像素的背景运动，轮子、局部变形和水雾未另解逐像素速度。抽查未看到生成版本的大片车尾重影。未设计同分辨率同输入的盲评，不能把美观程度直接归功于 DLSS。

## 复跑与检查

本机实测 Python 3.11.15、NumPy 1.26.4、OpenCV 4.11.0、ModernGL 5.13.0、FFmpeg 9.1。远端为 RTX 5090，H3 需要已有权重、SGLang 运行时与相应使用权限。NGX 需要支持 DLSS 的驱动、Vulkan 及本地 SDK。仓库不分发其二进制。以下路径以本实验目录为起点。

1. 运行 `python physics/test_physics.py`，求解方法与导出见[物理报告](physics/README.md)。用 `python aerial/camera.py --test` 输出构图抽样，去掉参数得到原生候选。
2. 运行 `python screen/inputs.py <临时目录>`，将其输出和 [unpack.py](screen/unpack.py) 放入渲染机的独立输入目录。用 [构建脚本](splats/run.sh) 的编译部分准备 NGX，再从含 ngx 的目录执行 `bash <脚本路径>/run.sh <空闲设备序号> <输入目录>`，脚本为 [screen/run.sh](screen/run.sh)。回传 sampled.mp4 和脱敏回执。保留源片可跳过这一步。
3. 第 89 镜先执行 [墙体返修](roll/README.md)，再执行[漆痕延续](transfer/README.md)。停车镜读取前一轮镜体追踪结果，执行 `python hinge/retain.py`。使用留存的候选可跳过生成与修复。
4. 调用 `python assembly/render.py` 和 `python assembly/cuts.py`。完整复剪需已有历史素材、字体、字幕图层和图形层，缓存只用于复用内容。公开仓库支持直接[还原母版](../2026-12-16-rail/masters/README.md)，未在全新环境独立复建全部历史生成服务。
5. 运行 `python assembly/verify.py`、`python assembly/cadence.py` 和 `python assembly/index.py`。10.1 版从合成开始给每个脚本传入 `--timed`，另需先执行 `python sync/early.py` 和 `python louvers/build.py`。下游审片取整片序号，不凭播放器的四舍五入时码判断同一帧。

10.2 版沿用 10.1 版的预警和擦碰声，另保护后窗前方的尾翼与支座。[遮挡修订与复跑顺序](wing/README.md)列出了从合成到母版核对的全部命令。
