# 生成批次与未入剪镜头

[十二张参考图](picks.jpg) · [原始种子和像素哈希](images.json) · [图像任务事件](stills.events) · [视频回执摘要](jobs.json) · [独立取舍](../director/take-review.md)

独立导演设计 [挤压](press.txt)、[翻滚](roll.txt)、[港口](quay.txt) 和 [剐蹭](scrape.txt)。十二份首帧指令逐条保留为与 [stills.list](stills.list) 同名的 `*-image.txt`。MiniMax-H3-Image 生成 1344×768 静帧，12 次提交均返回，首末事件间隔 78 秒。入库图只做无损重压，原始字节、入库字节和解码像素三种摘要分列。

MiniMax-H3 采用单卡、4 步、视频流位移 12、音频流位移 3。最初两条参考图条件用 `ref2va`，其余用 `fl2va`。服务的精确模型权重提交号未知。运行所需安装目录通过环境变量提供，执行时把图和对应提示词按回执映射成同一任务名，首图为任务名加 .png，尾图加 -end.png，参考图加 -ref1.png。复跑见 [服务](launch.sh)、[静帧](stills.sh)、[首尾帧](motion.sh)、[参考图](refmotion.sh) 及 [兼容参数](video-defaults.py)。批次文件记录准备工作，是否提交只看 jobs.json。lift 只排入待办，未提交。

| 实际任务 | 输入 | 复核结果 |
| --- | --- | --- |
| force | press 首图和 roll-b 参考图 | 解码未完成，检查原任务后取消。没有画面可评。 |
| [land](../outputs/land.mp4) | quay 首图和上一轮 span-c 第 40 帧 | 轮辐、车身局部在运动中化开，[抽帧](../shots/land.jpg)可查。 |
| tunnel | scrape-b 首图 | 同批服务停止推进，取消。没有当内容失败计。 |
| [grounded](../outputs/grounded.mp4) 和 [settle](../outputs/settle.mp4) | 同一 roll-b 首图、同一[倒扣终帧](grounded-end.png)和翻滚词，只换种子 | 两次都出现轮组或护栏变形。详见[第一条](../shots/grounded.jpg)、[第二条](../shots/settle.jpg)。 |

共请求 38 秒。3 条返回共 610 帧，24 帧每秒，约 25.417 秒。返回任务的执行时间相加为 606 秒，期间部分并行。2 条技术失败，3 条内容退回，入剪 0 帧。两次翻滚同条件的对比只回答随机性问题。下次改变结构输入、遮挡或视角可见性后再试。片中保留上一批 H3 生成的连续拍摄素材，并对其重新投影和合成。
