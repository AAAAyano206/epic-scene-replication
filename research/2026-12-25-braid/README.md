# P1 · 同一辆车的接地、座舱与表面反光

## 第十四轮 · 保持所有三维输入不变，能否靠模型补足表面纹理

**否决。** 轮胎边缘有了纹理，漆面却多出机库没有的暖色亮带。正面引擎盖折线变白，38° 后翼子板沿轮拱出现起伏条带。不能把更强的明暗对比当作车漆匹配。保留本轮全套失败图，对照页默认仍选第十三轮。

![第十四轮六角失败对照](proof/r14.jpg)

[0°](frames/r14/01.png) · [38°](frames/r14/02.png) · [90°](frames/r14/03.png) · [142°](frames/r14/04.png) · [180°](frames/r14/05.png) · [270°](frames/r14/06.png) · [编号盲看](blind.md) · [放大查看暖色伪影](proof/grade14-detail.jpg) · [交互对比](review.html)

唯一变化为 [surface.py](code/surface.py) 的去噪策略。使用上轮 brref 六张原输入，在八步预测中分离 3 × 3 与 9 × 9 的局部变化，按材料编号在车漆、玻璃和橡胶区放开中高频，方向盘、卡钳、接缝和小标记作为保护区。没有修改模型权重或在解码后贴图。原深度约束、光源、镜头、提示词和种子 1287 不变。另以 2039 复跑[正前](frames/seed14/01.png)、[正侧](frames/seed14/03.png)。

与第十三轮同机位相减，车漆内区每通道绝对差的六角中位数为 10.64 级，橡胶 5.67，轮圈金属 3.32。可见轮组边缘与物理输入相关中位数从 0.993 到 0.990，142° 方向盘支撑区从 0.998 到 0.963。小部件遮挡区对像素偏移敏感。[分区统计](regions.json) · [计算方法](code/compare.py) · [轮组](proof/wheels-r14.jpg) · [座舱](proof/seats-r14.jpg)

主图 6/6 用时 208.83 任务秒，复测 2/2 用时 59.78 秒。第一台 5090 另完成[318° 几何补测](checks/brdt7-07.png)，459.75 秒。该图为上轮 detail 设定下的独立物理输入，未当作六视角生成结果。没有同光同角实拍留出集。下一步只在胶胎区域放开额外残差，并核查车漆有无连带变化。

## 第十三轮 · 低扁平比胎块的接触跨度和座舱透射能否经得住放大

**几何与前窗局部有进步，整车未过。** 第十二轮和本轮只看全图很难分清。前挡右后方的颗粒改善可以在原图里找到，侧面仍像空车壳，胶胎过于光滑。没有推进 P2。

![第十三轮六机位](proof/r13.jpg)

[0°](frames/r13/01.png) · [38°](frames/r13/02.png) · [90°](frames/r13/03.png) · [142°](frames/r13/04.png) · [180°](frames/r13/05.png) · [270°](frames/r13/06.png) · [第二种子](proof/seed13.jpg) · [逐轮细节](proof/rounds.jpg) · [盲看](blind.md) · [交互对照](review.html)

### 三组独立核对

1. [原网格](proof/pressure-original.jpg)与[加密网格](proof/pressure-refined.jpg)保持四轮尺寸、每圈 84 块、沟槽、材料、光源、接地算法和 160 采样不变。只在单块胎冠的弧段之间加七个采样点。180、240、300 kPa 的前轮网格跨度为 160.14、149.49、143.44 毫米，后轮为 168.62、159.19、154.06 毫米。六项中最大绝对误差从 13.20 降到 1.51 毫米。180 和 240 kPa 前轮各自多出约 0.22 和 0.04 毫米的绝对误差。这个试验验证离散网格跟随等效胎冠，不能用于预测实车接地斑或轮胎刚度。[代码](code/tread.py) · [分项数值](contact.json)
2. [正面五组局部](proof/windows.jpg)从上到下是第十二轮底图、高采样加密胎面、再改座椅、第十二轮输出、本轮输出。正面 160 提到 640 采样，其他主视角提至 320。后视镜右下方 45 × 30 像素固定区域，灰度减去小尺度高斯平滑后的标准差，底图从 4.93 降至 2.46，生成图从 3.68 降到 2.43。盲看偏好 07。该指标包含场景纹理，不能单独证实噪声消失。[诊断](code/diagnose.py) · [数值](recheck.json)
3. [侧视五组局部](proof/occlusion.jpg)中间两张是同机位同采样的座椅单变量实验。保留原纹理链，只改变两种皮革的反射底色。材料编号 10 的平均每通道变化，正面 2.39、侧面 1.93 级。侧面可见面积小，座椅没有因此变清楚。停止继续提亮，下一步需要真实同车座椅高度和侧窗遮挡参考。[材质](code/seat-tone.py) · [投影后轮组](proof/wheels-r13.jpg) · [座舱](proof/seats-r13.jpg)

三档胎压试验用 dense，单独对照用 detail，正式组用 leather。主图沿用第十一轮的镜头、权重、提示词、约束与 1287 种子。6/6 底图共 73.21 任务秒，6/6 生成共 193.66 秒，2039 种子 6/6 共 242.01 秒。另存 3 张胎压和 2 张座椅对照。八只可见轮组边缘相关最低 0.986，中位 0.993。没有核实所有角度的真实漆层和轮胎纹理，跨模板待验证。

## 第十二轮 · 把真实几何和透射放进同一辆车，座舱和尾部能否一起更可信

**车尾改善，前挡退步。** 正后图能看出牌照板厚度、四处紧固件、排气双层轮廓。正面不再整片匀灰，后视镜右下方却出现成块的噪声，侧面仍难看出座椅。六角度没有通过。主图用第十一轮的同一受力求解、装配和固定种子。

![第十二轮](proof/r12.jpg)

[0°](frames/r12/01.png) · [38°](frames/r12/02.png) · [90°](frames/r12/03.png) · [142°](frames/r12/04.png) · [180°](frames/r12/05.png) · [270°](frames/r12/06.png) · [逐项比较](review.html) · [局部](proof/r12-details.jpg) · [新种子](proof/verify.jpg) · [视觉记录](blind.md)

| 实际改变 | 核验方法和结论 |
| --- | --- |
| [车尾](code/rear.py) | 牌照座、螺栓、垫片、管口内壁、热盾、焊缝均为独立几何。复查[旧装配、初稿、修正](proof/rear-test.jpg)。保留修正，后扩散器仍黑成一片，尾标在斜角可读性不足。 |
| [座椅](code/cabin-detail.py) | 918 条射线核对两块肩垫和共 52 针缝线。正面新增材料编号 37 和 38 分别占 310、56 个像素，左侧仅 1、0 像素。不能把三维文件有缝线等同于图里能看出来。[驾驶舱局部](proof/seats-r12.jpg) |
| [玻璃初稿](code/transmission-first.py) 和 [修订](code/transmission.py) | 按入射角和折射率 1.52 计算有色夹层光程，分开前后窗和侧窗。提高透明路径最小反弹数至 8。[初稿试图](proof/cabin-test.jpg)和[最终正面](frames/brmix/01.png)仍有透射颗粒。 |
| [清漆](code/finish11.py) | 用[前次反演](../2026-12-25-parallax/inverse.json)和 [EPFL 样片库](https://rgl.epfl.ch/materials)近似清漆峰宽。底层金属度 0.27，清漆粗糙度 0.123181，随三维位置变化的底层粗糙和两层微法线。比对[只改座舱和车尾](checks/brinside2-02.png)与[叠加清漆](frames/brmix/02.png)，变化集中在肩线，仍有过于平整的区域。 |
| [转光检验](proof/swing-r12.jpg) | 维持相机、车身与种子，将同一张实拍全景从 −18° 转到 +72°。38° 和 142° 的车漆明度变化与输入变化相关分别为 0.942 和 0.914，明度差平均绝对误差 4.76 和 3.38 级。它衡量生成跟随输入的程度，未复原车辆拍摄现场的光场。 |

第十二轮 joint 组为联合效果。车尾和玻璃的中间对照保留在 checks。六主机位和两转光底图合计 8/8，427.30 任务秒，其中第一台在 38° 换光上用时 318.17 秒。主图 6、转光 2、同六角度种子 2039 复测 6，共 14/14，448.38 任务秒，运行失败 0。相机和生成设置同第十一轮。两种子的轮组边缘相关中位数均为 0.993。[轮组](proof/wheels-r12.jpg) · [分区统计](metrics.json) · [校验](code/check.py)。若后窗噪声未消除或车舱仍不可辨，则不接受，转入单独重算。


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
