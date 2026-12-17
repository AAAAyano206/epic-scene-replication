# 声音素材来源

本轮不使用电影音轨、上一部作品整段声音或来源不明的网络素材。基础混音中的环境、车辆、轮胎、卷筒、碎石、沙尘和原创配乐均由程序生成。以下三个极短实录只作为金属与冲击的瞬态层，混音时经过变速、滤波、阻尼、声像与重新分层。

三个文件选自 OpenGameArt 的 [100 CC0 SFX](https://opengameart.org/content/100-cc0-sfx)，来源页将素材以 [CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/) 发布，允许修改、公开分发和商业使用。

| 文件 | 归档原名 | SHA-256 |
| --- | --- | --- |
| `recorded-metal-short.ogg` | `metal_02.ogg` | `545c2d698e72e1a3f0f22407fc0567a1f1041d9dbeff528bef0947284b45fdf2` |
| `recorded-metal-cold.ogg` | `metal_11.ogg` | `8f52c3a878e87ea2abb8f7a9fba90d0ec32034393661ddf87ba2b2b086024195` |
| `recorded-slam-heavy.ogg` | `slam_04.ogg` | `2bb8a5ddbe612ca930f449c05c60c0f80af023f497e9aef4af1ba5303fca30fd` |

构建程序会在使用前核对哈希。若文件被替换，构建直接失败，不会把未知素材带进公开成片。共享素材库内另有玻璃录音，本场面没有玻璃破碎，因此没有读取或混入。

封片另用本次生成的 12 段音效。源文件均在 [takes](../takes/) 中，每段的起点、长度和增益见 [finish.py](finish.py)。未混入第三方电影或歌曲。
