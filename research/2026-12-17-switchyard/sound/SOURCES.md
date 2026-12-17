# 声音来源

本轮不使用用户参考影片的音频、对白或配乐。引擎、轮胎、钢索、7.6 吨库体、警笛、路面、街谷反射、配乐和大部分破坏声由构建程序生成。车辆碰撞、折板和碎玻璃混入五个短促的 CC0 实录瞬态。项目副本来自 OpenGameArt 的 [100 CC0 SFX](https://opengameart.org/content/100-cc0-sfx)，来源页以 [CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/) 发布。构建时逐一复核散列。

| 项目副本 | 归档原名 | SHA-256 |
| --- | --- | --- |
| `research/2026-12-16-keel/sound/samples/recorded-glass-short.ogg` | `glass_01.ogg` | `1a767c588055d9db08b548fbe32e0fb5ef9d998318fda269973e31f2d459c431` |
| `research/2026-12-16-keel/sound/samples/recorded-glass-tail.ogg` | `glass_04.ogg` | `4bd640a2bd50919f78076b4f204a63dabf76915e74e9e6e8457444a40fee737f` |
| `research/2026-12-16-keel/sound/samples/recorded-metal-short.ogg` | `metal_02.ogg` | `545c2d698e72e1a3f0f22407fc0567a1f1041d9dbeff528bef0947284b45fdf2` |
| `research/2026-12-16-keel/sound/samples/recorded-metal-cold.ogg` | `metal_11.ogg` | `8f52c3a878e87ea2abb8f7a9fba90d0ec32034393661ddf87ba2b2b086024195` |
| `research/2026-12-16-keel/sound/samples/recorded-slam-heavy.ogg` | `slam_04.ogg` | `2bb8a5ddbe612ca930f449c05c60c0f80af023f497e9aef4af1ba5303fca30fd` |

七段低层道路与车辆质感取自本项目此前原创的 MiniMax H3 镜头。它们在 1,050 Hz 低通后以约 -32 至 -34 dB 混入，只补充低层行驶质感，不承担对白、配乐或关键撞击。源文件为 `research/2026-12-17-crosshaul/takes/` 下的 `mass.mp4`、`armada.mp4`、`sweep.mp4`、`merge.mp4`、`skate.mp4`、`curve.mp4` 和 `escape.mp4`。每段入点、长度、增益、散列和实际采用情况写入 `build.json`。
