# Krea 2 外观上限：更正与实测记录（2026-12-24 23:05 CST）

**更正**：此前本文写「缺权重」是错的 —— B 机的模型目录是软链接，权重实际存在（Krea2 Turbo BF16、Qwen3VL 4B、Qwen Image VAE）。已改正并在 B 机实际加载生成。

- **走通**：B 机既有 ComfyUI 原生 Krea2 支持（`comfy/model_detection.py:1060`、`supported_models.py:2034`，`txtfusion.projector.weight`），在自有目录写 job，单次调用 headless 渲染入口；不启动服务、不改共享依赖。
- **输出**：[krea2-appearance/krea2_appearance_s00001.png](../krea2-appearance/krea2_appearance_s00001.png)（1024×576，seed 1287，8 steps，CFG 1.0，21.36 s，单卡 RTX 5090，peak allocated 25.44 GB）。这是**独立单图外观上限**，不是六角度一致性证据。
- **失败路保留**：diffusers `from_pretrained` 时 transformer/VAE 报 `newly initialized`（meta tensor）→ 随机层，不作实测；该无效输出未采用。
- 许可已核对：Krea 2 Community License（5.3 Outputs 归生成者所有；公开使用需遵守协议与 AI 披露）。生成图公开展示权成立。
- 权重、私有路径不入库；只写哈希/参数/许可摘要。
