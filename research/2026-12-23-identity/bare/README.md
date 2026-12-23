# G47 / bare · 零更新 H3 对照（同种子、同提示词、同首尾图与步数）

日期：2026-12-23　角色：**don't-touch control**。用于回答“g001/g002 相对未做任何引导的 H3 先验到底有没有增量”，不是可晋升的一代。

## 问题与停止条件

问题：约束引导是否让输出在**相同种子的零更新对照**之外产生可测变化，并更接近 G44 几何参考？若引导相对 bare 的像素变化小、且到参考的距离基本不变，则不得把画面的清晰/连贯归功于新约束。

## 实现（冻结：`constraint.py` sha256=`7814fb960b9f64671b4d71ede76ce941ecc915b89a6af96e0cc588ce8ea20bec`）

- 由 g001 的 `constraint.py` 复制，`ALGORITHM="bare-h3-zero-updates"`、`ZERO_UPDATES=True`。
- `constrain()` 照常执行测量前缀、返回 `guide` 事件（`applied=false`, `correction_rms=0`, `scale=0`），但**在任何梯度/动量写入之前 early return**：不建梯度图、不写 velocity；保留 `capture` 与 `identity/guide/pressure/camera` 日志，方便逐帧对齐。
- 其余完全相同：remote `worker/take.sh`、提示词 `timing.txt`、anchor=0.62、steps=14、首帧/末帧摄影、14 个调用步；GPU0/1/2 同种子 9653171/9653172/9653173 → bare-3/4/5。服务端 clock：待补；全部已完成并拉回。

## 结果

成片：`outputs/bare-{3,4,5}.mp4`（sha 见 `controller/evidence/probe-bare.json` 与 `outputs/*.jsonl`），每个 107 帧可解码（裁切后 96 帧 ×4.000 s，1344×624，24 fps，无音轨）。

视觉（代理目检 `outputs/bare-*-sheet.jpg`，人工未做）：与 g001/g002 在**同种子下几乎同一条轨迹**——约 F24–32 才接触抬起、F48 左右侧立、F52–64 倒扣；bare-4 F24 金库两面各一个手轮（重复）；bare-5 F84 倒扣底盘中央有明亮橙色光团，无可跟随摩擦源；车尾 POLICE 倒字属物理正确。并非“裸 H3 就好”或“约束把它修好”——**裸 H3 本来就是这个样子**。

自动化探针（`controller/probe.py`，缩到 336×156 计算 MAE / 0..255；橙色高亮像素阈值为候选亮斑统计）：

| 种子 | bare 帧数 | 晚段橙色最大像素@帧 | bare 到 G44 参考 MAE | g001 到参考 MAE | g001 相对 bare 的参考改善（像素） | g001 vs bare MAE | g002 到参考 MAE | g002 参考改善 | g002 vs bare MAE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 3 | 96 | 23 @71 | 48.750 | 48.717 | 0.033 | 4.642 | 48.717 | 0.033 | 5.762 |
| 4 | 96 | 470 @85 | 51.446 | 51.408 | 0.038 | 5.662 | 51.437 | 0.008 | 5.477 |
| 5 | 96 | 183 @76 | 58.452 | 58.302 | 0.150 | 6.248 | 58.337 | 0.115 | 9.595 |

（MAE 越小越接近参考；参考改善 = bare_vs_ref − candidate_vs_ref。探针自动阈值 `min_gain_px=1.0`、`orange_flag_px=120`，配置在 `controller/policy.json`，非验收标准文本的修改。）

**结论：g001/g002 与零更新 H3 的平均差异只有 4.6–9.6/255（约 2–4%），到参考的距离几乎不变（改善 0.008–0.15 像素），没有任何一个种子达到 1 像素以上的参考改善；同时 bare 自身已有重复手轮、延迟翻转和后段亮斑。** 因此 g001/g002 的“第一眼像实拍”来自 H3 先验与更清晰的首帧潜像，不是新约束的因果贡献。三片与控制器记录均已绑定哈希：`controller/evidence/probe-bare.json`、`controller/state.json` 的 `bare` 记录；控制器 verdict 为 `ABLATION_ONLY_NOT_FOR_PROMOTION`。

## 证据索引

- 原片/裁切/抽帧：`outputs/bare-{3,4,5}.mp4`、`*-96.mp4`、`*-first44.jpg`、`*-sheet.jpg`、`*.jsonl`、`*.receipt.txt`。
- 探针：`../controller/evidence/probe-bare.json`（sha256 绑定原片）；评审：`../controller/reviews/agent-bare.json`（agent 目检，不是人工验收）。
- 复跑：远端 `worker/take.sh <gpu> bare-N identity <seed>`（需将 `bare/constraint.py` 放到 `worker/constraint.py`）；本地 `controller/probe.py --round bare --out ...`。
- 局限：像素 MAE 是全局代理，不单独证明任何美学或物理结论；橙色阈值是候选亮斑检测，真实“是否有源”仍需代理/协调端目检。全片只做了抽帧/分段表复核，未做 96 帧逐帧全分辨率人工验收。
