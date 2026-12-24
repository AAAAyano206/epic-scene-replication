# Krea 2 外观上限小样（独立单图，非六角度包）

- 文件：[krea2_appearance_s00001.png](krea2_appearance_s00001.png)（1024×576 PNG；sha256 `3ff49033b89713ed5f52eef516190031b35915698e970c1336568017b7ee1ff1`）
- 元数据：[meta.json](meta.json)。prompt 全文见 meta：black Italian mid-engine supercar in a wide open concrete stadium plaza, overcast soft daylight, three quarter front view, detailed wheels, brake discs and tyres with tread, 50mm lens。
- 配置：Krea 2 Turbo BF16（`krea2_turbo_bf16.safetensors`）+ Qwen3-VL 4B BF16 文本编码器 + Qwen Image VAE；**8 steps、CFG 1.0、seed 1287、1024×576**；1 张、21.36 s、单卡 RTX 5090、peak allocated 25.44 GB。无 LoRA。
- 生成方式：B 机既有 ComfyUI 原生 Krea2 支持（`comfy/model_detection.py` / `supported_models.py` 的 Krea2），**在自己的目录写 job，单次调用 headless `runtime.render_jobs`，不启动服务、不改共享依赖**。此前 diffusers `from_pretrained` 路线报 newly initialized（meta tensor）**无效输出未采用**；不走该路。
- 许可：Krea 2 Community License（README: `license_name: krea-2-community-license`）。协议 5.3 条：Outputs 归生成者所有；在协议条件内允许使用/再分发；需遵守 AI 生成披露与 Acceptable Use。**本图是 AI 生成**，作为外观上限参考，不是本轮 P1 六角度成片，也不用于冒充同车。
- 用途：仅作"独立出图的外观上限"对照；**禁止用它替代六角度一致性**（导演 R7 判词同样强调）。外观参考未作为 ready pack 的图。
