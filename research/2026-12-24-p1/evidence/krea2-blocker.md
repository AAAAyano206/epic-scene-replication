# Krea 2 外观上限小样：环境阻断证据（2026-12-24 22:56 CST）

**结论**：本轮没有产出 Krea 2 小样；阻断在**缺权重文件 + 无完整入口**，不是"没试"。

- 仅有 config 快照 `.runtime/p1/third_party/krea2cfg/`（11 MB）：`model_index.json` 写 `_class_name = Krea2Pipeline`（`is_distilled: true`）、`transformer/config.json`、`text_encoder/config.json`、`vae/config.json`、`scheduler`、`tokenizer`、权重 `...safetensors.index.json`。
- 该目录内**没有任何 `*.safetensors` 权重分片（0 个）** —— 只有 index 清单，没有真正张量。
- 远端模型根（模型盘）实际只有：`MiniMax-H3-Image`、`Qwen4-35B-A3B-Basalt`、`DeepSeek-V4.1-Flash-1017-Basalt`、`Gemma-4-Basalt`、`MiniMax-H3`、`MiniMax-H3-Diffusers`、`deepseek-0909-antirez-gguf` 等；**无 Krea2 权重目录**。
- 唯一现成 image 实验入口 `/opt/explorations/h3-image-experiment/run.py` 用的是 `MiniMax-H3-Image` 的 `ModularPipeline`，不是 Krea 2。
- 环境有 `diffusers 0.41.0`（含 `Krea2Pipeline` 支持）——有代码框架，但缺权重，无法加载。
- 需要的新增输入：Krea 2 权重（Krea2 Turbo BF16 全套分片 + Qwen3-VL text encoder + Qwen Image VAE）与可用的本地 pipeline 入口/许可确认；或改走已经可跑的 MiniMax-H3-Image 路线并明确其非 Krea2。
