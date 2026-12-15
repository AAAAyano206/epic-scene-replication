# 港城实验二　六个取景能否回到同一工程

**六个指定取景及两个复核机位均从同一工程输出，8/8 有同刻灰模。** 换角度时，车流的位置和方向能对上。近景仍有简化配车，街楼窗光过于整齐。多角度成立不能直接推断画面通过正式成片验收。

![同刻的高空、街景、低机位、近景、雨后和夜景](shots/six.jpg)

## 输入及复现

[实验一主工程](../2026-12-14-harbor-city/outputs/port.blend) · [输入来源与许可](../2026-12-14-harbor-city/README.md) · [四条参考片的具体时间码](../2026-12-14-reference-review/README.md)。未使用参考片像素。时间线 6 秒、24 帧每秒，以下全部为 2.000 秒，Blender 帧 49。道路、车道线和四辆主车不变。白天、雨后和夜景为同一场景的替换光照，雨后表现积水和湿润的表面，没有模拟正在下雨的雨滴。

| 画面 | 焦距 | 灰模 | 核对位置 |
| --- | ---: | --- | --- |
| [高空](shots/skyline.png) | 39 mm | [几何](shots/clay/skyline.png) | 横街、站湾、远端拱门和两侧街屋 |
| [街景](shots/street.png) | 35 mm | [几何](shots/clay/street.png) | 从对面看红黑两车，前排车辆有遮挡 |
| [低机位](shots/low.png) | 36 mm | [几何](shots/clay/low.png) | 红车轮胎、黑车和玻璃顶站亭 |
| [车身细节](shots/detail.png) | 47 mm | [几何](shots/clay/detail.png) | 轮辋、后视镜、门板和灯带。主体有意占满画幅 |
| [雨后](shots/rain.png) | 38 mm | [几何](shots/clay/rain.png) | 从车尾看公交向行车道并入，拱门在远端 |
| [夜景](shots/night.png) | 40 mm | [几何](shots/clay/night.png) | 同一排店面，灯光落在湿路和车漆上 |
| [反向复核](shots/reverse.png) | 35 mm | [几何](shots/clay/reverse.png) | 换到街对面回望主车与公交 |
| [斜俯复核](shots/wide.png) | 29 mm | [几何](shots/clay/wide.png) | 查验四车间距和车道归属 |

直接渲染和灰模均来自 Blender 4.5.3 LTS 的 Cycles 引擎。灰模用视图层材质覆盖，保留太阳和路灯，未用屏幕录制。彩色图 1280 × 720、16 采样，灰模 960 × 540、4 采样。快门关闭，AgX，场景种子 137。逐张记录世界坐标、镜头矩阵、镜头焦距、耗时、工程及图片 SHA-256。[彩色回执](shots/receipts.jsonl) · [灰模回执](shots/clay/receipts.jsonl) · [复现入口](../../skills/harbor-city/views.sh)

## 失败与执行

[初版跟拍尾帧](shots/rejected-tracking.png) 裁掉银车。后移并收紧焦距后，[主镜头四车包围盒](../2026-12-14-harbor-motion/logs/frustum.json) 144 帧均在画内。此结论仅适用于高机位全程跟拍。静帧里低角度自然遮挡，车身特写刻意裁切，无法按全景计数。未核验远景人脸。

彩色 8 张共 44.33 秒，灰模 8 张共 19.62 秒。最终 16 张均有图像与回执，试拍失败样例另存。无 H3 调用、无生成提示词。

**下次值得重拍的条件**　替换近景配车、引入真实店面内景或有明确的美术方向修改。先在相同机位验证反射与玻璃，不再以增加车数作为画质改进。
