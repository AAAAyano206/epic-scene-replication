# 第三方语音组件说明

本实验只合成原创虚构角色台词，不克隆、不模仿真实人物或公众人物。音频用于本项目的原创研究短片。

## Kokoro-82M-v1.1-zh

- 上游模型为 [hexgrad/Kokoro-82M-v1.1-zh](https://huggingface.co/hexgrad/Kokoro-82M-v1.1-zh)。模型卡声明 `Apache-2.0`，并说明中文训练数据由数据方以自由、宽松的方式授权给模型作者。
- 推理使用 [sherpa-onnx 官方转换包](https://github.com/k2-fsa/sherpa-onnx/releases/tag/tts-models) `kokoro-int8-multi-lang-v1_1.tar.bz2`。归档内包含 Apache License 2.0 全文。
- 官方模型页记录 103 个声线，其中 55 个中文女声、45 个中文男声，原生采样率 24 kHz。声线编号映射取自 [sherpa-onnx 模型页](https://k2-fsa.github.io/sherpa/onnx/tts/all/Chinese-English/kokoro-multi-lang-v1_1.html)。
- GitHub Release API 返回的归档 SHA-256 为 `259c9c8bc906d6078e4e0570421885dabb68b539c2f970fcbb890a58eeaf3e9c`，本地下载实测一致。

## sherpa-onnx

- Python 包版本为 `sherpa-onnx==2.0.4` 和 `sherpa-onnx-core==2.0.4`，项目许可证为 Apache-2.0。
- `sherpa-onnx` ARM64 wheel SHA-256 为 `52953a1e25a34b4e3d42f0502c5c001bfc3b135923d2c14d99846dfdea22fef6`。
- `sherpa-onnx-core` ARM64 wheel SHA-256 为 `e5ee190b0ec1ffb00b8bacb1b4b3aed1ad6ae4d4d16b9a4f245244cfe9c18e4a`。

公开发行成片前仍应由权利负责人复核当时的上游模型卡、许可证文本及目标发行地区要求。本说明记录本轮研究时能够核对到的来源，不构成法律意见。
