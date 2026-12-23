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
| `tests/test_controller.py` | 9 个反例/绑定测试（见下） |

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

- `frames_96`：自动，来自真实解码（缺 `decoded_frames=96` 或 `decoded=true` 就未知→false）。
- `no_unsourced_glow`：自动**仅当**每颗种子 `late_orange_max_px < orange_flag_px`；超出阈值即进入评审，需要明确 `no_unsourced_glow` 布尔评审且三片哈希匹配，否则 false。橙色像素统计只是候选亮斑探针，不宣称自动判断“有源/无源”；这是仍需人/协调端目检的部分。
- `beats_zero_update_ablation`：自动，要求每颗种子 `gain_vs_bare_px >= min_gain_px`；未知/缺测量→false。阈值是控制器的操作化门槛，写入 policy，不是修改验收标准。
- `identity_unique_car_vault`、`vault_handwheel_unique`、`flip_direction_and_roof_chassis_visibility_correct`、`timing_within_tolerance`：只能由 `reviews/*.json` 的逐种子显式布尔给出（`role ∈ {agent, coordinator, human}`）；任一 reviewer 给 false 即粘性 false，后续 reviewer 不能把 false 洗成 true（同一评审运行内）。
- `code_gate`：mechanism 轮必须提供路径+sha 的证据文件且 `PASS_MECHANISM_DIFF`；`constraint_sha256` 与门禁 candidate sha、磁盘 constraint 文件三者一致，否则 `EvidenceError`。
- 仍需代理的步骤明确放在 `next.still_needs_agent`：设计新机制、提交三卡、运行评审、逐轮推 main；控制器不生成视频、不替代人类验收，也不凭分数自动发布。

## 证据驱动的策略修订（已实际发生，且用于下一代）

- policy v1：按真实失败键匹配的规则集合（初始固定规则文字）。
- 记录 g001 后：`revision_log` v2 触发 `g001:beats_zero_update_ablation(max_gain_px=0.150<min_gain_px=1.0)`，**新增** `counterfactual-control-v2`（priority 20）：当每颗种子相对零更新对照的增益都低于门槛时，禁止把画面观感归功于机制；下一步必须给出结构性控制点改变，并报告逐种子 against-bare MAE 与参考增益；同机制只改强度/名称只登记为消融。
- 记录 g002 后：v3 触发 `g002:beats_zero_update_ablation(max_gain_px=0.115<min_gain_px=1.0)`，同一规则被替换为最新证据版本；`next` 的 actions 由实际 failed gates 选择：`counterfactual-control-v2`、`vault_handwheel_unique`、`flip_direction_and_roof_chassis_visibility_correct`、`timing_within_tolerance`、`no_unsourced_glow`。bare 记录为 `--no-policy-update` 的对照，不额外改策略。
- 反例测试 `test_policy_is_revised_by_evidence_and_changes_next`：同一状态修订前后 `proposals` 确实不同且版本+1；若只失败方向门禁而增益达标，则不触发控制规则修订。`test_next_uses_actual_failure_keys` 确认失败键为 `vault_handwheel_unique` 时不会生成 `no_unsourced_glow` 的建议（修掉初版键名错配）。`test_strong_total_cannot_hide_single_seed_regression` 构造三粒总增益很高但仅种子5增益失败的情形，仍 `REJECTED` 且只失败该项。其余：字符串 `"false"` 被拒、篡改视频 sha 被拒、缺评审→未知 false、删测量→未知 false、消融类别永不 ACCEPTED、代码门禁区分仅调参与新机制。

**注意**：上面的策略修订是在本轮内根据真实探针数值自动落盘的；`controller/state.json`、`policy.json` 是最终口径。当前 g003 结果尚未填入时，`next` 指出的仍是“按证据继续跑下一代”，不是成功结论。

## 当前裁决（controller/state.json）

- g001 `REJECTED`：`vault_handwheel_unique / flip_direction_and_roof_chassis_visibility_correct / timing_within_tolerance / no_unsourced_glow / beats_zero_update_ablation` 失败；`frames_96=true`、`identity_unique_car_vault` 的代理目检为 true 但代码门禁缺失且其他项否决。
- g002 `ABLATION_ONLY_NOT_FOR_PROMOTION`：代码门禁 `REJECT_TUNING_ONLY`；同样多项失败。
- bare `ABLATION_ONLY_NOT_FOR_PROMOTION`：零更新对照；自身亦有重复手轮/亮斑/时序问题。
- g003 `REJECTED`：机制门禁 `PASS_MECHANISM_DIFF`（g002→g003）；自动探针 `frames_96=true`、`beats_zero_update_ablation=true`（参考改善 +1.539/+1.554/+1.708 px，相对 bare MAE 约 5.1–8.4），即 LRAG 首次有可测因果增量；但 `vault_handwheel_unique=false`（g003-3 F56、g003-4 F24 重复手轮）、`flip_direction_and_roof_chassis_visibility_correct=false`（时点/朝向仍错）、`timing_within_tolerance=false`、`no_unsourced_glow=false`（g003-4 430 px、g003-5 320 px 触发，-5 F84 目检亮斑）——全种子 AND 下 **REJECTED**。记录后 policy 升至 **v4**：因 `no_unsourced_glow` 追加 `late-glow-v4` 规则（priority 15）；`next` 的 actions 变为 `late-glow-v4 / vault_handwheel_unique / flip_direction_and_roof_chassis_visibility_correct / timing_within_tolerance`。
- 策略修订日志最终为 v1→v4：v2/v3 由 g001/g002 的增益不足触发 `counterfactual-control-v2`；v4 由 g003 的亮斑失败触发 `late-glow-v4`；每一步都绑定真实 probe 数值与评审 sha。
