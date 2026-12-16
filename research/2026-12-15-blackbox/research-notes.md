# 从论文到这一版的实际取舍

这里只列本轮确实阅读并用来作决策的工作。论文提出的完整模型和本项目写的局部实现分别记录，避免将启发、代码复现和权重推理混在一起。

| 阅读 | 对本片的具体影响 | 本轮证据和边界 |
| --- | --- | --- |
| [VideoMemory，2026](https://arxiv.org/abs/2601.03655) | 把人、车辆和道具的记忆分开维护。父亲与女儿各有一张参考，碰拳镜头同时使用两人参考和新构图。维修席、F40 和旧头盔沿用各自独立参考。 | [实际条件](conditions.py)与[碰拳回执](logs/memory.json)。模型为 MiniMax H3。本轮没有载入 VideoMemory 权重。重影出现时换出点，跨镜身份仍需复核。 |
| [Toward Physically Consistent Driving Video World Models under Challenging Trajectories，2026](https://arxiv.org/abs/2603.24506) | 把车辆设计速度、横向位移、轮速和追距放在可检查的表中。进入视觉生成后再测画面运动。 | [连续状态](motion/state.csv)、[数值验证](motion/validation.json)、[新旧画面光流](logs/exteriors.json)。预演驱动声音、桥段排演和局部水雾，未训练驾驶世界模型。 |
| [SCENARIO，2026](https://arxiv.org/abs/2611.39719) 与 [Physical Simulator In-the-Loop Video Generation，2026](https://arxiv.org/abs/2603.06408) | 具体定义隔离墩位置、接触时刻、碎片发射点和路面，按事件分开模拟。检查撞击前后是否有可追的动作。 | [碎件代码](impact/rigid_debris_composite.py)。模拟层在合成阶段进入底片，H3 去噪内部没有接物理引擎，也没有重训这两种模型。 |
| [PhysGaussian，2023](https://arxiv.org/abs/2311.12198) | 让渲染用的高斯粒子和运动状态相连。程序求解雨滴、轮胎水雾、擦碰火星及两股热气，从三维位置和速度计算含快门曝光的投影协方差，再按深度和透明度合成。 | [雨、水雾、火星](spray.py)与[片尾蒸汽](kitchen.py)。采用程序生成的局部三维高斯粒子，未做材料点法求解或整座城市的多视图三维高斯重建。 |
| [FracGen，2026](https://arxiv.org/abs/2609.38152) | 用材质、断裂位置和损伤是否保持来判断撞车。灯罩、玻璃、漆片和装饰件区分阻力、反弹和色泽。 | [强度对照](impact/README.md)。原有车架未建可断裂连接，缺少逐帧损伤场，不能把增加碎片评为完成结构损伤。 |

## 已有技术的去留

- 三维高斯泼溅（3D Gaussian Splatting，3DGS）的旧车扫描没有独立可驱动的轮组和本片车型。将旧车插入会让主角再次换车。现有[扫描实验](../2026-12-14-vehicle-splats/README.md)和[桥上预演](motion/README.md)分别用于判断外观覆盖与车序。
- 英伟达深度学习超级采样（Deep Learning Super Sampling，DLSS）在项目[既有八帧对照](../2026-12-14-splat-dlss/README.md)中未胜出。新 H3 底片没有同步深度、抖动和逐像素运动矢量。本片按原有画面裁切、缩放、调色和编码，没有声称用过 DLSS。
- 条件控制网络（ControlNet）、低秩适配（Low-Rank Adaptation，LoRA）和整车有限元分析（Finite Element Analysis，FEA）没有进入推理。服务验证过的条件是首帧、首尾帧和参考图组合。分件车壳、材料参数和碰撞状态一致性仍是重开结构破坏实验的必要输入。
- 参考标准沿用[四条 B 站样片的时码记录](../2026-12-15-wheel-review/README.md)及[分段观察](../2026-12-14-reference-review/README.md)。重点检查近景接地、机位反打、材质与群体反应。本轮没有重新播放四段网站视频，没有把网站原片送入生成。
