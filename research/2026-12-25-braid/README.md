# P1 · 同一辆车的接地、座舱与表面反光

## 第十一轮 · 轴线对齐以后，轮胎受力和轮组外观能否一起通过

**未通过。** 纠正了附件反向位移，胎压变化能驱动四轮的底部形状。盲看侧面时反而偏好旧图，放大后还能看到胎壁发平和中心盖重心问题。第十轮的视觉结论需要收紧。保留修正后的几何，继续研究材质和可见性，停在 P1。

![第十一轮主图](proof/r11.jpg)

[0°](frames/r11/01.png) · [38°](frames/r11/02.png) · [90°](frames/r11/03.png) · [142°](frames/r11/04.png) · [180°](frames/r11/05.png) · [270°](frames/r11/06.png) · [第十轮、物理输入、输出](proof/r11-details.jpg) · [盲看](blind.md) · [轮组](proof/wheels-r11.jpg) · [座舱](proof/seats-r11.jpg)

### 实车数据能支持多少几何

对照 [2020 Huracán EVO AWD Coupé 环拍](https://bringatrailer.com/listing/2020-lamborghini-huracan-evo-awd-coupe-2/)，下载本地核对的 46 张图只发布[尺寸和摘要](log/gallery.json)。这台车有贴膜、不同的内饰和轮圈。用它判断轮廓与部件关系，不能据此拟合当前亮黑漆的反射。[实扫外壳](https://www.illumaesthetic.com/collections/scan-data/products/lamborghini-huracan-evo-3d-scan-2019-2024)和[扫描目录](https://www.3dscangarage.com/vehicles/lamborghini/huracan)未取得可用、可复现的同款全车内外数据。

对相册编号 03 至 20 标注车灯、轮胎上下缘、排气等点，用现有车型尺寸及软约束估计 18 个[相机姿态](log/cameras.json)，480 × 320 观测网格内拟合残差中位数为 3.23 像素。独立的尺度不变特征变换（Scale-Invariant Feature Transform，SIFT）加双向匹配、三视图闭环和射线最小二乘三角化得到 76 个候选。16 个超出车体包围盒，3 个重投影最大误差超过 4 像素，4 个落在重复厘米格。剩下 [53 个候选点](log/tracks.json)偏向尾部，没有以 03–06 开始的有效轨迹。车窗反射也可能被匹配。机位借用了模型尺寸，不能当独立测量。未用这些点改变车身。完整同车实扫仍缺失。

[计算程序](code/scan.py)读入 bat-03.jpg 至 bat-20.jpg，按哈希核对，不上传相册原图。需要 Python 3.13、OpenCV、NumPy、SciPy。三脚架标定板、焦距和同步光照均缺失。下次替换几何前，先以未参加拟合的相机核对轮拱、A 柱、尾灯边缘及尺度。

### 同一胎压下的对照

第六至十轮沿用的接地脚本中，车体下降时，独立创建的制动盘、中心盖和排气圈却往上移。第十一轮在 240 kPa 下重现。前轮、后轮、排气相对预期高度分别偏了 16.60、18.16、17.38 毫米。修正位移方向并把独立的珐琅芯按对应车轮归类。生成轮轴与原轮组包围盒中心的最大差值为 0.028 毫米以内。它只衡量场景内部一致性。[旧值](log/brtest3-alignment.json) · [修正](code/assembly.py) · [复核](log/brfix3-alignment.json) · [对齐图](proof/centres.jpg)

[原装配 90°](frames/ablation/03.png) / [修正后](frames/r11/03.png) 和 [原装配 180°](frames/ablation/05.png) / [修正后](frames/r11/05.png) 使用同种子和同载荷。只更改装配逻辑。正后视牌照底沿的穿透减轻。与第十轮比较还混有载荷改变，不用它归因。[八只可见轮组投影](audit-r11.json)的边缘相关中位数 0.993，最低 0.987，反映生成保留底图的程度。两者共同的错误也可能得高分。

### 受力计算及其局限

用 [Car and Driver 测试](https://www.caranddriver.com/reviews/a30257761/2020-lamborghini-huracan-evo-by-the-numbers/)的 3618 磅折约 1641.1 千克，按[技术资料](https://kurumacatalog.com/wp-content/uploads/2021/01/2019-Lamborghini_huracan-evo_optionlist.pdf#page=13)的 43:57 分配。前后名义胎宽 245、305 毫米。程序默认自测质量与本轮运行值不同，以[运行记录](log/brfix3-pressure.json)为准。单轮约 3460 和 4587 牛。对圆形纵剖面和抛物线胎冠，用 96 × 64 网格积分等效弹性地基反力，二分求平衡，再驱动原胎网格下沉、低处展宽和接地整平。三档表压均为实验假设。等效刚度、胎冠和胎侧鼓包未做台架标定，模型未求胎体内部应力。旧接地模块输出的说明描述它接收给定压缩量这一阶段，实际输入由独立载荷程序提供，间隙按数值字段 0.000003 米执行。

| 假设表压 | 前后下沉 mm | 前后理论接地长 mm | 原网格前后接地跨度 mm |
| --- | --- | --- | --- |
| [180 kPa](checks/brlow3-03.png) | 9.42 / 10.25 | 158.92 / 169.90 | 157.92 / 166.19 |
| [240 kPa](frames/brfix/03.png) | 8.30 / 9.08 | 149.34 / 160.00 | 149.23 / 158.91 |
| [300 kPa](checks/brfirm3-03.png) | 7.51 / 8.24 | 142.17 / 152.56 | 131.52 / 139.36 |

[三档原比例图](proof/pressure-original.jpg) · [求解](code/load.py) · [自测](log/selftest.json) · [接地区间](contact.json)。高压时后轮相差约 13 毫米，需检查胎块弧线采样。较小的变化在全景里不容易分辨。

### 输入、配置与复现

本轮和后续共用 Galaxy Car Showroom [2019 Huracán EVO](https://skfb.ly/pBZKS)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，改动车轮、座舱、材质和尾部。使用 [Poly Haven 16K 实拍全景](https://polyhaven.com/a/hanger_exterior_cloudy)（CC0）。[上轮授权和文件哈希](../2026-12-25-parallax/README.md) · [权重摘要](../2026-12-25-parallax/log/weights.sha256) · [完整提示词](../2026-12-25-helios/cues.json)。未使用影片、声音或时码。只交付静态研究图，合格视频秒数不适用。

在隔离运行目录按第五轮、第十轮、本目录顺序叠放 code，保留前两轮的运行依赖、inverse.json、cues.json、模型和环境图。Blender 4.5.3 Cycles，CUDA，50 毫米，f/8，曝光 +0.45，默认偏航 −18°，AgX，采样 160。生成使用 Krea 2 Turbo BF16、Qwen3-VL 4B、深度低秩适配（Low-Rank Adaptation，LoRA）、8 步 Euler、simple 调度、种子 1287、深度与部件约束的 [optics](../2026-12-25-helios/code/photo.py)。输出均为 2048 × 1152，逐图相机、时间及输入散列在同名 JSON。以第三机位为例，逐任务更改目录名，汇总输入后再采样。

```sh
python3 code/load.py --self-test
BRAID_VARIANT=fixed FRONT_KPA=240 REAR_KPA=240 blender -b --factory-startup --python-exit-code 1 --python code/scene11.py -- --root ../assets --out out/brfix3 --samples 160 --w 2048 --h 1152 --views 3 --edition 8 --yaw -18 --env assets/sky16.hdr
python3 code/buffers.py brfix brfix3
bash code/launch.sh "$GPU" code/photo.py brn3 brfix 3 optics 1287
```

第十一轮 pressure 为旧装配八机位，fixed 为新装配六机位。正式物理输入 14/14，共 189.57 任务秒，主图 6 和旧装配对照 2 合计 8/8，250.95 任务秒，技术失败 0。另外有旧装配与新装配各两档压力补图及一次旧轴复算，见 [checks](checks)。两台 RTX 5090 服务器只占空闲工位。三次 DeepSeek Harness（DSH）页面任务分别编写载荷求解、尾件、座椅脚本。Codex 负责调研、修正、调度、盲看和否决。后两项的试制件先随本轮保留，未用于第十一轮主图。没有要求用户制作和挑图，未做真人验收或跨车型验证。跨模板待验证。

每轮六个角度出现轮数、车舱身份、互穿、漂浮、窗内外关系或明显渲染痕迹任一问题，就不进入 P2。任务耗时逐个相加，不含载入、排队和传输。[生成清单](inventory.json)仅统计正式输入和采样，诊断图另存。
