# 进展账本

**2026-12-23　[Rebar 第三轮 · 部件接地与整段重渲染](research/2026-12-23-rebar/physical.md)**　四秒主镜重算右侧受压、轮胎和灯架接地，保留 18.23 米倒扣滑行。增加受力曲线慢放和贴地检查机。车顶重量和摄影感未通过，不扩片。

**2026-12-23　[Rebar 第二轮 · 双强度生成与结构偏移](research/2026-12-23-rebar/neural.md)**　加强约束后警车轮廓误差中位数从 7.17 降到 3.00 像素。两条在 F24 都有悬空火光，均未通过。

**2026-12-23　[Rebar 第一轮 · 从真实车门网格检查旧伤](research/2026-12-23-rebar/README.md)**　门板变形由三维状态驱动。两次内衬穿出后改为结构退让，396 个物理时刻的左门旧伤点冻结。主镜质感仍未通过。

**2026-12-23　[Spindle 第五轮 · 左门、车顶与摩擦火星逐层返工](research/2026-12-23-spindle/finish.md)**　无辅助翻车解保留，末段持续滑行。S 在旧伤自动检查中只跟住前五对，最后两帧仍存疑。独立复审否决，不扩片。

**2026-12-23　[Spindle 第四轮 · 单独降低左门材料约束](research/2026-12-23-spindle/unassisted.md)**　无翻转辅助的物理解进入生成。单独降低左门增益后，旧伤仍只有一对能稳定追踪。继续留在四秒。

**2026-12-23　[Spindle 第三轮 · 车顶压缩通过生成后还剩多少](research/2026-12-23-spindle/model.md)**　生成后滑行保留，落顶第一瞬间的压缩不够明显，旧伤可跟踪帧对降至 2 和 1。保留两条失败样本。

**2026-12-23　[Spindle 第二轮 · 翻车还需要辅助力矩吗？](research/2026-12-23-spindle/free.md)**　同一组初始条件，移走路墩后仍有门伤，但没有翻车。两侧均无辅助力矩。摄影引导仍需返工，保持四秒。

**2026-12-23　[Spindle 第一轮 · 双车牵引、翻滚与车损统一求解](research/2026-12-23-spindle/README.md)**　四秒，双机位技术片保存 480 个真实求解时刻。旧伤停止增长后四根顶柱才受力。完成翻滚需要额外特技力矩，摄影引导仍有合成痕迹。

**2026-12-23　[Fulcrum 第四轮 · 四秒倒扣滑行与门皮旧伤](research/2026-12-23-fulcrum/finish.md)**　保留滑行。重绘后恢复门皮让可靠配准从三次升至七次，边缘变化仍超限。加尾迹后接地橙光更明显，也有两帧偏离。车顶新伤与金库分离未过盲审，不扩片。

**2026-12-23　[Fulcrum 第三轮 · 摩擦光与车顶局部弯折](research/2026-12-23-fulcrum/ground.md)**　F 版滑行持续，40 帧有可测接地橙光。新增屈曲在触地早期最明显，左门可靠配准仍只有三次。未过联合验收。

**2026-12-23　[Fulcrum 第二轮 · 左门旧伤与街景分层](research/2026-12-23-fulcrum/retake.md)**　左门引导七次配准均可靠。H3 成片只剩两次，加强左门控制后降到一次。两个版本都保留倒扣滑行。整镜未过，不扩片。

**2026-12-23　[Fulcrum 第一轮 · 车顶受力与接地火星](research/2026-12-23-fulcrum/README.md)**　保留四秒。两组 H3 共用旧伤控制与金库分层。加入受力压溃后，F49–56 窗框上、下区域出现约 12 像素的相对变化，尾段滑行仍清楚。左门 4/7，未过验收。

**2026-12-23　[Coast · 翻车后继续向前滑行](research/2026-12-23-coast/README.md)**　同一个四秒镜头重新生成。最后半秒车尾相对路面的位移中位数从每帧 1.57 增至 9.99 像素，尾帧仍有前滑。车顶压溃和旧伤保持未过验收，暂不扩片。

**2026-12-22　[四秒碰撞返工 · 让旧伤和车顶分别进入去噪预测](research/2026-12-22-stanchion/retake/README.md)**　两轮八条 H3。换机复跑与首轮联合版完全一致，车顶控制出现同向的亚像素响应。联合返工的旧伤可靠配准为 4/7，未达到 5/7。支持划线逐帧对照，保留四秒。

**2026-12-22　[四秒碰撞首轮 · 分开检验车门旧伤和车顶压溃](research/2026-12-22-stanchion/first/README.md)**　同种子四路 H3，分开修改左门与车顶的模型内部特征。提供原速、四倍慢放、同帧切换及局部位移检查。旧伤和落顶未通过联合验收，继续仅验证四秒。

**2026-12-22　[《双索》Prism · 四秒分层虚拟拍摄](research/2026-12-22-prism/README.md)**　四组 H3 同镜头对照。加入二维互动光、分层反射、三维受力和旧伤参照。保留对照与慢放，尚未扩片。

**2026-12-22　[高端电影质感视频生成方案与流程图](docs/virtual-production/README.md)**　整理虚拟拍摄、软件接口与 G12–G15 证据。第 2 页整合[全链路技术总图](docs/virtual-production/architecture.pdf)，另附高清图和可缩放交互版。四秒验证仍未通过，本次为技术提案，未扩片。

**2026-12-22　[《双索》G12–G15 · 四代碰撞对照与自我否决](research/2026-12-22-foundry/g15/README.md)**　两台服务器完成 8 条四秒样片。新程序能预测部分跟踪失效，后柱粘连、落顶压溃和旧伤仍未通过。保留 G10，不扩片。

**2026-12-22　[《双索》G14 · 车体部件的注意力值向量控制](research/2026-12-22-foundry/g14/README.md)**　模型内部执行 33 次局部干预，后围改善 2.40 分，但左门旧伤的边缘偏差持续上升，已否决。

**2026-12-22　[《双索》G13 · 离载旧伤与接地压溃](research/2026-12-22-foundry/g13/README.md)**　分开控制侧面永久伤和车顶受力，接地区有变化，仍看不清立柱屈曲。旧伤仅 2/7 次可靠，已否决。

**2026-12-22　[《双索》G12 · 翻滚前的板件边界](research/2026-12-22-foundry/g12/README.md)**　第 31–38 帧的局部边缘强度增加约 17%，顶梁与后柱仍显粘连。旧伤观测不足，机器和盲审都未通过。

**2026-12-22　[《双索》G11 · 四代同屏比较与车顶局部控制](research/2026-12-22-foundry/g11/README.md)**　六次 H3 生成中，G10 的连续相位减少停顿。G11 新项落顶区差值与同种子复跑波动接近，未证实持续正向进化。四秒未通过，暂不扩片。

**2026-12-22　[《双索》G10 · 四秒翻滚与滑行连续相位](research/2026-12-22-foundry/g10/README.md)**　生成片近静止间隔从 8 降至 0，接触与轮组进入视觉复核。第 31–38 帧顶梁与后围仍像揉在一起，未扩片。

**2026-12-22　[《双索》G9 · 从历史误差学习车身部件权重](research/2026-12-22-foundry/g9/README.md)**　局部失跟风险预测改善，影片后围恢复至 5/19 个有效区间，独立盲审无法分辨，两版都未通过。

**2026-12-22　[《双索》G8 · H3 注意力层的部件跟踪](research/2026-12-22-foundry/g8/README.md)**　33 次层内校正确实生效，后围可跟踪区间从 5 段降到 4 段。独立盲审未分出优胜，四秒未通过。

**2026-12-22　[《双索》RSI G7 · 从实测失效检索论文并生成部件约束](research/2026-12-22-foundry/g7/README.md)**　同一四秒的重新采样、旧版复现、同步局部慢放和程序变更均可复核。自动评估与匿名审片分别记录。

**2026-12-22　[《双索》RSI G6 · 让去噪过程记住同一辆车](research/2026-12-22-foundry/g6/README.md)**　四秒同种子对照。记录车轮、后围、车顶和车门的分区记忆如何进入 H3 采样，附碰撞慢放与独立复核。

**2026-12-22　[《双索》RSI G5 · 从落顶失败到生成接口改写](research/2026-12-22-foundry/g5/README.md)**　新增遮挡与观测可信度条件，交换显卡复跑。两代均未通过联合验收，保留四秒对照与碰撞慢放。

**2026-12-22　[《双索》RSI G4 · 以三维目标改变视频生成条件](research/2026-12-22-foundry/g4/README.md)**　同一种子独立生成。四秒四路对照、落顶局部慢放和实际执行的位移表达式均可复核。

**2026-12-22　[《双索》RSI G3 · 四秒碰撞递归改进复验](research/2026-12-22-rsi/g3/README.md)**　四秒同刻对照含 Light、G1、G2、G3。三组配对完整保留。两代都未提升联合通过数，维持原制作基线，停止扩片。

**2026-12-22　[《双索》RSI G2 · 移除共同首选后的独立对照](research/2026-12-22-rsi/g2x/README.md)**　从候选中移除共同失败的首选，验证后备分支。只作诊断，不计入主检验。

**2026-12-22　[《双索》RSI G2 · 子策略改了代码，首选没有改变](research/2026-12-22-rsi/g2/README.md)**　亮度扰动与新种子配对。四次独立 H3 输出形成两组逐字节相同的影片，父子均未通过。

**2026-12-22　[《双索》RSI G1 · 三路控制与新种子复验](research/2026-12-22-rsi/g1/README.md)**　父版、后围、载荷、旧伤同刻对照。载荷版初筛的落顶残差降低，独立盲审未见可确认的压溃。未放行长片。

**2026-12-22　[《双索》RSI G0 · 先检查审片能否发现已知穿帮](research/2026-12-22-rsi/g0/README.md)**　六条历史片和八条故障或对照副本，独立视觉复核找出三条重复车尾。没有新生成，没有放行长片。评分程序与模型复核分别记录。

**2026-12-22　[《双索》Keelson · 身份、接地和车损历史分开控制](research/2026-12-22-keelson/README.md)**　同一四秒镜头在两张 RTX 5090 上完成五轮生成与光流复核。第五轮保留 Light 的湿路和车漆质感，翻转时没有再多出一个车尾。首次落顶的压溃和车牌形状仍不可信，暂停扩片。[四倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-keelson/outputs/slow.mp4) · [Light 与后三轮对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-keelson/outputs/compare.mp4) · [120 Hz 结构回放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-keelson/outputs/structure-5x.mp4)

**2026-12-22　[《双索》Negative · 去掉整车渲染覆盖后，翻滚还在吗？](research/2026-12-22-negative/README.md)**　**仅四秒，未通过联合验收。** 撤掉整车渲染覆盖，重新用 C3 首尾图和 Cosmos 动作引导生成。Light 的车漆和湿路恢复了层次，局部返工压低了蓝紫色反光。倒扣后的车损仍在变。Firm 的轮廓更接近目标，却出现了两个车尾。[四倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-negative/outputs/slow.mp4) · [引导强度对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-negative/outputs/compare.mp4) · [上轮逐层排查](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-negative/outputs/layers.mp4)

**2026-12-22　[《双索》Bearing · 压溃反馈、倒扣支撑与摄影动态](research/2026-12-22-bearing/README.md)**　四秒连续镜头，未通过联合验收。车顶第 199 帧的离地间隙从 89.44 毫米降到 3.48 毫米。侧挤后逐帧检查了 399 帧，左门受检顶点没有再变形。第 218 帧的局部突变由 96.80 降至 19.69 毫米，尾段仍在滑行。[原速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-bearing/outputs/final.mp4) · [四倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-bearing/outputs/slow.mp4) · [原生结构五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-bearing/outputs/feedback.mp4)

**2026-12-22　[《双索》Axle · 车轮、接触与摄影对照](research/2026-12-22-axle/README.md)**　六条 Cosmos 深度试验和三条 H3 生成片，共用同一段四秒动作。物理帧 181开始压顶。结构底片的左门在首次受损后保持固定，生成画面的四轮、车损和钢索还没通过联合验收。[原速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-axle/outputs/trim.mp4) · [碰撞慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-axle/outputs/slow.mp4) · [部件对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-axle/outputs/parts.mp4)

**2026-12-22　[《双索》Cosmos 3 四秒碰撞对照](research/2026-12-22-cosmos/README.md)**　[逐条播放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-cosmos/outputs/singles.mp4) · [碰撞局部五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-22-cosmos/outputs/detail-5x.mp4)　四张 RTX 5090 对同一镜头分别做深度、分割与边缘引导。深度最接近警车轮廓，边缘的街景层次更自然。路墩、轮胎与车身结构仍有穿帮，三条都未通过，未扩片。

**2026-12-22　[技术路线入门](docs/02-技术路线.md)**　补齐[技术架构与制作流程](docs/02-技术路线.md#技术架构图)，按导演、渲染、街区、碰撞、生成、合成、图像增强、声画与验收整理实验取舍，保留同刻对照和接地复核练习。沿用 [Silverprint 实验结论](research/2026-12-21-silverprint/README.md)，未新增生成任务。

**2026-12-21　[《双索》四秒碰撞整合试验](research/2026-12-21-silverprint/README.md)**　[物理慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/ground/slow.mp4) · [同刻四宫格](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/outputs/final.mp4) · [接地复算](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/landing/compare.mp4)。侧挤、绊轮、翻滚和倒扣滑行使用同一个物理时钟。十条生成试验和独立审片均保留。未达实拍门槛，不扩片。

**2026-12-21　[《双索》倒扣后的离地间隙](research/2026-12-21-silverprint/README.md)**　[首尾来源对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/outputs/ends.mp4) · [120 帧复算](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/landing/settle-120.mp4)。2.35 秒时最低点离地从 70.4 降到 4.0 毫米，车顶支撑、阴影和火花仍需联合验收。

**2026-12-21　[《双索》实拍参考与四秒碰撞对照](research/2026-12-21-silverprint/README.md)**　[外观对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/outputs/ab.mp4) · [轮胎与路墩](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/suspension/diagnostic.mp4)。同一段无切镜翻滚，固定物理时钟，比对实拍分区测光、稀疏摄影姿态与连续物理引导。四秒未过，不扩片。

**2026-12-21　[《双索》四秒实拍姿态对照](research/2026-12-21-silverprint/README.md)**　[原速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/outputs/dense.mp4) · [0.4 倍速物理回放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/outputs/slow.mp4)。移除中间姿态替换后，街景最大亮度跳变从 40.79 降至 4.73。外观未通过。

**2026-12-21　[《双索》轮胎、路墩与快门实测](research/2026-12-21-silverprint/README.md)**　[120 帧物理版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/suspension/coupled-120.mp4) · [曝光对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-silverprint/optics/outputs/compare.mp4)。右轮推动分段路墩，反力同时回到车体与悬架。单加运动曝光没有解决三维感。四秒未过。

**2026-12-21　[《双索》四秒侧撞与局部车损](research/2026-12-21-ratchet/README.md)**　[车损近看](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-ratchet/outputs/damage.mp4) · [同步对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-ratchet/outputs/compare.mp4) · [120 帧物理版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-ratchet/rigid/locked-120.mp4) · [轨迹与接触](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-ratchet/track/track-overlay.mp4)。记录左侧塑性损伤、车顶接地与玻璃碎裂的不同时间。四秒未过，不扩片。

**2026-12-21　[《双索》四秒碰撞实测](research/2026-12-21-fourway/README.md)**　同一个动作比较 [A 着色引导](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-fourway/outputs/a.mp4)、[B 灰模加首帧](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-fourway/outputs/b.mp4)、[C 写实首帧](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-fourway/outputs/c.mp4)、[D 街景合成](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-fourway/outputs/d.mp4)，[推荐样片 C3](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-fourway/outputs/c3.mp4) · [补测对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-fourway/outputs/retakes.mp4)。四秒联合验收未过，未扩片。

**2026-12-21　[《双索 · 河口》同车型车身版](research/2026-12-21-rivet/taurus/README.md)**　五分钟，警车外板、承力构件与轮组来自同一份 2001 Ford Taurus 数据。[原生 120 帧全片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-rivet/outputs/taurus-120.mp4) · [五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-rivet/outputs/taurus-slow.mp4) · [前后对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-rivet/outputs/taurus-compare.mp4)。实拍验收未通过。局部实测街景来自 The Málaga Urban Dataset，CC BY 4.0，署名和改动见报告。

**2026-12-21　[《双索 · 河口》五分钟全片重拍](research/2026-12-21-rivet/README.md)**　全片 36,000 个原生时刻，04:28.042 起为连续翻滚长镜头。[120 帧完整版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-rivet/outputs/rivet-120.mp4) · [五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-rivet/outputs/slow.mp4) · [碰撞母片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-rivet/outputs/impact-120.mp4)。实拍验收未通过。街区局部使用 The Málaga Urban Dataset，CC BY 4.0，署名与改动见报告。

**2026-12-21　[《双索·东口》五分钟追逐研究版](research/2026-12-21-braid/README.md)**　正片 5 分钟，04:28.042 起为连续碰撞。主镜与俯视共用修正后的钢索。[五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-braid/outputs/h3-slow.mp4) · [双机位](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-braid/outputs/sync.mp4) · [120 帧母片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-braid/outputs/h3-120.mp4)。实拍验收未通过。City of Helsinki Helsinki 3D+ 2017 CC BY 4.0。

**2026-12-21　[《双索·放行》H3 碰撞全段重绘研究版](research/2026-12-21-parallax/README.md)**　完整故事 63.33 秒，碰撞 5.75 秒连续重绘，实拍验收未通过。[五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/h3-slow.mp4) · [120 帧母片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/h3-120.mp4) · [双机位同步](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/sync.mp4) · [高位核查](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/high.mp4) · [D 版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/parallax.mp4)。城市投影改编自 City of Helsinki，Helsinki 3D+ 2017（CC BY 4.0）。

**2026-12-21　[《双索·放行》物理条件重绘实验](research/2026-12-21-parallax/README.md)**　将 690 帧物理引导、深度和轮廓条件送入视频模型，公开模型原始输出与接触复核。城市投影改编自 City of Helsinki，Helsinki 3D+ 2017（CC BY 4.0）。[主镜五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/slow.mp4) · [侧机位](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/side.mp4) · [轻量版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-parallax/outputs/screen.mp4)。

**2026-12-21　[《双索·放行》影像融合实验](research/2026-12-21-emulsion/README.md)**　在同一条 120 帧碰撞轨迹上复核车体材质、车窗破坏、车顶和街景。[主镜五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-emulsion/outputs/slow.mp4) · [侧机位](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-emulsion/outputs/side.mp4) · [轻量版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-emulsion/outputs/screen.mp4)。

**2026-12-21　[《双索·放行》惯性版研究样片](research/2026-12-21-recoil/README.md)**　金库侧撞、警车翻覆、压顶和滑停在一个连续镜头里完成。保留跨镜头观感差异的审片记录。[五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-recoil/outputs/slow.mp4) · [轻量版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-recoil/outputs/screen.mp4) · [分镜与台词](https://github.com/AAAAyano206/epic-scene-replication/blob/main/research/2026-12-21-recoil/timeline.md)。

**2026-12-21　[《双索·放行》连续镜头版](research/2026-12-21-tandem/README.md)**　重拍金库碰撞和桥上同步松索。两段分别使用一条连续素材，残余问题见审片记录。[轻量版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-tandem/outputs/screen.mp4) · [分镜与台词](https://github.com/AAAAyano206/epic-scene-replication/blob/main/research/2026-12-21-tandem/timeline.md)。

**2026-12-21　[《双索·放行》](research/2026-12-21-deadline/README.md)**　警察要查一辆货车。两台皮卡拖着金库出现，他接到另一条命令。[轻量版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-deadline/outputs/screen.mp4) · [分镜与台词](https://github.com/AAAAyano206/epic-scene-replication/blob/main/research/2026-12-21-deadline/timeline.md)。

**2026-12-21　[《双索·中间那条路》Crosshaul 分镜重拍](research/2026-12-21-crosshaul-recut/README.md)**　按照金库戏拆解稿重拍城市追逐。双车先过，后面的金库能否过去？[轻量版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-crosshaul-recut/outputs/screen.mp4) · [剪辑表](https://github.com/AAAAyano206/epic-scene-replication/blob/main/research/2026-12-21-crosshaul-recut/edit/cut.tsv)。

**2026-12-21　[《双索·留一条路》路沿翻滚版](research/2026-12-21-foundry/README.md)**　重拍 04:26–04:46。第二次撞击从路沿跟到倒扣停稳。[五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-foundry/outputs/chase-slow.mp4) · [原生 120 帧](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-foundry/outputs/chase-120.mp4) · [全程不切镜](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-foundry/outputs/impact-master.mp4) · [路沿慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-foundry/outputs/curbside-slow.mp4) · [固定远景](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-foundry/outputs/longview.mp4)。写实度未通过验收。

**2026-12-18　[《双索·留一条路》锻造版](research/2026-12-18-forge/README.md)**　重拍正片 04:26–04:46，修正钢索穿车。[五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-forge/outputs/impact-slow.mp4) · [原生 120 帧](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-forge/outputs/impact-120.mp4) · [同刻对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-forge/outputs/comparison.mp4) · [固定远景](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-forge/outputs/longview.mp4) · [路沿机位](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-forge/outputs/curbside.mp4)。写实度未通过验收。

**2026-12-18　[《双索·留一条路》雨街修订版](research/2026-12-18-grit/README.md)**　正片 04:26–04:46 重拍。[五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-grit/outputs/impact-slow.mp4) · [原生 120 帧](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-grit/outputs/impact-120.mp4) · [同刻对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-grit/outputs/comparison.mp4) · [固定远景](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-grit/outputs/longview.mp4)。车辆写实度仍未通过验收。

**2026-12-18　[《双索·留一条路》五分钟近机位修订版](research/2026-12-18-slipway/README.md)**　正片 04:26–04:46 重拍。[碰撞五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-slipway/outputs/impact-slow.mp4) · [原生 120 帧](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-slipway/outputs/impact-120.mp4) · [固定全景看两车落地](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-slipway/outputs/longview.mp4) · [机位对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-slipway/outputs/camera-test.mp4)。

**2026-12-18　[《双索·留一条路》双撞机位对照](research/2026-12-18-slipway/README.md)**　上方是上一版，下方是重拍。检查两个库角撞点、飞散的街亭和第二台车的机舱。

**2026-12-18　[《双索·留一条路》近机位碰撞试片（退回）](research/2026-12-18-slipway/README.md)**　新钢索接触解、贴地摄影机和实测高斯层。前窗露出梁架，已退回重拍。

**2026-12-18　[《双索·留一条路》五分钟放映版](research/2026-12-18-harbor/README.md)**　正片 300 秒，04:26 至 04:39 为连续双撞。另看[碰撞慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-harbor/outputs/impact-hit.mp4) · [完整 65 秒慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-harbor/outputs/impact-slow.mp4) · [两次贴地机位](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-18-harbor/outputs/corners.mp4)。

**2026-12-18　[《双索·留一条路》五分钟首剪](research/2026-12-18-harbor/README.md)**　五分钟放映检查版。逐帧查到五处交接的混合曝光，退回修订。13 秒双撞连续镜保持锁定。

**2026-12-18　[《双索·留一条路》检修道与贴地慢放](research/2026-12-18-harbor/README.md)**　第四幕 50 秒，另有两次库角撞击的独立机位慢放和第一次被遮挡的失败机位。

**2026-12-18　[《双索·留一条路》双撞与五处返工](research/2026-12-18-harbor/README.md)**　双撞保留 13 秒单机位。另存 120 帧原速、65 秒五倍慢放和五处同刻对照，修正警车轮组与钢索的间距。

**2026-12-18　[《双索·留一条路》关闸与擦伤](research/2026-12-18-harbor/README.md)**　五分钟版第三幕。主门关闭，蓝车擦过护栏。附船坞路面与吊架前后对照、真实 DLSS 片尾航拍试片。

**2026-12-18　[《双索·留一条路》桥下围堵](research/2026-12-18-harbor/README.md)**　五分钟版第二幕 60 秒。桥下拦截另做四车连撞，保留主车过关到追车堵死路口的连续七秒。

**2026-12-18　[《双索·留一条路》双撞长镜与连续弯道](research/2026-12-18-harbor/README.md)**　第一辆警车和第二辆警车从撞击到滑停都留在构图里。附完整 65 秒慢放、S 弯对照、重拍的长版首幕。

**2026-12-18　[《双索·留一条路》复核落地与滑停](research/2026-12-18-harbor/README.md)**　重拍第二车翻滚和出口俯拍，附 64 秒有声与静音、13 秒连续原速、65 秒逐曝光慢放和被楼角挡住的废片。第一车右侧出画继续返工。

**2026-12-18　[《双索·留一条路》日夜街口与急弯重拍](research/2026-12-18-harbor/README.md)**　日夜同轨对照和急弯原速、慢放。保留黑块失败对照、45 秒开场初剪和第二辆警车落地出画的重拍记录。

**2026-12-18　[《双索·留一条路》翻滚受力回查](research/2026-12-18-harbor/README.md)**　近机位失败样片与首幕生成素材归档。修正受损后空中制动，保留两撞时刻，重算至两车倒扣滑停。

**2026-12-18　[《双索·留一条路》64 秒有声首剪](research/2026-12-18-harbor/README.md)**　三种声线与无线电补录，重拍市场高位、路口拦截与贴地掠过。长镜连续 13 秒，含原速与独立静音版。

**2026-12-18　[《双索·留一条路》连续双撞与滑停](research/2026-12-18-harbor/README.md)**　路口对面一个连续机位。原速 13 秒，全段五倍慢放 65 秒，另附两次接触的 20 秒慢放。修复钢索穿入下车体代理和出口楼角遮挡。

**2026-12-18　[《双索·留一条路》贴地掠过返工](research/2026-12-18-harbor/README.md)**　同一条运动记录，镜头西移 5.1 米避开飞来的隔离栏。附原速、上下对照、驾驶席、轮胎与失败的金库素材。

**2026-12-18　[《双索·留一条路》皮卡双撞后跟预演](research/2026-12-18-harbor/README.md)**　13 秒、312 帧、无剪切。保留第二次撞击受到遮挡的后跟机位，附实际碰撞时刻、重算资料与混音。

**2026-12-18　[《双索·留一条路》旧机位五倍慢放](research/2026-12-18-harbor/README.md)**　216 个原生时间点，9 秒静音对照。岗亭遮挡被判退回，保留这一版供复查。

**2026-12-18　[《双索·留一条路》补镜 · 驾驶舱与轮毂](research/2026-12-18-harbor/casting/README.md)**　用后排固定视角核对左舵与收手动作。附 124 帧车内镜头、107 帧轮胎原片及轮圈局部调色对照。正片仍需跨镜连续性复核。

**2026-12-18　[《双索·留一条路》第一批返工 · 湿路双机位](research/2026-12-18-harbor/README.md)**　已修正斑马线高度和阴影，加入橱窗遮檐。两机位各 96 个连续画格，次撞的接触点仍与摊架重叠，退回重排。附原皮卡的 Blender 4.5 适配版本。

**2026-12-18　[《双索·留一条路》第一批 · 街道反射与双撞](research/2026-12-18-harbor/README.md)**　三机位同一时钟，保留旧车型和接触时刻。新楼面参与湿地与车漆反射。店面重复与路标过亮退回。附双排皮卡装配检查、五分钟剪辑台本与先期声音。

**2026-12-18　[《双索·留一条路》第一批 · 街角新机位](research/2026-12-18-harbor/atlas/README.md)**　原双撞时间线，新增独立的四秒街角检查片。近地引导使建筑可投影面积从 57.03% 增至 98.81%，首层仍有缺口。检查片为自制几何，不含受限生成画面，未通过实拍验收。

[12 月 18 日制作方案](docs/production-plan/README.md)汇总导演拆解与世界模型实验，列出后续四秒对照、连续双撞和完整成片的验收顺序。

最近一次完成的实验放在最上面。阅读[技术讨论](docs/00-源起.md)与[研究总纲](docs/01-研究总纲.md)可了解目标。后续计划见[实验设计](docs/03-实验设计与验收标准.md)。

| 日期 | 轮次 | 已验证的结果 | 耗用 | 下一步 |
| --- | --- | --- | --- | --- |
| 2026-12-18 | [双索双撞接入 Atlas](research/2026-12-18-atlas/README.md) | 四秒三版同刻比较。连续视角改善窗面，高斯重建有大面积遮挡，双机位合格 0 秒。 | 5 次成功，赠送积分折合 6.44 美元，H3 零次 | 补近地和侧向覆盖，另留机位复验。跨模板待验证。 |
| 2026-12-18 | [金库追逐导演拆解](research/2026-12-18-vault-study/README.md) | 28 场、496 个分镜单元覆盖 20,110 帧，标出 64 处待复核边界。 | 本地 Hypit 与视频分析，未生成新片 | 复核快速遮挡与闪白。跨模板待验证。 |
| 2026-12-17 | [双索·十字封锁](research/2026-12-17-switchyard/README.md) | [64 秒完整成片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-switchyard/outputs/switchyard.mp4)，[五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-switchyard/outputs/crash.mp4)。三次转弯，六区街具破坏，末段两辆警车分别翻回四轮和倒扣。 | H3 新增两次，慢放原生 557 帧。 | 实测街景、车损及碎片反作用仍需改进。跨模板待验证。 |
| 2026-12-17 | [双索·破阵](research/2026-12-17-breakline/README.md) | [64 秒剪辑](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-breakline/outputs/breakline.mp4) · [连续长镜](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-breakline/outputs/master.mp4) · [碰撞慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-breakline/outputs/crash.mp4) · 通过分绕与受撞连续性，未通过一甩双翻和实拍观感 | H3 两条、四张首帧，两个碰撞窗口共 834 次曝光，实付未知 | 第二辆拦截车与钢索净空、车身薄板破裂、近景街面，跨模板待验证 |
| 2026-12-17 | [双索 · 统一三维长镜](research/2026-12-17-twinspan/README.md) | [64 秒主片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-twinspan/outputs/twinspan.mp4) · 同场 13 刚体、2 根钢索、8 次接触，连续性通过，实拍质感未通过 | 2,902 张含试拍与返工，3 条原生 120 帧慢放，实付未知 | 同车型车壳破坏、实拍街区与反射，跨模板待验证 |
| 2026-12-17 | [双索 · 双车牵引](research/2026-12-17-crosshaul/README.md) | [《双索》完整版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-crosshaul/outputs/crosshaul.mp4) · 64.00 秒 · 25 镜，独立设计场面与声音，未做原片相似度打分 | 35 张首帧、28 条动态，实付未知 | 验证钢索和金库统一动力学，跨模板待验证 |
| 2026-12-17 | [越线之前 · 港区救险](research/2026-12-17-runaway/README.md) | [《越线之前》完整版](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-runaway/outputs/before-the-line.mp4) · 30.00 秒 · 16 镜，独立设计场面与声音，未做原片相似度打分 | 25 张首帧、19 条动态，实付未知 | 用统一道路与车轴约束复验，跨模板待验证 |
| 2026-12-17 | [第二轨 16 版 · 翻滚中的驾驶舱与街景](research/2026-12-17-slipstream/README.md) | [五分钟](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-slipstream/outputs/slipstream-screen.mp4) · [慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-slipstream/outputs/slow.mp4) · [舱内](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-slipstream/outputs/response.mp4) · [贴地](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-17-slipstream/outputs/grains.mp4)。2,150 格原生与慢放一致。动作连续，实拍质感未通过 | 三遍主镜约 617 秒渲染。双机位训练 9,600 步。实付未知 | 同车身材料与实车碰撞配对、解开锁手、补齐侧方街景观测。跨模板待验证 |
| 2026-12-16 | [第二轨 15 版 · 车顶与座舱](research/2026-12-16-keel/README.md) | [五分钟](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-keel/outputs/keel-screen.mp4) · [五分之一速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-keel/outputs/slow.mp4) · [剖视](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-keel/outputs/frame.mp4) · [实拍测绘港区](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-keel/outputs/estuary.mp4)。装入白车身、单左舵、受约束驾驶员与碎粒，修正竖滑和穿栏。 | 四次全长主镜，每次 2,150 格。一次航测重建，8,700 步。实付未知。 | 车身、乘员反应与近景城市仍需实物标定。跨模板待验证。 |
| 2026-12-16 | [第二轨 14 版 · 港桥翻滚](research/2026-12-16-breakwater/README.md) | [五分钟](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-breakwater/outputs/breakwater-screen.mp4) · [五分之一速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-breakwater/outputs/slow.mp4) · [窗高机位](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-breakwater/outputs/window.mp4)。接入双向耦合、两岸高斯和独立碎片。门槛条脱开后 86 格的轮胎与坡面采样通过。 | 六张新立面，三轮全长主镜，每轮 2,150 格。实付未知。 | 破窗颗粒、车顶压溃和真实城市测量待补。跨模板待验证。 |
| 2026-12-16 | [第二轨 13 版 · 港桥分流](research/2026-12-16-runout/README.md) | [五分钟](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-runout/outputs/runout-screen.mp4) · [五分之一速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-runout/outputs/slow.mp4) · [第二机位](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-runout/outputs/detail.mp4)。主机位从侧挤连续跟到倒扣滑停。返工反射跳变、车窗同步开裂和车顶接地。 | 三张远景，三轮全长渲染，每轮 2,150 格。实付未知。 | 补车体双向耦合、真实试验标定和外观。跨模板待验证。 |
| 2026-12-16 | [第二轨 12 版 · 港桥侧挤](research/2026-12-16-apex/README.md) | [五分钟](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-apex/outputs/apex-screen.mp4) · [双机位四分之一速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-apex/outputs/pair.mp4) · [上旧下新](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-apex/outputs/compare.mp4)。632 次原生采样，保留完整翻滚。退回蓝车接弯跳位和矩形掉件。 | 首帧 3 张，动态 3 条，申请 12 秒，入片 24 帧。两轮超分辨率。实付未知。 | 统一角灯、轮拱和爬墩后的损伤与轮胎接触，跨模板待验证。 |
| 2026-12-16 | [第二轨 11.1 版 · 赛车摄影](research/2026-12-16-velocity/README.md) | [五分钟](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-velocity/outputs/velocity-screen.mp4) · [同刻对照](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-velocity/outputs/compare.mp4) · [四分之一速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-velocity/slow/collision-quarter.mp4)。追逐段 74 至 96 个连续同源段。返工重复出桥、红轮短暂停转观感和桥上车序。 | 新图 13 张、视频 8 条，请求 32 秒，采用 488 帧。实付未知。 | 试验原生高帧率接触与碎件追踪，复核远景车型。跨模板待验证。 |
| 2026-12-16 | [第二轨 10.2 版 · 港口擦碰](research/2026-12-16-contact/README.md) | [五分钟](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-contact/outputs/guard-screen.mp4) · [半速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-contact/outputs/final-half.mp4) 共 121 镜。相对 9.4 改动五镜 632 帧。两车接触镜头 158 帧用深度学习超级采样，三维高斯用于双机位诊断。预警早于接触 16 帧。10.2 仅改停车时的尾翼遮挡。 | 11 张图、3 条视频。请求 18 秒，采用 2.75 秒新生成视频，实付未知。 | 追踪黑色碎件安装点，用同一个可变形车壳核对不同机位。跨模板待验证。 |
| 2026-12-16 | [第二轨 9.4 版 · 港口追击](research/2026-12-16-structure/README.md) | [五分钟](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-structure/outputs/film-screen.mp4) · [碰撞半速](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-structure/outputs/collision-half.mp4)。车灯、白线和黄墩接续，翻滚 226 帧无插切。7 角色重录。黑黄首触和碎片归属仍未过关 | 静帧 12 张，视频 5 次返回 3 条，新增纯生成镜头入剪 0 帧。结构 5 工况，声音 68 条成功，实付未知 | 同一车体跟踪破口、碎件及镜壳角度。跨模板待验证 |
| 2026-12-16 | [第二轨 · 第八版连续动作复剪](research/2026-12-16-impact/README.md) | [五分钟影片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-impact/outputs/watch.mp4) · [半速审片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-16-impact/outputs/half.mp4)。五处动作全程保留，翻滚 226 帧，右门损伤补到码头。受力、镜壳和挤压接触面仍有疑点 | 41 张图，27 条动态共 4,606 帧，6 条取用。实付未知 | 用同车多视角几何固定每块损伤，跨模板待验证 |
| 2026-12-16 | [第二轨 · 第七版复剪](research/2026-12-16-rail/README.md) | [五分钟播放版](research/2026-12-16-rail/outputs/watch.mp4) · [一分钟重点片段](research/2026-12-16-rail/outputs/revision-minute.mp4)。132 段、7,200 帧。红灯实渲 36 帧，过轨可读，双灯急停与翻滚受力仍不合格 | 21 张首帧、16 条动态、三次完整导出，生成动态合计 105.33 秒 | 用同车同场的接触、翻转、残骸连续镜头复核。跨模板待验证 |
| 2026-12-16 | [第二轨 · 第六版逐镜追溯](research/2026-12-16-directors-cut/README.md) | [放映室](research/2026-12-16-directors-cut/index.html) · [十一处对照](research/2026-12-16-directors-cut/outputs/eleven-cuts.mp4)。139 段共 7,200 帧，83 份输入，82 份动态词、80 份图像词可查。四个关键追逐动作未通过，撤回出口、碰撞已讲清的判断 | 新增模型请求 0，分屏两次导出 51.07 和 50.37 秒 | 先静音验道口、挤压、翻滚和分流，再接全片。改稿未拍，跨模板待验证 |
| 2026-12-16 | [第二轨 · 第六版](research/2026-12-16-pickup/README.md) | [五分钟成片](research/2026-12-16-pickup/outputs/pickup-screen.mp4) · [同刻对照](research/2026-12-16-pickup/outputs/picture-ab.mp4)。第 44、66、92 秒三处穿帮已换镜，母版其余 6,706 帧和全片音轨编码数据一致。跨模板待验证 | 两轮本地合成，10 个镜位共 494 帧，未新增生成 | 获得同箱同车的座舱镜头或连续分流视角后复核 |
| 2026-12-15 | [第二轨 · 第五版](research/2026-12-15-recast/README.md) | [五分钟成片](research/2026-12-15-recast/outputs/recast-screen.mp4) · [新旧同刻](research/2026-12-15-recast/outputs/performance-ab.mp4)。53 镜变更，红黄误判同人从 127/160 降至 2/150，父亲跨情绪仅 2/6 对通过。没有真人满意度证据，跨模板待验证 | 128 条配音、9 张图、7 条视频共 46.083 秒，6 条入片 30.458 秒，三次合成 | 父亲整段表演匿名听辨、桥面空间和连续车损验证 |
| 2026-12-15 | [第二轨 · 五分钟第四版](research/2026-12-15-blackbox/README.md) | [成片](research/2026-12-15-blackbox/outputs/second-track-screen.mp4) 139 镜，双版本均解码 7,200 帧。盲看模型读出事故与隐瞒者，桥面因果经补剪。32 条配对外景中 27 条画面运动增加。[原速与半速](research/2026-12-15-blackbox/outputs/impact-1x-05x.mp4)验证帧对应。跨模板待验证 | 22 图、17 条视频，111.917 秒返回，48.708 秒入剪，2 条整段弃用 | 用连续结构损伤验证翻滚与静止的车体一致性，真人首遍复述核对桥段 |
| 2026-12-15 | [潮汐线第三版 · 驾驶位](research/2026-12-15-cockpit/README.md) | [五分钟修正版](research/2026-12-15-cockpit/outputs/tideline-iii-screen.mp4)更换两组居中座舱，连同黄蓝车、隧道车序和灰车左右舵共调整 17 镜。[一句话样片](research/2026-12-15-cockpit/outputs/prompt/7664586fa66ac321/film.mp4)为脚本生成，五分钟修片由代理统筹。跨模板待验证 | 首帧 9 张，H3 返回 5 条共 790 帧，新画面入剪 449 帧 | 用新车型和右舵实拍方向复测，记录额外用户输入和内部判断次数 |
| 2026-12-15 | [潮汐线第二版 · 动态试剪](research/2026-12-15-crossing/README.md) | [五分钟放映版](research/2026-12-15-crossing/outputs/tideline-ii-screen.mp4)共 102 镜，音画各 300 秒。两份长片各 7200 帧通过解码。[新旧对照](research/2026-12-15-crossing/outputs/compare.mp4)显示白条净超后上层追黄，双灯追蓝的右转过程不完整。跨模板待验证 | 首帧 23 张，H3 视频 16 次成功，返回 105.333 秒，入剪 61.625 秒 | 补全五车初始车序与货场右转，静音复核两辆追车的身份和去向 |
| 2026-12-15 | [潮汐线第二稿 · 连续性](research/2026-12-15-continuity/README.md) | 旧版 74 镜中 12 镜承接不成立，23 镜需额外条件。[有声分镜](research/2026-12-15-continuity/board.html) 75 镜 300 秒，六车位置、证据与对白逐镜记录。未补拍，跨模板待验证 | 原片抽样 222 帧。两轮 57 句试读，超时从 14 镜降为 0。新视频 0 秒 | 先静音复验 14–22 分流和 56–63 桥面，再决定其余镜头是否开拍 |
| 2026-12-15 | [潮汐线 · 五分钟追逐](research/2026-12-15-redline/README.md) | [正片](research/2026-12-15-redline/outputs/film.mp4)和[轻量版](research/2026-12-15-redline/outputs/film-screen.mp4)音画各 300 秒。74 个不同源镜头、五种主力车型、46 句中文对白。主版 7200 帧通过解码检查，车损跨机位仍有变化。跨模板待验证 | 96 张首帧，78 条视频请求返回 77 条，共 467.25 秒，整条弃用 3 条 | 固定声音和剪辑，用可复用的受损车身重拍撞击、翻滚和残骸镜头 |
| 2026-12-15 | [破浪 · 偏置追撞](research/2026-12-15-breakwater/README.md) | [60 秒正片](research/2026-12-15-breakwater/outputs/film.mp4)与[10 秒半速](research/2026-12-15-breakwater/outputs/collision.mp4)已验帧。首撞做了[双机位结构复核](research/2026-12-15-breakwater/outputs/telemetry.mp4)。跨机位车损与翻滚支点仍不稳定，跨模板待验证 | H3 视频 27 次成功，162 秒，5090 两轮侧跟各 337 帧、轮胎 144 帧 | 取得同款车身分件和碰撞标定数据后复验双机位损伤与轮地支点 |
| 2026-12-15 | [回潮 · 夜弯](research/2026-12-15-night-run/README.md) | [60 秒正片](research/2026-12-15-night-run/outputs/film.mp4)与[原速](research/2026-12-15-night-run/outputs/turn.mp4)、[慢放](research/2026-12-15-night-run/outputs/quarter.mp4)。急刹反打、追撞和侧撞动作检查通过，电影级质感未通过。跨模板待验证 | 本机 4 批 570.56 秒，含 715 个返工帧，H3 调用 0 次 | 引入分件破坏、轮胎受力和实景光照标定，留出新弯道复验 |
| 2026-12-15 | [低机位侧跟](research/2026-12-15-tracking/README.md) | [4 秒原速](research/2026-12-15-tracking/outputs/tracking.mp4)和[四分之一速](research/2026-12-15-tracking/outputs/quarter.mp4)均通过车轮、接地与悬挂检查。轮心与胎侧无停转，修复车壳竖纹。跨模板待验证 | 7 张 5090，两个整段 277 秒及 270 秒，另 32 个试帧。H3 0 次 | 换轴距、弯道，检验无橙点的轮辐跟踪及左右轮速差 |
| 2026-12-15 | [四条参考片与车轮复核](research/2026-12-15-wheel-review/README.md) | [3 段局部回放](research/2026-12-15-wheel-review/outputs/wheel-check.mp4)。红车保留连续原帧，左后轮仍有滑行感。撤回“运动通过”，尚无转速实测 | 新增生成 0 秒 | 直路侧跟验证轮速与接地，再换夜间弯道 |
| 2026-12-15 | [雨港追逐](research/2026-12-14-quayside/README.md) | [28 秒、11 镜头](research/2026-12-14-quayside/outputs/quayside.mp4)，三次可见撞击。返工桥向、两车避让、公交挤压和驶离。跨场景仅验证双车跟拍，结构仿真与同一三维场景未通过 | ImageGen 14 张。H3 18/18 收片，108 请求秒，工作流 2,862.797 秒 | 同车损双机位与移走银车重算，换场景验证整条碰撞链 |
| 2026-12-14 | [高斯与 DLSS](research/2026-12-14-splat-dlss/README.md) | [三路同步](research/2026-12-14-splat-dlss/outputs/comparison.mp4)，两个场景。原生和同滤波 Lanczos 更接近超采样参考，DLSS 对同滤波 Lanczos 胜出 0/8。原生默认，DLSS 可选 | 三次全片 NGX 1,080 帧成功。修订质量模式 19.067 秒，含读写，不含场景渲染。新增 H3 0 次 | GPU 投影、完整反射与粒子运动向量，复测全流程耗时和画质 |
| 2026-12-14 | [直接 3DGS · 海港与高架](research/2026-12-14-vehicle-splats/README.md) | [15 秒双场景](research/2026-12-14-vehicle-splats/outputs/splat-reel.mp4)，[三辆实车可绕拍](research/2026-12-14-vehicle-splats/outputs/inspect.html)。独立高斯与直接渲染可复用，七次碰撞的外观间距中位数 24.0→1.3 厘米。海港换损坏状态，夜景重放原仿真，未通过结构破坏和电影级验收 | 入片帧 598.95 秒，替换前夜景 347.62 秒，展台 354.49 秒，ImageGen 4 次，H3 0 次 | 同车分件和多角度街区，连续变形与去车重算后再验反向机位 |
| 2026-12-14 | [港城七 · 连锁](research/2026-12-14-harbor-cascade/README.md) | [20 秒成片](research/2026-12-14-harbor-cascade/outputs/cascade.mp4)，十车联立，6 辆新增车全部卷入，9 个车端永久压缩超过 15 毫米。去掉蓝车后，黄车再撞黑车晚 0.773 秒，[黑车片尾姿态改变](research/2026-12-14-harbor-cascade/outputs/control.mp4)。抽检网格相交 20/56 → 0/56，电影级未通过 | 入片渲染 3,116.18 秒，试拍、对照和换下帧 906.83 秒，新增 H3 0 次 | 有分件与实测数据后，验证结构破坏反作用、异构车型和不同路口 |
| 2026-12-14 | [港城六 · 余震](research/2026-12-14-harbor-aftershock/README.md) | [16 秒成片](research/2026-12-14-harbor-aftershock/outputs/aftershock.mp4)，红黄换模、局部破损，46 辆独立车流中 24 辆明显减速、6 辆避让。48 组车壳抽测相交 3→0，电影级未通过 | 正片 2,521.17 秒，开发与换下帧 715.68 秒，新增 H3 0 次 | 可拆解钣件和新路口重新求解，盲看事故因果 |
| 2026-12-14 | [港城五 · 连环碰撞](research/2026-12-14-harbor-impact/README.md) | [16 秒成片](research/2026-12-14-harbor-impact/outputs/breakaway.mp4)，3 辆换模，4 辆物理碰撞，217 块碎件，14 镜头。移走黄车或黑车起点横移 ±20 厘米，翻覆均消失 | 主片和补渲 1,627.64 秒，预览 131.97 秒。新增 H3 0 次 | 换路重算，扩大独立反应车流，补碰撞表面细节 |
| 2026-12-14 | [港城四 · 迁移](research/2026-12-14-harbor-transfer/README.md) | 两街四主车轨迹一致，延迟只影响 5/20 车。120 车跟拍有 40 辆露出。人群换机位和队形后 54→110 人露出 | H3 1 次 119.172 秒 | 验证不同路口拓扑、独立反应和近景人物 |
| 2026-12-14 | [港城三 · 动作](research/2026-12-14-harbor-motion/README.md) | 正常跟拍 4 车全程在画内。H3 整段重绘丢车，多机位 6 个指定切点全部失配，选 1 秒回剪后 6/6 恢复。另有单车侧翻 | H3 3 次 446.310 秒。高机位直渲 318.51 秒 | 锁定三维时间线，另验证多体碰撞 |
| 2026-12-14 | [港城二 · 取景](research/2026-12-14-harbor-views/README.md) | 8/8 彩色画面和同刻灰模来自同一工程。配车近看仍简化 | 16 张约 63.95 秒，无 H3 | 替换配车后同角度盲评 |
| 2026-12-14 | [港城一 · 建城](research/2026-12-14-harbor-city/README.md) | 36 栋临街、11 机位。车轮最大接地偏差 1.577 毫米，程序车与授权车同镜对比 | 主工程构建 10.08 秒，无 H3 | 替换近景黑车、银车和公交 |
| 2026-12-14 | [四条目标片复核](research/2026-12-14-reference-review/README.md) | 4/4 已播放并分段抽看。R04 至 R06 写实成片 0/6。缺少可从多个角度近看的场景、会相互影响的车流和跨镜头验证 | 无新增生成 | 暂停简模扩量，先验同场三机位的直接渲染，再测连续动作和 H3 |
| 2026-12-14 | [R06 · 规模](research/2026-12-14-curve-scale/README.md) | 20 辆在 5 个时刻可数，四档都提前反超，后车独立动作未测 | 4 次，498.522 秒 | 暂缓 50 和 100 辆，先测独立改动 |
| 2026-12-14 | [R05 · 整段参考](research/2026-12-14-curve-reference/README.md) | 第 61 帧附近追平，56 帧贴边风险，确认有裁切。未写实 | 1 次，154.502 秒 | 先约束相机和中间轨迹 |
| 2026-12-14 | [R04 · 首尾帧](research/2026-12-14-curve-anchors/README.md) | 三车完整、反超成立，约第 27 帧追平，未写实 | 1 次，120.427 秒 | 选作高机位规模测试 |
| 2026-12-14 | [R03 · 原创预演](research/2026-12-14-curve-previs/README.md) | 第 72 帧追平，第 120 帧领先 4 米，逐帧真值与复现通过 | 无 H3，正式首遍绘制 10.28 秒 | 同源比较两种 H3 条件 |
| 2026-12-14 | [R02 · 跨模板](research/2026-12-14-vehicle-transfer/README.md) | 3/3 场景黑车未出画，城市和夜景反超，弯道三次均未能确认。核心动作 2/3 | 5 × 6 秒请求，累计 877.743 秒 | 用三维预演固定弯道同向车道和超车轨迹 |
| 2026-12-14 | [R01b · 构图修复](research/2026-12-14-vehicle-framing/README.md) | 3 条正面远景均未裁到黑车，2 条可判小幅超越。选中片 144 帧左边缘预警为 0 | 6 × 6 秒请求，累计 1099.410 秒 | 保留远景构图，换场景验证，保留近景力度和同车细节另测 |
| 2026-12-14 | [R01 · 落日公路](research/2026-12-14-h3-vehicle-baseline/README.md) | 5 条均可播放，1 条首尾帧版同时保住三车辨识和超车动作。严格全车入画 0 条 | 5 × 6 秒请求，工作流累计 920.413 秒 | 扩大尾帧边缘留白，测试中段出框，再冻结参数做跨模板验证 |
| 2026-12-14 | 立项 | 整理技术讨论，重写研究总纲、技术路线、验收、三维选型、执行记录及资料索引 | 无独立生成任务 | 从原创多车追逐开始 |

## 港城四阶段结论

[连播](research/2026-12-14-harbor-motion/outputs/harbor-18s.mp4) · [分镜对照](research/2026-12-14-harbor-motion/outputs/edit-comparison.mp4) · [按文件核验](research/2026-12-14-harbor-transfer/logs/media-audit.json) · [H3 工作流记录](research/2026-12-14-harbor-motion/logs/h3-run-summary.json)

保留三维工程作为时间、空间和剪辑依据。首尾帧在两种街景中大体保住构图，未按秒执行中间动作。四次 H3 正式请求共 24 秒，工作流累计 565.482 秒。

## R03 至 R06 的决策

**参考片复核后**　以同一工程能重拍为建模验证，要求局部改动有前后对照。以观众能从画面读出起因、各车反应和道路状态变化为动作验证。现有 [ModernGL 渲染](skills/curve-previs/render.py)仅用于预演。写实资产配合 Cycles、以写实画面驱动 H3 及换模板复验均待实测。

**复核修正**　[对照图](research/2026-12-14-curve-reference/shots/method-panel.jpg)已显示 R04、R05 的写实化失败。当时仍按队形完整度选择 R04 扩到 20 车，没能检验电影镜头的制作能力。保留原始实验数据和当时的决策记录，后续按[成片验收与停测条件](docs/03-实验设计与验收标准.md#成片验收与停测条件)执行。

[方法对照](research/2026-12-14-curve-reference/outputs/method-panel.mp4) · [四档车数](research/2026-12-14-curve-scale/outputs/scale-panel.mp4) · [工具与复跑](skills/curve-previs/SKILL.md)

按本次确认的顺序，R03 三车开发，R04 首尾帧，R05 整段参考，R06 规模。原先规划的局部修改、写实关键帧增强、深度或边缘直接控制均未计为已做。结构层的 20 车可见与生成后的独立控制分开验收。暂停纯粹扩数量，先复核三车写实输入及指定时间的局部编辑。

6 次 H3 调用均返回，36 秒请求，累计工作流 773.451 秒，双卡折合约 0.430 卡时。本轮没有同时符合时序、构图和写实标准的成片。

## R02 的关键决策

[三场景连播](research/2026-12-14-vehicle-transfer/outputs/three-roads.mp4) · [四场景同刻对照](research/2026-12-14-vehicle-transfer/shots/compare.jpg) · [三次弯道对照](research/2026-12-14-vehicle-transfer/shots/bends.jpg) · [冻结指纹](research/2026-12-14-vehicle-transfer/logs/frozen.json)

- **冻结后只换环境。** 第一遍三条均为 26121401。代码和动作提示词保持不变。完整入画与反超分别计分。三种环境内均未裁切黑车，城市和夜景实际镜头偏高，未验证第 3 秒齐平。
- **按预案停止弯道换种子。** 选第二条给导演看，追赶清楚，黑车是否领先仍受透视影响。三次都出现双黄线隔开银车。后续要用已知轨迹核对相对进度和车道，先解决少量车再扩大规模。
- **两轮新增用量。** 画面修复和跨模板共 11 次，66 秒请求，工作流累计 1977.153 秒，按每作业两张卡折算约 1.098 卡时。

## R01b 的关键决策

[修复片](research/2026-12-14-vehicle-framing/outputs/front-one.mp4) · [新旧同刻对照](research/2026-12-14-vehicle-framing/shots/compare.jpg) · [三车工具](skills/vehicle-chase-h3/SKILL.md)

只挪动尾帧和沿用原首尾图改写调度仍发生左侧裁切。改为三车正面远景、摄影车稍快后，黑车能从后方追过红车而不出画。选中片最小检测左余量 118.27 像素，画面仍有 10 帧不满足双侧各 10% 的构图目标。开发样本里同时变更了多个因素，尚不能把效果归因到单个参数。

## R01 的关键决策

[首尾帧六秒版](research/2026-12-14-h3-vehicle-baseline/outputs/c-26121403-6s.mp4)　·　[同刻对照](research/2026-12-14-h3-vehicle-baseline/shots/compare.jpg)　·　[素材校验值](assets/manifest.md)　·　[复跑说明](research/2026-12-14-h3-vehicle-baseline/REPRODUCE.md)

- **纯文本三次都没有按指定方位和可见性拍完。** 一条近景多车，另外两条黑车实际出现在画面左侧，结尾都挡住红车。三次后停止更换种子。
- **首尾帧能改善这一条的终点构图。** GPT-6.3-Astra 复核第三条后，按画面实际的左黑、中红、右银重新描述运动。只给首帧时黑车没有明确超越，再给第 99 帧作终点时，追平和领先可辨。中段左侧裁切仍明显。
- **验证范围为一个原创场景。** 这次没有使用影片、参考视频、Blender 或训练新模型。没有将单模板样片记为泛化能力。下一阶段比较新尾帧与完整三维预演对中间运动的约束。
- **实际执行。** 两批作业并行运行，五条均有任务回执。工作流合计约 0.511 NPU 卡时。
