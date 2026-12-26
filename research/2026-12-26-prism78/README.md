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

## R79 · 以同一组材料参数重建原光和新街景光

[原环境还原](proof/r79-old.jpg) · [去镜面分支](proof/r79-body.jpg) · [原反射单独显示](proof/r79-spec.jpg) · [新光场](proof/r79.jpg) · [新光场旋转半圈](proof/r79-turn.jpg) · [直街新光场](proof/r79-lane.jpg)

在 73,115 个有至少六条有效观测的漆面或玻璃点上，用有效观测的线性 RGB 低分位初始化体色，以部件、空间单元和鲁棒观测损失限制体色吸收高光。方向神经网络拟合原环境辐射，分别学习玻璃和漆面的菲涅尔响应及粗糙度。模型先输出体色、原光镜面项、反射方向和增益。将原镜面项替换为增益乘新街段入射光。目标用 R43–46 估计的多相机环境图，按立体角均值归一到 0.18。无绝对亮度标定。未覆盖区域按原先验保留，因此去镜面分支不等于全车固有色。仅镜面分支的黑色表示没有该项。

|原图与重光照对照|弯街|直街|
|---|---:|---:|
|分解项覆盖的前景权重|49.04%|49.13%|
|原光重建留出误差|29.385|29.385|
|原光换到新光产生的平均变化|3.892|7.015|
|只旋转新光场 180° 产生的变化|3.932|7.986|

变化按 0–255 前景像素统计，表示方向敏感性。**原光重建退步，拒绝用于替换整车。** 前盖与车顶有大量细碎亮斑。镜面变化可以验证，体色仍携带拍摄场地亮度，尤其玻璃透射和镜面项在单光照下不可唯一辨识。原光留出预测与新街道没有同一真值。

运行 `python code/invert.py arc` 和 lane，种子 781、900 步，保留原有几何和机位。DSH 页面实现 factor.py，初次两项在逐点低分位的通道索引处异常，分别运行 15 秒。Codex 修正点索引的广播维度，重试 34、31 秒后完成。[弯街训练及逐角变化](log/report-inversearc.json) · [直街](log/report-inverselane.json)。

## R80 · 用新街道的地面测光，保持 R78 的车身解码不变

[原阴影](proof/r78.jpg) · [分层接地](proof/r80-shadow.jpg) · [再加环境曝光](proof/r80.jpg) · [直街分层接地](proof/r80-shadow-lane.jpg) · [直街测光](proof/r80-lane.jpg)

从车体高度、轮胎接近地面的程度与三维地面接收位置计算近接触和宽遮蔽。以可见路面中间调估算相对灰卡曝光与通道增益，以其倒数约束车身线性亮度，范围 0.24–1.33。背景使用 R78 实拍底片，保持前景解码与轮廓不变。比较分层版与同次测光版，车身绝对变化弯街 25.11、直街 44.83 级。

**曝光降低有效，接地失败。** 直街大多数通道触及 0.24 的下限，路面并不是灰卡。暗街车身不再像白天一样亮，但有些角度底盘下的硬阴影丢失，正后明显悬浮。无遮挡路面的筛选对深度不全的区域太苛刻，不能单独用这版接触阴影。

DSH 页面实现 groundlight.py。运行 `python code/ground.py arc` 和 lane。两项完成，23、24 秒，不训练新权重。输入包含缓存的 R78 前景和原始道路深度。[弯街](log/report-groundarc.json) · [直街](log/report-groundlane.json)

## R81 · 固定部件邻域内的来源，能否恢复前后轮轮辐

[同车基准](proof/r78.jpg) · [只开轮组灯组格栅](proof/r81-trim.jpg) · [各部件开放](proof/r81.jpg) · [直街](proof/r81-lane.jpg) · [留出机位预测](proof/r81-test.jpg)

在三维深度回投后的 14 台候选相机中，以相邻四个像素的部件一致性约束相机选择。六轮软分配、最多两轮离散标签更新，低置信位置退回同次前景。没有在最终图片上手绘轮圈或粘贴轮毂。

|原场地留出预测|基准|仅轮灯等部件|全部件|
|---|---:|---:|---:|
|弯街作业|27.674|28.448|30.267|
|直街复算|27.676|28.450|30.268|

近看灯组边缘和轮辐变得更清晰，侧门有不连续反光，前后轮边缘依旧有锯齿，误差均变高。**否决无条件开放。** 在另一台 5090 独立复算弯街，基准、逆向重建、全部件三项误差分别 27.673、29.386、30.266。两机一致不能当作新模板。

执行 `python code/chooseview.py arc trim`、`python code/chooseview.py arc full`，再用 lane 复算。DSH 页面会话提供 coherent.py，初次四项因 14 个相机的先验张量少一个广播维度退出，耗时 25、25、25、24 秒。Codex 修复维度后，四项正常完成，33、33、32、32 秒。另一机复核三项共 129 秒。[选源记录](log/report-fullarc.json) · [另一台复算](log/fullcheck.json)

## R82 · 把分解结果用于完整街道画面

[接地与部件基准](proof/r82-base.jpg) · [开启换光](proof/r82.jpg) · [直街基准](proof/r82-base-lane.jpg) · [直街换光](proof/r82-lane.jpg)

合并 R78 既有三维接地遮蔽和 R80 天空遮蔽，取两者中较强者，防止阴影重复叠乘。采用 R81 部件摄影结果，目标测光增益先限幅，再取 0.68 次幂。保留其中的摄影信息，用 R79 的新旧线性光照差限制在漆面与玻璃部分。基准版和换光版唯一差别是相对反射传递。弯街变化 2.89、直街 3.49 级，数值仅说明干预确实改变了图像。

**车底接触比 R80 稳定，仍不合格。** 直街侧面离已停车辆太近，另一侧门有破碎高光，侧窗蒙灰。用光照增量保护细节，也会保留原场地的非镜面污染。不能把这个分支声称为完整逆渲染或同车重光照真值。

运行 `python code/integrate.py arc` 和 lane。两个作业各 14 秒，另一台独立弯街复算 20 秒。依赖 base.py、invert.py 和 chooseview.py 的 full 模式输出。[弯街](log/report-jointarc.json) · [直街](log/report-jointlane.json) · [另一台](log/jointcheck.json)
