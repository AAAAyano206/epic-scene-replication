# P1 · 车与街道能否像一次曝光拍摄

本组只验收静态六角。先在同一真实街段、同一车辆、同一机位下区分底片、原场地反光、车辆部件和路面遮蔽。每次改变一个主要条件，用六张原尺寸图否决。若旧环境残留、玻璃发白、轮组断线、车身与路面亮度不协调或前后深度冲突，保留失败样例，停止扩展。没有进入 P2。

## R78 · 只换成真实街道底片能否解决车辆像贴上去的问题

[弯街 3DGS](proof/r78-base.jpg) · [弯街原底片合成](proof/r78.jpg) · [直街 3DGS](proof/r78-base-lane.jpg) · [直街原底片合成](proof/r78-lane.jpg) · [留出预测](proof/r78-base-test.jpg)

**不能，0/6。** 更换底片后窗沿、路边停车和楼体边线更清楚。前挡与后窗仍像灰片，轮圈不清。直街 03 靠右侧停车过近。真实底片让车身过亮的问题更明显。两版只换背景，车辆、遮蔽、曝光不变。六个原拍摄场地机位上的颜色平均绝对误差（MAE，0–255 越低越好）两次复算为 27.674、27.676，复算不增加独立样本。这不是新街景的真值误差。

### 数据与资产验收

- 使用 [3DRealCar](https://github.com/xiaobiaodu/3DRealCar_Toolkit) 中 2024_08_13_11_04_34 的 113 个训练机位，六个开发留出机位 01、14、24、34、40、74 不参与采样与训练。[输入散列及授权记录](../2026-12-26-unify43/log/capture.json)。保留上一轮 29 万点同车几何、同一套相机与部件代理。无法从外壳恢复完整驾驶舱和底盘。引导词、原片及视频生成时长不适用。
- 使用 [Málaga Urban Dataset](https://w3.ual.es/~jlblanco/datasets/malaga-urban-dataset/) Extract 04，Blanco-Claraco、Moreno-Dueñas、González-Jiménez，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。沿用 [R61](../2026-12-26-observer59/README.md) 的弯街和直街标定。两组 02、08、14、20、26、32 的 800×600 底片只在底片对照路径参与合成，不能再把这些合成图作为街道重建盲测。发布修改后的合成结果，不附外部原图。
- 重新核查了 [MAD-Cars](https://yandex-research.github.io/madrive/)、[EPFL 车展转台](https://www.epfl.ch/labs/cvlab/data/data-pose-index-php/)、[Freiburg 静止车辆](https://github.com/lmb-freiburg/unsup-car-dataset)。能找到环拍或视频，没有核到同一辆车的完整内外扫描、受控多灯、偏振对和漆面实测。[M2AD](https://arxiv.org/html/2505.10996v1) 的多灯 Car 是桌面塑料件。[Stanford-ORB](https://stanfordorb.github.io/) 有多场景光照真值，可参考评测设计。以上均未冒充本车输入。

### 复跑与证据

按 [R71–77](../2026-12-26-anchor71/README.md) 保留同级目录 anchor71、observer59 和 unify43 的代码及私有输入。建立本轮目录，链接 out/carlo、out/data.pt、out/arcwide、out/lanewide，另在 plates/arc 与 plates/lane 放对应标定的街道底片。PyTorch 2.14.1+cu130、gsplat 1.5.3、OpenCV、SciPy、NumPy、Pillow，Python 3.12。运行 `python code/base.py arc` 与 lane，重训部件先验 850 步、种子 1259，权重网络 1450 步、种子 680，漆面贡献阈值 95%。同次缓存以 temp/街段/机位.pt 复用。弯街、直街两项完成，含启动 43、35 秒。[弯街记录](log/report-priorarc.json) · [直街记录](log/report-priorlane.json) · [散列清单](inventory.json)。Codex 目视复核，无人工签收。跨模板待验证。
