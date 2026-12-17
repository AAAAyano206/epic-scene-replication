# 一次性生成环境

本目录提供面向既有 MiniMax H3 服务端安装的调用脚本。模型权重、推理环境和供应方的请求客户端不在仓库中。使用有对应模型权限的独立运行目录，先从 Git Large File Storage 取回已有素材。只需复剪时可跳过生成。

## 本轮配置

- 服务端为 SGLang `0.0.0.dev1+ga138d776b`，PyTorch `2.14.1+cu130`，Transformers `5.19.0`。首帧为 MiniMax-H3-Image，服务端日志显示 6 步。视频为 MiniMax-H3，变体 `fl2va`。本轮仅给首帧，4 步，同时生成环境声。原始文件保留生成声，剪辑时分离。
- [launch.sh](launch.sh) 使用单设备、逐层卸载。参数依次是模式、空闲设备号、端口和分布式主端口。每个服务还会占用邻近端口。只在本机环回地址监听，有运行上限。服务需要大量主机内存。先拍首帧，再加载视频模型，按可用内存安排并行数。避免同时冷启动多份模型。
- [video-defaults.py](video-defaults.py) 在当前子进程为可选图像实验参数补空默认值。未启用相关实验项，不改共享安装。脚本依赖现有安装中的 `env.sh`、`generate_image.py` 和 `generate_video.py`，后者的客户端副本将 50 步改为 4 步。
- [take.sh](take.sh) 依次读取 [prompts](../prompts/) 下同名参数文件、文字首帧指令和运动指令。四列为首帧种子、运动种子、整秒时长、首帧名。实际末帧按解码结果计，部分请求会向上补齐。单次任务结束前勿在同一个服务上重复提交，回执不明先查原任务。原始服务日志仅供本次调度核对，公开记录见 [jobs.json](../evidence/jobs.json)。
- 复跑一个镜头时，在新的临时目录里只放 `worker`、`prompts` 和需要复用的 `stills`。设置 `H3_BASE` 指向既有安装。以下命令示范使用空闲设备 0 生成一次 `race` 动态，服务端口仅为示例。首帧实验将模式换成 `image` 后同理。每次使用独立目录或核实回执，勿覆盖原始输出。

```sh
bash worker/launch.sh video 0 39100 39110 &
worker_pid=$!
trap 'kill -TERM "$worker_pid" 2>/dev/null || true' EXIT
bash worker/take.sh video 39100 race
```

生成目录内仅存新任务的临时文件。确认视频和回执已保存后退出对应 shell，检查该服务及其子进程已释放。相同种子在不同推理环境不保证逐像素一致。
