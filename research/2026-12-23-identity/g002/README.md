# G47 / g002 · IECG 强度消融（不是新算法，不计迭代）

日期：2026-12-23　状态：三颗种子完成；**按机制门禁 REJECT_TUNING_ONLY，作为强度消融保留，不作为成功代数或晋升依据。**

## 问题

只把 g001（iecg-v2）的引导强度放大，能否解决协调端指出的三项失败：金库重复手轮、翻转方向/时机错、倒扣底盘无源发光？预期（实测前登记）：不会；若失败是计算机制缺位而非步长不足，同类缺陷应保留。同时它作为 g003 的强度基线。

## 唯一改动（对 g001）

`constraint.py` 由 `iecg-v2` 改名 `iecg-v3`，仅两处数值：

- `ETA_MAX: 0.06 → 0.10`（×1.67）
- `ETA_SCHEDULE: (0.25,0.40,0.55,0.70,0.85,0.95,1.00,1.00,0.90,0.80,0.65,0.50,0.35,0.20) → (0.40,0.60,0.80,0.95,1.00,1.00,1.00,0.95,0.85,0.75,0.60,0.45,0.30,0.18)`
- 其余损失、原型、σ、14 步、anchor=0.62、提示词、种子、采集/日志框架完全不变；完整 diff 见 `evidence/constraint-v2-to-v3.diff`，测试改动见 `evidence/tests-v2-to-v3.diff`（算法名与两处 toy 阈值 0.995→0.99 随 η 放大调整）。
- 机制门禁：`python3 controller/gate.py --parent g001/constraint.py --candidate g002/constraint.py` → **REJECT_TUNING_ONLY**（归一化 AST 相同，归一化后仅 ALGORITHM/ETA_MAX/ETA_SCHEDULE 常量不同），记录 `controller/gate-g001-to-g002.json`。

## 配置与执行

- 文件：`constraint.py` sha256=`e8de49ca5cfd61c9f33b0726742c76a0f141b2d9b5b1e0cf26696e1c1bcecfca`；`instance.npz` 同 g001 sha=`eef0c223549496f69ab88b7df72ea095679d734cd59b20625da1835c8bb4c914`。
- 三卡：GPU0/1/2，种子 9653171/2/3 → g002-3/4/5；服务端 `sample.sh` 实际调用——提示 `timing.txt`、anchor=0.62、steps=14、hero 首帧/end 末帧、early=true。
- 22:36:57 提交，三卡 22:40:50 左右 `sampled`；耗时（服务端 clock）：g002-3 239 s、g002-4 236 s、g002-5 242 s；三片各 96/96 帧可解码，1344×624（裁切后）24 fps，4.000 s，无音轨。提交 3、服务技术失败 0、封装客户端非零退出但完整回传 3（与 g001 同现象，不重提）。
- 成片原片 sha256：g002-3 `7ed605213a02d200abf1ba3ad792650373a5f41b8d66cd954772588668088943`；g002-4 `ee7d0bb75afec897ff2ff0f183851961a42735c7828d0ae31860415656d82db3`；g002-5 `4a5c41d23a6de61c8b85e20197a0ec6a1d5214609a35f1488004c9fe09250c08`。
- 原始文件：`outputs/g002-{3,4,5}.mp4`、`*-96.mp4`、`*-first44.jpg`、`*-sheet.jpg`、`*.jsonl`（逐帧逐 step）；每步 `applied=14/14`、回溯 0；`clean_loss` 首→末：g002-3 1.1330→0.7141、g002-4 1.0864→0.6909、g002-5 1.1502→0.7066，较 g001 末值（.8464/.8158/.8566）更低；同样只是 latent 代理，不是画面质量分。

## 结果（代理目检；未做新的人类审片）

对照 g001 对应帧与协调端 22:38 的否决项：

| 检查 | g002 实测 | 文件 |
|---|---|---|
| 重复手轮 | **仍在**：g002-3 F56 金库正面与右侧相邻面各有一个手轮；g002-5 F84 金库手轮面仍随视角转到侧面 | `outputs/g002-3-f56.jpg`、`outputs/g002-5-f84.jpg` |
| 倒扣无源发光 | **仍在**：g002-5 F84 朝天底盘/车顶后出现明亮橙色光团，没有可跟随的摩擦源（g002-3/4 后段也有弱烟/斑）；F72 无、F84 有 | `outputs/g002-5-f84.jpg` |
| 翻转时机/方向 | 与 g001 同量级：车约 F24–32 接触抬起，g002-4/5 F48 附近侧立，F52–64 才倒扣；F34 参考已见底盘的时点仍对不上；未达到方向/时点门禁 | `outputs/g002-*-first44.jpg`、`*-sheet.jpg` |
| 身份子项 | 方体数与主车数仍各为一；首帧清晰≠新算法功劳，待裸 H3 对照 | `outputs/g002-*-first44.jpg` |

**增强引导强度只把 latent clean_loss 压低（~.70 vs ~.84），没有消掉任何一项协调端否决缺陷。** 证明“只是步长不够”的假设不成立；下一轮必须更换计算机制（见 g003 LRAG）。

## 结论与留痕

- `g002` = strength-only ablation；门禁拒绝仅调参，不占“新机制改写”名额；不晋级。
- `state.json` / `controller/loop.py` 记录：`attempts` 中 g002 判 `REJECTED`，失败标签沿用 `vault_handwheel_unique / flip_direction_and_roof_chassis_visibility_correct / timing_within_tolerance / no_unsourced_glow / beats_zero_update_ablation`（注意上一段为人工代理目检，未做逐像素自动判定）。
- 结论：g002 仅作 η 对照；g003 必须不同计算机制并通过门禁。

## 自动证据与控制器裁决（2026-12-23 22:48，追加）

- `controller/evidence/probe-g002.json`：g002 与裸 H3 的平均像素差 **5.762 / 5.477 / 9.595**；到 G44 参考 MAE **48.717 / 51.437 / 58.337**（bare：48.750 / 51.446 / 58.452），参考改善 **0.033 / 0.008 / 0.115 像素**，三粒均远低于 1.0 门槛；晚段橙色高亮像素最多 **21 / 395 / 357**（阈值 120），-4/-5 触发评审。
- `controller/state.json`：`g002` → **ABLATION_ONLY_NOT_FOR_PROMOTION**（代码门禁 `REJECT_TUNING_ONLY`）；失败门禁同 g001；不是可计数的机制迭代，也不得因 latent clean_loss 更低而称成功。
