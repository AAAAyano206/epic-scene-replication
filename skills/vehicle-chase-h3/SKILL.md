---
name: vehicle-chase-h3
description: 在已有 MiniMax H3 工位上生成原创六秒三车追逐，复核裁切、主体顺序、超车与场景迁移。适用于正面跟拍的三车构图。
---

# 三车追逐的生成与验片

适合追问“换路、改光线后，黑色越野车能否留在画面左侧并超过居中的红色跑车”。右侧为银色轿车。每次请求 6 秒，24 帧/秒。规则和现有证据见[构图实验](../../research/2026-12-14-vehicle-framing/README.md)与[跨模板验证](../../research/2026-12-14-vehicle-transfer/README.md)。只把已实测的条件用于结论。

## 输入和环境

- 输入为实验目录、场景名、镜头模板、种子和片号。场景见 [scenes.json](scenes.json)，镜头模板有 [front](front.txt)、[wide](wide.txt)、[endpoints](endpoints.txt)。前两种用文字生成，最后一种配两张 PNG。每次替换一个 `{{setting}}` 变量。禁止拿未授权影片上传。
- 本地使用 Python 3.10 以上版本、FFmpeg 和 ffprobe 9.1。边界检查另需 NumPy 与 OpenCV，见[检测说明](../_shared/vehicle-visibility/SKILL.md)。先准备检测权重。无需本地服务。
- 生成需要既有 ModelArts 双卡 H3 环境、事先核验过的 SSH 主机和环境变量 `H3_MODELARTS_HOST`，可选 `H3_MODELARTS_PORT`、`H3_MODELARTS_KEY`。调用 [R01 连接脚本](../../research/2026-12-14-h3-vehicle-baseline/run.py)及同目录的提交和收取程序，沿用其权重、8 步推理和原生 1344 × 768 画布。详见[运行前提](../../research/2026-12-14-h3-vehicle-baseline/REPRODUCE.md)。
- 一次提交只占用一组空闲工位。重跑使用新的目录或片号，保留原来的回执。同样的种子不能保证不同部署逐像素一致。

## 生成和收片

在仓库根目录运行。示例使用新的实验路径。`submit` 会产生实际算力开销。先为实验编写 `plan.md`，声明停止规则。冻结只用于三个纯文本新场景，第一次提交前选择种子顺序。

```sh
tool=skills/vehicle-chase-h3
run=research/YYYY-MM-DD-vehicle-check
python3 "$tool/prepare.py" "$run" city --template front
python3 "$tool/take.py" submit "$run" city --seed 26121403
python3 "$tool/take.py" watch "$run" city
python3 "$tool/review.py" "$run" city
python3 skills/_shared/vehicle-visibility/check_visibility.py "$run/outputs/city.mp4" "$run/logs/city-visibility.json"
python3 "$tool/measure.py" "$run/logs/city-visibility.json"
python3 "$tool/audit.py" "$run"
```

- 需要冻结时，在提交前执行 `python3 "$tool/freeze.py" "$run" --create --template front --seeds 26121403 26121402 26121401`，具体顺序按实验计划填写。每次复核执行 `python3 "$tool/freeze.py" "$run"`。片号以 city、bend 或 night 开头，复验在其后加连字符和后缀。脚本校验模板、场景、计划、代码指纹、实际入参和种子顺序，场景是否全部跑完还需查日志。
- 若首尾图来自已收片的 144 帧原生文件，运行 `python3 "$tool/pair.py" "$run" city 0 99`。核对两张图的车辆布局和边缘，再用 `prepare.py ... city --template endpoints --name city-pair`，提交时在新片号之后加 `--frames "$run/outputs/city-0.png" "$run/outputs/city-99.png"`。端点条件应单列实验。
- `watch` 是有限次查询，超时后可对同一片号再用 `watch` 或单次 `collect`。发现空日志或仅有请求意图时，需先核实远端队列和提交记录，避免重复提交。若回执或文件哈希冲突，保留原件并查明原因。不要重启工位。

## 结果与判断

每条保留 `prompts/<片号>.txt` 全文、`logs/<片号>.jsonl` 请求与任务 ID、同名 JSON 回执、媒体检查和车辆框。`outputs/` 只留本地视频、无损输入图及 144 帧缩图。158 帧端点文件另取 144 帧保留首尾，音频同步调整，生成 `-6s.mp4`，检测应使用这一版本。普通文字片直接使用原件。`shots/` 存 15 帧抽图。可用 `grid.py 对照.jpg 片一.mp4 片二.mp4` 按 0、2、4、5.958 秒排图，或用 `reel.py 实验目录 城市片号 弯道片号 夜景片号` 生成 18 秒连播。

`measure.py` 只在三个前景检测框齐全时计算边距和左、中框下沿的纵向差。用连续画面确认颜色与车道，再看车轮接地点、透视及前后顺序是否改变。漏检、眩光、车身遮挡和真实裁切分开记录。仅靠框大小或边距不能判超车成功。回执完整、黑车入画、动作成立和场景命中分别计数，保留失败片和耗时。用 `audit.py` 核对完整收片的批次，技术失败须另列原因。
