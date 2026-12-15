# 港城追逐的 H3 运行入口

`h3_run.py`为同一条六秒原创 Blender 直接渲染片准备两种 MiniMax H3 条件。`anchors`使用首尾帧 FL2VA，`reference`使用完整预演 REF2VA。两组均为 1344 × 768、24 帧/秒、四步、同一种子。脚本沿用已经实测的部署适配层和权重名称，不启动或修改远端服务。

## 输入门槛

- 原始 MP4 必须是本项目原创 Blender 直接渲染，不能是影片、网络视频、H3 输出或简模占位片。
- 支持 1344 × 768、1280 × 720、1152 × 648 和 960 × 540。输入必须是 24 帧/秒、144 个可解码画面和六秒。脚本保持宽高比，将较小的 16:9 输入上下补黑边后封装成 1344 × 768 的 H.264 条件视频，条件视频不得超过 64 MiB。
- 第一次准备时必须人工确认来源并传入 `--original-blender-render`。脚本记录源文件、首尾 PNG 和两份提示词的 SHA-256。任一文件变化后需重新准备，不能沿用旧预检。
- 首尾帧组使用 `minimax_h3_fl2va_int8_convrot.safetensors` 与四步 FL2V Turbo v1.1。完整视频组使用 `minimax_h3_ref2va_pruned_int8_convrot.safetensors` 与四步 REF2V Turbo v0.1。实际工作流以成功回执保存的图为准。

## 准备与预检

在仓库根目录执行。`prepare`只检查和抽帧，`preflight`只读取本地文件及现有远端工位的队列、双卡数量和权重是否存在。两者都不会创建 H3 任务。

```sh
python3 skills/harbor-city/h3_run.py prepare \
  research/2026-12-14-harbor-motion/outputs/direct-6s.mp4 \
  --seed 26121407 --original-blender-render
python3 skills/harbor-city/h3_run.py preflight
python3 skills/harbor-city/h3_run.py status
```

远端预检优先使用当前 shell 的 `H3_MODELARTS_HOST`、可选 `H3_MODELARTS_PORT` 与 `H3_MODELARTS_KEY`。环境未设置时，可以复用相邻 `video-ad-research` 已验证的现有 ModelArts 连接入口。项目不会保存或打印主机和凭据。SSH 强制核对已知主机指纹。

若只检查本地输入和请求大小，可用以下命令。它会明确把远端状态记为未检查。

```sh
python3 skills/harbor-city/h3_run.py preflight --skip-remote
```

预检记录位于 `research/2026-12-14-harbor-motion/logs/h3-dry-run.json` 与 `h3-remote-preflight.json`。当前预检不得被写成生成成功。

## 经明确批准后提交

每次命令只提交一个模式。提交需要三项同时成立。

1. 已有冻结并通过哈希复核的原创输入。
2. 十五分钟内远端只读预检显示双卡工位空闲且两组权重齐全。
3. 协调人审过最终画面和提示词，并在这一次命令中同时给出环境门和 `--approved`。

```sh
HARBOR_H3_SUBMIT_APPROVED=1 \
  python3 skills/harbor-city/h3_run.py submit anchors --approved
python3 skills/harbor-city/h3_run.py watch anchors

HARBOR_H3_SUBMIT_APPROVED=1 \
  python3 skills/harbor-city/h3_run.py submit reference --approved
python3 skills/harbor-city/h3_run.py watch reference
```

提交没有自动重试。若 SSH 中断或回执不完整，先检查 `logs/h3-anchors.jsonl` 或 `logs/h3-reference.jsonl` 和对应的 `*-submit-error.txt`，确认远端原任务状态后再决定。`collect`和`watch`只查询日志中已有的任务标识。

## 输出和边界

- 标准化条件视频保存在 `outputs/h3-conditioning.mp4`，输入首尾图保存在 `outputs/h3-first-frame.png` 与 `outputs/h3-last-frame.png`。
- H3 原始输出保存在 `outputs/h3-anchors.mp4` 与 `outputs/h3-reference.mp4`。
- 提交日志和成功回执使用同名 `logs/h3-*` 文件，成功回执包含远端实际工作流、模型权重、种子、执行时间和媒体 SHA-256。
- 四步首尾帧与四步参考视频使用不同模型与 LoRA，能够比较完整流程，不能把差异单独归因为增加了中间画面。
- 这套入口不提供视频 ControlNet。源片的结构、写实程度和动作若未通过本地验收，禁止用 H3 输出掩盖输入失败。

## 本轮正式执行和校时

| 环境变量 HARBOR_H3_CASE | 输入 | 正式组合 | 子目录 |
| --- | --- | --- | --- |
| 未设置 | direct-6s.mp4 | anchors、reference | harbor-motion 的默认目录 |
| edit | edit-6s.mp4 | reference | harbor-motion 各层的 edit-h3 |
| market | market-6s.mp4 | anchors | harbor-transfer 各层的 market-h3 |

准备、预检、查询、收取及校时使用同一环境变量。单组额外提示词只为兼容预检格式留存，没有对应的执行回执就没有正式任务。

```sh
python3 skills/harbor-city/h3_run.py status
HARBOR_H3_CASE=edit python3 skills/harbor-city/h3_run.py status
HARBOR_H3_CASE=market python3 skills/harbor-city/h3_run.py status
```

已有原片时可使用 normalize anchors 或 normalize reference 生成六秒版。首尾帧原片 158 帧，均匀保留首尾端点，音频同步。两份整段原片本身为 144 帧，保持原始字节。[实际执行账](../../research/2026-12-14-harbor-motion/logs/h3-run-summary.json)
