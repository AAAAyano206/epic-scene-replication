# 四秒复跑

1. 用 Git Large File Storage 拉齐本目录与相邻的 Fourway、Bearing 所需影片。要求 Python 3.11、OpenCV、NumPy、Pillow、FFmpeg 和 ffprobe。先在实验目录运行 `bash worker/input.sh`。如从仓库重做 Inset，运行 `python worker/inset.py`，已有锁盘姿态缓存，无须私有场景。
2. 全新空工位准备兼容 MiniMax-H3 的 SGLang、模型、环境脚本和客户端。参见 [Bearing 部署条件](../../2026-12-22-bearing/worker/README.md)。将本实验的 worker、prompts、inputs 拷入独立工作目录，赋予 shell 文件执行权限，建立空的 clips、logs 和 takes。设置 H3_BASE，指向模型安装根目录，导出 RESIDENT_VAE=1、OMP_NUM_THREADS=2、OPENBLAS_NUM_THREADS=1 和 MKL_NUM_THREADS=1。
3. 把 inputs 的首尾图、motion.mp4 和 motion.npz 复制到 clips。执行 `bash worker/prepare.sh motion`，会建立独用临时目录。在独立终端执行 `bash worker/launch.sh video 6 49030 49906`。只用确认空闲的端口和显卡，调整工位时同步改 pair.sh。
4. 在同一个已加载的服务上依次执行 `bash worker/pair.sh light` 、`bash worker/pair.sh firm` 和 `bash worker/pair.sh anchor`。每个标签只提交一次。出现封装异常时先核对原任务已结束，再用 `bash worker/recover.sh light` 等恢复已写出的完整视频流。核对每条 14 步日志与视频后回收本轮的独立进程和临时帧缓存。
5. 把源文件放入 takes 后分别运行 `bash worker/export.sh light` 、`bash worker/export.sh firm` 和 `bash worker/export.sh anchor`。也可直接使用仓库里的三条 takes。执行 `python worker/spill.py` 对 Light 的路面溢光做局部修正。执行 `python worker/difference.py` 与 `python worker/contact.py` 生成同刻局部对照，再运行 `python worker/review.py final` 以选择对应的 24 帧每秒版本做慢放，四宫格字幕可将 FONT 指向本地中文字体。再运行 `python worker/measure.py` 和 `python worker/audit.py`。审片定位从第 0 帧起算。
