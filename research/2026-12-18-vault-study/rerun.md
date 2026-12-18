# 本地复核与分镜册

在仓库根目录执行。指定与[记录](README.md)散列一致的本地 MP4。准备 Hypit 0.3.8、Node.js 24、FFmpeg、Python 3.11、NumPy 1.26.4、OpenCV 4.11。所有带画面的文件留在忽略目录。更换片源或改帧率后不能复用这套时间码。

## 直接生成本地分镜册

使用已复核的时间线，无须重新跑检测。将下列变量中的 INPUT 换成本地 MP4 的位置。浏览器打开生成的 board.html，可选镜号、场次、机位或带星镜头。若播放器不能读取相对地址，在页面内重新关联同一个本地文件。不会向网络发送。时间码按源视频计，浏览器播放到镜尾时可能多显示一帧，以 CSV 为准。

```bash
set -eu
K=research/2026-12-18-vault-study
D=.runtime/vault-study-replay
V="${INPUT:?Local source MP4 required}"
mkdir -p "$D"
python3 - "$K" "$D" <<'PY'
import json,sys,numpy as np
from pathlib import Path
k,d=map(Path,sys.argv[1:])
t=json.loads((k/'timeline.json').read_text())['shots']
(d/'final.json').write_text(json.dumps([x['l']for x in t]+[t[-1]['r']]))
(d/'net.json').write_text(json.dumps({x['l']:x['net']for x in t if x['net'] is not None}))
m=np.zeros((t[-1]['r'],5))
for x in t:m[x['l'],0]=x['hypit'] or 0
np.save(d/'metrics.npy',m)
PY
python3 "$K/frames.py" "$V" "$D"
python3 "$K/build.py" "$D" "$V"
```

默认每镜取靠近起点、中点和终点的三张图。第 180、244、250、267、386 镜改取最能看清转折的三个时刻。分镜册引用本地源视频，相对地址随分镜册存放位置生成。它内嵌 1,488 张本地审片小图，请勿公开分发。

## 从头复核候选边界

另备 ONNX Runtime 1.23.2。将 [TransNet V2 导出权重](https://huggingface.co/elya5/transnetv2/blob/main/transnetv2.onnx) 放在独立的 D 目录并命名为 cuts.onnx。本轮 SHA-256 为 `c4d54a682bace32f25136ef83ca2c9d403e8f8193775efeb995172a0d95a8e0c`。沿用上面的 K 和 V，使用空白输出目录。这里按参考片固定了裁幅、帧数、采样率和复核清单。

```bash
D=.runtime/vault-study-detect
mkdir -p "$D"
cp "${WEIGHTS:?Model file required}" "$D/cuts.onnx"
hypit media probe "$V" --json > "$D/info.json"
hypit media tiles "$V" --every 6 --columns 5 --rows 5 --cell 222 --to "$D/survey"
hypit media boundaries "$V" --rate 30 --threshold 0.025 --json > "$D/bounds.json"
hypit media tiles "$V" --start 189.8 --end 192.3 --every 0.155 --columns 5 --rows 4 --cell 178 --to "$D/approach"
hypit media tile "$V" --start 269 --end 300 --frames 24 --columns 4 --cell 248 --to "$D/van.jpg"
hypit media tile "$V" --start 515 --end 535 --frames 20 --columns 4 --cell 242 --to "$D/reveal.jpg"
python3 "$K/scan.py" "$V" "$D"
python3 "$K/detect.py" "$V" "$D"
python3 "$K/propose.py" "$D" "$V"
python3 "$K/boards.py" "$D"
python3 "$K/reconcile.py" "$D"
python3 "$K/boards.py" "$D"
```

第一遍看弱候选和相邻画格，第二遍看修订后的镜内首尾。没有标准答案时不按检测分数推断剧情。不同解码器产生轻微分歧时，先核对边界，不要直接沿用镜号拼接另一份剪辑。场次和逐镜描述由代理撰写，分别保存在 [scenes.txt](scenes.txt) 和 [cues.txt](cues.txt)。景别与视角的单字索引见 [build.py](build.py)。字幕、解说和演员台词以听看原文件为准。
