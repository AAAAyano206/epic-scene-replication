# G47 可继续研究控制器（evidence-bound loop）

## 它做什么 / 不做什么

- 把一轮输出（必须三片：同种子 9653171/2/3）绑定到**真实文件 sha256、真实解码帧数、真实像素探针、逐种子评审、代码门禁**，再按固定验收门禁判 `REJECTED / ACCEPTED / ABLATION_ONLY`。
- **不能凭外部传七个 true 晋级**：`record` 不再接受 flags 参数，只接受 observation 文件；非自动门禁必须来自评审文件，评审文件须声明三角形色的 sha256 且与真实文件逐字一致；自动门禁用探针测量值。缺项/未知/字符串/数字/null → 不放行（`REJECTED` 或 `ABLATION_ONLY_NOT_FOR_PROMOTION`）。
- 验收标准（`GATES`）保持原有七项，不增不减：`frames_96`、`identity_unique_car_vault`、`vault_handwheel_unique`、`flip_direction_and_roof_chassis_visibility_correct`、`timing_within_tolerance`、`no_unsourced_glow`、`beats_zero_update_ablation`。控制器只是把每项变成**机械可核验或明确未知**。
- 全种子 AND：`all_seed_AND[g] = 所有三颗种子都通过`；单颗种子失败即整轮失败，不能靠均分/总分掩盖。`per_seed` 保留每个种子每项布尔与测量。
- mechanism 轮还必须通过 `gate.py` 的代码门禁（归一化 AST 必须产生真实机制差异，非仅常量/名称）；g001→g002 返回 `REJECT_TUNING_ONLY`，g002→g003 返回 `PASS_MECHANISM_DIFF`。ablation/control 类别永不 `ACCEPTED`。

## 文件与复跑

| 文件 | 作用 |
|---|---|
| `gate.py` | AST 归一化比较；`evidence/gate-g001-to-g002.json`（REJECT_TUNING_ONLY）、`gate-g002-to-g003.json`（PASS_MECHANISM_DIFF） |
| `probe.py` | 真实视频批量探针：sha256、帧数、晚段橙色像素最大簇（672×312 ROI）、与 bare 同种子及 G44 参考的 MAE；输出 `evidence/probe-<round>.json` |
| `loop.py` | `status / next / gate / record / revise`；校验、逐种子裁决、证据驱动策略修订、下一步建议 |
| `policy.json` | 失败键→假设规则（由实际门禁键匹配），`min_gain_px=1.0`、`orange_flag_px=120`，`revision_log` 与版本 |
| `state.json` | 当前记录：g001、g002、bare（及随后 g003），绑定 sha/评审/门禁/探针 |
| `reviews/agent-*.json` | 代理逐种子目检记录（`role: agent`，非人工验收）；绑定三片视频 sha |
| `evidence/obs-*.json` | 给 `record` 的观察记录，只引用真实证据文件 |
| `tests/test_controller.py` | 20 个反例/绑定测试（见下） |

复跑测量（在仓库根目录，Python 用 `.runtime/splats/env/bin/python`）：

```
.runtime/splats/env/bin/python research/2026-12-23-identity/controller/probe.py \
  --round g003 --out research/2026-12-23-identity/controller/evidence/probe-g003.json
python3 research/2026-12-23-identity/controller/loop.py record \
  --obs research/2026-12-23-identity/controller/evidence/obs-g003.json
python3 research/2026-12-23-identity/controller/loop.py next
python3 -m unittest discover -s research/2026-12-23-identity/controller/tests -v
```

## 自动门禁与人工代理分工

- `frames_96`：自动，**只取本种子自己的探针条目**（`videos[sfx].decoded is True`、`frames==96`、`decoded_frames==96`、`measurements[sfx].decoded_frames==96`）；绝不以第一粒种子帧数代其它种子；缺失/错误→false。
- `no_unsourced_glow`：**评审明确 false 为粘性否决，低橙色阈值不能把它翻成 true**；只有没有 false 否决、且 `late_orange_max_px < orange_flag_px` 时自动 true，否则需明确 true 评审；缺评审→false。橙色像素统计只是候选亮斑探针，不宣称自动判断“有源/无源”；这是仍需人/协调端目检的部分。
- `beats_zero_update_ablation`：自动，要求每颗种子 `gain_vs_bare_px >= min_gain_px`；未知/缺测量→false。阈值是控制器的操作化门槛，写入 policy，不是修改验收标准。
- `identity_unique_car_vault`、`vault_handwheel_unique`、`flip_direction_and_roof_chassis_visibility_correct`、`timing_within_tolerance`：只能由 `reviews/*.json` 的逐种子显式布尔给出（`role ∈ {agent, coordinator, human}`）；任一 reviewer 给 false 即粘性 false，后续 reviewer 不能把 false 洗成 true（同一评审运行内）。
- `code_gate`：mechanism 轮必须提供**真实代码实物** `constraint_path + constraint_sha256`（磁盘文件存在且 sha 匹配，缺失/不匹配即 `EvidenceError`），且代码门禁证据路径+sha 的 `candidate_sha256` 与约束文件、`PASS_MECHANISM_DIFF` 三者一致；无代码门禁证据→code gate 不通过。
- 探针完整性：必须恰有 `videos` 三条（suffix 3/4/5），每条 `seed` 必须等于 9653171/9653172/9653173、`sha256` 必须与原片一致；缺条目、重复/缺后缀、种子或 sha 不匹配、`measurements` 不全、或无 `reference.path` 相对路径→`EvidenceError`。探针 JSON 的 reference.path 必须是仓库相对路径（无 `/Users/`、`/mnt/`）。
- 回执脱敏：`*/outputs/*.receipt.txt` 已替换为 4 行短摘要（job id、model、reported_status= failed/progress/size/seconds、`internal_paths_removed=true`），删除内部 `/mnt/...` 栈路径；原片另由探针解码/哈希核验。
- 仍需代理的步骤明确放在 `next.still_needs_agent`：设计新机制、提交三卡、运行评审、逐轮推 main；控制器不生成视频、不替代人类验收，也不凭分数自动发布。

## 证据驱动的策略修订（已实际发生，且用于下一代）

- policy v1：按真实失败键匹配的规则集合（初始固定规则文字）。
- 记录 g001 后：`revision_log` v2 触发 `g001:beats_zero_update_ablation(max_gain_px=0.150<min_gain_px=1.0)`，**新增** `counterfactual-control-v2`（priority 20）：当每颗种子相对零更新对照的增益都低于门槛时，禁止把画面观感归功于机制；下一步必须给出结构性控制点改变，并报告逐种子 against-bare MAE 与参考增益；同机制只改强度/名称只登记为消融。
- 记录 g002 后：v3 触发 `g002:beats_zero_update_ablation(max_gain_px=0.115<min_gain_px=1.0)`，同一规则被替换为最新证据版本；`next` 的 actions 由实际 failed gates 选择：`counterfactual-control-v2`、`vault_handwheel_unique`、`flip_direction_and_roof_chassis_visibility_correct`、`timing_within_tolerance`、`no_unsourced_glow`。bare 记录为 `--no-policy-update` 的对照，不额外改策略。
- 反例测试 `test_policy_is_revised_by_evidence_and_changes_next`：同一状态修订前后 `proposals` 确实不同且版本+1；若只失败方向门禁而增益达标，则不触发控制规则修订。`test_next_uses_actual_failure_keys` 确认失败键为 `vault_handwheel_unique` 时不会生成 `no_unsourced_glow` 的建议（修掉初版键名错配）。`test_strong_total_cannot_hide_single_seed_regression` 构造三粒总增益很高但仅种子5增益失败的情形，仍 `REJECTED` 且只失败该项。其余：字符串 `"false"` 被拒、篡改视频 sha 被拒、缺评审→未知 false、删测量→未知 false、消融类别永不 ACCEPTED、代码门禁区分仅调参与新机制；`test_first_seed_frames_do_not_cover_later_seed`（种子4帧数 95 不会被种子3的 96 掩盖）、`test_incomplete_probe_video_list_rejected`、`test_probe_seed_mismatch_rejected`、`test_low_orange_cannot_override_explicit_review_veto`、`test_mechanism_requires_real_code_artifact`、`test_probe_files_have_no_absolute_local_paths`、`test_g003_measured_gain_does_not_hide_review_veto`。

**注意**：策略修订在记录 g001/g002/g003 时由真实探针数值自动落盘；`controller/policy.json` v4 与 `controller/state.json` 是最终口径。g003 记录后 `next` 指出的是 `late-glow-v4 / vault_handwheel_unique / flip_direction_and_roof_chassis_visibility_correct / timing_within_tolerance`，不是成功结论。

## 当前裁决（controller/state.json）

- g001 `REJECTED`：`vault_handwheel_unique / flip_direction_and_roof_chassis_visibility_correct / timing_within_tolerance / no_unsourced_glow / beats_zero_update_ablation` 失败；`frames_96=true`、`identity_unique_car_vault` 的代理目检为 true 但代码门禁缺失且其他项否决。
- g002 `ABLATION_ONLY_NOT_FOR_PROMOTION`：代码门禁 `REJECT_TUNING_ONLY`；同样多项失败。
- bare `ABLATION_ONLY_NOT_FOR_PROMOTION`：零更新对照；自身亦有重复手轮/亮斑/时序问题。
- g003 `REJECTED`：机制门禁 `PASS_MECHANISM_DIFF`（g002→g003）；自动探针 `frames_96=true`、`beats_zero_update_ablation=true`（参考改善 +1.539/+1.554/+1.708 px，相对 bare MAE 约 5.1–8.4），即 LRAG 首次有可测因果增量；但 `vault_handwheel_unique=false`（g003-3 F56、g003-4 F24 重复手轮）、`flip_direction_and_roof_chassis_visibility_correct=false`（时点/朝向仍错）、`timing_within_tolerance=false`、`no_unsourced_glow=false`（g003-4 430 px、g003-5 320 px 触发，-5 F84 目检亮斑）——全种子 AND 下 **REJECTED**。记录后 policy 升至 **v4**：因 `no_unsourced_glow` 追加 `late-glow-v4` 规则（priority 15）；`next` 的 actions 变为 `late-glow-v4 / vault_handwheel_unique / flip_direction_and_roof_chassis_visibility_correct / timing_within_tolerance`。
- 策略修订日志最终为 v1→v4：v2/v3 由 g001/g002 的增益不足触发 `counterfactual-control-v2`；v4 由 g003 的亮斑失败触发 `late-glow-v4`；每一步都绑定真实 probe 数值与评审 sha。


## policy v5：高增益重影的证据驱动退役（g004 之后）

- 触发签名：`kind=mechanism`；三粒实测 `gain_vs_bare_px` 均 ≥ `PROXY_GAIN_RETIRE_PX=5.0`（g004=7.676/9.043/9.695）；同时至少 2 个审片几何/实例门失败。`revise_policy` 自动升到 **v5** 并追加 `visual-fidelity-v5`（priority 30），把高增益当“代理奖励被攻破”的证据而非进展：**退役 reference-latent pull（LSRA），不重复不微调**；回到 g003 LRAG 父本改其他控制机制；在把所有旧规则的建议前加 `v5 retire-LSRA guidance` 警示。
- 反例：g003 的 gain 1.539/1.554/1.708 <5.0，不触发 v5；g004 即使 `beats_zero_update_ablation=true` 且 `no_unsourced_glow=true`（橙光峰值 14/45/39 <120），四道审片门全 false，verdict 仍 `REJECTED`。`test_proxy_gain_cannot_hide_review_veto`、`test_high_gain_ghosting_revises_policy_and_next_hypothesis`、`test_g004_proxy_gain_cannot_hide_review_veto` 等 20 项测试全 OK（含 `test_receipts_and_published_evidence_have_no_internal_absolute_paths`、`test_sanitize_redacts_receipt_but_keeps_short_summary`）。
- `record` 之后 `state.json last_round=g004`；`next.actions` 首项 `visual-fidelity-v5`，其余 `vault_handwheel_unique` / `flip_direction_and_roof_chassis_visibility_correct` / `timing_within_tolerance` 都带退役警示。下一轮 g005 按此执行（g005 源码见 `../g005/`，结果见其 README）。
- 评审门、帧数、对照基线、最小增益阈值（1.0 px）均**未放宽**；新增的 5.0 px 只是“研究策略何时退役被攻破机制”的触发阈值，不是验收标准。


## 每轮自动脱敏（固化，不只手工一次）

- `controller/sanitize.py`：从 `*/outputs/*.receipt.txt` 提取 job id/model/reported_status/progress/size/seconds，重写成 4 行短摘要，删除内部 `/mnt/...` 路径、URL 与主机信息；幂等，可重复运行；末尾扫描所有回执、probe JSON、review JSON 和 obs JSON，若残留 `/Users/`、`/mnt/`、`sfs_turbo` 则非零退出。
- `.runtime/g47/fetch.sh` 在每轮下载完自动调用 `controller/sanitize.py`，所以 g004 之后的 g005 及以后每轮都自动脱敏；controller 测试也检查所有已发布回执/探针/评审/obs 不含这些内部前缀。探针 `reference.path` 为相对 `.runtime/g47/stage/clips/identity.mp4`；probe 文件本身哈希变化会由 obs 重新绑定后再 record。

## policy v6：等价失败升级为研究策略指令（g005 之后）

- g005（LSMA 潜空间 MSE 损失项）三粒 gain over bare 1.497/1.635/1.683 px、橙光 15/468/203 px、四门失败 `vault_handwheel_unique / flip_direction_and_roof_chassis_visibility_correct / timing_within_tolerance / no_unsourced_glow`。旧的 `no_unsourced_glow` 触发只会再追加一条同义 glow 规则；新增 `_equivalent_mechanism_revision` 检测：同为 mechanism、失败键集合相同、逐粒 gain 与之前某轮差 ≤ `EQUIVALENCE_MAX_GAIN_DIFF_PX=0.25` → 判为等价失败。
- g005 与 g003 逐粒增益差 0.042/0.081/0.025 px（max 0.081）→ 触发 `g005:equivalent_failure_vs_g003`；**不再新增 late-glow-v6**，而是追加 priority 40 的 `research-strategy-v6`，`next.actions[0]` 带 `directive:true`：冻结参考潜空间距离锚点家族（LRAG 梯度 / latent-MSE / 直接 LSRA 都不得再调参）；下一假设必须换控制时刻表：语义原型保持同刻，仅把 owner-cell 局部几何锚点读参考的时间索引前移 W=12 个 latent 时间格（**当时误标为‘帧/约0.5 s’，单位错误见下节纠错**），并事前写出可证伪预测（时序改善且 uniqueness 不退化）。
- 策略重放：`python3 replay_policy.py` 从初始 6 条规则 + 已记录 g001–g005 证据确定性地重算到 v6；旧 policy 归档在 `policy-pre-replay.json`，不改变任何裁决/验收门槛。测试新增 `test_equivalent_failure_revises_strategy_not_another_rule`（含 g004 高增益重影为反例、失败键略变不判等价），现 **26 tests OK**。

## 非驻留有界循环入口（`bounded_loop.py`）

- 用法（同一会话由代理按 tick 调用；不需要常驻进程）：
  `python3 bounded_loop.py init --loop-id g47-bounded-v1 --start-round g006 --parent g005 --max-rounds 2 --max-hours 0.5`
  `python3 bounded_loop.py tick`（每次只推进一步后退出；`status` 只读查看）。
- 状态：`controller/loop_state.json`（tmp+`os.replace` 原子写），锁 `loop_state.lock`（flock 非阻塞，并发 tick 返回 `busy`）；预算同时有轮数（每次真实启动扣 1）与壁钟 deadline；到界不再启动，`status=budget_exhausted`。
- 状态机：`new/awaiting_agent_candidate → gate_candidate（gate.py PASS_MECHANISM_DIFF + sha 核对）→ 上传并核远端 sha → 三卡幂等启动（已有 logs/<name>.receipt 的名字绝不重发）→ launched → tick 轮询 guides/.sampled → 全 sampled 后 fetch.sh（含脱敏）+ probe.py → awaiting_agent_review → 代理写 reviews/agent-<round>.json → build_obs + loop.py record（绑定三片 sha/种子/评审/代码门禁）→ 策略修订 → 生成下一轮作者任务书或预算停止`。
- 幂等重启：重启后的 tick 读状态；上传/启动/回收/记录都以远端 receipt、本地文件或 state marker 判定；`recorded_obs_sha` 相同不重复 record；等待中的轮次只轮询不重发。若客户端非零退出但 `.sampled` 存在则视为已回收，不重提；receipt_only 长时间无进展就停在 waiting 等代理诊断，不自动烧新任务。`poll_remote` 解析 queued/receipt_only/sampled 三态（有单测）。
- 真实使用：g006（TW-LRAG）由本入口 `init+tick` 于 23:05:45 启动三卡，预算 2 轮/0.5 h；随后 tick 仅轮询。测试：`tests/test_bounded_loop.py`（init 幂等与无 tmp 残留、轮数耗尽不触发外部调用、壁钟到期、poll 三态解析、三粒未全 sampled 不重提/不提前 fetch）。
- **入口不做的（必须代理/协调端）**：发明并写下新机制 `constraint.py`、逐粒目检写审片 JSON、独立复核/人工验收、判断跨模板价值。`NEEDS_AGENT`/`still_needs_agent` 每次 tick 明确返回这些环节；它是可重复的半自动研究流程，不是全程序无人值守自动发现系统。


## 纠错：g006 的时间轴单位与因果父代（2026-12-23 23:09，协调端代理复核；本轮用户未审片/未代码接力）

- **事实**：H3 `encoded.shape=[32,24,42]`；g006 取 `f_ref[t+12]`，末 12 格（t≥20）钳到 t=31。这是 **latent 时间格**，不是放映帧/源帧，不得写成“提前 12 帧/0.5 秒”。g006/constraint.py 保留原字节，sha256 `45da9b679b929ae83d42c6f003189dcae79140b5143e506918aa3f487e5f1d88`；源码注释中的 `~0.5 s` 是历史误标，在 g006 README 与本节标明更正。
- **因果父代**：g005 = g003 + 潜空间 MSE；g006 从 g003 复制且不含 MSE → g006 vs g005 不是单变量；**g006 的因果父代应为 g003**。`gate-g003-to-g006.json`（PASS_MECHANISM_DIFF，逐粒增益差 ≤0.115 px 对 g003）取代启动时记录的 `gate-g005-to-g006.json`；obs-g006/review 已按 g003 父代重新绑定记录。g006 仍判 REJECTED，失败键不因父代修正改变。策略重算至 **v7**（`g006:equivalent_failure_vs_g003`，rules 末尾 `research-strategy-v7`，priority 40，directive=true）；归档/重放脚本可复算。
- **真实编码证据**（worker 实际源码，不是推断）：`minimax_h3/reference_encoding.py::minimax_h3_encode_reference_video_rows` 注明 VAE `clip_length=17 / token_drop=3`、17 帧→5 latents、`107 frames -> 32 latents`；`minimax_h3_video_vae/klvae.py::encode_temporal`：`tokens_chunk_size=ceil(17/vae_ratio_t=4)=5`，`pad_size=(-107)%17=12`（复制末帧补齐 119 帧），7 chunks→35 tokens，`z=z[:,:,: -3]`→32。**结论限于 chunk 次序与补齐/裁剪结构**；精确的 per-token 源帧中心、与 96 帧审片截取的映射尚未实测，不宣称具体秒数/倍率。

## g006 记录与 g007（policy v7 后由入口自动启动）

- 23:10:27 `tick` 自动回收/探针 g006；代理目检（g006-3 F56、g006-4 F24 双手轮，g006-5 F84 亮斑；三粒 gain 1.424/1.517/1.705 px，橙光 16/350/189 px）→ `reviews/agent-g006.json`；`tick` 于 23:11:48 经 `build_obs`+`loop.py record` 判 **REJECTED**，policy v7，生成 `queue/g007-author.md`。
- g007（`g007/constraint.py` sha `f812df4d144c0d2921a0eaff496bec3a90a97065d62099749b6ca4081b2b3a98`）相对 g006 **只改时间锚点的选择机制**：新函数 `_chunk_forward_ref_unit` 取“同 in-chunk 位置、下一个 encoder chunk”（`LATENT_TOKENS_PER_CLIP=5, TEMPORAL_WARP_CHUNKS=1`，对应 17 源帧 clip 的下一组）；超过尾部仍钳到第 31 格；保留了 g006 的 chunk 对齐部分，明确修正了“+12 格”单位错误。g006→g007 门禁 PASS_MECHANISM_DIFF（新增函数）；仍无 MSE，原型同刻、LRAG 其余不动、验收门未改。23:12:58 由同一入口 `tick` 启动 g007-3/4/5（剩余轮数 0，壁钟余 ~1367s）。事前预测：若晚翻滚由锚点时间导致，应见时序/起势改善且 uniqueness/橙光不退化；若仍等价失败，按停止条件终止本族时间/距离锚点。

## 远端启动回执校验（23:12 修，用户要求）

- 原实现 `rem(cmd)` 忽略 SSH 返回码且不检查提交是否落地就标 `launched`，是缺陷。`launch_round_remote(rec)` 现在：先查 `logs/<name>.receipt` 存在则跳过（幂等）；否则提交后必须同时满足 SSH `rc==0` 且 stdout 含 `LAUNCHED:<pid>` 标记；随后最多 6×2s 轮询远端，必须观察到三粒 `receipt_only` 或 `sampled` 才返回成功并扣轮次、标 `launched`。
- 任一失败/未知：保存阶段 `launch_unknown`、写 `launch_check`（原因/远端 poll），返回 `needs_agent_unknown_submission`；**不当成功、不自动重提**。后续 tick 仅 `recheck_unknown_round` 查远端回执；观察到 receipt/sampled 才恢复 `launched`（只扣一次）并继续轮询；否则继续等待代理诊断 trace。
- 回归测试 `tests/test_bounded_loop.py` 新增：SSH 非零/缺 `LAUNCHED` 标记→未知且无 nohup 重试；`launch_unknown` 重查 queued→receipt 才恢复，全程无重新提交命令。`python3 -m unittest tests.test_bounded_loop` 7 tests OK。


### 收工审计补充（23:16，协调端代理复核）
- 本轮全部时间轴/父代/末端/回执纠错与指令均来自**协调端代理复核**，不是用户审片或代码接力；用户只下达任务与流程要求。文档中旧“用户复核”字样已全部更正。
- g007 映射 `_chunk_forward_ref_unit` 在 32 格上的实际输出索引为：t=0..26 → 5..31；t=27→31、t=28→31、t=29→31、**t=30→30**、t=31→31。即 **index[29]=31 → index[30]=30 存在末端回退**（因为最后一个 chunk 只剩 2 个 token，而 clamp 到 31 与 pos=0 的 30 交错），末端这 5 格（27..31）并非单调前进；其单独影响**未知**，本轮未做逐格消融，不能把整体失败归因于它，也不能声称它无害。该选择仅是对齐对照：AST 通过门禁只因新增选择函数（相对 g006 的机制差异），**不是发现了新算法**；如实按“选取 latent 时间对齐的对照实验”表述。
- g007 实测与结论填在 g007/README 与总索引；若与 g006/g003 同质失败，停止同类 LRAG 的继续采样并写明重开条件。
