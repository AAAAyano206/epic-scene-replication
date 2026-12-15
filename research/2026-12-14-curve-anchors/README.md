# R04 · 用预演首尾帧约束 H3

**问题**　只给两张三维端点图，能否保住弯道和反超，并在第 3 秒追平？

**部分通过。车道和结局保住了，反超过早，写实化失败。** [播放 6 秒展示片](outputs/anchors-6s.mp4) · [原件 158 帧](outputs/anchors.mp4) · [两种输入同步播放](../2026-12-14-curve-reference/outputs/method-panel.mp4)

![上方为三维基准，下方为首尾帧生成，0、2、4、5.958 秒](shots/compare.jpg)

## 输入与配置

[试验约定](plan.md)采用原创 [R03 场景](../2026-12-14-curve-previs/outputs/chase.blend)的 [0 帧](../2026-12-14-curve-previs/outputs/chase/color/000.png)及 [143 帧](../2026-12-14-curve-previs/outputs/chase/color/143.png)，对应 0 和 5.958 秒，1344 × 768。Blender 4.5.3 LTS 负责三维，ModernGL 5.13.0 出图。没有额外图像模型或人为修图。

GPT-6.3-Astra 编写[调度和完整提示词](prompts/anchors.txt)并独立审片。MiniMax H3 的首尾帧转视频与音频（FL2VA）工作流用 `minimax_h3_fl2va_int8_convrot.safetensors` 和低秩适配（Low-Rank Adaptation，LoRA）`minimax_h3_fl2v_turbo_4step_v1.1_768p_comfyui_bf16.safetensors`。种子 26121402，4 步，beta 调度，降噪与适配强度 1，无独立负向词。请求比例 16:9，原生画布实际 7:4，24 帧/秒。158 帧原件含首尾，均匀选取 144 帧，音频按时长同步，展示版 6 秒、1344 × 768，H.264 和双声道 AAC。按[同一套脚本复跑](../../skills/curve-previs/SKILL.md)。

## 结果与执行

- [15 个时刻](shots/anchors.jpg)和连续画面中，黑、红、银 3/3 可辨，固定车道、白虚线和弯向变化保留。未见主车互换、明显穿模或切镜。无人物身份考核。左侧 12 像素预警 0 帧，最小检测余量 174.1 像素。尾帧保留部分来自接口条件，不能单独证明中间动作可靠。
- [位置匹配](logs/anchors-detect.json)以检测框和同帧实例框交并比（Intersection over Union，IoU）至少 0.3 为界，贪心一对一得到 **393/432**，预演自测 423/432。只测画面位置，未证明对应目标身份。以预演第 72 帧黑红两框下沿差 −7.68 像素标定，连续 5 帧达到或越过时取首帧。[候选追平](logs/anchors-timing.json)在第 27 帧，约 **1.13 秒**。模型读图约 1 至 1.5 秒，均早于预定 3 秒。近景比例和车体尺寸影响估计。
- H3 延续了几何树冠、平直材质和简化车窗。结构可展示，电影实景交付 0 秒。音频峰值 −4.0 dB，未做主观听审。
- 16:31:09 至 16:33:10，模型调用 1 次，收片 1 次，技术失败 0，重试 0，未完整达标 1。请求 6 秒，工作流 120.427 秒，双卡折合 0.067 卡时。

[请求](logs/anchors.jsonl) · [工作流](logs/anchors.json) · [视频检查](logs/anchors-review.json) · [任务审计](logs/audit.json)

该方式值得用于构图优先的队形测试，见 [R06](../2026-12-14-curve-scale/README.md)。本轮只有一条道路，不能推断跨环境稳定性。若能增加中间时刻约束或替换为写实端点，再测时序与材质。
