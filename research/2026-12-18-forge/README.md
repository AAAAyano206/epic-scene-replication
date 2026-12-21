# 《双索·留一条路》锻造版

[五分钟正片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-forge/outputs/forge.mp4) · [中文字幕](outputs/forge.zh.srt) · [13 秒连续主镜](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-forge/outputs/impact-action.mp4) · [65 秒五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-forge/outputs/impact-slow.mp4) · [原生 120 帧](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-forge/outputs/impact-120.mp4) · [上旧下新](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-forge/outputs/comparison.mp4) · [固定远景](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-forge/outputs/longview.mp4) · [路沿机位](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-forge/outputs/curbside.mp4)

**写实验收未通过。** 一条连续主镜里能看到双车分绕、金库横摆、两次接触和拖车脱围。主镜跟着拖车走，第一辆警车经过街亭时有遮挡，第二辆警车翻滚中离开画面。请用固定远景核对两车的落点，用路沿机位单看第二辆车的翻滚。两个观察机位没有插入主镜。

| 事件 | 正片 | 五倍慢放 | 固定远景 | 路沿机位 |
| --- | --- | --- | --- | --- |
| 第一辆警车被金库底座带起 | 04:31.53 | 00:27.67 | 00:00.53 | 尚未开拍 |
| 第一辆警车撞街亭 | 04:32.07 | 00:30.33 | 00:01.07 | 尚未开拍 |
| 第二辆警车与金库接触 | 04:33.87 | 00:39.35 | 00:02.87 | 00:00.37 |
| 追车脱围，切回街口 | 04:39.00 | 主镜结束 | 远景结束 | 已结束 |
| 后援车入画刹停 | 04:42.50–04:46 | 无反打 | 无反打 | 无反打 |

## 审片问题

在锁定上一版 Grit 的 13 体轨迹、两根钢索、接触顺序、摄影机与 120 Hz 时钟后，升级车辆部件、实测街区和局部材料仿真，能否消除近景的模型感？[开拍条件](plan.md)和[验收标准](../../docs/03-实验设计与验收标准.md)。本次同时改变多项变量，整片对照只能说明组合效果。既有素材与剪辑见 [Grit](../2026-12-18-grit/README.md)。原片只用于视觉对照，未拼入画面或声音。

以用户提供的 BV1W6yHzhEDa 本地版本 **02:54–02:59** 对照。原片为 852 × 480、30 帧/秒、约 670.34 秒，SHA-256 为 `2ee8658cd58c83166d0b53c8514c866254d1dd6cd57928173a866530a22a0982`。该段可以看到警车压向地面、底盘露出、碎片飞过前景、尘土沿地卷起。新片设定在雨后路口，保留水汽和湿路反射。改编使用原创人物、车型、街区与调度。

## 返工与边界

- **车辆。** 保留 [Tevy 四门皮卡](https://tevy.dev/models/pickup-truck)和 [Tevy 轿车](https://tevy.dev/models/motors-family-sedan)的车身身份与轮组轴距。重做轮圈、刹车盘、货斗细节及两辆翻滚警车的底盘和悬挂。首轮旧底板遮挡新结构，重排了纵梁、差速器和分段冲压板。移除了伸出车外的独立缝线、重复灯组和雨刷，纠正了左右轮镜像轴与轮圈半径，撤下了会跟着轮圈转的卡钳。[车辆记录](vehicles/README.md) · [退回与重拍](evidence/retakes.jpg)。外板仍来自原有通用模型，没有取得同型号扫描车。
- **照明。** 加入 Poly Haven 的 [Urban Street 02](https://polyhaven.com/a/urban_street_02) 城市环境贴图，沿用 [CC0](https://polyhaven.com/license) 授权。单独用新环境光时车底过暗，改为旋转 1.39 弧度，与原天空按 47% 和 53% 混合。降低车漆自发光和清漆反射，移除环境反光条，太阳角直径 0.137 弧度。未用原片图像填补车窗。
- **真实街区。** 三维高斯泼溅（3D Gaussian Splatting，3DGS）使用 [Helsinki 3D+](https://www.hel.fi/en/decision-making/information-on-helsinki/maps-and-geospatial-data/helsinki-3d) 的城市摄影测量和 [PandaSet](https://github.com/scaleapi/pandaset-devkit) 的 019、024 街面，来源、散列与署名见[清单](survey/manifest.json)。初版三个高位时刻全空。测试六组坐标后，改为只清行车道和相机扫掠区。合计 1,188,515 个实测来源高斯，原始图层平均覆盖 20.72%。按相机轴向深度、车辆前景、邻域密度和色差拒绝不可信像素。三个采集源分属不同地点，街面近区仍需三维场景补足。[建场与验证](survey/README.md)。
- **材料。** [材料实验](material/README.md)第二版按每辆车 225 节点、708 个轴向构件求带符号弹塑性应变。保留 18 和 26 个点焊代理失效，末帧最大局部永久位移分别约 24.9 和 20.8 厘米。分别绑定 33、34 个车身网格。板厚、等效宽度和焊点阈值含假设，峰值节点不平衡力约 8.99 和 8.61 千牛。轨迹驱动壳体，局部反力没有重新决定整车翻滚，不能视为同款整车碰撞标定或连续壳屈曲仿真。[解算结果](solve/strain.json)。
- **二次散落。** 早期回看中撞点后方太干净。在原有部件释放、碎玻璃和水汽上，加入 180 个接触碎片、512 个侧窗碎粒和 95 个火星样本，随机种子 872044。侧窗来自八次破裂记录，金属擦地依据车顶角点与车速另行触发。以 240 Hz 计算空气阻力、重力和落地衰减，每个机位各自做深度遮挡。未进行碎粒互撞或由碎粒反推车体。[散落检查](evidence/scatter.json)。

## 复跑与核对

使用项目既有 Blender 场景、Grit 物理缓存、Slipway 相机和 Harbor 声音母版。将 [4K 环境光](https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/4k/urban_street_02_4k.hdr) 放在 `.runtime/forge/light/urban.hdr`，校验值为 `62eb34e048fbb118936e95b2e4c6a61e9dfc618450560b78d2522d36bbfdab1c`。按街区记录生成实测场和主镜深度图。原片和外部授权素材不随本目录分发。以下命令从工程根运行，依赖私有运行缓存，单独下载电影即可观看。

```bash
f=research/2026-12-18-forge
q=.runtime/forge
py=.runtime/gl/bin/python
mkdir -p "$q/material"
cp "$f/solve/strain.npz" "$q/material/"
"$py" "$f/stage/prepare.py"
"$py" "$f/vehicles/validate.py"
"$py" "$f/material/test_hardening.py"
"$py" "$f/material/test_material.py"
"$py" "$f/stage/test-scatter.py"
"$py" "$f/stage/angles.py" project groundside witness
bash "$f/stage/metal-passes.sh" main left right flank wide
for pass in native feature angles check
do
    bash "$f/stage/dailies.sh" "$pass"
done
```

## 成片复核与开销

**2026-12-21 完成合成和复核。** 本轮沿用 12 月 18 日的拍摄目录。正片 1344 × 588、24 帧/秒、300 秒。与上一版逐帧解码比较，只有第 6384 至 6863 帧改变，合计 20 秒。其余 280 秒及原声音轨保留。主镜 13 秒由 1560 张独立渲染画面构成，正片按 24 帧/秒做三样本快门合成。另附带声 120 帧/秒版本与静音 24 帧/秒五倍慢放。后两者解码后的每张画面一一相同。固定远景、路沿机位和两条反打按每秒 24 张拍摄。[解码和时间戳](evidence/conform.json) · [正片抽帧](evidence/feature.jpg) · [撞点抽帧](evidence/contacts.jpg) · [路沿](evidence/curbside.jpg) · [远景](evidence/longview.jpg)。

**钢索返工。** 看第 6786 帧时发现蓝车钢索进入警车侧面。原来的挂点检查无法排除这种问题。在旧导向曲线后加单向车底接触投影，锁定车和金库的挂点，按车底包络与地面限制中间节点，重拍 6762–6809、7054–7095 共 90 帧。按车身简化包络采样，主镜交叠从 42 帧减为 0，两个机位分别从 3 和 8 帧减为 0。最大额外弧长 8.98 厘米，挂点偏差 0。原受力缓存没有随弧长重算，尚未验证钢索与每个轮胎、悬挂构件的逐面接触。[主镜记录](evidence/clearance-restrike.json) · [路沿记录](evidence/clearance-groundside.json) · [远景记录](evidence/clearance-witness.json)。当前脚本默认已启用修正，重拍脚本供旧底片局部替换使用。

**街景实际贡献。** 主镜合成后，实测层权重大于 0.015 的区域平均占画面 **6.15%**，全画面平均权重 **1.66%**。有 12 帧没有保留下实测层，16 米以内的遮挡保护区未检出超过阈值的渗漏。原始投影覆盖率不能当成成片实拍占比。[每帧记录](evidence/composite.json)。

**观感。** 路沿机位约 1.33 秒时分段底板和传动结构能读出来，但轮拱、外板和大面积车门仍太整齐，约 4 秒时车顶落地缺少原片那样的局部深折痕。原片有前景擦过镜头和街边不同层次的遮挡，新片中相似的橱窗和较空的路口仍有布景感。不能据此宣称已达到真人拍摄水平。自动检查通过只说明时序、文件和所列几何检查符合预期，没有做真人盲测。跨模板待验证。

**执行记录。** 用户提供原片和反馈，无需额外标注或逐镜操作。代理选择机位、复核失败帧、决定返工并检查输出，脚本做解算、投影、渲染、合成、编码与验证。以本地 Blender Python 4.5.3、Cycles、Metal、8 样本、3 线程完成正式底片。前期远端试拍与本地两组未采用的试片不计入正式时长。主镜 1560 帧、重拍 90 帧、反打 168 帧、两组观察机位 312 帧，正式累计 2130 次逐帧渲染约 5274 秒，不含初始化、试拍、解算、合成和编码。[分项记录](evidence/renders.json)。反打首次启动时误载旧同名模块，改名后重跑。H3 新提交、成功、失败、重试和新增模型视频秒数均为 0。沿用既有片段和色调映射，本轮没有调用独立 GPT-6.3-Astra 或深度学习超采样（Deep Learning Super Sampling，DLSS）。本轮新增达到真人实拍门槛的秒数按 0 计。算力与人力实付未知，没有合格秒成本可与十万元每秒比较。

**重开条件。** 优先取得同车外壳与白车身分件、板厚和焊接标定，以及同一路口地面多机位采集。拿路沿倒扣的接触和落稳作第一关，比较碰撞反力、车顶永久压溃、轮胎和钢索的相互作用，再决定能否替换正片。保留本次的接触序列与原生时钟作为回归基线。
