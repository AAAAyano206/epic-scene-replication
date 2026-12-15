# R01 复核与复跑

在本目录执行命令。已有日志可用于定位任务，视频按项目规则只存在本地。FFmpeg 与 ffprobe 为本次本机 Homebrew 9.1 版本。提交使用已部署在 ModelArts 的 MiniMax H3 Python 环境和原有 ComfyUI 工作流，独立电脑仅凭本库不能启动模型。

## 只检查已有视频

```sh
python3 inspect-take.py 26121403
python3 inspect-take.py b-26121403
python3 normalize.py 26121403
python3 inspect-take.py c-26121403-6s
```

`inspect-take.py` 校验视频与回执的 SHA-256，解码视频和音频，检查相邻画面的变化和整段音量。以 FFmpeg 的场景变化分数 8 为候选切点门槛，分数低不能单独证明镜头连续。对 144 帧成片，入库样张从左往右、从上往下取帧号 0、12、24、36、48、60、72、84、96、108、120、132、138、140、143。每 36 帧一张的连续帧审片表只存本地。

C 组原生端点模式保存 158 帧，由 `normalize.py` 使用部署端同样的选帧规则保留 0 和 157 两端，均匀取 144 帧。按 24 帧/秒重新计时，音频加速 158/144 倍，对齐至 6 秒。另存文件并记录命令与哈希。全程未生成插值帧。

## 找回原任务

只在受信任的工作环境配置 `H3_MODELARTS_HOST`，可选 `H3_MODELARTS_PORT`、`H3_MODELARTS_KEY`。使用 SSH 已核验的主机指纹。私钥只交给本机 OpenSSH，项目内不保留密钥、主机名与登录凭证。

```sh
python3 run.py collect 26121403
python3 run.py collect 26121403 --group b
python3 run.py collect 26121403 --group c
```

`collect` 只查询当前样片的任务 ID，核对任务、种子、提示词和视频哈希，依赖工位保留任务历史和原始文件。若仍在队列，稍后继续执行相同的收片命令。历史被清理后根据[本地清单](../../assets/manifest.md)找副本，不自动发起新生成。

## 重新生成会占用算力

若要复跑原种子，复制本目录的脚本和 `prompts/` 到全新的实验目录，保留旧回执。工作流要求远端 `~/work/minimax-h3-deployment/` 下已有 `venv`、`h3_bridge`、`submit_video.py`、`instances.json`、可用权重及空闲双卡工位。本地用 Python 3 通过 SSH 发送一次性脚本。没有部署新服务，也不暂停已有进程。

```sh
python3 run.py submit 26121403
# 取回完成的视频后，提取原片中按零起算的帧号
python3 run.py collect 26121403
for frame in 0 99; do
  ffmpeg -v error -i outputs/26121403.mp4 -vf "select=eq(n\\,$frame)" -frames:v 1 -update 1 "outputs/f-$frame.png"
done
python3 run.py submit 26121403 --group b
python3 run.py submit 26121403 --group c
```

A1、A2 的种子分别为 26121401 和 26121402。复跑 B、C 时，以原 A3 抽帧和 B、C 日志内 `spec.assets[].sha256` 对照，新的 A3 若有变化则另记新输入。相同种子不保证跨推理版本逐像素一致。

每组每个种子只允许新建一次请求日志。提交中断时先用已保存的文件名前缀和回执向工位核实。未确认原任务状态前不要重发。日志第一行含提交前的规格，第二行为任务标识。成功回执保留本条实际执行的工作流和计时。

## 对照图与末段测量

三份六秒版在位后，运行 `sh compare.sh` 生成三行对照图。另用 Python、OpenCV 5.1.0 和 NumPy 2.3.5 运行 `python3 check-ending.py`。它在 C 展示版第 131 帧的两个车头区域选角点，逐帧计算 Lucas–Kanade 光流并剔除往返误差至少 1 像素的点，记录每帧水平位移的中位数。区域坐标只适用于这条样片。
