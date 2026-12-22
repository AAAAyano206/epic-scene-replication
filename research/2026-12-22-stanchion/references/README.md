# Stanchion · 公开参考素材登记

[迈阿密侧翻动作参考](miami.md)另列。本目录只保存公开素材的来源、许可、散列和复核结果。原始视频保存在本机私有目录 `.runtime/stanchion/plates/`，不提交 Git，不上传仓库。

## 1. 车辆翻滚与道路接触

### SUV 倒扣，终态参考

- 文件 `SUV Rolls Over And Crashes Into Existing Accident - 2000.webm`
- Wikimedia Commons 来源页 <https://commons.wikimedia.org/wiki/File:SUV_Rolls_Over_And_Crashes_Into_Existing_Accident_-_2000.webm>
- 原始文件下载入口 <https://commons.wikimedia.org/wiki/Special:FilePath/SUV_Rolls_Over_And_Crashes_Into_Existing_Accident_-_2000.webm>
- 来源页面记录为 2000-01-18，1920 × 1080，约 66.168 秒，VP9/Opus
- 页面将固定交通监控记录标为公共领域，作者字段为 CCTV
- 本机文件 `.runtime/stanchion/plates/suv-rollover.webm`
- SHA-256 `4bc2f32c2e9026fdaacab281a2fb694ef97b310aa20461e8822fbc31fa0d1a86`

抽帧确认主体是四轮 SUV，能看到四个车轮、底盘朝向和倒扣后的车顶接地。素材适合观察车辆身份、轮组数量、倒扣姿态和滑停终态。翻滚过程发生在远景低清监控画面中，不用于量化钣金压溃深度。

### EGM 监控片，降级为道路接触参考

- 文件 `EGM TEMMUZ 2022 Kaza 1.webm`
- Wikimedia Commons 来源页 <https://commons.wikimedia.org/wiki/File:EGM_TEMMUZ_2022_Kaza_1.webm>
- 原始文件下载入口 <https://commons.wikimedia.org/wiki/Special:FilePath/EGM_TEMMUZ_2022_Kaza_1.webm>
- 来源页面记录为 2022-08-12，1920 × 1080，约 14.813 秒，VP9/Opus
- 版权状态为作者公开领域授权。页面列出的作者为 Emniyet Genel Müdürlüğü Trafik Başkanlığı，页面也说明这是固定交通监控画面
- 本机文件 `.runtime/stanchion/plates/egm-rollover.webm`
- SHA-256 `4309f49aaa6eab1fa5e04cd09824b5b8c9880a3c9d0114c2b112bd8e5d921760`

抽帧复核发现主体混有汽车和两轮车，不能把这段标成汽车翻滚证据。它降级为固定俯视机位中的湿路反射、交通遮挡和道路接触参考，不用于车辆身份、车顶压溃、轮组结构或汽车翻滚验收。

## 2. 城市街景与湿地光照

- 文件 `Street in Mumbai (video) 01.webm`
- Wikimedia Commons 来源页 <https://commons.wikimedia.org/wiki/File:Street_in_Mumbai_(video)_01.webm>
- 原始文件下载入口 <https://commons.wikimedia.org/wiki/Special:FilePath/Street_in_Mumbai_(video)_01.webm>
- 来源页面记录为 2016-03-29，960 × 540，约 22.066 秒，VP9/Opus
- 作者为 Nicolas Vigier，许可为 CC0 1.0。来源页还列出了原始 Vimeo 条目
- 本机文件 `.runtime/stanchion/plates/mumbai-street.webm`
- SHA-256 `c684ef366d2e771ffcf7fbe414688c14596e33917b569d39a499d87e7c1ab599`

画面可用于观察城市天际线层次、车流遮挡、远近物体的相对运动和固定机位的曝光变化。它是白天、非湿路、非碰撞素材，适合做街区结构与遮挡参考，不适合直接充当当前雨夜桥面底片。

## 复核产物

- `.runtime/stanchion/plates/suv-contact.jpg` 是 SUV 素材的 4 × 4 接触表，按 1/4 秒抽帧
- `.runtime/stanchion/plates/egm-contact.jpg` 是 EGM 交通素材的 4 × 4 复核表，按 2 fps 抽帧，已标注为混合交通，不能作为汽车翻滚依据
- `.runtime/stanchion/plates/mumbai-contact.jpg` 是城市街景的 4 × 4 运动表，按 1 fps 抽帧
- `measure.py` 对本地 WebM 记录帧数、时长、每隔五帧的整幅稠密光流。测量值用于参考，不能替代真人审片

这些素材只作为部件级身份、车顶接触和城市遮挡的公开基准。生成模型不得把素材原帧当作当前镜头的内容来源，除非单独登记输入授权和改编关系。
