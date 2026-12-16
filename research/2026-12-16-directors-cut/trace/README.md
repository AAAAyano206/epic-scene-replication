# 第六版入剪底片溯源

`sources.json` 以 `research/2026-12-16-pickup/edit.json` 的每个唯一 `source` 为键，记录原始视频提示词、首图提示词、模型、种子、生成模式、第一张有效参考图、文件哈希以及后期派生关系。

约束：

- 提示词只抄录仓库中实际存在的提示词文件或请求快照，不按剧情描述补写。
- 后期派生镜头的生成条件继承自 `origin`，`notes` 与 `postprocess` 单独说明后期处理；继承不代表重新发起过生成请求。
- `conditions` 按真实视频请求保留全部首帧、尾帧和参考图条件及其原路径、角色和哈希。跨名称复用通过图像哈希关联到 `generation`，不会把同名文件误当成实际入参。
- `image_model`、`image_seed`、`image_prompt_sha256` 和 `image_prompt_source` 来自实际条件图对应的首图回执。由既有视频抽帧得到的条件标为 `extracted-video-frame`，只记录源视频与帧号/时间，不冒充新的图像模型生成。
- `provenance` 区分直接生成、明确记录的后期链、按文件名推断的链和缺失输入的后期文件。
- `output_sha256` 是构建时对当前本地文件重新计算的哈希；直接生成底片的 `receipt_output_sha256` 是生成回执中的哈希。派生底片不伪造自己的生成回执，该字段为空，并将原底片回执写入 `origin_receipt_output_sha256`。
- `links` 只包含仓库内当前存在的证据，不含凭据和临时下载地址。

复跑：

```bash
python3 research/2026-12-16-directors-cut/trace/build.py
```

脚本只读取已有实验资料，并重写同目录的 `sources.json`。
