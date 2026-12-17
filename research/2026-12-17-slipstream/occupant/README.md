# 第十六版乘员分段响应

本目录只回答一个问题。保持第十五版整车 2,150 个 120 Hz 时刻、左座左舵、三点式安全带、座椅和双手握盘关系时，能否让骨盆、胸廓、双肩、颈部和头在碰撞中具有可辨的先后和相对运动，同时不穿出既有驾驶舱。

## 输入与方法

[solve.py](solve.py)读取定稿车辆的世界速度、姿态和角速度，把车辆加速度转换到车体坐标。七点对称核抑制数值微分的单帧尖峰。骨盆、胸廓、头颈和双肩各用临界附近阻尼的二阶响应，按 120 Hz 显式积分。骨盆受座椅和腰带约束最强，胸廓允许更大的迟滞；头颈在胸廓位姿上追加柔性响应。斜跨驾驶员左肩的安全带使左肩比右肩刚度更高、行程更小。双臂跟随各自肩部，已有渲染器继续把手掌末端锁在转动的方向盘上。

模型的分段受公开试验方法启发。[NHTSA 的 THOR-50M 汇总](https://www.nhtsa.gov/sites/nhtsa.gov/files/2024-02/16180-NSR-231221-002_SAE_THOR-50M%20response%20during%20frontal%20crash%20tests%20%28FMVSS%20208%29-tag.pdf)记录了带约束驾驶员的头、颈、胸和肩带测量；[NHTSA 数据库说明](https://www.nhtsa.gov/research-data/databases-and-software)说明车辆碰撞数据库包含工程测量数据；[受约束人体替代物对比研究](https://pmc.ncbi.nlm.nih.gov/articles/PMC3256835/)指出头颈轨迹受胸廓运动影响，不能把头和胸看成一个刚体。当前影片没有取得本车型、该座椅、该安全带与该碰撞方向的假人时间历程，因此没有把公开试验的伤害数值套到本片。

[scene/occupant.py](../scene/occupant.py)在同一张展开网格上计算骨盆、胸廓、头、左臂和右臂的五组羽化权重。头颈、肩和腰部都有平滑重叠，不切开三角形和拓扑。眼镜随头，斜跨织带随胸廓。渲染接口为：

```python
from occupant import blend

rows, weights, transforms = blend(ROOT, registered_driver, driver_accessories)
# rows: (n,10) expanded xyz/normal/rgb/tag triangles
# weights: (n,5), 每个顶点总和为 1
# transforms: (2150,5,4,4), vehicle-local column-vector matrices
# GPU 在同一顶点混合 5 个变换，再乘整车矩阵。
```

主渲染器可用 `shader_source()` 给既有顶点着色器加入 `skinA`、`skinB`、`human[5]` 和 `oldHuman[5]`，用 `vertex_array()` 建立这一个特殊顶点数组。每格在绘制前把 `matrix_bytes(transforms[i])` 和前一格写入两个矩阵数组。此时 `model`、`lastModel` 是当前与前一格的整车矩阵，模式为 6。既有方向盘手掌锁定改在模式 6 后执行，手和盘仍共享转角。

## 复跑

从项目根目录执行，固定本机线程数：

```sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
.runtime/gl/bin/python research/2026-12-17-slipstream/occupant/solve.py
.runtime/gl/bin/python research/2026-12-17-slipstream/occupant/validate.py
```

[motion.npz](motion.npz)记录五组位姿、车体局部加速度和枢轴，[summary.json](summary.json)记录输入与输出哈希和峰值，[validation.json](validation.json)记录网格分组、刚体矩阵和驾驶舱包络检查。五组都与整车使用相同的 120 Hz 时钟，没有插帧。

## 边界

这是面向画面的受约束多刚体近似。它没有人体组织、椎体、肋骨、关节力矩、主动肌肉、气囊、带限力器、预紧器或人体损伤指标。公开 THOR 数据只用于选择“骨盆强约束、胸廓受带、头颈相对胸廓、双肩不对称”的结构关系，没有用于标定本片的峰值。当前通过项只表示三维包络、矩阵连续性和分段运动可复跑。实际视觉结果仍须在驾驶舱和外景破窗机位审片。


## 倒扣后的负荷

初次整片复核发现，车辆倒扣滑行后驾驶员接近直坐。旧计算把整车质心减速作为主要输入。终版按每一格车身旋转将重力转入车体坐标，扣除直立坐姿原先平衡的静载，给颈部加入相对质心的角加速度和向心加速度。三点带承载后的前移和偏转有独立的阻尼响应。此项取值为拍摄假设。两肩分别响应，握盘约束保留。

[最后一次求解](summary.json)的头颈相对角峰值为 18.17°，胸廓转角峰值 12.21°，胸廓平移峰值 46.84 毫米。肩部转角峰值左 4.66°、右 7.35°。以最后一帧为例，头相对胸廓还保留约 6.62° 的前屈分量。[最后的几何核查](../evidence/headroom.json)对实际传递了顶边梁形变的车顶和 1,024 个随动头顶点逐格测量，1.76 米顶衬代理的最小竖向间距为 47.77 毫米。另按外板底面 1.82 米叠加薄板弯曲，最小竖向间距 86.07 毫米。后者未求解折叠后的侧向映射。两项均不用于人体安全判断。

[副驾镜头](../scene/response.py)的光心和三轴一起固定到车身，翻转时只有窗外地平线随车相对转动。驾驶员脸部表情、手指握力和软组织形变仍欠缺。
