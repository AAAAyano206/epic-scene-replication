# 追车成片声音工具

`score.py` 根据剪辑时间线生成 48 kHz、双声道、16 位 PCM 声音。引擎、湿路轮胎、城市空气、刹车、车辆掠过、撞击、翻滚、车身擦地、玻璃碎裂和配乐均由 NumPy 程序合成，不读取录音、采样库、音色库或生成式音频。

## 调用

```sh
.runtime/gl/bin/python skills/harbor-impact/score.py \
  research/2026-12-14-harbor-impact/logs/timeline.json
```

默认写入：

- `research/2026-12-14-harbor-impact/outputs/score.wav`
- `research/2026-12-14-harbor-impact/logs/score.json`

可用 `--output` 和 `--log` 覆盖。相同时间线、种子与 NumPy 版本生成相同 PCM。测试输入见 `research/2026-12-14-harbor-impact/logs/score-test-timeline.json`。

## 时间线

```json
{
  "duration": 16.0,
  "seed": 261214,
  "events": [
    {"time": 5.55, "kind": "brake", "pan": 0.22, "gain": 1.0},
    {"time": 6.15, "kind": "hit", "pan": 0.34, "gain": 1.0},
    {"time": 7.15, "kind": "roll", "pan": -0.18, "gain": 1.0},
    {"time": 15.25, "kind": "end", "pan": 0.0, "gain": 1.0}
  ]
}
```

`kind` 支持 `engine`、`brake`、`pass`、`hit`、`roll`、`scrape`、`glass` 与 `end`。`pan` 范围为 -1 至 1，分别对应左、中央、右。`gain` 范围为 0 至 4。`end` 从标记前 0.65 秒开始收尾，标记后 0.55 秒降至远景底噪。

## 复核范围

工具自动写出事件、时长、采样规格、峰值、均方根、削波样本数、哈希和生成耗时。测试时间线实测 16 秒，积分响度约 -16.2 LUFS，真峰值约 -0.8 dBTP，重复两遍 WAV 哈希一致。

程序拟音可以精确改时点并形成稳定底稿，仍需要结合最终画面人工试听。它没有使用具体车辆的实测录音，也没有卷积真实街区或车内空间的脉冲响应。若最终画面需要品牌可辨的动力声、近距离玻璃质感或影院级混音，应在许可清晰的专业素材和人工混音条件变化后重开声音验收。
