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
