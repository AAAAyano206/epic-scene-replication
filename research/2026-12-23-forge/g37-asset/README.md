# G37　真实车辆结构资产能否降低底盘建模感？

[同刻审片图](outputs/review.jpg) · [新旧资产原速对照](outputs/compare.mp4) · [480 帧四倍慢放](outputs/compare-slow.mp4) · [G37 单片](outputs/asset.mp4) · [G37 慢放](outputs/asset-slow.mp4) · [120 帧每秒物理源](outputs/asset-120.mp4)

左侧是 G33 程序化机械结构，右侧是 G37。两侧共用同一条四秒 Rebar F 轨迹、车身损伤历史、相机、光照、接触求解与 480 个曝光时刻。唯一整体变量是底盘结构资产。所有画面均为本项目重新渲染，没有把外部车辆图片贴进画面。

## 问题、否决项和结论

本轮只回答，使用公开分发的真实车辆逆向有限元结构，能否在不改变动作连续性的前提下，减少翻滚中底盘的规则格栅和程序化排列感。

以下任一项失败都不晋级为四秒父版。

- 排气、副车架和控制结构在翻滚中变成平板、规则格栅，或与车辆局部坐标分离。
- 新资产穿过道路、改变车辆轮廓、接触时刻、翻滚、落顶或滑行轨迹。
- 真实资产没有在原速和慢放中可辨认，或者材质仍明显像统一着色的三维模型。
- 车轮、车顶、玻璃、街景与整体摄影质感仍不能通过联合验收。

**真实结构资产进入了最终画面，局部几何明显比规则筋板可信，四秒联合验收仍未通过。** 第 31–42 帧可以辨认非对称排气、前副车架、变速箱油底壳与控制结构。结构随车辆同一刚体坐标翻滚，没有新增运动自由度，因此没有破坏已冻结的碰撞和滑行轨迹。失败项是这些真实零件仍使用当前渲染器的统一材料响应。车漆、轮胎、玻璃、湿路和暗部树木也继续暴露三维渲染感，车顶压溃仍不够可读。

G37 保留为 G38 的几何输入和真实资产基线，不替换已冻结的动作父版。下一轮必须在保持这些真实表面法线和可见性的条件下，反演材质、环境光与视角响应。仅增加网格密度已经不足以消除建模感。

最终版本抽取 184,585 个 NCAC 三角形，保留数据范围外的 820 个 G33 后段三角形，总计 185,405 个。原通用车壳剔除 5,731 个底面三角形，其中 3,115 个来自 `body` 中按质心、法线和范围识别的平板。四百八十个姿态的最小世界高度为 0.0749 米，出现在第 33 个物理时刻。新增结构在 75/96 个交付帧可见，单帧最多 18,651 像素；可见区相对 G33 的像素绝对差中位数为 28.56 级。[逐帧记录](evidence/analysis.json)。这些数值证明新资产进入画面且没有穿过水平地面，不能证明材质像实拍。

## 真实资产来源和实际使用方式

本轮使用 NHTSA/NCAC 2001 Ford Taurus detailed finite-element model。NHTSA 在其 [Crash Simulation Vehicle Models](https://www.nhtsa.gov/crash-simulation-vehicle-models) 页面公开提供 Ford Taurus 2001 模型。本地缓存来自官方 [TaurusBL 下载地址](https://static.nhtsa.gov/nhtsa/downloads/NRD/Research/pre-2026/TaurusBL.tar.gz)。

[asset.py](programs/asset.py)从已校验的 LS-DYNA 模型缓存抽取命名部件。最终数量和哈希见 [asset.json](evidence/asset.json)。Taurus 结构替代件和无品牌外壳来自两次独立拟合，不能称为同车型扫描配准精度。最初尝试向外偏移资产以绕开通用底板，预检发现会导致世界地面穿透，因此最终版本取消偏移并从原车壳索引中打开底板区域。

| 抽取内容 | NCAC 部件示例 | 用途 |
|---|---|---|
| 排气系统 | `MC - exhaust pipe`、`mc-exhaustemanifold` | 替换程序化等距管路 |
| 前副车架 | `f-mech-subframe-front`、`front-lower` | 提供真实不对称冲压结构 |
| 控制结构 | `subframe-arm1/2 top/bottom` | 提供真实连接关系和局部法线 |
| 传动部件 | `MC - transaxle fluid pan`、`MC-axle - R` | 增加可辨认的机械壳体和半轴 |

[完整部件、材料卡、范围与哈希](evidence/asset.json)。源关键字文件约 101 MB，不进入公开仓库。公开内容只有提取代码、哈希、测量和本项目原创渲染影片。NCAC Taurus 作为无品牌警车的结构替代，不代表两者是同一车型。真实逆向结构提高几何可信度，不能证明当前项目具有同车型精确身份。

## 结构、动作和条件缓冲

抽取后的三角面直接进入 ModernGL 场景，使用车辆局部坐标，再由 Rebar F 的每个 120 Hz 姿态转换到世界坐标。它们参与同一深度缓冲、表面法线、环境反射和遮挡，不是后期贴片。程序从原通用车壳索引中剔除 `underbody` 和 `exhaust` 两组面片，保留外壳、车门和四个原有车轮，让真实结构成为可见底面。G33 只在 NCAC 本轮数据范围以外保留后段零件。具体剔除数量写入 [asset.json](evidence/asset.json)。

[buffer.py](programs/buffer.py)另以同一相机逐帧渲染条件缓冲。[asset-buffer.npz](evidence/asset-buffer.npz)包含与 24 帧每秒影片对齐的三个 `uint8` 数组。

| 字段 | 形状 | 含义 |
|---|---|---|
| `mask` | 96 × 624 × 1344 | G37 新增 NCAC 结构的可见像素 |
| `material` | 96 × 624 × 1344 | 新增结构为 1，其他像素为 0 |
| `view_angle` | 96 × 624 × 1344 | 世界法线与相机视线夹角余弦，量化到 0–255 |

这些缓冲供 G38 材质和光照反演使用。它们只描述屏幕可见表面，不能替代部件级受力状态或真实多视角材质采集。

## 复跑与限制

### 三次返工

| 版本 | 实际画面 | 判定 |
|---|---|---|
| 失败 0 | [原速](outputs/retake0.mp4) · [慢放](outputs/retake0-slow.mp4) · [同刻](evidence/retake0.jpg) | 把 NCAC 内部件叠加在 G33 上，大部分真实表面被程序化结构遮挡。 |
| 失败 1 | [原速](outputs/retake1.mp4) · [慢放](outputs/retake1-slow.mp4) · [同刻](evidence/retake1.jpg) | 去掉 G33 前段后露出原车壳的大块通用底板，形成黑板。 |
| 失败 2 | [原速](outputs/retake2.mp4) · [慢放](outputs/retake2-slow.mp4) · [同刻](evidence/retake2.jpg) | 加入 NCAC 地板但仍被 `body` 中的平板遮挡，35 毫米偏置还造成 -0.082 米世界地面穿透，判退。 |
| 最终 | [原速](outputs/asset.mp4) · [慢放](outputs/asset-slow.mp4) | 去掉通用底板和偏置，移除外扩轮罩；预检后完整渲染，保持正高度。联合摄影验收仍未通过。 |

失败 0–2 均为一次完整 480 状态渲染，最终版在完整渲染前增加两次 204 状态预检。完成 4 次完整渲染、2 次预检和 1 次条件缓冲渲染。最终完整渲染耗时 126.79 秒，不含编码、预检、分析和素材抽取。新生成主样本共 16 秒，失败样本共 12 秒，各慢放只是相同帧改变播放时间。合格 0 秒，实付未知。

从仓库根目录运行：

```bash
OPENBLAS_NUM_THREADS=1 .runtime/gl/bin/python research/2026-12-23-forge/g37-asset/programs/asset.py
OPENBLAS_NUM_THREADS=1 .runtime/gl/bin/python research/2026-12-23-forge/g37-asset/programs/buffer.py
OPENBLAS_NUM_THREADS=1 .runtime/gl/bin/python research/2026-12-23-forge/g37-asset/programs/analyze.py
```

运行需要本地已下载并核验的 NCAC 源模型，不随仓库分发。输出无声。用户没有准备资产、选择部件、调整参数或逐帧验片。执行代理负责资产筛选、集成、渲染和检查。没有独立真人盲评，跨模板待验证，实付未知。

本轮没有让 NCAC 结构获得独立碰撞体，也没有求解这些新增零件的材料形变。它们沿用已通过连续性检查的 Rebar F 刚体姿态。这个选择能够隔离资产变量，也意味着本轮不能验证同车型副车架在碰撞中的真实受力和断裂。
