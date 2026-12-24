# P1 · 静止黑色高性能车 · 六角度电影外景（R1–R7）

**状态（2026-12-24 23:20）**：R1–R7 均 fail；K1 fail（4/6 方向）→ K2 fail（6/6 方向，背景/材质漂移）→ **K3 fail（方向 6/6，部件不稳）**。P1 保留，不进视频；本轮收口，停止更多同类深度变体。

**本地对照页 → [review.html](review.html)**（静态、相对路径、无需服务：按 angle 对齐任意两轮 6 图，切换整车/前轮/后轮/1:1，逐轮技术/判词/原图直链）。

- 冻结验收约定：[director-test.md](director-test.md)
- R1 正式判词：[r1/director-r1.md](r1/director-r1.md)（`fail`，`failure_codes = GROUND_HORIZON_CUT, BLACK_CRUSH_REAR, TYRE_DETAIL_LOST, GLASS_HAZE, CONTACT_SHADOW_AMBIGUOUS`）
- R1 六张原图总览（带标签，仅审后 QA）：[r1-qa-sheet.jpg](r1-qa-sheet.jpg)
- R1 首套试拍（被导演先否的 `r1-raw`）：[r1/director-first-six.md](r1/director-first-six.md) · [raw-first-six/sheet.jpg](r1/raw-first-six/sheet.jpg)
- 本轮没有视频；不扩片，不进入动态阶段。

| 匿名编号 | 视角 | 1920×1080 16-bit 原图 | sha256（前 12） |
|---|---|---|---|
| 01 | 正后 rear | [01.png](r1/01.png) | c77f48940edf |
| 02 | 侧 side | [02.png](r1/02.png) | 598ed15cb00c |
| 03 | 对侧 oside | [03.png](r1/03.png) | 4d38ef7b8b95 |
| 04 | 后斜 r34 | [04.png](r1/04.png) | e10d1cfe012a |
| 05 | 前斜 f34 | [05.png](r1/05.png) | 97bd1aaa1a6d |
| 06 | 正前 front | [06.png](r1/06.png) | f76ff3fe7b69 |

映射在导演写完 `director-r1.md` 之后才揭示（[r1/labels.json](r1/labels.json)）。匿名包里只有 `01.png..06.png` 六张图；每张是 Blender/Cycles 原生渲染的 **16-bit RGB PNG**，文字/EXIF 元数据已被 cv2 重写剥除，像素与源文件逐一 `np.array_equal`（见 §8）。

## R2（2026-12-24 22:30，导演判 **fail**；场地/接地保留为 R3 基础）

- 正式判词：[r2/director-r2.md](r2/director-r2.md)（sha256 `89570b519062cdc1779b4069033e35d6e8e97c504ea1ec6bf0a0abca38306015`，22:30:31）
- 六角度总览：[r2-qa-sheet.jpg](r2-qa-sheet.jpg)；匿名原图 `r2/01.png..06.png`（1920×1080 16-bit）；映射 `r2/labels.json`
- 判词：**fail**，同车六角度成立；**"六幅都未再见 R1 路面拦腰切断建筑"**，接地明显改善；但"接地改善与换光、换景同时发生，不能当作单变量证明"。
- `failure_codes = TYRE_DETAIL_LOST, BLACK_CRUSH_REAR, GLASS_HAZE, BODY_FACETING, RIM_FLAT`
- 导演意见（原文摘要）：前挡整片奶灰、机盖反射丢黑漆底色；胎肩近光面、无胎纹；轮圈亮边像白描、轮毂中心实心圆、制动盘黑灰圆板；后斜高光分成三角块、轮拱多边形（钣金折线）；正后排气口与饰条仍黑硬块、尾灯无透镜深度。建议锁 R2 场地，R3 分材质修胎皮/轮圈反射/制动盘/灯内结构/玻璃，材质不治本则做保边几何+顶点法线试验。
- R2 唯一改的算子：**移除 500 m 不透明沥青平面** → HDRI 作为相机可见背景（自有地平线）+ Cycles shadow-catcher 透明 pass（车体+"接地影"）+ **线性 EXR 预乘 over** 合成，再施加与 R1 相同的 AgX Medium High Contrast。**场景也换了**：`stadium_exterior` 8K（Poly Haven，CC0，sha256 `0ebe386c…`，md5 `2e79ce8db8cf3dc667a49fc52ea9522e`），yaw 0°，exposure 0，其它相机/车/材质冻结同 R1。不得把收益归功单一材质算法。
- **Alpha 实测**（[evidence/alpha-probe.json](evidence/alpha-probe.json)，[evidence/alpha/](evidence/alpha/)）：PNG16 shadow（`proj_test/shadow_f34.png`）0.01<α≤0.1 共 18546 px，其中 359 px `maxRGB>α+0.015` → **直通道 STRAIGHT**；加法公式 `fg+bg(1−α)` 会出 355 个亮边像素，over 公式 0 → PNG 用 `fg·α+bg·(1−α)`。**EXR 不同**：Blender 读回同一 shadow EXR，`img.alpha_mode=PREMUL`，同带宽内 `maxRGB>α+0.015` 计数 =0 → `out = fg + bg·(1−α)`（[code/compose_linear.py](code/compose_linear.py) 已按实测修正；曾无条件再乘 α 的写法会黑边，只在预览用过，正式图用修正式）。合成在 Blender 内以 scene-linear float 做，再用同一 AgX 视图变换写 PNG16。
- 程序实测（[controller/state/r2-measurements.json](controller/state/r2-measurements.json)）：接缝弱侧最大 frac 0.915→**0.438**；但残差最大点 f34 行 256 是**围栏/屋顶的真实建筑横线**（已看原尺寸裁片），不是地面硬切——指标只作定位，判词才算。`dark<8` 0.176→**0.0725**；`clip(≥250)` r34 2.3%（天空/云高光），故 **non_regression 门 = false**。曝光 −0.25 EV 的合成小样**另行单列、未替换已审包**，clip 仍 1.68%，不采用（[r2-exposure-minus025-sheet.jpg](r2-exposure-minus025-sheet.jpg)）。
- **反馈控制器**（[controller/README.md](controller/README.md)）：`observe → task → launch → measure → decide → task(r3)` 已真实跑通。R1 observe → task-r2（GROUND_HORIZON_CUT→ground 算子）；`launch` 真跑（22:29:06–22:29:47，rc 0）；measure 按 **angle** 配对（不按盲码）；`decide` 看了真实 `director-r2.md` → `rollback_candidate_then_continue`；`task-r3` 因为 R2 候选已 tried 且没有新的 DSH 算子登记 → **VETO**（必须先由 DSH 研究并登记新算子）。见 [controller/state/](controller/state/)。
- 角色：判词作者=外部导演（非执行代理）；DSH=写候选代码/渲染/报告；程序=`p1_controller.py` 做解析/量测/门控/状态。手写 [hypothesis/rsi-task-r2.json](hypothesis/rsi-task-r2.json) 只是假设登记，不是程序生成。
- **R2 产物**：`r2/`（6 原图+labels+director）、`r2-qa-sheet.jpg`、`controller/`、`code/render_stage_r2.py`、`code/compose_linear.py`、`code/alpha_exr_probe.py`、`evidence/alpha*`、`evidence/tyre-texture-probe.json`、`code/glb_probe.py`。
- **R3 待办（锁 R2 场地）**：`TYRE_DETAIL_LOST`（GLB 胎皮纹理 1024² 灰度 min/中位/max=0/5/9，p90=5，无胎纹法线——[evidence/tyre-texture-probe.json](evidence/tyre-texture-probe.json) 已复核实测）；`BLACK_CRUSH_REAR`（排气/饰条/灯腔）；`GLASS_HAZE`；`BODY_FACETING`（轮拱/翼子板折线）；`RIM_FLAT`（轮毂心实心、轮辐白描、制动盘）。

## 交付目录（最终，按轮）

| 轮次 | 匿名原图目录 | 判词 | QA 总览 | 控制器/证据 |
|---|---|---|---|---|
| R1 | [r1/](r1/)（01..06.png、labels.json） | [r1/director-r1.md](r1/director-r1.md) · [director-first-six.md](r1/director-first-six.md) | [r1-qa-sheet.jpg](r1-qa-sheet.jpg) | [controller/](controller/) · [evidence/](evidence/) |
| R2 | [r2/](r2/)（01..06.png、labels.json） | [r2/director-r2.md](r2/director-r2.md) | [r2-qa-sheet.jpg](r2-qa-sheet.jpg) | [controller/state/](controller/state/) · [code/](code/) |
| 代码 | [code/](code/)（R1/R2 render、linear compose、alpha probe、glb probe） | | | [hypothesis/](hypothesis/) · [evidence/alpha/](evidence/alpha/) |

原始单张入口：R1 [01](r1/01.png)·[02](r1/02.png)·[03](r1/03.png)·[04](r1/04.png)·[05](r1/05.png)·[06](r1/06.png)；R2 [01](r2/01.png)·[02](r2/02.png)·[03](r2/03.png)·[04](r2/04.png)·[05](r2/05.png)·[06](r2/06.png)。


## R3（2026-12-24 22:38 判 fail；材质/法线算子反例）

- 盲包：`.runtime/p1/ready-r3/01.png..06.png`（1920×1080 16-bit），私有 `map-r3.json`；公开 `r3/01..06.png`、`r3/labels.json`、[r3-qa-sheet.jpg](r3-qa-sheet.jpg)。判词 [r3/director-r3.md](r3/director-r3.md)（22:38:41，fail：BODY_GAPS, TYRE_PATTERN_SPILL, GLASS_HAZE, RIM_FLAT, BLACK_CRUSH_REAR, BODY_FACETING，比 R2 倒退）。
- **锁 R2 场地**：stadium_exterior 8K yaw 0°，HDRI 背景 + shadow catcher 接地（R2 算子），同机位/同 50 mm/exposure 0，线性 EXR 预乘 over。
- R3 算子（DSH）：`code/render_stage_r3.py --rework 1`
  - 胎皮 `Meshestyremichelind1_diff`：程序化环向沟槽 Wave(RINGS,Y) + Noise grain → Bump；base 0.030 / roughness 0.50（**但 Base Color 原贴图是 LINKED**，见下）；
  - 玻璃 `Glass_Parts`：α 1.0 + Transmission 0.94 IOR 1.45 rough 0.02 + coat 0.25；
  - 极暗非金属局部 ×2.5 / +0.006–0.008 的黑位抬升（非整体曝光）；`led/red_glass/orange_glass/darkred/light` 材质 Emission Strength 0.4；
  - 全部 mesh shade-smooth；`Huracan_EVO_Paint` 的 22 个物体加 Catmull-Clark Subsurf 1（轮拱/钣金折线试验；**事后看门缝变形风险**）。
- **实测链接状态**（[evidence/r3-linkcheck.txt](evidence/r3-linkcheck.txt)，Blender 4.5.3 glTF 导入后）：
  `Meshestyremichelind1_diff Base Color <- TEX_IMAGE Image Texture Image_60`（**is_linked = True**）→ R3 改的 `Base Color.default_value` 会被贴图链接覆盖、**不生效**；Roughness/Metallic/Normal/Alpha/Transmission/Emission 均 UNLINKED，改动生效。`Glass_Parts` Base Color UNLINKED。`Glass_Parts` 4 个物体中 Object_245（74260 verts，17.4×8.6×4.2）是灯罩类，与 115/273/277 窗类共享材质 → R3 的玻璃一刀切影响灯罩（R4 必须分物体材质）。
- 实测（[controller/state/r3-measurements.json](controller/state/r3-measurements.json) 按 angle 对 R2）：seam .4378→.4378；dark .0725→.0697；clip .02308→.02303。
- 控制器：新候选 `r3-material-normal-v1`（DSH 登记，8 codes 中同列 TYRE_DETAIL_LOST/BLACK_CRUSH_REAR/GLASS_HAZE/BODY_FACETING/RIM_FLAT）；`task-r3`由 r2-observation 生成 → `launch-r3-20261224-223653.json/log` rc 0。

## R4（2026-12-24 22:46 判 fail；R2 几何基准 + 局部胎/轮圈/玻璃分离）

- 盲包 `.runtime/p1/ready-r4/01..06.png` + `map-r4.json`；公开 `r4/` + [r4-qa-sheet.jpg](r4-qa-sheet.jpg)。判词 [r4/director-r4.md](r4/director-r4.md)（22:46，fail；「四轮里更适合作为保留车身结构的起点」）。
- R3 判词（22:38:41，sha256 `f584fce3…`）：**fail，且比 R2 明确倒退**。`BODY_GAPS, TYRE_PATTERN_SPILL, GLASS_HAZE, RIM_FLAT, BLACK_CRUSH_REAR, BODY_FACETING`。R3 应作为反例保留；以 R2 为几何基准；轮胎/轮圈内部按对象分离、车窗/灯罩独立。
- R4 算子（`code/render_stage_r4.py --rework 1`）：**回退** R3 subsurf/全局 smooth（恢复 R2 钣金硬边）；胎皮按对象复制材质，`Generated − (0.5,0.5,0.5)` 以轮轴为中心，径向 `r>0.335` 掩码只作用于胎面/胎肩（不污染轮辐）；`Wave RINGS(Y) scale15 + noise` bump；Base Color 解链后 0.026；`Chrome/Chrome_0` roughness 0→.12；车窗对象 115/273/277 用独立 `Glass_Window_R4`（α.30, trans0, coat.25, rough.025），灯罩 245 保留 R2 `Glass_Parts`；暗材质局部 ×2.5。
- 实测（[controller/state/r4-measurements.json](controller/state/r4-measurements.json) 按 angle）：seam .4378→.4378，dark .0697→.0682，clip .02303→.02308（均在非退化容差内）。
- 控制器反例修正：**固定背景 seam 不再要求每轮严格下降** → `non_regression = now ≤ prev + 0.001`；只有 `target_code==GROUND_HORIZON_CUT` 才用預选绝对阈值 0.05。R3 fail 已 observe→decide=rollback（task-r3 veto→DSH 登记 r4 算子→task-r4→launch ok）。
- 已知未解题：`RIM_FLAT`（仅降 chrome 粗糙度，轮毂中心细节未重建）；`BODY_FACETING`（R4 不改车身，留待保边几何）；`BLACK_CRUSH_REAR`（局部抬暗，R5 判词仍 fail）。

## R5（2026-12-24 22:49 判 fail；轮组表面算子）

- 盲包 `.runtime/p1/ready-r5/01..06.png` + `map-r5.json`；公开 `r5/` + [r5-qa-sheet.jpg](r5-qa-sheet.jpg)。判词 [r5/director-r5.md](r5/director-r5.md)（22:49:15，fail：TYRE_PATTERN_SPILL, RIM_FLAT, BODY_FACETING, BLACK_CRUSH_REAR, GLASS_HAZE）。
- R4 判词（22:46，sha `614813a2…`）：fail；`TYRE_DETAIL_LOST, RIM_FLAT, BODY_FACETING, BLACK_CRUSH_REAR, GLASS_HAZE`，「四轮中当前更适合作为保留车身结构的起点」；建议下次对准轮组实体和表面（区分外胎大物体与共享胎皮材质的较小制动组件；胎面纹、胎侧、金属制动、轮圈分别做）。
- R5 算子（`code/render_stage_r5.py --rework 1`，基于 R4 车身/场景基准）：胎纹带收窄 r>0.42；Wave RINGS scale20 distortion .35 + BANDS(X) 斜纹叠加进 bump；r<0.30 径向制动金属混合（base .10 met .9 rough .35）；Chrome/Chrome_0 roughness .18；车窗 α.22 / coat.12 / rough.018；暗材质局部 ×3.0。
- 实测（[controller/state/r5-measurements.json](controller/state/r5-measurements.json) 按 angle 比 R4）：seam .4378→.4378、dark .0682→.0682、clip .02308→.02308（无退化）。
- 控制器：r4 observe→decide rollback；r5-wheel-surface-v1 DSH 登记 → task-r5 → launch-r5-20261224-224748.json/log rc 0。

## R5 / R6 / R7（2026-12-24 22:48–22:55；轮组实体反例链）

- **R5**（22:49:15 fail，sha `20cbed9f…`）：`TYRE_PATTERN_SPILL, RIM_FLAT, BODY_FACETING, BLACK_CRUSH_REAR, GLASS_HAZE`。胎纹退化成「针织格」；**反例：R5 的 BANDS 斜纹没有乘遮罩**，溢出/过密。停止同类环纹叠加。
- **R6 首版**（22:52:11 fail，sha `be231b21…`）：`RIM_FLAT, BRAKE_OCCLUDED, BODY_FACETING, TYRE_DETAIL_LOST, BLACK_CRUSH_REAR`。首版 R6 脚本 sha256 `73a462c9eb210194ca3a91942e5ce4a936b551887a53c8a22dbab65b02d98a2c`；正前 01 sha 前缀 `7cecb9ef6c8c`。**初版 bug**：新零件没加进 `meshes` → bg pass 隐藏原车却没隐藏新件，漏进背景；旧盘/旧螺栓与新件重叠。原包/原脚本不覆盖，保留为反例。
- **R7**（22:54:53 fail，sha `f610a4e0…`）：`BODY_FACETING, RIM_FLAT, TYRE_DETAIL_LOST, BLACK_CRUSH_REAR, GLASS_HAZE`。R6 修正：新件 append 到 meshes（bg 不漏）、用顶点 bbox 核实轮心（x=1.179/−1.454, y=±0.82, z=.357；外侧面 |y| .946–.963）、转子移到 cy+0.055、bmesh 删旧转子/旧螺栓面（159/164/293/… faces）。判词：「**新刹车盘现在明确可见**」，但盘面过亮偏平、缺摩擦带/卡钳材质；轮辐/翼子板折面仍在。
- **Krea 2 外观上限**（已实测，自由样本）：B 机 ComfyUI 原生 Krea2 headless 一次成功 → [krea2-appearance/](krea2-appearance/)（1024×576，seed 1287，8 steps，CFG 1.0，21.36 s，peak 25.44 GB）。独立单图，只作外观上限参考；**不替代六角度一致性**。此前「缺权重」判断已更正（模型目录是软链）；证据 [evidence/krea2-blocker.md](evidence/krea2-blocker.md)、[krea2-appearance/README.md](krea2-appearance/README.md)。
- 下一步（导演 R7 原文）：对现有低面数资产继续加环纹/调曝光收益有限 → 需可分件细分车身与轮组、配对实车材质灯光观测，或保持同一车身的受控摄影分支；禁止自由出图替代六角度一致性。


## 跨轮总表（判词 / 原图 / 总览 / 小样索引）

| 轮 | 判词 | failure_codes | 关键改动 | 原图（6） | 总览 |
|---|---|---|---|---|---|
| R1 | [fail](r1/director-r1.md) 21:58:47 | GROUND_HORIZON_CUT, BLACK_CRUSH_REAR, TYRE_DETAIL_LOST, GLASS_HAZE, CONTACT_SHADOW_AMBIGUOUS | urban_street_03 + 500 m 不透明地面（根因） | [01](r1/01.png) [02](r1/02.png) [03](r1/03.png) [04](r1/04.png) [05](r1/05.png) [06](r1/06.png) | [r1-qa](r1-qa-sheet.jpg) |
| R2 | [fail](r2/director-r2.md) 22:30:31 | TYRE_DETAIL_LOST, BLACK_CRUSH_REAR, GLASS_HAZE, BODY_FACETING, RIM_FLAT | 去 500 m 平面；stadium_exterior 8K + shadow catcher + 线性 EXR 预乘 over | [01](r2/01.png) [02](r2/02.png) [03](r2/03.png) [04](r2/04.png) [05](r2/05.png) [06](r2/06.png) | [r2-qa](r2-qa-sheet.jpg) |
| R3 | [fail](r3/director-r3.md) 22:38:41 | BODY_GAPS, TYRE_PATTERN_SPILL, GLASS_HAZE, RIM_FLAT, BLACK_CRUSH_REAR, BODY_FACETING | 材质/法线 + 全车 subsurf 1（倒退反例保留） | [01](r3/01.png) [02](r3/02.png) [03](r3/03.png) [04](r3/04.png) [05](r3/05.png) [06](r3/06.png) | [r3-qa](r3-qa-sheet.jpg) |
| R4 | [fail](r4/director-r4.md) 22:46 | TYRE_DETAIL_LOST, RIM_FLAT, BODY_FACETING, BLACK_CRUSH_REAR, GLASS_HAZE | 回退 R2 几何基准；胎皮对象复制+轮轴居中掩码；车窗/灯罩分材质 | [01](r4/01.png) [02](r4/02.png) [03](r4/03.png) [04](r4/04.png) [05](r4/05.png) [06](r4/06.png) | [r4-qa](r4-qa-sheet.jpg) |
| R5 | [fail](r5/director-r5.md) 22:49:15 | TYRE_PATTERN_SPILL, RIM_FLAT, BODY_FACETING, BLACK_CRUSH_REAR, GLASS_HAZE | 轮组表面（密纹，BANDS 未乘遮罩的反例） | [01](r5/01.png) [02](r5/02.png) [03](r5/03.png) [04](r5/04.png) [05](r5/05.png) [06](r5/06.png) | [r5-qa](r5-qa-sheet.jpg) |
| R6 | [fail](r6/director-r6.md) 22:52:11 | RIM_FLAT, BRAKE_OCCLUDED, BODY_FACETING, TYRE_DETAIL_LOST, BLACK_CRUSH_REAR | 首版原创 3D 制动盘/盖/螺栓；bg 漏 + 旧盘重叠 | [01](r6/01.png) [02](r6/02.png) [03](r6/03.png) [04](r6/04.png) [05](r6/05.png) [06](r6/06.png) | [r6-qa](r6-qa-sheet.jpg) |
| R7 | [fail](r7/director-r7.md) 22:54:53 | BODY_FACETING, RIM_FLAT, TYRE_DETAIL_LOST, BLACK_CRUSH_REAR, GLASS_HAZE | R6 修正：bg 不漏、去旧盘旧螺栓、转子外移；**盘孔可见** | [01](r7/01.png) [02](r7/02.png) [03](r7/03.png) [04](r7/04.png) [05](r7/05.png) [06](r7/06.png) | [r7-qa](r7-qa-sheet.jpg) |

**小样/证据索引**：Krea2 外观上限 [krea2-appearance/](krea2-appearance/) · R1 首套试拍 [r1/raw-first-six/sheet.jpg](r1/raw-first-six/sheet.jpg) · R2 曝光 −0.25 EV 未审小样 [r2-exposure-minus025-sheet.jpg](r2-exposure-minus025-sheet.jpg)（未替换已审包）· Alpha 直通道/预乘反例 [evidence/alpha-probe.json](evidence/alpha-probe.json) · 胎皮纹理实测 [evidence/tyre-texture-probe.json](evidence/tyre-texture-probe.json) · R3 链接状态 [evidence/r3-linkcheck.txt](evidence/r3-linkcheck.txt) · 控制器 [controller/README.md](controller/README.md) · 状态 [controller/state/state.json](controller/state/state.json) · 全部判词 [director-test.md](director-test.md) / r*/director-r*.md。
**编号约定**：R2–R7 的 `01..06.png` = front, f34, side, r34, rear, oside；**R1 的映射不同**（01 rear, 02 side, 03 oside, 04 r34, 05 f34, 06 front）。逐轮 `labels.json` 为准。
**时间口径**：未确认的时分以 launch/判词文件 mtime 与 JSON 为准（如 R1 ready 21:58:27 / director 21:58:47；R2 director 22:30:31 / launch 22:29:06–22:29:47、重跑 22:30:36–22:31:17）。

## K1 · Krea 2 depth-control 六角度独立研究分支（2026-12-24 23:10:39 盲包 → 23:11:19 判 fail；不进原生门槛）

- 盲包 `.runtime/p1/ready-k1/01..06.png`（**1024×576**，Krea2 输出 PNG，非 Blender 原生 16-bit 门槛包）+ 私有 `map-k1.json`；公开 `k1/01..06.png` + `k1/labels.json` + [k1-qa-sheet.jpg](k1-qa-sheet.jpg)。
- K0 对照：`k1/k0_nodepth.png`（同 prompt、同 seed 1287、同 1024×576、同 turbo-bf16、8 steps、CFG 1.0；**唯一去掉 depth**）。
- 条件：R7 同六机位导出的 Blender Cycles **Depth（真实相机 Z，1024×576，EXR→逆深度归一 8-bit，非彩色图）**；六个 job prompt 同词同 seed，`strength=1.0`；metadata 六个 `depth_passes=8`（确认控制通路真的执行）。prompt 全文见 k1/01.json：black 2019 Lamborghini Huracán EVO hardtop coupe, five Y-shaped spoke wheels, three-prong LED headlights, wide concrete stadium plaza, overcast soft daylight, 50mm, real car photography.
- 生成：B 机既有 ComfyUI 原生 Krea2 runtime headless（不改共享文件、不启动服务），**GPU0=01–03 / GPU1=04–06 两进程并发**；第 4–6 组第一次因 shell 作用域 `cd` 失败，显式 subshell 补跑（未重提 01–03）。K0 单独 1 张（GPU0）。每张 metadata 记录 depth_passes/秒数。
- **限制（如实）**：depth 脚本用**原始 GLB + 地平面**、复用 R7 机位，**未包含 R7 新加的制动盘/中心盖几何**；K1 的 prompt 与自由 Krea 样本（"a black Italian mid-engine supercar … detailed wheels"）**不是同一词**，所以 K0 才是同词对照。K1 是独立研究对照，**不能替代 Blender 原生六角度门槛**、不进 P2。
- **判词 [k1/director-k1.md](k1/director-k1.md)（23:11:19，fail）**：`REAR_AS_FRONT, GHOST_CONTOUR, BACKGROUND_DRIFT, TRIM_DRIFT`。六预期机位仅 **4/6 大方向正确**；04 应后斜却生成右向前斜、车身两侧透明边框；05 应正后却生成左向前斜（无尾灯尾排）；看台像固定在相机后，01/05/06 右侧长阴影与其余机位光源对不上。K0 同词无 depth 得到右向前斜，黑漆/胎侧/地面阴影有摄影感。深度无法稳定区分同轮廓的车头车尾 —— 头灯文字条件可能在后方机位竞争（待 K2 对照）。
- 深度输入：`k1-depth/depth_01..06.png`（8-bit 逆深度，1024×576，非彩色）；导出 [code/k1_depth.py](code/k1_depth.py) + EXR→PNG [code/k1_depth_to_png.py](code/k1_depth_to_png.py)，方法见 [k1-depth/README.md](k1-depth/README.md)。K1/K2 元数据 `depth` 已改仓内相对路径（`k1-depth/depth_NN.png`），无机器绝对路径。

## K2 · 只修后斜/正后（2026-12-24 23:13；Krea2 depth 分支配对）

- 盲包 `.runtime/p1/ready-k2/04.png`、`05.png`（1024×576）＋同批无 depth 同词对照 `04_nodepth.png`、`05_nodepth.png`。**01/02/03/06 原样继承 K1**（`k1/01.png` 等；[k2-qa-sheet.jpg](k2-qa-sheet.jpg) 与 `k2/labels.json` 的 `inherited_from` 逐张标注）。
- 唯一改动变量 = 提示词：删去「three-prong LED headlights」等前脸条件；04 开头写 `Rear three-quarter view (rear close to camera at image right, nose receding to image left)`；05 开头写 `Direct rear view, symmetric composition`；强调 twin high-mounted circular exhaust pipes、red Y-shaped taillights、rear engine cover louvers、rear diffuser、fixed small rear wing、hardtop、five Y-shaped spoke wheels。
- 其余冻结：同 depth（k1-depth/depth_04.png、depth_05.png）、seed **1287**、turbo-bf16、qwen3vl_4b_bf16、8 steps、CFG 1.0、1024×576、strength 1.0；同批 4 jobs（04/05 depth + 04/05 nodepth 同词对照）。metadata 04/05 `depth_passes=8`，nodepth 为 `{}`。
- 判词 [k2/director-k2.md](k2/director-k2.md)（23:13:42，fail）：`BACKGROUND_DRIFT, TRIM_DRIFT, BADGE_TEXT, LIGHTING_DRIFT`。04/05 方向修复，合并后 6/6 大方向正确；但场地/材质身份/阴影跨视角不一致。无 depth 的 04/05 也给出正确后斜/正后 → 纠正头尾最有说服力的是视角专用描述，不能全归功深度。

## K3 · 场景参照深度条件（2026-12-24 23:18；本轮 K 分支收口验证）

- `/runtime/p1/ready-k3/01..06.png` → 公开 `k3/01..06.png`（1024×576 Krea2 输出）＋ `k3/labels.json`；[k3-qa-sheet.jpg](k3-qa-sheet.jpg) · [k3-depth-sheet.jpg](k3-depth-sheet.jpg) · 位置表 [k3/ObjectPositions.md](k3/ObjectPositions.md)。
- **唯一变化**：在 depth 场景加入**同一组静止、明显不对称的场景代理几何**（一侧长门廊 3 柱，另一侧两段不同高度看台 + 入口门槛；世界坐标固定，统一六相机）；不改 prompt/seed/模型/步数。深度为真实相机 Z。01/06 的 Z 与 K2 逐字节相同（看不见参照物），02/03/04/05 深度变化像素 39107/114217/109949/198752。
- 生成：一次进程批量 6 jobs（单 GPU 0，复用已加载模型），元数据 `depth_passes=8`、`depth=k3-depth/depth_NN.png`、seed 1287、1024×576、8 steps、CFG 1.0。
- 场景代理几何只在深度条件里，**不是生成图里可确认的物体**；是否保留参照由导演判词判定。K1/K2/K3 为独立研究分支，**不计入 Blender 原生六角度门槛**，不进动态。
- **判词 [k3/director-k3.md](k3/director-k3.md)（23:17:37，fail）**：`TRIM_DRIFT, LIGHTING_DRIFT, BADGE_TEXT, BACKGROUND_DRIFT`。**大方向 6/6**；参照几何按预期出现（01/06 深度与 RGB 像素完全相同）。**部件不稳**：04 后斜同深度区域的后轮后反光条 K2 红 → K3 白（诊断选区 x=[600,656)、y=[397,440)：红像素 266→0，亮像素 0→140）；轮圈曲线、尾徽、镜面颜色也漂移。
- **本轮收口**：K3 是最后一次深度路线验证；停止继续同类单帧 depth 变体。下一轮需要的全新输入：**跨视角的部件外观参考**（同一辆车的多角度实拍/材质参考，绑定轮辐、尾灯、反光条、窗框、尾徽）+ **固定真实光照约束**（同一光源方向/曝光），并把反光条、轮辐、车窗跟踪列为独立退步检测。现状不能宣称通过；未进入 P2/动态。

## K3 · 场景参照深度条件（2026-12-24 23:18；本轮 K 分支收口验证）

- `.runtime/p1/ready-k3/01..06.png` → 公开 `k3/01..06.png`（1024×576 Krea2 输出）＋ `k3/labels.json`；[k3-qa-sheet.jpg](k3-qa-sheet.jpg) · [k3-depth-sheet.jpg](k3-depth-sheet.jpg) · 位置表 [k3/ObjectPositions.md](k3/ObjectPositions.md)。
- **唯一变化**：在 depth 场景加入同一组静止、明显不对称的场景代理几何（一侧长门廊 3 柱，另一侧两段不同高度看台 + 入口门槛；世界坐标固定、统一六相机）；不改 prompt/seed/模型/步数。深度为真实相机 Z。01/06 的 Z 与 K2 逐字节相同（看不见参照物），02/03/04/05 深度变化像素 39107/114217/109949/198752。
- 生成：一次进程批量 6 jobs（单 GPU 0，复用已加载模型），元数据 `depth_passes=8`、`depth=k3-depth/depth_NN.png`、seed 1287、1024×576、8 steps、CFG 1.0。
- 场景代理几何只在深度条件里，**不是生成图里可确认的物体**；是否保留参照由导演判词判定。K1/K2/K3 为独立研究分支，**不计入 Blender 原生六角度门槛**，不进动态。
- **判词 [k3/director-k3.md](k3/director-k3.md)（23:17:37，fail）**：`TRIM_DRIFT, LIGHTING_DRIFT, BADGE_TEXT, BACKGROUND_DRIFT`。**大方向 6/6**；参照几何按预期出现（01/06 深度与 RGB 像素完全相同）。**部件不稳**：04 后斜同深度区域的后轮后反光条 K2 红 → K3 白（诊断选区 x=[600,656)、y=[397,440)：红像素 266→0，亮像素 0→140）；轮圈曲线、尾徽、镜面颜色也漂移。
- **本轮收口**：K3 是最后一次深度路线验证；停止继续同类单帧 depth 变体。下一轮需要的全新输入：**跨视角的部件外观参考**（同一辆车的多角度实拍/材质参考，绑定轮辐、尾灯、反光条、窗框、尾徽）+ **固定真实光照约束**（同一光源方向/曝光），并把反光条、轮辐、车窗跟踪列为独立退步检测。现状不能宣称通过；未进入 P2/动态。

## 1 冻结问题、否决项、停止条件

- **问题**：同一辆静止的黑色封闭硬顶高性能公路车，六个独立真实方位（正前、前斜、侧、后斜、正后、对侧）能否**同时**令人信服是电影外景摄影，并保持车辆身份？
- **保持**：硬顶/小窗、门线、灯腔、轮辐、侧进气、后视镜、尾部排气与扩散器在相邻角度可追踪；同一台车、同一场景光照、连续摄影机。
- **否决**（任一成立即本轮 fail）：主体裁切；外观部件跳变；黑色大面积死黑；轮胎/胎壁/接地线不可读；玻璃只剩灰雾；背景被直线硬切或车压在人行道/别的车上；明显廉价模型感。见 [director-test.md](director-test.md)。
- **停止条件**：每轮只看一轮正式包；出现任一否决码即按根因返工，不做同型调参；未通过前不进入 P2、不生成视频。

## 2 输入、授权、哈希

| 输入 | 来源 / 作者 | 许可 | sha256 |
|---|---|---|---|
| 2019 Huracán EVO，`huracan.glb` | Sketchfab · Galaxy Car Showroom · https://skfb.ly/pBZKS | CC BY 4.0 | `7414ca134f854086f91d829f1b96bdf01d16f6d5b06d8ad0382989b862871f68` |
| `urban_street_03_8k.hdr` | Poly Haven · https://polyhaven.com/a/urban_street_03 | CC0 | `310f024954b3dcc0a646861635b1fea857eb40297029776fd9f48dd262d98791` |
| `aerial_asphalt_01_diff_2k.jpg` | Poly Haven · https://polyhaven.com/a/aerial_asphalt_01 | CC0 | `a85ce28b8e6ed90acb0234832969b27f5b73fe055a0d5b94f34fc2943d319fb5` |
| `aerial_asphalt_01_rough_2k.jpg` | 同上 | CC0 | `20fdcdc9fc2a3efef83fd8a3453d2bc0a8543ee3ebb2badf148e4c142704eeff` |
| `aerial_asphalt_01_disp_2k.jpg` | 同上 | CC0 | `33b633f9325fd444f00caeaa8755873f7d0e1013f04b719e8b25f32c36749ea6` |

只使用明确开放的授权资产；未用收费/受限素材、未用电影参考画面、未用任何付费外部 API。资产本体不入库，只记来源与哈希。

## 3 配置（真实参数）

- **渲染器**：Blender **4.5.3 LTS**，Cycles，CUDA，单张 RTX 5090（设备 0 启用，其余关闭）；1 个 Blender 进程连续出 6 个机位，`use_persistent_data=True`。
- **采样**：128 samples/视角，自适应阈值 0.025，denoise 开；max bounces 8（diffuse 4 / glossy 5 / transmission 6 / transparent 8）。
- **画幅**：1920×1080，PNG **16-bit RGB**；视图变换 AgX，look `AgX - Medium High Contrast`，exposure **+0.30 EV**，gamma 1.0；无景深（DOF 关）。
- **镜头**：50 mm / 36 mm sensor，clip 0.05–600 m。机位（方位角从车头 +X 向 +Y 计；距离、机位高度、注视点高度）：

| 视角 | 方位角 | 距离 m | 机位高 m | 注视点高 m |
|---|---|---|---|---|
| 正前 front | 0° | 7.0 | 0.82 | 1.045 |
| 前斜 f34 | 38° | 7.2 | 0.86 | 1.055 |
| 侧 side | 90° | 8.6 | 0.82 | 1.035 |
| 后斜 r34 | 142° | 7.3 | 0.88 | 1.050 |
| 正后 rear | 180° | 7.0 | 0.80 | 1.035 |
| 对侧 oside | 270° | 8.6 | 0.84 | 1.035 |

- **车**：导入 GLB 后整车归一到轴距方向长 **4.520 m**（缩放 0.2537179），刚体绕 Z −90° 使车头朝 +X，底面 z=0，包围盒 x ±2.26 m、y ±1.109 m、z 0–1.1388 m。
- **车漆**（`Huracan_EVO_Paint`）：base (0.0015, 0.0018, 0.0024)，metallic 0.38，roughness 0.18，coat weight 1.0 / coat roughness 0.028 / coat IOR 1.50。
- **玻璃**（`Glass_Parts`）：base (0.018, 0.024, 0.028)，roughness 0.04，alpha 0.24，transmission 0，IOR 1.45，coat 0.65 / 0.025。
- **世界**：`urban_street_03_8k.hdr`，Z 旋转 **+20°**；照明背景 strength 0.55，camera ray 背景 strength 1.0（Light Path 混合）。
- **地面**：500 m 见方不透明沥青平面 z=−0.004，`aerial_asphalt_01` 2K diff/rough/disp，UV scale 0.32，roughness 映射 0.17–0.39，bump strength 0.42 / distance 0.024，coat 0.34 / roughness 0.065。**这块平面就是 R1 的根因**（§7）。
- **种子**：Cycles 默认（seed 0）；没有 prompt、没有生成模型（Blender 路径渲染，不适用提示词）。模型复核为代理目检，正式判词为独立导演盲审（非真人双盲、非用户人工验收）。

## 4 执行

- 2026-12-24 21:57 一台远程 RTX 5090 工位、本轮专属目录内，单进程连续渲染 6 个视角，**总耗时 15.98 s**（日志 [evidence/r1-run-excerpt.txt](evidence/r1-run-excerpt.txt)：front 2.52 / f34 1.52 / side 1.47 / r34 1.49 / rear 1.48 / oside 1.50 s）。
- 成功 6/6，技术失败 0，重试 0。渲染后做 16-bit 原图 → 去元数据匿名包 → 哈希登记。
- 时间线（以 mtime 为准）：ready-r1 文件 21:58:27 → `director-r1.md` 21:58:47 → 交接 handoff 22:08:27 → 本网页会话 web-ack 22:08:31 → R1 公开打包 22:12。
- 早于正式包的首套 `r1-raw`（另一批 HDRI 朝向）已被导演先判 fail，[director-first-six.md](r1/director-first-six.md) 保留；`r1-raw` 原件只放缩略图入口（[raw-first-six/](r1/raw-first-six/)），不改动。

## 5 结果：导演判词（原文摘要，全文见链接）

正式 `director-r1.md`：**fail**，外观可读，**电影级外景摄影 0/6**，不进入 P2。

- 01 正后：车顶通风口与双出排气对得上，但后杠/下格栅/扩散器陷入黑色；树篱和门柱下端被水平直线截断。
- 02 侧：硬顶、小窗、进气、门把手、轮辐吻合；前轮胎肩和刹车盘几乎全黑，窗台和绿篱下方再次硬切。
- 03 对侧：门线/小窗同款、侧玻璃有前后层次；后轮附近地面偏黄，胎壁与接地线缺细节。
- 04 后斜：轮组/侧裙/排气可追；正后方路面像镜面展台，右后阴影与轮胎连在一起，背景中景消失。
- 05 前斜：漆面与楼房反射较有说服力；前挡下部有横向灰条带，轮胎缺质感，左前下唇贴边；仍有截断。
- 06 正前：灯形和机盖线成立；前窗像灰雾，进气腔缺层次，背景房屋下部消失。

复核信号（导演）：01 原图转 8 位灰度，第 637 与 638 行之间左右各 10.5% 边带内，灰度跳变 >13 的比例较低一侧约 93%。仅作接缝定位。

## 6 程序实测（不替代导演判词）

`code/measure_r1.py` 复算（[evidence/r1-measurements.json](evidence/r1-measurements.json)）：8 位灰度 = `uint16 // 257`；在左右各 10.5% 边带找**最强水平不连续行**；`frac = |Δluma| > 13` 的列占比。

| 图 | 方位 | 自动定位边界（0-based 行→下一行） | 左/右边带 frac | 较弱侧 | 全图 luma<8 占比 |
|---|---|---|---|---|---|
| 01 | 正后 | 637→638 | 0.915 / 1.000 | **0.915** | 0.176 |
| 02 | 侧 | 614→615 | 0.866 / 0.522 | 0.522 | 0.088 |
| 03 | 对侧 | 608→609 | 0.244 / 1.000 | 0.244 | 0.102 |
| 04 | 后斜 | 609→610 | 0.209 / 0.687 | 0.209 | 0.140 |
| 05 | 前斜 | 620→621 | 0.010 / 0.129 | 0.010 | 0.085 |
| 06 | 正前 | 440→441 | 0.075 / 0.224 | 0.075 | 0.073 |

01 的复算（0-based 637/638，即 1-based 第 638/639 行）较弱侧 **0.915**，与导演所记约 93% 相符（行号计数起点差 1）。`luma<8` 只是黑色压死的候选信号，不是判词：导演的视觉否决更严格。
其它自动统计（整帧均值 69–88、p99 184–231，无高光溢出 ≥250）说明 R1 并不是整体曝光过曝，而是**地面接缝 + 局部死黑/胎壁细节/玻璃**的问题。

## 7 根因（R1 为何 fail）与 R2 方向

1. **GROUND_HORIZON_CUT（根因）**：世界 HDRI 在相机高度上被一块 500 m 不透明平面整片遮住；CSM 意义上的"地平线"是平面边缘，HDRI 街景/门柱/停放车的下半部被直线切掉。只换 HDRI 朝向没消除成因。R2 必须改地面结构：不再用无限不透明板，改有限近地 + 以相机射线距离透明过渡 / 以 HDRI 做地面投影，并按导演建议换用有真实地面净空的 Poly Haven CC0 外景（候选 `abandoned_parking` / `mall_parking_lot` 等，8K/16K）。
2. **BLACK_CRUSH_REAR**：后视尾灯/后杠/扩散器死黑，R3 处理黑位与灯壳。
3. **TYRE_DETAIL_LOST**：胎肩/胎壁/刹车盘细节被压掉，轮圈只剩亮线；R3 处理。
4. **GLASS_HAZE**：前窗灰雾、座舱层次不足；R3 处理。
5. **CONTACT_SHADOW_AMBIGUOUS**：后斜路面像镜面展台、阴影和轮胎连成块。R2 地面根因修复时同时用真实的接地影过渡，R3 再动阴影/材质。

## 8 文件与复跑

```
README.md                      本报告
director-test.md               冻结验收约定
r1/01.png .. 06.png            匿名 16-bit 原图（盲包原样）
r1-qa-sheet.jpg               带标签总览（审后）
r1/labels.json                审后揭示的角度/哈希
r1/director-r1.md             正式判词
r1/director-first-six.md      首套 r1-raw 判词
r1/raw-first-six/             r1-raw 全图缩略图（角度名）
code/render_stage_r1.py       R1 渲染器（脱敏、默认值= R1）
code/make_ready_pack.py       去元数据匿名包 + 像素相等校验
code/measure_r1.py            接缝/黑位/亮度实测
evidence/r1-measurements.json 实测 JSON
evidence/r1-run-excerpt.txt   去敏运行日志节选
```

复跑（需本地 Blender 4.5.3 与上述资产；脚本内不写主机/路径）：

```bash
blender -b -P code/render_stage_r1.py -- --root <assets> --out out/r1-final \
  --samples 128 --views front,f34,side,r34,rear,oside --yaw 20 --exposure 0.30 --gpu 0
python3 code/make_ready_pack.py --src out/r1-final --out out/ready-r1 --labels out/labels.json
python3 code/measure_r1.py --pack out/ready-r1 --labels out/labels.json --out evidence/r1-measurements.json
```

- 匿名包重新生成时像素与 `r1/01..06.png` 逐一相等；PNG 字节哈希可能因压缩参数不同而不同。
- **版本区分**：公开的 `code/render_stage_r1.py` 是从 R1 实跑后已追加后续 pass-mode 的私有原稿里**清理回 R1 单 pass 的重排版**（去默认绝对路径、去后续原型）；R1 实跑脚本的字节级副本已被后续追加覆盖，不宣称逐字节可复跑。参数值逐项 1:1 保留在本 README §3。
- 没有使用视频；没有其他任务资产；未使用需要授权/付费的材料。

## 9 结论与下一步

- **结论**：R1 失败，保留为对照基线。可复用的部分：同车/同光照/连续六方位 rig、16-bit 原生渲染、匿名盲包/哈希/审后揭示闭环。**不可复用**：500 m 不透明地面。
- **下一轮 R2**：先只改地面根因（真实地面净空 + 有限地面 / HDRI 地面投影 / 接地影衔接），再按新判词处理 R3 黑位、灯壳、胎壁、玻璃。每轮单独匿名包、判词、报告、公开 main。
