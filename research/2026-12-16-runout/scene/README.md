# 连续镜头的复跑与质检

一次运动解驱动主镜、侧后观察镜头和左前轮特写。三个机位各自绘制三维几何，反射和遮挡随眼点改变。[主镜](optic.py)相对于未受损的车身中心跟随，目标位置低通，碰撞反应在时间上衰减。单次推进且无切口。第 103–105 行剪辑共用同一个视频片段，不能单独替换其中一行。

## 直接看已有成片

完整播放版在本轮 outputs 目录。还原全码率母版需要 Git Large File Storage（Git LFS）中的相关分卷。在仓库根目录执行以下命令，脚本在指定的新目录中按原路径还原。

```bash
python3 research/2026-12-16-rail/masters/restore.py --output-dir ./restored research/2026-12-16-runout/outputs/runout.mp4
```

[完整画面包与文件摘要](../evidence/picture.json)记录帧数、大小、分辨率和 SHA-256。[输入清单](../evidence/negative.json)记录上版母片和本轮场景依赖。复核、重新曝光与重新合片可分开执行，无需全部从头生成。建议在独立的输出副本中复跑，渲染和剪辑会写回目标目录。

## 物理与素材

- [底盘和悬挂](../physics/README.md)输出每秒 120 组状态。先跑物理，再跑[结构](../structure/README.md)，最后合成[声音](../sound/README.md)。结构用每帧六次子步。车体方位取旋转矩阵的列向量，车轮绕局部横向轴转动。转向节不跟着轮辋自转。胎面按接触切平面约束，胎侧依据轮心压低量鼓起，上坡处的局部法向随坡度变化。悬挂与轮胎共用的限位量不能当作橡胶压扁深度。
- [三车网格](../asset/README.md)直接从归档的 render-mesh.npz 和 manifest 读取。仅重新转换时才需原始 GLB 与 Blender Python。车身笼使用归一化三维纹理坐标，在相邻八节点间三线性插值。[额外接替构件](coachwork.py)包含包角、轮拱边条和底盘。玻璃片保留每个世界坐标三角形的中心及姿态，明亮实芯按中心缩至 73%。外饰用求解器的八角代理定向薄壁轮廓，避免把长条包围盒当作实物。
- [桥面](harbour.py)用米为单位。物理车道范围、匝道样点与坡鼻尺寸见 [road.json](../physics/road.json)。可见桥面向两边留有栏杆与检修肩，主路左护栏在横向 −8.24 米处，坡鼻向外侧扩到 −6.33 米。匝道边线是对黄车路线的平滑近似。路网与物理坡度共用关键尺寸，路旁所有装饰物没有逐一进入碰撞求解。
- H3 已归档的三个环境图可直接复用。若重做，在安装有 MiniMax-H3-Image、配套文本编码器和 SGLang 的隔离环境设置 H3_BASE，在新的 art 副本中运行 generate.sh，依次传入空闲设备号、服务端口和主端口。脚本跳过已有图像，使用 [种子表](../art/stills.list) 和三个提示词文件。模型权重、运行库和供应商开发包未入库。

## 渲染和后期

远端使用 Python 3.12、ModernGL 5.12、OpenCV 4.10、NumPy、EGL、Vulkan 与 RTX 5090。本机合片使用 Python 3.11、ModernGL 5.13、NumPy 1.26、OpenCV 4.11、Pillow、SciPy 和 FFmpeg。静态场景预检可以在本机直接跑。以下命令从项目根目录执行，Python 与 FFmpeg 应在对应环境可用。

```bash
b=research/2026-12-16-runout
python3 "$b/physics/validate.py"
python3 "$b/structure/validate.py"
python3 "$b/scene/seating.py"
python3 "$b/scene/audit.py"
python3 "$b/scene/stage.py" --materials "$b/assets" --destination ./stills --at 120 179 890 1112 1128 1212 1293 1512 2149
```

完整画质的复跑需要单独准备 NVIDIA NGX 运行环境、Vulkan 头文件、动态库和 [C++ 输入程序](../../../skills/splat-dlss/ngx.cpp)。将本轮目录作为远端私有工作目录，保持 skills/splat-dlss/ngx.cpp 这个相对位置，并按 [启动脚本](../screen/start.sh) 布置依赖。先执行 bash screen/start.sh build 和空闲设备号，再 source screen/start.sh setup，指定 FFMPEG 路径。场景程序使用 EGL 设备 0，NGX 使用参数所选的独立空闲设备。本次后者为设备 7。

```bash
python3 scene/stage.py --destination screen --gpu 7
```

[时序输出](negative.py)在单进程持续传送底片、深度和运动向量。主镜只在第零帧重置历史。初始曝光使用相邻三个时间点的加权平均，坡面出现三个分离的影像，因此发布前必须运行 [shutter.py](shutter.py)。它读取已保存的每秒 120 格底片，使用 5k+2 格作为每格中心，重投影同一时刻的速度缓冲，沿运动轨迹取 21 点并拒绝跨边界的速度。坡口缩短快门。没有光流补帧，也没有改变车速。回到项目根目录后运行以下命令。

```bash
b=research/2026-12-16-runout
python3 "$b/scene/shutter.py"
python3 "$b/scene/witness.py" --materials "$b/assets"
ffmpeg -v error -i "$b/screen/detail.mp4" -i "$b/sound/slow.m4a" -map 0:v:0 -map 1:a:0 -c copy -movflags +faststart "$b/outputs/detail.mp4"
python3 "$b/scene/patch.py"
python3 "$b/edit/edition.py"
python3 "$b/edit/timeline.py"
python3 "$b/edit/deliver.py"
python3 "$b/edit/check.py"
python3 "$b/edit/review.py"
```

合片此前需将第十二版母版还原到 research/2026-12-16-apex/outputs/apex.mp4，并保留旧版字幕、字体及剪辑依赖。第十二版源片在裁切点附近带有取整误差，曾造成时间戳重叠。现以每秒 12,288 个刻度、每帧 512 个刻度校正多路复用前的时间戳，同时保留编码帧的显示顺序。检查覆盖全部 7,200 个时间戳和新旧两版的压缩数据。已在本项目运行各步骤，未从空环境全量复建。
