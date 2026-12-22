# G1 条件构建

本目录只构建 H3 的参考视频和空间条件，不输出候选成片。参考视频的像素来自 Keelson 的 Light/held 生成影像，物理和几何数据只用于条件掩码，不混入三维渲染像素。

四个变体共用同一规格。它们以 Keelson Coherent 为父版本，每次单独改变一个主要条件。`rear` 把可见的车牌、尾灯、后围和后轮当作同一个后围组，用 Light 手工标记的轨迹拟合二维相似变换，在遮挡或拟合失败时关闭新约束。`load` 用车顶间隙、接近速度、支撑修正和压溃历史构造有记忆的接地强度，并把同一状态反馈给落地位置和有限滚转响应。该数值无质量和惯量标定，不称真实力或新物理解。`damage` 分开记录侧门、下后围和车顶的永久损伤，只在各自的新载荷窗口增长。`combined` 只供三项独立结果有互补收益后复验。

```bash
PYTHONDONTWRITEBYTECODE=1 .runtime/gl/bin/python \
  research/2026-12-22-rsi/controls/build.py \
  --variant rear --output .runtime/rsi-controls

for variant in load damage combined; do
  PYTHONDONTWRITEBYTECODE=1 .runtime/gl/bin/python \
    research/2026-12-22-rsi/controls/build.py \
    --variant "$variant" --output .runtime/rsi-controls
done
```

输出位于 `.runtime/rsi-controls/rear/`。`clip.mp4` 是 1344×624、96 帧的生成参考，远端预处理会补成 107 帧。`gates.npz` 保持 `identity/contact/damage` 三个键及 107×256×448 的旧接口。`control.csv` 记录逐帧可见性和拟合残差，`control.json` 记录来源散列与限制。

四个变体的 `clip.mp4` 散列都为 `471898813edf7df5af4561daebeb5ca6779c17e4565960af6b8fca0212a17c52`。这是刻意冻结的父代参考，单项实验只改变一个条件通道。与父代逐像素比较，rear 只改变 identity，load 只改变 contact，damage 只改变 damage。combined 的三个通道分别等于三个单项变体。

load 在原生 120 Hz 状态上执行有界隐式迭代。反力强度驱动刚体沉降、局部压溃回缩和滚转响应，这些状态又返回同一步及后续步骤的有效间隙。发生穿入时，单向支撑把间隙保持在 1.5 毫米。关闭上述反馈的载荷序列与开启反馈的序列一起写进 `control.csv`，用于消融。当前实测最大新增支撑为 2.631 毫米，固定点最大残差低于 `9.93e-6`，最多迭代 15 次。所有状态都在预设界限内。该求解没有车型质量、惯量、结构刚度和材料标定，结果只能作为相互耦合的生成条件。

复跑测试如下。测试会在临时目录中重建四个变体，检查视频规格、三个单项通道隔离、combined 并集、尾帧补齐、双向反馈消融差异、非穿入和求解收敛。

```bash
PYTHONPATH=research/2026-12-22-rsi/controls \
  PYTHONDONTWRITEBYTECODE=1 .runtime/gl/bin/python \
  research/2026-12-22-rsi/controls/test_build.py -v
```

本目录没有运行 H3，也没有生成待验收视频。是否改善牌照、车顶接地和车损历史，必须以实际四秒输出为准。
