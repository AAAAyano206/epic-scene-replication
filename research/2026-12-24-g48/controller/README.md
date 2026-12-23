# G48 可重入控制程序（controller/）

> 位置：`research/2026-12-24-g48/controller/`。只依赖 Python 标准库（`python3`，3.11+；本机实测 3.15.2）；不联网、不硬编码任何主机/地址/口令；不改 `tools/evaluate.py`。

这套程序把“发起 → 回收 → 判定 → 改写策略 → 重放验证”做成可执行、可重入、可哈希核对的闭环：
`round_pass` 只由 `collect` 从实测逐种子证据算出，`revise` 只按证据驱动规则改写策略，`replay` 用固定证据重放并和 golden 比对。

## 0. 文件

| 文件 | 作用 |
| --- | --- |
| `controller/loop.py` | 唯一可执行入口，子命令 `plan / submit / collect / review-check / revise / replay / status` |
| `controller/policy-v1.json` | 起始策略：机制 CPFA（前向速度适配器）+ 证据驱动规则表 |
| `controller/policy-v2.json` | 由 `revise --round c1` 真实生成：触发 `cpfa-nonuniform-timemap-to-prs`，切到 PRS（反向能量梯度），**待验证假设** |
| `controller/policy_history.jsonl` | 追加式账本：每条含 evidence sha、规则命中、旧/新 policy sha、决策 `confirm / switch_mechanism / targeted_hypothesis / needs_more_evidence / unresolved` |
| `controller/rounds/c1.json` | c1 轮次规格（seeds 9653171/9653172/9653173、mode cpfa、视频模板 `media/{name}-96.mp4`、评审模板 `review/c1-review.json`）；`rounds/` 下其他轮次由 `plan` 生成 |
| `controller/build_fixtures.py` | 从真实 `evidence/round-c1.json` 与 `controller/policy-v2.json` 生成 `tests/fixtures/`（golden 证据、期望、CSV） |
| `controller/TEST_OUTPUT.txt` | 最近一次 `unittest`（26 项）、`replay`、`review-check --round c1` 的原始输出 |
| `tests/test_controller.py` | 26 个 `unittest` 用例（a–h 及集成、CSV 重放） |
| `tests/fixtures/` | 7 个 JSON 重放用例 + 1 个 CSV 用例 + `manifest.json` |

真实链路产物：`evidence/round-c1.json`（`collect` 回收写入）、`controller/policy-v2.json` 与 `controller/policy_history.jsonl`（`revise` 写入）。

## 1. 子命令

所有子命令都可以用 `--root DIR` 或环境变量 `G48_ROOT` 指向另一个研究根目录（默认 `controller/..`）；测试用 tempfile 根目录跑同一份代码。

### plan — 生成/校验轮次规格

```bash
python3 controller/loop.py plan --round c2 --mode prs \
  --seeds 9653171,9653172,9653173 \
  --policy controller/policy-v2.json
# 或按 policy.next_round_spec 一次生成候选臂 + 同种子 zero/shuffle 消融对照臂：
python3 controller/loop.py plan --round p2 --from-policy controller/policy-v2.json
# → controller/rounds/p2.json (prs)、p2-zero.json (prs-zero)、p2-shuffle.json (shuffle)，同 seed 列表，planned_spec.control_of=p2
```

- 硬校验：round 名（小写字母数字与连字符、≤64 字符）、mode 白名单、seeds 为非负 int 且不重复（`0` 允许；`bool`、字符串、负数、重复一律拒绝）。
- 已存在同内容 → `unchanged`；内容不同且未加 `--force` → 拒绝，不会静默覆盖另一轮规格。`--dry-run` 只打印不写盘。
- `--from-policy` 要求该 policy 的 `next_round_spec` 非空；针对性的下一假设目前 `next_round_spec=null`（见 §5），`plan --from-policy` 会明确报错，不会乱跑。
- policy 的 `next_round_spec` 里若含 `prs-zero`（消融臂），`submit` 会给出 stock `h3/run48.sh` 不认该 mode 的警告（见 §3）。

### submit — 只做“真实发起 + 留痕”

```bash
export G48_SUBMIT_CMD='h3/run48.sh {mode} {seed} {name} {gpu}'   # 任意可配置启动命令模板
python3 controller/loop.py submit --round c1 --mode cpfa            # 真实发起
python3 controller/loop.py submit --round c1 --mode cpfa --dry-run  # 只展开模板，不启动、不写占位
```

- 读取 `controller/rounds/<round>.json` 的 seeds / mode / planned_spec，逐 seed 用 `G48_SUBMIT_CMD` 模板生成命令（`shell` 执行，`/bin/bash`），**不做任何生成逻辑本身**。
- 模板可用占位符（`str.format`，可用花括号）：`{gpu} {name} {mode} {seed} {round}`；未知占位符报错。`--gpu` 或 `G48_GPU`（默认 `0`）。子进程额外拿到 `G48_GPU/G48_NAME/G48_MODE/G48_SEED/G48_ROUND` 环境变量。
- **防重复提交**：先对所有种子检查 `logs/<name>.submitted.json`，只要任意一个已存在就整批拒绝（不修改、不重发任何占位）；都不存在时用 `O_EXCL` 写占位（并发重复提交只有一方能赢）。
- 占位记录：`name/seed/mode/gpu/round/launched_at/pid/state/launch_returncode/command_template_sha256/expanded_command_sha256/self_check`，`state ∈ running / exited_ok / failed / launch_error`；子进程 stdout/stderr 写入 `logs/<name>.submit.log`。默认等 `G48_SUBMIT_SETTLE_SECONDS`（2 秒）再看状态：仍在跑 → `running`；已退出且 rc≠0 → `failed`（不自动重发，由人/代理查日志后决定）。
- 未设置 `G48_SUBMIT_CMD` 且未 `--dry-run` → 报错退出，不写占位。
- 模板里不要写口令；命令只作本机工位启动器，是否真的提交到 GPU 由启动命令负责，见 §5 限制。

### collect — 回收并写证据，逐种子判定

```bash
python3 controller/loop.py collect --round c1
python3 controller/loop.py collect --round c1 --dry-run   # 只判定不写 evidence
```

对每个预注册 seed（`name = <round>-s<序号>`）：

1. **成片路径**：按顺序 `G48_TAKE_TEMPLATE` → round 的 `planned_spec.take_template` → 默认 `takes/{name}.mp4`，再按回退模板（`takes/`、`media/`、`.mp4/.mov/.mkv` 等）查找。**注意 c1 把模板设为 `media/{name}-96.mp4`**：`takes/c1-s*.mp4` 是 107 帧原始 take，`tools/evaluate.py` 只解前 96 帧，与冻结证据 `evidence/eval-c1-s*.json` 对齐的是 96 帧版本（`media/` 下，容器帧数 96、内容哈希与冻结证据一致）。
2. sha256 + 字节数 + `ffprobe`（流信息）与容器帧数；`ffprobe` 缺失或容器帧数 < 96 会记入 `probe` / `unknown_keys`（`decode_incomplete` / `probe_failed`）。
3. 读评审：按 `G48_REVIEW_TEMPLATE` → `planned_spec.review_template`（默认 `review/{round}-review.json`，先写入的模板优先），再回退 `review/{name}-review.json`；评审文件按 `{name: record}` 字典或单条扁平记录解析。**控制器不会生成或补写任何评审内容。**
4. 调冻结评价器：`evaluate(video, review, review_id=name)`（默认从 `tools/evaluate.py` 导入；测试注入 mock），得到 `verdict`、`machine`（decoded/decoded_frames/late_orange_max_px/late_orange_peak_frame/late_orange_candidate）、`review`、`reasons`。
5. **控制器重算的逐种子 gate**（比评价器更严，不是直接抄 verdict）：

| gate | 条件 |
| --- | --- |
| **PASS** | 评价器 `verdict == "PASS"` 且评审显式给出四字段全为 `"pass"` 且 confidence∈{high,medium} 且 reviewer_type∈{human,agent,model}（不含 unknown） 且 `decoded == True` 且 `decoded_frames == 96` 且 `late_orange_candidate == False` 且视频存在 |
| **FAIL** | 评审任一字段 `"fail"`，或 `late_orange_candidate == True`，或评价器 `verdict == "FAIL"` |
| **ABSTAIN / NEEDS_AGENT_REVIEW** | 其余一切情况：评审缺失、字段 `unknown`/缺失、字符串布尔、confidence `low/unknown`、评审者类型 unknown、解码不完整、视频缺失、评价器抛异常…… |

   评审值只接受显式字符串 `"pass" / "fail" / "unknown"`；`"true" / "false" / "0" / "1" / "yes" / 布尔 / 数字 / 缺字段` 全部非法（`"false"`、`"0"` 都不算 pass，见 `validate_review_record`）。

6. **逐种子汇总**（`seed_results[i]`，逐字段、无平均分）：`seed/name/video{path,exists,sha256,bytes}/probe{width,height,fps,container_frames}/review_file{path,sha256}/review_record_sha256/reviewer_type/evaluate{...}/review_validation_errors/verdict/gate_status/failure_keys/unknown_keys/needs_agent_review/needs_fix`。
7. **整轮**：`round_pass = (三片全部 gate == PASS)`（严格 `bool`）；`round_verdict`：任一种子 `FAIL` → `FAIL`；否则任一种子 `ABSTAIN` → `ABSTAIN`；三片全 `PASS` → `PASS`。`per_seed_gate`、`failure_keys_union`、`failed_seed_count`、`pass_seed_count`、`reviewer_types`。
8. 写入 `evidence/round-<round>.json`：顶层含 `evidence_sha256`（记录 `binding` 区块：`code{path,sha256}` = `controller/loop.py`、`evaluator{path,sha256}` = `tools/evaluate.py`、`policy{path,sha256}`、`round_spec{path,sha256}`、`review_files{rel: sha256}`）、`seeds/mode/round/per_seed_gate/seed_results/round_pass/round_verdict/...`、`diagnostics`（可选人工/代理诊断：`temporal_mapping.nonuniform`、`encoder.holdout_weak` 等，只是规则输入，不参与 gate）。

`round_pass` 不接受任何命令行/外部传入的 true；想改只能重新跑 `collect` 并在 `review-check` 重算通过。

### review-check — 用哈希重新核对

```bash
python3 controller/loop.py review-check --round c1   # ok=true 退出 0；否则打印 errors 并退出 4
```

逐项重算（65 项，见 `TEST_OUTPUT.txt` 的摘要或原始 JSON）：

- **round 规格与轮次**：`evidence.binding.round_spec.sha256 == sha(controller/rounds/<round>.json)`、seeds/name 顺序一致、seed 为 int、条数一致。
- **视频绑定**：`video.sha256 / video.bytes` 与磁盘文件一致；视频缺失时记录里也必须写缺失。
- **评审绑定**：`review_files` 中每个文件 sha 与磁盘一致；每条记录的 `review_record_sha256` = 实际记录 canonical JSON 的 sha；**证据内嵌的 `evaluate.review`（provided/reviewer/confidence/blinded_id/fields）必须与 review 文件里的那条记录逐字段一致**（否则“引用真实文件 sha、却把内嵌评审改写成全 pass”会漏过）；`reviewer_type` 按记录重新推断（`reviewer_type` 字段 > "not a human" + agent/model → 如实推断；未知 → unknown）。
- **评审校验重算**：`review_validation_errors == validate_review_record(实际记录)`；四字段必须显式属于 `pass/fail/unknown`；gate=PASS 时还要满足 `pass_requires_evidence`。
- **gate/verdict/失败键重算**：`gate_status / verdict / failure_keys` 必须等于控制器从 `evaluate` 重新推导的结果（`derive_seed_gate`）；`per_seed_gate`、`round_pass`、`round_verdict`、`failure_keys_union`、计数与逐种子逐一重算一致；`round_pass` 必须是 `bool`（字符串 `"true"` 立即失败）。
- **代码与评价器绑定**：`binding.code.sha256 == sha(controller/loop.py)`；`binding.evaluator.sha256 == sha(tools/evaluate.py)`；`evaluate.evaluator` 必须等于当前从 `tools/evaluate.py` AST 解析出的 `FROZEN`（`g48-eval-1`，`review_frames=96`，`orange_frames=[70,95]`，`orange_threshold_px=120`，`orange_roi={x0:0.30,x1:0.92,y0:0.18,y1:1.0}`，四字段名）。
- **policy 绑定**（若证据里记了）：`binding.policy.sha256` 与文件一致。

**边界（诚实说明）**：这些是**完整性/一致性哈希**（sha256 交叉核对 + 隐式信任“代码与评价器此刻的字节”），不是密码学签名；能抓篡改、防手滑、防外部伪造 `round_pass`，但不能阻止同时改写代码、评价器和证据的对手。`review-check` **不重新解码视频重算机器指标**：`machine.decoded_frames / late_orange_*` 是 `collect` 调冻结 `evaluate` 时记下的事实，深度复核需要重跑 `evaluate`（它已绑定在 `binding.evaluator.sha256` 上）。需要完全独立复算时，直接在干净环境重跑 `python3 controller/loop.py collect --round c1`（或对比 `evidence/eval-c1-s*.json`）。

### revise — 证据驱动改写策略

```bash
python3 controller/loop.py revise --round c1
# 或对任意证据：python3 controller/loop.py revise --evidence evidence/round-c1.json
```

读 `evidence/round-<round>.json` + `controller/policy-v<N>.json`（N 取 `controller/policy-v*.json` 最大版本），只从 `seed_results` 重算 `facts`（不信任证据顶层的 `round_pass`/`per_seed_gate` 等汇总字段），按固定顺序决策：

1. **幂等**：同一 `evidence_sha256` 已在 `policy_history.jsonl` 里且对应 policy 存在 → 直接返回旧决策（`idempotent=true, no_new_policy=true`），不重复追加，可重入。`--force` 才忽略。
2. **全过 → `confirm`**：所有 seed gate==PASS（且无 ABSTAIN）→ 记 `confirm`，生成 v(N+1)：同机制、同族 step，`hypothesis.status="confirmed_on_round"`、`claimed_success=true`，追溯“仅限本轮逐片全过，不等于跨模板”。这是唯一 `claimed_success=true` 的路径。
3. **有未知 → `needs_more_evidence`**：只要任一 seed gate==ABSTAIN（评审缺失/字段 unknown/解码不完整/确认不足……），**即使同轮另有一片 FAIL、即使规则本可命中，也不切换机制**；不写新 policy，账本记 `decision=needs_more_evidence`、`suggestion=collect_missing_review_or_fix_video_then_rerun_collect`，继续用当前 policy。退出码 3。
4. **有规则命中**：按当前 policy 的 `rules` 顺序匹配（数据驱动，见 §2），命中则 `switch_mechanism`（换机制族）或 `targeted_hypothesis`（同族，只改针对性模块/门控），生成 v(N+1)。
5. **无命中 → `unresolved`**：不写新 policy，账本记 `decision=unresolved`、`reason=no_rule_matched`、`suggestion=agent_manual_decision_required`，退出码 2；不假装自动化成功。

**新 policy（v(N+1)）长什么样**（对照 `controller/policy-v2.json`）：

- `decision / rule_id / rule_trace / mechanism / hypothesis / lineage / fixed_gates / rules / rule_library / next_round_spec / notes`。
- `lineage`: `parent_version`、`parent_policy_file`、`parent_policy_sha256`、`policy_version`、`evidence_file`、`evidence_sha256`、`evidence_round`、`iterations`。
- `rule_trace`: `rule_id`、`matched_conditions`（每条带 fact/op/expected/actual/ok）、`facts_snapshot`（失败键、门禁、诊断、机制族等）、`target_failure_keys`（规则关注键）、`addresses_failure_keys`（= 目标键 ∩ 实际失败键，必须非空才算命中）、`not_failed_target_keys`、`unaddressed_failure_keys`。
- `hypothesis`: `id`、`status="pending_validation"`、`claimed_success=false`、`addresses_failure_keys`（**就是本轮实际失败的键**）、`fixed_gates`（整份 `FIXED_GATES`）、`ablation_required`（每条含 `id/mode/arm/round/same_seeds/why`；机制切换必带 `zero`+`shuffle` 同种子消融，映射到模式 `prs-zero`/`shuffle`）、`evidence_sha256`、文本 `claim/why`。**针对性假设（targeted_hypothesis）没有 `next_round_spec`（null）**：`claim` 里是待验证假设与需要 agent 决定/补齐的启动器支持，不写成成功。
- `next_round_spec`（**仅 `switch_mechanism` 给出**；`targeted_hypothesis` 与 `confirm` 均为 `null`）：顶层 `mode`、`seeds`（与证据同种子）、`same_seeds_as_round`、`hypothesis_id`、`ablation_required_ids`，`arms` 列出 `{role: candidate|ablation_zero|ablation_shuffle, round_suffix, mode}`（arms 自身不带 seeds，种子统一在顶层 `seeds`），`require_all_arms_recorded`。`plan --from-policy` 会按 arms 与 seeds 生成 `<round>`、`<round>-zero`、`<round>-shuffle` 三份轮次规格。
- `rules` / `rule_library`：新 policy 自己带下一状态的规则表（所以 v2 的规则是 PRS 失败时的规则：`prs-kinematics-weak-encoder / prs-kinematics-strong-encoder / prs-identity-still-failing / prs-orange-remains`；v1 的规则是 CPFA 失败时的规则）。`revise` 读的是**当前 policy 的 `rules`**，不是代码里写死的“下一轮=某 mode”。

退出码：`0` 生成了新 policy 或 confirm；`2` unresolved；`3` needs_more_evidence；`1` 参数/IO 错误（如策略文件不存在、证据损坏、证据/轮次不匹配）。

### replay — 可重放策略改写证据

```bash
python3 controller/loop.py replay --fixtures
python3 controller/loop.py replay --fixtures tests/fixtures
python3 controller/loop.py replay --evidence-csv tests/fixtures/c1-evidence.csv \
        --expected tests/fixtures/c1-csv-expected.json
python3 controller/loop.py replay --fixtures --json      # 机器可读
```

- `--fixtures`：读 `tests/fixtures/manifest.json`，每个 case 把起始 policy + 固定证据放进 **tempfile 沙箱**，调用同一 `revise_round`，把结果的决策字段（`decision/rule_id/new_version/addresses_failure_keys/hypothesis_id/hypothesis_status/claimed_success/...`）和 golden 的 `expected` 比对，有 `policy_full=true` 的还比对完整 policy JSON；最后打印每个 case 的 `[OK]/[DIFF] diff_count` 与 `x/y matched, ok=True/False`。退出码 0 / 5。
- `--evidence-csv`：从 CSV 每行（一个 seed 的实测门禁字段）重构同样的证据 JSON，跑 revise 与 `--expected` 的 golden 比对。CSV 里的布尔列只接受小写 `true/false`（`1`/`yes` 视为缺失 → 该 seed ABSTAIN，不通过）。没有 `--expected` 时只输出决策摘要、`matched` 为 null 仍退出 0；可用 `--start-policy` 指定起始策略（默认 `controller/policy-v1.json`）。
- 重放是**确定性的**：无时间戳、无随机、无网络；同一输入逐字段一致（测试 `test_fixture_replay_matches_all_goldens_and_is_deterministic` 连跑两次比对全量结果）。
- 7 个 JSON 固定 case（`manifest.json` 为准）：
  1. `c1-cpfa-to-prs` — **真实 c1 证据的逐字节副本**：CPFA 四字段 fail + adapter 留出弱 + `temporal_mapping.nonuniform=true` → `switch_mechanism`，规则 `cpfa-nonuniform-timemap-to-prs`，PRS，v2，`addresses_failure_keys`=五个真实失败键，`pending_validation`，要求同种子 `zero/shuffle` 消融，`fixed_gates` 9 条。
  2. `prs-kinematics-weak-encoder` — PRS 下仅 `roll_direction_matches_geometry` fail（encoder 留出强）→ targeted `prs-kinematics-weak-encoder` → 假设 `H-PRS-gated-geometry`（v3，待验证，不换族）。
  3. `prs-identity-reweight` — PRS 下仅 `single_handwheel` fail → `prs-identity-still-failing` → `H-PRS-identity-reweight`。
  4. `prs-orange-only` — PRS 下四项结构字段 pass 但 `late_orange_candidate=true` → `prs-orange-remains` → `H-PRS-late-orange-gate`。
  5. `unknown-no-switch` — 三片 ABSTAIN（缺评审/unknown）→ `needs_more_evidence`，不换机制、不产生新 policy 文件。
  6. `unresolved-prs-mixed` — PRS 下失败键组合无规则命中（`single_handwheel + roll_direction_matches_geometry`，且 encoder 留出不弱、temporal 非均匀已不是诊断）→ `unresolved`，交代理人工决定。
  7. `confirm-all-pass` — 三片全 PASS → `confirm`，同族升 v3，`hypothesis_status="confirmed_on_round"`、`claimed_success=true`（仅该 case 为 true）。

  除 case 1 的证据与 `policy-v2.json` 副本外，其余证据是 `build_fixtures.py` 合成的**小证据**（只验证决策引擎），不是实测成片。

- 重新生成 fixtures（真实 c1 证据或策略变化后）：`python3 controller/build_fixtures.py`。它自检 c1 golden 必须与真实 `controller/policy-v2.json` 逐字节一致，否则报错退出。

### status — 看账本、最新 policy、round 状态

```bash
python3 controller/loop.py status
python3 controller/loop.py status --json
```

打印：controller 根目录；policy 版本列表与最新版本（机制/假设/状态/claimed_success、policy sha）；`policy_history.jsonl` 每条账本（round、decision、rule、new version、claimed、policy sha、addresses）；每个 `controller/rounds/*.json` 的 mode/seeds、是否已 submit（占位文件计数）、是否有 evidence、evidence 的 sha、`round_pass/round_verdict/per_seed_gate`、`reviewer_types`；latest 指针。`status` 只读。

**退出码约定**：`0` 成功；`1` 参数/IO/校验错误（`ControllerError`，stderr 以 `错误: ` 开头）；`2` revise → unresolved；`3` revise → needs_more_evidence；`4` review-check 失败；`5` replay 与 golden 不一致。

## 2. 策略文件与规则格式（证据驱动，不是固定字典）

`controller/policy-v1.json` 顶层：`version, policy_id, decision, mechanism{family,name,mode,mechanism,status,claim,...}, hypothesis{...}, lineage, fixed_gates, rules, rule_library, next_round_spec, notes`。

规则（`rules[i]`）：

```json
{
  "id": "cpfa-nonuniform-timemap-to-prs",
  "when": {"all": [
    {"fact": "any_fail", "op": "eq", "value": true},
    {"fact": "failure_keys", "op": "contains_any", "value": ["single_vehicle_single_vault", "single_handwheel", "roll_direction_matches_geometry", "roof_contact_timing", "late_orange_candidate"]},
    {"fact": "mechanism.family", "op": "eq", "value": "forward_velocity_adapter"},
    {"fact": "diagnostics.temporal_mapping.nonuniform", "op": "eq", "value": true}
  ]},
  "then": {
    "decision": "switch_mechanism",
    "match_keys": ["..."],
    "next_mechanism": {"family": "reverse_energy_gradient", "name": "PRS", "mode": "prs", "status": "pending_validation", "rule_library": "prs-v2"},
    "ablation_required": ["zero", "shuffle"],
    "ablation_modes": {"zero": "prs-zero", "shuffle": "shuffle"},
    "hypothesis": {...}
  }
}
```

- `facts`：`derive_round_facts` 从 `seed_results` 重算出的基础键为 `per_seed`、`seed_gates`、`all_pass`、`any_fail`、`any_abstain`、`failure_keys`、`unknown_keys`、`unknown_seeds`、`failed_seed_count`、`abstain_seed_count`、`pass_seed_count`、`round_pass`、`round_verdict`；`revise` 另外注入 `mechanism`（`{family, name, mode}`）与 `diagnostics`（证据里的 `diagnostics`，可缺省）。规则实际引用过的点路径：`mechanism.family`、`diagnostics.temporal_mapping.nonuniform`、`diagnostics.encoder.holdout_weak`。`_fact_get` 对缺失键返回 `_MISSING`，`eq` 不成立。
- `op`：`exists / eq / ne / in / not_in / contains_any / contains_all / not_contains_any / subset_of / gte / lte / gt / lt`；`match_rule` 额外派生 `addresses_failure_keys = match_keys ∩ failure_keys` 并写进 trace；**交集为空不命中**（规则写的键必须真的在本轮失败集合里）。`match_keys` 缺省用 `failure_keys`。
- 规则命中后写入新 policy 的 `addresses_failure_keys`，作为下一假设的失败键集合。非失败键不会触发对应规则：如 PRS 下 `roll_direction_matches_geometry` 为 pass 时即使 encoder 留出弱也不会命中 `prs-kinematics-weak-encoder`（测试 `test_non_failed_key_does_not_trigger_corresponding_rule`、`test_revise_rules_are_data_driven_not_fixed_next_mode_dict` 覆盖了“同一 policy 下 nonuniform=false 走同族 targeted 而不是换 PRS”）。
- 规则枚举的证据：v1 只有两条规则——`cpfa-nonuniform-timemap-to-prs`（`diagnostics.temporal_mapping.nonuniform == true` → 换 PRS）与 `cpfa-unverified-timemap-reliability-probe`（`diagnostics.temporal_mapping.nonuniform == false` → 同族 targeted，假设 `H-CPFA-reliability-probe`）。若 `diagnostics` 缺失或 `temporal_mapping.nonuniform` 未给出，两条规则都不命中，**走 `unresolved` 交代理决定**，不会默认换机制也不会默认同族对照。
- `policy-v1.json` 的 `rule_library["prs-v2"]` 给出 PRS 失败时的四条针对性规则；`revise` 命中 `switch_mechanism` 后把新 policy 的 `rules` 换成 `rule_library[next.rules_key]`（新 policy 自己的 `rule_library` 置空 `{}`），所以 `policy-v2.json` 的 `rules` 就是 PRS 态规则表（`prs-kinematics-weak-encoder / prs-kinematics-strong-encoder / prs-identity-still-failing / prs-orange-remains`，按具体失败键命中），不是“下一轮固定 PRS”；之后再发生机制切换时才需要新的 `rule_library`。

## 3. 环境变量

| 变量 | 默认 | 作用 |
| --- | --- | --- |
| `G48_ROOT` | `controller/..` | 研究根目录（`--root` 优先） |
| `G48_SUBMIT_CMD` | 无 | `submit` 的启动命令模板（`format` 占位符 `{gpu} {name} {mode} {seed} {round}`）；未设且非 `--dry-run` 则报错 |
| `G48_GPU` | `0` | 模板 `{gpu}` 与子进程环境 `G48_GPU`；`--gpu` 优先 |
| `G48_SUBMIT_SETTLE_SECONDS` | `2.0` | `submit` 等待多久后检查进程是否已退出并写 `state`（`running/exited_ok/failed`） |
| `G48_TAKE_TEMPLATE` | 无（回退回 `planned_spec.take_template` 再回退 `takes/{name}.mp4`） | `collect` 成片模板，如 `media/{name}-96.mp4` |
| `G48_REVIEW_TEMPLATE` | 无（回退回 `planned_spec.review_template` 再回退 `review/{round}-review.json`） | `collect` 评审文件模板 |
| `G48_NAME/G48_MODE/G48_SEED/G48_ROUND/G48_GPU` | 由 `submit` 注入子进程 | 启动命令里读用（`$G48_NAME` 等） |

`submit` 模板示例（本机真实工位启动器由使用者在运行时通过 `G48_SUBMIT_CMD` 注入，程序不内置任何主机/地址/口令）：

```bash
export G48_SUBMIT_CMD='h3/run48.sh {mode} {seed} {name} {gpu}'
```

注意：仓库自带 `h3/run48.sh` 不认识 `prs-zero`，`submit --round p2-zero --mode prs-zero --dry-run` 会带 `launcher_support_warning`；`prs-zero` 消融臂要真实发起时，需要由代理/使用者用 `G48_SUBMIT_CMD` 指向支持该模式的启动器（或临时包装脚本），控制器不会伪造它。`shuffle`、`prs`、`cpfa`、`bare`、`cpfa-zero`、`cpfa-shuffle` 在 stock 脚本的 6 个 mode 内。

## 4. 哪些环节需要代理（定性审片），不冒充人类

- **生成/发起**（`submit`）：本机没有可用的真实 GPU 提交模板，仓内真实 c1 成片是先前由代理/工位生成的；`submit` 只按 `G48_SUBMIT_CMD` 真实执行并留痕。`G48_SUBMIT_CMD` 是唯一“真正发起”的入口，测试用本地 `printf`/`echo` 替身验证了占位、PID、返回码、日志、防重复，但**没有**在测试里真的生成视频。
- **定性审片**（`collect` 之前）：四字段 `single_vehicle_single_vault / single_handwheel / roll_direction_matches_geometry / roof_contact_timing` 的 `pass/fail/unknown` 必须由真实的视觉评审（人或经授权的视觉代理）给出并写入 `review/*.json`；控制器**不审片、不生成、不补写**任何评审字段。`reviewer_type` 如实推断：`human`/`agent`/`model`/`unknown`；`review/c1-review.json` 的评审者是自主研究代理（`autonomous research agent — visual contact-sheet review; NOT a human user`），记录里 `reviewer_type="agent"`，不冒充人类。评审缺失/`unknown` → `ABSTAIN/NEEDS_AGENT_REVIEW`，要求代理补评审，不会 PASS。读帧、截接触表、抽取证据帧等定量工作可由脚本/代理完成，但不能把“脚本能读帧”写成“人已验收”。
- **`unresolved`**（无规则命中）：`revise` 停下并建议 `agent_manual_decision_required`；由代理/人读失败键与误差后决定下一步改什么、是否值得再跑，控制器不猜。
- **消融臂真实发起**：`prs-zero` 需要支持它的启动器；`zero/shuffle` 要求写进了 policy，是否真跑、跑了的结果如何，由后面的 `submit/collect/review-check` 证据记录；`revise` 只把“已验证”的假设当待验证，不会因为 policy 写了对对照就宣称它们已跑。
- **人类角色的记录**：当前 c1 没有人类审片，`reviewer_types` 只有 `agent`；若将来人给评审，请在记录里写 `reviewer_type="human"` 或让推断规则落到 human；程序不会把 agent 改标 human。

## 5. 当前真实状态（c1）与限制

- **round c1**（seeds 9653171/9653172/9653173，cpfa，三片 `media/c1-s*-96.mp4`）：`review-check --round c1` ok=true（65 项检查 0 失败），但 **`round_pass=false`、`round_verdict=FAIL`，三片全部 FAIL**：
  - s1/s2：四个结构评审字段全 `fail`（`single_vehicle_single_vault, single_handwheel, roll_direction_matches_geometry, roof_contact_timing`）；`late_orange_candidate=false`（峰值 2px/25px < 120px 阈值）。
  - s3：除四字段 fail 外，`late_orange_candidate=true`（最大 271px@F79 ≥ 120px，在 `f70–f95` 帧窗、ROI 内）。
  - 逐片记录：`evaluate.machine.decoded_frames=96`（解码完整）；`reviewer_type=agent`；`failure_keys_union` = 四项结构字段 + `late_orange_candidate`。
- **policy v2**（当前最新，sha256 `ec66ee661a66ab2fc0a1b91d1e61492d66fc5c1e91ebc95341c9abe4a255097e`）：由 c1 真实证据经 `cpfa-nonuniform-timemap-to-prs` 生成；`decision=switch_mechanism`；机制 `reverse_energy_gradient / PRS / prs`，`status=pending_validation`，`claimed_success=false`；`addresses_failure_keys` 五项；`ablation_required=[zero,shuffle]`（`prs-zero`/`shuffle` 同种子）；`fixed_gates` 9 条；`next_round_spec` 三臂 `p2/prs`、`p2-zero/prs-zero`、`p2-shuffle/shuffle` 同种子。触发原因：四个结构字段 fail + adapter 留出弱 + `temporal_mapping.nonuniform=true`（脉冲显示时间映射非均匀）。
- **证据/策略绑定**：`evidence/round-c1.json` sha256 `6364d4fd2cfdc51b4b6b0872983f51fa0f010e2a7fce676441c6a1a398575eba`；`policy-v2.json` 的 `lineage.evidence_sha256` 即该值，`lineage.parent_policy_sha256 = sha(policy-v1.json) = f3c30d444f8d71d2f58dfa216d2843e2f13b096904ec2069d82f6b1fba30723c`；`binding.code.sha256 = sha(controller/loop.py) = 2aefab0a96fd61a84abb917a3f0138aebadbeef2f45a16413263c8a849b92cca`；`binding.evaluator.sha256 = sha(tools/evaluate.py) = 6070f8665fbd6f5b84516dc3e2375e144d949f1867a25a6cbb267ad2a4a87c83`（冻结 `g48-eval-1`，未改动）。
- **限制 / 未做**：
  1. `revise` 没有真的去生成 PRS 成片或重训 adapter；v2 是**待验证假设**，未通过验证，不得宣称为成功。`next_round_spec` 已给出 `plan --from-policy controller/policy-v2.json --round p2` 可生成三臂轮次规格，但三臂尚未真实提交/回收。
  2. 针对 `prs-*` 的 targeted 规则（v2 命中后输出 v3）只产出 `unresolved` 之外的待验证假设与规则命中证据；这些 targeted 情形的 `next_round_spec=null`、`claimed_success=false`，没有自动的下一轮规格（需要基于假设由代理/人决定具体改动并 `plan --mode ... --seeds ...`），这是有意的“只写待验证假设”。
  3. `review-check` 不重新运行冻结 `evaluate` 解码视频；机器指标是 `collect` 时由已绑定 sha 的评价器记录的事实。要独立复算请在干净环境重新 `collect` 并比对 `evidence/eval-c1-s*.json`（`tools/evaluate.py` 已冻结，本控制器不改它）。
  4. 哈希是 sha256 完整性绑定，不是签名；不能防持有全部写权限者同时改代码/评价器/证据。
  5. `submit` 的真实性依赖使用者提供的 `G48_SUBMIT_CMD`；本仓没有可用的真实启动命令（无主机/口令硬编码），所以仓内只验证了本地替身与 `--dry-run`。`prs-zero` 需要支持它的启动器；stock `h3/run48.sh` 不认。
  6. `tests/fixtures/` 里除 `c1-cpfa-to-prs` 外的证据是合成的决策引擎用小证据，不是真实成片；`confirm-all-pass` 的 `claimed_success=true` 仅表示“本轮三片全 PASS”这条路径的行为，不代表真实 PRS 已成功。
  7. 本机 `python3 -m pytest` 未安装（`No module named pytest`）；测试用 `python3 -m unittest`，26 项全过（见 `TEST_OUTPUT.txt`）。`python3 -m unittest tests.test_controller -v` 即可复跑，约 1.3 秒。
  8. README 提到的 `candidate group / 多次重复` 等强化项未做；测试只覆盖单轮一轮证据。`policy_history.jsonl` 的账本在 `--force` 重跑同一证据时会追加新记录（保留历史，不覆盖旧 policy 文件；版本号递增）。并发 `revise` 没有文件锁（单机串行使用）；`submit` 有 `O_EXCL` 占位防并发重复。

## 6. 复现步骤（c1 从证据到策略改写）

前置：`cd research/2026-12-24-g48`，`python3` 可用；`ffprobe` 在跑真实 `collect` 时需要（本机有）。

```bash
# 1. 核对当前真实证据/策略/代码/评价器绑定
python3 controller/loop.py review-check --round c1      # ok=true，65 checks，round_pass=false，round_verdict=FAIL
python3 controller/loop.py status

# 2. 重放可重放证据（确定性，不联网）
python3 controller/loop.py replay --fixtures            # 7/7 matched
python3 controller/loop.py replay --evidence-csv tests/fixtures/c1-evidence.csv \
        --expected tests/fixtures/c1-csv-expected.json  # matched，diff_count=0

# 3. 从零重建（仅当要重新回收 c1 证据 + 重新生成 v2/golden 时；会覆盖 evidence/round-c1.json）
#    当前仓库状态已按以下顺序生成过一遍；重跑前后请确认没有并发任务在写 controller/policy-v*.json。
python3 controller/loop.py collect --round c1
rm -f controller/policy-v2.json && : > controller/policy_history.jsonl   # 清理旧版本以保持 v2 与 fixtures 对齐；否则新证据 sha 会产生 v3
python3 controller/loop.py revise --round c1
python3 controller/loop.py review-check --round c1
python3 controller/build_fixtures.py
python3 controller/loop.py replay --fixtures

# 4. 测试
python3 -m unittest tests.test_controller -v            # Ran 26 tests ... OK
```

> 注意：`revise --round c1` 是幂等的（同一 evidence sha 已在账本里 → 直接返回旧决策，不新建 policy）。如果只重跑 `collect` 而不清理旧 v2/账本，evidence sha 变了（新 loop.py 代码 sha 也变了），`revise` 会按当前最新 v2 生成 v3（而不是覆盖 v2），`build_fixtures.py` 的 c1 golden 自检会因此失败——这是有意的版本递增，不是 bug；要得到当前这组 v2/golden，请按上面第 3 步清理后重建。
