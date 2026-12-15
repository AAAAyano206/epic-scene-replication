# 《潮汐线》五分钟原创配乐与动态混音

## 第二版优先试听

针对第一版固定小节、金属鼓突出和电子玩具质感的意见，已新增真实 CC0 管弦乐采样驱动的独立第二版。第一版脚本、配乐和混音接口全部保留。

- 第二版重点试听：`.runtime/redline-music/v2/redline-v2-preview.mp3`
- 第二版完整总谱：`.runtime/redline-music/v2/redline-v2-score.wav`
- 第二版实测报告：[V2_REPORT.md](V2_REPORT.md)
- 第二版素材来源：[SOURCES-v2.md](SOURCES-v2.md)
- 第二版渲染脚本：`render_v2.py`
- 第二版时间线：`timeline-v2.json`

第二版完整总谱为 300.000 秒、48 kHz、立体声、24 位 PCM，实测 -18.4 LUFS、10.2 LU、-1.9 dBTP。57 秒试听的第五段完整覆盖用户否决的 188–200 秒。

本目录提供一套可独立复跑的原创配乐和声音后期接口。初版按照当前七段剧情结构写作，成片未锁剪，因此音乐点位先以秒为单位，锁剪后可只改 `timeline.json` 并重渲染。

## 直接试听

- 五分钟总谱：`.runtime/redline-music/redline-score.wav`
- 42 秒七段式试听：`.runtime/redline-music/redline-preview.wav`
- 便于直接播放的压缩试听：`.runtime/redline-music/redline-preview.mp3`
- 当前无片场声和对白时的编辑混音：`.runtime/redline-music/redline-editorial-mix.wav`
- 音频实测回执：`.runtime/redline-music/audio-receipt.json`

所有交付 WAV 均为 **48 kHz、立体声、24 位 PCM**。总谱恰好 **300.000 秒**。试听把七个叙事段落各抽取六秒并依次拼接，不替代完整总谱。

## 音乐设计

记忆主题以 D 小调七音动机 `D–F–A–G–E–C–D` 为核心。它在拍卖前夕以毡音钢琴出现，在追逐段变成弦乐与铜管，在隧道揭露处降八度收窄，最终在清晨码头恢复为温和版本。这样同一个主题能随剧情变形，而不是每段换一首不连贯的音乐。

配器分为四个可重组乐干。

| 乐干 | 内容 | 默认用途 |
| --- | --- | --- |
| `redline-rhythm.wav` | 低频大鼓、太鼓、军鼓、金属转场 | 速度、碰撞前后的结构标记 |
| `redline-low.wav` | 低音、次低频脉冲 | 豪车重量与推进力 |
| `redline-harmony.wav` | 弦乐和声、短弓固定音型、低铜管 | 悬疑、张力与段落连续性 |
| `redline-theme.wav` | 七音主题、转场气流与揭示音色 | 记忆点与叙事识别 |

四个乐干使用同一个线性总增益，直接相加可以重建 `redline-score.wav`，没有把不可逆母带限制器烧进单独乐干。没有警报器、现成商业配乐或未授权采样。全部乐音由脚本确定性合成，所以本轮许可清单为空。

## 初版实测

| 项目 | 实测结果 |
| --- | --- |
| 五分钟总谱 | 300.000 秒，48 kHz，立体声，24 位 PCM |
| 总谱节目响度 | -18.5 LUFS |
| 总谱响度范围 | 6.6 LU |
| 总谱真峰值 | -3.0 dBTP |
| 42 秒试听 | -18.3 LUFS，5.6 LU，-4.3 dBTP |
| 乐干重组 | 与总谱最大相差 2 个 24 位 PCM 最低有效位，仅为逐乐干量化舍入 |
| 完整渲染 | 12.122 秒，峰值常驻内存 489.1 MB，单线程 |

动态混音接口另用短测试输入实测过一次。片场声为 44.1 kHz 单声道 12 秒，模拟对白为 32 kHz 单声道并延迟五秒；二者均成功转换、补静音到 300 秒。对白存在时记录到配乐最大避让 -7 dB、片场声最大避让 -4 dB，输出仍为 300.000 秒，真峰值 -3.0 dBTP，未触发额外安全衰减。测试输入和测试混音已删除，只保留复跑接口；真实对白尚未交付，因此主回执中的对白避让为零。

自动化与频谱复核在第一遍发现军鼓响弦延伸到过高频段，第二遍已把它改成受限频带并保留鼓腔。当前结论仅覆盖技术规格、动态结构和频谱，最终主观听感仍需结合成片试听，不能把自动检查当人工验收。

## 复跑

在仓库根目录执行。

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  .runtime/gl/bin/python research/2026-12-15-redline/audio/render.py
```

只检查配置，不生成音频。

```bash
.runtime/gl/bin/python research/2026-12-15-redline/audio/render.py --validate-only
```

检查交付规格、真峰值和四个乐干的重组误差。

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  .runtime/gl/bin/python research/2026-12-15-redline/audio/test_render.py \
  .runtime/redline-music
```

脚本用磁盘映射的浮点乐干和 65,536 帧分块写入，单进程、单线程，不启动监听器或守护服务。临时原始数据在成功交付后自动删除，不进入 Git。需要排查合成中间结果时可以加 `--keep-work` 保留。

## 接入片场声与对白

交付两个可选的时间轴 WAV。二者可以是任意采样率或声道数，脚本会用 `ffmpeg` 转成 48 kHz 立体声，并在不足 300 秒时补静音，超出时截断。

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  .runtime/gl/bin/python research/2026-12-15-redline/audio/render.py \
  --mix-only \
  --production /absolute/path/production-sound.wav \
  --dialogue /absolute/path/dialogue-only.wav
```

三个总线在 `timeline.json` 的 `mixing` 中独立控制。

| 参数 | 含义 | 初版默认值 |
| --- | --- | --- |
| `score_gain_db` | 配乐总线电平 | 0 dB |
| `production_gain_db` | 片场声、车辆声与环境声总线电平 | -5 dB |
| `dialogue_gain_db` | 对白总线电平 | 0 dB |
| `score_duck_db` | 检出对白后配乐最大避让 | -7 dB |
| `production_duck_db` | 检出对白后片场声最大避让 | -4 dB |
| `duck_attack_ms` | 避让起动时间 | 90 ms |
| `duck_release_ms` | 避让恢复时间 | 520 ms |

对白检测来自单独对白 WAV 的 10 ms 能量包络。没有对白文件时不触发避让。最终只施加防削波线性总增益，不会改变三个总线的相对比例。每次混音的实际输入、增益、避让和安全增益写入 `audio-receipt.json`。

## 当前边界与下一轮

初版解决的是五分钟叙事弧线、可记忆主题、乐干分离、精确交付规格和对白接口。它还不是逐镜头命中的最终电影混音。拿到锁剪时间、车辆原声和对白时间轴后，下一轮应把碰撞前静默、隧道混响、大桥冲刺重拍点和结尾主题收束精确到画面帧，并按对白实测重新定避让阈值。
