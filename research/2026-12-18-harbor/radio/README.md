# 《双索·留一条路》对讲录音

[64 秒有声版](../outputs/harbor-64.mp4) · [对应静音版](../outputs/harbor-64-silent.mp4) · [短片台词与声线](cue-64.json) · [长版台词与声线](cue-300.json)

不靠旁白，让人听出蓝车为什么没有走。黄车先警告来车，随后要求松开拖索。让观众有四秒看蓝车司机的手，再把回答延迟到出口。三人都经由车载电台，无需把画外短句误报为嘴型同步。

## 录音记录

使用 [Qwen3-TTS-12Hz-1.7B-CustomVoice](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice) 的预置声线，无真人声音克隆。用项目内的 [演员脚本](../../2026-12-16-structure/sound/actor.py) 执行。模型文件逐一核对了[此前的 12 项散列](../../2026-12-15-recast/logs/voice-reference.json)。固定 qwen-tts 0.1.1、transformers 4.57.3、tokenizers 0.22.2、PyTorch 2.14.1+cu130。每批两句，输出单声道 24 kHz、24 位。模型、临时依赖和机器配置不随影片发布。

| 轮次 | 选角及取舍 | 数量和起始种子 |
| --- | --- | --- |
| [首录](lines.tsv) | Vivian 驾驶黄车，Dylan 驾驶蓝车。原调度员咬字过重。 | 22 句，184203 |
| [低声补录](second.tsv) | 复听后替换 03、06、09、15、17、21，压低呼叫与尾句。 | 10 句，272131 |
| [调度](dispatch.tsv) | 选 Ryan 重录 04、07、13、20，缩短路口指令。 | 4 句，130122 |

36 次合成全部返回，长版选用 22 条，短版选用其中 5 条。[音频与逐句回执](audio/)包括未取用版本，实际混音采用 [mix.py](mix.py) 的映射。对角色设置不同电台频响、细微声像、收发瞬态、音乐与车声短时压低。双撞期间不铺对白。实付未知，复听由制作代理完成，未记作真人验收。

重混时先用 [原声脚本](../editorial/soundtrack.py) 指定 `--first 56.5333 --second 58.9042`，生成两份无对白母带，然后分别用 `python3 mix.py 64` 与 `python3 mix.py 300` 生成对白母带。需要 NumPy、SciPy 和 FFmpeg。
