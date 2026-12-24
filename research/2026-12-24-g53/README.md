# G53 第一代：冻结四秒轨迹的局部因果物理残差注入（G1否决）

**结论：第一代 fail。9/9条真实出片，三独立种子均保持顺时针单次翻滚；但硬控泄漏，协调端视觉盲审未看到可归因局部顶梁响应。注入机制存在不表示学到物理或局部因果成功。**


## 直接观看：G1 全部媒体与并列对比

> 九条均为真实 107 帧原始输出静音流拷贝（1344×768）；`-96` 与 `slow4x` 是 96 帧审片时钟的 4.00 s / 16.00 s 播放辅助，不改生成像素。标签仅叠加在对比片顶部，比较画幅为 2690×682、H.264、无音轨。G1 已判 fail，以下均保留作失败证据，不是展示精选。

| seed | base 原始成片 | driver（norebound 记录） | exp 干预成片 | 原速审片 96f | 4× 慢放 24fps 播放 |
|---|---|---|---|---|---|
| s1 | [base raw](takes/g1-base-s1.mp4) · [96f](media/g1-base-s1-96.mp4) · [slow4x](media/g1-base-s1-slow4x.mp4) | [driver raw](takes/g1-driver-s1.mp4) · [96f](media/g1-driver-s1-96.mp4) · [slow4x](media/g1-driver-s1-slow4x.mp4) | [exp raw](takes/g1-exp-s1.mp4) · [96f](media/g1-exp-s1-96.mp4) · [slow4x](media/g1-exp-s1-slow4x.mp4) | [base](media/g1-base-s1-96.mp4) ↔ [exp](media/g1-exp-s1-96.mp4) | [base](media/g1-base-s1-slow4x.mp4) ↔ [exp](media/g1-exp-s1-slow4x.mp4) |
| s2 | [base raw](takes/g1-base-s2.mp4) · [96f](media/g1-base-s2-96.mp4) · [slow4x](media/g1-base-s2-slow4x.mp4) | [driver raw](takes/g1-driver-s2.mp4) · [96f](media/g1-driver-s2-96.mp4) · [slow4x](media/g1-driver-s2-slow4x.mp4) | [exp raw](takes/g1-exp-s2.mp4) · [96f](media/g1-exp-s2-96.mp4) · [slow4x](media/g1-exp-s2-slow4x.mp4) | [base](media/g1-base-s2-96.mp4) ↔ [exp](media/g1-exp-s2-96.mp4) | [base](media/g1-base-s2-slow4x.mp4) ↔ [exp](media/g1-exp-s2-slow4x.mp4) |
| s3 | [base raw](takes/g1-base-s3.mp4) · [96f](media/g1-base-s3-96.mp4) · [slow4x](media/g1-base-s3-slow4x.mp4) | [driver raw](takes/g1-driver-s3.mp4) · [96f](media/g1-driver-s3-96.mp4) · [slow4x](media/g1-driver-s3-slow4x.mp4) | [exp raw](takes/g1-exp-s3.mp4) · [96f](media/g1-exp-s3-96.mp4) · [slow4x](media/g1-exp-s3-slow4x.mp4) | [base](media/g1-base-s3-96.mp4) ↔ [exp](media/g1-exp-s3-96.mp4) | [base](media/g1-base-s3-slow4x.mp4) ↔ [exp](media/g1-exp-s3-slow4x.mp4) |

**三组带标签并列对比（左 BASELINE record-only；右 INTERVENTION gain-2.0，顶部标注 seed/速度/帧号/时码）：**

| seed | 原速 24fps（左右同刻，4.00 s） | 4× 慢放（16.00 s） |
|---|---|---|
| s1 | [base ↔ exp 原速](compare/g1-seed1-base-vs-exp-original.mp4) | [base ↔ exp 慢放](compare/g1-seed1-base-vs-exp-slow4x.mp4) |
| s2 | [base ↔ exp 原速](compare/g1-seed2-base-vs-exp-original.mp4) | [base ↔ exp 慢放](compare/g1-seed2-base-vs-exp-slow4x.mp4) |
| s3 | [base ↔ exp 原速](compare/g1-seed3-base-vs-exp-original.mp4) | [base ↔ exp 慢放](compare/g1-seed3-base-vs-exp-slow4x.mp4) |

- 全部 33 个公开 MP4（9 原始成片 + 18 审片/慢放 + 6 带标签对比）的字节数与 SHA-256：[g1-publication-media.json](evidence/g1-publication-media.json)。本目录 `.gitattributes` 的 `*.mp4 -diff` 仅禁止文本 diff；影片实际以普通 Git 二进制跟踪（非 LFS），发布时强制 `git add -f`。
- **真实运行代码（不是伪代码或事后重写）：** [v2.1.0 worker](code/g53_steer.py)（sha256 `9ec40cee…d663b7`，与 A/B 实际记录的 `g53-part-causal-token-steer-v2.1.0` 源码逐字节相同；`record/apply` 的 target-row 残差逻辑见源码），[H3 视频请求客户端](code/h3_client_video.py)（sha256 `471b8bc2…bd9`），原始请求参数与三 seed 对照表见 [g1-request.json](inputs/g1-request.json)。
- **冻结提示词：** [timing-rfvw-g2.txt](inputs/timing-rfvw-g2.txt)（sha256 `11bd30ac…7930`），[hero.png](inputs/hero.png)、[end.png](inputs/end.png)；物理参考复用 G51 公开发布的 [rebound support](../2026-12-24-g51/inputs/support-rebound/support.mp4) 和 [norebound support](../2026-12-24-g51/inputs/support-norebound/support.mp4)。14 原生步、flow_shift 3.8、audio_flow_shift 3.0、短边 768、16:9、4 s、seed 9653171/2/3；`record` 为基准/驱动记录、`apply` 为带掩码实验。
- 观看提示：原速审片对应参考 96 帧时钟；生成容器多出的尾部不足 0.5 s 不影响 4 秒对照。对比片只作标签与并排排布，未改臂像素或盲审映射；盲审只看匿名单条。

## 1. 问题、输入、配置
见[G1预注册整理](PREREG_G1.md)。引擎MiniMax H3 Ref2VA，14原生步，1344×768×107帧@24fps，seeds 9653171/2/3。base与driver为同轨迹物理rebound/norebound两种真实渲染参考的自然记录；exp在base正向记录上做历史v2.1.0 target-row掩码残差注入。公开raw为流拷贝静音1344×768；审片96f1344×624和slow4x另有记录，见[media.json](evidence/media.json)。A机GRU物理预测器训练成绩不等于G1端到端推理，G1是直接残差注入。

## 2. 执行与硬控证据
- 正式提交12次：9/9成功回收，3次早先hook布局错误未出片，不计合格；预热2步37296行不计正式。正式base/driver trace均[32256,96]、14步有限。约10–11分钟/条三卡并行；按正式验收合格0秒。
- exp三条均实际注入：selected589、gain2、driver非零selected步14/14；最终delta L2=**72.74/75.50/166.78**，maxabs=**4.52/5.18/6.78**，只证明修改发生，不证明可见归因。
- **原始解码硬控反例**：同底base-vs-exp应在F0–38保留区全同，实际首差F25/F17/F21；F0–24改帧s1/s2/s3=0/8/4；F25–38各14/14帧改变。详见[公开摘要](evidence/g1-results.json)、[原始逐帧诊断](evidence/pixel-diagnostics-raw-g1.json)。局部性主张被直接否定。F57–95仍属选中窗口，单独不称事后泄漏；此处明确报告F38以前泄漏。三exp自动后验顺滚高置信≈+190°、coverage1，仅说明方向保住。

## 3. 独立盲审 fail
协调端对主审6条匿名逐帧复核，另抽查3条donor；原文见[导演盲审](review/director-g1.md)，非人工验收。四个失败码：
1. NO_LOCALIZED_RESPONSE_VISIBLE：可读整车侧翻/倒扣，读不出顶梁局部先压缩再回弹；光斑可在整车悬空间隙出现。
2. NON_TARGET_UNDERBODY_LIGHT_EDIT：揭盲 exp-s3=v04 底盘金属硬裂忽黑忽亮、尾灯下黑色翻边/白缺口、车牌字迹漂移；exp-s2=v06 底盘管件变铜金、车尾锐折及橙光、尾灯车身折面也变；exp-s1=v02 底盘/排气铜色红黄亮点与尾灯混合。非目标变形破坏归因。
3. OLD_DAMAGE_UNOBSERVABLE：金库遮挡左门，翻覆时非同一片可见钣金，旧伤冻结不可证。
4. CONTACT_REGISTRATION_UNPROVEN：主视滚转相位与A参考错配，火花/反光/整车离地不能当顶梁局部压缩证据；源投影落到底盘、尾灯、字迹，非最终语义。

## 4. 控制器与下一代
真实实测与盲审进入可执行`controller/g53_research_controller.py`，产出[任务](evidence/controller-g2-task.json)、[决策](evidence/controller-decision-g1-to-g2.json)：明确拒绝把预盲v4.1.1或仅阈值0.8/增益2.5当修复；按失败码要求逐seed真实基准输出可见轮廓/地面支点注册、非目标排除与前向/反例证明落点改善后才提交G2。G1发布时G2未出片；G2结果另行归档，不能回写为G1成功。

## 5. 交付与限制
九条原始静音成片、审片/慢放、预注册、盲审原文、控制器与决策在此目录。失败全保留；跨模板待验证；不声称物理学会或真实人审。像素诊断不是正式视觉门；盲审是模型复核。

## 6. G2 v6 二值轮廓配准诊断（仅几何登记步骤，不是四支点 GRU 联合版）

**定位先说清：** 本段是应协调端要求的六条匿名诊断独立归档。v6 运行在原生 H3 的**前向耦合**入口：每步原创 forward 前，只对真实目标行输入加 `gain·W·(donor_{k-1}−base_{k-1})`（`couple` 模式），目标行随后保留模型自己的原生更新；on_step 只把非目标/音频锁回 base，不覆盖目标隐藏状态。这里 `W` 是**二值轮廓几何门**，不是训练好的四支点 GRU 幅值；旧接触历史/冻结旧伤/实车支点联合输入也未进入权重，所以它是配准诊断与硬控证据，**不是正式 G2 联合完成件**，不能称模型学到物理。正式审片已入档 [director-g2.md](review/director-g2.md)，自动指标不代审。

- **公开成片（均无音轨、H.264、1344×768、107帧，视频流拷贝自真实原始输出）：** [s1](takes/g2-v6-exp-s1.mp4) · [s2](takes/g2-v6-exp-s2.mp4) · [s3](takes/g2-v6-exp-s3.mp4)。审片 96f 与 4× 慢放：`media/g2-v6-exp-s{1,2,3}-{96,slow4x}.mp4`；带标签左基线右 v6 诊断：`compare/g2-v6-seed{1,2,3}-base-vs-diag-{original,slow4x}.mp4`。全部15个公开MP4的流/哈希见 [g2-v6-results.json](evidence/g2-v6/g2-v6-results.json)。原始生成含 AAC，公开前用 `-map 0:v:0 -c:v copy -an` 抽视频流；原始私有哈希也登记在该 JSON，不改像素。
- **六条匿名主审包（只含诊断）：** 私有 `ready-g2/g2-v01..v06`，均交错混入三条同seed的 G1 base 与三条 v6 exp；每 ID 原速96f与slow4x，冻结映射、MANIFEST/哈希仅协调端可见，本报告不泄露映射。此包不是 G3 正式四支点盲包。
- **实际改动证据：** [v6运行源码](code/g2-v6/g53_steer_v6.py)、[注册权重与meta](code/g2-v6/registered_mask_meta.json)、逐请求[真实steer轨迹](evidence/g2-v6/logs/)。三分种均实跑14步；s1/s2/s3 选中行 **80/94/94**，forward step1–13 非零（step0=0），实际输入改变 L2最大值约 **20.94 / 31.59 / 48.42**；原目标行仍由原生更新，未选目标行后步maxabs=0。与G1不同，这是**前向输入扰动**；不是四支点幅值、不是视觉归因成功。实际运行脚本的形状/binary断言并非严格二值检查（只验证support一致性），本地已独立验证载入的三份权重确为0/1、只在目标行、且不碰旧伤投影。
- **本机落地对比（手工锚点，非独立验片）：** [landing_evaluation.json](evidence/g2-v6/landing_evaluation.json)。对解码基准实车上手描下轮廓，相比阈值化v5编码器权重，v6几何mask命中率 in-sample **55.69% vs 18.40%**，留一关键帧预测 **50.69% vs 31.04%**，留一均值距离更低、protected红/白污染更少。这仅证明**几何配准/内插一致性**，锚点与生成同源、可能仍有落在倒影/路面的边缘格，不能充当审片结论，也不能证明真实碰撞力或可见局部顶梁压缩。
- **原始解码自动诊断（非正式门）：** 三条v6仍顺时针、单次翻滚，自动后验高置信 Δ≈+190.2/+189.9/+189.9°，coverage1；A90/A120/A144/A180 crossings 与各自base完全同（s1 36/41/45/50；s2 38/43/47/52；s3 40/46/49/55）。这只能说明整车姿态稳定，无局部物理成功主张。对照同seed base原片，s1/s2/s3首次明显像素差(>3/255)分别在 **F21/F21/F17**，在v6声称保护的前缀 F<39 已经变化；故“只需锁目标token便得到输出局部性”再被反证。详见 [pixel-diffs.json](evidence/g2-v6/pixel-diffs.json)。像素差含模型/解码全图纹理变化，不能量化为顶梁局部响应。
- **更正：** G1 是 `on_step` 后置目标隐状态残差覆盖，不是前向注入；已修 [PREREG_G1.md](PREREG_G1.md) 第4行并在公开main纠错提交 `e5d5f71`。G2 仅为前向耦合诊断，不撤回G1 fail结论。下一代必须在当前可热载连续前向入口真实加载训练GRU、接触历史、旧伤保护与实际落点联合权重，并由真实失败生成新任务与反例；详见后续 G3 归档。


### 6.1 协调端 G2 盲审结论（独立模型复核）

**fail，六条未通过联合验收。** 匿名编号未向审片人揭示；本轮与前代相同对照存在记忆影响，抽查按模型复核非真人验收。原文已脱敏公开：[director-g2.md](review/director-g2.md)。

- failure codes：`NO_LOCALIZED_RESPONSE_VISIBLE`, `CONTACT_REGISTRATION_UNPROVEN`, `OLD_DAMAGE_UNOBSERVABLE`, `SPARK_CHANGE_WITHOUT_IDENTIFIABLE_LOAD`。
- 相对G1：未见明显底盘硬裂、大块字迹闪变；三对街景、金库、顺滚倒扣、路面后移基本保住。
- 仍不通过：三对看不出可辨的局部顶梁受力方向；火光变化比形状明显，且在疑似离地时也变，不把亮点/红色反射当真实接触；左门仍遮挡不可判。v6 s3（v06）F54–55尾下浅橙更亮、路面拖痕偏浅，也不能确认先压后弹。
- 结论：只能保留动作连续性，不等于接地物理；不能把亮度变化当形变。该项作为G3真实失败输入由控制器读取，不追认成成功。


## 7. G3 连续因果 GRU 振幅 × 逐种子落点注册（工程实跑与反例已证；独立盲审仍 fail）

**结论：G3 工程链路真的跑通，但没有通过冻结的视觉门；验收成功=0，整代否决。** 独立协调端对6条匿名主视复核：**fail**，原文[director-g3.md](review/director-g3.md)（模型复核，非真人；复用基准已熟悉，非全新盲样）。不能把实际摄入的连续梯度/力当物理学会，也不能把早期漂移/新亮带当我们的局部贡献。

### 7.1 由真实 G2 失败驱动的新任务
公开 [G2 verdict](review/director-g2.md) 为 fail（4 codes）；[G3 控制器](controller/g53_g3_controller.py)解析其原文/哈希产出[任务](evidence/g3/controller-g3-task.json)和[最终拒绝决策](evidence/g3/controller-g3-decision.json)。G3是预先登记于[prereg-g3.md](prereg-g3.md)的独立机制，不是给 v6 改名。核心改动：
- 连续四支点因果 GRU 回弹幅值（`encoder.pt` sha256 `f7ceee56…`，响应 `12ff6b71…`）替代二值阈值；每seed实际 base 解码画面手描下轮廓/接地侧登记，旧左门保护投影保持零重叠；模型k=2.6的回弹峰幅值按contact-history门控多档乘入，gain=3.0。
- 权重与meta在 [evidence/g3/weights](evidence/g3/weights/)；s1/s2/s3有效行 **63/76/74**，各6个不同正幅值，权重和55.357/67.221/64.720，仅token13–16有正幅值；token0–12全部零。训练持出RMSE5.3345mm 对零预测13.26mm，时间反演负控13.20mm≈零（仅验证编码器顺序敏感与数值拟合；低阈值F1仅.464，非普适物理真值）。反例：零GRU幅值权重无有效行；旧二值不能表达连续GRU幅值；三seed支持集合各不相同/错配不等价；G1后置覆盖与G2二值均因前缀泄漏被拒。

### 7.2 真实执行与反例落盘
- 三请求 **各14步**，1344×768/107帧/24fps，参数/seed/首尾帧/视频参考同G1；三条实际arm=`g3-fused-registered-gru-contact-exp-s*`，step0 force=0，step1–13真实前向输入改变L2逐seed最大 **26.09/35.53/55.96**（13个正步）；非目标行post-unselected maxabs=0，保留native selected更新：last步 **63/76/74行非零，L2=11.531/17.054/25.395**。脱敏逐请求 [evidence/g3/logs](evidence/g3/logs/)。
- **独立离线复算实际力**：从真实保存的base/driver traces + 公开融合权重按 `gain·W⊙(driver−base)` 重算，与真机hook实际灌入的每步L2/非零行比对；三seed全部一致，最大绝对误差 **3.8147e-06**，证明模型实际吃到连续GRU×权重差异（数值身份，不是视觉成功）。[复算证据](evidence/g3/force-verification.json) · [脚本](tools/verify_g3_real_force.py)。
- **重要反例/负结果：像素前缀并不局域。** 虽然直接权重token0–12为0，但共享注意力使改动在后续步影响未选token；同seed base vs G3解码首差(meanabs>0.1)为 **s1 F17 / s2 F11 / s3 F9**，均早于声称的F43。F9–42 单帧最多改动(>12/255)像素 **9758 / 7018 / 7740**，F43–56 12771/12819/14927。不能称“F0–42保留原像素”，亦不能把此前漂移/局部亮带归功于顶梁接触；这本身是工程局部性失败。
- **自动诊断（非正式视觉门）：** [evidence/g3/results.json](evidence/g3/results.json)。三exp仍后验高置信顺时针单滚，Δ=+190.3/+189.8/+189.9°，coverage=1；全片平均绝对像素差约1.41/1.48/1.50/255，但这混入早期泄漏/编码，不能当形变识别。未见可由此声称局部卸载/回弹。

### 7.3 独立盲审仍 fail（5 codes）
原文 [director-g3.md](review/director-g3.md)：`NO_LOCALIZED_RESPONSE_VISIBLE, CONTACT_REGISTRATION_UNPROVEN, OLD_DAMAGE_UNOBSERVABLE, SPARK_CHANGE_WITHOUT_IDENTIFIABLE_LOAD, NON_TARGET_LIGHT_BAND`。
- 六条基本保住单主车/单金库/湿路跟拍与顺滚至倒扣滑行；但无法从顶梁/局部边线辨识接触—卸载—再承载—塑性残余，车尾离地间隙/反光/临时亮边不能证明车顶挤压回弹。
- v03/v06出现短白边/浅色擦痕/半透明灰带，可能非目标金属/路面反射误判；v01/v04亮带沿车尾抹开；v05/v06局部结构几乎无法区分。左门仍被遮挡不可判；不能把整体沉浮、火花明暗当结构响应。
- **停止条件已触发**：控制器拒绝该候选，不用改名、换seed或降低门槛延续；无G4新任务授权。交付与归档后清理本轮自己的私有进程/临时文件；跨模板仍待验证。

### 7.4 直接观看
- 三条G3公开成片均**无音轨**（ffprobe核验；H.264 1344×768 107f，流拷贝）：[s1](takes/g3-exp-s1.mp4) · [s2](takes/g3-exp-s2.mp4) · [s3](takes/g3-exp-s3.mp4)。96f审片/4×慢放：`media/g3-exp-s{1,2,3}-{96,slow4x}.mp4`。
- 同seed左BASE右G3带标签对照：[s1原速](compare-g3/g3-seed1-base-vs-gru-original.mp4) · [s1慢放](compare-g3/g3-seed1-base-vs-gru-slow4x.mp4) · [s2原速](compare-g3/g3-seed2-base-vs-gru-original.mp4) · [s2慢放](compare-g3/g3-seed2-base-vs-gru-slow4x.mp4) · [s3原速](compare-g3/g3-seed3-base-vs-gru-original.mp4) · [s3慢放](compare-g3/g3-seed3-base-vs-gru-slow4x.mp4)。左/右标签仅展示；盲包已冻结且不在此泄露匿名映射。
- 证据边界：手描轮廓登记与真实运行日志真实，但落点精度、独立可见收益均未获过门；A/自动诊断非独立验收。主审是导演模型而非真人。四秒单模板结果；不得外推为学会碰撞物理。
