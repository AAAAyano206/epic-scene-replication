# 声音来源

本轮不取用用户参考电影的原声，也不复用此前五分钟成片的混音。发动机、道路、警笛、钢索、轮胎、桥下反射、碎片和配乐均由确定性程序重新生成。

程序加载 `research/2026-12-17-crosshaul/sound/build.py` 作为基础声学库。该库中的五个实录瞬态来自 OpenGameArt 的 [100 CC0 SFX](https://opengameart.org/content/100-cc0-sfx)，来源页标注 [CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/)。构建前会核对以下哈希。

| 文件 | 原归档名称 | SHA-256 |
| --- | --- | --- |
| `recorded-glass-short.ogg` | `glass_01.ogg` | `1a767c588055d9db08b548fbe32e0fb5ef9d998318fda269973e31f2d459c431` |
| `recorded-glass-tail.ogg` | `glass_04.ogg` | `4bd640a2bd50919f78076b4f204a63dabf76915e74e9e6e8457444a40fee737f` |
| `recorded-metal-short.ogg` | `metal_02.ogg` | `545c2d698e72e1a3f0f22407fc0567a1f1041d9dbeff528bef0947284b45fdf2` |
| `recorded-metal-cold.ogg` | `metal_11.ogg` | `8f52c3a878e87ea2abb8f7a9fba90d0ec32034393661ddf87ba2b2b086024195` |
| `recorded-slam-heavy.ogg` | `slam_04.ogg` | `2bb8a5ddbe612ca930f449c05c60c0f80af023f497e9aef4af1ba5303fca30fd` |

这些短实录只承担玻璃、金属和重击的瞬态。程序对其变速、阻尼、声像和分层，整段车辆运动及配乐没有外部录音输入。最终输出需要保留这份来源说明。
