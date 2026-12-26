# P1 · 同车摄影细节与部件约束

R71 的问题是同一辆实车、同一组相机，原尺寸训练照片比缩图能否降低留出颜色误差，同时改善轮辐和窗框。后续固定同一套高斯几何，检验世界调度、相邻视图共享表面和按部件的来源选择。原始照片不发布，测试机位绝不作为生成参考。六张新观察角度均须通过原尺寸审片，任何一处旧光照错位、门窗熔合、轮毂变形、接地或身份错误均可否决。若分离数据缺口仍在，记录负结果，不进入 P2。

## R71 · 取回相机原图能否消除斑点

[缩图源](proof/r71-base.jpg) · [原图源](proof/r71.jpg) · [直街复算](proof/r71-lane.jpg) · [留出预测](proof/r71-test.jpg) · [分机位数值](log/r71.json) · [媒体散列](inventory.json)

**否决直接升级分辨率。** 同一辆黑车、同一标定和 29 万个高斯点，保持 R67 的表面平滑与方向选择，关闭换光。先在原场地的六个留出机位计算前景颜色平均绝对误差及亮度水平、垂直一阶差分误差（0–255，越低越好），再单独看两条街道的六角合成。留出编号 1、40、34、74、24、14。原始尺寸的摄影投影保留了更多轮辐细线，同时放大了车顶高光错位和后翼子板颗粒。直街第三个角度背景车过近。两种尺寸均为 0/6。

|训练摄影|颜色误差|梯度误差|轮组颜色误差|轮组梯度误差|
|---|---:|---:|---:|---:|
|960×720|32.032|16.454|43.926|28.537|
|1920×1440|33.080|18.776|45.854|32.877|

输入来自 [3DRealCar](https://xiaobiaodu.github.io/3drealcar/) 的 2024_08_13_11_04_34，113 个训练机位逐张匹配[原始散列](../2026-12-26-unify43/log/capture.json)。图像和深度只作本地计算，按[原项目](https://github.com/xiaobiaodu/3DRealCar_Toolkit)的 Apache 2.0 声明记录来源。街景沿用 [R61 的 Málaga 双目重建和署名](../2026-12-26-observer59/README.md)，重建与组合结果和原始底片区分。两条街道对应同一组留出图，不累计样本量。反复看过的六个留出机位是开发验证集。未做新车型盲评，跨模板待验证。

### 同一辆实车的数据核验

|查到的资料|实际可用之处|仍缺的同车证据|
|---|---|---|
|[3DRealCar](https://github.com/xiaobiaodu/3DRealCar_Toolkit)|同一次实车环拍的几何、原尺寸照片、深度、相机参数。已用于本轮|没有可配准的完整驾驶舱、底盘、偏振照和多次独立测光|
|[F-150 扫描目录](https://cadgaragepro.com/products/ford-f-150-14th-gen-full-vehicle-f150-21-full/)|供应方列出整车多部位|未取得可核查的全车原始扫描与同车标定相片|
|[Cornell 材料测量](https://bowers.cornell.edu/computer-graphics/data)、[CarPaint](https://www.johannes-guenther.net/carpaint/)|车漆的双向反射分布函数（BRDF）测量方法与样片|无目标车的漆号、涂层厚度及测量对应关系，未将研究限制资料再发布|
|[ICTPolarReal](https://jingyangcarl.github.io/ICTPolarReal/)|交叉与平行偏振、逐灯摄影方法；官网公开样本|完整库仍待发布，未能核实全尺寸目标车|
|[全斯托克斯环境图](https://huggingface.co/datasets/yongheeoh/penvmap)|天空和建筑方向的偏振与高动态范围实测|独立地点，不能充当目标车的漆面测量或原场地光探针|

### 计算与复跑

在 [R59 工作目录说明](../2026-12-26-observer59/README.md) 的同级建立本轮目录。保留 observer59/code、unify43 的训练照片与道路标定，链接 observer59/out 里的 carlo、data.pt、arcwide、lanewide 到本轮 out。将训练编号对应原图依序命名 raw/native/NNN.jpg。运行 `python code/common.py arc half` 和 `python code/common.py arc native`，直街用 lane。图像渲染为 800×600，留出预测为 640×480。Python 3.12、PyTorch 2.14.1+cu130、gsplat 1.5.3、OpenCV、NumPy、Pillow、SciPy，沿用 R59 固定种子 591 的模型，不训练新几何。无生图提示词、原片或视频。一次缺少上轮依赖，补齐后四项成功，弯街 18、20 秒，直街 24、26 秒。作业空闲卡预检查未通过的不计提交。代理目视复核，未获人工签收。

## R72 · 把清晰表面投影接到 R70 的部件解码器

[原绘制](proof/r72-base.jpg) · [较强回投](proof/r72-hard.jpg) · [限制色差的同次基准](proof/r72-pair.jpg) · [限制色差](proof/r72.jpg) · [直街强回投](proof/r72-hard-lane.jpg) · [直街限制色差](proof/r72-lane.jpg)

训练使用 R70 的部件先验、傅里叶特征和调制网络，850 步、种子 1259。对 56 个训练机位进行邻视图颜色学习，权重网络 1450 步、种子 680。只在高斯前景覆盖超过 0.88 且漆面贡献超过 95% 的像素引入 R67 的平滑深度重投影。两组皆按通过遮挡的机位数和深度误差加权，第二组另外用双曲正切限制每通道的色差。轮组和窗部的锐度不会随之提高，这是这项保护的局限。两种实验使用同次训练的配对基准，不用旧图代测。

|同车留出重建|颜色误差|梯度误差|轮组误差|玻璃误差|
|---|---:|---:|---:|---:|
|强回投基准|27.677|11.487|32.371|29.589|
|强回投|29.443|13.691|32.371|29.589|
|限制色差基准|27.675|11.485|32.367|29.589|
|限制色差|28.457|12.697|32.367|29.589|

**两种均未胜过基准。** 强回投改善门把手和车门轮廓，但正面车盖与后斜车身出现碎点。限制色差减轻碎点，玻璃和轮组仍糊。外观保护区的数值不退化，目测仍有重建痕迹。只控制颜色融合，未恢复内饰。

### WorldMax 的实际调用

本轮使用官方 [WorldMax 固定提交](https://github.com/jankinf/WorldMax/tree/f696d875d90ba75f68060e9cd6ad1e7dd1668b5f)。原版调度模块、页面渲染和测量在本地运行，未改上游代码。Python 3.12 虚拟环境安装 Playwright、Pillow、python-dotenv、httpx、PyYAML、filelock。安装 Chromium 或设置 WORLDMAX_CHROMIUM 指向已有可执行文件。将其 src 加到 PYTHONPATH。

1. 运行 `python code/observe.py arc`。用真实标定、车身坐标、部件、深度和透明度提取稳定表面块，保存本地逐点索引与 [六视角实体快照](log/views-arc.json)。同一车共 2,581 个空间块，视角可见数分别为 267、449、424、446、258、447。训练端与调度端传递快照，不传照片。
2. 运行 `python code/wmplan.py log/views-arc.json work-arc raw/plan-arc.json`，每个静态观察机位提供固定的网页实体快照。WorldMax 的 render.sample_entities 通过浏览器读取实体，schedule.plan 计算交集、权重、依赖和批次。缺少可见性时拒绝退回默认串行。复跑包也保存[弯街调度](log/plan-arc.json)与[直街调度](log/plan-lane.json)。网页只报告预先投影的静态可见性，官方调度器没有做三维光栅化。
3. 运行 `python code/synthesis.py arc hard` 与 `python code/synthesis.py arc bounded`，街段 arc 依次替换为 lane。按照 levels 计算六张图，批次内部本轮逐个计算。R72 只评估不传递外观的分支，下一轮对比同一次作业产生的依赖传递分支。四个作业一次出多版，弯街 35、42 秒，直街 32、32 秒。两次实体测量 23、15 秒。时间不重复累计。

DSH 页面会话完成实车资料核查、三维表面可见性、官方调度接入和独立反射模块。协调代理负责任务设计、代码整合、两机运行、核查和目视审片。未调用 WorldMax 的剧本、视频模型或云端大模型，P1 仍限静态。
