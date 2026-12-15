from pathlib import Path
def after(file,key,new):
 p=Path(file)
 s=p.read_text()
 assert key in s
 if new.strip().splitlines()[0] not in s:p.write_text(s.replace(key,key+new,1))
def doc(n):
 return next(Path('docs').glob(n+'-*.md'))
p=doc('01')
s=p.read_text().replace('Blender 建立原创场景，以关键帧、预演视频和结构条件驱动生成','用三维高斯泼溅（3D Gaussian Splatting，3DGS）、网格或二者组合建模，直接拍摄或用结构条件驱动生成').replace('R01 到 R06 已有任务回执和失败对照。下一次先验收原创三维街区和主车资产，保留可重渲染工程。','[直接渲染实验](../research/2026-12-14-vehicle-splats/README.md)已把实车高斯资产用于旋转审片、海港和高架下夜景。接下来先取得同一街区的多视角数据和同一主车的正常、受损分件，保留可重渲染工程。').replace('研究 3D Gaussian Splatting（3DGS，三维高斯泼溅）与网格主体的混合路线。','比较纯高斯外观与碰撞网格驱动高斯的两种方案，分别检查车损反馈和新视角。')
p.write_text(s)
p=doc('02')
s=p.read_text()
s=s[:s.index('[实看片段')]+'''[四条参考片](../research/2026-12-14-reference-review/README.md)用来判断近景材质、动作因果、换机位与场景规模。建模工具按素材和拍摄需求选择。**三维高斯泼溅（3D Gaussian Splatting，3DGS）可以直接作为车辆和环境的可渲染资产。** Blender、条件控制网络（ControlNet）和视频生成都是可选环节。

- **直接拍摄高斯场景**　[本轮实测](../research/2026-12-14-vehicle-splats/README.md)使用三台独立扫描车、单图初始化的街景和本机高斯渲染器。海港和夜景共享资产、摄影机约定与渲染核心。单图场景没有背面覆盖，换模板仍需标定道路和机位。
- **碰撞和变形**　独立记录质量、接触、位姿和结构状态。将可见车壳绑定到求解器，再按同一时刻检查表面接触。只有外观位置变动时，不声称已重算力学。
- **网格场景**　[港城连锁](../research/2026-12-14-harbor-cascade/README.md)保留十车仿真、分件、街区和 Blender 工程。需要拆开车门、暴露底盘或让梁件反作用时，优先选择带结构数据的资产。
- **生成式补拍**　GPT-6.3 负责组织分镜和同刻复核。需要试验 MiniMax H3 时，留出直接渲染对照，检查车数、身份和碰撞次序。

'''+s[s.index('## 总体架构'):]
s=s.replace('Blender 可编辑场景','高斯、网格或混合资产 + 可独立替换的动力学').replace('## 三条生成路线','## 直接渲染与三条生成路线\n\n### 直接渲染　高斯车辆与街区\n\n优先取多视角采集或训练好的独立车辆，保留各自坐标、各向异性尺度、旋转、不透明度和球谐。只有单图时记录有效机位，不能把一块正面立面计成可绕行街区。按物理时间求每辆车和相机的姿态，在同一深度顺序下投影、合成、混音和编码。可从这里直接交片。另有以下可选实验。').replace('Blender 渲染首帧、尾帧和关键事件帧。','高斯或网格渲染器输出首帧、尾帧和关键事件帧。').replace('| 三维预演 | Blender + Python | 通过场景协议替换 |','| 场景建模与渲染 | 独立 3DGS 或 Blender + Python | 按可用视角、分件和目标镜头选取 |')
p.write_text(s)
p=doc('04')
s=p.read_text()
s=s[:s.index('第一套三维实现')]+'''**直接 3DGS 与网格建模并行。** 可以从受许可的独立扫描车和街景高斯直接出片。[双场景实验](../research/2026-12-14-vehicle-splats/README.md)已实现本地导入、三维变换、局部变形、投影合成和交互检视。车身破坏和车流因果由独立动力学负责。模型选择看采集覆盖、车损分件和换机位要求。

早期 Blender + Python 一次性后台脚本继续用于可拆分网格和街区。两条路线跑完即退出。无需先部署常驻服务、模型上下文协议（Model Context Protocol，MCP）或条件控制网络（ControlNet）。

'''+s[s.index('## 为什么先用 Blender'):]
s=s[:s.index('3D Gaussian Splatting 更适合')]+'''| 原料 | 已有证据 | 使用边界 |
| --- | --- | --- |
| 多视角实车扫描 | [三车旋转](../research/2026-12-14-vehicle-splats/outputs/turntable.mp4)，完整三阶球谐与三维投影 | 拍摄遗漏的底盘、车内和玻璃仍需补采 |
| 单幅图片和相对深度 | [海港与高架](../research/2026-12-14-vehicle-splats/outputs/splat-reel.mp4)，拟合颜色并导出高斯 PLY | 适合限定机位。未观察的背面、街区拓扑和路面尺度均不能由此证实 |
| 动态高斯外观 | 夜景复用三辆车的既有位姿、前后压缩量，映射到扫描车并变换高斯协方差 | 视觉配准不能回写接触力。缺少材料、梁和连接件数据时，不能验收结构破坏 |
| 网格、动力学与高斯绑定 | [上一轮](../research/2026-12-14-harbor-cascade/README.md)验证过去车重算。本轮验证了去车重绘 | 需要同一车型、同一次碰撞同时跑通两项，仍待验证 |

采用独立的小型投影器是为检验资产和事件接口。完整通用渲染器仍按下节评估。对外使用前分别核验数据、训练权重、渲染代码和成片的许可。实车资产来自 [Beta Splatting Showcase](https://huggingface.co/neelgajera09/beta-splatting-showcase-models)，单图相对深度使用 [Depth Anything V2 Small](https://huggingface.co/depth-anything/Depth-Anything-V2-Small-hf)。

'''+s[s.index('3DGS 是技术类别'):]
s=s[:s.index('当前命令行路径和系统应用目录')] + '''以上对照保留原设计。港城系列已通过 Python 模块运行 Blender。高斯路线独立构建，按[复跑说明](../skills/vehicle-splats/SKILL.md)调用。两条片的输入和机位不同，不能据此宣布 S03 的同机位对照通过。
'''
p.write_text(s)
after(doc('06'),'## 三维与渲染\n','''
[高斯双场景实测与固定版本](../research/2026-12-14-vehicle-splats/README.md)使用 [Neel Gajera 的三辆实车扫描](https://huggingface.co/neelgajera09/beta-splatting-showcase-models)和 [Depth Anything V2 Small](https://huggingface.co/depth-anything/Depth-Anything-V2-Small-hf)。前者提供多视角外观，后者只预测相对深度。[Apple SHARP 模型许可](https://github.com/apple/ml-sharp/blob/main/LICENSE_MODEL)限定研究用途，排除产品开发，本次没有使用其权重。
''')
after('research/README.md','| --- | --- | --- | --- |\n','''| 2026-12-14 | [直接 3DGS · 海港和高架](2026-12-14-vehicle-splats/README.md) | 可否直接渲染车辆与街景，并让独立扫描车随姿态翻滚？ | [双场景 15 秒](2026-12-14-vehicle-splats/outputs/splat-reel.mp4) · [三车交互](2026-12-14-vehicle-splats/outputs/inspect.html) · [去车对照](2026-12-14-vehicle-splats/shots/removal.jpg) |
''')
after('skills/README.md','| --- | --- | --- |\n','''| 三维实验工具 | 直接读取三辆实拍 3DGS 车，街景拟合、外观配准、轨迹重放、独立渲染与交互检视。两场景均有人工标定 | [车辆高斯与街景](vehicle-splats/SKILL.md) |
''')
