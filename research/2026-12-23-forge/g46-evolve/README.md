# G46　约束底盘与翻滚后，系统能连续两次改得更好吗？

[本地同步审片页](review.html) · [四屏原速](outputs/paired-0.mp4) · [四屏慢放](outputs/paired-0-slow.mp4) · [第二次返工单片](outputs/refine-3.mp4) · [单片慢放](outputs/refine-3-slow.mp4) · [摄影压力测试](outputs/camera-0.mp4) · [摄影返工](outputs/repair-0.mp4)

**未通过，保留旧基线，仍只做这四秒。** 主对照上排是 G42 C 和 G44，下排是程序第一次、第二次修改采样器后实际生成的片子。B 的滑行外缘相对父版更稳，但原轨迹误差从 A 的 4.821 升到 5.507 像素，不能替换。底盘第 34 帧仍有新旧管路相叠，车顶首次接地时没有足够可信的压溃，路面过于光滑。放开外观则出现两个车尾。主线与追加摄影实验共 24 条 H3 输出、96 秒有效实验素材，合格 0 秒。

同一时刻的不同版本可在本地页面切换，需保留 Git LFS 文件和相对目录。暂停后可用方向键走帧。用浏览器验证了 19 个入口、102 种原速与慢放组合，包括保留时间、种子和文件正确性。时间对齐不等于动作匹配。

## 同三个复验种子的实测结果

前三列是原规则的像素误差，越低越好。结构列是第 31–38 帧相对新底盘的差值投影，不是实物占比。最后两列另用 [G43 的部件追踪](../g43-motion/programs/anchors.py) 核验，单位为像素。追踪偏差更低也不能豁免原规则。

| 版本 | 翻滚 | 落顶 | 滑行 | 结构投影 | 接触外亮点 | 翻滚外缘偏移 | 滑行外缘偏移 |
|---|---:|---:|---:|---:|---:|---:|---:|
| G42 C | 30.012 | 6.373 | 4.997 | 0.2096 | 230.333 | 1.355 | 0.635 |
| G43 | 16.805 | 5.464 | 5.553 | 0.0896 | 261.000 | 1.126 | 0.622 |
| G44 | 19.270 | 4.864 | 5.065 | 0.0658 | 303.000 | 1.234 | 0.747 |
| G46 A | 26.578 | 5.531 | 4.821 | 0.1238 | 301.667 | 1.184 | 0.659 |
| G46 B | 17.901 | 5.797 | 5.507 | 0.1253 | 251.667 | 0.884 | 0.520 |

A 相比 G44 提升了结构投影，但翻滚退步。B 把翻滚误差降下来，滑行与落顶又退步，结构仍低于 G42 C。主线的车仍在滑。[A](evidence/tune-velocity.json) 与 [B](evidence/refine-velocity.json) 的倒扣段均能跟踪全部 41 个帧间隔，B 的外缘向量与父版差值典型为 0.090 像素每帧，有效追踪约 88%。不同物理路径可以有相近的速度。投影和光流都不直接证明车顶受力和旧伤冻结。

## 系统自己改了什么

[搜索程序](programs/search.py)读取前三个开发种子的跨帧误差、结构投影、轮胎和壳体偏移、接触外亮点及四类材质。沿用 [G43 的冻结评分与跨代否决](../g43-motion/README.md)，另三个旧种子仅用于配对复验。前轮已见过这些种子，跨模板待验证。发生任何硬否决都不能替换原版。代理另外看第 31–38 帧、触地和滑行。没有独立真人或另一个导演模型给出通过意见。

1. 递归自我改进（Recursive Self-Improvement，RSI）第一次读取 G42 C、G43 和 G44，估算改变结构投影强度和材质强度的响应。对 1,080 个配置做代价估计，筛到 288 组，44 组不被其他方案全面压过。按最差项优先选一组，生成[新代码](programs/tune.py)和[差异文件](programs/tune.diff)。提高底盘增益，削弱时间边缘和后段写入，扩大触地点保护，同时平滑材质差。[选择轨迹](evidence/tune-choice.json)
2. 第一次结果有三条开发片翻滚退步。第二次读回第一次的实测残差，修正邻近参数的预测。在同样规模中留下 216 组，54 组在帕累托前沿。加入金属核心限制、局部恢复运动方向分量及只在底盘区使用皮肤条件等运算。[选择轨迹](evidence/refine-choice.json) · [实际改动](programs/refine.diff)
3. 两次各实际执行一套配置，每套六个种子。1,080 是计算代理目标的组合数。模型权重没有更新，算子集合、误差模型和否决逻辑由代理预先设计，程序自行选取、写代码、生成、评价和再次写代码。下面的摄影探索由代理发起，未计作程序自己发明的方法。尚未实现开放式自主研究或持续正向进化。

两轮沿用 [G43 输入、生成环境与导出定义](../g43-motion/README.md)，主视觉条件同为 [G44 弱档](../g44-surface/outputs/surface.mp4)。[提示词全文](../rsi/shot.txt)。MiniMaxAI/MiniMax-H3，SGLang 定制服务，每个种子独立 RTX 5090，一次 14 步，锚定 0.62，流偏移 3.8。每秒 24 帧，前 96 帧取中央 1344 × 624 画面，四倍慢放逐帧改为每秒 6 帧。所有 H3 输出无声，不插帧。子项实付未知。用户未额外准备首帧或遮罩。

### G46 A 第一次自动修改

[复验 1 四屏](outputs/first-0.mp4) / [慢放](outputs/first-0-slow.mp4) · [复验 2 四屏](outputs/first-1.mp4) / [慢放](outputs/first-1-slow.mp4) · [复验 3 四屏](outputs/first-2.mp4) / [慢放](outputs/first-2-slow.mp4)

| 种子 | 单片 | 翻滚 / 落顶 / 滑行 | 外缘 / 轮心 / 接触 / 滑行偏移 | 结构投影 | 首差帧 | 原规则否决项 |
|---|---|---:|---:|---:|---:|---|
| 9652971 | [原速](outputs/tune-0.mp4) / [慢放](outputs/tune-0-slow.mp4) | 20.05 / 6.84 / 5.30 | 0.959 / 0.403 / 2.469 / 0.891 | 0.167 | 18 | roll, roll-repaint, outside-peak, new-edges, roll-registration |
| 9652972 | [原速](outputs/tune-1.mp4) / [慢放](outputs/tune-1-slow.mp4) | 36.32 / 4.20 / 3.20 | 0.958 / 0.451 / 2.333 / 0.634 | 0.134 | 18 | roll, roll-repaint, precontact-change, outside-peak, new-edges, roll-registration |
| 9652973 | [原速](outputs/tune-2.mp4) / [慢放](outputs/tune-2-slow.mp4) | 42.44 / 5.00 / 4.00 | 0.761 / 0.721 / 1.640 / 0.674 | 0.114 | 18 | roll, roll-repaint, precontact-change, outside-peak, outside-total, new-edges, roll-registration |
| 9653171 | [原速](outputs/tune-3.mp4) / [慢放](outputs/tune-3-slow.mp4) | 30.43 / 4.20 / 4.00 | 1.117 / 0.350 / 2.732 / 0.666 | 0.131 | 18 | roll, vault, roll-repaint, precontact-change, new-edges, lost-underbody-detail, roll-registration |
| 9653172 | [原速](outputs/tune-4.mp4) / [慢放](outputs/tune-4-slow.mp4) | 28.19 / 6.39 / 6.27 | 1.548 / 0.540 / 2.499 / 0.696 | 0.108 | 18 | slide, roll-repaint, precontact-change, outside-peak, outside-total, roll-registration |
| 9653173 | [原速](outputs/tune-5.mp4) / [慢放](outputs/tune-5-slow.mp4) | 21.11 / 6.00 / 4.20 | 0.889 / 0.317 / 2.226 / 0.615 | 0.132 | 18 | roll, roll-repaint, precontact-change, outside-peak, outside-total, roll-registration |

6 次提交全部回收到完整的模型像素和记录。封装客户端非零退出 6 次，检查原始任务后原地回收。六个任务合计 1451 秒，第一条开始到最后一条完成 245 秒，不含冷启动、传输和审片。样本 24 秒，合格 0 秒，实付未知。

[同刻放大](outputs/tune-3.jpg) · [底盘专查](outputs/tune-transfer.jpg) · [结构](evidence/tune-transfer.json) · [局部运动](evidence/tune-anchors.json) · [原规则](evidence/tune/gate.json) · [跨代否决](evidence/tune-guard.json) · [原始帧](evidence/tune/rgb.json) · [实际采样器](programs/tune.py) · [修改内容](programs/tune.diff)

原规则命中否决的样本 6/6。额外检查中有 6/6 丢失过往单项收益，0/6 可进入下一步。三个复验样本的均值如下。

| 指标 | G33 | G42 C | 这次 |
|---|---:|---:|---:|
| 翻滚 | 22.914 | 30.012 | 26.578 |
| 落顶 | 5.664 | 6.373 | 5.531 |
| 滑行 | 4.405 | 4.997 | 4.821 |
| 轮胎 | 3.938 | 4.181 | 3.966 |
| 门板 | 2.565 | 2.465 | 2.465 |
| 金库 | 9.728 | 9.761 | 10.032 |
| 接触外亮点 | 262.333 | 230.333 | 301.667 |
| 接触区亮点 | 526.333 | 509.333 | 567.667 |
| 轮胎分布 | 2.473 | 2.468 | 2.528 |
| 玻璃分布 | 15.805 | 15.825 | 15.836 |
| 黑漆分布 | 1.883 | 1.851 | 1.860 |
| 白漆分布 | 18.717 | 18.730 | 18.753 |

### G46 B 第二次自动修改

[复验 1 四屏](outputs/paired-0.mp4) / [慢放](outputs/paired-0-slow.mp4) · [复验 2 四屏](outputs/paired-1.mp4) / [慢放](outputs/paired-1-slow.mp4) · [复验 3 四屏](outputs/paired-2.mp4) / [慢放](outputs/paired-2-slow.mp4)

| 种子 | 单片 | 翻滚 / 落顶 / 滑行 | 外缘 / 轮心 / 接触 / 滑行偏移 | 结构投影 | 首差帧 | 原规则否决项 |
|---|---|---:|---:|---:|---:|---|
| 9652971 | [原速](outputs/refine-0.mp4) / [慢放](outputs/refine-0-slow.mp4) | 14.88 / 7.20 / 7.50 | 0.718 / 0.841 / 3.334 / 0.625 | 0.169 | 18 | slide, car, roll-repaint, outside-peak, new-edges, roll-registration |
| 9652972 | [原速](outputs/refine-1.mp4) / [慢放](outputs/refine-1-slow.mp4) | 51.67 / 4.39 / 4.00 | 0.706 / 0.560 / 2.157 / 0.479 | 0.133 | 18 | roll, slide, roll-repaint, new-edges, roll-registration |
| 9652973 | [原速](outputs/refine-2.mp4) / [慢放](outputs/refine-2-slow.mp4) | 36.14 / 5.00 / 4.20 | 0.860 / 0.804 / 2.059 / 0.554 | 0.116 | 18 | roll-repaint, precontact-change, outside-peak, new-edges, roll-registration |
| 9653171 | [原速](outputs/refine-3.mp4) / [慢放](outputs/refine-3-slow.mp4) | 12.47 / 5.00 / 4.73 | 0.978 / 0.401 / 4.410 / 0.515 | 0.131 | 18 | slide, roll-repaint, lost-underbody-detail, roll-registration |
| 9653172 | [原速](outputs/refine-4.mp4) / [慢放](outputs/refine-4-slow.mp4) | 29.54 / 7.00 / 6.80 | 0.868 / 0.554 / 1.927 / 0.564 | 0.109 | 18 | impact, slide, roll-repaint, precontact-change, outside-peak, new-edges, roll-registration |
| 9653173 | [原速](outputs/refine-5.mp4) / [慢放](outputs/refine-5-slow.mp4) | 11.69 / 5.39 / 5.00 | 0.805 / 0.325 / 3.105 / 0.480 | 0.135 | 18 | slide, vault, car, roll-repaint, precontact-change, roll-registration |

6 次提交全部回收到完整的模型像素和记录。封装客户端非零退出 6 次，检查原始任务后原地回收。六个任务合计 1451 秒，第一条开始到最后一条完成 245 秒，不含冷启动、传输和审片。样本 24 秒，合格 0 秒，实付未知。

[同刻放大](outputs/refine-3.jpg) · [底盘专查](outputs/refine-transfer.jpg) · [结构](evidence/refine-transfer.json) · [局部运动](evidence/refine-anchors.json) · [原规则](evidence/refine/gate.json) · [跨代否决](evidence/refine-guard.json) · [原始帧](evidence/refine/rgb.json) · [实际采样器](programs/refine.py) · [修改内容](programs/refine.diff)

原规则命中否决的样本 6/6。额外检查中有 6/6 丢失过往单项收益，0/6 可进入下一步。三个复验样本的均值如下。

| 指标 | G33 | G42 C | 这次 |
|---|---:|---:|---:|
| 翻滚 | 22.914 | 30.012 | 17.901 |
| 落顶 | 5.664 | 6.373 | 5.797 |
| 滑行 | 4.405 | 4.997 | 5.507 |
| 轮胎 | 3.938 | 4.181 | 3.932 |
| 门板 | 2.565 | 2.465 | 2.465 |
| 金库 | 9.728 | 9.761 | 9.879 |
| 接触外亮点 | 262.333 | 230.333 | 251.667 |
| 接触区亮点 | 526.333 | 509.333 | 577.667 |
| 轮胎分布 | 2.473 | 2.468 | 2.482 |
| 玻璃分布 | 15.805 | 15.825 | 15.826 |
| 黑漆分布 | 1.883 | 1.851 | 1.885 |
| 白漆分布 | 18.717 | 18.730 | 18.782 |

## 换摄影外观后，运动为什么仍会失真

[四幅外观参考](inputs/board.png) · [图像模型指令](inputs/board.txt) · [首图](inputs/hero.png) · [尾图](inputs/end.png) · [准备程序](programs/endpoints.sh)

用 G44 三维参考第 0、34、48、95 帧排成四行，调用一次内置 imagegen 生成同构图的摄影外观参考。确切图像模型版本与实付未知。只有第一格与最后一格进入 H3 的首尾图接口。中间两幅及其车牌变化仅供观察，不能当作生成视频中的第 34 和 48 帧。全程没有把静帧变形后串成视频。

[第一组采样规则](programs/photo-rule.py)同时读入 G41 实拍街区条件、G44 材质参考和同种子父版的预测。上排是 G42 C 与 G44，左下 street 保护车身、轮胎和接触带，只允许周边引入更多模型预测。右下 open 有意解除硬锁，保留底盘核心与前期运动约束。两者用于压力测试，和主实验同时换了多个输入，不能用来推断首帧单独贡献，也不能参与自动晋级。

第一个复验种子能清楚看到失败模式。左下的车身大体按时翻转，但树林和路面出现片状重影，车体与街景的照明不一致。右下湿地反射、远处建筑和车漆更像摄影，车尾却在第 27–43 帧出现两套方向，落顶时间也推迟。任何一项都足以判退。

| 种子 | 路线 | 视频与慢放 | 结构投影 | 翻滚区追踪覆盖 | 滑行区追踪覆盖 | 任务秒数 |
|---|---|---|---:|---:|---:|---:|
| 9653171 | street | [原速](outputs/street-3.mp4) / [慢放](outputs/street-3-slow.mp4) / [九帧](outputs/street-3.jpg) | 0.0799 | 93.2% | 98.5% | 295 |
| 9653172 | street | [原速](outputs/street-4.mp4) / [慢放](outputs/street-4-slow.mp4) / [九帧](outputs/street-4.jpg) | 0.0459 | 91.8% | 99.0% | 242 |
| 9653173 | street | [原速](outputs/street-5.mp4) / [慢放](outputs/street-5-slow.mp4) / [九帧](outputs/street-5.jpg) | 0.0681 | 95.3% | 98.9% | 243 |
| 9653171 | open | [原速](outputs/open-3.mp4) / [慢放](outputs/open-3-slow.mp4) / [九帧](outputs/open-3.jpg) | 0.0955 | 0.6% | 2.3% | 293 |
| 9653172 | open | [原速](outputs/open-4.mp4) / [慢放](outputs/open-4-slow.mp4) / [九帧](outputs/open-4.jpg) | 0.0600 | 0.7% | 2.4% | 241 |
| 9653173 | open | [原速](outputs/open-5.mp4) / [慢放](outputs/open-5-slow.mp4) / [九帧](outputs/open-5.jpg) | 0.0860 | 1.3% | 2.3% | 242 |

[第 1 组四屏](outputs/camera-0.mp4) · [慢放](outputs/camera-0-slow.mp4)

[第 2 组四屏](outputs/camera-1.mp4) · [慢放](outputs/camera-1-slow.mp4)

[第 3 组四屏](outputs/camera-2.mp4) · [慢放](outputs/camera-2-slow.mp4)

## 摄影返工仍然出现双车尾

[第二组采样规则](programs/retake-rule.py)改为一条去噪路径。首尾图沿用摄影参考，G44 替换街景作为运动条件。在 16 像素子格上对车辆、金库和接触区做空间扩张与软衰减，临近底盘时保留结构引导。对预测差做 9 × 9 平均池化，phase 从修正中扣掉 14% 的低频，wash 扣掉 76%。两臂只相差这个低频系数。两者与上一次压力测试之间改了多个条件，不能归因于单一变量。

两版在第 34 帧都能看到翻到侧面的底盘，但第 43–71 帧出现了第二个仍在翻转的车尾，与已经倒扣的车体并存。第二和第三个种子中同样出现警车重叠、脱落的门框或重复的金库轮廓。更湿润的路面无法补偿身份错误。保留全部负样本以便定位。外观改动使原特征点大量丢失，追踪覆盖率低时不能拿结构投影作可靠的物体级比较。

| 种子 | 路线 | 视频与慢放 | 结构投影 | 翻滚区追踪覆盖 | 滑行区追踪覆盖 | 任务秒数 |
|---|---|---|---:|---:|---:|---:|
| 9653171 | phase | [原速](outputs/phase-3.mp4) / [慢放](outputs/phase-3-slow.mp4) / [九帧](outputs/phase-3.jpg) | 0.1170 | 51.9% | 53.7% | 252 |
| 9653172 | phase | [原速](outputs/phase-4.mp4) / [慢放](outputs/phase-4-slow.mp4) / [九帧](outputs/phase-4.jpg) | 0.1003 | 45.1% | 48.7% | 246 |
| 9653173 | phase | [原速](outputs/phase-5.mp4) / [慢放](outputs/phase-5-slow.mp4) / [九帧](outputs/phase-5.jpg) | 0.1080 | 49.1% | 49.5% | 253 |
| 9653171 | wash | [原速](outputs/wash-3.mp4) / [慢放](outputs/wash-3-slow.mp4) / [九帧](outputs/wash-3.jpg) | 0.1585 | 12.7% | 20.6% | 252 |
| 9653172 | wash | [原速](outputs/wash-4.mp4) / [慢放](outputs/wash-4-slow.mp4) / [九帧](outputs/wash-4.jpg) | 0.0857 | 12.4% | 21.8% | 252 |
| 9653173 | wash | [原速](outputs/wash-5.mp4) / [慢放](outputs/wash-5-slow.mp4) / [九帧](outputs/wash-5.jpg) | 0.1284 | 13.9% | 23.1% | 253 |

[第 1 组四屏](outputs/repair-0.mp4) · [慢放](outputs/repair-0-slow.mp4)

[第 2 组四屏](outputs/repair-1.mp4) · [慢放](outputs/repair-1-slow.mp4)

[第 3 组四屏](outputs/repair-2.mp4) · [慢放](outputs/repair-2-slow.mp4)

[对照与测量程序](programs/camera.py) · [保护](evidence/street-camera.json) · [解除保护](evidence/open-camera.json) · [保结构](evidence/phase-camera.json) · [保光照](evidence/wash-camera.json)

两组追加实验沿用 H3 运行参数、时长、提示词和复验种子。保护与解除保护共 6 次，任务累计 1,556 秒。返工 6 次，累计 1,508 秒。并行任务计时相加不等于实际等待时间。12 个封装客户端均非零退出，全部从原始任务恢复完整视频，未重新提交。服务冷启动、准备、审片和传输未计入，实付未知。主线同种子复跑沿用 G43，不重复计费。

## 什么条件下值得重开

先只验证一个东西。从碰撞前到倒扣，用一条可见性和实例标识明确的车体轨迹，检查生成模型在场景背景中能否始终不生成第二辆警车。保持同一原始时钟，前景和背景分开提供条件，二者共享深度排序和遮挡。保留 G42 C 真实结构参照、外缘跟踪、接触前原始像素与跨帧部件检查。若只能通过硬贴车、复用旧帧、交叉淡化、删帧或换镜遮住问题，继续否决。单车身份成立后再比较车漆高光、轮胎纹理、旧伤与车顶接触。没有任何长片晋级。
