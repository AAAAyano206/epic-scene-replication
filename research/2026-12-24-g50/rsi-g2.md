# G50-G2 RSI 实际修订记录（研究与工程变更日志，不是模型自我进化）

RSI 指研究流程/实现的复盘改进，不是权重训练或参数自动演化。下面只记本次会话真实看到、真实改文件/命令的事项；预注册硬门槛、种子、机位、模型权重和词没有被放宽或更换。

| 时点（UTC+8） | 触发证据 | 实际修订 | 复核 |
| --- | --- | --- | --- |
| 11:35，G1只收到前几条、协调端尚未返回 G1 盲评 | 执行会话肉眼/私有自动量角发现 G1 正确组 s1/s2 有顺时针信号但倒扣很晚、零控 s1/s2 也有自发翻转，画面预演感/结构不稳；静态六图只是有序多图条件 | 由执行代理（不是控制器自动产策略）预注册 G2：把六张无显式帧号的静态支持图换成**一条原生 96帧/24fps/4.000s H.264 支持视频** `type=video,role=reference`，保留同 hero 图、F0/末尾关键帧、同任务/词/步数/shift/种子/卡/门槛；correct/reversed 只取反支持物理滚转符号，zero 是 hero 裁切 `[72:696]` 静帧重复96帧。新增 `h3/h3_client_video.py`、`h3/run50-g2.sh`；不是权重训练 | [g2-method-report.md](g2-method-report.md) sha256 `6a70f42c63853c5d3a90f12a0e2914baeb7c59a4ccf26eea77b97e36c1015ab2`（建时冻结）；controller plan `e396b827…`；G2 首提交11:45:46；G1 协调签收11:46:44，晚于 G2 方案与首批提交，故不宣称等完整 G1 盲评才产生 |
| 11:35–12:20 实际运行 | 需确认不是只把视频写进命令行却被忽略 | 9条全部通过同一 固定运行机三个固定卡位串行队列实际提交；逐条私有 request manifest/回执/时钟+公开脱敏请求摘要留证；服务 stdout 显示9次 `MiniMaxH3VisualEncodingStage finished` 22.13–22.88s（原生视频参考确实进入视觉编码，不等于控制成功）。9条 exit code 0、无重提、无重试；墙钟666–685s/条，总窗口11:45:46–12:20:27=34分41秒。与G1交换参考类型同时改变帧数/token密度/视觉采样，不是只动一个无副作用开关；只把标签写成方法名义变量，不能当等token控制 | `evidence/g2/requests-summary.json`（sha绑定请求manifest、去URL/主机路径）、`evidence/media.json`、originals私有哈希；`report-g2.md`局限 |
| 12:14–12:20 收完9条并构建交付 | 私有原始1344×768/107帧带AAC，而公开正片应静音96帧 | 用既有 `make_silent_raw.py` 流拷贝 `-an` 保留源视频流；`prepare_media.py` 裁成1344×624/96f24/4.000s静音，并生成精确384帧慢4x；原私有hash/公开原速hash/视频流hash分别核验；`blind_prepare.py --gen g2` 生成随机 g2-v01..09 盲集与MANIFEST；盲评前状态不写臂结论 | 18条G2公开四类媒体（takes,media slow4x,review grids生成中）；evidence/g2/originals.json私有；ready-g2 MANIFEST plan_sha 原私有e396…（公开脱敏版1adf21cb…） map_sha de1354… |
| 12:21–12:23 协调端要求控制器可复跑 | 先前 G50 只有计划/决定JSON，不能称为实际控制器程序 | 新写 `controller/loop.py`（操作模式复用G49：冻结计划、媒体哈希、未知不判过、只允许一次假设复验），真实解码 G1/G2 各9条 `media/*-96.mp4`，校验96帧/24fps/哈希/慢放/原片，读取导演逐条转录表与自动量测；产出 `controller/g{1,2}-decision.json` 与 `evidence/g{1,2}/controller-round.json`。明确标注为**事后回放/决策审计器，不产生G2策略**；不是提交器，不能重跑生成。`--selftest` 6组反例（反向冒充正向、低置信/unknown、哈希/缺审/重复、zero混杂、只许一次复验、反向诊断与晚橙光）全过 | `controller/loop.py --selftest`、`controller/run.sh g1 g2`；decision字段不是成功宣判；控制器G1机械判 `ALLOW_ONE_REVALIDATION`，G2最终见决策输出/报告 |
| 12:20– 收尾发布 | 协调端要求公开可复跑脚本不依赖私有路径/凭据；早期G50方法稿有运行路径、端口等元数据 | 保留冻结私有证据哈希映射，公开稿脱敏；不把连接脚本/服务日志原文件/端口/私有绝对路径/凭证发布；G1 的 38 个 MP4 保持 Git LFS 指针，G2 的 35 个 MP4 用本目录 .gitattributes 切为普通 Git，显式逐条加入并核对 blob 大小/SHA-256 与远端内容 | `sanitize_check.py`、发布审计、远端下载hash；见report-g2发布记录 |

**没有做的事**：没有修改任何验收阈值/四结构字段、没有借G2结果修改预注册、没有改种子或机位、没有训练/替换模型权重、没有把原生视频路径接单等同为控制成立、没有把自动量角替代协调盲评、没有在G1结果后声称控制器早已自动生成G2。G2是否成立以协调端签收及最终校验为准；失败/混杂照样保留。

## 收尾实测（2026-12-24 12:24 UTC+8，补记，不改前面冻结方案）

- 协调盲评最终：9条全 fail，完整联合门0/3对、0/9条；三条 correct皆高置信顺时针、三条 reversed皆高置信逆时针，故仅**方向响应3/3对**可单独标示，不能称全门成功。零控三条视觉上全失败且方向不可靠（v02多次滚转、v03金库越顶/转侧机位、v06多手轮/机位跳），不提供干净静态基线。G2报告表逐条保留原始发现及unknown，不把unknown变pass。
- 控制器实际跑通 `sh controller/run.sh g1 g2`（之前误把run.sh当python3执行的错误已纠正），g1 decision ALLOW_ONE_REVALIDATION；g2 decision STOP_TWO_GENERATION_SCOPE_EXHAUSTED、control_claim_supported=false。冻结机测橙光 active六条False、zero-s2/s3 True；导演肉眼见active F54–67橙光/异常门/闪光，单独作为外观/异常观察，绝不以机测False抹掉。控制器是代理写的事后审计器，非策略作者，不改变结论。
- G2公开媒体已构建：18条原速/慢放；review/八条并排对照/九格原速+慢4×；脱敏请求摘要、director原文、盲绑定、转录表、两次自动证据、控制器源码与自测均公开。HTML/绝对路径与媒体托管（G1 LFS、G2 普通 Git）在提交与远端审计中核验。
- 发布前审计（12:27–12:30）发现内部运行机标签/卡号/端口/上游绝对路径出现在公开计划、初始文档与客户端默认值；已中性化这些运维元数据（保留原文私有副本，不改冻结参数或结论），同步计划sha并重跑controller；原冻结版→公开脱敏版哈希对照在 evidence/publication-redaction.json。客户端移除固定端口默认值，`--url` 改必填，不影响已实跑的命令记录。
- 发布补记：G1 的 38 个 MP4 继续以 Git LFS 分发（旧指针不变）；G2 新增 35 个 MP4 以普通 Git 二进制提交并随公开 main 分发（见本目录 .gitattributes），逐条核对 blob 大小与 SHA-256，未改动 G1/全局属性、未删减或降质。
