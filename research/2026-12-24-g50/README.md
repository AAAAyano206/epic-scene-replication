# G50 四秒翻滚：原生结构化参考条件两代实验（预注册 v2，生效）

- 时间：2026-12-24 11:12（Asia/Shanghai，UTC+8）。状态：**首个请求提交前，尚无任何 G50 take**；协调端导演 11:09 核对后修正，本文为生效预注册。获授权执行范围：`.runtime/g50/ack`；本 DSH 页面会话执行；协调端连接、盲审、导演与否决。只写 `research/2026-12-24-g50/` 与 `.runtime/g50/`。
- **勘误记录（11:05 初稿 → 11:12 v2，在首个采样前；初稿从未提交生成）**：①初稿误写随机种子 1101/2202/3303 → 全部改为任务书/G49 的 **9653171/9653172/9653173**，二代码不改种；②初稿误写“两者都应右滚” → correct 应顺时针、reversed 应逆时针，三对全部符合才成立；③初稿擅降为 2/3、1/3 → 撤回，**完整沿用 G49 门槛（3/3，不平均、不放宽）**；④初稿把 G49 机理写成 Qwen-Image-VAE 第3层（无证据，删除）；实际是 H3 DiT 去噪前5步、每步50层的查询变换；⑤初稿误称原生返回 4K → 仅请求 `short_edge=768`，实测尺寸后填，不预称 4K；⑥增补同种子同机器映射、实验交付静音、96帧24fps/384帧4倍慢放；⑦初稿 zero 走 FL2VA 造成权重/任务混杂且记录器误引用不存在的 `support-zero` → zero 改为**同一 Ref2VA、六张同一静止首帧的参考**，日志按实际 argv 记录，测试不存在 support-zero。程序与日志随本勘误同步冻结。

## 唯一问题与可证伪预测

**在相同 H3 模型、提示词、首尾帧、步数、种子、时长与同一机器的条件下，原生 Reference-to-Video-and-Audio（参考图到视频与音频，Ref2VA）的真实三维多视角支持参考，能否把首选之外的可见结构（底盘/车顶/侧面）装进四秒成片，使车按物理方向（顺时针）单次稳定翻滚、正确时刻车顶触地/回弹/倒扣长滑并保持摄影质感身份？**

- H1（方向）：同 seed 配对的 `correct` 画面尾灯连线随时间**顺时针为正**，`reversed` 仅将车辆绕局部纵轴滚转取反，应呈**逆时针为负**；两臂都必须可判、均至少 medium 置信。**方向控制成立须三对（三 seed）全部符合**：correct 全部门槛通过且顺时针，reversed 可解码、逆时针且结构与外观门槛通过；任一硬项 fail/unknown/low 或与零控无差异即不成立。
- H2（结构进入）：同任务同 weight/profile 的对照仅差六张参考的可见表面/滚转符号。`correct` 必须实际利用参考的新表面并时序正确；若与 `zero`（六张同样的静止首帧参考，无新表面/方向）无差异，不称条件进入。六张参考图没有显式时间戳绑定，只称**有序多图外观/姿态条件**，不宣传“动作时钟已注入”。
- **停止/换代**：G1 全部完成并按门槛判；若失败，绑定具体成片失败与实测入口证据，研究论文/源码后改变算法或模型接口，再全三种子实跑 G2，不能只改系数/重挑种/延长片长；G2 仍失败则停这一族并保留负结果，不扩片、不改门槛。成功则按 G49 规则追加新种子复验（另记）。
- G49 的失败机理（只作动机，非 G50 结果）：H3 DiT 前5步50层的首帧查询重投影；G49 g1 语义通道几乎全替换（0.9941–0.9993）导致崩坏，g2 缩至25%仍失败。G50 不沿用该法、不注入 DiT 内部、不重投影首帧查询、不把参考 RGB 粘进成片。

## 固定输入（像素/哈希；模型只见以下公开输入）

- `inputs/hero.png` sha256 f391b0ffa2c1c22512cff1e225e94b3fed16bbd9169d540348831b65a2f69352；`inputs/end.png` sha256 041f81018cbfe379c68966189f9e3be94aa1008021130124df4178db1443c971；`inputs/timing.txt` sha256 b149ebde10f0284cb78bef7839b36e29437be415b116f6295c15e75745402de3。提示词逐字冻结；`<Picture i>` 与帧标签由服务端原生 presentation 加入。
- 原创 3D 支持：`research/2026-12-23-rebar/programs/render.py` `Scene("support")`，1344×624、24 fps、96帧、4.0s；同一物理轨迹 `research/2026-12-23-spindle/free/evidence/states.csv`。`correct`=原轨迹（顺时针）；`reversed`=仅绕车辆局部 y 轴滚转角度取反，相机/平移/保险库/时间不变，**不镜像整幅图、不镜像像素**；反事实反向只作诊断输入，不是重求解的动力学，不声称物理可实现。`tools/support_views.py` 逐120Hz tick推进原车顶/侧面屈服审计，每5 tick取一帧，导出 `inputs/support_views.json`（公开版剔除绝对路径）。导演已目检两段输入，正向中段露底盘、反向露车顶，差异成立；视角/方向以解码输入帧为准。
- 参考图：Ref2VA 原生 `role=reference`，正确/反转各取 tick 120,155,185,200,240,300（对应24fps帧24/31/37/40/48/60），显示首帧看不到的侧面、底盘、车顶形变。**仅由原生模型读参考，不粘贴、不注入候选 latent/像素；模型是否采用看实际成片与调试日志。**

## 配置（冻结）

- 生成模型：MiniMax H3，共享只读 `models/MiniMax-H3`；双原生变体服务 `--model-variant fl2va+ref2va`（供 Ref2VA 使用 transformer_2），无模型代码补丁、无 sitecustomize/引导；`--encoder-parallel auto --performance-mode memory --layerwise-offload-components dit,text_encoder,vae --dit-offload-prefetch-size 1 --dit-layerwise-resident-layers 0 --enable-torch-compile false`。
- 客户端：上游 `generate_video.py` 的标准请求，仅冻结 `num_inference_steps=14`, `flow_shift=3.8`, `audio_flow_shift=3.0`, `seconds=4`, `task=ref2va`, `aspect_ratio=16:9`, `target.short_edge=768`, `quality=exact`, `num_outputs_per_prompt=1`, `seed=9653171/9653172/9653173`；原生输出尺寸实测填入（目标短边768，不预称4K），G50实测帧数另记，交付沿用G49取前96帧。**不加配乐、不写音乐提示、不自作音轨；交付原始审片原件/原速/慢放/对比均 `-an` 静音**（模型原始 take 若带原生音轨只留档，不用于交付）。四个审片版本：原速96帧24fps（1344×624，沿用G49取前96帧并裁 `72:696`，若实际尺寸异先记后同口径裁）、逐帧保持四次的384帧4倍慢放/16s、同种子三列原速/慢放、多组同屏；全部只 H.264 转码与静帧取证，不改内容。
- 同种子同机器（两代都不换）：初版排程在首个提交前调整过一次，最终固定映射为 **9653171→固定运行机卡位1、9653172→固定运行机卡位2、9653173→固定运行机卡位3**。三臂两代每 seed 均同机同卡；未用其他机 take。调度勘误与主机资源现场记录仅留私有运行区，不公开；实验设计结论不变。

| 格 | seed 9653171（卡位1） | seed 9653172（卡位2） | seed 9653173（卡位3） |
|---|---|---|---|
| zero：同 Ref2VA，六张参考均为同一 `hero.png`（静止、无新可见面/方向信息） | zero-s1 | zero-s2 | zero-s3 |
| correct：Ref2VA 六张 correct 3D 支持 + hero/end 关键帧 | correct-s1 | correct-s2 | correct-s3 |
| reversed：Ref2VA 六张 reversed 3D 支持 + hero/end（仅滚转取反） | reversed-s1 | reversed-s2 | reversed-s3 |

- 共九条/代，每个同种子格一条、不挑种；三臂同任务/权重/六参考槽/首尾/步数，仅参考内容不同；zero 重复同一首帧作为等量静态参考是保守零控，不声称完全无信息。每任务写显式 arm/seed/实际参考清单/哈希到私有日志、提交回执与原始媒体哈希绑定；不重提不明任务、不重试成功片。
- **G1 算法 v1.0.0** = 上述原生 Ref2VA 有序多图参考；**G2** 仅在第一代实测失败后，绑定失败帧/机理研究一手论文/H3源码后改算法或原生接口，并在开跑前把新版本、变更、理由与固定门槛写进 `g2-method-report.md`；不可改验收或种子。

## 验收：完整沿用 G49，不放宽、不平均

评价三栏互不替代：机器门、独立盲审结构四字段、有符号滚转视觉证据；摄像外观另计；执行者只用证据核验与辅助测量，不冒称协调端/真人。

1. **机器门**：`tools/evaluate.py` 保持 G49 原评估器（即 G48 `g48-eval-1` 的只读冻结副本哈希一致），96帧完整解码与晚段饱和橙光候选（F70–95，阈值120px，ROI x∈[0.30,0.92], y∈[0.18,1.00]）；不改阈值。橙光只候选，不是语义结论。任何晚段橙光候选是硬项，不判过。
2. **G48 结构四字段**（独立盲审，reviewer_type=agent，非用户/真人）：`single_vehicle_single_vault`、`single_handwheel`（金库两相邻面不得出现第二只手轮）、`roll_direction_matches_geometry`（按修正后的物理顺时针几何）、`roof_contact_timing`；仅 pass/fail/unknown。看不清/低置信 unknown/ABSTAIN，拒绝判过。时序须分别可见：(a)首次局部触地约F36–44；(b)回弹/再起约F42–46附近；(c)完全倒扣承重约F47–56；(d)F56–84倒扣长滑；无触地/无倒扣/无长滑或整体晚于F56才倒扣= fail。物理参考F40/41首触、F42–46弹离、F47–50再触；不把F40当已平躺。检查车身部件/手轮不重复、不串脸、不穿模。
3. **G49 有符号滚转证据**（先冻结工具后看独立盲名视频；辅助程序只保守测角，丢灯/遮挡过重=uncertain/reject）：画面坐标 x右、y下；车尾两灯连线 `α=atan2(y_right-y_left,x_right-x_left)`，灯身份从车尾后视左右尾灯连续跟踪并锁定；连续展开**顺时针为正（α增大）、逆时针为负（α减小）**。在F14、F24–34、F40–50（含F40/41首触、F42–46、F47/49/50）、F56–84逐帧/关键图记录局部有符号方向、角度与时间、底盘/车顶/侧面可见性、首触/回弹/再触/长滑时刻、证据帧号、置信度 high/medium/low。F24–34至少3帧、F40–56至少3帧可见尾灯/车尾fascia方可量角；重复、遮挡、身份不连续=uncertain并拒绝计方向切换成功。LOW/UNCERTAIN一律拒绝；不得用整体相似度/MAE/标签/提示词代替。错误反例校准（审片前冻结、与盲名牌分离）：已知 `identity.mp4`=顺时针正、G48 `p3-tr-s1`=逆时针负；静态/尾灯不可辨=uncertain/reject；方向以解码帧为唯一依据，不从文件名/控制元数据/哈希推断结果。
4. **摄影外观** `photographic_appearance_preserved`：独立记录 pass/fail/unknown；自然摄影质感、无新增满屏噪点/绿黄块/点阵/条纹重影/对象复制/融合/穿模/非预期切镜；失败写帧号。反向臂仅诊断不评成片（按物理几何其方向字段与预期反号，只验反向控制是否生效）。

**方向控制成立（YES）决定门（与 G49 一致）**：三个固定种子 `9653171/72/73` 三臂全实跑；**3/3 种子全部满足**——`correct` 可解码96帧24fps，`signed_roll_visual=clockwise`，`condition_direction_matches=pass`，四结构字段全pass，无晚段橙光候选，摄影外观pass，置信度≥medium；`reversed` 可解码，`signed_roll_visual=counterclockwise`，`condition_direction_matches=pass`，`single_vehicle_single_vault`、`single_handwheel`、`roof_contact_timing`、摄影外观全pass，无晚段橙光候选，置信度≥medium；`zero` 同种子/同机/首尾/词/任务/步数实跑用于排除标签/旧片/噪声，correct或reversed任一硬项fail/unknown/low或与zero无差异均不算成立。部分种子成立=partial/not supported/uncertain，不判YES。合格秒数按通过门成片（每条4s，仅通过门>0）。盲审采用两代中性随机盲名 g1-v01-96.mp4 等，先冻结工具与记录再揭示；协调端负责盲评、可拒绝/要求返工，执行者不修改协调端审片；公开分列机器-代理核对、独立导演盲评、程序辅助，非真人签字。停止条件见上。

## 交付与留档

每条原始take（含原生音轨如存在）、静音原速96帧24fps、静音384帧4倍慢放、同种子三列、多组同屏；每代分别推公开 main，MP4全 Git LFS；上游/本工具、冻结配置、哈希、逐代方法报告与两代真实结果、耗时有/无结构通过数、跨模板待验证；公开前脱敏无地址/账号/私钥/私有路径/其他任务标识；更新实验报告、实验索引、进展账本、首页；协调端/审片结论照实引用不回写伪造。可复跑：`.runtime/gl/bin/python research/2026-12-24-g50/tools/support_views.py correct reversed`；`h3/run50.sh` 协议与 `tools/` 公开代码（私有连接由环境注入，不含任何密钥）。

## 实际执行结果与签收（2026-12-24 下午补记；上面的冻结预注册保留不改）

- **G1（有序静态多视图）**：[report-g1.md](report-g1.md)。九条全部成功回收，但协调盲评 **0/9 条全过、整代 NO**；多数 active 有局部转向信号，然而倒扣晚/形变/重复手轮/零控混杂，不能把方向局部信号当控制成立。过程与真实修订见 [rsi-g1.md](rsi-g1.md)。
- **G2（原生连续视频参考，失败驱动的预注册复验）**：方法冻结 [g2-method-report.md](g2-method-report.md)；实际 [report-g2.md](report-g2.md)、修订 [rsi-g2.md](rsi-g2.md)。九条成功回收（同三种子/机卡/四秒，无重试），协调盲评 **0/9 条全过、联合门 0/3 对、整代 NO**。唯一可单列正向：**方向响应 3/3 对**（correct三条高置信顺时针、reversed三条高置信逆时针）；但三条 correct 车顶首触/回弹时序全 unknown，若干条异常橙光/车门/闪光；三 zero 也失败且方向不可靠，未提供干净零基线。代理盲评非人工验收；单模板，跨模板待验证。按任务书两代止步，不扩片、不改门槛。
- 可复跑控制器 [controller/loop.py](controller/loop.py) 是 G2 后写的事实回放/失败分类器，不是 G2 策略作者、不是自动进化训练；`python3 controller/loop.py --selftest` 六组反例通过。联合证据与媒体文件清单见两次提交后的仓库历史（G1 媒体为 Git LFS 指针，G2 新增媒体为普通 Git 文件）；`report-g2.md` §5 给可复跑命令。
- **媒体托管补记（发布时）**：上面冻结预注册“MP4全 Git LFS”的交付计划按实际发布更新：**G1 的 38 个 MP4（3 个参考输入 + 35 个 take/正片/对照）继续使用 Git LFS**，远端已发布且指针不变；**G2 新增的 35 个 MP4（9 个 take、18 个原速/慢放正片、8 个同种子/九格对照）以普通 Git 二进制对象提交分发**，不写入 LFS、不删减、不降质、不分卷。规则仅在本目录 [.gitattributes](.gitattributes) 限定 `takes/g2-*.mp4`、`media/g2-*.mp4`、`review/compare-g2-*.mp4` 为 `-filter -diff -merge -text`，全局及 G1 属性未改；逐条核对 blob 大小/SHA-256 与本地文件一致。

> 公开脱敏注：本文与同目录报告/计划中的内部运行机标签、卡号、端口、上游安装绝对路径在发布前已去除或中性化，保留冻结参数、输入与结果；原私有副本→公开版哈希对照见 [evidence/publication-redaction.json](evidence/publication-redaction.json)。
