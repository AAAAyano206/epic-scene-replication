# 从测光到四秒样片

实验目录下运行，依赖 Python、OpenCV、NumPy 与 FFmpeg。沿用 [Ratchet 运动与接触](../../2026-12-21-ratchet/track/README.md)及 [Fourway](../../2026-12-21-fourway/README.md) 的可见物体编号图。原片只供本地测量，已有提交的数字表可跳过第一步。

```bash
python worker/reference.py "$PRIVATE_FILM"
python worker/guide.py assets
python worker/footprint.py assets
python worker/build.py assets
python worker/build.py assets suspension/coupled.mp4 impact dense
```

用图像生成工具按 prompts/ends.txt 和 prompts/action.txt 生成两张摄影姿态表。前者参考 Ratchet 的 rigid/locked.mp4 第 0、95 帧，后者参考第 14、25、35、47 帧和第一张姿态表。实际输出随实验保留，不依赖重抽。图像工具没有返回可核验的模型版本或种子。

A 与 B 都用同一组首尾图，且在编码视频条件前把六个姿态各写入附近的三帧窗口，首末两端截断。这样做有引入短暂停顿或轮廓错位的风险。B 对窗口外的物理帧按道路、街景、金属、警车暗部、车窗和白色区域做有限的亮度与色差校正。由上一轮标签与亮度划分的区域只作代理。C 用新接触运动替换 B 的底片。D2 保持 C 的首尾条件，但整条视频条件都用测光后的连续物理帧，不插摄影姿态。RGB 条件未直接贴到输出。轨迹权重仍依据 D 的投影，未对 80 毫米局部修正重新分割。

## 运行机

独立工作目录内准备 worker、prompts 和 assets。H3_BASE 指向已有 env.sh、generate_video.py 和模型的安装。使用 MiniMax-H3 fl2va，SGLang 0.0.0.dev1+ga138d776b，Python 3.12.16，PyTorch 2.14.1+cu130。每张空闲 RTX 5090 各起一个限时进程，依赖 numactl。先执行准备，再在单独终端启动，端口与设备映射见脚本。每张卡串行提交。

```bash
bash worker/prepare.sh plain print impact dense
RESIDENT_VAE=1 OMP_NUM_THREADS=2 bash worker/launch.sh video 2 48750 49612
RESIDENT_VAE=1 OMP_NUM_THREADS=2 bash worker/launch.sh video 3 48820 49613
bash worker/take.sh 2 plain plain 14 0.088 9652242 photo end true lens
bash worker/take.sh 3 print print 14 0.088 9652242 photo end true lens
bash worker/take.sh 2 impact impact 14 0.088 9652242 photo end true lens
bash worker/take.sh 3 dense dense 14 0.088 9652242 photo end true lens
ffmpeg -i "takes/$NAME.mp4" -vf crop=1344:624:0:72 -frames:v 96 -c:v libx264 -threads 3 -crf 14 -pix_fmt yuv420p -an -movflags +faststart "outputs/$NAME.mp4"
```

模型使用补边后 1344×768 的 107 帧序列，物理条件末尾延伸 11 帧。交付只保留开头 96 帧，24 帧每秒。尾图是全序列的末端条件，不等于硬替换交付末帧。单独的 120 帧版本只来自物理渲染。进程内通过 video-defaults.py 挂接编码与去噪步骤。权重图包含车辆、金库、可见索段、局部接触点及其邻域，扩展至大部分路面。去噪更新按步长换算，最后两步不施加残差。张力只用于投影点的权重。模型没有直接求解接触力。

## 第二次假设

A、B 都出现同一街景在冷色和暖色之间跳动。保留首尾条件，不再把摄影图写入中间画格。先在原机位改三维材质的受光，再把六幅摄影图当成一组像素统计样本。每个通道用同一套 17 个分位点计算固定单调曲线，整段不变。这里不需要六张图之间的像素对应关系。surface 是原光照色表试算，sunlit 使用新光照底片。sunlit 在路面形成过亮的光斑。对同一时刻同一几何的两种渲染按 77% 原照明与 23% 新照明组合，再重算 17 个分位点，得到 balance。两次生成都读 balance，避免把底片变化和条件算法的差异混在一起。

```bash
python light/relight.py
python worker/surface.py assets
python worker/surface.py assets sunlit
python worker/surface.py assets balance
bash worker/prepare.sh balance
bash worker/take.sh 2 surface balance 14 0.088 9652242 photo end true lens
bash worker/take.sh 3 steel balance 14 0.088 9652242 photo end true lens
```

记每步预测与物理目标的潜变量差为 Δ。L 是每个时间位置对 Δ 做 3×3 空间平均，S 是对 L 再做 5 个潜时间位置的滑动平均。E 继续用 Δ − 0.39 L，F 换成 (Δ − L) + 0.70 (L − S) + 0.09 S，均乘同一分区与步长系数。F 减少向模型传入大面积、长时间不动的明暗差异，代价是低频车形也可能漂移。五个位置是编码后的时间格，不能当成 24 帧放映画面里的五帧。其他引导参数完全一致。同步对照使用 edit/review.py，逐物体边界检查见 edit/measure.py，连续性检查见 edit/flicker.py。

所有视频均来自本项目已有场景的研究衍生实验。街景底片沿用 Málaga Urban Dataset Extract 04，署名、许可、原始处理说明及使用范围见 [Fourway](../../2026-12-21-fourway/README.md) 及 [Ratchet](../../2026-12-21-ratchet/README.md)。

## 同场首尾与整合版

G/H 复用 E/F 的编码条件。首尾直接取自同一份引导，先运行以下命令。最后一组使用全新落地轨迹和实体路肩，单独记录在[整合试验](../ground/README.md)。

```bash
bash worker/pair.sh
bash worker/take.sh 2 plate balance 14 0.088 9652242 start paired true lens
bash worker/take.sh 3 frame balance 14 0.088 9652242 start paired true lens
```

## 复核

将输出命名为与任务相同的文件名并放入 outputs。以本实验目录为工作目录执行以下命令。审片排版使用 macOS 字体，其他系统需换成本机字体。记录依赖真实任务跟踪信息，不模拟生成回执。

```bash
python edit/inputs.py assets
bash edit/slow.sh
python light/native.py
python edit/review.py ab ratchet coupled plain print
python edit/review.py contact coupled print impact dense
python edit/review.py compare c3 coupled surface steel
python edit/flicker.py c3 d ratchet coupled plain print impact dense surface steel plate frame
python edit/measure.py plain print impact dense surface steel plate frame
python edit/timeline.py c3 d ratchet coupled plain print impact dense surface steel plate frame
python edit/panels.py coupled impact dense surface steel plate frame
python edit/review.py ends surface steel plate frame
python edit/review.py final c3 guide anchor open
python edit/verify.py
```
