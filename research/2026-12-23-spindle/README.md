# Spindle 第一轮 · 同一场景的车辆、钢索与分区车损


**最新第五轮**　[S 原速](outputs/seam.mp4) · [四倍慢放](outputs/seam-slow.mp4) · [同步对照](outputs/final-slow.mp4) · [最终判定](finish.md) · [无辅助翻滚的路墩对照](free/outputs/kerb-slow.mp4)。下文记录第一轮，后续已去掉翻转辅助。整镜仍未通过。

[J 摄影引导原速](outputs/pillar-guide.mp4) · [四倍慢放](outputs/pillar-guide-slow.mp4) · [双机位三维求解](outputs/witness.mp4) · [120 帧逐帧慢放](outputs/witness-slow.mp4) · [H/I/J 同刻对照](outputs/solve.mp4) · [对照慢放](outputs/solve-slow.mp4) · [局部慢放](outputs/solve-detail-slow.mp4)

**门皮塑性状态在侧挤结束后保持，四根顶柱在落地后独立压短。三维解仍需绊轮触发的外加翻转力矩。摄影画面采用原有底片与局部投影，不能把三维解的精度等同于最终观感。** [开工约定](plan.md)

## 看点

- 这四秒的第 12 帧附近发生侧挤，约 F13.4 触及路墩。F16.6 后金库不再给左门施压，门的永久压入量保持在 181.7 毫米。F39.4 左右车顶首次承载，随后短暂卸载、再次落地。四柱残余缩短依次为 93.0、5.1、159.6 和 27.0 毫米。数值都是代理结构的求解结果，没有做同车型材料标定。
- 从 F40 到 F95，金库相对警车的纵向中心距从 3.12 增至 23.86 米。这不是保险杠净距。F48 到 F95 警车继续向前 18.83 米，末段纵向速度约 4.97 米／秒。参见[物理核查](evidence/check.json)、[逐时刻状态](evidence/states.csv)、[接触力与位置](evidence/contacts.csv)及[塑性增量](evidence/yield.csv)。
- 看[诊断片](outputs/witness-slow.mp4)时，左侧看牵引力与相对位置，右侧看倒扣接触。橙色竖针底端是求解触点，蓝色为历史。两个视角由同一组 480 个姿态绘制，简化几何只用于核查。慢放仅改时间戳，解码帧哈希一致。
- 引导片用项目原创 [Fulcrum F](../2026-12-23-fulcrum/outputs/fold.mp4) 的完整 0–95 帧作为共同底片，24 帧／秒，1344 × 624，静音。比较片第一行是[上一轮 H](../2026-12-23-fulcrum/outputs/fleck.mp4)，第二行是 [I 引导](outputs/inertia-guide.mp4)，第三行是 J 引导。I 和 J 仅有新车顶局部压缩投影开关的区别。H 与新版本间有多项变化。两版都保留底片原有翻滚、摄影和损伤。未输入外部电影画面，无新付费素材。

## 三维解如何进入画面

1. [MuJoCo 求解程序](programs/world.py)和[场景](evidence/model.xml)包含六自由度警车、六自由度金库、两辆平面运动牵引车、两条只承拉的弹簧阻尼索、路墩、地面、简化轮胎、门皮与四个可压缩支点。钢索反力施加到两端，偏心牵引影响金库转动。支点缩短改变下一步接触，法向力和滑动摩擦反过来改变姿态和速度。1,440 Hz 积分，每 12 步记一次。门皮只允许金库接触期间积累塑性压入，顶柱只允许相应地面接触时累积。卸载保留塑性变量，仍允许弹性恢复。没有使用整车有限元。
2. 第一种短路墩正面卡轮导致速度过低，改成长路缘侧面。无额外助力版本车身没有翻过去。选用绊轮后持续 0.205 秒、峰值 49 千牛米的半正弦外力矩模拟特技翻车辅助。没有把它解释成被动碰撞。第二台服务器用 CPU 跑了 [16 个物理对照](evidence/sweep.json)，含零力矩、不同辅助强度、刚度和摩擦，基准结果与本地汇总一致。摩擦系数从 0.44 变到 0.54，F95 纵向速度从 6.04 降至 3.83 米／秒。
3. [门皮](programs/skin.py)从 F25 至 F43 携带 F31 的折痕细节，保留每帧光照与轮胎遮挡。物理解控制冻结资格，画面纹理取自底片。[投影](programs/projection.py)用世界触点、同一快门区间的支点力和车速控制粒子与湿路反射，低于 500 牛的支点不发射。用本镜已测的车顶边缘和局部投影比例配准，未完成全相机标定。J 把支柱压缩投到窗框，保留接地边界。
4. [远景](programs/convoy.py)以 F40 之后新增的纵向间距调节后段透视。重叠期保留底片，F68 后逐渐增强。第一版重复投影产生[双金库](evidence/rejected-overlap.jpg)，已否决。修订后保留一份远景，但补出的护栏、灯杆仍有拉伸，拖车偏小。实际成片底图未完全由三维解重建。
5. [I 慢放](outputs/inertia-guide-slow.mp4)与 J 的旧伤检查均为 6/7 次可靠，边缘变化斜率 0.136，低于原门槛 0.15。J 最亮橙光距预计支点中位数 6.25 像素，超过 30 像素一次，全卸载时亮斑为零。F49–56 窗框上下相对变化比 I 多 6.93 像素。F84–95 车路相对运动 I 为 10.40，J 为 9.63 像素／帧。屏幕读数不能反算世界速度和受力。车顶压痕可读性尚不足，暂不扩片。

## 复跑与投入

在本目录用 Python 3.11、MuJoCo 4.2.0、NumPy 执行 `python programs/world.py 49000`，再运行 `python programs/sweep.py` 可输出对照。另需 OpenCV、Pillow、FFmpeg、项目内原始底片和前序实验数据。先执行 witness.py、projection.py、check.py，再运行 `python programs/measure.py inertia-guide pillar-guide`、`python programs/aperture.py inertia-guide pillar-guide`、Coast 的 motion-check.py 和 `python programs/review.py solve`。复跑目录应与发布目录隔离。中文标签默认使用 macOS 黑体，可指定 FONT。输入及媒体哈希见[摄影核验](evidence/solve-audit.json)、[双机位核验](evidence/witness-audit.json)。

本轮为物理与摄影引导，H3 推理另计。两个引导共 8 秒，一个双视角诊断 4 秒，未计合格时长。两台机器均可访问，第一台两张空闲 RTX 5090 用于随后配对采样，第二台八张卡有其他任务，利用其 CPU 做独立计算。早期试错和预热无精确单项费用。用户无需补素材或标注。代理建模、选参和审片，程序求解、合成并测量。无人工验收，无独立 Astra。跨模板待验证。

[第二轮 · 去掉辅助力矩后的路墩对照](free.md)

[第三轮 · H3 双片同种子对照](model.md)

[第四轮 · 同一无辅助引导下的门皮约束对照](unassisted.md)

[第五轮 · 左门、火星与车顶回弹分层修复](finish.md)
