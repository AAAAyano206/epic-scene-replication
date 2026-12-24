# G50 第二代方法报告（预注册于首个 G2 采样前：2026-12-24 11:35 UTC+8 / 03:35 UTC）

状态：**方法已冻结，尚无 G2 采样。** 本文件先记 G1 已完成样本硬失败、一手源码依据、G2 唯一接口变更和固定预测；实际成片/审片结果在完成后另节追加，不回改下面的门槛。总预注册仍是 `README.md` v2；验收、种子、机位、首尾、词、步数、模型权重、机器映射、四秒/96帧全部不变。

## 1. 触发换代的 G1 实测失败（不是猜测）

已取回的解码成片（1344×768、107帧、h264/aac；公开评测用前96帧裁1344×624）：
- `g1-correct-s1`（B/gpu2）：独立尾灯自动追踪 high、顺时针 +184.3°；α=F44 约+90°、F66约+144°、F87 才到+180°。F47–56 只在约±102–117°的侧倾/侧滑，中晚段没有要求的“F47–56倒扣承重、F56–84倒扣长滑”。F0–56 肉眼可见金库放大/位移、额外浅色护栏与车底/侧身挤在一起，时序和物理相位均不合。
- `g1-correct-s2`（B/gpu0）：自动 high、顺时针 +175.0°；α=F24 +32°、F40 +66°、F48 +79°、F56 +92°、F72 +135°、F84 +173°。到 F84 才近倒扣，F47–56 仍侧躺，晚于 F56 硬限。见 `.runtime/g50/review_frames/g1-correct-s2_A.jpg`、`_B.jpg`。
- `g1-correct-s3`（B/gpu1）：自动追踪在 F39 后因尾灯重叠/漏检 coverage 0.417 而 conservatively uncertain，**不把低置信自动结果当方向成功**；独立原帧可见它在前段就加速翻、金库显著放大、车身/尾灯/侧牌有重复融合，仍需协调端盲评。G1 三 seed 全过才成立；s1、s2 两个正确臂已独立硬失败（结构时序/外观），所以 G1 整体不可能 YES，更不是改阈值能救。
- `g1-reversed-s2`：自动 high、逆时针 −191.8°（α F24 −15°、F48 −76°、F54 −91°、F84 −197°），与 correct-s2 同源但反号，说明**原生多图 Ref2VA 至少在这对高置信样本上确实能读入方向差**；其倒扣同样晚（约F82），物理时序仍失败。`g1-reversed-s3` 自动 coverage 0.531<0.60 uncertain，不据此计成功。完整三臂含 zero、seed1的最终结果见后续代报告/协调盲评。

**绑定失败机理（可证伪假设）**：G1 的六张 3D 参考是普通 `role=reference,type=image`，H3 `task_profiles.py` 对它们没有 `frame_index` 时间绑定，只按视觉 token 拼接；它们只告诉模型“存在哪些新表面及顺序提示”，没告诉模型这些姿态在 0–4s 的哪一帧发生。G1 s1/s2 把从侧面到倒扣的变化摊到近整条四秒（约F84–87才180°），而原渲染参考约F10–13就基本倒扣。若此因成立，给模型**原生、逐帧、同机位、同时间轴的参考视频**应比六张静态图更接近原动作时间曲线；反之若原生视频仍不能保摄影外观/时序，则说明此接口不适合，负结果照实记，不换阈值、不扩片、不增第三代。

## 2. 一手源码依据（只读上游，未改模型代码/权重）

上游路径 `/mnt/sfs_turbo/export/minimax-h3/sglang/python/sglang/multimodal_gen/runtime/pipelines_core/stages/model_specific_stages/minimax_h3/`，在 B 运行环境只读检查：
- `task_profiles.py`：Ref2VA 条件规则同时允许 `role=reference, type=image`（`image.reference_preserve`）、`role=reference, type=video`（`video.reference_preserve`，`visual_tokenizer_encode=True`，有 `audio_tokenizer_encode=True` 规则）；明确注释 ref2va video uses a subject image plus a reference video。`role=keyframe`仅首尾锚定，不改语义。
- `request_validation.py`：condition 只接受 `type,uri,role,(frame_index,)start_time_seconds`；视频参考不授予 `frame_index`，时间是视频自身逐帧。
- `stages/visual_encoding.py`：`_encode_reference_video` 从共享的逐帧变换后参考视频编码，`video.reference_preserve` 与 `video_audio.reference_preserve` 同路；另有实际 `MiniMaxH3VisualEncodingStage` 服务日志。
- 仓内上游 `generate_video.py` 的 CLI 只构造图片参考，因此本项目在**客户端协议层**新增可选 `--video-reference`，发送 H3 已支持的 `{"type":"video","uri":fileURI,"role":"reference"}`；不改服务器。G1 的 `h3_client.py`/`run50.sh` 保留作 G1；G2 用 `h3/h3_client_video.py`、`h3/run50-g2.sh`，新请求 schema `g50-g2-take-request-v1`。

## 3. G2 唯一算法/接口变化（v2.0.0）

**名称：native-ref2va-temporal-video-reference-v2.0.0**（同一 `ref2va` 任务、同一 fl2va+ref2va served profile、同一 B 三个 worker；零控仍走 Ref2VA）。

相对 G1 **只替换参考结构条件接口**：六张无时间索引的 support JPG → **一条原生 96帧/24fps/4.000s/H.264/yuv420p/1344×624 的参考视频**（`role=reference,type=video`）。所有臂共同保留同样的一张 hero 外观参考图（`type=image,role=reference`）、同一首帧 keyframe F0 hero、尾帧 keyframe end；提示词全文 `inputs/timing.txt`、14步、flow_shift3.8、audio_flow_shift3.0、秒数4、quality exact、1344×768×107目标及种子 9653171/2/3 全部不动。没有调 guidance/weight/系数，没有把参考RGB粘贴进成片，没有 DiT 内部注入。

| 臂 | image reference（全臂同） | video reference（唯一变量） | 目的 |
| --- | --- | --- | --- |
| correct | `inputs/hero.png` | `inputs/support-correct/support.mp4`：正向原支持轨迹，96帧逐帧顺时针 | 希望保留 G1 的方向响应并补上真实时间轴/接触相位 |
| reversed | 同上 | `inputs/support-reversed/support.mp4`：仅局部 y 轴滚转取反，非镜像，96帧逆时针 | 同接口反事实，检验方向随视频参考反号；仅诊断 |
| zero | 同上 | `inputs/support-zero-video/support-zero.mp4`：hero裁剪行72:696后静止重复96帧 | 同视频接口、无新表面/方向；排除接口本身/噪声 |

参考视频哈希（已入成片绑定表）：
- correct `28a3ede420ec5a4cdb5f40d98b21b138823d8244bd7585abe0dfb60cd23ce101`
- reversed `adda6c42cd1859f2321ac2ec1d367c40b0d85a9c7fdbd55942b49ab4518b2a10`
- zero `97590310989c4fe15ad909feb55a131669688668e58edee239f29e2932946586`
（correct/reversed 来自 `tools/support_views.py` 原物理轨迹渲染；zero 由 `ffmpeg -loop1 -framerate24 -i hero.png -vf crop=1344:624:0:72,format=yuv420p -frames:v96 -c:v libx264 -crf12 -an` 生成。前二者及zero均为视频流无音轨；源 `support_views.json` 只读取哈希/元数据，不从标签推断成片结果。目标4.458333s/107f 与参考4.0s/96f 的差异公开记录，不声称逐帧对齐或时间戳注入模型内部。）

## 4. 执行与停止条件（沿用 v2）

- G1 九条全跑完/归档后；G2 同 fixed seeds 9653171(B/gpu2/port57530)、9653172(B/gpu0/57510)、9653173(B/gpu1/57520) 三条各三臂全实跑，`g2-{arm}-s{1..3}`；同 seed 同机同卡，先 active 健康收片验证原生video请求确实被服务接收/编码，再多路并行；失败不重复提交、不回滚已冻结成片。
- 决策仍按 `README.md` v2：3/3 seed 全部门+方向+外观 pass 才 YES；结构四字段含 F36–44首触/F42–46弹起/F47–56倒扣/F56–84长滑；低置信unknown不算过。G2 即使仍失败也不改标准、不换seed、不延长、不增G3；公开全部成片/失败证据/实际耗时与负结论。G1/G2分别绑定哈希并分别盲评；本执行者不写协调端 `director-g*.md`、不把模型自评当人工签字。
