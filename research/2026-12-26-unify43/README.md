# P1 · R43 起，同一辆实车的多角度街景试验

**整车资产未过关，P2 保持冻结。** [上一轮](../2026-12-26-capture37/README.md)把街景、材料拆开实验。本轮优先追溯同一辆实体车的相机、照片和几何，保留失败证据。三辆车仅达到车外多角度技术试验的输入条件，驾驶舱、底盘和轮胎内部均不能放行。

## R43 · 四类数据能否在同一个采集编号下闭合

![同一比例投影的三车清单，左侧立面，中间纵剖，右侧是近地面水平投影](proof/geometry.jpg)

**F-150**　优先复核了 [2021 Ford F-150 Hybrid SuperCrew 扫描清单](https://cadgaragepro.com/products/ford-f-150-14th-gen-full-vehicle-f150-21-full/)。供应方描述了车轮、底部、驾驶舱，交付只列一份 STL，站内示例明确标注为渲染。没有取得文件或可对应同一实体的原始摄影。另查 [7V-Scanario](https://github.com/UniBwTAS/7V-Scanario) 和 [Lightpoint 样例](https://www.lightpoint.com/pointclouds/sample)，没有核实到同时满足内外、底部和摄影的完整可用包。没有采购或对外发信。

**换车实测**　从 [3DRealCar 官方下载](https://xiaobiaodu.github.io/3drealcar/download.html) 的分卷按中央目录提取三个独立采集目录，核对文件长度和 CRC，实际读取实车照片、相机参数、深度、网格。原始文件本地隔离。仅用各自的同车数据，未沿用原先的车辆模型，未拼装不同车型的部件。

| 数据卷 | 实体采集目录与检查报告 | 原始 RGB 照片 | 位姿记录 | 精修网格顶点 |
|---|---|---:|---:|---:|
| 200–400 | [2024_04_22_15_36_00](log/audit/2024_04_22_15_36_00.json) | 212 | 1,142 | 114,841 |
| 1400–1600 | [2024_08_06_16_11_09](log/audit/2024_08_06_16_11_09.json) | 161 | 856 | 110,684 |
| 1600–1800 | [2024_08_13_11_04_34](log/audit/2024_08_13_11_04_34.json) | 134 | 738 | 119,404 |

**审查**　用地面拟合、水平连通域及主轴估计隔离车身。第一列是顶点侧投影，第二列显示车身中心两侧各 23 cm 内的点，第三列是离地 6–36 cm 的扫描回波。每个标尺 1 m。右列近地回波主要贴外圈，不能证明车底组件。三车中心剖面都不能支持完整座椅、仪表台与底盘。深色车顶及玻璃存在丢点。统计量不代表部件语义。相机数量也不能代替 RGB 数量。三区完整性通过 **0/3**。不将外观试验计作 P1 通过。跨模板待验证。

黑色封闭轿车三次绕行中有较多完整全车画幅，优先用第三个编号验证外观技术。白车与黑色 SUV 的部分侧面机位裁掉了车头或后轮。品牌辨认仅依据外观。黑车后续使用同一采集的彩色图和配对深度重新建场，不用缺面 OBJ 渲染成品。

### 复现、来源与参与

按上述采集编号把官方各车文件放在工作目录 W 的 cars 子目录。DSH 页面会话做候选调研、编写 parts.py。协调代理核文件、审看环拍、校正 RGB 字段名称并编写剖面工具。三个目录的脚本都返回成功，只有几何诊断图，未训练主车模型。作业于本地 10:04 至 10:20 间交叉执行，包含数据提取与核查，不作纯训练耗时。用户没有参与标注，未做真人盲评。

```bash
mkdir -p log/audit proof
for car in "$W"/cars/2*; do
  python3 code/parts.py "$car" "log/audit/$(basename "$car").json"
done
python3 code/sections.py "$W/cars" log/audit proof/geometry.jpg
```

数据来自 Du 等人的 3DRealCar，按[项目授权声明](https://github.com/xiaobiaodu/3DRealCar_Toolkit)及 [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0)使用。保留来源和采集编号，变更包括选取目录、剔除地面、投影与重新渲染。原图、第三方原始网格、相机和深度文件不对外分发。额外数据见[材料与街道署名](../2026-12-26-capture37/sources.md)。

## R44 · 同一外观场能否支撑六个整车角度

![街景整车六角，低位画幅裁切，原始图见下](proof/r44.jpg)

[固定标定街景](proof/r44-fixed.jpg) · [加密场六角](proof/field-dense.jpg) · [完整街景原图](frames/r44/) · [全部对照](frames/) · [训练留出表](log/field-dense.json) · [输入散列](log/capture.json) · [作业回执](log/jobs.json)

**可同时画全，质感未过。** 同一黑车，正面、前斜、侧面、后斜、正后、对侧各一张。车身边界都在画内。侧面车门像沾灰，玻璃变成乳白色，后保险杠下方悬空，车底投影偏平。保留这些错误作为后续同机位比较基准。拼图只裁取原图 x=36…763、y=248…599 区域，加图外说明。原图为 800×600，未补画。角度是相机相对车体的水平角。六次静态摆车使用不同的街景机位，不能当成沿固定车位绕拍，更不属于动态阶段。

**测量口径**　[黑车](log/points.json)的 134 张 1920×1440 照片按序配对米制深度和 ARKit 相机。依据三维范围自动确定框，[Segment Anything Model 2.1 Tiny](https://huggingface.co/facebook/sam2.1-hiera-tiny) 在 960×720 图上分割，按粗几何重合及置信度选掩膜。检查后去掉 15 个轮廓错误或严重缺失的视角。保留 6 张作评估，其余 113 张的 256×192 深度提供 1,391,461 个采样，约 6.67 mm 体素去重到 1,334,754 个点。留出编号为图序 1、40、34、74、24、14，不参与外观训练或点融合。坐标系取自整车公开扫描，留出不是独立重扫，掩膜也不是人工真值。

**三维高斯泼溅（3D Gaussian Splatting，3DGS）**　用 CUDA 和 gsplat 联合拟合中心、椭球轴、四元数、不透明度与色彩。以固定标定为起点，依次开放相机微调、方向色与曝光、梯度损失。最后两组同时增加点数与步数，不能把差异单归因于密度。每组同一随机种子 434。前四组各 17.4 万点、5,500 步，后两组各 29 万点、9,600 步。仅梯度组、两组加密模型和固定基准进街道对照。训练原图使用预乘透明度，正常查看请用拼图或先做反预乘。

| 车辆原图 | 六张平均轮廓交并比 ↑ | 掩膜内 RGB 平均绝对误差 ↓（0–255） | 街景原图 |
|---|---:|---:|---|
| [固定相机](frames/field-fixed/) | 0.9182 | 25.68 | [固定](frames/r44-fixed/) |
| [调整相机](frames/field-pose/) | 0.9083 | 28.79 | — |
| [增加方向色及曝光](frames/field-dir/) | 0.9085 | 28.31 | — |
| [增加边界梯度损失](frames/field-sharp/) | 0.9085 | 28.20 | [边界](frames/r44-sharp/) |
| [加密方向色](frames/field-dirlong/) | 0.9048 | 28.34 | [加密](frames/r44-dirlong/) |
| [加密及梯度损失](frames/field-dense/) | 0.9052 | 28.12 | [后续共同底座](frames/r44/) |

固定标定的数字最好，但轮辐和前灯明显重影。后续选加密及梯度损失组做细节实验，报告保留它相对固定标定的退步。六张留出参与分支选择，仅作开发验证。跨模板待验证。

**街道**　用[上一轮](../2026-12-26-capture37/)训练的两个 Málaga 街段高斯模型，在每段的 2、8、14、20、26、32 号机位重算彩色、覆盖、期望深度和方向图。没读留出照片作背景。取邻近训练帧的路面法线和高度，在相机系按米放置汽车。六层车身厚度投影估计天空遮挡。当前用车在前方的分层渲染，未处理穿越车身前方的交通。根据深度抽查，[有一张约 3.7%](log/r44.json) 的车像素出现路面或街道深度更近的冲突，轮下必须复核。

**执行**　DSH 页面会话写街景重渲染及地面投影。协调代理检查变换方向，去除会在轮下挖白边的遮蔽剔除，完成训练、摆位、审图。四个分割分片首次因输出形状处理错误退出，修正后 4/4 成功，六次训练 6/6 成功，街道重渲染 2/2、摆位 4/4 成功。各分片 110–113 秒，训练 43–64 秒，摆位 14–16 秒，多卡并行，不能直接累加。共 36 张车辆训练视图及 24 张街景整车图。静态研究无原片、时码、文本生成提示或视频秒数。没有真人验收。

### 复跑 R44

Python 3.12、PyTorch 2.14.1+cu130、gsplat 1.5.3、Transformers、NumPy、SciPy、OpenCV 和 Pillow。以下在私有工作目录运行，code 指向本轮代码，sam 放置上述分割权重，prev 指向上一轮工作目录。分割权重使用版本 de431c4043854a71d8101e17995dfe596bf101a5。报告内的设备序号仅为当时空闲卡的索引。

```bash
python code/prepare.py cars/2024_08_13_11_04_34 car
for i in 0 1 2 3; do python code/segment.py car sam masks "$i" 4; done
python code/fuse.py car masks cache
for m in fixed pose dir sharp; do python code/train.py cache out/$m 174000 5500 $m 434; done
python code/train.py cache out/dirlong 290000 9600 dir 434
python code/train.py cache out/dense 290000 9600 sharp 434
for a in arc lane; do
  model=gs-sky
  if [ "$a" = lane ]; then model=gs-lane-sky; fi
  python code/radiance.py prev/$a prev/out/$model/model.npz out/$a --frames 2 8 14 20 26 32
  cp prev/$a/ground.npz out/$a/
done
for m in fixed sharp dirlong dense; do python code/street.py out/$m out/arc out/road-$m; done
```

街景据 [The Málaga Urban Dataset](https://w3.ual.es/~jlblanco/datasets/malaga-urban-dataset/) 的 Extract 04 双目数据重建。Blanco-Claraco、Moreno-Dueñas、González-Jiménez，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。变更包括重建、相机重投影和加入车身、光照及阴影。

## R45 · 实测材质与逆向光照能消掉多少灰斑

![神经材质与单机位光照，车辆和机位沿用 R44](proof/r45.jpg)

[解析响应](frames/r45-physical/) · [神经响应](frames/r45/) · [另一个车场的解析组](frames/r45-dir-physical/) · [对应神经组](frames/r45-dir/) · [每个方向的测量](log/r45.json)

**结论**　侧窗和车门的灰斑仍在，灯组没有恢复锐度。对固定加密车场、同一张街道、同一个估光网络，只替换材质响应表，六个车身外接框内平均绝对差 **0.562/255**，每张等权，逐通道统计。换光和材质两项合计相对 R44，在透明度大于 0.5 的车身区域均差 **3.945/255**。两种统计区域不同。差值只量化开关效果，不能当作实拍误差下降。留出图拍摄于另一个街区，无法提供本次换光的真值。

1. **实测材料**　复用 R38 拟合的双向反射分布函数（Bidirectional Reflectance Distribution Function，BRDF）。DSH 页面实现半球积分。对蓝金属漆、银金属漆、铬钢、氯丁橡胶各取 96 个出射角余弦，在粗糙微表面分布 GGX 与余弦分布上分别取 192² 个样本。保留关闭神经残差的同参数对照，并用 128² 复算。[结果表](log/response.npz) 由本地和第一台服务器 CPU 独立计算，9.24、12.65 秒，最大绝对差 2.98×10⁻⁸。铬钢残差触及上限，掠射角不宜外推。
2. **同车逆向估计**　协调代理实现局部主成分法线、随角度的 BRDF 及方向光照反演。依据轮心附近半径和亮度近似分配材料。以训练相机方向、已拟合车辆场的方向色相对基色的差异为监督，训练 9→64→64→3 的多层感知机 850 步，每步 8,192 个点，种子 445。网络只估计方向变化量，无法恢复绝对反照率，也无法把旧环境反射从原始颜色中完全移除。这是同车外观场的受约束反演，车漆和橡胶的实测先验取自其他样品。
3. **街景参与光照**　把车中心放回街道相机坐标，将该机位的重建颜色和深度投影到 128×64 经纬图，以车辆场法线和视线查询镜面方向，在近似线性空间替换有界亮度分量。去掉中心 2.8 m 内的数据。单机位约 **11.18%** 的经纬格有直接重建观测，其余插值。经纬格比例不等于立体角，也不代表测到了完整高动态范围光场。

两次神经反演任务在第二台服务器 4、5 号卡执行，各 23 秒，均完成，各出 12 张。没有用户逐图参与或外部盲测。技术试验仍未过整车标准。下一步在三维表面比较不同视角的同一点。跨模板待验证。

```bash
python code/finish.py prev/code prev/out response.npz
for m in dense dirlong; do python code/relight.py out/$m out/arc out/fit-$m; done
```

[MERL BRDF Database](https://zenodo.org/records/8101681)，Matusik、Pfister、Brand、McMillan，*A Data-Driven Reflectance Model* (2003)。材料表和受其影响的渲染及比较图按 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) 发布。变更包含参数拟合、神经残差、半球积分、场景渲染和排版。沿用前述车辆和街景署名。

## R46 · 轮辐和门缝能否从同车可见表面恢复

![R46 主街](proof/r46.jpg)

[第二街段](proof/r46-lane.jpg) · [主组](frames/r46/) · [只换多机位照明](frames/r46-light/) · [单机位照明加表面](frames/r46-single/) · [扩大纹理混合](frames/r46-soft/) · [替代车身场](frames/r46-dir/) · [第二路段原图](frames/r46-lane/)

**审片**　前斜和正侧可辨轮辐分叉、门把手及门缝。正面机盖仍有原拍摄地树影，侧门高光碎裂。车尾玻璃泛白，后轮着地和排气附近的阴影需要返工。第二路段有位置接近路边停放车辆的风险，车身亮度和暗街道不协调。没有将这两组作为成品放行。

**照明对照**　DSH 页面实现多机位深度筛选。第一台服务器 6 号卡用 R42 模型重渲 6 个弯道机位，两机分别处理两个街段。把每个机位的重建 RGB 与深度反投影到同一街道坐标，利用高斯位置作第二次遮挡检查。每个反射方向只保留最前 0.25 m 或 4% 距离带内的样本。可由重建 RGB-D 直接支撑的方向格，弯道平均 [9.80%](log/probe-arc.json)，第二段 [19.61%](log/probe-lane.json)。这套筛选比单机位更严，点云独自提供的颜色不记作观测。弯道数字反而下降，不能说光场覆盖改善。R45 和只换多机位照明组看起来差别很小。

**更换表面采样**　协调代理实现基于图像的渲染（Image-Based Rendering，IBR）。先以同一车身场渲染所有训练相机的遮挡深度。目标像素根据车身深度回到三维车体坐标，再投向 16 个候选相机，剔除越界、掩膜外、低透明度或深度差大于 21 cm 的样本。按视线夹角、画幅边缘和几何误差加权取色。将 R45 的换光增益作用到通过可见性检查的表面上。没有使用留出照片、整车二维贴图或手画修补。每个视角都能变换车体姿态，但材质里仍混有来源照片的反射。

| 对照 | 六个车身外接框平均绝对拉普拉斯响应 | 目视 |
|---|---:|---|
| R45 单机位 | 9.83 | 大面积灰斑 |
| 只换多机位 | 9.85 | 灰斑保留 |
| 多机位 + 宽混合，系数 0.9 | 17.29 | 轮辐可见，车门纹理偏软 |
| 多机位 + 窄混合，系数 4 | 23.76 | 轮辐较清楚，反射像碎线 |

用 OpenCV 对 8 位灰度框做 3×3 十字拉普拉斯，取绝对值均值，再对六角等权平均。高频含有伪影。主组 [99.07%](log/r46.json) 的车内像素至少找到一个合格训练视角，这个数不能代表配准正确率。将以六帧开发留出误差复核。换街段同时换光，不能单独归因。跨模板待验证。

**运行**　第二台机器所有卡已有负载，六次调度因文件锁退出，未开始生成。切换到第一台空闲 6 号卡，分两批执行 4+2 组，23 秒与 17 秒，保留 36 张原图。另有一次弯道重渲 14 秒，光照汇聚耗时见 probe 日志。生成任务成功和画面通过分别计数。无用户逐图参与、无真人验收。

```bash
python code/multicam.py prev/arc prev/out/gs-sky/model.npz out/arc/multi
python code/multicam.py prev/lane prev/out/gs-lane-sky/model.npz out/lane/multi
for args in 'multilight 0 1' 'texture 4 1' 'single 4 0' 'soft 0.9 1'; do
  python code/surface.py out/dense out/arc out/fit-dense out/$args
done
python code/surface.py out/dense out/lane out/fit-dense out/side 4 1
python code/surface.py out/dirlong out/arc out/fit-dirlong out/projdir 4 1
```

## R47 · 表面深度平滑和半球阴影能否让轮胎落地

![R47 六个方位](proof/r47.jpg)

[平滑深度](frames/r47-depth/) · [再收紧边缘](frames/r47-edge/) · [再换半球照明遮挡](frames/r47/) · [另一街段](proof/r47-lane.jpg) · [六张开发留出逐帧误差](log/holdout.json)

**目视**　R46 的实心黑垫消退，正侧轮下的接触更集中。后斜车尾与地面间仍有漂浮感，正后窗过亮，对侧出现旧环境纹理。车轮轴心和投影只来自车身高斯几何，没有胎体力学、可见刹车内部或独立底盘扫描。无法验证驾驶舱。六角联合未通过。

**拆开检查**　先在目标深度上按覆盖度和局部方差平滑逆深度，9×9 邻域，角度权重系数取 5，单独过滤换光增益。第二组仅令覆盖度两端更明确。第三组更换地面遮蔽算法。DSH 页面编写的 receiver.py 在实车点云上分 10 个高度层，将 128 条按余弦采样的天空方向投向地面，积分透射率。协调代理完成投影、接入、对比和审片。使用同一三维车场，另一街段只作迁移检查。

**反例**　用完全相同的原采集留出机位，不换光、不放街道、不硬化轮廓。掩膜内 RGB 平均绝对误差越低越好。R44 为 **28.12**，R46 为 **29.68**，新方法的 1.4、5、16 三个权重分别为 **29.49、30.58、31.50**。锐化主观观感与还原误差不一致。5 的展示组仅作诊断，不能据高频细节宣布超过 R44。跨模板待验证。

本轮第一台 6 号卡首次验证缺少留出文件，12 秒退出。将六张留出图送到评估位置后重跑，18 秒完成留出与两组图片，另外 17 秒出两组半球阴影。共 24 张主图，原样保留。用户未参与标注，未做人群测试。新假设是把颜色选择从固定角度权重改为训练数据内部交叉验证学得的权重。

```bash
for t in test depth edge sun; do python code/refine.py out/dense out/arc out/fit-dense out/$t $t; done
python code/refine.py out/dense out/lane out/fit-dense out/alternate alternate
```
