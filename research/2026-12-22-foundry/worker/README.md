# 复跑说明

从仓库根目录运行。依赖 Python 3.11 或更新版本、NumPy、OpenCV、Pillow、FFmpeg、ffprobe。H3 工位继承[前序环境](../../2026-12-22-rsi/worker/README.md)，依赖已安装的 MiniMax H3 与兼容 SGLang、CUDA 和 PyTorch。不开源分发这些模型权重。基线首尾图与引导视频来自[Keelson 输入](../../2026-12-22-keelson/inputs)，载荷权重为[上一轮输入](../../2026-12-22-rsi/g1/inputs/load/gates.npz)。提示词全文见 [timing.txt](timing.txt)。外部电影只作历史审片参考。

1. [三维构建](../geometry/README.md)的原始仿真缓存和网格并未全部公开。复跑条件层可直接使用此处提供的 target.npz、occlusion.npz。先运行 geometry/test_build.py 检查时间轴和离载结构。用同一张显卡逐条评估时，应先确认空闲。
2. 将 worker 复制至独立工位并启用脚本执行权限。按用户环境调整 start.sh 的可用内存和 launch.sh 的内存节点。建立 clips、logs、test、takes、outputs、prompts。复制参考视频 held.mp4 和两张图到 clips，载荷权重复制为 clips/load.npz。将 timing.txt 复制到 prompts，设置 H3_BASE 并调用 prepare.sh held。在专用空闲卡上分别用 start.sh 启动服务。worker/transport.py 按任务读取表达式和张量。G4 运行时的版本另存于 [G4 快照](../g4/programs/transport.py)。
3. 复算光流时把原速文件放入 test。下载 [RAFT Large 权重](https://download.pytorch.org/models/raft_large_C_T_SKHT_V2-ff5fadd5.pth) 到工位 flow.pth。运行 bash worker/evaluate.sh 空闲卡号 文件主名，将结果传回。公开保留光流元数据和输入散列，完整光流可从影片重新计算。以 G3 的 g30s 原速视频光流为起点，先运行 `python evolve/synthesize.py g4 geo judge/g3.json 光流文件`。若要逐位复现原任务，请直接使用归档的表达式和张量。
4. 一个候选的 clips 下放置同主名的 .expr、.field.npz，另把 .mp4、.rgb、.npz 分别链接至 held.mp4、held.rgb、load.npz。基线 load 不放表达式，使用原载荷权重。运行 `bash worker/job.sh 空闲卡号 任务名 条件主名 9652242`。每个任务有独立回执。先检查 14 步、107 帧的原始流和任务号。调用 `bash worker/export.sh 任务名`，只取头 96 帧并裁下上下各 72 行。画面原速 1344×624，24 FPS，无音轨。
5. [上一轮完整性检查](../../2026-12-22-rsi/g0/worker/judge.py)、measure.py 和 [diagnose.py](../judge/diagnose.py) 产生每份测量。归档配置、回执、原始流和导出文件。G4 两个任务都完成并否决后，`python evolve/next.py 新接口输出的光流文件` 读取本轮反馈，拟合、生成并检查下一轮程序。使用相同方式运行两路 H3，交换设备。设置环境变量 FONT 指向中文字体，按轮运行 `python worker/compare.py g4`、`python worker/audit.py g4`，下一轮换成 g5。
6. 对照和近景裁切保留全部 96 帧，四倍慢放为 6 FPS，无合成中间帧。实付未知。独立视觉裁判不读取候选名或指标。完成后按工位归属释放模型与缓存。当前为单镜头开发试验，跨模板待验证。

[实际调度脚本](../workflow/README.md)另有说明。G4 输入的 [G3 光流](../g4/programs/g30s-flow.npz)已直接归档。旧接口的载荷配方无新增程序。G4 的几何接口快照为 g4/programs/transport.py。后续 worker/transport.py 向后兼容，并能读取新增的结构与可信度输入。
