# P1 · 从第六轮开始验证实车观测和静态受载

## 第八轮 · 找到实际车标、胎壁和玻璃之后，改善能否跨角度和种子保留

[第八轮六角度](proof/r8.jpg) · [原尺寸变化](proof/all.jpg) · [轮组](proof/wheels-r8.jpg) · [座舱](proof/seats-r8.jpg) · [转光](proof/swing-r8.jpg) · [换种子六角度](proof/holdout.jpg) · [盲排](proof/grade8.jpg) · [细节](proof/grade8-detail.jpg) · [编号](proof/grade8.json)

上轮的黑色尾标在盲排里依然看不清。这次对正后机位做 [140 × 66 条相机射线查询](code/tail-probe.py)，发现中央字标跟黑色饰板共用 Object_65。以车身局部位置分出原有 323 个三角面，检查面数后单独赋金属材质。没有重写字体或贴字。同步修改前挡、侧窗透反射和座椅线色，保留[单独修改这一组的后视底片](checks/pxtrim-05.png)。[车尾与玻璃实现](code/trim.py)

第三个 DSH 页面任务实现[细环和短刻纹](code/sidewall.py)。按受载后的胎壁求交，四轮一共 12 道细环和 92 组短纹。轮胎轮廓与第六轮相同。此处是几何假设，未提取真实胎壁商标。完整组改了多项，整车差异不能单独归因于其中一项。保留[两机初探、六个标定缓存和尾部单改](checks)，初探的静载间隙随后修订，九张调试图不算正式组。

### 结果

- 先乱序看前后两轮与局部，再读编号。[目视记录](blind.md)中 08 为本轮正后，04 为上一轮。尾标由黑色变为可见的浮雕线，但斜后和远景仍难辨字距。正面头枕层次好一点，侧窗仍显灰。胎侧细纹在整车图上不明显，轮毂切削边、刹车盘和橡胶过于整齐。
- 用相机矩阵把四个斜侧视角的前后轮分别投到轮平面，核对采样与底图梯度。第六、七、八轮及第八轮换种子的八块轮缘区域相关中位数均约 0.993。只验证采样有无改坏底图，不判定底图是否真实。[轮平面代码](code/inspect-parts.py) · [第八轮](audit-r8.json) · [换种子](audit-holdout.json)
- 保持相机、种子和物体不动，环境从 −18° 变到 +72°，38° 与 142° 两个机位的车漆响应相关为 0.951 和 0.934。换种子 2039 重跑六张，轮组和左舵保持，仍能辨出渲染感。**未通过整组六角度验收，停在 P1。**

复跑使用 rig6.py 的 edition 6 单改后视和 edition 7 正式底图。正式组用 64 采样、16K 环境、相机 12345678，转光组 24。采样沿用 [optics](../2026-12-25-helios/code/photo.py) 与[原提示词](../2026-12-25-helios/cues.json)，八图加转光两图用 1287，另用 2039 复测六个主视角。底图 10/10 累计 117.69 秒，采样 16/16 累计 550.07 秒，技术失败 0。三轮正式组共 60 张，逐图记录见[散列和耗时](inventory.json)，时间按任务累加，排队、载入和传输另计。静态实验，无合格视频秒数。用户没有参与制作和本轮验收，Codex 复核，跨模板待验证。

## 第七轮 · 实拍多机位与材质测量能否改善同一辆车的外观

[第七轮六角度](proof/r7.jpg) · [原尺寸对比](proof/r7-details.jpg) · [转光试验](proof/swing-r7.jpg) · [随机样张](proof/grade7.jpg) · [随机细节](proof/grade7-detail.jpg) · [编号表](proof/grade7.json)

### 实车照片、三维地标和标定误差

同一辆黑色 2022 硬顶 EVO 的[实拍相册](https://www.flickr.com/photos/79753790%40N07/albums/72177720302155642)来自上一轮本地保留的 24 张图，原图校验见[索引](../2026-12-25-helios/references.json)。选取 00、01、02、07、08、11 的 1024 × 683 静态照片，记录 560 × 375 工作栅格上的轮心、胎缘、灯尖、前挡与排气口。坐标由 Codex 看图标注，误差包含手工读取、年款、透视、镜头畸变、车身先验和分辨率的影响。没有用户标点。照片不在公开仓库中。

[第一版](centered.json)让光轴穿过车身中心，有四个视角的焦距接近或撞到设定上限。第二次用软 L1 损失，保留相机横向朝向自由度。[六组相机拟合](cameras.json)的地标误差中位数按输入顺序为 4.96、5.46、4.78、7.96、3.86、4.84 个工作像素。前徽标与尾标未参与位姿拟合，分别用三视图三角测量。结果与预设的粗略三维锚点相差 122 和 25 毫米。这是先验偏差，不能解释为实车制造误差。保留两项，未用不可信的点覆盖原车。

找到 [Illumaesthetic 的同型号扫描](https://www.illumaesthetic.com/products/lamborghini-huracan-evo-3d-scan-2019-2024)和[其他 Huracán 扫描渠道](https://www.3dscangarage.com/vehicles/lamborghini/huracan)，仅查到产品信息，未获得可用于此次公开实验的密集点云。现有成果限于带车型先验的相机估计和两个独立三角化点，缺少实车全表面扫描。

### 反射、清漆和橡胶

用六组估计相机重新投射同一三维网格，导出像素世界坐标、法线、材质通道。排除材质边缘、过曝及明显彩色区域，用反射向量把实拍车漆分配到 64 × 32 角域。在车身、相机两套坐标下分别估计反射，比较三档平滑尺度。每次拿五张拟合、第六张验证，轮换六次。相机系的平均绝对误差 0.0743，常量基线为 0.0858，六张中四张改善，两张退化。平滑尺度在这六折上选择，未做独立新场景测试。[逐折数据](inverse.json) · [两个方向场](directions.npz)

真实照片没有线性辐照度标定。上述反演只能估计相对亮度。转入机场时只传递一个有界的清漆强度倍率 1.112，现场方向仍由 16K 全景决定。没有把展厅亮斑贴回机场。保留了相机系优于车身系这一负面线索，不能认定得到可跨场景复用的绝对光场。

- 取 [EPFL RGL 测量材料库](https://rgl.epfl.ch/materials) 的 irid_flake_paint1_fine 汽车漆样片，仅使用其测得的法线分布峰宽。按 [Mitsuba 角度参数化](https://github.com/mitsuba-renderer/mitsuba3/blob/master/src/bsdfs/measured.cpp) 求半高角，再以 GGX 法线分布近似转为 Cycles 清漆粗糙度 0.12318。样片不是这辆车的原厂黑漆，未搬用其虹彩色。
- 使用 [Poly Haven Old Tyre](https://polyhaven.com/a/old_tyre) 的 2K 反照率、粗糙度和法线贴图，在变形后的四个轮胎上重新建立局部纹理坐标。该旧轮胎与目标跑车胎不同，仅取弱表面变化。[下载清单与散列](assets.json) 不含第三方文件。
- 第二个 DSH 页面任务写了 [cabin.py](code/cabin.py)，当前会话在服务器核过材料执行日志。保留原座椅、仪表、方向盘、格栅和管口结构。细化穿孔、缝线、绒面、热氧化与蜂窝格栅。名带 badge 的材质实际未触达中间字标，不能把命中材质名当作字标修复。

### 结果与复跑

两张 90°、142° 只改车漆和橡胶的物理对照在 [pxmat](frames/pxmat)。[完整底图](frames/pxbody)增加座舱和车尾材料，另有 [转向底图](frames/pxturn)。环境旋转 90° 后车漆区域亮度变化相对底图的相关为 0.954 和 0.930。这是控制保真，不代表实拍评分。匿名复核认为胶面稍有颗粒，方向盘和轮辐稳定，但尾标依旧暗、风挡偏灰，单改材质不够。[指标](metrics.json) · [复核](blind.md)

六张标定通道用 edition 9、一个样本、560 × 375、8K 背景生成，输入是初次下沉探针的 0.5 毫米容差。先用 python3 code/calibrate.py 得相机，再将 out/pxcal1 至 out/pxcal6 按视角分别渲染。运行 python3 code/inverse.py 工作目录 本地相册目录 生成参数。可使用仓内冻结的 cameras.json 和 inverse.json 直接重跑，不需读取相册。将 assets.json 的三个 jpg 放在运行目录 assets 下。edition 4 用 34 两个机位，edition 5 用 123456 及 24 两个转向机位，后者 yaw 为 72。其余与第六轮相同。底图 10/10 累计 116.56 秒，采样 8/8 累计 249.88 秒，单列 6 次标定通道。两台机器均参与本批研究，第一台承载其他作业，单次静载初探用时 464.73 秒，后续集中在第二台空闲卡。当前执行者自审，无用户验收，跨模板待验证。

## 第六轮 · 只改轮胎受载，轮辐和接地边界能否同时保住

[六张主图](proof/r6.jpg) · [局部前后对照](proof/r6-details.jpg) · [全部原图和参数](frames/r6) · [匿名复核](blind.md) · [打乱顺序](proof/grade6.jpg) · [揭示编号](proof/grade6.json) · [原尺寸局部](proof/grade6-detail.jpg)

![第六轮六个固定机位](proof/r6.jpg)

沿用[上轮](../2026-12-25-helios/README.md)同一份已署名的 Galaxy Car Showroom [2019 Huracán EVO](https://skfb.ly/pBZKS)（[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)）和 [Poly Haven 机库实拍高动态范围全景](https://polyhaven.com/a/hanger_exterior_cloudy)（CC0）。源 GLB 的 SHA-256 为 `7414ca134f854086f91d829f1b96bdf01d16f6d5b06d8ad0382989b862871f68`，16K HDR 的 MD5 为 `1d2777c4c882ab58757dded45e4ab4fc`。未使用影片、时码或声音。保留原网格、硬顶、灯腔、五组分叉、卡钳和方向盘。只更改静态载荷下的几何。若出现穿地、轮圈变形、胎面断裂或部件跳位，退回本项。缩图相似不能通过整体验收。

DSH 网页会话实现 [contact-load.py](code/contact-load.py)。当前 Codex 会话负责集成、派发、检查画面及否决。给定前后下沉 11 和 13 毫米，车身平移 12 毫米，轮圈保持刚体。胎面和胎肩底部用连续一阶导数的 Hermite 曲线压平，胎侧横向鼓出，距轮圈的保护区不参加形变。最小离地数值容差从试运行 0.5 毫米收至主组 0.003 毫米。无胎压、轴荷、内部帘布或橡胶本构实测，压缩量是设定值。未做有限元求解。

[网格检查](load.json)记录四轮约 131、131、138、138 毫米的纵向接地范围。这是满足接触判据的顶点跨度，不能当作真实接触压力图。底部变平，没有动到刚体轮辋。原尺寸能辨认微小变化，整车图上的轮胎仍偏光滑。保留几何，材质返工。原相机 0、38、90、142、180、270 度，318 和 221 度只作诊断。

Blender 4.5.3 Cycles，CUDA，48 样本，50 毫米 f/8，天空偏航 −18°，2048 × 1152。8/8 正式底图合计 88.58 秒，8/8 Krea 2 Turbo BF16 采样合计 259.50 秒。采用第五轮[全部提示词](../2026-12-25-helios/cues.json)和[生成程序 optics](../2026-12-25-helios/code/photo.py)，8 步 Euler，simple，种子 1287。相机、深度、材质、实例及来源哈希保留在 [pxload](frames/pxload) 和相应输出下。时间按任务相加，排除下载、加载和排队。无人工选片，跨模板待验证。无 P2。

## 复跑

沿用[第五轮的私有运行环境](../2026-12-25-helios/README.md)和[运行时依赖](../2026-12-24-p1-steps/replay.md)。在隔离运行目录把两个实验的 code 文件合并，复制上轮 cues.json 与本轮 cameras.json、inverse.json 到工作目录。第三方资产和模型权重不入库。R6 的目录为 pxload，生成时遍历八个机位，输出按机位归并至 frames/r6。复验前用独立的新输出目录。

```bash
blender -b --factory-startup --python-exit-code 1 --python code/rig6.py -- --root assets --out out/base6 --samples 48 --w 2048 --h 1152 --views 12345678 --edition 3 --yaw -18 --env assets/sky16.hdr
python3 code/buffers.py pxload base6
for i in 1 2 3 4 5 6 7 8; do bash code/launch.sh "$GPU" code/photo.py "pxr6$i" pxload "$i" optics 1287; done
python3 code/evidence.py
```
