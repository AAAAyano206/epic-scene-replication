# 提示词版本与对照

本目录只收可重复使用的提示词模板。运行前将变量替换完毕，在实验目录保存实际交给模型的全文。若相同内容用于多条种子，只需留一份文本并由各回执绑定哈希。

| 候选 | 模型与用途 | 验证范围 |
| --- | --- | --- |
| [海岸弯道分镜](../skills/curve-previs/direction.md) · [模板原文](../skills/curve-previs/cinematic.txt) | GPT-6.3-Astra 设计，H3 条件输入，车队变量 `{{fleet}}` | [首尾帧与整段参考](../research/2026-12-14-curve-reference/README.md)，未实现写实化 |
| [三车正面远景](vehicle-front.md) | GPT-6.3-Astra 设计，H3 文生视频，只替换环境 | [落日公路修复](../research/2026-12-14-vehicle-framing/README.md)及[城市、弯道、夜景](../research/2026-12-14-vehicle-transfer/README.md) |
| [落日公路三车追逐](../research/2026-12-14-h3-vehicle-baseline/prompts/golden-pass.txt) | GPT-6.3-Astra 设计，MiniMax H3 文生视频 | 首个开发镜头，未作为迁移版本 |
| [三车保持可见](../research/2026-12-14-h3-vehicle-baseline/prompts/hold-three.txt) | GPT-6.3-Astra 复核 A3 后修订，H3 首帧及首尾帧对照 | 同种子各一条，车身边缘仍会出框 |

R02 将道路、背景和光照集中在一个场景变量中，固定其余调度。固定主体的画面方位与道路方位，注明摄影机朝向。只改变预先登记的变量，留出模板出现错误时先保存原结果。

可复用版本使用 `<name>.md`，写明适用模型、输入模式、变量取值、冻结条件、预期输出、已知失效和首次验证记录。正文用 `{{variable}}` 占位，避免把单条素材名称写入公共模板。
