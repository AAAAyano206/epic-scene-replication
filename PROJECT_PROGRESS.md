# 进展账本

**Forge G46 · 四秒实验**　[各轮记录](research/2026-12-23-forge/README.md) · [自动返工与摄影对照](research/2026-12-23-forge/g46-evolve/outputs/paired-0.mp4) · [慢放](research/2026-12-23-forge/g46-evolve/outputs/paired-0-slow.mp4)　两次自动改写均被否决。摄影分支出现重复车尾，未通过，仍保持四秒。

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

## Forge G47 · 身份/结构引导（2026-12-23 深夜）

**问题**：冻结电影质感，只验四秒 96 帧中同一警车与同一金库从侧挤、翻滚到倒扣滑行的唯一实例与正确前后遮挡。**结果：g001–g007 全部否决（g007 时间对齐对照亦等价失败，policy v8，预算 2/2 用完），尚无通过轮次；同类 LRAG/参考潜空间锚点停止，重开条件见身份实验 README。**

| 轮次 | 改变 | 实测/审片 | 决定 |
|---|---|---|---|
| [bare](research/2026-12-23-identity/bare/outputs/bare-3-sheet.jpg) | 零更新 H3 对照 | 单车单场景但双手轮、时序晚、亮斑；vs ref MAE 48.75/51.45/58.45 | 仅对照 |
| g001 / g002 | IECG 原型对比 / 强度消融 | 增益 0.03–0.15 px；画面近 bare，双手轮 | 否决 / 仅消融 |
| g003 | LRAG 逐格参考特征余弦锚点 | 增益 1.54/1.55/1.71 px；[F54 双手轮](research/2026-12-23-identity/g003/outputs/g003-3-f54.jpg)、[F84 亮斑](research/2026-12-23-identity/g003/outputs/g003-5-f81.jpg) | 否决；policy v4 |
| g004 | LSRA 直接拉潜变量 | 增益 7.68/9.04/9.70 px 但[双车双金库/重影](research/2026-12-23-identity/g004/outputs/g004-5-sheet.jpg) | 否决；v5 退役 LSRA，像素增益不能压过审片 |
| g005 | LSMA 潜空间 MSE 损失项 | 增益 1.50/1.64/1.68 px，与 g003 失败键相同、逐粒差 ≤0.081 px | 等价失败；v6 冻结潜空间参考距离锚点族，要求换控制时刻表 |
| g006 | 诊断：参考行 latent 索引 `t→min(t+12,31)`（不得写作“12 帧/0.5 s”；因果父代 g003） | gain 1.424/1.517/1.705 px；[双手轮](research/2026-12-23-identity/g006/outputs/g006-3-f56.jpg)、[亮斑](research/2026-12-23-identity/g006/outputs/g006-5-f84.jpg) | REJECTED；v7 等价失败，原算法/sha 保留并更正 [README](research/2026-12-23-identity/g006/README.md) |
| g007 | Chunk-17 LRAG 时间对齐对照：每 17 源帧→5 latent tokens，局部锚点取下一个 encoder chunk 的同位置 token（末端 29→31→30 回退，影响未知） | gain 1.340/1.473/1.738 px；橙光 16/389/250 px；[双手轮](research/2026-12-23-identity/g007/outputs/g007-3-f56.jpg)、[亮斑](research/2026-12-23-identity/g007/outputs/g007-5-f84.jpg) | REJECTED；与 g006/g003 等价失败，policy v8，预算 2/2 耗尽；停止 LRAG 续调；[README](research/2026-12-23-identity/g007/README.md) |

- **可重复执行**：`research/2026-12-23-identity/controller/bounded_loop.py` 非驻留有界入口（状态持久化、幂等 tick、2 轮/0.5 h；g006/g007 实际经入口启动），现校验 SSH rc + LAUNCHED 标记 + 远端 receipt/sampled 才标成功；失败/未知存 `launch_unknown` 且不自动重提。代理仍需编写候选与逐粒目检，入口不冒充全自动。`policy.json` v8、28 项测试通过。
- **交付**：[每轮原速/4× 慢放三列 + 全轮次同种子三列](research/2026-12-23-identity/media/README.md)；详情见 [identity 总索引](research/2026-12-23-identity/README.md)、[g005](research/2026-12-23-identity/g005/README.md)、[g006](research/2026-12-23-identity/g006/README.md)、[g007](research/2026-12-23-identity/g007/README.md)。所有验收门保持原样；未做跨模板/留出验证，审片均为代理目检而非人工验收。

## Rebar 三轮

| 公开提交 | 关键变化 | 结论 |
|---|---|---|
| [4cfbb72](https://github.com/AAAAyano206/epic-scene-replication/commit/4cfbb72dadf7c62f94662fbf6bb4cfcfe149972f) | [车门和内衬](research/2026-12-23-rebar/README.md) | 旧伤子集 3,839 个顶点连续 396 次采样不再变化。 |
| [a634381](https://github.com/AAAAyano206/epic-scene-replication/commit/a634381282f6ba55f9daac2422d260e13cf39b27) | [H3 配对重绘](research/2026-12-23-rebar/neural.md) | 警车外轮廓误差 7.165 → 3.000 像素。两版都在 F24 画出错误火光。 |
| [7e69625](https://github.com/AAAAyano206/epic-scene-replication/commit/7e69625dd8aa13657c42c52622022bf5a3eeb752) | [部件直接成像](research/2026-12-23-rebar/physical.md) | 接触火星改善，倒扣滑行保留 18.23 米。残余退让约 292 毫米，翻滚重量与实拍感未通过。 |

## 仓库整理

本次只整理资料和复现入口，没有新生成或修改影片。删除 317 个已替换的输入、未完成的缓存、临时调试文件、自动备份和空文件。保留 76 个实验入口、全部 1,650 个 MP4、素材署名和历史失败对照。旧版[完整逐轮账本](https://github.com/AAAAyano206/epic-scene-replication/blob/7e69625dd8aa13657c42c52622022bf5a3eeb752/PROJECT_PROGRESS.md)和[放映目录](https://github.com/AAAAyano206/epic-scene-replication/blob/7e69625dd8aa13657c42c52622022bf5a3eeb752/README.md)按提交保留。新增记录只写日期、实验链接、改变决定的证据和下一步，不再向三处首页复制同一份放映单。
- **成本归纳**：提交尝试 **27 次**（含 g001 首轮 3 次技术失败），24 条 4 秒/96 帧审片素材，**合格 0 秒**；约 721 s 为 g001 三粒计算耗时而非产出时长；**实付未知**（无计费回执，待核实）。
