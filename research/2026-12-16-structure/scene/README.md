# 同一套结构状态如何进入两种画面

[正片翻滚源](../outputs/roll-wide.mp4) · [结构网格](../vehicle/outputs/rollover-suv.mp4) · [高斯场景与超级采样](outputs/dlss.mp4) · [相同输入的双线性放大](outputs/bilinear.mp4) · [设备回执](outputs/result.log)

## 进入五分钟成片的部分

第 89 镜采用[维修后的黄墩底片](../wall/held.mp4)。[fieldmap.py](fieldmap.py) 对每个求解采样用刚体最小二乘拟合分离整体姿态和残余变形，消除把整车转角当成车身压溃的问题。[impact.py](impact.py) 按[标定点](register.json)定位挡风框、车柱和底板，用结构两侧的高度差控制局部位移。源镜头第 60、61、77、100、126、225 帧配到求解第 0、0.3、2、9、16.434、115.434 个采样。该映射对准拍到的接触事件，保留源画面的 226 格时间次序。结构运动与摄影机没有通过物理引擎联合反解。

底护板取自[车辆表面](../vehicle/outputs/canonical-mesh.npz)，[截取脚本](plate.py)得到[几何回执](undertray.json)与[材质图](undertray.png)。护板加强筋为程序纹理。第一遍中网跟着柱子弯曲，[失败片](failed/pass1.mp4)的投影峰值约 41 像素。第二遍减小刚性区域的位移，峰值约 23 像素，见[逐格记录](../logs/impact.json)。[第一版源代码](failed/pass1.py)与[第一版高斯场景](failed/first-world.py)是归档副本，按当时位于 scene 目录的相对路径写成。

[宽银幕处理](../open-matte.py)只延伸两侧空白区。中间 998 列在编码前逐像素相等，编码后复核、输入与输出哈希见[派生核验](../logs/quay-cut.json)。第 88 镜以相同机位、车头和黄墩向前预留 46 帧，详见[合成方法](../pass/README.md)。

## 单独运行的三维验证

用三维高斯泼溅（3D Gaussian Splatting，3DGS）把 [125,000 个固定材质点](surface.py)绑定到同一车壳。随机种子 16169300。每个点按最近八个结构节点的距离衰减，刚体旋转单独处理。加上固定港池、吊机和路面，[世界坐标](world.py)共 210,141 点。当前渲染为表面采样的高斯场，未使用多视角实拍训练。整车、摄影机与前一帧的点一一对应，能输出深度和运动向量。

用 [render.py](render.py) 生成 768×432 线性颜色、深度、运动向量与抖动序列，调用 Vulkan 与 NVIDIA NGX 的深度学习超级采样（Deep Learning Super Sampling，DLSS），在 GeForce RTX 5090 计算 1152×648 图像。144 帧返回值均为 0x1，仅首帧重置。渲染驱动与依赖见[启动脚本](render.sh)和[接口说明](../../../skills/splat-dlss/SKILL.md)。[逐帧数据](outputs/frames.json)保留运动像素、深度、失效构件和刚体矩阵。首轮[车身暗斑](failed/first.mp4)以及[路面雾斑](failed/haze.png)说明材料与背景仍需改善。结构场与实拍质感之间的差距在这条测试片里很明显。

新做的六秒高斯验证未替换正片动作。成片使用求解结果和网格底板局部合成，另保留[第八版](../../2026-12-16-impact/README.md)的高斯道口信号镜头。没有让五分钟成片整片经过 DLSS，也没有得到经真实车型结构参数标定的碰撞复现。跨模板待验证。
