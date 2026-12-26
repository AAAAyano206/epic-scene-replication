# P1 · 从 R51 开始检查整车结构、玻璃、车漆与轮胎

**P1 未通过，P2 冻结。** 先检查同一结构能否同时解释驾驶舱、车底、玻璃和轮区。上一轮的[同车外观与两个街段](../2026-12-26-unify43/README.md)保留。更换车型的原因是原外观场缺少独立舱内与车底。不同车辆不拼接成一辆有实测证明的扫描车。

## R51 · 同一个分件模型能否独立显示驾驶舱与车底

![修正机位后，两排座椅、左侧方向盘、底部、轮区和外观](proof/r51.jpg)

[首批错误取景](proof/r51-initial.jpg) · [首批六图](frames/r51-initial/) · [返工六图](frames/r51/) · [结构统计和关键部件范围](log/mesh.json)

**能显示主要结构。** 正前排有独立座椅、头枕、仪表台和方向盘，方向盘中心位于车身中线左侧约 36 cm。底部可见前副车架、地板、油箱、排气路径与四轮。初次取景挡住驾驶位并裁切底部，第二次对座椅和仪表台分层、改俯仰及画幅，同时降低棚灯过曝。第二组使用 AgX。两组是诊断图，不能作为单变量材质对照。第二组 04 暂时隐藏了窗片以核查舱内，02 为分件视图，05 为轮区静态特写。均来自同一套几何。玻璃夹层的光学等效、胎体结构、内饰面料、底盘紧固件和光照还未验收。

### 资产及署名

- 主资产来自 George Mason University 的 Center for Collision Safety and Analysis（CCSA）。[2012 Toyota Camry 详细有限元模型 v5a](https://www.ccsa.gmu.edu/models/2012-toyota-camry/)及[原始技术报告](https://www.ccsa.gmu.edu/wp-content/uploads/2016/06/2012-toyota-camry-tech-summary-v5.pdf)记载了同一实车逐件拆解、扫描、测厚、材料归类和网格化。取回官方档案后核 SHA-384 与 ZIP 校验。只公开独立生成的研究图、转换程序与统计。模型原始文件、报告、车辆识别码及第三方照片不入库。使用 CCSA 所要求的来源署名。未获得原始激光点云、贴图或同一车架号的标定摄影，不据此宣称完整光学扫描。
- 还取回 [2015 年基线版本](https://www.ccsa.gmu.edu/models/2015-toyota-camry/)，SHA-384 与官方说明一致。该模型通过 2012 版修改部分结构得到，不能算第二辆完整实扫。查过 [2014 Accord](https://www.nhtsa.gov/crash-simulation-vehicle-models)，本机未取得其官方主文件。[2012 Camry LE 的 NCAP 实拍报告](https://nrd-static.nhtsa.dot.gov/reports/vehdb/v00000/v07500/v07520R001.pdf)为另一辆车，只用于核查，未进入图像渲染。型号相同不代表同一实体。
- LS-DYNA 输入含 1,086 个部件定义、2,255,339 个节点、2,032,594 个壳单元和 218,785 个实体单元。抽取实体外表面和壳，过滤退化面，1,068 个部件贡献 4,282,036 个三角形。梁、连接、点焊、约束和接触卡未求解。玻璃用中面加厚，避免三层重复光学面。轮胎以外层作为可见表面。有限元结构只用于结构读取和可视化，未运行整车有限元动力学。
- DSH 页面给出的初始规则把 .1 后缀当成重复件，并据两项同名右灯推测左灯缺失。复核三维范围后发现后缀也可能是另一侧座椅，两只灯实际分居左右，已修正。后视镜和格栅没有查到独立记录。

### 执行与复现

DSH 页面会话做资料核对、部件分类、玻璃、车漆与轮胎算法，协调代理负责核查、解析网格、搭建场景、调度、审图和返工。无用户标注、无真人验收、无视频生成，跨模板待验证。渲染使用 Blender 4.5.3 LTS、Cycles、单卡 OptiX，随机种子 510。两台服务器的两个初始任务均因轮胎日志字段重复退出。修正后 24 采样两批各 28 秒，返工 32 采样两批 62 和 26 秒，生成 12 张 1200×720 PNG。时长见[逐作业回执](log/jobs.json)，设备号为各自机器的本地序号。静态实验无原片、时码、视频秒数及文生图提示词。

在私有工作目录 W 内运行，code 目录对应本实验脚本。准备 Python 3.12、NumPy、OpenCV、Blender，每进程仅暴露一张空闲 GPU。复现诊断需要按组分配对应角度，以下命令也可单卡顺序运行。

```bash
python code/decode.py 2012-toyota-camry-detailed-v5a.zip car
blender -b -t 4 --factory-startup --python-exit-code 1 -P code/scene.py -- out/audit audit 1,2,3,4,5,6 24
blender -b -t 4 --factory-startup --python-exit-code 1 -P code/scene.py -- out/verify verify 1,2,3,4,5,6 32
```
