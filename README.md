# 大场面复刻

**第一次来？** [从四秒碰撞看懂技术路线](docs/02-技术路线.md) · [技术架构图](docs/02-技术路线.md#技术架构图) · [各项技术的实验与取舍](docs/02-技术路线.md#4-各项技术的实验与取舍) · [直接看四宫格](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/outputs/final.mp4) · [验收标准](docs/03-实验设计与验收标准.md)

## Rebar 第三轮 · 部件接地与整段重渲染

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-23-rebar/outputs/support.mp4) · [原版与返工慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-23-rebar/outputs/physical-slow.mp4) · [制作与验收](research/2026-12-23-rebar/physical.md)

四秒主镜重算右侧受压、轮胎和灯架接地，保留 18.23 米倒扣滑行。增加受力曲线慢放和贴地检查机。车顶重量和摄影感未通过，不扩片。

## Rebar 第二轮 · 双强度生成与结构偏移

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-23-rebar/outputs/locked.mp4) · [原版与返工慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-23-rebar/outputs/neural-slow.mp4) · [制作与验收](research/2026-12-23-rebar/neural.md)

加强约束后警车轮廓误差中位数从 7.17 降到 3.00 像素。两条在 F24 都有悬空火光，均未通过。

## Rebar 第一轮 · 从真实车门网格检查旧伤

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-23-rebar/outputs/nested.mp4) · [原版与返工慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-23-rebar/outputs/geometry-slow.mp4) · [制作与验收](research/2026-12-23-rebar/README.md)

门板变形由三维状态驱动。两次内衬穿出后改为结构退让，396 个物理时刻的左门旧伤点冻结。主镜质感仍未通过。

## Spindle 第五轮 · 左门、车顶与摩擦火星逐层返工

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-23-spindle/outputs/seam.mp4) · [原版与返工慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-23-spindle/outputs/final-slow.mp4) · [制作与验收](research/2026-12-23-spindle/finish.md)

无辅助翻车解保留，末段持续滑行。S 在旧伤自动检查中只跟住前五对，最后两帧仍存疑。独立复审否决，不扩片。

## Spindle 第四轮 · 单独降低左门材料约束

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-23-spindle/outputs/passive.mp4) · [原版与返工慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-23-spindle/outputs/unassisted-slow.mp4) · [制作与验收](research/2026-12-23-spindle/unassisted.md)

无翻转辅助的物理解进入生成。单独降低左门增益后，旧伤仍只有一对能稳定追踪。继续留在四秒。

## Spindle 第三轮 · 车顶压缩通过生成后还剩多少

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-23-spindle/outputs/pillar.mp4) · [原版与返工慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-23-spindle/outputs/model-slow.mp4) · [制作与验收](research/2026-12-23-spindle/model.md)

生成后滑行保留，落顶第一瞬间的压缩不够明显，旧伤可跟踪帧对降至 2 和 1。保留两条失败样本。

## Spindle 第二轮 · 翻车还需要辅助力矩吗？

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-23-spindle/free/outputs/passive-guide.mp4) · [原版与返工慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-23-spindle/free/outputs/kerb-slow.mp4) · [制作与验收](research/2026-12-23-spindle/free.md)

同一组初始条件，移走路墩后仍有门伤，但没有翻车。两侧均无辅助力矩。摄影引导仍需返工，保持四秒。

## Spindle 第一轮 · 双车牵引、翻滚与车损统一求解

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-23-spindle/outputs/pillar-guide.mp4) · [原版与返工慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-23-spindle/outputs/solve-slow.mp4) · [制作与验收](research/2026-12-23-spindle/README.md)

四秒，双机位技术片保存 480 个真实求解时刻。旧伤停止增长后四根顶柱才受力。完成翻滚需要额外特技力矩，摄影引导仍有合成痕迹。

## Fulcrum 第四轮 · 四秒倒扣滑行与门皮旧伤

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-23-fulcrum/outputs/fleck.mp4) · [原版与返工慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-23-fulcrum/outputs/finish-slow.mp4) · [制作与验收](research/2026-12-23-fulcrum/finish.md)

保留滑行。重绘后恢复门皮让可靠配准从三次升至七次，边缘变化仍超限。加尾迹后接地橙光更明显，也有两帧偏离。车顶新伤与金库分离未过盲审，不扩片。

## Fulcrum 第三轮 · 摩擦光与车顶局部弯折

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-23-fulcrum/outputs/fold.mp4) · [原版与返工慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-23-fulcrum/outputs/ground-slow.mp4) · [制作与验收](research/2026-12-23-fulcrum/ground.md)

F 版滑行持续，40 帧有可测接地橙光。新增屈曲在触地早期最明显，左门可靠配准仍只有三次。未过联合验收。

## Fulcrum 第二轮 · 左门旧伤与街景分层

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-23-fulcrum/outputs/panel.mp4) · [原版与返工慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-23-fulcrum/outputs/retake-slow.mp4) · [制作与验收](research/2026-12-23-fulcrum/retake.md)

左门引导七次配准均可靠。H3 成片只剩两次，加强左门控制后降到一次。两个版本都保留倒扣滑行。整镜未过，不扩片。

## Fulcrum 第一轮 · 车顶受力与接地火星

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-23-fulcrum/outputs/load.mp4) · [原版与返工慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-23-fulcrum/outputs/comparison-slow.mp4) · [制作与验收](research/2026-12-23-fulcrum/README.md)

保留四秒。两组 H3 共用旧伤控制与金库分层。加入受力压溃后，F49–56 窗框上、下区域出现约 12 像素的相对变化，尾段滑行仍清楚。左门 4/7，未过验收。

## Coast · 翻车后继续向前滑行

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-23-coast/outputs/glide.mp4) · [原版与返工慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-23-coast/outputs/comparison-slow.mp4) · [制作与验收](research/2026-12-23-coast/README.md)

同一个四秒镜头重新生成。最后半秒车尾相对路面的位移中位数从每帧 1.57 增至 9.99 像素，尾帧仍有前滑。车顶压溃和旧伤保持未过验收，暂不扩片。

## 四秒碰撞返工 · 让旧伤和车顶分别进入去噪预测

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-stanchion/retake/outputs/coupled.mp4) · [碰撞放大](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-stanchion/retake/outputs/detail-slow.mp4) · [制作与验收](research/2026-12-22-stanchion/retake/README.md)

两轮八条 H3。换机复跑与首轮联合版完全一致，车顶控制出现同向的亚像素响应。联合返工的旧伤可靠配准为 4/7，未达到 5/7。支持划线逐帧对照，保留四秒。

## 四秒碰撞首轮 · 分开检验车门旧伤和车顶压溃

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-stanchion/first/outputs/comparison.mp4) · [碰撞放大](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-stanchion/first/outputs/detail-slow.mp4) · [制作与验收](research/2026-12-22-stanchion/first/README.md)

同种子四路 H3，分开修改左门与车顶的模型内部特征。提供原速、四倍慢放、同帧切换及局部位移检查。旧伤和落顶未通过联合验收，继续仅验证四秒。

## 《双索》Prism · 四秒分层虚拟拍摄

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-prism/outputs/comparison.mp4) · [制作与验收](research/2026-12-22-prism/README.md)

四组 H3 同镜头对照。加入二维互动光、分层反射、三维受力和旧伤参照。保留对照与慢放，尚未扩片。

## 高端电影质感视频生成方案与流程图

[20 页方案 PDF](docs/virtual-production/workflow.pdf) · [单页技术总图 PDF](docs/virtual-production/architecture.pdf) · [高清 PNG](docs/virtual-production/workflow.png) · [矢量 SVG](docs/virtual-production/architecture.svg) · [方案与源码](docs/virtual-production/README.md) · [交互演示下载](https://raw.githubusercontent.com/AAAAyano206/epic-scene-replication/main/docs/virtual-production/workflow.html)

**第 2 页总览**　从自然语言与实拍参考出发，沿二维表演、分层投影和三维动力学三条路线，读到受控生成、审片交付与 RSI 返工。实心点表示做过试验，菱形表示拟接入或待验证。

[![AI 虚拟制片全链路技术架构](docs/virtual-production/workflow.png)](docs/virtual-production/architecture.pdf)

第 3 页逐项评估东方影都五号棚的七个系统能否用二维技术逼近。第 4、6 页说明视差与分层，第 19 页给出车内拍窗外的四秒验证方案。

## 《双索》G12–G15 · 四代碰撞对照与自我否决

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-foundry/g15/reels/four.mp4) · [制作与验收](research/2026-12-22-foundry/g15/README.md)

两台服务器完成 8 条四秒样片。新程序能预测部分跟踪失效，后柱粘连、落顶压溃和旧伤仍未通过。保留 G10，不扩片。

## 《双索》G14 · 车体部件的注意力值向量控制

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-foundry/g14/outputs/values.mp4) · [制作与验收](research/2026-12-22-foundry/g14/README.md)

模型内部执行 33 次局部干预，后围改善 2.40 分，但左门旧伤的边缘偏差持续上升，已否决。

## 《双索》G13 · 离载旧伤与接地压溃

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-foundry/g13/outputs/yieldbody.mp4) · [制作与验收](research/2026-12-22-foundry/g13/README.md)

分开控制侧面永久伤和车顶受力，接地区有变化，仍看不清立柱屈曲。旧伤仅 2/7 次可靠，已否决。

## 《双索》G12 · 翻滚前的板件边界

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-foundry/g12/outputs/comparison.mp4) · [制作与验收](research/2026-12-22-foundry/g12/README.md)

第 31–38 帧的局部边缘强度增加约 17%，顶梁与后柱仍显粘连。旧伤观测不足，机器和盲审都未通过。

## 《双索》G11 · 四代同屏比较与车顶局部控制

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-foundry/g11/reels/four.mp4) · [制作与验收](research/2026-12-22-foundry/g11/README.md)

六次 H3 生成中，G10 的连续相位减少停顿。G11 新项落顶区差值与同种子复跑波动接近，未证实持续正向进化。四秒未通过，暂不扩片。

## 《双索》G10 · 四秒翻滚与滑行连续相位

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-foundry/g10/outputs/motion.mp4) · [制作与验收](research/2026-12-22-foundry/g10/README.md)

生成片近静止间隔从 8 降至 0，接触与轮组进入视觉复核。第 31–38 帧顶梁与后围仍像揉在一起，未扩片。

## 《双索》G9 · 从历史误差学习车身部件权重

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-foundry/g9/outputs/comparison.mp4) · [制作与验收](research/2026-12-22-foundry/g9/README.md)

局部失跟风险预测改善，影片后围恢复至 5/19 个有效区间，独立盲审无法分辨，两版都未通过。

## 《双索》G8 · H3 注意力层的部件跟踪

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-foundry/g8/outputs/comparison.mp4) · [制作与验收](research/2026-12-22-foundry/g8/README.md)

33 次层内校正确实生效，后围可跟踪区间从 5 段降到 4 段。独立盲审未分出优胜，四秒未通过。

## 《双索》RSI G7 · 从实测失效检索论文并生成部件约束

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-foundry/g7/outputs/comparison.mp4) · [制作与验收](research/2026-12-22-foundry/g7/README.md)

同一四秒的重新采样、旧版复现、同步局部慢放和程序变更均可复核。自动评估与匿名审片分别记录。

## 《双索》RSI G6 · 让去噪过程记住同一辆车

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-foundry/g6/outputs/comparison.mp4) · [制作与验收](research/2026-12-22-foundry/g6/README.md)

四秒同种子对照。记录车轮、后围、车顶和车门的分区记忆如何进入 H3 采样，附碰撞慢放与独立复核。

## 《双索》RSI G5 · 从落顶失败到生成接口改写

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-foundry/g5/outputs/comparison.mp4) · [制作与验收](research/2026-12-22-foundry/g5/README.md)

新增遮挡与观测可信度条件，交换显卡复跑。两代均未通过联合验收，保留四秒对照与碰撞慢放。

## 《双索》RSI G4 · 以三维目标改变视频生成条件

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-foundry/g4/outputs/comparison.mp4) · [制作与验收](research/2026-12-22-foundry/g4/README.md)

同一种子独立生成。四秒四路对照、落顶局部慢放和实际执行的位移表达式均可复核。

## 《双索》RSI G3 · 四秒碰撞递归改进复验

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-rsi/g3/outputs/overview.mp4) · [制作与验收](research/2026-12-22-rsi/g3/README.md)

四秒同刻对照含 Light、G1、G2、G3。三组配对完整保留。两代都未提升联合通过数，维持原制作基线，停止扩片。

## 《双索》RSI G2 · 移除共同首选后的独立对照

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-rsi/g2x/outputs/comparison.mp4) · [制作与验收](research/2026-12-22-rsi/g2x/README.md)

从候选中移除共同失败的首选，验证后备分支。只作诊断，不计入主检验。

## 《双索》RSI G2 · 子策略改了代码，首选没有改变

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-rsi/g2/outputs/comparison.mp4) · [制作与验收](research/2026-12-22-rsi/g2/README.md)

亮度扰动与新种子配对。四次独立 H3 输出形成两组逐字节相同的影片，父子均未通过。

## 《双索》RSI G1 · 三路控制与新种子复验

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-rsi/g1/outputs/screen.mp4) · [制作与验收](research/2026-12-22-rsi/g1/README.md)

父版、后围、载荷、旧伤同刻对照。载荷版初筛的落顶残差降低，独立盲审未见可确认的压溃。未放行长片。

## 《双索》RSI G0 · 先检查审片能否发现已知穿帮

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-rsi/g0/outputs/semantic-calibration.mp4) · [制作与验收](research/2026-12-22-rsi/g0/README.md)

六条历史片和八条故障或对照副本，独立视觉复核找出三条重复车尾。没有新生成，没有放行长片。评分程序与模型复核分别记录。

## 《双索》Keelson · 身份、接地和车损历史分开控制

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-keelson/outputs/final.mp4) · [制作与验收](research/2026-12-22-keelson/README.md)

同一四秒镜头在两张 RTX 5090 上完成五轮生成与光流复核。第五轮保留 Light 的湿路和车漆质感，翻转时没有再多出一个车尾。首次落顶的压溃和车牌形状仍不可信，暂停扩片。[四倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-keelson/outputs/slow.mp4) · [Light 与后三轮对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-keelson/outputs/compare.mp4) · [120 Hz 结构回放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-keelson/outputs/structure-5x.mp4)

## 《双索》Negative · 去掉整车渲染覆盖后，翻滚还在吗？

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-negative/outputs/final.mp4) · [制作与验收](research/2026-12-22-negative/README.md)

**仅四秒，未通过联合验收。** 撤掉整车渲染覆盖，重新用 C3 首尾图和 Cosmos 动作引导生成。Light 的车漆和湿路恢复了层次，局部返工压低了蓝紫色反光。倒扣后的车损仍在变。Firm 的轮廓更接近目标，却出现了两个车尾。[四倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-negative/outputs/slow.mp4) · [引导强度对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-negative/outputs/compare.mp4) · [上轮逐层排查](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-negative/outputs/layers.mp4)

## 《双索》Bearing · 压溃反馈、倒扣支撑与摄影动态

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-bearing/outputs/final.mp4) · [制作与验收](research/2026-12-22-bearing/README.md)

四秒连续镜头，未通过联合验收。车顶第 199 帧的离地间隙从 89.44 毫米降到 3.48 毫米。侧挤后逐帧检查了 399 帧，左门受检顶点没有再变形。第 218 帧的局部突变由 96.80 降至 19.69 毫米，尾段仍在滑行。[原速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-bearing/outputs/final.mp4) · [四倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-bearing/outputs/slow.mp4) · [原生结构五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-bearing/outputs/feedback.mp4)

## 《双索》Axle · 车轮、接触与摄影对照

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-axle/outputs/compare.mp4) · [制作与验收](research/2026-12-22-axle/README.md)

六条 Cosmos 深度试验和三条 H3 生成片，共用同一段四秒动作。物理帧 181开始压顶。结构底片的左门在首次受损后保持固定，生成画面的四轮、车损和钢索还没通过联合验收。[原速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-axle/outputs/trim.mp4) · [碰撞慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-axle/outputs/slow.mp4) · [部件对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-axle/outputs/parts.mp4)

## 《双索》Cosmos 3 四秒碰撞对照

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-cosmos/outputs/compare.mp4) · [制作与验收](research/2026-12-22-cosmos/README.md)

[逐条播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-cosmos/outputs/singles.mp4) · [碰撞局部五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-cosmos/outputs/detail-5x.mp4)　四张 RTX 5090 对同一镜头分别做深度、分割与边缘引导。深度最接近警车轮廓，边缘的街景层次更自然。路墩、轮胎与车身结构仍有穿帮，三条都未通过，未扩片。

## 《双索》四秒碰撞整合试验

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/outputs/anchor.mp4) · [制作与验收](research/2026-12-21-silverprint/README.md)

[物理慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/ground/slow.mp4) · [同刻四宫格](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/outputs/final.mp4) · [接地复算](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/landing/compare.mp4)。侧挤、绊轮、翻滚和倒扣滑行使用同一个物理时钟。十条生成试验和独立审片均保留。未达实拍门槛，不扩片。

## 《双索》倒扣后的离地间隙

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/landing/compare.mp4) · [制作与验收](research/2026-12-21-silverprint/README.md)

[首尾来源对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/outputs/ends.mp4) · [120 帧复算](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/landing/settle-120.mp4)。2.35 秒时最低点离地从 70.4 降到 4.0 毫米，车顶支撑、阴影和火花仍需联合验收。

## 《双索》实拍参考与四秒碰撞对照

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/outputs/compare.mp4) · [制作与验收](research/2026-12-21-silverprint/README.md)

[外观对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/outputs/ab.mp4) · [轮胎与路墩](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/suspension/diagnostic.mp4)。同一段无切镜翻滚，固定物理时钟，比对实拍分区测光、稀疏摄影姿态与连续物理引导。四秒未过，不扩片。

## 《双索》四秒实拍姿态对照

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/outputs/contact.mp4) · [制作与验收](research/2026-12-21-silverprint/README.md)

[原速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/outputs/dense.mp4) · [0.4 倍速物理回放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/outputs/slow.mp4)。移除中间姿态替换后，街景最大亮度跳变从 40.79 降至 4.73。外观未通过。

## 《双索》轮胎、路墩与快门实测

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/suspension/diagnostic.mp4) · [制作与验收](research/2026-12-21-silverprint/README.md)

[120 帧物理版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/suspension/coupled-120.mp4) · [曝光对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/optics/outputs/compare.mp4)。右轮推动分段路墩，反力同时回到车体与悬架。单加运动曝光没有解决三维感。四秒未过。

**产品目标**　[自然语言需求与实拍参考](docs/production-plan/reference-input.md) → 团队负责从读片到审片返工的全部制作 → 可直接观看、具有电影级实拍质感的大场面视频。当前《双索》先验证四秒关键碰撞。

## 《双索》四秒侧撞与局部车损

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-ratchet/outputs/ratchet.mp4) · [制作与验收](research/2026-12-21-ratchet/README.md)

[车损近看](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-ratchet/outputs/damage.mp4) · [同步对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-ratchet/outputs/compare.mp4) · [120 帧物理版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-ratchet/rigid/locked-120.mp4) · [轨迹与接触](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-ratchet/track/track-overlay.mp4)。记录左侧塑性损伤、车顶接地与玻璃碎裂的不同时间。四秒未过，不扩片。

## 《双索》四秒碰撞实测

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-fourway/outputs/compare.mp4) · [制作与验收](research/2026-12-21-fourway/README.md)

同一个动作比较 [A 着色引导](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-fourway/outputs/a.mp4)、[B 灰模加首帧](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-fourway/outputs/b.mp4)、[C 写实首帧](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-fourway/outputs/c.mp4)、[D 街景合成](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-fourway/outputs/d.mp4)，[推荐样片 C3](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-fourway/outputs/c3.mp4) · [补测对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-fourway/outputs/retakes.mp4)。四秒联合验收未过，未扩片。

## 《双索 · 河口》同车型车身版

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-rivet/outputs/taurus.mp4) · [制作与验收](research/2026-12-21-rivet/taurus/README.md)

五分钟，警车外板、承力构件与轮组来自同一份 2001 Ford Taurus 数据。[原生 120 帧全片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-rivet/outputs/taurus-120.mp4) · [五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-rivet/outputs/taurus-slow.mp4) · [前后对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-rivet/outputs/taurus-compare.mp4)。实拍验收未通过。局部实测街景来自 The Málaga Urban Dataset，CC BY 4.0，署名和改动见报告。

## 《双索 · 河口》五分钟全片重拍

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-rivet/outputs/rivet.mp4) · [制作与验收](research/2026-12-21-rivet/README.md)

全片 36,000 个原生时刻，04:28.042 起为连续翻滚长镜头。[120 帧完整版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-rivet/outputs/rivet-120.mp4) · [五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-rivet/outputs/slow.mp4) · [碰撞母片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-rivet/outputs/impact-120.mp4)。实拍验收未通过。街区局部使用 The Málaga Urban Dataset，CC BY 4.0，署名与改动见报告。

## 《双索·东口》五分钟追逐研究版

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-braid/outputs/braid.mp4) · [制作与验收](research/2026-12-21-braid/README.md)

正片 5 分钟，04:28.042 起为连续碰撞。主镜与俯视共用修正后的钢索。[五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-braid/outputs/h3-slow.mp4) · [双机位](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-braid/outputs/sync.mp4) · [120 帧母片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-braid/outputs/h3-120.mp4)。实拍验收未通过。City of Helsinki Helsinki 3D+ 2017 CC BY 4.0。

## 《双索·放行》H3 碰撞全段重绘研究版

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/h3.mp4) · [制作与验收](research/2026-12-21-parallax/README.md)

完整故事 63.33 秒，碰撞 5.75 秒连续重绘，实拍验收未通过。[五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/h3-slow.mp4) · [120 帧母片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/h3-120.mp4) · [双机位同步](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/sync.mp4) · [高位核查](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/high.mp4) · [D 版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/parallax.mp4)。城市投影改编自 City of Helsinki，Helsinki 3D+ 2017（CC BY 4.0）。

## 《双索·放行》物理条件重绘实验

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/parallax.mp4) · [制作与验收](research/2026-12-21-parallax/README.md)

将 690 帧物理引导、深度和轮廓条件送入视频模型，公开模型原始输出与接触复核。城市投影改编自 City of Helsinki，Helsinki 3D+ 2017（CC BY 4.0）。[主镜五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/slow.mp4) · [侧机位](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/side.mp4) · [轻量版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/screen.mp4)。

## 《双索·放行》影像融合实验

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-emulsion/outputs/emulsion.mp4) · [制作与验收](research/2026-12-21-emulsion/README.md)

在同一条 120 帧碰撞轨迹上复核车体材质、车窗破坏、车顶和街景。[主镜五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-emulsion/outputs/slow.mp4) · [侧机位](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-emulsion/outputs/side.mp4) · [轻量版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-emulsion/outputs/screen.mp4)。

## 《双索·放行》惯性版研究样片

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-recoil/outputs/recoil.mp4) · [制作与验收](research/2026-12-21-recoil/README.md)

金库侧撞、警车翻覆、压顶和滑停在一个连续镜头里完成。保留跨镜头观感差异的审片记录。[五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-recoil/outputs/slow.mp4) · [轻量版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-recoil/outputs/screen.mp4) · [分镜与台词](https://github.com/AAAAyano206/epic-scene-replication/blob/main/research/2026-12-21-recoil/timeline.md)。

## 《双索·放行》连续镜头版

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-tandem/outputs/tandem.mp4) · [制作与验收](research/2026-12-21-tandem/README.md)

重拍金库碰撞和桥上同步松索。两段分别使用一条连续素材，残余问题见审片记录。[轻量版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-tandem/outputs/screen.mp4) · [分镜与台词](https://github.com/AAAAyano206/epic-scene-replication/blob/main/research/2026-12-21-tandem/timeline.md)。

## 《双索·放行》

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-deadline/outputs/passage.mp4) · [制作与验收](research/2026-12-21-deadline/README.md)

警察要查一辆货车。两台皮卡拖着金库出现，他接到另一条命令。[轻量版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-deadline/outputs/screen.mp4) · [分镜与台词](https://github.com/AAAAyano206/epic-scene-replication/blob/main/research/2026-12-21-deadline/timeline.md)。

## 《双索·中间那条路》Crosshaul 分镜重拍

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-crosshaul-recut/outputs/crosshaul-recut.mp4) · [制作与验收](research/2026-12-21-crosshaul-recut/README.md)

按照金库戏拆解稿重拍城市追逐。双车先过，后面的金库能否过去？[轻量版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-crosshaul-recut/outputs/screen.mp4) · [剪辑表](https://github.com/AAAAyano206/epic-scene-replication/blob/main/research/2026-12-21-crosshaul-recut/edit/cut.tsv)。

## 《双索·留一条路》路沿翻滚版

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-foundry/outputs/foundry.mp4) · [制作与验收](research/2026-12-21-foundry/README.md)

重拍 04:26–04:46。第二次撞击从路沿跟到倒扣停稳。[五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-foundry/outputs/chase-slow.mp4) · [原生 120 帧](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-foundry/outputs/chase-120.mp4) · [全程不切镜](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-foundry/outputs/impact-master.mp4) · [路沿慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-foundry/outputs/curbside-slow.mp4) · [固定远景](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-foundry/outputs/longview.mp4)。写实度未通过验收。

## 《双索·留一条路》锻造版

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-forge/outputs/forge.mp4) · [制作与验收](research/2026-12-18-forge/README.md)

重拍正片 04:26–04:46，修正钢索穿车。[五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-forge/outputs/impact-slow.mp4) · [原生 120 帧](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-forge/outputs/impact-120.mp4) · [同刻对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-forge/outputs/comparison.mp4) · [固定远景](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-forge/outputs/longview.mp4) · [路沿机位](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-forge/outputs/curbside.mp4)。写实度未通过验收。

## 《双索·留一条路》雨街修订版

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-grit/outputs/grit.mp4) · [制作与验收](research/2026-12-18-grit/README.md)

正片 04:26–04:46 重拍。[五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-grit/outputs/impact-slow.mp4) · [原生 120 帧](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-grit/outputs/impact-120.mp4) · [同刻对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-grit/outputs/comparison.mp4) · [固定远景](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-grit/outputs/longview.mp4)。车辆写实度仍未通过验收。

## 《双索·留一条路》五分钟近机位修订版

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-slipway/outputs/slipway.mp4) · [制作与验收](research/2026-12-18-slipway/README.md)

正片 04:26–04:46 重拍。[碰撞五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-slipway/outputs/impact-slow.mp4) · [原生 120 帧](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-slipway/outputs/impact-120.mp4) · [固定全景看两车落地](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-slipway/outputs/longview.mp4) · [机位对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-slipway/outputs/camera-test.mp4)。

## 《双索·留一条路》双撞机位对照

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-slipway/outputs/camera-test.mp4) · [制作与验收](research/2026-12-18-slipway/README.md)

上方是上一版，下方是重拍。检查两个库角撞点、飞散的街亭和第二台车的机舱。

## 《双索·留一条路》近机位碰撞试片（退回）

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-slipway/outputs/review.mp4) · [制作与验收](research/2026-12-18-slipway/README.md)

新钢索接触解、贴地摄影机和实测高斯层。前窗露出梁架，已退回重拍。

## 《双索·留一条路》五分钟放映版

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-harbor/outputs/harbor-print.mp4) · [制作与验收](research/2026-12-18-harbor/README.md)

正片 300 秒，04:26 至 04:39 为连续双撞。另看[碰撞慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-harbor/outputs/impact-hit.mp4) · [完整 65 秒慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-harbor/outputs/impact-slow.mp4) · [两次贴地机位](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-harbor/outputs/corners.mp4)。

## 《双索·留一条路》五分钟首剪

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-harbor/outputs/harbor-300.mp4) · [制作与验收](research/2026-12-18-harbor/README.md)

五分钟放映检查版。逐帧查到五处交接的混合曝光，退回修订。13 秒双撞连续镜保持锁定。

## 《双索·留一条路》检修道与贴地慢放

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-harbor/outputs/market.mp4) · [制作与验收](research/2026-12-18-harbor/README.md)

第四幕 50 秒，另有两次库角撞击的独立机位慢放和第一次被遮挡的失败机位。

## 《双索·留一条路》双撞与五处返工

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-harbor/outputs/impact-action.mp4) · [制作与验收](research/2026-12-18-harbor/README.md)

双撞保留 13 秒单机位。另存 120 帧原速、65 秒五倍慢放和五处同刻对照，修正警车轮组与钢索的间距。

## 《双索·留一条路》关闸与擦伤

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-harbor/outputs/customs.mp4) · [制作与验收](research/2026-12-18-harbor/README.md)

五分钟版第三幕。主门关闭，蓝车擦过护栏。附船坞路面与吊架前后对照、真实 DLSS 片尾航拍试片。

## 《双索·留一条路》桥下围堵

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-harbor/outputs/harbor-bridge.mp4) · [制作与验收](research/2026-12-18-harbor/README.md)

五分钟版第二幕 60 秒。桥下拦截另做四车连撞，保留主车过关到追车堵死路口的连续七秒。

## 《双索·留一条路》双撞长镜与连续弯道

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-harbor/outputs/harbor-64-lock.mp4) · [制作与验收](research/2026-12-18-harbor/README.md)

第一辆警车和第二辆警车从撞击到滑停都留在构图里。附完整 65 秒慢放、S 弯对照、重拍的长版首幕。

## 《双索·留一条路》复核落地与滑停

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-harbor/outputs/harbor-64-final.mp4) · [制作与验收](research/2026-12-18-harbor/README.md)

重拍第二车翻滚和出口俯拍，附 64 秒有声与静音、13 秒连续原速、65 秒逐曝光慢放和被楼角挡住的废片。第一车右侧出画继续返工。

## 《双索·留一条路》日夜街口与急弯重拍

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-harbor/outputs/bend.mp4) · [制作与验收](research/2026-12-18-harbor/README.md)

日夜同轨对照和急弯原速、慢放。保留黑块失败对照、45 秒开场初剪和第二辆警车落地出画的重拍记录。

## 《双索·留一条路》翻滚受力回查

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-harbor/outputs/near-hit.mp4) · [制作与验收](research/2026-12-18-harbor/README.md)

近机位失败样片与首幕生成素材归档。修正受损后空中制动，保留两撞时刻，重算至两车倒扣滑停。

## 《双索·留一条路》64 秒有声首剪

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-harbor/outputs/harbor-64.mp4) · [制作与验收](research/2026-12-18-harbor/README.md)

三种声线与无线电补录，重拍市场高位、路口拦截与贴地掠过。长镜连续 13 秒，含原速与独立静音版。

## 《双索·留一条路》连续双撞与滑停

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-harbor/outputs/harbor-action.mp4) · [制作与验收](research/2026-12-18-harbor/README.md)

路口对面一个连续机位。原速 13 秒，全段五倍慢放 65 秒，另附两次接触的 20 秒慢放。修复钢索穿入下车体代理和出口楼角遮挡。

## 《双索·留一条路》贴地掠过返工

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-harbor/outputs/west-review.mp4) · [制作与验收](research/2026-12-18-harbor/README.md)

同一条运动记录，镜头西移 5.1 米避开飞来的隔离栏。附原速、上下对照、驾驶席、轮胎与失败的金库素材。

## 《双索·留一条路》皮卡双撞后跟预演

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-harbor/outputs/hero.mp4) · [制作与验收](research/2026-12-18-harbor/README.md)

13 秒、312 帧、无剪切。保留第二次撞击受到遮挡的后跟机位，附实际碰撞时刻、重算资料与混音。

## 《双索·留一条路》旧机位五倍慢放

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-harbor/outputs/street-slow.mp4) · [制作与验收](research/2026-12-18-harbor/README.md)

216 个原生时间点，9 秒静音对照。岗亭遮挡被判退回，保留这一版供复查。

## 《双索·留一条路》补镜 · 驾驶舱与轮毂

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-harbor/takes/h087.mp4) · [制作与验收](research/2026-12-18-harbor/casting/README.md)

用后排固定视角核对左舵与收手动作。附 124 帧车内镜头、107 帧轮胎原片及轮圈局部调色对照。正片仍需跨镜连续性复核。

## 《双索·留一条路》第一批返工 · 湿路双机位

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-harbor/outputs/revised.mp4) · [制作与验收](research/2026-12-18-harbor/README.md)

已修正斑马线高度和阴影，加入橱窗遮檐。两机位各 96 个连续画格，次撞的接触点仍与摊架重叠，退回重排。附原皮卡的 Blender 4.5 适配版本。

## 《双索·留一条路》第一批 · 街道反射与双撞

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-harbor/outputs/three.mp4) · [制作与验收](research/2026-12-18-harbor/README.md)

三机位同一时钟，保留旧车型和接触时刻。新楼面参与湿地与车漆反射。店面重复与路标过亮退回。附双排皮卡装配检查、五分钟剪辑台本与先期声音。

## 《双索·留一条路》第一批 · 街角新机位

[直接播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-harbor/atlas/coverage.mp4) · [制作与验收](research/2026-12-18-harbor/atlas/README.md)

原双撞时间线，新增独立的四秒街角检查片。近地引导使建筑可投影面积从 57.03% 增至 98.81%，首层仍有缺口。检查片为自制几何，不含受限生成画面，未通过实拍验收。

## 《双索》制作方案 · 2026 年 12 月 18 日

[16 页 PDF](docs/production-plan/production-plan.pdf) · [可编辑方案](docs/production-plan/README.md) · [总流程图](docs/production-plan/workflow.svg) · [终弯调度图](docs/production-plan/junction.svg)

保留 Crosshaul 的湿路、车漆和街铺层次，沿用 Switchyard 的双机位动作检查。方案含世界模型实测取舍、64 秒新台本与 13 秒连续双撞调度。新台本尚未拍摄。

## 《双索》四秒双撞接入 Atlas

[原版双机位](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-atlas/outputs/sync.mp4) · [建筑遮罩](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-atlas/outputs/coverage.mp4) · [实验报告](research/2026-12-18-atlas/README.md)

51 至 55 秒沿用原车、原声和碰撞。连续视角让玻璃转角更丰富，三维高斯重建在首撞出现灰团，低机位未通过。共用 6,440 赠送积分，折合 6.44 美元。含 Atlas 输出的样片仅限本地研究。

## 金库追逐的导演拆解

[导演分析](research/2026-12-18-vault-study/README.md) · [28 场反向剧本](research/2026-12-18-vault-study/script.md) · [496 条逐镜分镜](research/2026-12-18-vault-study/timeline.md) · [CSV 剪辑表](research/2026-12-18-vault-study/shots.csv)

按用户提供的 11 分 10 秒解说剪辑逐镜回看。原片和带画面的分镜册仅限本地，64 处边界建议复核。本轮未制作新片。

## 观看《双索·十字封锁》

**[64 秒完整成片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-switchyard/outputs/switchyard.mp4)**　[流畅版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-switchyard/outputs/screen.mp4)　[五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-switchyard/outputs/crash.mp4)　[15 秒近看](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-switchyard/outputs/detail.mp4)　[低机位原速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-switchyard/outputs/witness.mp4)　[全程不切镜](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-switchyard/outputs/master.mp4)

金车和蓝车穿过三个弯。先在侧街交叉口甩开四辆警车，最后一弯，金库在 **0.89 秒**内直接撞中两辆警车。两车翻覆和脱围没有切开。车身采用降阶结构模型，部分路障被车头长时间推行，街景材质仍显人工。真人实拍感未通过。[过程与复核](research/2026-12-17-switchyard/README.md) · [导演台本](research/2026-12-17-switchyard/direction.md) · [素材许可](research/2026-12-17-switchyard/vehicles/ATTRIBUTION.md)

## 观看《双索·破阵》

**[64 秒完整剪辑](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-breakline/outputs/breakline.mp4)**　·　[较小的在线播放版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-breakline/outputs/screen.mp4)　·　[连续长镜](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-breakline/outputs/master.mp4)　·　[两次碰撞五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-breakline/outputs/crash.mp4)　·　[制作和复核记录](research/2026-12-17-breakline/README.md)

从 00:48 开始看双车分绕、撞穿岗亭、金库横扫和警车侧翻。末车追尾后压上坡沿翻覆。两次翻车有不同成因，尚未实现一次横甩连续扫翻两车。含 Ddiaz Design 的 G63 改编模型，按 [CC BY-NC-SA 4.0](research/2026-12-17-breakline/vehicles/ATTRIBUTION.md) 非商业分享。

## 观看《双索》连续长镜

**[64 秒完整影片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-twinspan/outputs/twinspan.mp4)**　·　[小文件版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-twinspan/outputs/screen.mp4)　·　[横甩俯拍](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-twinspan/outputs/sweep.mp4)　·　[拦截车近景](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-twinspan/outputs/corner.mp4)　·　[首撞侧拍](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-twinspan/outputs/detail.mp4)　·　[复拍与审片](research/2026-12-17-twinspan/README.md)

两辆越野车、两根钢索、一座金库和十辆警车共用一个三维场景。第 52.72 秒金库从侧面扫中拦截车，第 59.92 秒回摆时另一辆警车撞上库门。整段不中断，另附三个机位的五倍慢放。动作连续性通过本轮复核，实拍质感未通过。含 Ddiaz Design 的 G63 改编模型，按 [CC BY-NC-SA 4.0](research/2026-12-17-twinspan/vehicles/ATTRIBUTION.md) 非商业分享。

## 观看《双索》

**[《双索》完整版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-crosshaul/outputs/crosshaul.mp4)**　·　[小文件播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-crosshaul/outputs/screen.mp4)　·　[导演剪辑表](research/2026-12-17-crosshaul/timeline.md)　·　[拍摄记录与退回镜头](research/2026-12-17-crosshaul/README.md)

黄蓝两台皮卡用两根钢索拖着一座银行金库穿过雨后城区。追兵从身后逼近，前方的警车开始封路。全片 64.00 秒，25 个镜头，画面与混音为本次原创制作。没有使用电影原画、对白或配乐，也没有测算与电影的相似百分比。

## 观看《越线之前》

**[《越线之前》完整版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-runaway/outputs/before-the-line.mp4)**　·　[小文件播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-runaway/outputs/screen.mp4)　·　[导演剪辑表](research/2026-12-17-runaway/timeline.md)　·　[拍摄记录与退回镜头](research/2026-12-17-runaway/README.md)

一只电缆盘从货车上滚落，坡底的接驳车即将驶进它的路径。红色轿跑只有几秒钟让司机注意到危险。全片 30.00 秒，16 个镜头，画面与混音为本次原创制作。没有使用电影原画、对白或配乐，也没有测算与电影的相似百分比。

## 观看《第二轨》

**[16 版 · 五分钟完整追逐](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-slipstream/outputs/slipstream-screen.mp4)**　·　[低带宽版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-slipstream/outputs/slipstream-watch.mp4)　·　[碰撞原速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-slipstream/outputs/action.mp4)　·　[五分之一速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-slipstream/outputs/slow.mp4)　·　[驾驶舱慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-slipstream/outputs/response.mp4)　·　[玻璃落地](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-slipstream/outputs/grains.mp4)　·　[两岸远景](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-slipstream/outputs/estuary.mp4)　·　[上旧下新](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-slipstream/outputs/compare.mp4)

03:11.750–03:29.667 是同一条连续主镜，保持 2,150 个原生时刻。更新车门与顶板折痕、翻转时的肩颈响应、侧窗二次碎裂和两岸街景。驾驶员握姿与背景拱窗仍显得不够真实。黑车使用混合车架，缺少同款实车结构标定。[原生 120 帧底片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-slipstream/screen/native.mp4) · [台本](research/2026-12-17-slipstream/timeline.md) · [导演复审](research/2026-12-17-slipstream/director/review.md) · [实拍街面训练](research/2026-12-17-slipstream/street/README.md) · [实验与母版](research/2026-12-17-slipstream/README.md)

**[15 版 · 五分钟完整追逐](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-keel/outputs/keel-screen.mp4)**　·　[流畅版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-keel/outputs/keel-watch.mp4)　·　[碰撞原速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-keel/outputs/action.mp4)　·　[五分之一速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-keel/outputs/slow.mp4)　·　[上版与本版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-keel/outputs/compare.mp4)

从 **03:11.750** 看完整长镜头。黑车侧挤，黄车从岔口脱身，黑车爬墩后先触地的是右侧，接着顶角着地，滑停时车顶仍留着折痕。五分之一速版的 **00:53.875** 是顶角触地。另有同一时钟的[全景](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-keel/outputs/estuary.mp4)、[车架剖视](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-keel/outputs/frame.mp4)、[坐姿与转向](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-keel/outputs/seat.mp4)、[侧窗](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-keel/outputs/window.mp4)、[轮胎](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-keel/outputs/tyre.mp4)和[另一机位](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-keel/outputs/detail.mp4)。

[制作与审片](research/2026-12-16-keel/README.md)　·　[导演台本](research/2026-12-16-keel/director/design.md)　·　[141 段分镜](research/2026-12-16-keel/timeline.md)　·　[护栏返工](research/2026-12-16-keel/evidence/rails.jpg)　·　[120 帧底片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-keel/screen/native.mp4)


**[14 版 · 五分钟完整追逐](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-breakwater/outputs/breakwater-screen.mp4)**　·　[流畅版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-breakwater/outputs/breakwater-watch.mp4)　·　[碰撞原速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-breakwater/outputs/action.mp4)　·　[五分之一速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-breakwater/outputs/slow.mp4)　·　[车窗破裂](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-breakwater/outputs/window.mp4)　·　[轮胎上坡](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-breakwater/outputs/tyre.mp4)　·　[另一机位](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-breakwater/outputs/detail.mp4)

从 **03:11.750** 看黑车右前角如何碰到黄车。摄影机升高，黄车走右岔，黑车上了左侧坡鼻。右侧先落地，车身继续滚到车顶，滑过桥缝停下。全段没有切镜，保留每秒 120 次原生采样的[底片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-breakwater/screen/native.mp4)。[同刻返工对照](research/2026-12-16-breakwater/evidence/sill.jpg) · [分镜台本](research/2026-12-16-breakwater/timeline.md) · [制作与复审](research/2026-12-16-breakwater/README.md)


**[13 版 · 五分钟完整追逐](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-runout/outputs/runout-screen.mp4)**　·　[流畅版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-runout/outputs/runout-watch.mp4)　·　[碰撞原速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-runout/outputs/action.mp4)　·　[五分之一速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-runout/outputs/slow.mp4)　·　[轮胎与着地点近看](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-runout/outputs/detail.mp4)　·　[上旧下新](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-runout/outputs/compare.mp4)

从 **03:11.75** 开始看。黄车从右支路脱身，白条黑车偏左爬上坡鼻，翻到车顶后滑停。同一机位走完 **17.92 秒**。第二机位可单独看前轮和车顶如何落地。[分镜台本](research/2026-12-16-runout/timeline.md) · [制作与审片](research/2026-12-16-runout/README.md)


**[12 版 · 五分钟完整追逐](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-apex/outputs/apex-screen.mp4)**　·　[流畅版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-apex/outputs/apex-watch.mp4)　·　[港桥追逐 35 秒](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-apex/outputs/reel.mp4)　·　[原生 96 帧四分之一速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-apex/outputs/quarter.mp4)　·　[双机位同步慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-apex/outputs/pair.mp4)　·　[上旧下新](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-apex/outputs/compare.mp4)

从 **03:02.75** 看黄车右侧的余地。**03:11.75** 开始白条车从左后追近，抵住黄车左后轮拱，黄车贴近实线后回正。双机位共享 632 个求解时刻。爬墩和翻滚保留 24 帧底片。[原速动作](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-apex/outputs/action.mp4) · [含插值的完整慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-apex/outputs/whole-slow.mp4) · [全片台本](research/2026-12-16-apex/timeline.md) · [制作和审片记录](research/2026-12-16-apex/README.md)

**[11.1 版 · 五分钟完整追逐](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-velocity/outputs/velocity-screen.mp4)**　·　[流畅版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-velocity/outputs/velocity-watch.mp4)　·　[一分钟看摄影变化](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-velocity/outputs/reel.mp4)　·　[上旧下新同步对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-velocity/outputs/compare.mp4)　·　[碰撞原速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-velocity/outputs/action.mp4)　·　[四分之一速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-velocity/slow/collision-quarter.mp4)

先看 **01:30**，红车从远处驶来，擦过水边的镜头，留下卷起的纸片。**02:05** 蓝车从桥下掠过，**03:37** 两车缩小到港池和吊机之间。**03:11.75** 开始的碰撞保留连续动作。慢放由每秒 24 帧的底片插值。[完整台本](research/2026-12-16-velocity/timeline.md) · [导演复查及技术记录](research/2026-12-16-velocity/README.md)

**[10.2 版 · 五分钟完整追逐](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-contact/outputs/guard-screen.mp4)**　·　[流畅版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-contact/outputs/guard-watch.mp4)　·　[碰撞原速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-contact/outputs/final-action.mp4)　·　[逐帧半速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-contact/outputs/final-half.mp4)　·　[9.4 和 10.2 同刻对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-contact/outputs/final-compare.mp4)

从 **03:09** 看蓝车抢先冲出，白条车撞到黄车左后，黄车挣脱，白条车爬上黄墩侧翻。**03:12.75** 能看到两车首次接触。红车靠岸时后窗百叶始终可见，尾翼挡住了玻璃下缘。[全片 121 镜与对白](research/2026-12-16-contact/guard-timeline.md) · [导演复核、返工与失败样例](research/2026-12-16-contact/README.md)

**[9.4 版 · 五分钟完整追逐](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-structure/outputs/film-screen.mp4)**　·　[流畅版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-structure/outputs/film-watch.mp4)　·　[蓝车掠过至翻滚 · 原速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-structure/outputs/impact-sound.mp4)　·　[逐帧半速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-structure/outputs/collision-half.mp4)　·　[01:00 同画幅半速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-structure/outputs/paint-half.mp4)　·　[01:00 白条车光影](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-structure/outputs/lighting.mp4)　·　[碰撞接点新旧对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-structure/outputs/junction.mp4)　·　[导演台本与返工证据](research/2026-12-16-structure/README.md)

先看 **01:00** 的机盖与路面灯影，再看 **03:18** 蓝车掠过后，白条车怎样撞上黄墩。七个角色已重录，道口、剐蹭和翻滚三处音效已重新混音。整片仍有黑黄首触不可见、碎片出处与停车时镜壳角度不一致等问题。

**[第八版 · 五分钟完整影片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-impact/outputs/watch.mp4)**　·　[高清播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-impact/outputs/impact-screen.mp4)　·　[动作原速 · 43 秒](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-impact/outputs/action.mp4)　·　[逐帧半速 · 86 秒](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-impact/outputs/half.mp4)　·　[新旧版同帧对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-impact/outputs/compare.mp4)　·　[导演审片与返工记录](research/2026-12-16-impact/README.md)

先看 **03:20** 的翻滚。前轮碰墩、车身侧落和车顶着地共用一条连续的 226 帧素材。可在半速版检查受力与碎片，玻璃破坏和跨镜车损仍有误差。

**[第七版 · 五分钟复剪](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-rail/outputs/watch.mp4)**　·　[一分钟重点片段](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-rail/outputs/revision-minute.mp4)　·　[高清播放版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-rail/outputs/revision-screen.mp4)

原创虚构短片，采用人工智能生成画面与声音，可直接播放或下载。当前为研究剪辑，车损延续和翻滚受力仍未达到实拍标准。

**[五分钟完整影片 · 第六版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-pickup/outputs/pickup-screen.mp4)**　·　[十一处同帧对照 · 88 秒](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-directors-cut/outputs/eleven-cuts.mp4)

原创虚构追逐短片，采用人工智能生成画面与声音。当前为研究剪辑，动作和连续性仍在返修。点击上方链接可在浏览器播放或下载，无需克隆项目。

**产品目标是一段提示词（prompt）进来，一条可播放的视频出去。** 分镜、车辆和场地选择、生成、声音、剪辑、审片和返工由内部完成。用户也可以只提一句修改意见，系统沿用上一版已有素材和约束。

目标是制作经得起电影镜头对照的大场面。先做多车追逐，检验车辆和场景的真实感、动作之间的因果关系、摄影机表现，再验证导演能否局部修改动作并换场景复用。以[《源起》里的四条视频](docs/06-技术资料与论文.md#参考视频)为目标参考。

[技术讨论](docs/00-源起.md)　·　[研究总纲](docs/01-研究总纲.md)　·　[进展账本](PROJECT_PROGRESS.md)　·　[实验索引](research/README.md)

## 当前进展

**2026-12-22**　[新成员入门与技术路线](docs/02-技术路线.md)用《双索》的同刻对照解释当前方案。连续物理引导改善了动作，四秒实拍验收仍未通过。[最近一轮实验](research/2026-12-21-silverprint/README.md)

**2026-12-17**　[双索·破阵](research/2026-12-17-breakline/README.md)增加可碰撞街边设施、警车结构形变、航拍与 120 Hz 碰撞复拍。修正坡板擦边起跳，保留两条未通过样片。实拍质感未通过，跨模板待验证。

**2026-12-17**　[双索连续长镜](research/2026-12-17-twinspan/README.md)完成 240 Hz 统一求解和 120 Hz 分机位复拍。保留八次碰撞接触，重拍左右轮反转、路口和末撞出画问题。跨模板待验证。

**2026-12-17**　[城市追逐短片《双索》](research/2026-12-17-crosshaul/README.md)从文字生成首帧，复查方向、轴向与座位，再生成动态画面。新增 35 张首帧、28 段原始视频、成片与分轨。跨模板待验证。

**2026-12-17**　[港区新短片《越线之前》](research/2026-12-17-runaway/README.md)从文字生成首帧，复查方向、轴向与座位，再生成动态画面。新增 25 张首帧、19 段原始视频、成片与分轨。跨模板待验证。

**2026-12-17**　[《第二轨》16 版](research/2026-12-17-slipstream/README.md)完成三次连续出样，保留前两遍退回底片。两段实拍街面使用 288 张照片训练、32 张留出，新增 309,346 个三维高斯。正片更新 430 格。五分之一速逐帧解码与原生底片完全相同。动作连续性通过，真人实拍质感未通过。

**2026-12-16**　[《第二轨》15 版](research/2026-12-16-keel/README.md)在同一条港桥动作里接入白车身承载构件、受约束驾驶员、钢化玻璃颗粒与赫尔辛基航测街区。第六次出样修正灯和保险杠穿栏。五分钟正片更新 430 格，其他 6,770 格保留。动作连续，真人实拍质感尚未通过。跨模板待验证。

**2026-12-16**　[《第二轨》14 版](research/2026-12-16-breakwater/README.md)接入双向耦合车架和四块可分离侧窗，重建港桥两岸，修正脚踏板穿轮和脱落件穿坡。全片保留 6,770 格，改拍 430 格。复审仍能辨认规则碎块和偏直的门框，实拍质感未通过。港区使用合成多视图，跨模板待验证。

**2026-12-16**　[《第二轨》13 版](research/2026-12-16-runout/README.md)将侧挤到倒扣滑停改为一个连续镜头。2,150 个时刻单独渲染，正片每秒 24 帧，另有两条五分之一速回看。车身结构采用简化弹塑性模型，车顶和道路接触另做几何约束。尚未达到实拍验收，跨模板待验证。

**2026-12-16**　[《第二轨》12 版](research/2026-12-16-apex/README.md)把港桥侧挤改为每秒 96 次独立三维投影，第一次接触、短暂卸力、再触共用同一段运动和局部损伤轨迹。原速读作一次持续侧挤，双机位不能仅凭画面确认两次碰撞。翻滚仍缺整车结构求解。跨模板待验证。

**2026-12-16**　[《第二轨》11.1 版](research/2026-12-16-velocity/README.md)新增三处大远景、两种轮胎特写和掠镜后的尾流。追逐段连续同源画面的中位时长从 2.31 秒降至 1.73 秒，最后一处桥面反打已修正。四分之一速保留 430 个原始时刻，碎件来源与受力仍待核实。跨模板待验证。

**2026-12-16**　[《第二轨》10.2 版](research/2026-12-16-contact/README.md)把黄车的预警移到接触前 16 帧，按两次擦碰重混金属声。第 87 镜连续拍到逼近、接触、脱离。翻滚保留连续 226 帧。第 108 镜修掉了尾翼支座上一闪而过的黑痕。车底脱落的黑色碎件仍不能对应到原始安装点，俯拍仍有渲染感。跨模板待验证。

**2026-12-16　[第二轨 9.4 版](research/2026-12-16-structure/README.md)**　同一港口机位衔接 46 帧接近与 226 帧连续翻滚。附[121 镜来源和对白](research/2026-12-16-structure/timeline.md)、[车辆结构试验](research/2026-12-16-structure/solver/README.md)、[三维场景](research/2026-12-16-structure/scene/README.md)和[七人录音](research/2026-12-16-structure/sound/README.md)。实时动作和逐帧半速均已解码检查。跨模板待验证。

**2026-12-16　[第二轨第八版连续动作复剪](research/2026-12-16-impact/README.md)**　121 段，300 秒。道口、擦碰、挤压、侧翻、分流各留一条连续主镜，另跟踪桥面、码头的红车右门。附[五处逐镜审片](research/2026-12-16-impact/director/lock-review.md)和[动作声时点](research/2026-12-16-impact/sound/cues.tsv)。

**2026-12-16　[第二轨第七版复剪](research/2026-12-16-rail/README.md)**　132 个剪辑段、300 秒。道口、侧窗、分流和采访已返修。[逐镜表](research/2026-12-16-rail/timeline.md)涵盖全片，[独立初剪审片](research/2026-12-16-rail/director/feature-review.md)保留失败原因。

**2026-12-16 · 《第二轨》逐镜复盘**　[本机放映室](research/2026-12-16-directors-cut/index.html)　·　[十一处同帧对照](research/2026-12-16-directors-cut/outputs/eleven-cuts.mp4)　·　[放映台本](research/2026-12-16-directors-cut/screenplay.md)　·　[139 段分镜](research/2026-12-16-directors-cut/storyboard.md)　·　[生成原词](research/2026-12-16-directors-cut/prompts.md)　·　[复盘与新稿](research/2026-12-16-directors-cut/README.md)

第六版未通过动作与连续性验收。道口交会、隧道擦碰、挤车和错过出口都缺少关键画面。已将 7,200 帧对应到 83 份入剪文件，原始制作记录与另写的待拍稿分开。此次未重拍电影。跨模板待验证。

**2026-12-16 · 《第二轨》第六版**　[完整成片](research/2026-12-16-pickup/outputs/pickup-screen.mp4)　·　[三处新旧分屏](research/2026-12-16-pickup/outputs/picture-ab.mp4)　·　[同刻抽帧](research/2026-12-16-pickup/three-cuts.jpg)　·　[返修报告](research/2026-12-16-pickup/README.md)

按用户时间码重剪车外提箱、双车过桥和红车下穿。三个错误底片全部撤下，原声和五分钟片长不变。第五版漏检的三处以本次复查为准。跨模板待验证。

**2026-12-15 · 《第二轨》第五版**　[五分钟放映版](research/2026-12-15-recast/outputs/recast-screen.mp4)　·　[新旧对白对照](research/2026-12-15-recast/outputs/performance-ab.mp4)　·　[新旧画面分屏](research/2026-12-15-recast/outputs/picture-ab.mp4)　·　[碰撞原速与半速](research/2026-12-15-recast/outputs/impact-1x-05x.mp4)　·　[独立评测和返工](research/2026-12-15-recast/README.md)

更换七个角色的配音，重剪 53 个镜头。公开普通话语料校准的声纹评测显示，异人区分率从 73.52% 升至 98.39%，同人保持率从 98.51% 降至 84.98%。父亲急喊、车损和分路空间仍有问题。未做真人试映，不能推算观众满意率。跨模板待验证。

**2026-12-15 · 《第二轨》五分钟追逐第四版**　[完整放映版](research/2026-12-15-blackbox/outputs/second-track-screen.mp4)　·　[高清母版](research/2026-12-15-blackbox/outputs/second-track.mp4)　·　[碰撞原速与半速](research/2026-12-15-blackbox/outputs/impact-1x-05x.mp4)　·　[导演手记](research/2026-12-15-blackbox/director.md)　·　[实验报告](research/2026-12-15-blackbox/README.md)

父亲车祸时的录音与调查文件相互矛盾。女儿要抢在渡轮离港前送出原卡。全片 139 镜，新增参考图 22 张，补拍 17 条，15 条入剪 48.708 秒。未读剧本的审片模型读出了主线。桥上分流、车型细节和连续车损仍需检验。未做真人首映，跨模板待验证。

**2026-12-15 · 《潮汐线》第三版**　[五分钟放映版](research/2026-12-15-cockpit/outputs/tideline-iii-screen.mp4)　·　[新旧同刻对照](research/2026-12-15-cockpit/outputs/compare.mp4)　·　[隧道对白](research/2026-12-15-cockpit/outputs/tunnel.mp4)　·　[一句话六秒样片](research/2026-12-15-cockpit/outputs/prompt/7664586fa66ac321/film.mp4)　·　[报告](research/2026-12-15-cockpit/README.md)

按固定左舵设定补拍红、灰、黄、蓝四车，复查正面座舱和车外反打。5 条新素材进入 9 镜，另调 8 镜。全片时长、对白和车序不变。一句中文已通过脚本直接生成六秒驾驶样片，五分钟修片仍有代理参与。跨模板待验证。

**2026-12-15 · 《潮汐线》第二版动态试剪**　[五分钟放映版](research/2026-12-15-crossing/outputs/tideline-ii-screen.mp4)　·　[高清母版](research/2026-12-15-crossing/outputs/tideline-ii.mp4)　·　[14 秒新旧对照](research/2026-12-15-crossing/outputs/compare.mp4)　·　[36 秒分流](research/2026-12-15-crossing/outputs/passage.mp4)　·　[31 秒桥面](research/2026-12-15-crossing/outputs/bridge.mp4)

实际生成 16 条动态素材。其中 61.625 秒进入五分钟剪辑。01:04 白条黑车超过红车，01:10 黑车上匝道、红车走下层，01:13 白条继续追黄车。双灯车跟蓝车的右转过程仍有缺口。[102 镜剪辑表](research/2026-12-15-crossing/timeline.md)和[复核记录](research/2026-12-15-crossing/README.md)区分了新拍、重用与跟踪合成。跨模板待验证。

**2026-12-15 · 潮汐线第二稿**　[五分钟有声分镜](research/2026-12-15-continuity/board.html)　·　[剧情](research/2026-12-15-continuity/story.md)　·　[75 镜台本](research/2026-12-15-continuity/storyboard.md)　·　[导演阐述](research/2026-12-15-continuity/director.md)　·　[原版逐镜审计](research/2026-12-15-continuity/audit.md)

原版第 19 镜黑车已超过红车，第 21 镜未交代去向。撤回此前对故事连续性的肯定。第二稿让白条跟黄上外环，双灯跟蓝入货场，明确各自退出点。该轮完成六车状态检查和 57 句对白试读，后续补拍见上。详见[本轮报告](research/2026-12-15-continuity/README.md)。跨模板待验证。

**2026-12-15 · 潮汐线**　[五分钟正片](research/2026-12-15-redline/outputs/film.mp4)　·　[轻量版](research/2026-12-15-redline/outputs/film-screen.mp4)　·　[74 镜头时间线](research/2026-12-15-redline/shots/timeline.jpg)　·　[报告与返工证据](research/2026-12-15-redline/README.md)

三名车手必须在渡轮离港前送出一张记录卡。五种主力车型从拍卖厅追到港口，03:19 进入隔离墩撞击，03:55 转到桥面合围。全片 74 个不同源镜头、46 句中文对白，主版 7200 帧全部解码。跨机位车损、座舱细节和口型还有变化，未做全程结构仿真。跨模板待验证。

**2026-12-15 · 破浪**　[60 秒追逐正片](research/2026-12-15-breakwater/outputs/film.mp4)　·　[10 秒碰撞慢放](research/2026-12-15-breakwater/outputs/collision.mp4)　·　[前轮与结构同步慢放](research/2026-12-15-breakwater/outputs/telemetry.mp4)　·　[报告与返工证据](research/2026-12-15-breakwater/README.md)

29 个镜头。先看 37.67–42.67 秒的偏置追撞和翻滚，再看 46.54 秒的公交撞击。用视频生成保留湿路、车漆与玻璃细节，给黑车前轮单独重做轮辐。初剪中重复接触和碎片形变异常的画面已删。首次接触另做 96 Hz 双机位验证，翻滚与车流仍由生成镜头呈现。尚未达到连续实车结构破坏的证据要求，电影级写实未通过人工验收。跨模板待验证。

**2026-12-15 · 回潮**　[60 秒正片](research/2026-12-15-night-run/outputs/film.mp4)　·　[8 秒夜弯原速](research/2026-12-15-night-run/outputs/turn.mp4)　·　[32 秒四分之一速](research/2026-12-15-night-run/outputs/quarter.mp4)　·　[实测与返工](research/2026-12-15-night-run/README.md)

三车 27 个镜头。急刹、甩尾反打、追撞和侧撞的动作检查通过。轮组特写中，原速和慢放读到的停转、反转均为 0 次。车损、碎片和街区还没有达到电影实拍质感。跨模板待验证。

**2026-12-15 · 低机位侧跟**　[4 秒原速](research/2026-12-15-tracking/outputs/tracking.mp4)　·　[16 秒四分之一速](research/2026-12-15-tracking/outputs/quarter.mp4)　·　[悬挂行程](research/2026-12-15-tracking/shots/travel.jpg)　·　[报告与三维工程](research/2026-12-15-tracking/README.md)

**单车直路的车轮运动检查通过。** 7 张空闲显卡完成两轮 480 帧渲染，重做了车身竖纹。原速 240 帧和慢放 480 帧中的胎侧点与轮心字母均连续前转，过隆起时轮拱间隙先减小再恢复。使用半车动力学近似，未做实车标定。跨模板待验证。

**2026-12-15 · 车轮复核未通过**　[原速与四分之一速对照](research/2026-12-15-wheel-review/outputs/wheel-check.mp4)　·　[四条参考片时间码与连续原帧](research/2026-12-15-wheel-review/README.md)

撤回《雨港追逐》“运动通过”的判断。22.71–23.75 秒红车驶离，左后轮看起来随车壳滑动。这个镜头保留了连续原帧。整帧没有重复，仍可能出现轮子没有可信转动的情况。下一轮先验收侧跟镜头的轮速、接地和交付帧率下的观感。

**2026-12-15 · 雨港追逐**　[28 秒成片](research/2026-12-14-quayside/outputs/quayside.mp4)　·　[轻量版](research/2026-12-14-quayside/outputs/quayside-screen.mp4)　·　[事故连拍](research/2026-12-14-quayside/shots/chain-reaction.jpg)　·　[夜间弯道](research/2026-12-14-quayside/outputs/gallery-wide.mp4)　·　[研究与返工](research/2026-12-14-quayside/README.md)

**11 镜头，三次可见碰撞。** 14 张原创条件图、18 次 H3 生成，两次剪辑。补拍后视镜、两车避让和公交推撞，黑车翻覆后保持倒扣状态。双车追逐换到夜间弯道可用，连环碰撞跨场景仍待验证。车辆变形来自视频生成，未验证同一份可编辑街区与结构破坏仿真。

**2026-12-14 · RTX 5090 上的 DLSS 对照**　[15 秒 DLSS 版](research/2026-12-14-splat-dlss/outputs/dlss-quality.mp4)　·　[三路同刻放大](research/2026-12-14-splat-dlss/outputs/comparison.mp4)　·　[原生版](research/2026-12-14-splat-dlss/outputs/native.mp4)　·　[研究报告](research/2026-12-14-splat-dlss/README.md)

**可以接入，暂不默认开启。** 海港和高架下均重渲至 1920×960。修订高斯滤波后，八个超采样参考帧的平均峰值信噪比为原生 40.64 dB、Lanczos 39.79 dB、DLAA 36.81 dB、DLSS Quality 35.93 dB。DLSS 提交至同步完成中位数 1.73 毫秒，CPU 投影仍是主要耗时。当前优先保持原生输出，另保留可选模式。

**2026-12-14 · 直接用三维高斯拍车**　[15 秒双场景样片](research/2026-12-14-vehicle-splats/outputs/splat-reel.mp4)　·　[离线旋转三辆实车](research/2026-12-14-vehicle-splats/outputs/inspect.html)　·　[去车对照](research/2026-12-14-vehicle-splats/shots/removal.jpg)　·　[实验报告](research/2026-12-14-vehicle-splats/README.md)

**车辆与环境都能直接使用三维高斯泼溅（3D Gaussian Splatting，3DGS），电影级车损仍未通过。** 三台实拍扫描车共 165,280 个高斯。海港 7 秒分开编辑前景和街道，撞击时切换受损模型。高架下 8 秒用扫描车重放上一轮的物理姿态和压缩量，连续翻滚和落地。七次车车接触的高斯中心最近距离中位数经外观配准从 24.0 降到 1.3 厘米。没有重算撞击力。两条路共享渲染与车辆，地面和镜头仍需人工标定。

**2026-12-14 · 《港城追逐 · 连锁》**　[播放 20 秒成片](research/2026-12-14-harbor-cascade/outputs/cascade.mp4)　·　[移走蓝车的半速对照](research/2026-12-14-harbor-cascade/outputs/control.mp4)　·　[补拍取舍](research/2026-12-14-harbor-cascade/shots/angles.jpg)　·　[可编辑三维工程](research/2026-12-14-harbor-cascade/outputs/final.blend)　·　[本轮报告](research/2026-12-14-harbor-cascade/README.md)

**六辆周边车全部参与连环碰撞，电影级近景写实未通过。** 十车同场计算，得到 11 对直接接触。只移走蓝色 SUV，黄车再次撞到黑车晚了 0.773 个物理秒。片尾一版黑车仍然侧翻，另一版已落回四轮。新增吸能结构、梁格形变、机盖与后视镜脱落、店面和屋顶。主片 22 个镜头，局部钣金、玻璃、轮组和路人仍有动画感。只验证了一个路口。

### 上一轮港城六

**2026-12-14 · 《港城追逐 · 余震》**　[播放 16 秒成片](research/2026-12-14-harbor-aftershock/outputs/aftershock.mp4)　·　[新旧车与同刻对照](research/2026-12-14-harbor-aftershock/shots/vehicles.jpg)　·　[返工对照](research/2026-12-14-harbor-aftershock/shots/revisions.jpg)　·　[本轮报告](research/2026-12-14-harbor-aftershock/README.md)

红车、黄车换成不同车型，黑车补做前脸和外饰。46 辆周边车辆分别计算跟车反应，其中 24 辆相对无事故对照减速超过 2 米/秒，6 辆明显避让。增加侧街店面，修订裂纹和接触件。黑车追拍和高机位的车身投影均未出画。**近景辨识度提高，电影级写实与跨模板稳定性仍未通过。** 车损依赖原有刚体接触与手工定义的表面形变，周边车流没有联立互撞。

### 上一轮港城五

**2026-12-14 · 《港城追逐》**　[播放 16 秒完整成片](research/2026-12-14-harbor-impact/outputs/breakaway.mp4)　·　[车辆替换前后](research/2026-12-14-harbor-impact/shots/models.jpg)　·　[碰撞与翻滚](research/2026-12-14-harbor-impact/shots/impact.jpg)　·　[实验报告](research/2026-12-14-harbor-impact/README.md)

黑车、银车、公交已换为可近拍的分件模型。4 辆车参与碰撞求解，217 块碎片单独计算。移开黄车，黑车没有翻覆。修正黄车车头间隙、公交牌照穿插和黑车落地高度后补渲 38 帧。14 个镜头共用同一三维时间线，未让 H3 重绘。**单场动作成立，电影级写实与跨模板稳定性尚未通过。** 下一轮先验证换路后的二次碰撞与周边车辆独立避让。

### 上一轮港城四阶段

**2026-12-14 · 港城四阶段研究完成，尚未达到四条目标片的成片质量。** [18 秒连播](research/2026-12-14-harbor-motion/outputs/harbor-18s.mp4)　·　[本地审片台](research/2026-12-14-harbor-motion/screening.html)　·　[6 秒回剪版](research/2026-12-14-harbor-motion/outputs/select-6s.mp4)　·　[六个取景](research/2026-12-14-harbor-views/shots/six.jpg)

1. [三维资产](research/2026-12-14-harbor-city/README.md)　搭建原创街区，36 栋临街建筑。换用有许可的红车网格，修复悬空、轮轴、车窗和裸墙。配车与远景仍显简化。
2. [多角度复核](research/2026-12-14-harbor-views/README.md)　同一份可编辑工程输出六个取景和两个复核机位，全部有对应灰模。16 个车轮逐帧接地最大偏差 1.58 毫米。
3. [动作与生成](research/2026-12-14-harbor-motion/README.md)　[三路同步看](research/2026-12-14-harbor-motion/outputs/methods.mp4)。三维版黑车在 2.375 秒追平。H3 整段参考丢车，多机位参考改写切点。仅取生成版低机位 1 秒剪回母版。另有[单车侧翻](research/2026-12-14-harbor-motion/outputs/incident-6s.mp4)。
4. [迁移与复用](research/2026-12-14-harbor-transfer/README.md)　[两条道路同看](research/2026-12-14-harbor-transfer/outputs/roads.mp4) · [车辆与人群](research/2026-12-14-harbor-transfer/outputs/scale-6s.mp4)。两条直路复用主车轨迹和机位。120 车俯拍露出 120 辆，跟拍露出 40 辆。H3 4 次均返回，完整达到目标 0 次。

**当时的决策**　用三维工程锁定镜头、速度和动作，只在剪辑环节选用通过复核的生成片段。新一轮已完成配车替换与四车碰撞，未做独立观众盲测。

### 港城实验之前

**2026-12-14 · [四条目标片分段审看与时间码](research/2026-12-14-reference-review/README.md)。** 爱丁堡和卧室两条用来核对同一场景从远到近、换机位后是否经得起细看。两条电影盘点用来核对多车反应、镜头衔接和群体尺度。优先复看[汽车雨约 00:27–00:38](https://www.bilibili.com/video/BV1mVLt6wEZx/?t=27)与[卧室工程画面约 00:33](https://www.bilibili.com/video/BV1k9yNz2E6b/?t=33)。

**R03 至 R06 复核。写实大场面验收失败，6 条 H3 输出中合格 0 条。** [三车同刻对照](research/2026-12-14-curve-reference/shots/method-panel.jpg)里，首尾帧和整段参考都保留了方块车身、锥形树和折面山体。[高机位车队](research/2026-12-14-curve-scale/shots/scale-panel.jpg)增加了排数，后车没有独立反应。

失败样例　[四种方法同步看](research/2026-12-14-curve-reference/outputs/method-panel.mp4) · [3、5、10、20 车同步看](research/2026-12-14-curve-scale/outputs/scale-panel.mp4) · [单看 20 车](research/2026-12-14-curve-scale/outputs/cars-20-6s.mp4)

- [原创三维预演](research/2026-12-14-curve-previs/README.md)按第 72 帧追平、第 120 帧领先 4 米执行，三车 144 帧均完整。重复渲染的四类逐帧图和视频哈希相同。
- [首尾帧](research/2026-12-14-curve-anchors/README.md)保持构图，约 1.13 秒已追平。[整段参考](research/2026-12-14-curve-reference/README.md)约 2.54 秒追平，但黑车中段被裁切。两种流程都沿用了简化模型外观。
- [规模实验](research/2026-12-14-curve-scale/README.md)的 20 辆车在五个抽样时刻均能数清。四档都提前反超。后车只跟随，独立控制 20 辆车尚未验证。

此处提出的雨后街口、三维资产和公交出站对照已经执行，结果见上方港城四阶段。

### 先前进展

**2026-12-14 · R02 换城市道路、弯道和夜景**

**[18 秒连播](research/2026-12-14-vehicle-transfer/outputs/three-roads.mp4)** · [城市](research/2026-12-14-vehicle-transfer/outputs/city.mp4) · [弯道](research/2026-12-14-vehicle-transfer/outputs/bend-two.mp4) · [夜景](research/2026-12-14-vehicle-transfer/outputs/night.mp4)

沿用 GPT-6.3-Astra 编写的正面远景调度与 MiniMax H3，三个场景首次均用 26121401，只替换环境。**三条都保住黑车，城市与夜景能看出反超，核心动作通过 2/3。** 弯道补跑两次后仍无法确认反超，银车也被双黄线隔开。选用第二条展示追赶过程。下一步先验证弯道轨迹和车道约束。

[四个场景同刻对照](research/2026-12-14-vehicle-transfer/shots/compare.jpg) · [位置变化](research/2026-12-14-vehicle-transfer/shots/positions.svg) · [跨模板记录](research/2026-12-14-vehicle-transfer/README.md)

**2026-12-14 · R01b 构图修复**

[修复版 6 秒](research/2026-12-14-vehicle-framing/outputs/front-one.mp4) · [新旧构图对照](research/2026-12-14-vehicle-framing/shots/compare.jpg) · [六条试验记录](research/2026-12-14-vehicle-framing/README.md)

GPT-6.3-Astra 把镜头改为正面远景，让摄影车逐渐拉开。MiniMax H3 重新生成后，选中片的黑车从左后方小幅反超，检测框贴边或越界预警从 94/144 降到 0/144，最窄左余量约 118 像素。车型细节和背景有变化，超车幅度也小于旧版。

### 首轮基线

**2026-12-14 · R01 落日公路**

**[播放六秒三车追逐样片](research/2026-12-14-h3-vehicle-baseline/outputs/c-26121403-6s.mp4)**　·　[纯文本、首帧、首尾帧同刻对照](research/2026-12-14-h3-vehicle-baseline/shots/compare.jpg)

GPT-6.3-Astra 设计镜头，MiniMax H3 实际生成 5 条。纯文本 3 条均未达到指定构图。用其中一条的第 0 和第 99 帧重新生成后，黑色越野车从左后方追过红色跑车，结尾三辆车都可辨认。中段黑车仍被左边缘部分裁切。**首轮未解决完整入画问题。**

[首轮研究记录](research/2026-12-14-h3-vehicle-baseline/README.md)　·　[本地媒体清单](assets/manifest.md)

## 怎么判断值得继续

1. **能拍出来。** GPT-6.3-Astra 写原创分镜，MiniMax H3 生成。记录可播放时长、车辆身份、动作是否完成、切镜和失败样片。
2. **能换模板。** 冻结第一次用过的工具、提示词结构和评分方法，再换道路、机位和光照。分别记录改代码和人工干预花了多长时间。
3. **能按要求修改。** 用 Blender + Python 做独立三维预演，明确车辆身份、轨迹、遮挡、摄影机与事件。比较关键帧、整段预演和逐帧结构条件，测试局部修改。
4. **能扩大规模。** 分别报告场景中有多少主体、成片能辨认多少主体、其中多少能按要求独立行动。逐步扩至百主体并测人群迁移。
5. **能复现。** 记录首次制作与复用各自的步骤、耗时和失败原因，演示如何修改局部动作并重新出片。

## 研究文档

| 需要做的决策 | 入口 |
| --- | --- |
| 本月先做什么、何时扩大投入 | [研究总纲与里程碑](docs/01-研究总纲.md) |
| 第一次接触项目，如何读懂样片与技术选择 | [技术路线与入门练习](docs/02-技术路线.md) |
| 哪些条件算通过、如何做留出测试 | [R01 至 R08 实验设计](docs/03-实验设计与验收标准.md) |
| Blender 怎么接入、何时试三维高斯泼溅或自研 | [三维渲染技术选型](docs/04-三维渲染技术选型.md) |
| 怎样跟踪耗时、失败和返工 | [实验执行记录](docs/05-实验执行记录.md) |
| 相关试验、论文、许可与资料来源 | [技术资料与论文](docs/06-技术资料与论文.md) |

## 工作方式

[研究手册](AGENTS.md)列出每轮证据和收工检查。[实验索引](research/README.md)汇总输入、失败样例和返工记录。可复跑的[三车工具](skills/vehicle-chase-h3/SKILL.md)和[分镜模板](prompts/vehicle-front.md)单独维护。

视频、场景工程和部分模型由 Git Large File Storage（Git LFS）保存。安装 Git LFS 后在克隆目录执行 `git lfs pull` 可取回原件。详见[素材说明](assets/README.md)和[第三方来源](third-party.md)。
