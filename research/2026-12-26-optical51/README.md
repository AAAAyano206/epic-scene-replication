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

## R52 · 玻璃出现反射后还能看清驾驶舱吗，漆面能否摆脱原场景残影

![R52 补外饰后的六面](proof/r52.jpg)

|分支|保持相同机位的变化|可见现象|
|---|---|---|
|[直通](proof/r52-through.jpg) · [原图](frames/r52-through/)|薄色透明，16 采样|正面能直接看到头枕，侧窗像拆了玻璃|
|[折射](proof/r52-glass.jpg) · [原图](frames/r52-glass/)|只换成双界面，16 采样|前窗出现天空反射，侧窗却形成灰绿色整块，遮掉座椅|
|[漆面分离](proof/r52-paint.jpg) · [原图](frames/r52-paint/)|只换为去高光基色，16 采样|车门更深，侧面反射依然均匀，未恢复建筑线条|
|[外饰返工](proof/r52.jpg) · [原图](frames/r52/)|补镜壳、把手、格栅及牌照座，20 采样|轮廓更容易辨认，前灯依旧像白板，轮毂还是裸钢圈。多项变化仅作复核|

前两次对照采用 5 mm 前挡、4 mm 侧窗的加厚网格。直通对照不计算折射。另一组用折射率 1.52、粗糙度 0.014 和八次透射上限。先按菲涅耳反射与吸收计算平板的[六个入射角](log/glass.json)，用正入射透过率估算双面滤色，再交给 Cycles 追踪弯曲玻璃的进出光线。简化了斜入射时的体吸收和真实夹层。远处透过窗户的物体来自环境球，不能保证与活动街景逐点重合。

[实拍漆面实验](log/paint.json)从 Du 等的 [3DRealCar](https://xiaobiaodu.github.io/3drealcar/download.html) 上一轮黑色轿车采集 2024_08_13_11_04_34 取样，使用[上一轮配准的神经外观场与法线](../2026-12-26-unify43/README.md)。90 个拟合机位、23 个复核机位。1,473 个车门候选中，956 个点提供 16,057 次有效拟合观测。4,011 条复核光线上，逐点均色与分角度模型的平均绝对误差分别为 **10.67 和 9.48**。这些机位已参与上游重建，只能衡量同车反射近似，无法证明跨车还原。新车只接收混合色或分离后的基色中位数，统一乘 2.25，再用清漆层重算高光。没有把供色车的倒影贴到 Camry 上，也没有标定这辆 Camry 的原厂色。

街景沿用 [Málaga Urban Dataset](https://w3.ual.es/~jlblanco/datasets/malaga-urban-dataset/) Extract 04，Blanco-Claraco、Moreno-Dueñas、González-Jiménez，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。三维高斯泼溅（3D Gaussian Splatting，3DGS）街段重建、重投影，叠加光追车辆和接触阴影。街景 800×600 的 720×405 区域放至 1440×810，整车按 1440×810 渲染。取地面法线和高度对齐，同一车辆依次朝 0、45、90、135、180、−90 度，背景沿街道第 2、8、14、20、26、32 站采样。**这是六次虚拟摆车，不能当成同步六机位实拍。** 场外方向用 128×64 观测和拟合天光补齐。24 张均完成，八个渲染批次各 28–389 秒，材料作业 23 秒。DSH 页面负责玻璃、分离算法和外饰生成，协调代理执行接线与对照审片。未通过。

在与上一轮私有产物 unify43 同级的 W 下，使用上轮 PyTorch 与 gsplat 环境执行前处理。后续相同命令替换输出目录、模式和采样数。

```bash
python code/measure.py
python code/plates.py arc
python code/plates.py lane
for mode in control clear separate trimmed; do
  n=16
  if [ "$mode" = trimmed ]; then n=20; fi
  blender -b -t 4 --factory-startup --python-exit-code 1 -P code/scene.py -- out/$mode "$mode" 1,2,3,4,5,6 "$n"
done
```
