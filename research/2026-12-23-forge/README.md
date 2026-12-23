# Forge · 同一四秒碰撞镜头的六项实验

**四秒联合验收未通过，不扩片。** [父版原速](../2026-12-23-rebar/outputs/support.mp4) · [父版受力慢放](../2026-12-23-rebar/outputs/loads-slow.mp4) · [验证方案](../../docs/08-后续研究方向.md)

## G25 起 · 同一个四秒镜头的复验与返工

### G43–G46　保住真实底盘，翻滚和滑行还能对齐吗？

[本地同步审片](g46-evolve/review.html) · [自动返工四屏](g46-evolve/outputs/paired-0.mp4) · [四倍慢放](g46-evolve/outputs/paired-0-slow.mp4) · [摄影外观压力测试](g46-evolve/outputs/camera-0.mp4) · [摄影返工失败样例](g46-evolve/outputs/repair-0.mp4) · [全部实测与逐种子结论](g46-evolve/README.md)

四秒未通过。两台服务器共回收 42 条有效 H3 记录和 6 条有效 Cosmos 记录，含 6 条 H3 父版复跑。G46 B 对比 G42 C 翻滚误差从 30.01 降到 17.90 像素，滑行从 5.00 升到 5.51，结构投影从 0.2096 降到 0.1253。摄影参考改善部分材质，同时出现重复车尾。没有版本同时达到结构、动作、外观要求。

[G43 运动投影](g43-motion/README.md) · [G44 实拍材质学习](g44-surface/README.md) · [G45 世界模型因果](g45-causal/README.md) · [G46 自动返工与摄影实验](g46-evolve/README.md)

### G37–G42　新零件进了模型，观众能看见吗？

[打开本地同步审片页](g42-evolve/review.html) · [四屏原速](g42-evolve/outputs/paired-0.mp4) · [四屏慢放](g42-evolve/outputs/paired-0-slow.mp4) · [直接约束对照](g42-evolve/outputs/metal-0.mp4) · [放大看车底](g42-evolve/outputs/direct-transfer.jpg) · [逐次结果与代码](g42-evolve/README.md)

先停在第 34 帧。G37 排气和副车架换成实车逆向工程结构后，G38 在同一可见区域调整了光照。经过 G41 联合生成，画面却仍接近旧底板。G42 先按开发组失败记录自动改写两次采样器，然后另做了一组直接传入金属结构的诊断。三组复验使用相同种子和四秒动作。旧损伤、轮胎身份、落顶与滑行都保留否决权。

[世界模型单片](g39-causal/outputs/pinned-local.mp4) · [因果对照](g39-causal/outputs/compare.mp4) · [稀疏高斯记忆](g40-memory/outputs/compare.mp4) · [实拍街景与三维前景](g41-bridge/outputs/street.mp4)。街景首帧能改变外观，四组 Cosmos 干预均提前出现像素差异。门板和顶框的视角拟合有所改善，距离实拍重建仍有差距。

两台服务器实际使用 2 张和 6 张空闲 RTX 5090。H3 生成并回收 30 条，含 6 条父版复跑。Cosmos 提交 9 次，8 次成功，其中两条与原条件的输出完全相同。合计 38 条四秒交付样本，包含重复对照，未计三维渲染、诊断图或慢放。**联合验收通过 0 秒，未扩片。** 以单轮报告为准，模型慢放不插帧。跨模板待验证。

### G31–G36 历史对照

[打开本地同步审片页](g35-revise/review.html) · [G35 四屏原速](g35-revise/outputs/paired-0.mp4) · [四屏四倍慢放](g35-revise/outputs/paired-0-slow.mp4) · [G33 机械底盘新旧细节](g33-parent/outputs/chassis.jpg) · [G36 摄影单片](g36-look/outputs/b-chassis.mp4) · [摄影五倍慢放](g36-look/outputs/b-chassis-slow.mp4)

停在 **1.46 秒** 切换机械结构和生成片，观察排气管、横梁和轮胎。到 **2.09 秒** 检查接地点，**3.4 秒** 看倒扣滑行和异常亮点。审片页按秒定位，每条使用自身帧率。慢放不插帧。GitHub 上可按下表直接打开各轮影片，交互页需连同 Git LFS 媒体放在本地打开。

两台 GPU 服务器分别承担 7 次 Cosmos 和 18 次 MiniMax H3 生成，另有 G31 材质和 G33 几何实验。G36 沿用 G33 的机械结构，与 H3 实验并行完成。H3 的三轮各含 6 个任务，客户端在封装时非零退出，均按原任务标识校验和回收完整画面，未重复提交。合计 100 秒模型样本反复覆盖同一个四秒动作，**合格 0 秒**。样本无声。实付未知，未做跨模板和真人盲评。

G34 的部件控制让新底盘进入画面，但翻滚配准超出门槛。G35 返工使三个复验样本的平均翻滚误差相对父版下降约 28.5%，滑行退步。自动评估拒绝了这两版。G36 的街景较自然，车底结构、钢索与金库接地仍不连续。

### G25–G30 历史对照与后续逐轮索引

[打开 G25–G30 同步审片页](g29-fusion/review.html) · [看三组异常亮团](g29-fusion/outputs/detail.png) · [材质和翻滚核验](g29-fusion/README.md)

四秒主镜保持不变。各行按实验编号记录，单击原速或慢放查看动作，进入对应报告可查全部样本、代码与失败证据。重复生成用来测同一输入的波动，不增加模板数。以下生成次数为 G25–G30 的小计。G30 是 G25 的配套复查，先于 H3 三批任务完成。世界模型共 11 次生成，H3 共 18 次生成，另有 G26 材质对照。18 次 H3 的客户端均在封装环节报错，均从原任务完整像素流恢复，未重复提交。没有新版本通过联合验收。

| 轮次 | 原速与慢放 | 检查结果 |
|---|---|---|
| [G25](g25-world/README.md) | [世界模型重复对照](g25-world/outputs/sampling-vs-force.mp4) · [慢放](g25-world/outputs/sampling-vs-force-slow.mp4) | 无损输入将首差从第 19 帧推迟到第 50 帧，原始返回第 29 帧已分叉，未过。 |
| [G26](g26-material/README.md) | [实拍材质五屏对照](g26-material/outputs/final-compare.mp4) · [慢放](g26-material/outputs/final-compare-slow.mp4) | 同编码基线下，轮胎归中误差 3.97 → 2.99。最差帧轮廓退步，未过。 |
| [G27](g27-anchor/README.md) | [父版复跑与新种子](g27-anchor/outputs/paired-0.mp4) · [慢放](g27-anchor/outputs/paired-0-slow.mp4) | 旧种子 3/3 原始视频一致，新种子翻滚误差最高 41.70 像素，未过。 |
| [G28](g28-guard/README.md) | [局部修正与父版对照](g28-guard/outputs/paired-0.mp4) · [慢放](g28-guard/outputs/paired-0-slow.mp4) | 一条接触外亮团从 351 缩至 8 像素，落顶误差反增 0.94 像素。未晋级。 |
| [G29](g29-fusion/README.md) | [同种子四屏审片](g29-fusion/outputs/paired-0.mp4) · [慢放](g29-fusion/outputs/paired-0-slow.mp4) | 三组轮胎误差平均降低 7.7%，翻滚轮廓保持，落顶未改善且亮团复发，维持四秒。 |
| [G30](g30-local/README.md) | [顶柱与空路面错位对照](g30-local/outputs/three-way.mp4) · [慢放](g30-local/outputs/three-way-slow.mp4) | 第 50 帧才改顶柱，模型第 33 帧已变化。错位对照生成了多余车道线，未过。 |
| [G31](g31-light/README.md) | [光照与材质分解](g31-light/outputs/compare.mp4) · [慢放](g31-light/outputs/compare-slow.mp4) | 同编码基线 10.959，候选 10.978。只改材质没有消除建模感，未采用。 |
| [G32](g32-causal/README.md) | [世界模型因果校准](g32-causal/outputs/compare.mp4) · [慢放](g32-causal/outputs/compare-slow.mp4) | 首次分叉从第 33 帧推迟到第 51 帧，落顶响应仅保留 37.44%，未过。 |
| [G33](g33-parent/README.md) | [底盘机械结构新旧对照](g33-parent/outputs/compare.mp4) · [慢放](g33-parent/outputs/compare-slow.mp4) | 用 7,160 个三角面重建可见机械总成，沿用原运动解，未过实拍验收。 |
| [G34](g34-parts/README.md) | [H3 独立部件对照](g34-parts/outputs/paired-0.mp4) · [慢放](g34-parts/outputs/paired-0-slow.mp4) | 新种子接触外亮点累计下降 55.7%，落顶改善，翻滚配准六条超限，未晋级。 |
| [G35](g35-revise/README.md) | [RSI 多目标自动返工](g35-revise/outputs/paired-0.mp4) · [慢放](g35-revise/outputs/paired-0-slow.mp4) | 三个新种子平均翻滚误差下降 28.5%，滑行退步，两次自动否决，未扩片。 |
| [G36](g36-look/README.md) | [两组底盘深度和摄影描述](g36-look/outputs/compare.mp4) · [慢放](g36-look/outputs/compare-slow.mp4) | 新结构改变了细节，管路与钢索跨帧不稳，金库离地，未过。 |
| [G37](g37-asset/README.md) | [真实底盘资产](g37-asset/outputs/compare.mp4) · [慢放](g37-asset/outputs/compare-slow.mp4) | 排气和副车架能分辨，统一着色仍显建模感，未通过。 |
| [G38](g38-inverse/README.md) | [底盘材质与入射光](g38-inverse/outputs/compare.mp4) · [慢放](g38-inverse/outputs/compare-slow.mp4) | 参考分布误差从 9.92 降至 9.70，加强版反升到 10.70，两版均未通过。 |
| [G39](g39-causal/README.md) | [世界模型与街景首帧](g39-causal/outputs/compare.mp4) · [慢放](g39-causal/outputs/compare-slow.mp4) | 四组干预均在第 50 帧之前产生差异，首帧版另有街景冻结和身份漂移。 |
| [G40](g40-memory/README.md) | [门板与顶框动态高斯记忆](g40-memory/outputs/compare.mp4) · [慢放](g40-memory/outputs/compare-slow.mp4) | 840 个绑定高斯的留出颜色误差降低 43.3%，实拍质感未过，保持四秒。 |
| [G41](g41-bridge/README.md) | [联合条件四屏](g41-bridge/outputs/paired-0.mp4) · [慢放](g41-bridge/outputs/paired-0-slow.mp4) | 同种子六条均未通过。接触外亮点减少，新底盘未能清楚保留，翻滚误差增加。 |
| [G42](g42-evolve/README.md) | [真实结构与自动返工四屏](g42-evolve/outputs/metal-0.mp4) · [慢放](g42-evolve/outputs/metal-0-slow.mp4) | 新增零件已可辨，翻滚偏差增大。两轮自动返工和直接约束对照均未通过，保持四秒。 |
| [G43](g43-motion/README.md) | [运动与结构分离对照](g43-motion/outputs/paired-0.mp4) · [慢放](g43-motion/outputs/paired-0-slow.mp4) | 翻滚误差下降，滑行退步，底盘结构投影降至 0.0896。六条未过。 |
| [G44](g44-surface/README.md) | [实拍材质监督与 H3 对照](g44-surface/outputs/paired-0.mp4) · [慢放](g44-surface/outputs/paired-0-slow.mp4) | 三维条件的轮胎改善未传到生成片，落顶误差降至 4.86 像素，结构投影退至 0.0658。 |
| [G45](g45-causal/README.md) | [世界模型因果与编码前视复验](g45-causal/outputs/zero-compare.mp4) · [慢放](g45-causal/outputs/zero-compare-slow.mp4) | 关闭前视后首差由第 37 帧推迟到第 49 帧，仍比条件变化早一帧，视觉未过。 |
| [G46](g46-evolve/README.md) | [自动返工与摄影对照](g46-evolve/outputs/paired-0.mp4) · [慢放](g46-evolve/outputs/paired-0-slow.mp4) | 两次自动改写均被否决。摄影分支出现重复车尾，未通过，仍保持四秒。 |
<!-- retakes -->

## G16 至 G24 · 初始六项技术验证

### 先看画面，再看指标

[本地同步审片页](comparison/review.html) · [六项联合生成](outputs/fused-0.mp4) · [四倍慢放](outputs/fused-0-slow.mp4) · [两轮改写同刻对照](outputs/review-0.mp4) · [复验失败样例](outputs/review-1-slow.mp4) · [摄影外观对照](world4/outputs/w2-native100-090.mp4) · [原生物理慢放](replay/outputs/replay-090-120-slow.mp4)

第 49 帧看离地火星，第 31–38 帧看底盘，最后看路面和车尾标识。默认展示开发片，它能清楚说明一次修改修复了什么。换到复验种子后，同一修改也会把翻滚轮廓带偏。下载完整目录和 Git LFS 媒体后可用浏览器打开审片页，GitHub 读者可直接选择各节单片。

| 技术 | 此次真实运行的部分 | 尚未证明的部分 |
|---|---|---|
| 世界模型 Cosmos | 五次实际生成，包括错误通道反例、真深度、增强深度和两次直接采样的深度条件 | 双索、车型及小幅车顶受力变化不能稳定保真 |
| 四维高斯泼溅（4D Gaussian Splatting，4DGS） | 840 个动态表面高斯绑定门板和顶框，训练方向响应、颜色和透明度 | 仅覆盖两个局部，缺少跨机位实拍监督和完整街区 |
| 可微物理 | 可微分的顶柱塑性近似与原生 1,440 Hz 子步回放校验，改变恢复力后做完整正向复算 | 整车碰撞未端到端求导，未用同车型材料试验标定 |
| 神经渲染 | 两轮外观网络和局部高斯辐射训练，保留每秒 120 个物理状态 | 主要学到曝光响应，轮胎、车漆和玻璃仍像渲染 |
| 可学习的物理条件编码器 | 训练 3,057 参数的误差预测器，进入 H3 的去噪约束 | 监督来自旧生成片，不能解释成学会真实材料力学 |
| 递归自我改进（Recursive Self-Improvement，RSI） | 自动筛选摘要、按开发片测量写两版采样代码、两轮重新生成并否决。第二版审核规则由代理补充 | 仍需人或代理定义新的错误类型、研究范围与代码语法，尚未证明稳定正向改进 |

本轮两台机器分工运行。第一台只用空闲设备做高斯训练和 Cosmos 复验，第二台六卡并行跑 H3，另两卡做神经材质训练与应用。共 18 次 H3 和 5 次 Cosmos 生成任务，得到 23 条四秒展示样本。H3 接口在封装阶段返回失败，18 条均按原编号恢复、校验摘要、复核去噪日志并完整解码。没有为接口报错重复采样。没有复制外部影片画面。各分支另有三维渲染、诊断、慢放和对照片，不重复计入生成任务。用户未新增操作，脚本执行生成和指标检查，代理定义检查项并审片，无真人盲评。

**下一步只重开两个问题。** 先把同一份逐时刻深度不变地重复生成，量出模型自身波动，再比较顶柱变化对车顶相对轮心高度的影响。再用同一门板和玻璃在第二机位的实拍观测训练材质，检查视角变化下的反射和旧伤重现。没有可见证据前不扩片。

## G16　车门冻结时，车顶能否独立运动

[部件高斯与刚体对照](splats/outputs/comparison.mp4) · [四倍慢放](splats/outputs/comparison-slow.mp4) · [原生 120 帧诊断](splats/outputs/bound-surface-120.mp4) · [手绘规则和学习权重对照](outputs/condition.mp4) · [权重慢放](outputs/condition-slow.mp4)

以 Rebar F 的 4 秒、480 个状态和同一台主机为输入。以下两组是诊断片，不能作为新拍的实景镜头。没有新增用户操作。脚本计算，代理核对图像与方向，未做真人盲评。合格时长 0 秒，实付未知，跨模板待验证。

| 对照 | 固定项与唯一变量 | 结果与否决 |
|---|---|---|
| [表面绑定](splats/README.md) | 840 个高斯中心、相机和遮挡相同。将刚体跟随切换为门板和顶框的局部绑定 | 第 84 个记录时刻后门板局部位置漂移为零，两组最大投影差 27.29 像素。F39 时两个局部在检查画面都不可见，无法以此证明落顶时的车损外观 |
| [物理条件编码](encoder/learn.py) | 基准保留原身份、接触与结构图。候选只增强结构保护通道。两组的 24 帧每秒权重示意使用相同底片 | 学习的模型覆盖更多车身区域。它能预测历史重绘误差，是否会把渲染感一并锁死要用新生成片检查 |

### 学习实验如何复核

监督来自上一轮的 [Nested](../2026-12-23-rebar/outputs/nested.mp4)、[弱约束](../2026-12-23-rebar/outputs/loose.mp4)和[强约束](../2026-12-23-rebar/outputs/locked.mp4)。目标取三者两两亮度差的均值除以 36 后截断至 0–1。训练使用第 0–25 和 57–95 帧，留出 31–51 帧，两边留缓冲。它们属于同一镜头，不具有跨场景泛化证据。输入包括可见区域、接触、深度、部件、门板凹陷、顶柱永久压缩、窗口峰值载荷、横滚和前后帧变化。

固定种子 20261223，PyTorch 小卷积网络 3,057 个参数，AdamW 学习率 0.008，180 次更新，每次 8 帧。留出前景平均绝对误差为 0.13462，常数基线 0.14936。推理时移除损伤记忆为 0.14272，移除事件为 0.13490，后者变化极小。**这只衡量误差预测。不能推断 H3 已学会碰撞力学。** 小网络提供空间控制权重，H3 主模型没有经过微调。

[训练与消融](evidence/fit.json) · [权重](evidence/weights.npz) · [基准条件](evidence/base.npz) · [候选条件](evidence/learned.npz) · [诊断片制作](encoder/view.py)

复跑使用 [Rebar 复现手册](../2026-12-23-rebar/reproduce.md)导出的 nested 和 support 两组逐帧编号、可见性与深度图。用 Rebar 的 controls.generate 以 support 为名重投影生成基准，或直接使用这里的 base.npz。在本目录执行 `python encoder/learn.py <两组缓存的父目录>` 和 `python encoder/view.py`。依赖 NumPy、OpenCV、PyTorch、FFmpeg。首尾图由相同的 support.mp4 解码后上下各延展 72 像素，物理条件尾部重复 11 帧只用于适配 H3 编码窗口。权重图慢放仅放慢 96 帧，不插帧。

## G17　更精细的受力输入和神经材质能否改善主镜

[神经材质原速](neural/outputs/material.mp4) · [480 帧四倍慢放](neural/outputs/material-slow.mp4) · [与 F 同屏](neural/outputs/compare.mp4) · [车顶受力对照](physics/outputs/physics-sync.mp4) · [曲线慢放](physics/outputs/physics-sync-slow.mp4)

- [可微物理](physics/README.md)重放了 5,760 个求解子步。120 Hz 平均载荷改为每窗口最大瞬时载荷后，留出总压溃均方根误差从 35.68 增至 47.97 毫米。峰值没有持续整个窗口，直接替代平均载荷会破坏加载时序。拒绝将这版曲线写进主镜。同步片下半部特意保留相同 F，供定位问题。
- [神经材质](neural/README.md)在两张 5090 上分别训练两个有界残差网络，各 800 步。使用同一 480 帧输入重算外观。选中 A 的留出加权误差从 0.01850 降至 0.01416。监督只来自旧 H3 样本相互接近的区域。暗部和色调变化可见，玻璃、底盘和背景仍缺少实拍质感。它没有改变几何，也不能修复车顶撞击的重量感。
- 两项都使用本镜头数据，评价针对模拟轨迹或伪标签。没有新增真人盲评、跨模板测试或材料试验。合格 0 秒，费用未知。

## G18　高斯外观、车顶反馈与世界模型错误通道对照

[Cosmos 原速](world/outputs/world.mp4) · [五倍慢放](world/outputs/world-slow.mp4) · [与 F 同屏](world/outputs/compare.mp4) · [动态高斯外观](radiance/outputs/radiance-bound.mp4) · [绑定对照慢放](radiance/outputs/radiance-compare-slow.mp4)

| 路线 | 看到了什么 | 保留与退回 |
|---|---|---|
| [W1 世界模型](world/README.md) | 误用 F 的对象编号作为距离，实际只保留物体轮廓。新采样一次 Cosmos3，耗时 78.76 秒。车漆、天空与建筑的光色更协调。左侧金库门消失，钢索断续，牵引车尺度异常，底盘和尾灯也被重画 | 可比较摄影观感。轮廓有边缘并不代表车轮、底盘或钢索身份正确。拒绝作为运动母版 |
| [局部高斯辐射外观](radiance/README.md) | 第一台机器独立一张 5090 跑 600 步，学习 840 个高斯的颜色、方向项和透明度。21,812 条同机位留出观测的均方误差从 0.03581 降至 0.01084 | 中心由变形网格驱动，颜色监督来自 F 本身。无法从这组输入恢复没有拍到的街道背面或真实玻璃。局部学习有效，实拍观感未通过 |

W1 编码方式错误，不能用于评价米制深度。这是两条研究路线的并列结果，不能用两片直接推断单个模块的收益。W1 每秒 30 帧，慢放只延长显示时间。高斯分支保留每秒 120 个独立物理时刻。没有真人盲审，合格 0 秒，跨模板待验证。


### 车顶子步与整车反馈

[正向复算报告](substeps/README.md) · [受力反馈同屏](substeps/outputs/substep-sync.mp4) · [慢放](substeps/outputs/substep-sync-slow.mp4)

G17 除了时间聚合误差，还把路面法向力当成了顶柱内力。使用接触门控和每个子步的内部弹簧力重算，平滑近似的累计塑性状态均方根误差为 0.0935 毫米。这是相对原生算法的回放误差，不能当作实车精度。改变顶柱恢复力后，首次接地前位置差为零，接地后两次复算最大横滚差为 1.02° 和 1.32°。上半屏为复算记录，下半屏保留 F 供对时。两种扰动均无同车型顶压数据标定。

### 把动态高斯和神经材质串在一起

[联合原速](joint/joint.mp4) · [四倍慢放](joint/joint-slow.mp4) · [每秒 120 帧](joint/joint-120.mp4) · [左 F，右联合](joint/compare.mp4) · [复跑脚本](joint/render.sh)

以 840 个表面高斯的物理绑定版为输入，把神经材质 A 逐帧应用到全部 480 帧。与原有顶柱接触解和摄影机保持对时。第 12、39、50 帧的门锁、底盘和火星时机可以对照。颜色有变化，轮胎和窗户的立体渲染感仍然强烈。该版没有混入世界模型像素，也没有替换成未标定的 90% 或 110% 恢复力。它用于下一步生成条件对照。另修正 G16 权重诊断慢放最后一帧的显示时长，96 帧按每秒 6 帧完整播放 16 秒。

## G19　把世界模型的条件改回相机深度

[四格原速](outputs/world-grid.mp4) · [四格四倍慢放](outputs/world-grid-slow.mp4) · [W2 原速](world2/outputs/world.mp4) · [W2 五倍慢放](world2/outputs/world-slow.mp4) · [W3 原速](world3/outputs/world.mp4) · [W3 五倍慢放](world3/outputs/world-slow.mp4)

上排左侧是 F、右侧是 W1 错误通道。下排左侧是 [W2 相机深度](world2/README.md)、右侧是 [W3 局部深度增强](world3/README.md)。两个新样本各一次成功，沿用 Cosmos3-Nano-Sim-Transfer、种子 9652242 和相同提示词。画面每秒 30 帧，动作条件从每秒 24 帧重采样，不能用来证明有每秒 120 次的独立生成。四格沿用同一展示时钟，原始任务、控制片和测量分别收在各组目录。[复跑四格](comparison/world-panel.py)。

**选 W2 作摄影参考，拒绝用边缘覆盖自动晋级。** 先看金库正面的圆形锁盘，再看警车翻身后尾部冒出的竖线。W2 把锁盘找了回来，W3 提高了门板纹理和单根钢索的辨识度，警车却增加了错误结构。边缘覆盖均值升自 0.9374 至 0.9596，不能抵消身份错误。两组都看不清双索持续受力和落顶永久变形。合格 0 秒，实付未知，跨模板待验证。

## G20　部件反馈进入画面，学习控制进入 H3

[原生 120 帧复算](replay/outputs/replay-090-120.mp4) · [复算慢放](replay/outputs/replay-090-120-slow.mp4) · [两种刚度同屏](replay/outputs/compare-090-100.mp4) · [物理与生成四格](outputs/learned-screen.mp4) · [四格慢放](outputs/learned-screen-slow.mp4)

第一项沿用 [G18 的正向求解](substeps/README.md)，把 90% 恢复力对应的状态和接触记录送进 [Rebar 主镜重新渲染](replay/README.md)。保持父版相机。接地前 0–189 时刻与原片的平均绝对像素差为 0.0009，之后为 1.8264。差异可追溯到接地反馈，但观感差异仍小。480 个独立三维时刻共用 96 张实拍底片。

第二项固定 F 的首尾、主镜、模型和随机种子，分别使用 A 规则控制和 B 学习控制。表中是每帧警车轮廓到候选最近边缘距离的第 90 百分位，再取窗口中位数，单位像素。翻滚窗口为第 31–38 帧，落顶窗口为第 39–53 帧。画面从第 0 帧开始计数。

| 种子 | 规则原速与四倍慢放 | 学习原速与四倍慢放 | 翻滚 A → B | 落顶 A → B |
|---|---|---|---|---|
| 9652271 开发 | [A0](outputs/base-0.mp4) · [慢放](outputs/base-0-slow.mp4) | [B0](outputs/learned-0.mp4) · [慢放](outputs/learned-0-slow.mp4) | 19.24 → 16.99 | 12.60 → 12.79 |
| 9652272 复验 | [A1](outputs/base-1.mp4) · [慢放](outputs/base-1-slow.mp4) | [B1](outputs/learned-1.mp4) · [慢放](outputs/learned-1-slow.mp4) | 36.77 → 13.64 | 10.00 → 10.00 |
| 9652273 复验 | [A2](outputs/base-2.mp4) · [慢放](outputs/base-2-slow.mp4) | [B2](outputs/learned-2.mp4) · [慢放](outputs/learned-2-slow.mp4) | 17.77 → 15.53 | 8.18 → 7.97 |

**学习控制让三组翻滚轮廓更接近 F，两组复验的落顶均未改善超过 0.25 像素。** [自动判定](evidence/screen-learned.json)拒绝晋级。第 50 帧 A0、B0 的火星出现在倒扣车辆上方，远离顶框与地面的接触点。旧规则只查第 20–38 帧空中橙色，漏掉了这个错误。底盘局部结构也随帧重画。

六次独立 H3 请求均在输出流生成后报错。保留 6 次接口失败记录，从原任务恢复 6 个完整画面流，无重复提交。每次验证 331,333,632 字节、14 个采样步骤与原始视频摘要。107 帧对应编码窗口，去掉 11 个尾帧和上下各 72 像素，交付 1344 × 624、每秒 24 帧、四秒无声片。慢放 96 帧按每秒 6 帧播放。技术成功和审片合格分别统计，合格仍为零。未做真人盲评，实付未知，跨模板待验证。

## G21　让世界模型只教外观，动作由三维状态决定

[教师与学生实验报告](neural2/README.md) · [较弱 A](neural2/outputs/A.mp4) · [A 慢放](neural2/outputs/A-slow.mp4) · [较强 B](neural2/outputs/B.mp4) · [B 慢放](neural2/outputs/B-slow.mp4) · [三屏同刻](neural2/outputs/compare.mp4) · [三屏慢放](neural2/outputs/compare-slow.mp4)

从 W2 和 W3 的共同亮度、色调和部分一致纹理取监督，降低分歧区域的权重。两个网络分别训练 900 步。推理输入为 G18 的 480 帧联合片，逐帧应用，无教师像素回填。A 的留出平均绝对误差从 0.23973 变为 0.18783，B 为 0.16510。两组约束强度和边缘惩罚都不同，比较的是两套配置。

**保留 A 用于联合采样，两版均未过实拍验收。** 第 31 帧的底盘仍然像整齐排列的筋板。B 的亮度平均上升 27.55 级，A 上升 17.98 级。B 更接近教师，也更像灰雾笼罩整幅画面。A 的平均对称边缘距离稍低，但 B 的平均相邻帧残差变化稍低。不能从这些数字推断 A 没有闪烁。首批文件存在解码损坏，已串行重新推理编码并全片复核，只保留修复版本。无新增真人验收，跨模板待验证，费用未知。

## G22　让系统改采样算法，再用另两个种子否决

[改写过程和复跑](rsi/README.md) · [论文筛选记录](evidence/literature.json) · [自动生成的源代码差异](rsi/algorithm.diff) · [逐组裁决](evidence/screen-joint.json)

| 种子尾号 | C 冲量通道 | D 冲量与联合材质 | A / B / C / D 对照 | 落顶偏差 B → C → D，像素 |
|---|---|---|---|---|
| 71 开发 | [原速](outputs/pulse-0.mp4) · [慢放](outputs/pulse-0-slow.mp4) | [原速](outputs/joint-0.mp4) · [慢放](outputs/joint-0-slow.mp4) | [四格](outputs/paired-0.mp4) · [慢放](outputs/paired-0-slow.mp4) | 12.79 → 10.19 → 8.40 |
| 72 复验 | [原速](outputs/pulse-1.mp4) · [慢放](outputs/pulse-1-slow.mp4) | [原速](outputs/joint-1.mp4) · [慢放](outputs/joint-1-slow.mp4) | [四格](outputs/paired-1.mp4) · [慢放](outputs/paired-1-slow.mp4) | 10.00 → 9.00 → 7.26 |
| 73 复验 | [原速](outputs/pulse-2.mp4) · [慢放](outputs/pulse-2-slow.mp4) | [原速](outputs/joint-2.mp4) · [慢放](outputs/joint-2-slow.mp4) | [四格](outputs/paired-2.mp4) · [慢放](outputs/paired-2-slow.mp4) | 7.97 → 6.57 → 5.39 |

**改善了落顶轮廓，但两次改动都未通过整段复验。** 增加冲量控制后，72 号的翻滚偏移从 13.64 增至 30.59 像素。改用联合材质后，这个偏移回落至 15.66 像素，滑行误差却从 4.10 升至 5.10 像素。不能因为 73 号表现突出就接受整组。第 31 帧可见底盘出现额外暖色反光，开发片第 50 帧的亮斑仍在车辆上方。轮廓接近无法证明车顶塑性压溃或左门遮挡后旧伤保持不变。

六个原任务均在接口封装时报错，按任务号恢复六条可解码无声流，未重提。六个任务均执行了 14 步新增压力控制。每条生成耗时 238–268 秒，不含冷启动。合格 0 秒，跨模板待验证，实付未知。下一轮保持 C 和 D 作为失败父版，单独增加接触范围外的控制。

## G23　第二次自动改写和六项技术联合出片

[本地审片页](comparison/review.html) · [联合版原速](outputs/fused-0.mp4) · [联合版慢放](outputs/fused-0-slow.mp4) · [程序改动](feedback/revision.diff) · [否决记录](evidence/screen-fused.json)

G22 的 C 组开发片在第 49 帧出现倒扣车底盘冒火。代理发现原检查遗漏接地后的空间关系，新增[位置复核](feedback/location.py)。在第 39–95 帧，按相机投影的当帧和上一帧接触足迹，留出邻域，统计车旁高亮暖色像素。该代理指标会把车灯、反光误计为火星，仍需看图。

[自动改写器](feedback/regenerate.py)只读取 B0、C0 的测量，按连片亮斑搜索 20 组时间宽度和增益，选择半径一帧、增益 1.0。程序写出[采样模块](feedback/guard.py)和[第五通道](feedback/reject.npz)，实际进入六个任务的每一步去噪。它约束开发片暴露风险的时段内、真实接触区之外的车体区域。没有把亮斑从输出逐帧涂掉。[改写凭据](feedback/selection.json)保留了输入、代码与评分器摘要。

E 与 C 的参考图像一致。F 在 E 上只换内层参考，使用 G21 的 A。它以 Rebar 既有受力解驱动局部动态高斯和神经材质，接入 Cosmos 外观监督、学习条件及两次生成算法改写。可微模型用来核查和标定顶柱规律，主镜沿用原始正向求解，不含未经标定的 90% 扰动。这里的 F 为 H3 实验组，与三维父版 Rebar F 分开。

| 种子尾号 | E 原速与四倍慢放 | F 原速与四倍慢放 | C / D / E / F 同刻 | 最大接触区外亮斑 C → E → F，像素 |
|---|---|---|---|---|
| 71 开发 | [原速](outputs/reject-0.mp4) · [慢放](outputs/reject-0-slow.mp4) | [原速](outputs/fused-0.mp4) · [慢放](outputs/fused-0-slow.mp4) | [原速](outputs/review-0.mp4) · [慢放](outputs/review-0-slow.mp4) | 1032 → 60 → 18 |
| 72 复验 | [原速](outputs/reject-1.mp4) · [慢放](outputs/reject-1-slow.mp4) | [原速](outputs/fused-1.mp4) · [慢放](outputs/fused-1-slow.mp4) | [原速](outputs/review-1.mp4) · [慢放](outputs/review-1-slow.mp4) | 297 → 4 → 10 |
| 73 复验 | [原速](outputs/reject-2.mp4) · [慢放](outputs/reject-2-slow.mp4) | [原速](outputs/fused-2.mp4) · [慢放](outputs/fused-2-slow.mp4) | [原速](outputs/review-2.mp4) · [慢放](outputs/review-2-slow.mp4) | 11 → 32 → 4 |

**开发片的离地火团消失，贴地火星仍可见。接受这个局部观察，拒绝整组晋级。** 72 号的接触邻域亮点总数从 853 变为 846、692，说明并未全部抹去。73 号 E 反而新增较大亮斑。两组复验的翻滚偏移由 C 的 30.59、20.93 像素升至 F 的 35.83、33.15 像素。开发片在接地前也触发了暖色警报。时段约束可能通过视频模型的时空关联影响其他时刻，因果来源待验证。

六次接口均在封装阶段失败，从同一任务恢复六条完整流，耗时 237–268 秒，无重提。运行 python rsi/verify.py reject fused 核验原流、条件摘要和 14 步日志，再运行 python rsi/decide.py pulse reject fused 和 python comparison/final.py 重制对照。位置检查调用 python feedback/location.py 加缓冲目录与样本编号。复验种子没有进入参数搜索，但同一批种子反复查看，不能充当新的盲测。两次改写证明限定搜索与自我否决可运行，不能证明持续正向进化。合格 0 秒，未扩片，费用未知，跨模板待验证。

## G24　直接按物理时钟生成深度，世界模型能否保住 10% 的顶柱反馈变化

[复验报告](world4/README.md) · [100% 原速](world4/outputs/cosmos-100.mp4) · [五倍慢放](world4/outputs/cosmos-100-slow.mp4) · [90% 原速](world4/outputs/cosmos-090.mp4) · [五倍慢放](world4/outputs/cosmos-090-slow.mp4) · [三组对照](world4/outputs/w2-native100-090.mp4) · [三组慢放](world4/outputs/w2-native100-090-slow.mp4) · [量化记录](world4/evidence.json)

保持 W2 的相机、模型、提示词和种子，从两个求解版本各自的 480 个时刻直接取 0、4、8 至 476，共 120 张独立深度图。两次生成均直接成功，任务耗时分别为 33.46 和 15.23 秒。展示片每秒 30 帧。

**不能从这组结果证明改变顶柱恢复力就能在生成片上得到正确的压溃差异。** 解码后的两条控制视频在第 33 帧首次出现像素差异，两条生成片从第 0 帧就已不同。控制片平均像素差为 0.286，生成片为 12.692。车尾标识、路沿和背景也跟着变，金库部分时刻离地，钢索难以持续追踪。不同量的像素差不能直接解释为力学增益。压缩、时序上下文和生成器自身波动仍需用同条件复跑区分。合格 0 秒，跨模板待验证。
