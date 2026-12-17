# 声音来源

本轮不使用用户参考影片的音频、对白或配乐。追逐配乐、引擎主体、湿路、警笛、轮胎、钢索、金库摩擦、翻滚、路障和空间尾音由构建程序生成。碰撞、折板和碎玻璃中混入五个短暂的 CC0 实录瞬态，文件沿用项目内已核验的副本。

这些实录来自 OpenGameArt 的 [100 CC0 SFX](https://opengameart.org/content/100-cc0-sfx)，来源页按 [CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/) 发布。构建时会复核项目副本的 SHA-256。

| 项目副本 | 归档原名 | SHA-256 |
| --- | --- | --- |
| research/2026-12-16-keel/sound/samples/recorded-glass-short.ogg | glass_01.ogg | 1a767c588055d9db08b548fbe32e0fb5ef9d998318fda269973e31f2d459c431 |
| research/2026-12-16-keel/sound/samples/recorded-glass-tail.ogg | glass_04.ogg | 4bd640a2bd50919f78076b4f204a63dabf76915e74e9e6e8457444a40fee737f |
| research/2026-12-16-keel/sound/samples/recorded-metal-short.ogg | metal_02.ogg | 545c2d698e72e1a3f0f22407fc0567a1f1041d9dbeff528bef0947284b45fdf2 |
| research/2026-12-16-keel/sound/samples/recorded-metal-cold.ogg | metal_11.ogg | 8f52c3a878e87ea2abb8f7a9fba90d0ec32034393661ddf87ba2b2b086024195 |
| research/2026-12-16-keel/sound/samples/recorded-slam-heavy.ogg | slam_04.ogg | 2bb8a5ddbe612ca930f449c05c60c0f80af023f497e9aef4af1ba5303fca30fd |

七段低层道路与车辆质感取自本项目原创的 MiniMax-H3 生成镜头。构建程序把它们转成单声道，以 1050 Hz 低通并在 -32 至 -34 dB 混入。它们不提供对白、音乐或关键撞击。

| 项目内源文件 | 时间线用途 |
| --- | --- |
| research/2026-12-17-crosshaul/takes/mass.mp4 | 起始载重道路底 |
| research/2026-12-17-crosshaul/takes/armada.mp4 | 追兵接近 |
| research/2026-12-17-crosshaul/takes/sweep.mp4 | 首次横甩 |
| research/2026-12-17-crosshaul/takes/merge.mp4 | 第二段追逐 |
| research/2026-12-17-crosshaul/takes/skate.mp4 | 路障前的钢索和路面 |
| research/2026-12-17-crosshaul/takes/curve.mp4 | 突围 |
| research/2026-12-17-crosshaul/takes/escape.mp4 | 尾声远去 |

每段实际使用的原文件散列、入点、时长、增益和低通参数会写入 build.json。
