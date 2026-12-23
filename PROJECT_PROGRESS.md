# 进展账本

**Forge G25 · 四秒实验**　[各轮记录](research/2026-12-23-forge/README.md) · [世界模型重复对照](research/2026-12-23-forge/g25-world/outputs/sampling-vs-force.mp4) · [慢放](research/2026-12-23-forge/g25-world/outputs/sampling-vs-force-slow.mp4)　无损输入将首差从第 19 帧推迟到第 50 帧，原始返回第 29 帧已分叉，未过。

**2026-12-23 · 当前停在四秒联合验收。** [看主镜](research/2026-12-23-rebar/outputs/support.mp4) · [技术总结](docs/07-阶段总结与技术实现.md) · [后续实验](docs/08-后续研究方向.md) · [逐项记录](research/README.md)

## 保留下来的决定

| 阶段 | 证据 | 决定及原因 |
|---|---|---|
| 12 月 14 日，生成可控性 | [黑车出画](research/2026-12-14-vehicle-framing/README.md) · [跨路况](research/2026-12-14-vehicle-transfer/README.md) · [车队规模](research/2026-12-14-curve-scale/README.md) | 固定主体身份与运动方向。单镜头成功不能证明换模板仍能工作。 |
| 12 月 14–15 日，车轮复核 | [撤回早期运动判断](research/2026-12-15-wheel-review/README.md) · [侧跟](research/2026-12-15-tracking/README.md) | 单查重复帧会漏掉轮子不转。核对轮辐、卡钳、轮心、轮胎接地与悬挂。 |
| 12 月 15–17 日，五分钟叙事 | [驾驶位](research/2026-12-15-cockpit/README.md) · [第六版审片](research/2026-12-16-directors-cut/README.md) · [第十六版](research/2026-12-17-slipstream/README.md) | 保存车序、道具、座位、驾驶侧与车损状态。对白不能替代观众应当看见的动作。 |
| 12 月 17–18 日，双车拖库 | [Crosshaul](research/2026-12-17-crosshaul/README.md) · [Switchyard](research/2026-12-17-switchyard/README.md) · [Atlas](research/2026-12-18-atlas/README.md) | 保留摄影质感和统一时间轴两把尺子，要求同一镜头同时满足两者。 |
| 12 月 21 日，收缩实验 | [四组对照](research/2026-12-21-fourway/README.md) · [左门](research/2026-12-21-ratchet/README.md) | 锁定四秒。旧伤随车刚体移动，不能随翻滚角度持续增长。 |
| 12 月 22 日，生成约束 | [Cosmos](research/2026-12-22-cosmos/README.md) · [Light](research/2026-12-22-negative/README.md) · [G0–3](research/2026-12-22-rsi/README.md) · [G4–15](research/2026-12-22-foundry/README.md) | 深度更利于保持大动作。保留 G10 的相位改进。尚无跨场景持续自我改进证据。 |
| 12 月 22–23 日，落顶与滑行 | [Stanchion](research/2026-12-22-stanchion/README.md) · [Coast](research/2026-12-23-coast/README.md) · [Fulcrum](research/2026-12-23-fulcrum/finish.md) · [Spindle](research/2026-12-23-spindle/free.md) | 分离旧伤与新伤，取消翻转辅助，保留无路缘反事实。局部补绘不能证明结构稳定。 |

## Rebar 三轮

| 公开提交 | 关键变化 | 结论 |
|---|---|---|
| [4cfbb72](https://github.com/AAAAyano206/epic-scene-replication/commit/4cfbb72dadf7c62f94662fbf6bb4cfcfe149972f) | [车门和内衬](research/2026-12-23-rebar/README.md) | 旧伤子集 3,839 个顶点连续 396 次采样不再变化。 |
| [a634381](https://github.com/AAAAyano206/epic-scene-replication/commit/a634381282f6ba55f9daac2422d260e13cf39b27) | [H3 配对重绘](research/2026-12-23-rebar/neural.md) | 警车外轮廓误差 7.165 → 3.000 像素。两版都在 F24 画出错误火光。 |
| [7e69625](https://github.com/AAAAyano206/epic-scene-replication/commit/7e69625dd8aa13657c42c52622022bf5a3eeb752) | [部件直接成像](research/2026-12-23-rebar/physical.md) | 接触火星改善，倒扣滑行保留 18.23 米。残余退让约 292 毫米，翻滚重量与实拍感未通过。 |

## 仓库整理

本次只整理资料和复现入口，没有新生成或修改影片。删除 317 个已替换的输入、未完成的缓存、临时调试文件、自动备份和空文件。保留 76 个实验入口、全部 1,650 个 MP4、素材署名和历史失败对照。旧版[完整逐轮账本](https://github.com/AAAAyano206/epic-scene-replication/blob/7e69625dd8aa13657c42c52622022bf5a3eeb752/PROJECT_PROGRESS.md)和[放映目录](https://github.com/AAAAyano206/epic-scene-replication/blob/7e69625dd8aa13657c42c52622022bf5a3eeb752/README.md)按提交保留。新增记录只写日期、实验链接、改变决定的证据和下一步，不再向三处首页复制同一份放映单。
