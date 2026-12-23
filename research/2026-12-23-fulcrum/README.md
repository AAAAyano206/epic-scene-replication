# Fulcrum 第一轮 · 压溃和回弹能否传到最终画面

[B 受力版](outputs/load.mp4) · [四倍慢放](outputs/load-slow.mp4) · [三版同步对照](outputs/comparison.mp4) · [对照慢放](outputs/comparison-slow.mp4) · [局部慢放](outputs/comparison-detail-slow.mp4)

**滑行保持，受力版的车身和近地窗框出现可测的相对运动，整镜仍未通过。** 先看 1.5 秒的左门，再看 1.7 至 2.4 秒的车顶和地面。对照画面从上到下分别是上轮 Coast、本轮 A 和本轮 B。三者共用相同的时钟。

| 观察项 | [Coast](../2026-12-23-coast/outputs/glide.mp4) | [A 共同修正](outputs/base.mp4) | [B 受力版](outputs/load.mp4) |
| --- | ---: | ---: | ---: |
| F84–95 车尾与路面相对位移，像素／帧 | 9.99 | 10.48 | 10.64 |
| F31–38 左门可靠配准次数，满分 7 | 4 | 3 | 4 |
| 最亮橙光距有载荷的最近支点中位数，像素 | 23.77 | 6.28 | 3.92 |
| 亮斑距最近有载支点超过 30 像素的帧 | 20 | 2 | 2 |
| 有可测橙光且有支点受力的帧 | 52 | 31 | 28 |
| 全部卸载仍有亮斑的帧 | 3 | 0 | 0 |

- A 与 B 共用新火星、车门纹理和金库遮挡。A 不做新的压溃投影，保留低强度的车顶潜空间约束。B 打开车顶位移和载荷调节。A 与 B 可以检验这组车顶控制的作用。与 Coast 同时改变了多项输入，无法单独归因。
- [A/B 同帧配准](evidence/base-load-roof.json)显示，F39–42、F43–48、F49–56，B 相对 A 的门槛与近地窗框纵向位移差中位数分别为 4.96、3.79、12.07 像素。F49–56 门槛单独移动 12.46 像素，近地窗框仅 0.24 像素。能看出二次下沉，永久折痕的形成仍难以看清。车身相对路面继续前滑，末两帧仍有 5.51 像素的相对运动。
- 发光帧也变少了。模型仍会改变某些火星的形状。上表按同一组投影支点复测三版，不能把投影误差当成真实车顶与地面的距离。F36–38 车门折痕和窗框出现变化，远景护栏局部扭曲。金库逐渐拉远，黄色牵引车仍有较长遮挡。
- 第一台服务器两张空闲 RTX 5090 并行采样，第二台八张卡均有在用显存，使用 CPU 对同一文件另行解码与光流复算。尾段 A 为 10.57，B 为 10.69 像素／帧，和本机相差不足 0.1。两个解码环境的角点筛选不同，未合并统计。[A 复测](evidence/recheck-base.json) · [B 复测](evidence/recheck-load.json)
- 模型提交 2 次，各 269 秒。客户端在像素产出后均报错，同一回执下各核对 331,333,632 字节并恢复完整的 107 帧静音流，未重提。两条可看片共 8 秒，内容不合格 2 条，合格 0 秒，实付未知。代理决定轮廓、受力参数并审片，脚本执行计算、采样、导出和核验。无人类验收。未使用独立 Astra 导演。跨模板待验证。

[A 慢放](outputs/base-slow.mp4) · [A 引导](outputs/base-guide.mp4) · [B 引导](outputs/load-guide.mp4) · [A 原始输出](takes/base.mp4) · [B 原始输出](takes/load.mp4) · [媒体与运行核验](evidence/comparison-audit.json)

## 怎么做的

1. **同一条轨迹。** 取项目原创 [Coast](../2026-12-23-coast/outputs/glide.mp4) 的第 0 至 95 帧，静音，1344 × 624，24 帧／秒。沿用[首图](../2026-12-22-keelson/inputs/hero.png)、[前向速度](../2026-12-22-keelson/physics/hold.csv)与[相机位移](../2026-12-23-coast/evidence/camera.csv)。用户只提供反馈。没有新增外部影片、付费素材或人工标注请求。
2. **车顶和重量。** [支点模型](programs/support.py)用车身升沉、侧倾、俯仰三个自由度和四个承压支点。每个支点计算弹性恢复力、阻尼、屈服后永久缩短及硬化，支点合力和力矩影响下一时刻的姿态。按 1,440 Hz 积分，120 Hz 存表。质量 1,760 千克、接触前向下速度 3.86 米／秒、刚度和阻尼是镜头假设。四个支点的残余压短量约为 82、86、92、84 毫米。[完整数表](evidence/support.csv)。从 F39 开始局部求解，前向速度是外部输入。没有做整车有限元求解，也没有通过测试车标定这些数值。
3. **落地和火星。** [接触程序](programs/contact.py)在原片中取车顶接地边缘，沿车身尺度投影四个受力区。用支点法向力、前向速度、遮挡和曝光估计短促的炽热颗粒。先清除旧橙光，复查时因尾灯被误处理而收小范围。粒子种子为 5601 加帧号。[发射记录](evidence/emitters.csv)只描述引导。车顶和窗框的位移由四支点结果驱动，车尾大部分按刚性移动，靠近地面的窗口局部缩短。像素换算是机位估计。
4. **金库遮挡。** [深度分层](programs/depth.py)把车队向消失点投影，警车在近层遮住远处金库。用本镜首帧补足被轮胎挡住的箱面。试过单独平移箱体，轮胎被切破，已在采样前退回。摄影机和街道只有近似深度，无法从这个镜头证明金库实际净空。
5. **左门旧伤。** [车门控制](programs/door.py)把 F31 已有凹痕作为参考，按车身锚点运输空间细节，保留当帧曝光并避开新遮挡。F35 起介入，F39–42 淡出。中间试排一度有六次可用配准，最终编码的两条引导只有三次。以实际生成片另行裁定。
6. **模型内部。** [引导生成](programs/condition.py)将受力位置放入 107 帧接触图中。MiniMax H3 的 FL2VA 模式通过 SGLang 采样，种子 9652259，14 步，流偏移 3.8，锚定 0.96。[提示词全文](programs/shot.txt)。第 2 至 12 步在第 12、24、36 层改写 190 个注意力位置的值向量，第 3 至 12 步操作 760 个潜空间位置，其中左门 180 个。沿用 [Stanchion 部件操作](../2026-12-22-stanchion/retake/operator.py)和[局部预测修正](../2026-12-22-stanchion/retake/material.py)，未训练权重。没有让扩散模型输出反过来修改受力解。
7. **如何否决。** 先按[开工约定](plan.md)复核。车门用 [G12 原检查](../2026-12-22-foundry/g12/old-surface.py)，五次可靠只够判断，仍需边缘变化合格。火星检查只看规定窄带里最强橙光距最近受力支点的像素差，亮斑缺失不算零误差。四个支点都卸载时的亮斑单列。窗框用同帧特征点估计窗框上、下两个区域各自的纵向差异，再计算相对值。遮挡、接缝和反光会污染这些量。[火光与旧伤](programs/measure.py) · [窗框](programs/aperture.py) · [滑行](../2026-12-23-coast/programs/motion-check.py)

## 复跑

沿用 [Foundry 工位环境](../2026-12-22-foundry/worker/README.md)和 [Coast 运行方式](../2026-12-23-coast/README.md)，需另备 MiniMax H3、SGLang、CUDA、PyTorch 与模型权重。本地需要 Python 3.11 以上、NumPy、OpenCV、Pillow、FFmpeg 和 ffprobe。非 macOS 可用 FONT 指定中文字体。先获取 Git LFS 大文件。以下从本目录运行，重建会重写本地同名文件。

- 先运行 `python programs/support.py`、`python programs/condition.py`。各自独立的工位以 base 或 load 代入 N。将 N-guide.mp4 和 N-end.png 分别放到 clips/N.mp4 和 clips/end.png，三份同名 npz 放到 clips 目录，operator.py 改名为 N.py。将 shot.txt 复制为 prompts/timing.txt。保持 worker 版本和输入哈希可追溯。[A 清单](evidence/base-inputs.txt) · [B 清单](evidence/load-inputs.txt)
- 工位用 prepare.sh N、job.sh GPU编号 N N 9652259。各导出 107 帧的原始流，取前 96 帧上下各裁 72 像素。编码用 libx264、fast、CRF 14、yuv420p。各生成任务独立保存回执、原始流和输入哈希。技术失败先核对原任务。
- 分别执行 `python programs/measure.py coast base-guide load-guide base load` 和 `python programs/aperture.py base load`。逐条运行 Coast 的 motion-check.py，参数为视频路径、--label N、--output-dir evidence。最后 `python programs/review.py comparison` 生成四倍慢放、全景和局部对照。局部对照在 F39 由车门切到接地区，原速整镜没有切换机位。慢放只变更时间戳，24 帧／秒变成 6 帧／秒。逐帧核对解码哈希，120 Hz 仅指物理记录。

## 审片分歧与返工条件

独立模型只看三份匿名原速片，偏好 Coast 的摩擦感，认为 A、B 的火星偏弱，车体与金库之间的关系仍难读，三版均未通过。它一度把动作理解为金库应该压住车顶。镜头设定是金库侧挤后拉开，车顶由道路挤压，因此不把金库没有压住车顶作为失败项。这一误读仍提示前后关系表达不清。下一轮固定 B 的支点与滑行，改车门局部透视和桥面背景，测量重绘能否保持旧伤。独立模型意见和定量检查分别保留。

[第二轮 · 车门控制与重绘损失](retake.md)

[第三轮 · 接地摩擦和窗框屈曲](ground.md)

[第四轮 · 重绘后旧伤与火星对照](finish.md)
