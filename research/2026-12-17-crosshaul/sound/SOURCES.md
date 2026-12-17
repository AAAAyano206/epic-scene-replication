# 声音素材来源

《双索》不使用参考电影、生成片源、旧项目母版或来源不明的网络声音。雨后城市、双皮卡、双索、金库、轮胎、警笛、桥下反射、碎片和原创配乐均由本轮程序生成。以下五个极短实录只作为金属、玻璃和重击的瞬态层，程序会在构建前核对哈希。

素材来自 OpenGameArt 的 [100 CC0 SFX](https://opengameart.org/content/100-cc0-sfx)，来源页以 [CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/) 发布，允许修改、公开分发和商业使用。

| 本地文件 | 归档原名 | SHA-256 |
| --- | --- | --- |
| `recorded-glass-short.ogg` | `glass_01.ogg` | `1a767c588055d9db08b548fbe32e0fb5ef9d998318fda269973e31f2d459c431` |
| `recorded-glass-tail.ogg` | `glass_04.ogg` | `4bd640a2bd50919f78076b4f204a63dabf76915e74e9e6e8457444a40fee737f` |
| `recorded-metal-short.ogg` | `metal_02.ogg` | `545c2d698e72e1a3f0f22407fc0567a1f1041d9dbeff528bef0947284b45fdf2` |
| `recorded-metal-cold.ogg` | `metal_11.ogg` | `8f52c3a878e87ea2abb8f7a9fba90d0ec32034393661ddf87ba2b2b086024195` |
| `recorded-slam-heavy.ogg` | `slam_04.ogg` | `2bb8a5ddbe612ca930f449c05c60c0f80af023f497e9aef4af1ba5303fca30fd` |

实录瞬态经过变速、阻尼、重新分层、声像和空间尾音处理，不能把其中任何一个单独文件当作成片碰撞声。

## 生成镜头原声

本轮只从项目原创 H3 生成镜头中选取与画面相符的车辆和道路底声。每段都转为单声道质感层，以 **950–1150 Hz 低通、-30 至 -33 dB** 混入；不使用其中的高频警笛、对白或音乐。清单与时码位于 `h3-selected.json`，构建程序会把源文件哈希写入 `build.json`。

| 项目内源文件 | SHA-256 | 成片入点 | 处理目的 |
| --- | --- | ---: | --- |
| `takes/mass.mp4` | `a9ddc016c00c956f0ad85a2e93f127c372453c6742295236f1a04d23fd18300e` | 0.00 秒 | 首段载重与贴地道路底 |
| `takes/armada.mp4` | `b7fb9727a4ecdd48cdb88d57079dfe971ecc236dc13e0ef1a4507755b9ee8afa` | 10.71 秒 | 多车擦镜的低层道路质感 |
| `takes/pilot.mp4` | `616615bc3eb04be21e92c6f6053343840745ecf9ba10c1d67f2f7ebfc0db9820` | 18.79 秒 | 车内低通环境与引擎底 |
| `takes/sweep.mp4` | `fb8eadcdb80e53478a9a35bcff11ddcc2bab9ff297c091de0b0f3cce08d3c4e1` | 21.13 秒 | 甩尾段连续道路与负载感 |
| `takes/merge.mp4` | `b528f6ca95f2fc43257a2db088f70ce45a1cedfa0970b367c44183c27a3ec893` | 42.21 秒 | 高架逼近的低层车流底 |
| `takes/skate.mp4` | `7a3304a595e2dd2101aee0ff0cfe19e5ef847f13f543d10db22f6094204cc8a1` | 51.46 秒 | 第二次横甩时的连续车声 |
| `takes/curve.mp4` | `ac58240608e7ea547c7b941b4e0448a58265fc48f55e28c37bbdf977736133e5` | 57.92 秒 | 脱围初段道路和加速底 |
| `takes/escape.mp4` | `577ce5aed3897c00b8cf6e2ffa0e46f4c5e6637efc334b624f66007d686b5a30` | 60.17 秒 | 远去段连续道路尾声 |

这些片段均为本项目当前生成素材，不是外部电影或参考片原声。未列入上述清单的 H3 音频没有进入母版。
