# R01b · 黑车能否全程留在画内

**问题**　六秒正面跟拍中，黑车能否从左后方超过红车，同时在 144 帧内都不被画框裁切？

**能。[播放修复版](outputs/front-one.mp4) · [查看 15 个时刻](shots/front-one.jpg) · [查看最靠左的一帧](shots/front-one-129.jpg)**

原版 [C](../2026-12-14-h3-vehicle-baseline/outputs/c-26121403-6s.mp4) 有 **94 帧**触发左侧 12 像素预警，改成正面远景并让摄像车逐渐拉开后，选中片的预警为 **0 帧**。黑车左侧最窄检测余量 **118.27 像素**，约占画宽 8.8%。修复版由 H3 重新生成，车型细节、山路和光线随之改变。没有对原视频补边、裁切或拼接。代价是黑车从明显冲到前景变成了小幅领先。

![从上至下为旧版 C、同一对首尾帧改词、正面远景重拍](shots/compare.jpg)

三行依次为旧 C、保留 C 首尾帧重写调度、选中片。每列为 0、2、4、5.958 秒。中间两列最能看出左侧留白。完整的[预案](plan.md)、[执行审计](logs/audit.json)与[文件清单](../../assets/manifest.md)均可复核。

## 只改尾帧和改变机位有什么差别

开发素材为 [R01 文字生成 A3](../2026-12-14-h3-vehicle-baseline/outputs/26121403.mp4)，时长 6 秒，1344 × 768，24 帧/秒。第 0、99、100 帧对应 0、4.125、4.167 秒。参考原片为自主生成的版本，未使用电影。第一批比较更换尾帧、重写首尾帧调度、只用文字写宽景。第一批失败后，第二批把车头朝向和大远景放在开头，摄影车目标从与车队保持距离改为稍快驶离，银车目标从跟随改为与红车并排。三种改变一起发生，无法把改善全部归因于某一个词。

| 样片与抽帧 | 提示词全文及输入 | 种子 | 工作流秒 | 左侧预警帧数 | 判定 |
| --- | --- | ---: | ---: | ---: | --- |
| [旧 C](../2026-12-14-h3-vehicle-baseline/shots/c-26121403-6s.jpg) | [上轮调度](../2026-12-14-h3-vehicle-baseline/prompts/hold-three.txt)，A3 第 0、99 帧 | 26121403 | 上轮已计 | [94](logs/baseline-visibility.json) | 反超明确，越过左边界 |
| [换尾帧](outputs/tail-6s.mp4) · [图](shots/tail.jpg) | [tail](prompts/tail.txt)，A3 第 0、100 帧 | 26121403 | 196.790 | [78](logs/tail-visibility.json) | 中段和后段仍裁切 |
| [换调度](outputs/camera-6s.mp4) · [图](shots/camera.jpg) | [camera](prompts/camera.txt)，A3 第 0、99 帧 | 26121403 | 197.791 | [78](logs/camera-visibility.json) | 末帧有余量，中段仍裁切 |
| [宽景](outputs/sunset.mp4) · [图](shots/sunset.jpg) | [sunset](prompts/sunset.txt)，无图 | 26121403 | 176.363 | [75](logs/sunset-visibility.json) | 拍到车尾，开场已裁切 |
| [正面 3](outputs/front.mp4) · [图](shots/front.jpg) | [front](prompts/front.txt)，无图 | 26121403 | 173.312 | [1](logs/front-visibility.json) | 道路误检，黑车在画内，末段接近并排，超越证据不足 |
| [正面 2](outputs/front-two.mp4) · [图](shots/front-two.jpg) | [front-two](prompts/front-two.txt)，无图 | 26121402 | 178.008 | [0](logs/front-two-visibility.json) | 小幅反超，末段银车同时赶上，开头黑红镜缘较近 |
| [正面 1](outputs/front-one.mp4) · [图](shots/front-one.jpg) | [front-one](prompts/front-one.txt)，无图 | 26121401 | 177.146 | [0](logs/front-one-visibility.json) | **选用**。黑车在末段略领先另外两车，三车轮廓分离 |

## 如何判断

- 对 6 个新样本及旧 C 的展示版本逐帧解码。用 [YOLOX-S 检查器](../../skills/_shared/vehicle-visibility/SKILL.md)筛查左侧车辆，OpenCV 5.1.0，置信度 0.18，跨类别去重阈值 0.5。预警为左侧框边小于等于 12 像素，含预测越界。旧 C 的 87 帧贴边和 7 帧疑似越界分布于 1.875 至 5.750 秒之间。预警并不等于被裁切的准确帧数。[正面 3 第 130 帧](shots/front-130.jpg)的路面被误判为宽 1292 像素的车，查看原帧可排除。
- 正面远景的三个种子均保持黑车在画内，2/3 看得出反超。选中片连续缩图与最窄边距原帧中，黑、红、银 3/3 可辨，三框检出 144/144，左右均留一成的帧有 134/144。左车和中车检测框下沿的纵坐标差，以每半秒中位数计，从 −62 变到 +13 像素，4.5 至 5 秒附近由负转正。接地点、车道和相对位置支持小幅领先，无法由单目画面证明领先半个车身。没有严格命中第 3 秒并排。
- 未发现明显穿模、身份互换或非预期切镜。场景变化分数阈值 8，6 条切点候选均为 0。车牌、标识和精确车种未鉴定，人物数量和串脸不适用。选中片音频峰值 −9.4 dB，未评价每个音效与换挡的同步。

## 参数与复跑

GPT-6.3-Astra 写分镜并复核画面，MiniMax H3 在 ModelArts 上生成。实际权重为 `minimax_h3_fl2va_int8_convrot.safetensors`，低秩适配（Low-Rank Adaptation，LoRA）为 `minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors`。原生画布 1344 × 768，实际 7:4，请求 16:9。8 步，beta 调度，降噪和适配强度均为 1，无单独负向词，无三维场景或渲染器。每条 6 秒，24 帧/秒，H.264 视频及 32 kHz 双声道 AAC。两条端点原件 158 帧，均匀保留含两端的 144 帧，音频同步调整。文字片使用 144 帧原件。完整工作流、时间戳与模型配置见每条同名 [JSON 回执](logs/)。

在[执行说明](../../skills/vehicle-chase-h3/SKILL.md)中使用场景 `sunset`，镜头模板 `front`，种子 26121401 可复跑选中方案。具体输入以表内提示词快照和请求文件为准。对同一原始 A3 取帧时，可使用 `pair.py` 指定 0 和 100，旧第 99 帧见[素材清单](../../assets/manifest.md)。同一模型在不同部署中的结果可能不同。

2026-12-14 14:00:32 至 14:10:27。H3 **6 次请求、6 条返回、0 次技术失败或重复提交、4 条未通过综合标准**。36 秒请求，累计执行 1099.410 秒，按每作业两张神经网络处理器（Neural Processing Unit，NPU）计约 0.611 卡时。

## 接下来何时重跑

远景能解决这个开发样片的边界问题，未保留原片的车型细节和近景冲击力。只在需要锁定同一车型、精确并排时间或更大领先幅度，并有中间轨迹约束可比较时重开。更换道路与灯光后的独立结果见 [R02](../2026-12-14-vehicle-transfer/README.md)。
