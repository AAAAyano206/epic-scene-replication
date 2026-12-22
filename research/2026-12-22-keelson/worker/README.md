# 实验复跑

本目录依赖上一轮 [Negative](../../2026-12-22-negative/README.md) 的修光版和 [Bearing](../../2026-12-22-bearing/README.md) 的 Refit 数据。本轮已经保存生成引导和模型源输出，重放不需要取得参考电影。

## 生成输入

- 环境使用 Python 3.11、NumPy、OpenCV、Pillow、FFmpeg 和 ffprobe。先准备随片发布的 physics 和 inputs。重新提取原始顶点或绘制结构慢放还需要 [物理缓存和 OpenGL 环境](../physics/README.md)。
- 从本实验目录运行 `python worker/build.py`。引导输入由 [Light 修光版](../../2026-12-22-negative/outputs/final.mp4) 按滚转相位选样。只在内部条件视频中选择最近画格，成片直接使用生成模型输出的时钟。phase 和 held 都只有 96 帧，held 增加局部褶皱亮度约束。门板、尾灯、牌照周围的特征点来自 Light 源帧 55。光流双向回查、鲁棒相似变换和置信度限制纹理转移。未追踪到的区域放开。这个步骤的参考时刻晚于侧面初撞，早期状态只能靠引导和生成结果核查。
- 运行 `python worker/scope.py` 可生成独立的 120 Hz 检查片，480 帧以每秒 24 帧播放。不同平台要把 FONT 指向中文字体。右侧显示车身坐标系中的点，左边按瞬时姿态投影并标记车顶接地点。车顶和左门区域依照既有模型的空间与材质掩码选出，部分边缘会重合。

## H3 推理

1. 在空闲工作目录放入 worker、prompts 和 inputs，创建 clips、takes、logs。给 worker 中的 shell 脚本执行权限。复制 inputs 下的两张图、phase.mp4、held.mp4 和 gates.npz 到 clips。环境沿用 [Negative 部署](../../2026-12-22-negative/worker/README.md) 的 MiniMax-H3、SGLang 和兼容采样接口。设置 H3_BASE，导出 RESIDENT_VAE=1、OMP_NUM_THREADS=2、OPENBLAS_NUM_THREADS=1、MKL_NUM_THREADS=1。
2. 用 `bash worker/prepare.sh phase` 和 `bash worker/prepare.sh held` 生成视频编码器输入，各补 11 帧以匹配采样网格。另开终端执行 `bash worker/launch.sh video 6 49030 49906`。若选择其他空闲工位，同步修改 run.sh 中的设备编号及对应端口。
3. 工作目录内依次执行 `bash worker/run.sh identity`、`bash worker/run.sh touch`、`bash worker/run.sh memory`、`bash worker/retake.sh` 和 `bash worker/coherent.sh`。一个模型进程串行复用，采样钩子按任务重读独立的条件。先核对每个任务号再继续。服务在写出画格后可能返回封装失败。只在原作业结束后执行 `bash worker/recover.sh 标签`，要求完整字节数及 14 步日志。失败回执、进程路径及凭据不对外发布。关掉专用服务，回收本次临时目录。
4. 每条源视频位于 takes。执行 `bash worker/export.sh 标签`，裁掉上下各 72 行边界，保留前 96 帧。没有把源引导或首尾图贴回输出。

## 独立测量

- [光流模型文件](https://download.pytorch.org/models/raft_large_C_T_SKHT_V2-ff5fadd5.pth)放在工作目录的 flow.pth，不随项目再分发。在 test 里放入 light.mp4、identity.mp4、touch.mp4、memory.mp4、retake.mp4、coherent.mp4。light 使用上轮修光版。指定另一张空闲 CUDA 显卡执行 `python worker/flow.py light identity touch memory retake coherent`。权重、设备、执行版本和源散列见各条的 flow.json。
- 把 test 中的各条 flow.json 放在 evidence。在本实验目录逐条运行 `python worker/track.py 标签 光流缓存目录`。在每条实际生成片第 60 帧分别选出车牌、尾灯、侧门小区，坐标见 inputs/patches.json。图像坐标从 448×208 换到原分辨率，以双向光流剔除失配。每个局部拟合二维仿射变换，再看未被变换解释的第 90 百分位像素误差。有效点不到起始点的 45% 或少于 8 个就停止，保留有效区间。这个方法对渐变、遮挡和视差敏感，不能换算成毫米，也不能证明静止或缺失的物体真实。
- 先运行 `python worker/finish.py coherent`，只在当前帧压低局部反光。再用 `python worker/contact.py` 导出同窗同刻截图，`python worker/review.py final` 输出四路对比与四倍慢放，`python worker/audit.py` 检查文件和逐帧解码。慢放没有插帧或光流合成。

在 Python 3.11 或更新版本运行 `python worker/ledger.py` 可复查五次开关、各 14 步引导及散列，并重建 jobs.json 和 metrics.md。
