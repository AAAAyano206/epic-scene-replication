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
