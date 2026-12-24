# G52 收官报告：去掉源参考的 rebound 后，生成画面能否读出局部弹性响应？

**结论先行：未证实，局部屋顶弹性回弹仍不可判（unknown），三对均不晋级。** 协调端独立盲审六条匿名成片，能凭同一根车顶导轨读出局部弹性形变方向的是 **0/6**；按同种子配对是 **0/3 对获得响应证据**、**3/3 对拒绝晋级**。这不是“证明模型里物理上不存在回弹”，也不把 unknown 偷换成 fail 或 pass：在本轮取景、六条生成结果（**3 条复用 G51 G2 rebound 现成控制 + 3 条新增 norebound 成片**）和盲审协议下，不能把某个可追认的车顶局部动作归因于源视频里 rebound 开/关。六条单次顺滚、倒扣长滑与湿路摄影总体保住；没有一条因方向或全局明显失控被拒。**本轮是有限闭环：三对均未证实、拒绝晋级，不扩批、不设 G3；RFVW 本轮 42 条推断全 clipped=0，属零触发/无效的恒等数值保护，不能归功稳幅。**

作者在**盲审揭盲后**补做的非盲像素诊断进一步说明原因：两条源参考片的**编码视频解码像素**在 F0–36 完全相同，首个解码像素差异在 **F37**；但 **F37 是编码视频解码像素差异首次出现，不等于物理外凸起点**——按实际物理审计 [`support-rebound/deform_audit.csv`](../2026-12-24-g51/inputs/support-rebound/deform_audit.csv) 与 [`support-norebound/deform_audit.csv`](../2026-12-24-g51/inputs/support-norebound/deform_audit.csv)，rebound 的物理外凸场从 **tick201** 才首次非零（`g51_rebound_max_m=0.026406189 m`、`roof_outward_max_m=0.026197404 m`，norebound 同 tick 均为 0），两套口径不可混同。但三对**生成成片**在干预以前就已经出现大量非目标差异（底盘高光/中央纵梁、尾灯边缘、树和楼），例如 F0–36 每帧平均有 **19,513 / 65,646 / 42,065** 个像素（任一通道绝对差 >24/255）。干预后的差异并没有出现独有的“局部响应式”增长。故不能把后期画面差异直接写成“取消回弹让车顶少弹了一下”。

## 1. 预注册、变量与输入

- **预注册**：[README.md](README.md)，冻结于 2026-12-24 14:49:47 +08，SHA-256 `fa74a3a98ce6f80910df9c4fa4605bcf6cc42b6482f7501c055b3dca2e0a1ebe`；本轮未修改问题、主读、门槛、六条集数、停止规则或验收口径。本轮只回答一个窄问题：**保持生成器、提示词、首末帧、机位和种子不变，仅移除源参考中的 rebound，是否能在同一根车顶导轨上读出开/关对应的局部弹性形变/回位？** 任一条不可判为 unknown 并 abstain；不以别的现象补分。
- **源参考唯一物理变量**：[source-single-variable-audit.json](evidence/source-single-variable-audit.json)。由 G51 G2 的物理输入对生成，两条同为 1344×624 / 96 帧 / 24 fps / 4 s / 无音轨 H.264。
  - rebound：`elastic_gain=2.6, recovery=True`，SHA-256 `ee346072cf7370aa785ec2359a120badbda493c93832c3d695fbe970c3201c1d`。
  - norebound：`elastic_gain=0, recovery=False`，SHA-256 `85236dc174089b099688995648b59e63f5d20c20a124970ca9342dea9f0fe0f5`。
  - 仅 `g = k_eff E(1-frac) unloaded` 及加到车顶/车身结构与右门上的 `gfield` 不同；渲染用 states、contacts、火星 CSV 序列和右门最大值审计不变（这些是源物理/渲染审计，不是生成成片验收）。
  - 源参考编码视频独立解码后 F0–36 逐像素零差、首差 F37；但 **F37 只是编码视频解码像素差异首次出现**（有损 H.264 编码可在物理外凸前就显示差异），**不是物理外凸起点**。按实际物理审计 [`support-rebound/deform_audit.csv`](../2026-12-24-g51/inputs/support-rebound/deform_audit.csv) 与 [`support-norebound/deform_audit.csv`](../2026-12-24-g51/inputs/support-norebound/deform_audit.csv)，rebound 的 `g51_rebound_max_m` / `roof_outward_max_m` 首次非零在 **tick201**（`0.026406189 m` / `0.026197404 m`；norebound 同 tick 为 0）。文件/码流不是逐字节相同（两条均为有损 H.264 参考，随后还会被生成侧编码）。**物理输入无差、压缩源解码图无差、生成输出图相等是三件不同的事；解码首差 F37 与物理外凸 tick201 也分属两套口径。**
- **保留的干预**：生成仍是 MiniMax-H3 `fl2va+ref2va`、首帧 hero + 末帧锚 + 原生 96 帧 24 fps 视频参考（`role=reference`）、短边 768、14 steps、flow shift 3.8 / audio flow shift 3.0、目标 4 s / 107 帧 RMS 解码、同提示词同种子；RFVW 本轮 42 条日志全 clipped=0，属零触发/无效的恒等数值保护，不作本轮解释变量也不归功稳幅。新起的 `fl2va` 附带生成 AAC；**公开交付只取视频流** `-map 0:v:0 -c:v copy -an -map_metadata -1 -map_chapters -1 -movflags +faststart`，逐条 ffprobe 核验 `audio_streams=0`，H.264 视频流哈希与私有原件一致。

### 1.1 提交与成片清单

B 机同一组三张卡/三个 H3 实例各生成一次 `norebound`，没有重生成或第三次种子扫描；`rebound` 三条是 G51 G2 已公开的现成控制，配对只借同种子、同机队复核源视频单变量，不把重看旧片叫全新盲测。

| 种子 | 现成 rebound 控制（G51） | 本轮新 norebound（G52） | 新提交开始–结束 UTC | 新执行墙钟 | 新 job 返回秒数 | 新公开 `takes/` 哈希 |
| --- | --- | --- | --- | --- | --- | --- |
| 9653171（s1） | `g2-rebound-s1` | `g52-norebound-s1` | 06:49:49–07:01:04 | 675 s | 4.458333 | `130ff3ce9634915a501c3ad05d7048e6cf171c93fd769063db75849204ca34bb` |
| 9653172（s2） | `g2-rebound-s2` | `g52-norebound-s2` | 06:49:49–07:01:04 | 675 s | 4.458333 | `7fe30b0475ef24873c4bf73956a34bc0144c106e81eb4532db73db7ece43c9a8` |
| 9653173（s3） | `g2-rebound-s3` | `g52-norebound-s3` | 06:49:49–07:00:56 | 667 s | 4.458333 | `b2e440df1b6997268f4d5ece53103d5002462c3cee925e2cc809672b7ecd72` |

- 提交 3、成功返回 3、技术失败 0、额外重试 0。三份**公开无声原件**均 1344×768 / 107 帧 / 24 fps / 4.458333 s；私有原始含 AAC 的哈希、与公开视频流一致性见 [silent-raw-audit.json](evidence/silent-raw-audit.json)，`takes/` 为原速公开，`media/` 为统一 1344×624 的 96 帧评测版与 4×慢放，全量哈希见 [media.json](evidence/media.json)。G51 G2 rebound 控制仍是 `research/2026-12-24-g51/takes/g2-rebound-s1…s3.mp4` 与其 `media/`。
- RFVW 本轮自有推断日志 42 条（每后端 14 条、steps 0–13）**clipped=0、errors=0**，max/median 归一化量最大值 **1.632 < cap 3**（各后端约 1.47–1.63）；它是**零触发/无效的恒等数值保护**，不能算作稳幅成功，**更不能把任何结果归因为 G52 的稳幅干预成效**。见 [rfvw-runtime-summary.json](evidence/rfvw-runtime-summary.json)。
- 作者灯线自动辅助（只做几何仪表，不是独立审片或门禁）：三条新 norebound 均 clockwise / high、coverage 1.0，signed Δ **+190.3° / +190.2° / +190.0°**，A90≈F36/F38/F40、A180=F50/F51/F55；与 G51 G2 rebound 控制近似。见 [roll-eval-summary.json](evidence/roll-eval-summary.json)。

## 2. 独立盲审结果（协调端导演，未看映射）

原文完整保存在 [evidence/g2/director-blind-review.md](evidence/g2/director-blind-review.md)，结构化转录见 [evidence/g2/review-table.json](evidence/g2/review-table.json)。复核条件：同一主视角六条匿名视频（每条原速 96 帧 + 4×慢放），导演先封存观察再写表，未读组别、自动热图或差异数值；核全幅 F14/27/34/40/44/50/59/85，局部裁切后连续看 F39–53。**限制：导演此前看过复用的 G51 G2 三条控制，所以不是完全初次盲，也不是人工验收；三轮模型辅助复核，不能写成真人终验。**

| 盲号 | 揭盲后身份 | `roof_elastic_rebound_visible` | `global_runaway_or_camera_break` | `body_deformation_overreach` | `photographic_structure` | 导演原文证据（节录） |
| --- | --- | --- | --- | --- | --- | --- |
| g52-v01 | `g2-rebound-s2`（旧控制） | unknown | 未见 | unknown | pass | F40 侧立，F45–46 下沿短亮，F49 后车顶被挡；F51–53 亮迹不能当作导轨弹起。 |
| g52-v02 | `g52-norebound-s3`（新） | unknown | 未见 | unknown | pass | F40 近直立离地，F44 角部靠路，F49–53 仍倾斜；无法分开整车高度变化与回弹。 |
| g52-v03 | `g52-norebound-s2`（新） | unknown | 未见 | unknown | pass | 与 v01 非常近，F45–46 短亮，F51 左右下沿亮度稍异；未见可辨顶梁褶皱展开。 |
| g52-v04 | `g2-rebound-s1`（旧控制） | unknown | 未见 | unknown | pass | F43–47 整车斜翻离地间隙增大，F49–50 下沿微亮随后消退；未见可追踪局部断面。 |
| g52-v05 | `g52-norebound-s1`（新） | unknown | 未见 | unknown | pass | F34–40 底盘中央浅色长条与 v04 观感有差异；F43–47 斜翻间隙和 v04 类似，F49–50 亮度变化不证明回弹。 |
| g52-v06 | `g2-rebound-s3`（旧控制） | unknown | 未见 | unknown | pass | F40 到 F45 由近直立向倒扣，F50 仍斜，与 v02 下沿相近；无独立局部回弹证据。 |

协调端总结原文：**“0条能凭同一根车顶导轨读出局部弹性形变方向”；“六条单次顺滚、倒扣长滑和湿路摄影总体保住。全局明显失控/切镜未见，不等于非目标区域零改动……三对均未证实对应局部响应，拒绝晋级。”** 其中 unknown 不是通过；整片摄影结构 pass 也不自动晋级回应问题。

### 2.1 揭盲对表与配对结论

| 种子 | rebound 控制盲号 | norebound 新片盲号 | 导演事前凭外观猜的配对=真配对？ | 同对能读出开关/局部回弹方向？ | 局部响应结论 |
| --- | --- | --- | --- | --- | --- |
| s1 | g52-v04 | g52-v05 | 是（v04/v05） | 不能；两条均 unknown，未说得出哪条开/关 | 未证实，不晋级 |
| s2 | g52-v01 | g52-v03 | 是（v01/v03） | 不能；两条均 unknown，未说得出哪条开/关 | 未证实，不晋级 |
| s3 | g52-v06 | g52-v02 | 是（v02/v06） | 不能；两条均 unknown，未说得出哪条开/关 | 未证实，不晋级 |

三对按外观可以配回同一种子，但**对子内部不能辨认开启/关闭**，且对任何一条都未读出同一根导轨的局部形变/回位方向。故局部因果响应证实 **0 对 / 3 对**，整体拒绝晋级。保留 `unknown`（abstain），不伪造阳性、不升级成 all-fail 技术断言。

## 3. 盲审后作者诊断：干预前的非目标差异（非盲、非门禁）

按导演“揭盲后特别查施加条件以前底盘、尾灯、树楼的非目标变化”的请求，用公开 96 帧 1344×624 评测媒体独立复算；在揭盲并固定导演 verdict 之后进行，**不反写审片结论、不当新门禁**。详见 [post-unblind-author-diagnostic.json](evidence/post-unblind-author-diagnostic.json)；可用 [tools/postunblind_diagnostic.py](tools/postunblind_diagnostic.py) 复跑出原始逐帧 [recompute.json](evidence/post-unblind/recompute.json)。

### 3.1 源参考：物理/渲染与有损解码分开说

- **物理/渲染设计层面**：norebound 的弹性增益在接触前不起作用；states、contacts、火星序列 CSV、右门最大值审计相同；实际 [`support-rebound/deform_audit.csv`](../2026-12-24-g51/inputs/support-rebound/deform_audit.csv) 与 [`support-norebound/deform_audit.csv`](../2026-12-24-g51/inputs/support-norebound/deform_audit.csv) 中，rebound 的 `g51_rebound_max_m` / `roof_outward_max_m` 首次非零在 **tick201**（`0.026406189 m` / `0.026197404 m`），norebound 同 tick 为 0。[source-single-variable-audit.json](evidence/source-single-variable-audit.json)。
- **压缩参考解码层面**：把两条 G51 源参考各解出 96 张 RGB 后，**F0–36 所有像素的任一通道绝对差为 0（总差异像素 0）**；F37 首现差异 65,358 个像素，平均绝对差 0.1219/255、最大 23/255。所以源侧在干预前既无释放的物理变量，也无可见解码差；但两文件码流本身并不逐字节相等（都是有损压缩）。**F37 是编码视频解码像素首差，可能因有损编码提前出现在画面中，不能当作物理外凸起点；物理外凸起点按实际 `deform_audit.csv` 为 tick201。**
- **生成成片解码层面**：配对控制/新片同为 H.264 yuv420p，但 F0–36 的生成解码图已经不同，见下表。不能把“源参考 F0–36 同图”误写成“两生成结果的 F0–36 同图”。

### 3.2 三对生成成片：干预前已经分叉，干预后未出现独有局部响应

对每个像素取三通道绝对差最大值；统计“>24/255”的数量。`顶部带`是 y<120 的树/楼/天空区；`红灯掩膜 IoU`在 x>400、y<480 取红亮像素，均值越低说明尾灯形状/位置/亮度差越大（自动色阈，只作非目标变化的辅助仪表）。

| 对（控制 rebound vs 新 norebound） | F0–36 平均绝对差 /255 | F0–36 每帧平均差异像素 >24 | F0–36 单帧最大差异像素 >24 | 顶部带 F0–36 每帧平均差异像素 >24 | F0–36 红灯 IoU 均值 | F37–95 每帧平均差异像素 >24 | F37–95 顶部带平均差异像素 >24 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| s1：g2-rebound-s1 vs g52-norebound-s1 | 4.005 | 19,513 | 32,327 | 7,901 | 0.666 | 26,533 | 10,234 |
| s2：g2-rebound-s2 vs g52-norebound-s2 | 7.570 | 65,646 | 92,413 | 25,323 | 0.445 | 30,456 | 9,329 |
| s3：g2-rebound-s3 vs g52-norebound-s3 | 5.775 | 42,065 | 59,922 | 7,983 | 0.254 | 28,046 | 3,829 |

图证（左：G2 rebound 控制；中：G52 norebound 新片；右：逐像素差热图；揭盲后作者对照，不是盲审证据）：

- s1：F34 底盘中央浅色纵梁/高光、侧裙和尾灯细边已有差异；F24 车顶/树梢/楼窗也不同。[F24](evidence/post-unblind/pair_s1_F24.jpg) · [F34](evidence/post-unblind/pair_s1_F34.jpg)。
- s2：F14 干预以前，树梢和楼体边缘、锁体花纹、车尾贴纸/尾灯轮廓就已明显不同；F34 底盘管线与高光、树/路沿也不同。[F14](evidence/post-unblind/pair_s2_F14.jpg) · [F24](evidence/post-unblind/pair_s2_F24.jpg) · [F34](evidence/post-unblind/pair_s2_F34.jpg)。
- s3：F24/F34 干预以前，锁体花纹/轮廓、车底悬挂与高光、尾灯和树楼已大范围不同。[F24](evidence/post-unblind/pair_s3_F24.jpg) · [F34](evidence/post-unblind/pair_s3_F34.jpg)。

**解读与限度**：三对生成输出在物理干预前均已大幅分叉，且 s2 的干预前差异像素甚至多于干预后；无“只有 F37 后才出现、并沿同一导轨局部衰减回位”的清晰痕迹。这说明导演的 unknown 与“不能把差异全归因于 rebound”一致，也符合同种子在独立生成中仍可因数值/采样/视频条件时序注意力等产生非确定差异的观察（具体归因本轮未单独测量，**待验证**）。但它不是证明物理效应绝对为零，也不能给出效应量上界；只能说明本实验的成片分辨不出。

## 4. 揭盲后带标签成对原速/4×慢放对照（仅看片，不参与评分）

按预注册第 5 条补齐三组成对对照；全部由已公开的 96 帧评测媒体生成，**没有新开生成、没有修改原片或 `takes/`**。标签在盲审揭盲后添加，**不参与盲审评分、不改变导演 unknown 结论**。每个视频上屏为 **G51 G2 rebound（开启局部回弹，`elastic_gain=2.6, recovery=True`）**，下屏为 **G52 norebound（关闭局部回弹，`elastic_gain=0, recovery=False`）**，同种子同刻逐帧对齐；帧号 `F00–F95` 为 0 基，烧录在画面外的独立 34 px 横幅中，不裁切、不遮挡、不改动源画面内容。原速对照为 96 帧 / 24 fps / 4.000 s；慢 4× 为每帧精确保持 4 次共 384 帧 / 24 fps / 16.000 s。全部静音 H.264 yuv420p、1344×1316，单个文件均小于 45 MB，普通 Git 对象（非 LFS 指针）。

| 配对种子 | 带标签原速对照（4 s / 96 帧） | 带标签 4× 慢放（16 s / 384 帧） | 静态同刻样片（关键帧 + 独立差热图区） | 单条样片（未加标签 96 帧版） |
| --- | --- | --- | --- | --- |
| s1 | [原速对照](review/g52-pair-s1-full.mp4) | [慢 4×](review/g52-pair-s1-slow4x.mp4) | [关键帧样片](review/g52-pair-s1-keys.jpg) | [G51 rebound](../2026-12-24-g51/media/g2-rebound-s1-96.mp4) · [G52 norebound](media/g52-norebound-s1-96.mp4) |
| s2 | [原速对照](review/g52-pair-s2-full.mp4) | [慢 4×](review/g52-pair-s2-slow4x.mp4) | [关键帧样片](review/g52-pair-s2-keys.jpg) | [G51 rebound](../2026-12-24-g51/media/g2-rebound-s2-96.mp4) · [G52 norebound](media/g52-norebound-s2-96.mp4) |
| s3 | [原速对照](review/g52-pair-s3-full.mp4) | [慢 4×](review/g52-pair-s3-slow4x.mp4) | [关键帧样片](review/g52-pair-s3-keys.jpg) | [G51 rebound](../2026-12-24-g51/media/g2-rebound-s3-96.mp4) · [G52 norebound](media/g52-norebound-s3-96.mp4) |

静态样片取 F14/24/34/37/40/42/44/48/50/54/60/64/68/84，上两行为上屏/下屏源关键帧，第三行为独立的最大通道绝对差热图（×4，仅供观察，不叠加、不遮挡主体）。复跑脚本：[tools/make_labeled_compare.py](tools/make_labeled_compare.py)，输出哈希与元数据见 [evidence/review-media.json](evidence/review-media.json)。这些视频只作同刻观察辅助，不代替盲审；同刻外观差不能直接归因 rebound，逐像素诊断与限度见 §3.2。

## 5. 结论、代价与下一步

| 项目 | 结果 |
| --- | --- |
| 模型/条件 | MiniMax-H3 `fl2va+ref2va`，三实例，native 96f/24fps 视频 ref，4 s，14 steps，同 G51 G2 其余参数 |
| 提交/成功 | 新提交 3，成功回收 3，技术失败 0，重试 0；另有 3 条 G2 rebound 现成配对控制，不重生成 |
| 执行耗时 | 新片墙钟 675/675/667 s，job 返回均 4.458333 s；生成计费/人工时长未单独计量 |
| 技术格式 | 3/3 公开为无声 H.264，1344×768/107 帧/24 fps；96帧评测版1344×624，4×慢放只用于看片 |
| 方向/外观 | 导演：六条单次顺滚、倒扣长滑、湿路摄影总体保住；未见全局明显失控/切镜；逐条摄影结构 pass；方向/局部大变形越界等细节不能当作通过 |
| 主问题 | **0/6 可读出局部屋顶弹性回弹；0/3 对证实开/关响应并晋级；3/3 对 unknown，拒绝晋级** |
| 证据强弱 | 方向/整体外观是模型辅助盲审（非完全初盲、非人工验收）；局部回弹是取景/遮挡/尺度不够导致不可判；作者非盲诊断只作旁证 |
| 有限闭环与无效算法 | 三对均 unknown、拒绝晋级，**有限闭环：不扩批、不设 G3、不调门槛**；RFVW 本轮 42 条全 clipped=0，属**零触发/无效的恒等数值保护**，不能算作稳幅成功或干预成效 |
| 没有回答 | 不能说物理模拟中回弹不存在、不能给效应量、不能外推到其它车型/取景/分辨率/模板/视频模型；下一轮未被证明值得再烧算力，本轮止，不写 G3 计划 |

**下一步若要重开**：需要的不是再加种子，而是更接近可测的局部读数——例如同一根导轨近景/更高有效分辨率或可追踪标记，先在源参考里保证有可辨识的局部位移/回位，再配合同镜头冻结条件；同时在设计里预先估计生成非确定性/压缩对局部读数的底噪，并仍按盲审与 abstain 处理不可判。本轮算力和结论到此封存。

## 6. 复现与文件

```bash
cd /Users/ayano/work/projects/epic-scene-replication   # 本项目根目录
# 1) 本次成片评测媒体、慢放、作者自动灯线辅助（仅仪表）
python3 research/2026-12-24-g52/tools/prepare_media.py g52-norebound-s1 g52-norebound-s2 g52-norebound-s3
python3 research/2026-12-24-g52/tools/roll_eval.py research/2026-12-24-g52/takes/g52-norebound-s1.mp4 --json /tmp/g52-s1.json
# 2) 揭盲后的非盲像素诊断（无私有路径依赖）
python3 research/2026-12-24-g52/tools/postunblind_diagnostic.py --out /tmp/g52-postunblind.json
# 3) 揭盲后带标签成对原速/4×慢放/样片（只读已公开媒体，输出 review/）
python3 research/2026-12-24-g52/tools/make_labeled_compare.py
```

- 预注册（冻结不改）：[README.md](README.md)；执行状态与原件/公开声轨审计：[status.md](status.md)。
- 结果 JSON：[media.json](evidence/media.json)、[review-media.json](evidence/review-media.json)、[silent-raw-audit.json](evidence/silent-raw-audit.json)、[rfvw-runtime-summary.json](evidence/rfvw-runtime-summary.json)、[roll-eval-summary.json](evidence/roll-eval-summary.json)、[导演盲审原文](evidence/g2/director-blind-review.md)、[盲审转录](evidence/g2/review-table.json)、[揭盲后诊断](evidence/post-unblind-author-diagnostic.json)、[逐帧复算](evidence/post-unblind/recompute.json)。
- 成片：`takes/g52-norebound-s{1,2,3}.mp4`（原速无声原件）；`media/g52-norebound-s{1,2,3}-96.mp4`（评测/看片统一版）与 `…-slow4x.mp4`（4×慢放，非新证据）；`review/g52-pair-s{1,2,3}-full.mp4`（原速对照）、`…-slow4x.mp4`（慢 4×）、`…-keys.jpg`（静态样片，含独立差热图区）。
- 来源与许可：输出均由本项目的合成参考、项目自有工具与已配置的 H3 租用工位产生；无外部参考影片画面、无凭据/地址/其它会话内容进入公开文件。G52 未用个人身份信息标注或人工终验。

## 7. 分工记录

- **用户**：指定 G52 单问题（去掉 rebound 后局部响应是否读出），提供执行授权与盲评协调约束，未逐片填写表格/不代替模型审片。
- **协调端导演**：独立匿名看片、封存观察、写六条 unknown 与配对/拒绝晋级意见；读过旧控制，模型辅助，不是人工终验。
- **本页执行代理**：冻结预注册、读源审计/渲染结果、在 B 自有三实例提交与回收新三条、视频流去音轨和哈希、作者自动辅助仪表、盲包匿名与映射封存、揭盲后非盲诊断、文档/提交/清理。
- **脚本自动**：媒体解码/转码、哈希/ffprobe、灯线几何、像素差、公开文件审计。两机连接与算力由协调端提供；本页仅操作自己的本轮任务、进程与私有目录。
