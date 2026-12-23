# Coast · 警车翻扣后能否看见连续滑行

[四秒原速](outputs/glide.mp4) · [四倍慢放](outputs/glide-slow.mp4) · [上旧下新对照](outputs/comparison.mp4) · [四倍慢放对照](outputs/comparison-slow.mp4) · [送入模型的运动引导](outputs/guide.mp4)

**滑行能看清，整镜仍未通过。** 从约 1.83 秒看车尾和右边的断续白线。车翻扣后继续擦地，车尾逐渐远离摄影机，白线沿相反方向退出。末帧仍有余速。本轮只检验能否看出持续前滑，不要求在四秒内把车停住。没有延长镜头、重复某段动作、补中间帧或通过切镜规避检查。

## 同一时刻看什么

画面从第 0 帧起算。每格为车尾与路面光流之差的幅度中位数，单位是像素／帧，括号内是 11 对相邻帧中可靠的数量。前段路面运动模糊，可靠样本少时不据此断言减速度。

| 版本 | F48–59 | F60–71 | F72–83 | F84–95 |
| --- | ---: | ---: | ---: | ---: |
| [上版 D2](evidence/travel-old.json) | 3.94（11） | 1.65（11） | 2.49（11） | 1.57（11） |
| [滑行引导](evidence/travel-guide.json) | 无有效值（0） | 13.25（8） | 11.44（11） | 9.26（11） |
| [H3 返工](evidence/travel-glide.json) | 19.51（3） | 15.53（10） | 13.03（11） | 9.99（11） |

- **尾段仍在滑。** 新版最后四对相邻帧的车路相对位移依次为 8.81、7.46、6.95、6.47 像素。末半秒路面和楼面自身的中位位移为 5.69 和 4.71 像素／帧。F48–95 全部 47 对车尾与楼面、可靠的 37 对车尾与路面的横向相对位移均朝前方消失点一侧。
- **车本身也在移动。** 取 F48 车牌内的 63 个角点，跟到 F95，47 次横向位移均向右，总计约 258 像素，纵向约向上 17 像素。[旧片](evidence/plate-old.json) · [引导](evidence/plate-guide.json) · [新片](evidence/plate-glide.json)
- **仍然否决扩片。** 正常翻滚、车顶触路和持续擦地之间没有切镜。翻转中门框与轮拱依然难分，车顶受压后折短的过程缺乏清晰参照。F31–38 的旧伤检查只有 [4 次可用配准](evidence/glide-surface.json)，低于原定的 5 次。不能宣称翻滚时旧折痕已完全稳定。

[刚落地 F50](evidence/pair-50.jpg) · [滑行中 F72](evidence/pair-72.jpg) · [末帧 F95](evidence/pair-95.jpg)

独立模型在不知道版本名、配置和数值的情况下复核两片，选择了新版。它指出旧版约 F68 开始明显慢下来，F84–95 看起来接近冻结。新版 F48–51 略有减速感，F92–95 仍在动。两版都有翻扣姿态偏硬、火星与路面接触不够自然、金库与警车轮廓重合导致距离难辨的问题。匿名审片文件与交付版的解码帧哈希一致。此处是模型审片，无真人验收。

## 为什么上一版像是已经停了

[D2](../2026-12-22-stanchion/retake/outputs/coupled.mp4) 在 F48–59 的路面和楼面位移分别是 4.57 和 5.54 像素／帧，到 F84–95 只剩 0.56 和 0.48。车尾在 F48–72 还往左漂了 53 像素，随后往右折返，到尾帧相对起点只偏左 27 像素。火星仍在变，路上的固定参照物几乎停了。过去只看动作顺序和有没有重复帧，漏掉了这一项。

## 这轮实际改了什么

1. **把车和摄影机分开。** 对[原有速度序列](../2026-12-22-keelson/physics/hold.csv)按 120 Hz 做梯形积分，F44 起让跟车摄影机逐渐落后。到 F95，控制轨迹中车前移 18.30 米，相机前移 15.97 米，车速从 14.50 降到 3.11 米／秒。车在画面中沿道路方向远离，尾帧仍在滑。[相机与车逐帧表](evidence/camera.csv)。消失点、透视尺度和跟车距离由画面估计，这些米数属于控制输入，无法从成片反推实车速度。
2. **让路面给出距离参照。** [画面引导](programs/coast.py)取自项目原创 D2 第 0–95 帧，1344 × 624。F0–44 在重新编码前沿用原画，之后按九个关键位置分出车体和远处车辆，用不同深度的路面、反光、街面立柱、虚线和桥缝建立视差。[碎片](programs/shards.py)使用种子 61933，在道路坐标中估计抛射、反弹和滑动摩擦。只在模型输入端合成这些线索。试排时修掉天空重叠和路边接缝，再提交生成。
3. **损伤跟着车移动。** [重投影程序](programs/controls.py)把 G10 的身份、接触和损伤图，以及 D2 的部件控制同步移到新位置。199 个注意力位置合并 9 个重合点，保留 190 个，其中左门 45 个。去噪的局部修正覆盖 760 个位置，左门占 180 个。沿用 D2 的左门高频特征回看和近地窗框受压位移。它们是推理时的约束，不能证明钢板材料或车顶压溃量准确。
4. **重新生成整镜。** MiniMax H3 在 SGLang 中运行，种子 9652259，14 步，流偏移 3.8，引导锚定 0.96。第 2–12 步在第 12、24、36 层调整注意力的值向量，查询和键保持不变。第 3–12 步修正局部干净潜变量。未训练权重。首图来自 Keelson，[尾图](evidence/exit.png)取自新引导。输出全程重新采样，前段也可能变化。[提示词全文](programs/glide.txt) · [参数](evidence/glide-settings.json) · [推理日志](evidence/glide.ndjson) · [校验](evidence/audit.json)
5. **同帧检查。** [光流](programs/motion-check.py)使用 Shi–Tomasi 角点与金字塔 Lucas–Kanade 前后向追踪。分别追车尾、右下的路面和左上的立面，逐对先作向量差再取幅度中位数。另用[车牌追踪](programs/plate-track.py)只跟 F48 的原始特征点，不补点。纹理、反射和视角都可能影响数值。单个屏幕方向的运动不能单独作为前滑证据。

这是一次针对滑行的组合返工。引导、尾图、指令和随车控制共同变化，不能据此给单项技术分配提升幅度。没有更换真实街景或追加外部影片，也没有重新求解整车的接触力、车身刚度或摩擦系数。

## 复跑与边界

沿用 [Foundry 工位](../2026-12-22-foundry/worker/README.md)及其 Python、NumPy、OpenCV、Pillow、FFmpeg、PyTorch 和 CUDA 环境。模型权重与运行环境需另备。跟踪和审片可直接使用已归档媒体。Git 大文件存储（Git LFS）需下载实际文件。以下命令从本实验目录运行，重建指令会覆盖对应的本地产物。

```bash
python programs/coast.py outputs/guide.mp4
python programs/controls.py
# 使用下述工位配置生成并取回 takes、outputs、evidence 后再执行
python programs/motion-check.py ../2026-12-22-stanchion/retake/outputs/coupled.mp4 --label old --output-dir evidence
python programs/motion-check.py outputs/guide.mp4 --label guide --output-dir evidence
python programs/motion-check.py outputs/glide.mp4 --label glide --output-dir evidence
python programs/plate-track.py old guide glide
python programs/screen.py glide
python programs/verify.py
```

[工位输入清单与哈希](evidence/inputs.txt)给出实际相对路径。将 Foundry 的 g8/guidance.py、Stanchion 的 programs/intervention.py、retake 下的 material.py 和 constraint.py 放入工位 worker。把 retake/operator.py 放到 clips/glide.py，三份 glide 控制文件放入 clips。将引导、首图、尾图和提示词分别放到 clips/glide.mp4、clips/hero.png、clips/end.png、prompts/timing.txt。按上轮接口准备工位，使用 prepare.sh glide、job.sh GPU编号 glide glide 9652259、export.sh glide。自检和生成分别使用空闲卡。复核时应区分原始哈希与跨环境重编码造成的差异。非 macOS 环境可通过 FONT 指定中文字体。

模型工位上下各扩 72 像素，末端补足 107 帧条件。保留[工位原始输出](takes/glide.mp4)，仅前 96 帧裁回 1344 × 624 用于审片。四倍慢放只改播放时间，逐帧解码哈希应与原速一致。[媒体检查](evidence/media.json) · [任务时间与回执](evidence/glide.txt) · [视频流字节数](evidence/glide-stream.txt) · [开工条件](plan.md)

## 执行与成本

- 用户指出早停，无需补图、选种子或画遮罩。执行代理决定机位落后量、路面投影和车体关键位置，脚本负责引导、控制、检查和导出。独立模型复核两条匿名片。没有增加真人制作工序，也没有验证完全无人干预。
- 两台 5090 服务器均已检查，第二台已有任务，使用第一台空闲资源。模型预检通过，单卡执行 1 次采样，14 步去噪约 230 秒，任务计时 273 秒，峰值显存约 22,192 MiB。加载和传输另计。模型客户端在产出像素后报错 1 次，从同一任务的 331,333,632 字节原始流恢复，核对源视频哈希，无重复提交。远端转码一度不再读入数据，停止本次转码，改在本地用 FFmpeg 的 libx264、fast、CRF 14、3 线程执行同一裁切。两台连接及本次模型进程均已关闭，已清理临时共享内存。
- 恢复可看样本 1 条，工位输出 107 帧约 4.46 秒，评估 96 帧 4 秒，静音 24 帧／秒，慢放 6 帧／秒。120 Hz 只用于轨迹。整镜内容未过 1 条，合格 0 秒。实际费用未知。单镜头已有素材返工，缺少资产、人力和全流程费用，无法与完整制作的每秒成本比较。
- 后续保留尾段车路相对运动检查。改动接触点和车顶受压约束时，须复查金库遮挡、火星起点和门皮折痕。未通过前维持四秒。跨模板待验证。
