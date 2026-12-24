# G53：冻结四秒轨迹的局部因果物理残差注入（G1–G4 均被独立盲审否决）
[G53 四代导演复核与看片入口](review/director-summary.md) · [第四代 4 秒原速](media/g4-jflux-correct-s2-96.mp4) · [4 倍慢放](media/g4-jflux-correct-s2-slow4x.mp4) · [同屏对比](compare-g4/g4-seed2-base-vs-jflux-slow4x.mp4)

**最终结论：G1 fail、G2 fail、G3 fail、G4-v2.2 fail（0/3对证明改善，不扩片，停在本轮，不进入下一代）。G1 9/9条真实出片，三独立种子均保持顺时针单次翻滚；但硬控泄漏，协调端视觉盲审未看到可归因局部顶梁响应。后续 G2–G4 的工程证据、失败样本与公开原件全部保留；注入机制存在或数值锁定生效不表示学到物理、局部因果或可见车损成功。**


## 直接观看：G1 全部媒体与并列对比

> 九条均为真实 107 帧原始输出静音流拷贝（1344×768）；`-96` 与 `slow4x` 是 96 帧审片时钟的 4.00 s / 16.00 s 播放辅助。取前 96 帧，上下各裁去 72 行再编码。标签仅叠加在对比片顶部，比较画幅为 2690×682、H.264、无音轨。G1 已判 fail，以下均保留作失败证据，不是展示精选。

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

## 8. G3 实跑后的归因审计：三支路有输入力，第四支路/接触门/旧伤门实际边际为零

**审计结论（不改写盲审、不改验收门槛）：G3 的 3 个 seed 都只让 c0 / c1 / c2 三个角点贡献了实际注入力；c3（前列右支点）分配行数 0，逐支点消融的实际边际为 0。切断接触史门控、取消旧伤保护在当前实际权重上也各自改变 0 行。此前“连续 GRU×逐支点落点权重”只能理解为权重设计包含四角，不能记成四路都起效。**

复算直接读取真机保存的 base/driver trace 与最终融合权重，按 `F_k = gain · (W ⊙ (driver_{k−1} − base_{k−1}))`、`gain=3` 重算 13 个有效步；每步实际注入力 L2 与真机 hook 日志的最大绝对误差为 **3.8147e-6**。下表是**立即输入至潜变量的力向量**归因：能量为各支点不相交行掩码的 `∑_k ||F_k,c||²`，占比=该支点能量/总能量。它是数值身份与输入归因，**不是把某一支点零化后重跑 H3 的视频因果效应，也不是视觉成功证据**。见[完整结果](evidence/g3/attribution-counterfactual-audit.json)与[独立可复跑审计脚本](code/g3/audit_g3_counterfactuals.py)。
对应回归断言见[反事实单测](code/g3/test_attribution_counterfactuals.py)（6项全部通过；只核对复算恒等式与零边际事实，不产生新视频，也不代替视觉验收）。

| seed | 总有效行 | 总能量 | c0 后左 | c1 后右 | c2 前左 | c3 前右 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 9653171 | 63 | 1613.93 | 17 行 / 27.08% | 31 行 / 49.93% | 15 行 / 22.98% | **0 行 / 0%** |
| 9653172 | 76 | 3319.01 | 15 行 / 14.85% | 48 行 / 74.36% | 13 行 / 10.79% | **0 行 / 0%** |
| 9653173 | 74 | 8271.72 | 26 行 / 27.95% | 38 行 / 61.13% | 10 行 / 10.91% | **0 行 / 0%** |

逐支点零化反事实（只重算力向量，不改已保存轨迹）：c3 三个 seed 都改变 **0 行**、移出能量 **0.0**；c0/c1/c2 的能量均为正，`original−ablated` 平方能量分别如下。正贡献只证明潜入值不同，不把它升级为可见结构响应。

| seed | c0 消融改变行 / 移出能量 | c1 消融改变行 / 移出能量 | c2 消融改变行 / 移出能量 | c3 |
| --- | --- | --- | --- | --- |
| 9653171 | 17 / 437.09 | 31 / 805.90 | 15 / 370.94 | 0 / 0.00 |
| 9653172 | 15 / 492.88 | 48 / 2468.03 | 13 / 358.10 | 0 / 0.00 |
| 9653173 | 26 / 2312.08 | 38 / 5056.79 | 10 / 902.84 | 0 / 0.00 |

### 8.1 为什么 c3 与两条门控没有实际效果

- **硬 max 丢失支点。** G3 的每个潜变量单元只能被登记给一个支点。t13–14 中 c1 与 c3 都投影到同一批注册轮廓单元，但 c3 的幅值较小，硬 argmax 全判给 c1；t15–16 c3 仍参与但一直输给 c2/c0，且 c1 的“nearest”也夺走部分靠近但非它贡献的单元。真实分配是：s1 c1 含 11 行贡献+20 行仅最近邻；s2 13+35；s3 9+29。c0 也大量仅靠 nearest：s1 16/17、s2 15/15、s3 26/26。故“每个选中格都真被该支点物理残差驱动”不成立。
- **接触史门控差异不在实际分配行上。** 融合前的 `raw_nonnegative_encoder_amp` 与 `contact_history_gated_amp` 全局共有 44 个 `(t,corner)` 项不同，具体是 t13/t14 的 c0、c2 被门控清零（其余不变）。但 t13–14 实际行只取 c1（raw=gated），t15–16 实际取 c0/c2 且接触史已放行；按相同行、相同支点把门控幅值换回 raw 幅值，s1/s2/s3 改动的实际权重行均为 **0**、力差 **0**。运行时 worker 也没有独立接触史门读入；不能声称门控在三条生成里产生了因果作用。反事实是为了归因，不把“t13/14 原始有差”当真实效果。
- **旧伤保护分支在 G3 权重上从未触发。** 保守旧伤投影 567 个单元；逐 seed 最终 G3 权重行与其交集为 **0**，因而移除 `W[protected]=0` 这一步不改变任何权重行，改动的力向量为 **0**。审计保留这个空交集的负结果，**没有人为制造或故意重叠旧伤区来让保护看起来生效**。左门仍在盲审中不可观测。

### 8.2 对解释边界与后续的约束

- G3 是真机摄入连续幅值的三支路潜变量扰动（c0/c1/c2），且独立盲审 fail；不得把四角编码器或四支点的存在当成四路闭环成功，更不能由非零 immediate force 推断学会接触卸载/回弹。原始否决、盲审码与停止结论保留。
- 由此类审计发现的投影/硬 max 丢失须先修正并做逐支点反事实，再决定是否进正式采样；旧候选保留作反例，不能回写成新机制成功。任何后续候选仍须先通过真实程序消费失败证据的控制器门槛与同一验收标准。

## 9. G4 前置闸门：没有可诚实提交的新机制候选，本轮不启动生成

审计后读取导演的新授权与原 G3 实测，新增[程序化 G4 闸门](controller/g53_g4_gate.py)与[决策记录](evidence/g4/gate.json)。该程序在没有任何 G4 生成前运行，实际消费 G3 盲审原文哈希/五项 failure codes、[自动诊断](evidence/g3/results.json)与[归因审计](evidence/g3/attribution-counterfactual-audit.json)，从数据中提取：

- 三个 seed 都为 **0 实际行**的支点：`c3`；三个 seed 都 **0 边际**的门控：`contact_history_off`、`old_damage_protection_off`；实际有效行 63/76/74。
- 相对同 seed G1 base，自动像素首差为 F17/F11/F9，F9–42 单帧最多 9758/7018/7740 个 >12/255 像素；这说明共享注意力泄漏是实际故障，不是减一个 gain 能解释的。
- 因此闸门把 G4 问题冻结为：“是否存在非单调增益、真正改变所计算的量或控制拓扑的新干预，能在三 seed 上给出物理顺序的局部顶梁可辨响应而不带非目标亮带/早漏？”并登记提交前必须满足的要求：新状态消融有正的实际行/力效果、匹配无效对照为 0、不得把四路编码器当四路起效、不得靠放大 gain/改名/造旧伤重叠。

**本轮没有实现出满足上述准入的新机制，也没有提交自证收据**：审查过“把硬 max 改软叠加/重分配权重”只能修复登记算术，本质仍是同一潜变量残差加性 steering；G3 的视觉失败是缺少可辨局部结构响应而非权重行数不足，无法据此声称新机制会改变故障。其它需要空间注意力/解码器级约束的方向在本轮没有可执行、可验证的实现，不能拿口号当候选。闸门因此输出 `veto_before_generation`（原因 `no_candidate_implementation_or_pre_sampling_receipt_supplied`），**G4 请求数 0、没有新成片、没有 ready-g4、没有事后伪造控制器时间**。这不是视觉验收通过或新机制已被证伪，而是提交前否决：若未来提出实质新算法，应先实现候选和预采样反事实收据，再由同一闸门决定是否运行三种子。

### 9.1 补充公开：GRU 训练与逐角点掩码构建源码

为让 G3 的数值与局限可独立复核，补充脱敏源码：[encoder_model.py](code/g3/encoder/encoder_model.py)、[make_dataset.py](code/g3/encoder/make_dataset.py)、[train_encoder.py](code/g3/encoder/train_encoder.py)、[export_response.py](code/g3/encoder/export_response.py)、[训练指标](code/g3/encoder/metrics.json)、[逐角点投影/保护掩码构建](code/g3/build_g53_corner_mask.py)。它们仅证明编码器拟合、留出误差与掩码构造过程；低阈值 F1、同轨迹内插值、四路未全部实际起效等限制仍以前文与审计表为准。


## 10. G4-v2.1：多支点真实覆盖修正、四支点反例通过准入与真实生成

早期 G4 的输入视频放大部分被导演在提交前否决；随后 J-FLUX 初版用 G3 的 `argmax(contrib)`/最近邻，把同格多支点压成一个赢家，导致 c3 在三 seed 上都被登记为 0 行。该否决被记录后，导演指出这是可修的投影错误：物理支点的真实 R 与实车轮廓 Wreg 本来可直接重叠，不应先选独占赢家。

**修正实现**（[源码](code/g4/build_g4_disp_flux.py)，sha256 `2105fb029b913604073aae946b842384857f5747714e6e3c949c95c996c002c7`，无行尾空格）：

- 每个 c 在真实 `R[c,t] & Wreg[t]` 上独立计算有符号方向导数，**允许同格多支点**；在该格按其实际几何覆盖数归一后求和。完全无覆盖的 Wreg 格置零，拒绝最近邻外推。
- 保持相邻 token 起点区间的实际 dominant signed force increment（负载正、卸载负）× GRU 实际 pred_mm；旧伤投影先排除；因果 token 13–17；逐通道去均值仍只是降低共同直流分量，不声称完全去除亮度。
- 三个 seed 内窥覆盖（非人为造重叠）：R∩Wreg 的格数 c0/c1/c2/c3 = **16/30/15/30、13/30/13/30、10/19/10/19**；并集覆盖 31/30/19 格（Wreg 80/94/94 格中，零覆盖拒绝 49/64/75 格）。各 R 均有真实物理源；同格重复是实测允许的多支点覆盖。

**真实三 seed 离线反例**（[收据](evidence/g4/offline-reverse-tests.json)，[strict gate 实测准入](evidence/g4/gate-v21.json)）：

| seed | 非零行 | L2 | 逐支点消融改变行 c0/c1/c2/c3 | 真实力增量取反 | 切断接触事件 | 前缀/后缀；非法/常量 |
|---|---:|---:|---|---|---|---|
|1|14|7.576|9/13/8/**13**|14 行反号，残差0|14→0 行|0；0|
|2|13|6.669|7/13/7/**13**|13 行反号，残差0|13→0 行|0；0|
|3|8|4.818|5/8/5/**8**|8 行反号，残差0|8→0 行|0；0|

反号是把真实负力增量重新送入算子；接触事件切断使全部受影响行归零。逐角点边际在**旧伤保护之后**计算。历史门边际和三 seed 旧伤交集/边际实测仍为0，诚实保留；raw-R 单独使用的余弦仅 .339–.454，故只做反例，不替代注册支持。**旧独占赢家版在 v3 被否决是真实的，但已由 v2.1 修正；不能用旧否决代替对新修法的测试。**新修法通过 strict gate 后被真实运行（见下节及审查收据）。

## 11. G4-v2.2 实跑：真实 packed 行修正、条件错参负对照与校正盲包

**机制与层级。** 沿用 §10 的 J-FLUX 多支点真实覆盖修正：在**同一 seed 的 G1-base 真实去噪轨迹**取 `states[13]`（32256×96）的空间中心差分沿向上投影，逐通道去均值；四支点各自在 `R[c] & Wreg` 上计算有符号隐位移导数、按实际几何覆盖数归一，允许同格多支点；幅值为真实带符号力增量（负载正/卸载负）× GRU 预测振幅，旧伤遮罩先排除，只在前向耦合入口对选定目标行加固定一次位移。**v2.2 只修实现**：实际 H3 `x_buffer` 是 `[1, seq_len, 96]`（文本、音频、参考图、目标行都在其中），因此必须用真实 `img_target_seq_idx` 指向 packed 行；v2.1 错把本地目标行当 packed 行，错误候选保留为反例，不计正式。详见[v2.2 预注册补遗](prereg-g4-v22.md)、[构建源码](code/g4/build_g4_disp_flux.py)、[worker 源码](code/g4/g53_jflux_worker.py)（sha256 `b804ab19…`）、[含非目标前缀/音频行与旧版错误索引反例的 toy 测试收据](evidence/g4/worker-v22-tests.json)。数值与离线方向一致、roll 自动读数或像素变化都**不是视觉成功**；委派协调端独立盲审，不能用注入成功代替验收。

### 11.1 正式采样与配对纠错

| seed | 正式 G4 成片 | 状态 | 请求／工位 | 硬控实测 |
|---|---|---|---|---|
| s1 | [G4 raw 1344×768](takes/g4-jflux-s1.mp4) · [96f 审片](media/g4-jflux-s1-96.mp4) · [4×慢放](media/g4-jflux-s1-slow4x.mp4) | 20:11–20:23 CST（12:11–12:23Z），正确条件；保留 | job `791798b2…` / seed 9653171 | packed 目标行 min/max **36678/68933**；14 forward+14 lock，`ok=true`；每步实改14行、L2 **7.5759015**；原生选中更新保留，未选中maxabs=0、音频回锁 |
| s2 | [修正 s2 raw](takes/g4-jflux-correct-s2.mp4) · [96f](media/g4-jflux-correct-s2-96.mp4) · [4×](media/g4-jflux-correct-s2-slow4x.mp4) | 20:38:52 CST（12:38:52Z）重启校正，20:49 CST（12:49Z）完成；正式 | job `dfb77640…` / seed 9653172 | packed min/max **36678/68933**；14+14、`ok=true`；每步13行 L2 **6.6690063**；原生选中保留、未选中maxabs=0、音频回锁 |
| s3 | [修正 s3 raw](takes/g4-jflux-correct-s3.mp4) · [96f](media/g4-jflux-correct-s3-96.mp4) · [4×](media/g4-jflux-correct-s3-slow4x.mp4) | 20:38:52 CST（12:38:52Z）重启校正，20:49 CST（12:49Z）完成；正式 | job `2a123d47…` / seed 9653173 | packed min/max **36678/68933**；14+14、`ok=true`；每步8行 L2 **4.8180437**；原生选中保留、未选中maxabs=0、音频回锁 |

- **20:25 CST（12:25Z）错参 s2/s3（不计正式，保留为公开负对照）。** 当时两次调用误把 `end.png` 当第二张 `role=reference`，漏了 `--first-frame hero.png --last-frame end.png`；worker 实际 `packed_target_idx_min/max=36686/68941`，与正确条件 36678/68933 不同，因此即使出片也不能与 s1 合计。两条原件已独立留存、**无声化并公开**，以免只报好结果：[错参 s2 raw](takes/g4-jflux-wrongargs-s2.mp4)（[96f](media/g4-jflux-wrongargs-s2-96.mp4)、[slow4x](media/g4-jflux-wrongargs-s2-slow4x.mp4)）、[错参 s3 raw](takes/g4-jflux-wrongargs-s3.mp4)（[96f](media/g4-jflux-wrongargs-s3-96.mp4)、[slow4x](media/g4-jflux-wrongargs-s3-slow4x.mp4)）。它们仅诊断条件控制失败，不作新算法对照、不进最终盲包、不参与任何成功统计。
- **已撤回的错误自动判断。** 早先私有状态把 `g4-jflux-s1` 的 crossings 与别的 seed 的基线比，宣称“翻滚提早”；这是跨 seed 误比，**已撤回**。同种子比较 s1 与 `g1-base-s1` 的八个节点 **20/26/36/41/45/46/49/50 逐项相同**；F17 的解码像素差可能含编码/VAE 等影响，不能单独归因于转向或证明提前。最终校正 s2/s3 的自动读数同样只与各自同种子 base 对照。
- **真实运行及负对照收据。** [脱敏实跑收据](evidence/g4/run-receipts.json)记录3条正式+2条错参的 job、每步强制L2、行数、packed索引和 `ok`。s1 原生选中行更新L2累计31.973，末次原生选中回锁后 post-selected L2=6.241；修正 s2/s3 分别28.699/5.583、20.799/4.095。三者 L2 总和与逐支点离线实测一致（s1 106.063、s2 93.366、s3 67.453），这是**修改确实发生**的证据，不是画面局部性或物理学习证据。
- **公开媒体完整性。** 原始生成私藏带 AAC；公开 takes 用 `-map 0:v:0 -c:v copy -an -map_metadata -1`，逐条 ffprobe 仅1条视频流、0音频、H264 1344×768 24fps 107f，video-stream SHA 与私藏原片一致。96f/slow4x 为1344×624 审片辅助，4×慢放384f/16s无音轨；全部流参数、原私藏与公开 SHA 见 [run-receipts.json](evidence/g4/run-receipts.json)、[media.json](evidence/media.json)、[G4 发布流清单](evidence/g4/publication-media.json)。自动 roll 仅作方向核对（非独立视觉门）：三正式成片高置信单次顺时针约+190°，八个 crossings 各自与同种子 base 相同；未由此推断局部顶梁可见性。

### 11.2 独立盲审与代际结论
**独立盲审已返回（coordinator，2026-12-24 20:54 CST=12:54Z；原文见 [director-g4-final.md](review/director-g4-final.md)，原样复存）。判定：G4-v2.2 `fail，0/3 对证明改善，不扩片`；协调端先看盲包六条，不是独立人工验收。**

- `v01`（base s1）↔`v06`（G4 s1）：翻转较早，F40 车尾角部近路、F45–46 尾抬起、F50–51 下沿短橙光；**沿同一根顶梁看不到局部受压与恢复**，整车位姿不代表回弹。
- `v02`（base s2）↔`v05`（G4 s2）：F45–46 靠左下轮廓有亮点，F54 路面变多簇亮线；可读滑行但不能把三处亮线起点逐一对应实际承力点。
- `v03`（base s3）↔`v04`（G4 s3）：较晚倒扣，F45–46 仍见底盘，F50 下缘擦亮，F54 火星扩大；无局部压扁后留下永久形变。
- 三对中**无可可靠指认的实验侧结构优势**；保住湿路反光、背景景深变化、警车与金库分离、翻滚/倒扣滑行的大动作。前段左侧被金库遮挡、后段尾部朝向及可见侧变化，无法追踪左门同一旧折线；车顶近地有效轮廓被车尾、反射与暗部遮蔽。`failure_codes = NO_LOCALIZED_RESPONSE_VISIBLE, CONTACT_REGISTRATION_UNPROVEN, OLD_DAMAGE_UNOBSERVABLE`。**不得用数值锁定、火星或亮度差代替车损证据。**
- 本代公开三对带标签左右同帧对比（左同一 G1-base；右校正 G4-v2.2，s2/s3 用正确配对，错参负对照不混入），均为 H.264 2690×682、24fps、无音轨，原速 96f/4.00s、4×慢放 384f/16.00s；由 [make_labeled_compare_g4.py](tools/make_labeled_compare_g4.py) 在两侧视频上方加标签并排重编码：

| seed | 原速 24fps | 4× 慢放 |
|---|---|---|
| s1 | [G4 s1 base ↔ J-FLUX 原速](compare-g4/g4-seed1-base-vs-jflux-original.mp4) | [4×慢放](compare-g4/g4-seed1-base-vs-jflux-slow4x.mp4) |
| s2（修正配对） | [G4 s2 base ↔ J-FLUX 原速](compare-g4/g4-seed2-base-vs-jflux-original.mp4) | [4×慢放](compare-g4/g4-seed2-base-vs-jflux-slow4x.mp4) |
| s3（修正配对） | [G4 s3 base ↔ J-FLUX 原速](compare-g4/g4-seed3-base-vs-jflux-original.mp4) | [4×慢放](compare-g4/g4-seed3-base-vs-jflux-slow4x.mp4) |

### 11.3 公开顺序、时区勘误与停止线
1. G4-v2.1 预先登记：**19:42 CST = 11:42Z**；strict gate 实际 UTC=**11:41:51Z**。原公开稿误写19:42Z，已勘误而非改历史含义。
2. G4-v2.2 补遗（真实 packed 行修正）在 s1 完成后公开：**20:33 CST = 12:33Z**（s1 尚未盲审）；配对纠错补遗：**20:41 CST = 12:41Z**。两处原稿误加Z，均已勘误。
3. s1 正确采样完成 **12:11–12:23Z＝20:11–20:23 CST**；20:25 CST＝12:25Z 的 s2/s3 错参负对照；20:38:52 CST＝12:38:52Z 同 s1 参数仅改 seed/port 重采并保存独立文件；修正 s2/s3 在 **12:49Z＝20:49 CST**完成。
4. 校正匿名六片成包发协调端；**20:54 CST＝12:54Z** 收到独立盲审 fail。之后才据其指定用校正三对制作比较片、补本报告与索引。时区统一写法为 `CST（UTC+8）＝UTC`。
5. **停止线：不扩片、不开下一代。** G4-v2.2 的 J-FLUX 选定真实目标行/14步/锁回与数值响应成立，只证明机制实际执行；视觉验收无局部形变/承力点可辨，并保留错配与不可观测边界。所有正式成片、审片、对比、错参负对照、worker/测试及脱敏收据均已公开；后续若重开，须另立可证伪预注册，不能继承“通过”声称。
