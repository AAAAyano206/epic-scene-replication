# P1 反馈控制器（p1_controller.py）

确定性程序：**真实导演判词 + 真实图哈希 + 实测 → 任务/否决 → 真 launch → measure → decide → 下一任务**。
它不发明判词。只有 `director-rN.md` 真实写 `pass` **且** 所有程序门通过才 `keep_accept`；`pass` 与门冲突 → `conflict_reject`；`fail` → `rollback_candidate_then_continue`。

角色区分：**导演**=外部盲审判词作者（不是执行代理）；**DSH**=执行代理（写候选算子代码、渲染、报告）；**程序**=本目录的解析/量测/门控/状态机（不是作者）。

## 用法（从仓库根）

```bash
python3 research/2026-12-24-p1/controller/p1_controller.py observe --round r1 \
  --pack research/2026-12-24-p1/r1 --labels research/2026-12-24-p1/r1/labels.json \
  --director research/2026-12-24-p1/r1/director-r1.md
python3 .../p1_controller.py task    --round r2 --from-round r1
P1_RSH='bash .runtime/g43/r' P1_REMOTE_ROOT=<private remote dir> \
  python3 .../p1_controller.py launch --round r2
python3 .../p1_controller.py measure --round r2 --pack research/2026-12-24-p1/r2 \
  --labels research/2026-12-24-p1/r2/labels.json --compare r1
python3 .../p1_controller.py observe --round r2 --pack ... --labels ... --director ...
python3 .../p1_controller.py decide  --round r2     # 决定 + 自动生成 task-r3
python3 .../p1_controller.py gates   --round r2
python3 .../p1_controller.py status
python3 .../p1_controller.py alpha-probe --shadow ... --bg ... --out ...
```

`--state` 可换目录（默认 `controller/state/`）。所有输出 JSON 在 `controller/state/`。

## 已修正的导演反例（逐条）

1. **不能按盲码配对**：不同轮同号可能不是同一角度。`measure` 现在按 `angle` 一对一配对（`by_angle`，六个标准角 `front,f34,side,r34,rear,oside`）。缺角/重复角/非 6 标准角 → `SystemExit` 拒绝。
2. **文件名/像素/尺寸反例**：曾把 labels 的 `02.png` 指向 `./01.png` 并填 01 的 sha，角度留 `side`，草案居然通过。现在要求 labels item 名恰为 `01.png..06.png`，目录中图片文件恰为这 6 个（非图文档可共存），拒绝 `./`、绝对路径、symlink；逐帧核 `1920×1080 uint16 RGB`；六份**解码后像素** digest 必须互不相同（重压缩重复也拒绝）。实测该反例已被拒：`REJECT: labels item names must be exactly 01.png..06.png, got ['./01.png','01.png',...]`。
3. **decide 假 pass**：不再只看 `pass`。`gates` 检查：文件齐全、无 veto task、labels/director sha 绑定、pack digest 重算一致、measurement 绑定 observation、launch 绑定 candidate 且 `returncode==0`、`non_regression`（seam 变好，dark/clip 不变差）、`metric_validity`（bool，6 帧、luma mean 30–140、dark≤0.35）、`director_pass`。`accepted = all(gates)`；pass + 任一失败 → `conflict_reject`。
4. **固定候选=盲重跑**：候选在 `controller/candidates/*.json`（DSH 写的算子说明 + runner + code_sha256）。`decide` 后把候选写进 `state.tried`；`task` 只挑 **untried + trial_ready + 命中失败码** 的候选。没有新算子 → `veto:true`（`task-r3.json` 就是如此：R2 候选已 tried，需 DSH 研究并登记新算子后才能跑）。绝不自动重跑同一配方。

## 当前状态（2026-12-24 22:31）

- `r1-observation.json`：from director-r1 → task-r2 (ground 算子)
- `launch-r2.json`：**第二跑**记录（22:30:36 → 22:31:17，rc 0；log sha256 `faa4a278…`）。**第一跑**22:29:06 → 22:29:47，rc 0，原 log sha256 `38321be19ce7f90ccf9f82653cbe69f1bd85c2e04dfb12930da923b523d0a6b2`（导演端记录）——它的 log/记录被第二跑覆盖，**首次日志已不再保留**。更正：第二跑开始于判词 22:30:31 **之后**（执行代理当时还没读到判词，因 r34 天空 clip 做了 `--exposure −0.25` 的 compose 小样），不能写成"判词前"。**已审 ready-r2 原包未变**（digest `53ef6e9d…`）。同一次覆盖也导致 `launch-r2.json.code_sha256.compose_linear` 是 task 快照旧值 `28816127…`；实际执行/远端/public 的 compose_linear sha256 = `945aeef8…`（已核远端）。后续每次 launch 用唯一 ID 的 `launch-<round>-<stamp>.json/.log`，不再覆盖（见 `launch-r2-corrections.json`）。
- `r2-measurements.json`：按 angle 比 R1；seam .915→.438（残差=f34 真实围栏顶线）；dark .176→.0725；clip 0→.02308（non_regression=false）。
- `r2-observation.json`：真实 director-r2（sha256 `89570b51…`，fail，5 codes）。
- `decision-r2.json`：`rollback_candidate_then_continue`，gates 中 `non_regression=false`、`director_pass=false` 如实保留；state.tried 记入 r2 候选。
- `task-r3.json`：`veto:true`（没有新 DSH 算子），等待 DSH 研究并登记。

## 收口（K 分支边界）

- 本控制器的**自动范围仅 R 组**（R1–R7 的 observe→task→launch→measure→decide 与 VETO）。K1/K2/K3 是 Krea 2 独立研究分支，由导演/DSH 组织并记录，**不进入**控制器自动任务循环，也不计入原生 Blender 六角度门槛。
- 不得把 K 分支说成「自主权重学习」：这里只有 prompt / 深度条件 / 场景代理几何的人工设计与逐轮判词，没有模型权重训练。
