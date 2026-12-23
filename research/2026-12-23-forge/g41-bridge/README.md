# G41　把真实零件、反演光照和街道摄影送进同一次生成

[第一组同刻四屏](outputs/paired-0.mp4) · [四倍慢放](outputs/paired-0-slow.mp4) · [H3 单片](outputs/bridge-3.mp4) · [单片慢放](outputs/bridge-3-slow.mp4) · [街景物理源](outputs/street-120.mp4) · [街景慢放](outputs/street-slow.mp4)

**问题**　同一段四秒碰撞里，改变模型内部的结构与外观引导，能否保住父版翻滚、落顶和滑行，同时减轻车底、轮胎、玻璃和湿路的建模感？四屏从左上顺时针为同种子原父版、G38 光照、H3 联合生成、G41 街景。生成效果看左右对角，另外两格用于定位来源。七个街景版本属于排错记录，联合生成一次改变了一组条件，不能把收益归功于其中一项。

## 结果与否决

**六条均未通过。** 复验组三条的接触外亮点累计均值从 262 降到 154，但翻滚误差从 22.91 增至 24.37，落顶从 5.66 增至 6.19。六条都出现接触前变化和翻滚重绘超限，五条配准没有通过。首差帧为 0 表示检测到编码前像素分叉，不等于肉眼看到第 0 帧已经发生碰撞。

[第 31、34、36、38 帧底盘原尺寸对照](outputs/bridge-transfer.jpg) 暴露了更根本的问题。前两列是三维源，管线、横梁和空隙确实发生替换。后两列是同种子 H3 父版和本次输出，两列仍是几乎一样的规则筋条。滑行中天空和树冠反差偏大，接地后的车顶也没有形成清楚的永久压痕。

为区分没有换资产与换了资产却没传进画面，增加[结构传递诊断](programs/transfer.py)。在第 31–38 帧的 134,801 个可见资产像素上，将两个尺度的灰度高斯差作为结构信号，用 G37 减 G33 三维源得到方向 d。计算每个种子的生成差 y 在这一方向上的投影系数 (y·d)/(d·d)。不变为 0，完全相同的替换信号为 1。G38 三维光照版为 0.900，H3 的六个系数仅 0.004–0.014。[逐帧数据](evidence/bridge-transfer.json)

这个系数会受偏移、遮挡、对比度和编码影响，可以为负，不能解释为零件保留百分比。它只用于检查失败原因，不改变预先冻结的验收标准。下一轮同时检查自动回退是否只会把画面退回原样，并单独验证提高新结构传递强度的代价。

## 如何判断

先看约 1.3–1.6 秒露出的车底，排气和车轮是否跟着同一辆车翻转，再看约 2 秒落顶之后车顶与路面有没有分离、火星有没有跑到车尾上方。最后看金库和警车的相对运动是否持续到第四秒。亮度分布更接近照片也不能替代这个检查。

沿用 [G27 否决项](../g27-anchor/programs/gate.py) 和 [G33 复验规则](../g33-parent/programs/score.py)。动作轮廓各项相对父版最多退 0.5 像素，翻滚区配准第 95 百分位的逐帧峰值不超过 0.50 像素，跟踪覆盖不低于 85%。轮胎、黑漆、白漆和玻璃的参考分布误差每项最多退 0.5，底盘细节保留至少九成。另查接触前变化、滑行、门板、异常亮点及闪烁。六条无否决，且三个复验种子都出现规则规定的有效改善，才进入摄影检查。拒绝时保留原父版，不延长镜头。

表内动作数值是图像轮廓偏差，配准是编码前同种子的特征点偏移。接触外亮团是颜色和几何支持区的统计，不能判定每一粒火星的物理起点。材质误差是去中位亮度后的分位数差，不能证明真实反射率或实拍感。首差帧以零为起点。

## 街景和结构返工

[四版同刻对比](outputs/photography.mp4) · [慢放](outputs/photography-slow.mp4) · [最终街景原速](outputs/street.mp4) · [逐张摄影底片摘要](evidence/plates.json) · [480 个物理时刻](evidence/native.json)

| 版本 | 改动和观察 | 视频 |
|---|---|---|
| A | 光心充当地平线，远处路面抬得太高 | [原速](outputs/street-a.mp4) · [慢放](outputs/street-a-slow.mp4) |
| B | 将裁幅内消失线校到约 403 行，街边停车与新路肩衔接生硬 | [原速](outputs/street-b.mp4) · [慢放](outputs/street-b-slow.mp4) |
| C | 用相机射线与隔离墩立面相交处理路肩，车底仍有通用遮挡面 | [原速](outputs/street-c.mp4) · [慢放](outputs/street-c-slow.mp4) |
| D | 去掉原有底盘层，发现车壳底面仍挡住真实组件 | [原速](outputs/street-d.mp4) · [慢放](outputs/street-d-slow.mp4) |
| E | 位移和额外底板不能消除遮挡 | [原速](outputs/street-e.mp4) · [慢放](outputs/street-e-slow.mp4) |
| F | 去掉遮挡车壳，保留试验位移，机械结构可辨 | [原速](outputs/street-f.mp4) · [慢放](outputs/street-f-slow.mp4) |
| 最终 | 使用 G37 最终安装，取消试验位移。近景路面仍有重复纹理，远景与车漆的曝光没有完全融合 | [原速](outputs/street.mp4) · [慢放](outputs/street-slow.mp4) |

[街景投影](programs/street.py) 和 [120 帧导出](programs/native.py) 共用 Rebar F 的车体、钢索、受力与机位。街景版校正远景透视，近地使用世界坐标路面、反射和粗糙度。480 个前景时刻中每五个取一个，与 24 帧版逐时核对车和金库的投影像素数。背景每秒更新 24 张，不能当作 120 帧实拍，也没有完成三维街区重建。A–F 留下当时的影片和逐帧摘要，复跑早期试装需当时的几何版本。

城市摄影来自 Blanco-Claraco、Moreno-Dueñas 和 González-Jiménez 的 [Málaga Urban Dataset](https://www.mrpt.org/MalagaUrbanDataset)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。Extract 04 左目 549–644，从每秒 20 张重定时至 24 张，裁切、调色、重投影、更换地面、加入事故和生成变体。地面使用 Poly Haven 的 [Asphalt 01](https://polyhaven.com/a/asphalt_01) 和 [Concrete Tile Facade](https://polyhaven.com/a/concrete_tile_facade)，CC0。车辆来源和使用范围见 [G37](../g37-asset/README.md)，本轮未输入电影画面。

## 生成模型真正接收了什么

1. [部件控制场](programs/fields.py) 将每帧汽车可见区缩到 32 × 24 × 42 的时间和空间网格。轮胎、玻璃、车漆和新底盘分别占 423、95、1090、338 格。[G40](../g40-memory/README.md) 记忆与可改区域重叠 165 格，用来减弱高置信部件的改写。左侧旧伤区单独保护。[摘要和输入哈希](evidence/fields.json)
2. [引导算法](programs/build.py) 在 MiniMax H3 内用变分自编码器（Variational Autoencoder，VAE）编码 G38 主输入、旧联合参考、G37 资产和街景。用相邻参考的差提取结构、光照与环境低频响应。街景片完整显示了新环境，H3 中只把街景差用于局部反射。没有强制模型把整条街换成底片。
3. 在模型预测的清晰图像表示上分别限制结构修改、接触与可疑发光区。每一步在未选中的网格保留父版状态与速度。这只能证明采样器局部约束成立，解码器会跨空间和时间传播影响。结果还要看编码前像素、配准和逐帧画面。[采样参数](evidence/bridge-revision.json) · [冻结清单](evidence/frozen.txt)
4. [父版复跑](evidence/parent/repeat.json) 先核对六个种子的输出文件和 84 个采样步骤，全部与 G33 一致。前 3 个开发种子和后 3 个复验种子沿用前轮，能做配对比较，不能当作首次接触的盲测。

## 运行与成本

MiniMaxAI/MiniMax-H3，SGLang 研究服务，六张空闲 RTX 5090 分别跑一个种子。[提示词全文](../rsi/shot.txt)，首尾帧，14 步，流偏移 3.8，锚定 0.62。单条原始输出 107 帧，1344 × 768，331,333,632 字节。前 96 帧上下各裁 72 像素，导出 1344 × 624 无声四秒片。模型慢放逐帧以每秒 6 帧播放，未插帧。街景慢放单独使用 480 帧源。客户端封装错误按任务编号、像素长度与采样记录回收，未重复提交。额外七版街景均为本地渲染，同一最终版另出 120 帧源，未计入模型秒数。实付和本地总工时未知。

[输入与回收](programs/collect.py) · [编码前差异](programs/pixels.py) · [配准](programs/registration.py) · [评估](programs/assess.py) · [对照制作](programs/views.py)。依赖既有 Rebar 渲染环境、G37 的外部资产、Python、NumPy、OpenCV、FFmpeg 和已适配的 H3 研究服务。代理选择实验、设计镜头条件和复核抽帧，程序计算与判退，用户本轮没有额外操作。未单独调用外部导演，未做真人盲评。跨模板待验证。

### 同配置重跑父版

| 种子 | 单片 | 翻滚 / 落顶 / 滑行误差 | 接触外亮团峰值 / 累计 | 配准峰值 | 首差帧 | 否决项 |
|---|---|---:|---:|---:|---:|---|
| 9652971 | [原速](outputs/parent-0.mp4) / [慢放](outputs/parent-0-slow.mp4) | 16.78 / 7.20 / 6.49 | 104 / 264 | — | — | 基准 |
| 9652972 | [原速](outputs/parent-1.mp4) / [慢放](outputs/parent-1-slow.mp4) | 21.31 / 5.00 / 3.40 | 142 / 409 | — | — | 基准 |
| 9652973 | [原速](outputs/parent-2.mp4) / [慢放](outputs/parent-2-slow.mp4) | 41.70 / 5.00 / 4.26 | 197 / 513 | — | — | 基准 |
| 9653171 | [原速](outputs/parent-3.mp4) / [慢放](outputs/parent-3-slow.mp4) | 17.02 / 5.00 / 3.92 | 23 / 51 | — | — | 基准 |
| 9653172 | [原速](outputs/parent-4.mp4) / [慢放](outputs/parent-4-slow.mp4) | 31.20 / 6.39 / 5.10 | 47 / 265 | — | — | 基准 |
| 9653173 | [原速](outputs/parent-5.mp4) / [慢放](outputs/parent-5-slow.mp4) | 20.51 / 5.60 / 4.20 | 154 / 471 | — | — | 基准 |

提交 6 次，回收到 6 份完整输出。客户端非零退出 6 次，均按原任务恢复。六个任务合计 1614 秒，首个开始至最后完成共 272 秒，未计冷启动和审片。样本 24 秒，合格 0 秒。实付未知。

### G41 联合条件

[复验 1 四屏](outputs/paired-0.mp4) / [慢放](outputs/paired-0-slow.mp4) · [复验 2 四屏](outputs/paired-1.mp4) / [慢放](outputs/paired-1-slow.mp4) · [复验 3 四屏](outputs/paired-2.mp4) / [慢放](outputs/paired-2-slow.mp4)

| 种子 | 单片 | 翻滚 / 落顶 / 滑行误差 | 接触外亮团峰值 / 累计 | 配准峰值 | 首差帧 | 否决项 |
|---|---|---:|---:|---:|---:|---|
| 9652971 | [原速](outputs/bridge-0.mp4) / [慢放](outputs/bridge-0-slow.mp4) | 24.89 / 6.53 / 5.10 | 70 / 181 | 0.615 | 0 | roll, roll-repaint, precontact-change, roll-registration |
| 9652972 | [原速](outputs/bridge-1.mp4) / [慢放](outputs/bridge-1-slow.mp4) | 36.81 / 4.20 / 5.30 | 129 / 270 | 0.508 | 0 | roll, slide, roll-repaint, precontact-change, roll-registration |
| 9652973 | [原速](outputs/bridge-2.mp4) / [慢放](outputs/bridge-2-slow.mp4) | 37.73 / 5.39 / 4.70 | 193 / 436 | 0.643 | 0 | roll-repaint, precontact-change, roll-registration |
| 9653171 | [原速](outputs/bridge-3.mp4) / [慢放](outputs/bridge-3-slow.mp4) | 15.85 / 4.20 / 4.00 | 8 / 16 | 0.508 | 0 | vault, roll-repaint, precontact-change, roll-registration |
| 9653172 | [原速](outputs/bridge-4.mp4) / [慢放](outputs/bridge-4-slow.mp4) | 31.71 / 8.59 / 5.21 | 24 / 154 | 0.472 | 0 | roll, impact, roll-repaint, precontact-change |
| 9653173 | [原速](outputs/bridge-5.mp4) / [慢放](outputs/bridge-5-slow.mp4) | 25.56 / 5.79 / 5.00 | 102 / 292 | 0.604 | 0 | roll, slide, car, roll-repaint, precontact-change, roll-registration |

提交 6 次，回收到 6 份完整输出。客户端非零退出 6 次，均按原任务恢复。六个任务合计 1897 秒，首个开始至最后完成共 319 秒，未计冷启动和审片。样本 24 秒，合格 0 秒。实付未知。

[逐条判定](evidence/gate.json) · [运动配准](evidence/motion.json) · [编码前摘要](evidence/rgb.json) · [细节对照](outputs/bridge-5.jpg) · [采样器](programs/bridge.py) · [源码差异](programs/bridge.diff)

复验种子的平均值如下。每项均保留逐条否决，降幅只描述本镜头。

| 指标 | 原父版 | 当前 | 差值 |
|---|---:|---:|---:|
| 翻滚 | 22.914 | 24.372 | +1.458 |
| 落顶 | 5.664 | 6.194 | +0.530 |
| 滑行 | 4.405 | 4.736 | +0.330 |
| 接触外亮点累计 | 262.333 | 154.000 | -108.333 |
| 接触区亮点累计 | 526.333 | 484.667 | -41.667 |
| 轮胎 | 2.473 | 2.504 | +0.032 |
| 玻璃 | 15.805 | 15.845 | +0.040 |
| 白漆 | 18.717 | 18.516 | -0.201 |
| 黑漆 | 1.883 | 1.873 | -0.010 |
