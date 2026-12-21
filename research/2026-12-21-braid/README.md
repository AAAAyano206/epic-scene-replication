# 《双索 · 东口》五分钟剪辑与碰撞返工

[播放完整影片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-braid/outputs/braid.mp4) · [原生碰撞母片](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-braid/outputs/h3-120.mp4) · [五倍慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-braid/outputs/h3-slow.mp4) · [双机位复核](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-braid/outputs/sync.mp4)

**整片 05:00，04:28.042–04:33.792 为不切镜的碰撞。** 两台皮卡拖空金库吸引追兵，东口检查站放走装钱的货车。[剧情和人物](story/README.md) · [终章剪辑表](edit/cuts.tsv) · [全片抽帧](story/delivery.jpg) · [终章每镜首中尾一](evidence/review-1.jpg) · [二](evidence/review-2.jpg) · [三](evidence/review-3.jpg)

## 本轮结论

[问题与否决项](plan.md)里的交付时长、曝光对应和运动改进达标。**实拍质感未通过**。追车过路牌时能看到喷水和物件飞散，但转到 04:28 主镜后，钢索偏细、车漆干净、路边立柱重复，警车倒扣后门板仍过于完整。04:33.792 切到桥上，车尾与光线还有差异。原片中街面纵深、前景掠过的速度和碰撞飞散物的体量更有说服力。近景街道、车身材料破坏及跨镜车型仍需返工。

- 镜头先按 [Foundry](../2026-12-21-foundry/README.md) 前 5,680 帧和 [Recoil](../2026-12-21-recoil/README.md) 终章 1,520 帧组装。替换终章第 753 至 890 帧，重编章节交界、字幕和音频。早期 236.67 秒未重生成。镜头组装与画面生成分别计时。
- 物理世界沿用 Recoil，480 Hz 积分后以 120 Hz 采样。第 72、86、124、177、203、555 帧分别发生接触、抬轮、侧翻、车顶触地、倒扣和停稳。主镜与高机位读取同一世界和修正后的 37 点索线，挂钩位置锁定，恢复原来最多缺失的 1.113 米松弛长度。中心线最低 3.5 厘米，距警车包围盒最小 41.64 厘米。高机位加亮加粗供核对。索形是几何修正，未把线段的碰撞力重新反馈给车辆。[主镜数据](evidence/cables.json) · [高机位数据](evidence/high.json) · [双机位画面](evidence/sync.jpg)
- [底盘和车壳](evidence/steel.md)替换 18,498 个底板顶点，增补 8,180 个三角形，包括纵梁、横梁、传动、排气和车顶弓梁。降阶安全舱模型给出左右 11.71 和 9.85 厘米的峰值位移。新增零件跟随形变，未验证真实同车型焊点、材料屈曲或断裂，也没有新增构件反力回传。玻璃有断口和二次碎片，粒度及运动仍为近似。[结构记录](evidence/structure.json) · [车壳检查](evidence/clearance.tsv)检查 690 帧变形后的网格顶点，未检出进入金库包围盒或路面的采样点，最低离地 1.04 毫米。顶点检验不能排除面与面的穿插。
- [三维高斯泼溅（3D Gaussian Splatting，3DGS）](splat/README.md)复用 City of Helsinki 的 Helsinki 3D+ 2017 航测网格，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 署名。对 889,658 个高斯重新选址、投影、深度遮挡、材质合成并重绘。投影覆盖从 15.68% 到 29.59%，均为遮挡前统计。最近观测 36.78 米，实际街边仍含程序几何，无法当成完整街区实测重建。
- 比对输入为用户本地 BV1W6yHzhEDa，852 × 480，670.33 秒，重点复看约 02:43–03:09，SHA-256 为 `2ee8658cd58c83166d0b53c8514c866254d1dd6cd57928173a866530a22a0982`。只供私下比较，不进入本轮训练、生成和发布。原有项目资产、音乐及生成素材见前述来源和 [Parallax](../2026-12-21-parallax/README.md)。本轮直接输入的散列见[影片输入](evidence/sources.json)和[剪辑来源](story/delivery.json)。

## 重绘与退回

1. 保持轨迹和相机相同，先在三张空闲 GeForce RTX 5090 上比较单帧亮度校正权重 0.32、0.61、0.86。另两张空闲卡分别尝试 MiniMax-H3 fl2va 第 1、2 窗，两个任务在引导读取阶段阻塞，停止后没有可用片段。其余卡已有任务，不占用。保留[镜头提示词](prompts/lens.txt)、[动作提示词](prompts/beats.txt)和[五窗设置](prompts/segments.json)。窗口设置不能当作完成记录。
2. 在三张卡上用同一条已生成的 H3 画面和相应物理引导训练[三帧残差网络](worker/student.py)。中心帧和相邻帧亮度变化作输入，网络只输出当前时刻的颜色残差。种子 18483，1,201 步，时序损失系数分别为 [0.05](evidence/soft.json)、[0.35](evidence/medium.json) 和 [0.95](evidence/firm.json)。前一次启动因驱动等待中断，恢复后重新完成三组。每组训练 17.90–18.05 秒，渲染约 5 秒。运动块误差在 4 像素以内的比例为 97.29%、97.43%、97.49%。训练、选型和评估均为同一路径，跨模板待验证。
3. 初剪采用 0.95 模型和 0.61 亮度校正，按相同时刻保留旧 H3 外观。修改区域、索线和轮廓优先从新帧推断。[初剪](takes/first-120.mp4)偏绿，车底过暗，侧翻阶段 1.061 像素，劣于当次校正前的 1.004 像素，退回。第二遍在三维材质里调整皮卡漆面、尾门、底盘及倒扣后天空反射，用新位置的城市投影重渲染 690 张，再以选中模型推断 5.79 秒。[同刻外观迁移](edit/transfer.py)的旧残差平均权重为 35.87%，使用 [0.86 校正](edit/register.py)。最终碰撞段的 H3 外观来自上轮同机位素材和本轮训练的小模型，未声称新跑了整段大模型。
4. [运动明细](evidence/motion.md)按解码后的高置信移动纹理块比较各自引导，上一轮均差 2.152 像素，本轮同刻迁移后 1.102，校正后 **0.619**，侧翻到倒扣 **0.533**。块匹配精度为 4 像素，均值不代表逐点亚像素跟踪能力。重绘越接近物理渲染越易取得好分数，写实程度独立判断。[同刻对照一](evidence/h3-comparison-1.jpg) · [二](evidence/h3-comparison-2.jpg)
5. [全片解码](story/delivery.json)共 7,200 帧、24 帧每秒、1344 × 588、48 kHz 双声道，无相邻完全重复帧。[母片校验](evidence/h3-media.json)显示碰撞为 1344 × 624、120 帧每秒、5.75 秒，690 帧各异。慢放重设时间戳至 24 帧每秒、28.75 秒，解码逐帧一致。正片每五帧取一，138 张在最终文件[逐帧对照](evidence/master-check.tsv)，最大单帧平均绝对通道差 2.362/255。无插帧、抽取慢放或光流变速。高机位独立列出，不剪入正片。

## 运行与边界

依赖项目已有的非公开资产缓存、Recoil 求解、Parallax 配准数据、Python、NumPy、OpenCV、ModernGL、PyTorch 和 FFmpeg 9.1。以下是保有项目缓存时的复核顺序。公开仓库提供视频及脚本，未分发原始模型权重和外部受限数据。

- 运行 `stage/structure.py`、`splat/prepare-city.py`、`stage/shoot.py`、`stage/high.py`、`stage/clearance.py`。用 `splat/corridor.py`、`splat/alternate.py`、`stage/relight.py` 和 `stage/print.py` 重投影、对比和渲染。主镜初稿用时 44.34 秒，高机位 30.63 秒，第二位置投影 48.38 秒，终剪物理渲染 36.61 秒。
- 在独立 GPU 工位用 `GUIDE_PATH=outputs/print-120.mp4 python worker/student.py print replay firm` 重放权重，将新生成的 `outputs/print.mp4` 放到实验的 `takes/`。运行 `edit/transfer.py print`、`edit/register.py .86`、`edit/picture.py` 和 `edit/sync.py`。从仓库根目录执行 `bash research/2026-12-21-braid/story/build.sh`。
- 在相同 GPU 工位使用 `GUIDE_PATH=outputs/print-120.mp4 python worker/flow.py raw-120 h3-120`，把运动表从 logs 送回 evidence。运行 `edit/outline.py raw-120 h3-120`、`edit/report.py`、`edit/h3-check.py`、`edit/review.py`。首遍三组模型各 5.75 秒，选中模型复跑 5.75 秒，独立新增碰撞时长仍为 5.75 秒。
- 用户本轮无需画罩或选种子。代理负责镜头审阅、资产整合、街区选址、编排及退回，程序执行求解缓存读取、渲染、训练、剪辑和验证。没有独立 GPT-6.3-Astra 或真人盲审记录。实付与设备摊销未知，不能计算与每秒十万元的成本比。新增实拍级合格时长 **0 秒**。取得同车型破坏件、同地近景多视角观测或在同一碰撞时间轴上通过重绘复核后再升级结论。

## 直接重绘复测与退回

[播放同帧三栏慢放](https://media.githubusercontent.com/media/AAAAyano206/epic-scene-replication/main/research/2026-12-21-braid/outputs/comparison.mp4) · [三处关键帧](evidence/comparison.jpg) · [未校正片段](takes/pass2.mp4) · [校正候选](takes/rail2.mp4) · [配对比较](evidence/paired.json)

完成上面的整片后，又复核了一条新生成的 H3 片段。把并发的两份大模型降为单卡单副本，对原始引导改用内存映射。重试第 2 窗，连续帧 133–290 共 158 张，在第 2 号卡完成。首尾图加每帧的结构、轮廓、近地带、钢索和深度条件，使用初剪前的 `guide-120.mp4`。MiniMax-H3 fl2va，1344 × 768，种子 9652243，6 步，流偏移 3.8，锚定下限 0.59。编码为 47 个潜在时刻。设备号以实际重试为准，计划中第 2 窗原分配到第 3 号卡。累计两次提交中断，一次重试生成成功，直接重绘内容未通过一次，未替换正片。[实测 225 秒](evidence/jobs.json)，相当于 1.317 秒动作，24 帧播放为 6.583 秒。服务启动及预热另计。设备已释放。

- 第 177 帧车顶接地时，直接输出省掉了玻璃与路面的部分亮点。第 203 帧触地反光变成一片雾。第 249 帧底盘纵梁与排气件变暗。[直接输出测量](evidence/pass2-test.json)有 98.63% 强边缘在邻域内找到对应，但运动块仅 90.98% 误差不超过 4 像素。
- 试用 `edit/retake.py` 只移入警车内部的同刻材质变化，保留第二遍的街区、车壳轮廓和索线。以终剪物理图和两种候选都可辨的 8,512 个警车运动块比较。正片均差 0.714 像素，新候选 0.857。车顶触地到倒扣区间共 2,074 个共同样本，从 0.716 增至 0.994。**退回替换**，正片、母片、慢放及双机位保持同一选片。
- 重放检查时从 `.runtime/braid/masks.npy` 取 `[133:291,:,:,0] == 204`，以键名 `police` 存入工位 `clips/police.npz`。执行 `worker/paired.py` 比较共同有效块，`edit/compare.py` 导出同刻固定裁切。三栏 158 帧逐帧解码，没有相邻重复。片段城市层的署名、许可和改动沿用上文。
