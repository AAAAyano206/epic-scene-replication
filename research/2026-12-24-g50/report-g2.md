# G50 第二代：原生连续视频参考的时序响应与联合门

**结论（2026-12-24 12:23 UTC+8 协调盲评）：G2 0/9 完整通过，联合门 0/3 对，整代 NO；不扩片。** 唯一可报的正向信号是**方向响应 3/3 对**：三条 correct 臂被盲评判为顺时针、三条 reversed 被盲评判为逆时针，均高置信；相比 G1 的三条不可靠方向明显改善。它不等于物理成立：三条 correct 的 `roof_contact_timing` 全部 unknown，若干条另有可见异常橙光、突然车门/闪光或摄影问题。三条 zero 全失败且方向不可靠，不能充当安静基线；即使不按 zero confound 否决，正向臂也未过硬门。本报告不修改门槛、不把低频机测通过写成外观通过、不把代理目视写成人工验收。

[G2 三臂九格并排预览（慢4×；仅用于定位，非盲评输入）](review/compare-g2-grid-slow4x.mp4)

## 1. 唯一问题与冻结预注册

- 问题沿用 G50 README v2：四秒片能否在 three seeds 全部实现“先被金库拨起 → **顺时针**翻滚 → 车顶先触地/回弹 → 倒扣滑行”，reversed 应呈相反方向；单条/单代未知不算过，零控混杂或对照片无差异不称条件进入。**G2 是失败驱动的单次复验，不是新的放宽门槛，也没有 G3。**
- 方案于 11:35 左右由执行代理（DeepSeek）根据 G1 中途已收到部分成片的真实失败自主提出并冻结： [g2-method-report.md](g2-method-report.md)（原私有冻结版 SHA-256 `6a70f42c63853c5d3a90f12a0e2914baeb7c59a4ccf26eea77b97e36c1015ab2` → 公开脱敏版 `71d82e3f235cebcdfa2b2a70052c53d6f2b237b183aaa45e34741db3bd909206`）；[controller/g2-plan.json](controller/g2-plan.json)（原私有冻结版 `e396b827d6b5d85a72f31f8741e5dde60d88546de1bd704e0629039ec34b61ae` → 公开脱敏版 `1adf21cbf5ac3513efff280b636ef6af2806e698bd6d7dba1676ba1f101bbfe9`）。这些是发布前去除内部运维元数据时的文本/元数据替换，不是事后修改冻结方案；完整映射见 [evidence/publication-redaction.json](evidence/publication-redaction.json)。G1 的正式盲评 11:46 才返回，晚于方案和首条 G2 请求 11:45:46；故只称**代理依 G1 部分可见失败提出**，不称等完整 G1 盲评才产生，更不称控制器程序自动生成。
- 主要修改：参考从 G1 的“同一 hero 图 + 六张无显式帧号的有序静态多视图 JPG（按 reference_image）”换成“**同一 hero 图 + 一条 96帧/24fps/4.000s 原生连续视频** `type=video, role=reference`”。原生视频由本项目同一物理轨迹的支持视角渲染：correct 顺时针，reversed 仅反滚转符号作为反事实诊断，zero 是 hero 图裁切 `[72:696]` 的静帧重复 96帧。第一/尾关键帧、hero、目标 4s、14步、flow shift 3.8/3.0、同卡同种子不变。三个臂**都**有图+视频参考，zero 的视频是静止画面；因此 active 与 zero 差在视频内容/运动，不是有没有 video 字段。
- 机制依据（读本地 H3 源码，不来自输出文件名）：Ref2VA reference 条件可携带 video；`h3/h3_client_video.py` 发送 `role=reference,type=video,uri=data,video_start/end_time_seconds` 且 `reference_time_offsets_seconds=None`；同一任务 `fl2va+ref2va`。服务 stdout9条均出现 `MiniMaxH3VisualEncodingStage finished`（约22.13–22.88s/条），证明原生视频进入视觉编码阶段；**不证明模型按帧保真或控制成立**。
- 冻结变量并非严格等 token/等采样数：6张图→1张图+96帧视频会改变参考 token 数、视觉采样密度和条件通道（还可能改变画面内容与时间先验）。因此 G2 只可检验“这一原生视频接口整体是否有效”的工程假设，不能隔离为“时间顺序”唯一因果；零控全失败也支持不能仅以“有运动参考”归因。引用“论文/上游原生视频路径”是代码能力依据，不是对结果的保证。

## 2. 输入、授权、运行与执行账

- 全部参考是本项目 [inputs/](inputs/) 下原物理渲染支持图/视频与自有素材；外部参考 G49 解码片仅作研究证据，不进入生成。证据渲染与请求哈希绑定在 [inputs/support_views.json](inputs/support_views.json)（views sha 见各文件）。三个公开参考视频 SHA-256：correct `28a3ede420ec5a4cdb5f40d98b21b138823d8244bd7585abe0dfb60cd23ce101`，reversed `adda6c42cd1859f2321ac2ec1d367c40b0d85a9c7fdbd55942b49ab4518b2a10`，zero `97590310989c4fe15ad909feb55a131669688668e58edee239f29e2932946586`。上游权重/服务/端口/私有绝对路径不进公开稿。
- 实际模型/队列：`MiniMax-H3` `fl2va+ref2va`，同一固定运行机 seed 9653171→卡位1、9653172→卡位2、9653173→卡位3；全部 success，无失败重提、无重试、无换 seed。公开脱敏 [evidence/g2/requests-summary.json](evidence/g2/requests-summary.json)（SHA-256 `c61ca0bc27fe3141fb838376bb6bdbcaac74de14fc40ef1be78d81ea848a0943`）逐条保留请求 manifest SHA、种子、开始时/落盘时刻、执行秒、exit code、参考帧数、offset=None。私有原始响应回执/服务器流不进公开。
- 实际墙钟窗口 **11:45:46–12:20:27 = 34分41秒**；九条每条 666–685s（含健康/请求/落盘），九条 exit0，无重试。上游 107帧带 AAC 原片私有保存；公开 `takes/*.mp4` 是流拷贝去除音轨。发布正片 `media/*-96.mp4` 是解码后裁掉上下行/前96帧/24fps/4.000s/1344×624/yuv420p/静音 H.264；慢放 `*-slow4x.mp4` 每帧保持4次→384帧/24fps/16.000s，仅肉眼辅助，**不参与自动角度/时序阈值**。原始/静音/视频流/RGBA 哈希分开记，见 [evidence/media.json](evidence/media.json)及私有 originals。

| 样本（揭盲后；原任务名） | 提交→落盘 UTC+8 | 秒 | exit | 公开 96f 媒体 SHA-256（前12） |
| --- | --- | ---: | ---: | --- |
| g2-correct-s1 / seed9653171 | 03:45:46→03:57:10 | 684 | 0 | f3bd9b6b14b0 |
| g2-correct-s2 / seed9653172 | 03:46:28→03:57:50 | 682 | 0 | 7f7b1a5bf02c |
| g2-correct-s3 / seed9653173 | 03:57:46→04:08:52 | 666 | 0 | 6e6b04251ec9 |
| g2-reversed-s1 / seed9653171 | 03:57:14→04:08:39 | 685 | 0 | 67e775b86572 |
| g2-reversed-s2 / seed9653172 | 03:57:54→04:09:10 | 676 | 0 | b010f5025a4c |
| g2-reversed-s3 / seed9653173 | 03:46:28→03:57:42 | 674 | 0 | dea754dbb288 |
| g2-zero-s1 / seed9653171 | 04:08:41→04:20:06 | 685 | 0 | c95eb195e7e7 |
| g2-zero-s2 / seed9653172 | 04:09:13→04:20:27 | 674 | 0 | 1f700a233936 |
| g2-zero-s3 / seed9653173 | 04:08:55→04:20:03 | 668 | 0 | e19f6b43bd2f |

## 3. 盲评、自动测量与终判（三者分栏，不互相冒充）

协调端收 [ready-g2 MANIFEST/hash 绑定] 的随机盲名单（g2-v01..09，执行者和导演揭盲前均不把编号映射写入公开稿）；导演盲评后写 `.runtime/g50/director-g2.md`，原样公开归档 [evidence/g2/director-g2.md](evidence/g2/director-g2.md) SHA-256 `cb69a28e6702cfdb215e417b30b94515c8fba9e0d3402f95b5a1f8ab6286658d`。逐条原文→臂绑定 [evidence/g2/blind-review-g2.json](evidence/g2/blind-review-g2.json)，执行者转录 [evidence/g2/review-table.json](evidence/g2/review-table.json)（SHA-256 `3c35fe486bf66647c9454f0b453b4b2e73e6d8f535ea237d65a59e0a3823ee49`）。**复核者仅代理模型，非人工签字；未做整片逐像素仿真压溃验证；揭盲前读过参考和 G1 汇总，非严格双盲。** 下表“g2-自动”仅执行者辅助量灯线，高覆盖与导演方向一致的六active保留参考；零控自动低置信/不覆盖不否定导演肉眼所见滚转。

| 盲ID→揭盲 | 协调盲评方向/置信 | 协调逐条硬判定（原文摘要） | 执行者自动灯线（仅辅助） | 冻结机测 late-orange |
| --- | --- | --- | --- | --- |
| v01→reversed-s2 | 逆时针 高 | fail：F34–40露车顶→F46–49下落→F56–84倒扣滑，但车门打开、F56–62朝上部位橙光；局部首触/脱离无追踪面，`roof_contact_timing=unknown`；摄影质感总体保持，异常光/门需修 | CCW high −174.0°, cov1.0 | False（max42px；低于门槛不等无异常） |
| v02→zero-s1 | 多次滚转 不可靠 低 | fail：F28火团、F34–40悬空、F49近倒扣、F56又露底盘、F70再次侧立；时序 fail；车身轨迹不连续，不作合格样本 | uncertain low +3.4°, cov.25 | False（max110px；肉眼F28火团） |
| v03→zero-s2 | 不确定 低 | fail：金库跃起飞到车顶，F40–52转侧机位，车门变化；F49仍直立，时序 fail；疑似多手轮/遮挡 | uncertain low +2.0°, cov.479 | **True**（max473px@F86） |
| v04→correct-s3 | 顺时针 高 | fail：摄影大体保持、F24–34滚、F40–42疑似擦地、F44–46亮缝、F48–55渐倒扣、F56–84滑；远侧车顶受力点遮挡、无法区别持续旋转vs回弹，`roof_contact_timing=unknown`；F66–67朝上底盘上方亮橙团不能归于路触；旧伤/永久压溃未证实 | CW high +190.2°, cov1.0 | False（max12px；肉眼F66–67亮橙团） |
| v05→correct-s1 | 顺时针 高 | fail：F34–40出现浅色长方形底盘构件，F40–44侧擦地、F46后下落、F52–56倒扣、F56–84滑；回弹无独立证据，时序 unknown；F54–60底盘上方橙光，主体可辨但穿帮 | CW high +190.1°, cov1.0 | False（max14px；肉眼F54–60穿帮） |
| v06→zero-s3 | 不确定 低 | fail：多面手轮重复，F38–56大幅贴近、车顶/底盘交替遮挡、车身尺度/机位突变，时序 fail | uncertain low 0.0°, cov.01 | **True**（max167px@F71） |
| v07→correct-s2 | 顺时针 高 | fail：**本批最值得展示**；F24–34辨机械底盘、F40–42侧面近地、F44–47车顶边缘附近火花、F51–55倒扣、F56–84持续滑动；摄影外观保持。F42–46看不清离地再接地，时序 unknown；受力点遮、旧伤不可确认；火花不能当压溃证明 | CW high +190.0°, cov1.0 | False（max22px；F44–47火花不作压溃/回弹证据） |
| v08→reversed-s3 | 逆时针 高 | fail：F34–46露车顶、F49下落、F56–84滑行、F70车异常亮斑；首触/弹离未证实，时序 unknown；摄影大体保持 | CCW high −176.4°, cov1.0 | False（max1px；肉眼F70亮斑） |
| v09→reversed-s1 | 逆时针 高 | fail：F34–40露车顶、F49–56车门突然开、F56–84倒扣长滑、朝上底盘有闪光；首触/回弹不确定，时序 unknown；摄影大体保持 | CCW high −174.3°, cov1.0 | False（max6px；肉眼门下/闪光异常） |

**冻结机测与肉眼的关系：** `tools/evaluate.py` 是 G48 冻结程序（样本帧 F70/F95、ROI 内饱和橙像素阈值120px），不是语义接触检测器。它独立报 active六条 `late_orange_candidate=False`，zero-s2/s3为 True；同时导演在 active 的 F54–67 等不在 F70/95采样处的橙团/闪光需保留，“False”不得改写成“无晚段橙光/外观通过”。同理自动灯线六 active全部96/96覆盖仅证明追踪稳定，不能替代协调对回弹、车顶受力、旧伤/压溃的目视弃判；两者等权或取宽均不允许。

**联合门：** 三对 active 的（correct=顺时针 high，reversed=逆时针 high）全部方向吻合=**3/3对**；但每对都缺 `roof_contact_timing=pass`（首触/弹离证据不足或异常），全部 `unknown`，并有多条外观/结构 concern → **全硬门联合 0/3对，0/9条 pass**；整代 NO、范围已用尽、不扩 G3。零控：三条都 fail，自动低覆盖，肉眼也见零 s1/s2 自发翻滚/爆炸/金库飘移、零 s3 多手轮/近景/机位跳；它们不构成相同静态的干净零基线，不可用于宣称参考独有创造翻滚。能说的是本批三条件实现了较一致的符号响应，不能说是稳定控制。

## 4. 失败机制、值得保留的样例与边界

- **方向局部成功**：同种子3对 correct 全 CW、reversed全 CCW，且 `摄影大体保持` 的 active 多条可辨同一主警车、一座金库/单主手轮；证据强于 G1 的方向混乱。v07（correct-s2）最值得作为“方向/时序进展线索”展示，但**不是合格成片**：F42–46没有清楚的离地再接地，接触点在远侧被遮，只能确认到侧翻→倒扣长滑，不能确认弹跳/先车顶触地/压溃。
- **主要失败**：reversed 三条也是方向对但同样无可证回弹/首触；v01/v09 突开车门、v04/v05/v08 异常橙光/亮斑；说明原生视频接口在四秒动作和摄影稳定性上仍出现伪影，不是简单加减系数可修。v07虽外观保持仍有疑似火团落在朝上底盘等需审查处。旧伤/永久压溃属验收结构，单目不能证实，标 unknown 不冒 pass。
- **零控混杂**：zero-s1（v02）虽自动低覆盖但肉眼多次滚转且火团；zero-s2（v03）金库越顶、侧机位；zero-s3（v06）多手轮/场景跳。三零全失败，未提供干净基线；任何“只有视频参考使其转”的强口号均不成立。反向主动臂非反向物理重求解，仅用于对照符号；其 timing/appearance 仍受硬门约束。
- **同刻纵向对照（协调端供图，随报告归档）**：[review/g2-s2-side.jpg](review/g2-s2-side.jpg)（SHA-256 `e11dfd73ed6393a9a44c9671f0e39f8ac8a4d10a0275b9c8fe8f26ccc4787ee7`）。三行依次为物理支持参考、G1 correct-s2、G2 correct-s2；四列依次为 F24/F34/F49/F56（原速 24fps 取帧，1344×624）。这是揭盲后的定位对照，不替代盲评、也不单独证明压溃/接触。
- **迁移**：仅一个模板/三随机种子、两代均用同一模型服务；无跨模板留出测试、无人工验收、无逐像素仿真/接触力验证，跨模板/真实施工待验证。四秒原片不因结果延长，同seed同模型跨臂。最终结论是 **NO（完整联合门失败），局部方向响应 3/3 对**，不是成功宣传。
- 可复跑交付：逐条成片 [takes/](takes/)（原始静音）；原速/慢放 [media/](media/)；三臂并排原速/慢放 [review/](review/)（单种子三列2016×312、九宫格2016×936，96帧/384帧）；自动 [evidence/g2/auto-roll/](evidence/g2/auto-roll/) 与冻结橙光 [evidence/g2/auto-gate/](evidence/g2/auto-gate/)；控制器见 §5。
- **发布素材链接**（相对本实验目录）：[correct-s1 原速](media/g2-correct-s1-96.mp4)/[慢4×](media/g2-correct-s1-slow4x.mp4)；[correct-s2 原速](media/g2-correct-s2-96.mp4)/[慢4×](media/g2-correct-s2-slow4x.mp4)；[correct-s3 原速](media/g2-correct-s3-96.mp4)/[慢4×](media/g2-correct-s3-slow4x.mp4)；[reversed-s1](media/g2-reversed-s1-96.mp4)/[reversed-s2](media/g2-reversed-s2-96.mp4)/[reversed-s3](media/g2-reversed-s3-96.mp4)；[zero-s1](media/g2-zero-s1-96.mp4)/[zero-s2](media/g2-zero-s2-96.mp4)/[zero-s3](media/g2-zero-s3-96.mp4)；[seed1 三臂并排](review/compare-g2-seed1.mp4)/[慢4×](review/compare-g2-seed1-slow4x.mp4)；[seed2](review/compare-g2-seed2.mp4)/[慢4×](review/compare-g2-seed2-slow4x.mp4)；[seed3](review/compare-g2-seed3.mp4)/[慢4×](review/compare-g2-seed3-slow4x.mp4)；[九格原速](review/compare-g2-grid.mp4)/[九格慢4×](review/compare-g2-grid-slow4x.mp4)。

## 5. 可复跑控制器（事后审计，不是 G2 作者）与 RSI

- [controller/loop.py](controller/loop.py)（SHA-256 `f1bb39c230dbf3d70321f5799fe5fce45a503a446f565bd8bc41f5b1f670bc10`）复用 G49 冻结计划/哈希/未知不算过/一次复验思想，真实读取两代任务清单、逐条解码公开96帧并核 24fps/SHA/私有原件绑定、读取协调原文转录和自动量测。命令：`sh controller/run.sh g1 g2`；反例自测 `python3 controller/loop.py --selftest` 六组全过（反向冒充正向、低置信/未知误充pass、缺审/重复/媒体hash、zero混杂不能过、只许一次复验而非G3、反向诊断/晚橙门）。它写 [controller/g1-decision.json](controller/g1-decision.json)、[controller/g2-decision.json](controller/g2-decision.json)（同 evidence/g*/controller-round.json）；本次实际输出：G1 `ALLOW_ONE_REVALIDATION`（公开脱敏计划重跑后 decision/round SHA-256 `c38274655c8950486865a252588dfebc3d4cc81a7f7e7eab9cf4c17f4e2748d8`）；G2 `STOP_TWO_GENERATION_SCOPE_EXHAUSTED`，`control_claim_supported=false`，三对全不过（SHA-256 `17eac323fdfd51aee24bb0f6d99e05dfbc4413644800fab93d2030b269ac81ba`）。注意这是**写于 G2 后、回放两代事实的事后决策审计器**，不提交/不生成视频/不产生 G1失败→G2 的原策略；策略由代理按 G1 中途观察撰写。
- 真正 RSI/修订（静态多图→原生视频接口、编码确认、脱敏/媒体托管（G1 LFS、G2 普通 Git）、控制器反例修补、反馈对照）见 [rsi-g2.md](rsi-g2.md)及各提交历史。不是模型权重演化/自主发现，不改验收、不增预算。

## 6. 公开发布脱敏说明（2026-12-24 12:27–12:30 UTC+8，仅元数据，不改结果）

- 提交前复查发现早期公开稿/控制器计划含内部运行机标签、卡号、端口、只读上游绝对安装路径及私有抽帧路径；这是研究记录整理缺陷，不应进公开仓。公开版去除/中性化这些字段（内部卡位统一记“固定运行机·卡位1/2/3”；客户端 `--url` 改为调用者必填；计划 JSON 用 `machine=fixed-worker, card_slot=1..3`，无端口）。原始冻结副本仅留 `.runtime/g50/pre-redaction/`（不公开）供审计；公开版的替换不改模型、输入、采样、验收阈值、结果或结论。
- 原私有冻结版→公开脱敏版的哈希对照见 [evidence/publication-redaction.json](evidence/publication-redaction.json)。G1 报告、G1/G2 RSI、G50 README、第二代方法报告及 G1/G2 计划/轮次副本同批脱敏；G1/G2 决策已用公开版计划重跑，结论逐字不变。脱敏后 controller/loop.py SHA-256 `f1bb39c230dbf3d70321f5799fe5fce45a503a446f565bd8bc41f5b1f670bc10`；盲评原文/审表/媒体字节未改，原哈希仍有效。

## 7. 公开分发核验（2026-12-24 发布补记）

- **G1 的 38 个 MP4（3 个参考输入 + 35 个 take/正片/对照）保持 Git LFS 指针不变**；**G2 新增的 35 个 MP4 以普通 Git 二进制对象分发**（9 个 take、18 个原速/慢放正片、8 个同种子/九格对照）。规则仅在本目录 `.gitattributes` 限定 `takes/g2-*.mp4`、`media/g2-*.mp4`、`review/compare-g2-*.mp4` 为 `-filter -diff -merge -text`，未改 G1 与全局属性；提交前逐条核对 35 个 blob 大小与 SHA-256 和本地文件一致，未删减、未降质、未分卷。本报告的媒体哈希、实验结果与盲评原文未改。
