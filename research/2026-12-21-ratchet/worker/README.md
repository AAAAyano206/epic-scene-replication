# 四秒生成与追踪条件

保留上一轮 H3 的原版模型、运行时版本和本机 Python 环境。需要 FFmpeg、NumPy、PyTorch、OpenCV、SGLang、MiniMax-H3 fl2va、CUDA、numactl，并需要前一轮的 C3 及 D 物体标签。此处只含本项目代码，权重和本机缓存不随仓库分发。

## 制作条件

1. 用 track/build.py 从物理缓存导出 96 个姿态，或直接用已提交的 control.npz。运行 lock 下的构建流程或使用提交的 locked.mp4。D 的物体编号图用于可见轮廓。C3 的运动画面供第一条生成的内部参考以及事后比对，第四条另用 C3 的原始首图。
2. 以本次实验目录为工作目录，执行 `python worker/guide.py assets`。新图由图像生成工具分别用 D 的第 0、14 帧以及第 26、44、95 帧作为构图参考，两组都参考 C3 第 5 帧的材质。使用 prompts 下的两张源图和对应英文指令。拆分五个画格，输出首尾图、三个碰撞时刻的参考图和逐帧空间权重。
3. 控制区域由四个主体的可见轮廓、局部关键点和可见钢索组成。张力只影响局部引导的权重。每条索按物理数据中的 37 点投影，避开遮挡区。接近 14、17、25、35、41 帧时，提高接触点、轮心及车顶附近的权重。投影坐标和权重都来自物理数据，网络不直接接收牛顿数、碰撞力或车体网格。
4. 第一条内部参考用 [时间映射](../evidence/timing.csv) 把 C3 的动作时刻投到 D 目标时刻。接触、侧翻、倒扣位置分别借用新参考图。此内部流有跳帧，禁止作为成片或渲染底图。每次交付均从新推理的 H3 文件开头按原速连续取 96 帧，再裁掉上、下各 72 行，没有把关键帧贴入成片。
5. 在本轮独占工作目录内执行。H3_BASE 指向具有 env.sh、generate_video.py 和模型的环境。准备输入时将 outputs/shell-input.mp4 复制为 assets/shell.mp4，另把 lock/locked.mp4 复制为 assets/bind.mp4，把 curb/locked.mp4 复制为 assets/curb.mp4。服务器启动器只应在独享的空闲卡和可用端口上运行。该机使用内存节点 2、3 交错放置。其他主机需按实际拓扑修改。运行时的进程级钩子不会修改公共服务和模型权重。每工位严格串行。结束后停止本轮服务，清除 ramdir 记录的专用缓存。

```bash
python worker/footprint.py assets
python worker/coherent.py assets
python worker/coherent.py assets rigid
bash worker/prepare.sh pulse shell bind curb coherent rigid
cp assets/{aligned,finish,fixed,settled}.png clips/
RESIDENT_VAE=1 OMP_NUM_THREADS=2 bash worker/launch.sh video 2 45750 46612
# 在另一终端提交以下命令
bash worker/take.sh 2 pulse pulse 14 0.42 9652242 photo end false action
bash worker/take.sh 2 shell shell 14 0.72 9652242 photo end true action
bash worker/take.sh 2 bind bind 14 0.14 9652242 photo end true action
# 在运行机上准备上轮的原首帧。FOURWAY 指向前一轮实验。
ffmpeg -loglevel error -y -i "$FOURWAY/prompts/hero.png" -vf "scale=1344:624,pad=1344:768:0:72,fillborders=top=72:bottom=72:mode=smear" -frames:v 1 -threads 1 clips/c3-first.png
bash worker/take.sh 2 reprise bind 14 0.11 9652242 c3-first end true reprise
bash worker/take.sh 2 street curb 14 0.064 9652242 c3-first end true reprise
bash worker/take.sh 2 match coherent 14 0.088 9652242 aligned finish true reprise
bash worker/take.sh 2 final rigid 14 0.088 9652242 fixed settled true reprise
```

## 约束的实际作用

H3 视频自编码器把 107 帧压成 32 个时间单元，每个单元 24×42 个空间单元。每轮去噪先估计无噪视频，计算局部参考偏差，再乘以空间权重、事件时间窗和随采样进度下降的系数。对象外的区域不强加图像条件。前两条在前 80% 步数逐步减弱，余下步骤仅由 H3 生成。时间窗中心由原始帧号映射到压缩后的时间单元，不能保证逐帧精确触发。分区结构模式额外减去 72% 的局部低频偏差，以降低物理着色进入成片的程度。

推理条件和各步系数见 [任务记录](../evidence/jobs.json)。原生视频按 17n+5 自动对齐到 107 帧，最后 11 帧不展示。脚本 edit/export.sh 负责裁画幅和截取放映区间。首尾图参与推理，末图的目标为内部第 106 帧。

第三条扩大警车、金库和右轮前后路面的有效区域。推理时覆盖默认 object.npz，改用 footprint.npz。按去噪时间表中每步更新所占的比例换算速度残差，最后两步完全放开。0.14 是状态更新系数，不能与前两条的速度系数按数值大小比较。局部低频抑制从 72% 改为 39%。前三次的首尾图和文字不变，第三条的物理底片另修正尾灯厚度。多项控制共同变化，只比较整套流程的表现。

远端单张 RTX 5090，驱动 580.126.09，Python 3.12.16，SGLang 0.0.0.dev1+ga138d776b，PyTorch 2.14.1+cu130，NumPy 2.3.5，Diffusers 0.37.0。本地 Python 3.11.15，FFmpeg 9.1。版本钩子要求源码位置及函数签名匹配。输入摘要见 [inputs.json](../evidence/inputs.json)。引导片可用提交的脚本和两张图组生成，原片无需参与。

前两次运行后增加了第三条分支和权重文件摘要日志，前两次实测日志没有 map 事件。服务器启动时在本轮进程内安装钩子，每次拍摄动态加载 constraint.py。每次推理结束后将原生输出、日志与任务编号单独保存，提交的日志只保留任务号摘要。视频模型权重的精确提交号未知。

第四条回到 [C3 的原首图](../../2026-12-21-fourway/prompts/hero.png)，保留本次末图。根据第三条重复车辆所在的区域，先做三维最大池化与平滑，把约束扩展到目标轮廓外的路面，给路面加入与图像纵坐标相关的权重下限，同时把状态更新系数改成 0.11。使用[简化后的动作说明](../prompts/reprise.txt)。第三条、第四条实测的权重图路径以任务日志中 map 事件为准。第四至六条还有 envelope 事件。

第五条使用可滑移路墩的底片，保留第四条的首尾图与文字。避免约束整条天际线和画面两侧，把扩张后的权重限制在中部和路面，状态更新系数改为 0.064，低频抑制改为 64%。实际使用的文件见 street 任务的 frames 和 map 事件。

第六条把首尾条件改成可滑移路墩底片调色后的第 0 帧和第 95 帧，整条条件视频沿用同一机位与曝光曲线。尾帧依然送到模型内部第 106 帧。恢复第四条的扩张范围，状态更新系数为 0.088。使用与第四、五条相同的文字，基础画面由 worker/coherent.py 从 96 个不同时间的物理画格得到。全片没有拼接、复用原电影、逐帧修图或插入生成首图。

第七条用修正铰链后的底片经相同流程重建首尾图与整段条件，系数和文字与第六条相同。

在工作站将七条原生结果分别通过 edit/export.sh 导出至 outputs，再执行 `PYTHON=python3 bash edit/assemble.sh` 生成合成、同步对照、车身观测和边缘检查。玻璃标定位于 prompts/registration.json，各列为生成帧、对应物理放映帧、相对于警车投影中心的水平和垂直像素偏移、投影尺度。它只修改额外模拟的玻璃层。
