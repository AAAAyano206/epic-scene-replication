# 运行说明

从 Keelson 的 [H3 工位部署](../../2026-12-22-keelson/worker/README.md)开始。Python 3.11，OpenCV、NumPy、Pillow、FFmpeg、ffprobe。只在隔离工作目录启动 H3。模型目录位于工作目录同级。每个工位独占一张确认空闲的卡，先检查 CPU 节点和可用内存。本次为两路驻留，不需要在个人电脑运行模型。脚本以 bash 调用，工作目录和模型路径由运行环境提供，切勿将账号和临时地址存进仓库。

1. 复制本目录为 worker，设置其中 shell 脚本可执行。创建 clips、logs、test、takes、prompts。把 timing.txt 放入 prompts。复制 [Keelson 输入](../../2026-12-22-keelson/inputs)中的 hero.png、end.png、held.mp4 到 clips，gates.npz 复制为 held.npz。按[条件构建说明](../controls/README.md)生成另外三组输入。把每组的 clip.mp4、gates.npz 复制到 clips，使用相同的变体名作为两个文件的主名。
2. 设置 H3_BASE 为既有 MiniMax-H3 工位目录，创建仅本次可用的共享内存临时目录，将路径写入 ramdir。对每组执行 `bash worker/prepare.sh 变体名`。为相应设备执行 `bash worker/start.sh 设备号`。SGLang 加载的兼容层只在本轮进程内生效。CPU NUMA 设置须匹配机器。每个服务只在回环地址接受请求，有超时。
3. `bash worker/job.sh 设备号 任务名 变体名 种子`。名与种子见各轮 evidence/jobs.json。单工位文件锁避免任务设置互相覆盖。已收到回执时不得用原名重新提交。服务可能在写出像素后报告失败。只有完整字节数、14 步引导与可解码的原输出都存在时，才从同一任务恢复。
4. 生成时只读条件。每个输出文件使用原始 107 帧的前 96 帧，上下各裁掉 72 行。无声音、切镜、插帧或倒放。归档原始输出并对成片做独立评价。历史权重及 光流模型均不再分发。将 [RAFT 大模型权重](https://download.pytorch.org/models/raft_large_C_T_SKHT_V2-ff5fadd5.pth) 放在工位的 flow.pth，运行 `bash worker/evaluate.sh 空闲设备号 任务名`。将输出的光流元数据和生成配置、日志分别归档为 任务名-flow.json、任务名-settings.json、任务名.ndjson 和任务名.txt，最后一个文件含起止时间戳、截短任务号、客户端退出码与卡号。原始光流可用上述命令从各条 MP4 再生成。
5. 在本地按 [G0 固定接口](../g0/README.md)解码原速视频。按程序名运行 `python worker/measure.py g1 任务名 光流缓存.npz`。对照图、四倍慢放由 report.py 生成，设置 FONT 为本地中文字体。最后运行 `python worker/ledger.py g1` 复查每条视频的输入散列、步数、种子、时基及解码帧数。G2 和 G3 替换阶段名即可。用独立审片结果决定是否通过。末尾校对进程组、所属目录与 PID 记录，再回收自己的工位和临时缓存。

## 复验边界

此脚本中的显卡、CPU 节点和端口配置只适用于本次环境。受限于 H3 原工位，公开代码未打包模型文件、凭据和本地发布脚本。所有生成均直接使用模型输出。试验不对同种子逐像素复现作保证。双向光流检查的是固定窗内的局部运动，照片的真实感和物理可信度仍要独立观察。
