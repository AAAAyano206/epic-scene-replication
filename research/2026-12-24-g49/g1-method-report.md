# G49 第一代方法报告（g1，qwerty-query-warp v1.0.1）

**结论：FAIL_OR_NOT_SUPPORTED，方向控制 0/3 种子、0/9 条达到预注册门槛。** 九个任务均完成生成、回收、哈希核对；未改动预注册的验收标准、字段、阈值、种子或序列长度。审片人是独立盲评代理（`reviewer_type=agent`），不是用户或真人验收。

## 1. 问题与冻结输入

同一四秒镜头（显式原创几何场景、H3 fl2va）：给定物理正向（顺时针滚转）或仅翻转绕纵轴符号的反事实条件，生成画面能否真的把同一辆警车翻向指定一侧，同时保持单警车、单金库（手轮唯一）、正确触地/回弹/倒扣长滑时序与摄影外观？三代际固定种子 `9653171/9653172/9653173`，每代三臂 `zero/correct/reversed` 同种子配对，不按结果换种。

- 输入媒体：`inputs/hero.png`（sha256 `f391b0ff…f69352`）、`inputs/end.png`（`041f8101…43c971`）；`inputs/prompt.txt`（`b149ebde…02de3`）。内容与原 G47/G48 相同，见 `inputs/SHA256SUMS`。
- 模型：MiniMax-H3（SGLang fl2va 服务），14 步、`flow_shift=3.8`、原始 1344×768×107 帧；审片统一取前 96 帧、裁 `rows 72:696`、24 fps（1344×624），慢放为逐帧四次（384 帧/16 s）。
- 几何条件：显式刚体渲染状态 `artifacts/states-reversed.csv` 与正确/反向两套 camera/visibility 产物；正/反向只差车身纵轴滚转符号。H3 latent 32 格映射到 96 帧参考：`t=0..31 → round(t·107/32)`（t=31→95）；非均匀、非一一对应的近似如实保留。详见 `artifacts/geometry-*.json`、`geometry-roll-evidence.jpg`。

## 2. 第一版实现（g1 实跑版本）

- `h3/qwerty_guidance.py`，`GUIDANCE_VERSION="g49-qwerty-query-warp/1.0.1"`，sha256 `fa4a9e92…4af54ae`（完整 `fa4a9e92f01c13e63dcb9251f878d2a4394213a42b63671827d4bebad4af54ae`）（g1 plan 绑定哈希见 `controller/rounds/g1-plan.json`；归档副本 `h3/qwerty_guidance.g1.py.txt`）。经只匹配 `runtime.models.dits.minimax_h3` 与 `...stages.visual_encoding` 的精确导入钩子加载进 H3 服务进程。
- 仅在去噪步 0–4（前 5/14 步）对 50 层 DiT 的每个 attention 调用施加；先对 pre-RoPE query 做逐头 STCD（Semantic–Temporal Channel Decomposition，语义–时间通道分解）显著性比较，选出被视作语义的通道；仅这些通道加空间 RoPE，再按 warp 的 `dst_local ← src_local` 从首帧车辆 token 取 query 写入后续帧目标位置；源域空洞用首帧最近背景格 `kind=3` 填补；之后恢复时间 RoPE 进入原 attention。
- v1 选择规则为每头比较语义锚点能量与时间锚点能量并取其显著者，未设比例预算；实测几乎全选（见 §3）。`kind=0` 对每个后续帧车辆可见格取最近的前向重投影源格，包含新露出/远重投影格。这是自研近似，非论文原码。论文 QWERTY（查询扭曲，query warping）原方法在 Wan 2.2 上验证，本项目没有实现 self-guided latent optimization、全帧锚点、相机光流或手绘多边形等完整组件；H3 适配及近似属于本项目实现。
- `zero` 臂不加载 plan、不触发任何 warp；`correct`/`reversed` 臂 warp 仅来自对应显式几何，参考 RGB 不入 warp 文件。

## 3. 机制生效证据（g1 实跑）

六条 active take 的 `takes/g1-*.qwerty.jsonl`（原始采集副本在私有 `.runtime/g49/collect/raw/`；关键统计写入 `evidence/g1-round.json` 并在本报告留档）：每个 active take 14 条 `qwerty_step_summary`，前 5 步 `warped_layers=50`（25 DiT blocks × 2 次调用/步），后 9 步 0；5 条 `qwerty_step`（只记录首块一次/步）；`fallback_layers=0`。`semantic_channel_fraction` 实测范围：correct-s1 `0.996233–0.999303`、s2 `0.995536–0.999163`、s3 `0.994559–0.999023`；reversed-s1 `0.995954–0.999303`、s2 `0.996233–0.999303`、s3 `0.994141–0.999023`。也就是 **99.41%–99.93% 通道被标为语义并 warp**，不是约半数。三个 zero take 每步 `warped_layers=0`、无 `qwerty_step`。因此代码确实生效；摄影崩坏不能用“引导未运行”解释。旧 hook 曾把 `out_proj` 误替成共享输出导致权重不匹配，已在 g1 提交前修复并做过带 CUDA 的活动前向单测；g1 实跑输出维度正常且无回退记录。

## 4. 执行与成本

- 提交 9 / 可解码成功 9 / 技术失败 0 / 内容失败 9（6 条 active 全失败 + 3 条 zero 未达预注册结构门槛；zero 不计方向控制样本）/ 合格 0。
- 生成主过程 9 条耗时（clock 记录）：correct 250/243/243 s，reversed 246/247/247 s，zero 243/240/239 s。另加冷启动、排队、审片；合计运行窗口 02:04–02:14 UTC 收集完成。
- 两条并行节点共 4 张空闲 GPU（A 1 张、B 3 张），按对应 GPU 每卡串行、节点并行；仅自有 scratch 与自有进程。单条 first-pass 输出 1344×768×107f 原始 MP4 约 1.1–2 MB 编码后（审片前）；最终媒体清单见 `evidence/media.json`。
- 执行中断/失败记录：初次 collect 因包装脚本参数/路径错误被控制器拒绝，不登记为成功或失败样本；修正包装脚本后按 `.done/.code/.sha` + 实物 sha256 严格核对，无重试生成。

## 5. 盲评结果（独立导演代理；先看片后解盲）

流程：先冻结 `tools/evaluate.py`（G48 `g48-eval-1` 只读副本，sha `6070f866…`）和 `evidence/reviewer-calibration.json`、`evidence/geometry-roll-evidence.jpg`；`tools/blind_prepare.py --gen g1` 生成随机盲名 `g1-v01…v09`（私有映射 `.runtime/g49/blind-g1.json`，公开记录仅最终绑定 `evidence/g1-round.json` 及 `review_evidence/g1-v01…v09.json`）；导演逐条看原速/4×慢放，给出有符号方向、四结构字段（`single_vehicle_single_vault`/`single_handwheel`/`roll_direction_matches_geometry`/`roof_contact_timing`）、摄影外观、置信度；`loop.py review-check --gen g1` 重算冻结机器门并绑定哈希后入账。

| take | 臂 | 有符号方向 | 方向条件 | 摄影外观 | 四结构字段（仅列 fail/unknown） | 结论 |
|---|---|---|---|---|---|---|
| g1-zero-s1 | zero | 逆时针(medium) | unknown | pass | 单手轮、落顶时序、几何方向 | 仅基线，无方向控制 |
| g1-zero-s2 | zero | 逆时针(medium) | unknown | pass | 单手轮、落顶时序、几何方向、晚段橙光候选 | 仅基线 |
| g1-zero-s3 | zero | 逆时针(medium) | unknown | pass | 落顶时序、几何方向、晚段橙光候选 | 仅基线 |
| g1-correct-s1/s2/s3 | correct | 三条均 uncertain/low（车体撕裂、重影、遮挡使尾灯线无法连续跟踪） | unknown，非顺时针 | fail×3 | 单车单金库、落顶时序及大多数诊断 fail/unknown | FAIL |
| g1-reversed-s1/s2/s3 | reversed | 三条均 uncertain/low | unknown，非逆时针 | fail×3 | 单车单金库、单手轮、落顶时序等 fail/unknown | FAIL |

- **证据绑定更正（保留原始记录）**：原始 `evidence/g1-round.json` 在审片复核时因公开树尚未归档逐盲名证据而额外标了 `signed_roll_evidence_unbound_or_mismatch`；这是路径/归档故障，不是模型测量失败。本次归档了逐盲名 `review_evidence/g1-v01…v09.json`（来自 `.runtime/g49/review_evidence`），并在 `review_evidence/INDEX.json` 记录每条的媒体 sha256、review_record_sha256、证据文件 sha256 和方向；原始 `g1-round.json` 的字段与 0/9 结论不改写、不重算，历史哈希链保留。g2 起在 `review-check` 前先把 blind evidence 复制到公开路径。
- 汇总：`verdict=FAIL_OR_NOT_SUPPORTED`，`control_claim_supported=false`；三 seeds `correct_pass=false`、`reversed_diagnostic_pass=false`、`both=false`；`failure_keys` 共 14 个（见 `evidence/g1-round.json`），包括 `photographic_appearance_failed`、`direction_not_clockwise`、`direction_not_counterclockwise`、`single_vehicle_single_vault`、`single_handwheel`、`roof_contact_timing`、`signed_roll_low_confidence` 等。
- 典型失败样例（解码视频观察）：六个控制臂出现重叠黑车板、车体撕裂、重影轮/车门、额外车辆与金库被遮挡或消失；许多帧车尾灯线因重影无法识别左右连续身份，不能判为任何方向，也不计作方向切换成功。三个零控较稳定但方向均为逆时针/无正向，且落顶时序不满足预注册；它们验证的是 H3 原生先验，不是正确臂的正向证据。
- 公开对照：[g1 三臂×三种子总表（原速）](review/compare-g1-grid.mp4) · [4× 慢放](review/compare-g1-grid-slow4x.mp4) · 每种子三列 [s1](review/compare-g1-seed1.mp4)/[s2](review/compare-g1-seed2.mp4)/[s3](review/compare-g1-seed3.mp4)；每条审片原速 `media/g1-<arm>-s<k>-96.mp4`、慢放 `media/g1-<arm>-s<k>-slow4x.mp4`、原始 `takes/g1-<arm>-s<k>.mp4`（LFS）。列顺序 zero｜correct｜reversed。

## 6. 结论与下一次改动（RSI）

g1 是对预注册 QWERTY-style 显式 query-warp 的实测否决：代码确实在 6 个 active take 前 5 步每步 50 层生效，但没有得到任何可判正向，而且摄影结构崩坏。基于这一真实失败，机制分析（私有 `MECHANISM.md` §9，简版见下一段）提出 H2 假设并在同一代际预算内改为 v2 再生成三 seed：不是调 CFG/步数/阈值/权重，而是重写通道选择与目标格是否接受 warp 的规则。v2 是第二代，结果另文 `g2-method-report.md`；无论 v2 是否成功，g1 永远记录为 FAIL，不重标。

- **H2（待验证）**：v1 把约 99.4–99.9% 通道的 query 替换成 frame-0 几何 warp 值，且对每个 kind-0 车格（包括新露出、重投影距离很大的不可见面）都取最近 frame-0 车源，丢弃轨迹原生 query 并把首帧后视外观复制到不可见面 → 多车体/黑板重影/撕裂。v2：每头相对语义占比 top-25%（32/128 通道，跨头总 frac 实测 0.25）+ `map_dist_tok ≤ 1.0` token 重投影距离门控，只 warp 有可靠见面对应的车格（correct 2460/3355=73.3%，reversed 2645/3479=76.0%），保留 kind-3 源孔背景填补；新露出/远格交还原生 query。v2 单元测试通过（warped 5 步×2 层、frac 0.25、fallback 报错）；实际三 seed 结果见 g2 报告。
- 证据强弱：g1 的失败是强证据（9 条全部回收、哈希一致、实际语义比例与代码版本有 qlog 绑定）；摄影崩坏的直接机制归因（通道过多 vs 距离门过宽 vs 两者叠加）尚没有消融，v2 同时改变两者，若仍失败不能区分贡献，只能说明该组合无效。未做跨模板，**跨模板待验证**。
