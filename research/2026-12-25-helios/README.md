# P1 · 黑色硬顶车的六个机位

**先看[第五轮六个角度](proof/optics-six.jpg)和[第四轮到第五轮的原尺寸细节](proof/optical.jpg)。P1 整组仍未通过，没有进入 P2。** 五轮共 26 张物理渲染、96 张模型生成，共 122 张 2048 × 1152 原图，按文件逐张校验，含对照与失败样本。主候选统一用第五轮种子 1287，六个角度没有混选。

[离线拖动比较](review.html) · [第二种子六角](proof/verify-six.jpg) · [轮组投影](proof/wheels-optics.jpg) · [座舱对照](proof/seats-optics.jpg) · [环境转向](proof/response-optics.jpg) · [五轮同位置局部](proof/optics-compare.jpg) · [图像清单](inventory.json)

![第五轮六机位，正前、前斜、左侧、后斜、正后、右侧](proof/optics-six.jpg)

| 主机位原图 | 能核实的内容 | 还不能通过的部分 |
| --- | --- | --- |
| [01 正前](frames/optics/01.png) | 两张椅背、内后视镜、画面右边的左舵上缘 | 风挡和皮革层次仍偏平，不能从这一角度验轮组 |
| [02 左前 38°](frames/optics/02.png) | 前后两轮五组分叉保持，远轮没有多生轮心 | A 柱遮到轮缘，三角窗附近无法独立识别完整方向盘 |
| [03 左侧 90°](frames/optics/03.png) | 同侧主钳相对轮心的位置与盘片孔列稳定 | 侧壁过于干净，胎肩接地细节不足 |
| [04 左后 142°](frames/optics/04.png) | 镜片中的车身亮边回归，车内有方向盘上弧，尾管有内壁 | 黑漆面板的反射在侧裙附近有硬折线 |
| [05 正后 180°](frames/optics/05.png) | 左右两只管口、内壁、尾灯和格栅保持位置 | 小字和牌照框上沿缺少清晰细节 |
| [06 右侧 270°](frames/optics/06.png) | 硬顶、轮辐和红钳与左侧对应 | 侧窗过透，远侧仪表台与环境容易混读 |

## 第五轮 · 分开镜片、轮圈和橡胶后，换种子是否仍然稳定

沿用 film、sweep 和此前的 8 步模型，新增 optics 模式。把后视镜车身坐标投到相机，并从可见轮缘材料 21 计算支撑范围，保护镜片、轮缘以及相邻遮挡关系。车轮区域按金属与橡胶分开，只有标为胎面的非金属区域放松约束。原图直接由模型解码。镜片保护发生在解码之前。组合改动未做三项独立消融，不给单个变化分配全部增益。

[原始两列与两次生成并排](proof/optical.jpg)从左到右为第三轮物理底图、第四轮、第五轮、第五轮换种子。前两行能看到镜片从均匀青色恢复了车身和草地。第四行为远轮，最末行为仍有问题的尾标。

![对照镜面、轮胎、远轮、前柱和尾管](proof/optical.jpg)

- [镜片局部记录](local.json)按 0–255 三通道绝对误差平均。142° 及补测 221° 两个固定小窗口相对物理底图从 26.07、20.82 降至 1.91、2.00。窗口含边框，说明模型保留了渲染信息，不足以证明反射符合真实外景的全部视差。
- [种子 1287](audit-optics.json)和[种子 2039](audit-verify.json)的 12 个轮圈平面边缘相关中位数同为 0.992，最低为 0.986 和 0.987。此数值是同角度对底图，不能换算为实拍百分比。38° 的方向盘可见小区域也贴近底图，但前柱后的部件没有独立观测。第二个种子的[轮圈](proof/wheels-verify.jpg)和[座舱](proof/seats-verify.jpg)可对照。
- [环境转向试验](response-optics.json)中，38° 和 142° 分别为 0.931、0.927。保住了大部分受控响应。真实环境输入仍是单点高动态范围图，只对一个种子做了光照复验。无法据此证明完整场地的多点反射与实拍一致。
- [匿名审片](blind.md)先覆盖 12 张主图和 2 张已完成补测，[整图](proof/optics-blind.jpg)与[编号](proof/optics-blind.json)均保留。其后两张补测单独复核。两组[八个角度](proof/optics.jpg)与[换种子结果](proof/verify.jpg)均已保留。没有请用户补图、画遮罩或复核。全部由当前 Codex 会话直接执行和判断，未使用 DSH。没有独立人审或自动模型自我进化结论。
- 网上另核对了[同年款外观与座舱照片集](https://www.caricos.com/cars/l/lamborghini/2019_lamborghini_huracan_evo/)。实拍资料可作外观参考，没有查到能同时提供同车同轮圈、六个相机外参及现场光照标定的可用套件。未买入或发布第三方扫描。新图基于原车网格的适配，工程网格增量不能替代真实扫描精度。没有在第三方图上直接修图。

### 复验和停止条件

最终离线审片页核过 9 组对照、244 个原图与参数链接，桌面和 375 像素宽度均能操作。核查补出了第三轮、第五轮的局部对照，校验代码在 [check.py](code/check.py)。

本轮提交 18 次采样，18 次成功，累计 597.38 秒。两种子各八张加种子 1287 的两张转光对照。五轮分别保留 18、30、38、18、18 张。物理渲染累计 708.83 秒，推理累计 2865.48 秒，均按单次任务日志相加，不能当成墙钟耗时。少数任务等待共享资源，不占用已有进程的卡。未生成任何动态内容，跨模板待验证。

沿用第三轮场景，第四轮采样命令的 fidelity 改成 optics。film 的两个种子分别归档在 optics 和 verify，sweep 的光照对照归档在 turn-optics。用下列命令整理公开证据。审片页可在保留同级 frames 目录的情况下直接打开。

```bash
python3 code/contact.py film cast2
python3 code/contact.py loose cast guard fidelity optics verify
python3 code/contact.py loose cast guard fidelity optics
python3 code/inspect-parts.py optics verify
python3 code/response.py --optics
python3 code/final-check.py
python3 code/catalog.py
python3 code/check.py
```

**下一次重开**优先替换可核验的轮胎、尾标实体及玻璃资产，配合同一部车、同一场地、相机标定和多点曝光包围的环拍。把反射位置与车身实测高光对齐，保留这次的六个固定机位、补测角度和两种子。先验外观，再谈动态。当前强约束已经能复制底图的错误，继续提高相关系数无法替代这个验证。

**截至第四轮共 104 张物理和生成原图。** [离线对照页](review.html) · [六个主机位加两个补测](proof/fidelity.jpg) · [四轮对照](proof/fidelity-compare.jpg) · [核验清单](inventory.json)

## 第四轮 · 限定重绘部位能否救回远轮

![上六张为验收机位，底部两个为补测](proof/fidelity.jpg)

看[匿名记录](blind.md)、[匿名整图](proof/last.jpg)、[细节](proof/last-detail.jpg)和[编号](proof/last.json)。两次八角度都用了第三轮 film，外加 sweep 两张转向输入。未再次运行 Blender。8 步预测中，扩大保护轮组和驾驶舱的区域，禁止在轮组、车内和尾灯上另加高频残差。仅车漆区域有界放开细节，微调低频响应。镜片本身没有单独标签，仍有漂移。两次均保留完整八角，不按机位拼两种结果。

| 单步检查 | 当前可复核证据 | 保留问题 |
| --- | --- | --- |
| 轮组 | [种子 1287](proof/wheels-fidelity.jpg) 和 [2039](proof/wheels-confirm.jpg) 都保住五组分叉、金色轮心和主钳方向。与底图的边缘相关中位数都为 0.992，最低分别 0.987 和 0.988 | 此数值也会奖励照抄建模缺陷。胎侧太光滑 |
| 座舱 | [原尺寸两列](proof/seats-fidelity.jpg)和[换种子](proof/seats-confirm.jpg)能核对双座、正前左舵及左后上弧 | 38° 方向盘局部边缘相关为 0.408 和 0.302，遮挡后缺少可辨证据。后视镜发青 |
| 车漆 | [环境换向](proof/response-final.jpg)后，两个角度变化相关为 0.926、0.918 | [数据](response-final.json)低于第三轮 cast2 的 0.955 和 0.926，不能宣称所有指标共同提升 |
| 车尾 | [两只金属管口和侧壁](proof/last-detail.jpg)有厚度 | 牌照区和小字仍有糊感 |
| 场地 | 飞机和机库在画面中连续，地面不再上翻 | 近地视差和多点光场没有实拍标定 |

18/18 采样成功，累计 533.33 秒。用第三轮命令只改模式为 fidelity，种子 1287 的 film、sweep 结果存 fidelity、turn-fidelity，2039 的 film 存 confirm。执行 python3 code/contact.py loose cast guard fidelity，python3 code/inspect-parts.py fidelity confirm，python3 code/response.py --final，python3 code/catalog.py。运行环境同第一轮。当前执行者审片，无真人评分。八组离线对照及当时 208 个图片与参数链接可用，375 像素和桌面宽度下已检查。跨模板待验证。继续 P1。

**第三轮优先保留整组 cast2。** 轮组和前挡改善，仍有前斜遮挡、尾标糊和金属表面太干净的问题。没有进入 P2。

## 第三轮 · 提高清晰度会损伤车轮身份吗

[三维与摄影底图](proof/film.jpg) · [延续分区控制](proof/cast2.jpg) · [分频重采](proof/guard.jpg) · [换种复测](proof/repeat.jpg) · [匿名图](proof/third.jpg) · [细节](proof/third-detail.jpg) · [揭示编号](proof/third.json)

[车轮平面正视](proof/wheels-cast2.jpg) · [前挡与车窗](proof/seats-cast2.jpg) · [转向复测](proof/response-film.jpg) · [分频失败图](proof/wheels-guard.jpg) · [第二个种子](proof/wheels-repeat.jpg)

这次把原车后钳向轮毂外侧移 28 毫米，解决盘片压住钳面的错误。新建轮胎肩块、缓和中心盖金色面积，撤掉会扯坏前盖的整壳细分，减小风挡眩光的近似系数，增加 50 毫米 f/8 景深。相机位置不动。前后轮胎细节是程序建模，未按出厂规格做工程标定。底图 48 样本，直前由第一台完成，其他角度、旋转与采样由第二台执行。

同一批底图上，cast2 复用第二轮 cast 的算法。guard 在预测潜变量上用 7 × 7 平均池化分离低频，限制宽范围的光照偏移，让模型补局部细节。完整重跑 guard，种子从 1287 换到 2039，记作 repeat。各组原图和参数都在 frames 的同名子目录。后轮红钳能见度提高，前挡可辨双座、后视镜和左舵上缘。38° 主要能看到前柱和三角窗，不能保证方向盘轮缘；不把补测角度算通过。分频重采导致远轮中心出现多余亮块，轮辐熔合。两次均退回。正后双尾管有壁厚，字标像一团暗纹。近看仍有建模感。

| 同批条件 | 12 个轮圈的边缘相关中位数 | 最低值 | 环境转向响应 38°／142° |
| --- | ---: | ---: | --- |
| [cast2](audit-cast2.json) | 0.841 | 0.756 | 0.955／0.926 |
| [guard](audit-guard.json) | 0.475 | 0.353 | 0.851／0.856 |
| [repeat](audit-repeat.json) | 0.433 | 0.387 | 未做 |

[检查脚本](code/inspect-parts.py)将车轮平面采样点投到各相机，取局部梯度与同角度底图作比较。包含四个主机位、两个补测机位，每个两只外侧轮。只校正轮面透视，刹车盘、钳、内侧和立体辐条有自身视差。表中不是跨角度特征匹配率。方向盘仅量材料编号 21 周边可见边缘，遮挡后不足 50 像素留空，统计不能证明舵位。用[相同光照响应定义](response-film.json)对比本轮自身底图。不同轮的几何、材质和采样数均有变化，不作单变量因果解释。

按第二轮复跑，场景用 edition 2、48 样本，两个缓冲目录为 film 和 sweep，模式为 cast2,guard。只有 film 再用 guard 和种子 2039 复验。归档后运行 python3 code/contact.py film cast2 guard repeat 及 python3 code/response.py --film 和 python3 code/inspect-parts.py cast2 guard repeat。10/10 物理图用时合计 286.98 秒，28/28 生成用时合计 886.98 秒。无用户额外操作，当前会话自审，跨模板待验证。

**第二轮 10 张物理图和 20 张生成图。** [对照六角与两角补测](proof/cast.jpg) · [四部件原尺寸](proof/cast-compare.jpg) · [旋转环境 90°](proof/response.jpg) · [响应数据](response.json)

## 第二轮 · 在锁住轮组和座舱后，漆面是否还需要独立控制

[物理图](proof/lens.jpg) · [仅部件](proof/trace.jpg) · [部件加车漆](proof/cast.jpg) · [匿名图](proof/second.jpg) · [匿名细节](proof/second-detail.jpg) · [编码](proof/second.json)

![左边为原灯光，右边将环境旋转 90 度。每三行依次是物理底图、仅部件、部件加车漆。](proof/response.jpg)

| 观察 | 38° | 142° |
| --- | ---: | ---: |
| 漆面内部像素数 | 280,695 | 185,668 |
| 仅控部件，亮度变化相关系数 | 0.5732 | 0.4697 |
| 再控车漆，亮度变化相关系数 | 0.9599 | 0.9414 |
| 变化绝对误差，0–255 级 | 11.87 → 4.05 | 9.37 → 3.13 |

两个机位的漆面都能更准确地跟随同一物理底图的明暗变化。固定相机、车和种子，偏航从 −18° 到 72°，取两图亮度差，再与渲染亮度差逐像素算皮尔逊相关。用标准差 3 像素的高斯滤波、向内收 6 像素的车漆掩膜。该指标只衡量输出对渲染控制的服从度。直接复制底图也能得高分，不能证明等同实拍或完整多点光场。独立看图，弱引导增加了不在现场的蓝天白云，强引导更符合灰天但牺牲漆面层次。此处只验证了两角和一个种子。

本轮共同更改的工程条件包括半径 25 米的有限背景投影、接地平面、次级驻车钳分材质、带内壁尾筒、带盘帽和孔口的刹车盘、胎侧和盖帽、透过双层窗的反射近似。孔口为着色几何，非贯穿孔。用材质 21 跟踪原方向盘轮缘。侧窗和内饰的约束来自可见材质和实例，不能把完全遮挡的方向盘算成看得见。尾标保护区域是机位特定坐标。六张主图之外增加 318°、221° 作为诊断，未替换固定机位。环境维持单点采集，有限圆柱仅近似视差。三维工程打包修改，不能归因于某个孤立零件。生成对照 trace 与 cast 间只改车漆保留率。

两组轮型、轮盘和双筒明显稳定。后轮盘盖住部分主钳，黄盖像色块，鼻端钣金有不自然的折线。车内双座和左舵上弧能辨认，玻璃仍像一层白雾。字标从错字变成暗糊，仍拒收。当前会话自审，不计用户验收。跨模板待验证。

复跑将上面场景命令改用 edition 1、32 样本和 12345678 八个方位，缓冲名 lens。旋转组用 24 两个方位、yaw 72、缓冲名 rotate。运行 photo.py 时将模式改为 trace,cast，种子仍为 1287。旋转组汇入 turn-trace 和 turn-cast。然后运行 python3 code/contact.py lens trace cast 及 python3 code/response.py。三维累计 132.64 秒，采样 520.30 秒，10/10 与 20/20 成功，无内容通过整组。第一台有外部任务，调度避让一次，第二台分两批执行。新补充的[同款整车扫描](https://www.illumaesthetic.com/products/lamborghini-huracan-evo-3d-scan-2019-2024)未取得文件和授权，未使用。

**第一轮未通过。** [六视角原图索引](inventory.json) · [原尺寸对照](proof/tight-compare.jpg) · [未揭示时的记录](blind.md) · [实验约定](design.md)

## 第一轮 · 只改物理底图的引导强度

[物理底图](proof/sky.jpg) · [弱引导](proof/loose.jpg) · [强引导](proof/tight.jpg) · [随机重排](proof/first.jpg) · [编号](proof/first.json) · [原尺寸局部](proof/first-detail.jpg)

![强引导六视角](proof/tight.jpg)

同一辆车、同一场地、相机方位依次为 0°、38°、90°、142°、180°、270°。两台机器都完成了物理渲染。第一台出 0° 和 142°，第二台出其余四张并完成生成。全图 2048 × 1152。正视镜头不能证明轮组。两种强度都有假尾标、驻车钳和主钳同色、近地全景被铺扁的问题。38° 前轮分叉会变。强引导的后轮更接近底图，仍然不能认定为同一个零件。左前方看方向盘上缘有一条视线被前柱遮挡，正面看得到灰色玻璃，不能直接认定为左舵。不能把共享三维资产当作生成结果通过。

### 输入与许可

- 同款 [2022 Huracán EVO Nero Noctis 实拍相册](https://www.flickr.com/photos/79753790%40N07/albums/72177720302155642) 24 张，含两侧、前后斜角、轮圈和左舵内舱。仅在本地目视比对，[校验值](references.json)按读取次序排列。没有外参或辐照标定，年款和轮圈配置可能不同。未用作训练数据、像素贴图或生成首帧，未转载。无原片、时码或音轨。
- 本次使用 [Galaxy Car Showroom 的 2019 Huracán EVO](https://skfb.ly/pBZKS)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，原始 GLB SHA-256 为 `7414ca134f854086f91d829f1b96bdf01d16f6d5b06d8ad0382989b862871f68`。适配 4.52 米车长，前轴轮组下移 17 毫米，重设材料，使用原网格中的座椅及方向盘。未上传原模型。[另一款 22.29 万面模型](https://sketchfab.com/3d-models/2019-lamborghini-huracan-evo-1e01bcc6aac94b6194979a542f7acd05) 标有非商业和相同方式共享条款，未引入。现有车身仍有低多边形局限。
- [Poly Haven 实拍机库全景 Hanger Exterior Cloudy](https://polyhaven.com/a/hanger_exterior_cloudy)，CC0，16K HDR，MD5 为 `1d2777c4c882ab58757dded45e4ab4fc`。单点高动态范围环境图控制天空、路面和漆面反射。假设采集高度 1.58 米，不是完整街区扫描或多点光场。场地跟上轮不同，不把场地变化当成同条件增益。
- Blender 4.5.3 Cycles，CUDA，20 样本，5 次反弹，AgX，固定 50 毫米，曝光补偿 0.45，天空偏航 −18°。着色轨迹导出深度、实例、材质。8 步 Euler、simple、种子 1287、Krea 2 Turbo BF16、Qwen3-VL 4B、图像变分自编码器和深度适配器。每步对预测干净潜变量按可见区域施加同角度物理引导。两组的强度序列见 [photo.py](code/photo.py)，使用[相同的全文提示词](cues.json)，没有拼贴或修图。权重未更新。
- 6 次完整渲染加 12 次采样，分别累计 289.21、327.49 秒，按各任务记录相加，不含加载与传输。3 次脚本参数错误在首帧前退出，内存压力下停止 3 个未完成探针，不计入出图。两个诊断调用因分支判断顺序没有打印视线，修复后再测。调度避让其他作业。执行和自审由当前 Codex 会话直接完成，无 DSH、无用户补图或真人验收。跨模板待验证。留在 P1。

## 复跑第一轮

资产和权重单独准备。在本目录的工作副本放 assets/huracan.glb 和 assets/sky16.hdr。需已安装 Blender、Python、NumPy、Pillow、OpenEXR，推理依赖沿用[上轮运行环境](../2026-12-24-p1-steps/replay.md)。设置 KREA_HOME 和空闲 GPU 编号。原始图、相机、掩膜已在 [frames](frames) 中，可略过前两行，直接把 frames/sky 复制成 inputs/sky。禁止用同名目录覆盖已生成的证据。

```bash
blender -b --factory-startup --python-exit-code 1 --python code/scene.py -- --root assets --out out/base --samples 20 --w 2048 --h 1152 --views 123456 --edition 0 --yaw -18 --env assets/sky16.hdr
python3 code/buffers.py sky base
for i in 1 2 3 4 5 6; do bash code/launch.sh "$GPU" code/photo.py "h$i" sky "$i" loose,tight 1287; done
python3 code/contact.py sky loose tight
```

原始相机编号从 01 开始。复跑时将 out/h*/各方案/ 下各相机 PNG 和同名 JSON 汇入独立工作副本的 frames/各方案/ 后再做联系表。用于核对生成输入一致性的哈希见逐张 JSON。
