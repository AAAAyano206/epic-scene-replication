# 港城远景人群迁移

## 用途

在现有港城 Blender 工程中生成原创临时封路步行活动。脚本复用 `skills/harbor-city/extras.py` 的关节行走者，生成 **110 人**、双向运动和可重复的伞具与服装变化。`closure` 保留十条分流基线，`promenade` 使用二十二个错落小组和横街轴斜俯拍机位。机位是环境远景，不把低细节人物当近景资产使用。

## 输入

- 一个已经包含港城道路、树木、路灯和 `Drive.*` 车辆层级的 `.blend`
- 整数种子，默认 `137`
- 变体 `closure` 或 `promenade`

脚本只拥有 `TRANSFER • Crowd closure` 集合和 `CAM • crowd transfer wide`。重复运行会先移除这两个同名生成结果，不会修改 `harbor-city` 的主场景脚本。

## 输出

- 带人群的 `.blend`
- `harbor-crowd-audit-v1` JSON
- 审计包括人数、雨伞数、双向人数、速度、身体比例、逐关键帧最小间距、树木与路灯余量、隐藏车辆数、远景机位距离和三时点全员画幅投影

## 调用

```bash
.runtime/gl/bin/python skills/harbor-crowd/crowd.py \
  --input .runtime/gauge.blend \
  --output .runtime/gauge-crowd.blend \
  --log research/2026-12-14-harbor-transfer/logs/crowd-gauge.json \
  --seed 137
```

正式工程到位后只替换 `--input`、`--output` 和 `--log`。脚本不请求 GPU，也不启动服务。

新版错落人群调用如下。

```bash
.runtime/gl/bin/python skills/harbor-crowd/crowd.py \
  --input research/2026-12-14-harbor-city/outputs/port.blend \
  --output research/2026-12-14-harbor-transfer/outputs/promenade.blend \
  --log research/2026-12-14-harbor-transfer/logs/promenade.json \
  --seed 137 --variant promenade
```

## 场景约束

- 人群在横向道路 `y≈52` 的临时封路区域活动，车辆层级只隐藏，不删除。
- 相机固定在主街中心轴 `x=0`，不进入街边建筑体量。
- `promenade` 相机名为 `CAM • crowd promenade oblique`，位于横街轴高位并检查人物脚底与头顶均在安全画幅内。
- 每位人物的根节点和可渲染子对象使用同一个 `pass_index`，编号完整覆盖 `1–110`。
- 每条流线保持同向，相邻流线反向，中心线间隔 **1.5 米**。
- 身体与雨伞使用不同安全半径，抽查全部 37 个行走关键帧。
- 树、路灯和信号柱作为静态障碍物参与余量检查。
- 自动检查只证明脚本轨迹和几何余量，不等于近景人物质量、布料模拟或人群行为学验证。

## 依赖与限制

- 使用 `.runtime/gl/bin/python` 中的 `bpy` 和仓库现有 `harbor-city` 模块。
- 行走循环由 `extras.walk` 提供，人物为远景程序化几何，没有面部表演、布料动力学、个体避障反应或真实动作捕捉。
- 车辆按 `Drive.*` 命名约定隐藏。正式工程若更改车辆根节点命名，审计会因隐藏数为零而停止。
- 正式工程仍需做构图渲染和人工画面验收。

## 正式两次构建及像素复核

初版在横街受遮挡，下面的第二条命令改为斜俯拍与 22 组错落的人群。对应可见人数由真实物体编号另测，不能把投影落在屏内当作可见。

```sh
p=.runtime/gl/bin/python
d=research/2026-12-14-harbor
"$p" skills/harbor-crowd/crowd.py --input "$d-city/outputs/port.blend" --output "$d-transfer/outputs/crowd-initial.blend" --log "$d-transfer/logs/crowd-initial.json" --seed 137
"$p" skills/harbor-crowd/crowd.py --input "$d-city/outputs/port.blend" --output "$d-transfer/outputs/promenade.blend" --log "$d-transfer/logs/promenade.json" --seed 137 --variant promenade
"$p" skills/harbor-crowd/visible.py --device CPU --samples 3
```

[物体编号实测](../../research/2026-12-14-harbor-transfer/logs/crowd-visibility.json) · [人群和车辆测试](../../research/2026-12-14-harbor-transfer/outputs/scale-6s.mp4)
