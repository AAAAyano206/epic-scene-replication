# 十五版白车身内部骨架

本目录回答一件事。黑车外壳破损后，是否能露出有纵梁、横梁、立柱、门槛和底板的连续内部结构，并让这些结构随同一套 225 节点车身笼发生永久压溃。

## 授权来源

使用 NVIDIA SimReady 的 `carFrame_car_frame_assembled_a01`。项目经 Sandflow 重写为 Sand3D 数据，再由 BlacksmithAI 重建为 STEP 和 STL。其[资产页面](https://blacksmithai.org/cad-library/car-body-frame)列出 51 个零件、1,846 × 4,956 × 1,284 毫米外形和 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 许可，并明确允许署名后的商业使用。原始 NVIDIA 路径和 Sandflow 数据集也记录在该页面。下载的合并 STL SHA-256 为 `e5725380415098e5cdb769f0241e2b13a51293743fe16248c77247db22f5948f`。

来源模型是轿车白车身，不是影片黑色 SUV 的精确 CAD 或有限元网格。[转换脚本](build.py)只把供体的底架和下部冲压梁映射到既定黑车轮廓；供体轿车上舱与 SUV 窗孔不匹配，因此没有保留。SUV 的左右顶边梁、四道顶横梁、A/B/C/D 柱、门槛梁、腰梁、地板横梁和中央通道按 V14 外壳实际柱位重建，柱和梁位于外皮内侧，不穿越玻璃开口。这是面向画面的结构代理，不能证明影片车型采用相同钢级、板厚、焊点或载荷路径。

输出 [frame.npz](frame.npz) 是 **8,059 个三角形、24,177 个展开顶点**，其中供体下部结构 7,687 个三角形，本车上舱承载框 372 个三角形。字段为 `position`、`normal`、`color` 和 `tag`。坐标为车体局部米制，正 X 向右、正 Y 向前、正 Z 向上。边界完全位于 V14 形变笼内，渲染时和外壳共用 `cage_displacement_local`，不再建立第二套动画。最终文件 SHA-256 为 `30deb0a66d4c75da49ecd8b30a53af684e1ddff646cdf95b553f4c6b4c3865ab`。

[head-clearance.npz](head-clearance.npz) 提供左右前排 2 个固定头顶参考点的 2,150 帧顶衬位置和竖向净空。初始参考为 0.190 米；压溃后左侧最低 -0.01393 米、右侧最低 0.000456 米。负数不是伤害判断，而是明确告诉乘员链路：固定坐姿会穿入压溃后的顶衬，必须按同帧车顶形变下沉或侧倾并重新检查三维头部包络。

## 压溃尺度依据

[IIHS 车顶强度程序](https://www.iihs.org/media/46940e89-46cb-4e6e-81ee-8230bb3b5dd9/Qk3tzg/Ratings/Protocols/current/test_protocol_roof.pdf)把 127 毫米压板位移内的峰值强重比作为评分依据，压板侧倾 25 度，试验速率为每秒 5 毫米。其“良好”门槛为强重比至少 4.0。[NHTSA FMVSS 216a 实验程序](https://www.nhtsa.gov/sites/nhtsa.gov/files/2023-06/TP-216a-01.pdf)要求压板速率不超过每秒 13 毫米，并在达到规定载荷、头型力超过 222 牛或行程超过 127 毫米时停止。两者都是准静态合规试验，不等同于影片中的动态翻滚。本轮仅用 127 毫米作为“已经明显压溃”的公开尺度参照，没有把程序门槛冒充该车的试验结果。

## 复跑

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
.runtime/splats/env/bin/python research/2026-12-16-keel/frame/build.py
.runtime/splats/env/bin/python research/2026-12-16-keel/frame/validate.py
.runtime/splats/env/bin/python research/2026-12-16-keel/frame/head-clearance.py
```

验证检查三角形、法线、米制边界和屋顶顶点数量。外观是否像真实暴露的车身结构仍需随最终渲染审片，不能由结构计数判定。

## 影片内的变形和检查

拍摄前先以 [refine.py](../scene/refine.py) 细分过长的面。车顶和门框处最长边控制在约 122 毫米，漆面为 55 毫米，让长梁中段也能随变形笼压弯。由 [seating.py](../scene/seating.py) 传递横梁到边梁和上门框的位移。此处属于几何绑定和地面容差修正，未再反馈到求解。单独统计 27,474 个上车身顶点，最终画格修正前的最低点为路面下 2.99 毫米，渲染端保留 2 毫米下限。[接地明细](../evidence/contact.csv)保留修正前后的数值。

以[移动头顶采样](../scene/headroom.py)在最终绑定上重新计算 1,024 个点和 2,150 个时刻，[最小间隙](../evidence/headroom.json)为 47.77 毫米。这项几何检查只覆盖模拟顶衬，无法推断乘员伤害或证明安全。
