# G26 · 真实车辆材质监督与零调整复验

[轮胎候选原速](outputs/tyre.mp4) · [120 帧每秒](outputs/tyre-120.mp4) · [四倍慢放](outputs/tyre-slow.mp4) · [最终五屏对照](outputs/final-compare.mp4) · [五屏慢放](outputs/final-compare-slow.mp4) · [零调整基线](outputs/neutral.mp4)

**联合验收未通过。只保留轮胎候选用于后续对照。** 同一编码下，轮胎亮度分布去掉中位数后的误差从 3.971 降至 2.989，四类平均从 12.106 降至 11.858。改善较小，白门、玻璃与黑色车漆没有足够证据。最差帧的边缘偏差从 1.40 增至 5.20 像素。肉眼看胎肩暗部变化很轻，翻滚时底盘仍然像规则筋板，玻璃没有真实透反射。不能据此判为整车更真实。

## 问题和数据

问题是固定 [G18 联合主镜](../joint/joint-120.mp4) 的 480 个物理时刻，实拍材质样区监督能否改善局部对比度，同时保住亮度、轮廓、高光和时序。若改变量主要来自曝光、编码，或出现边缘退步，拒绝整组晋级。没有修补视频几何、增删火星、改车辆轨迹或补帧。

- 教师来自用户提供的[金库片段](https://www.bilibili.com/video/BV1W6yHzhEDa/)，852 × 480，每秒 30 帧，约 670.33 秒。只在本地读片，由代理核对画面并标注样区。公开内容仅含样区坐标、时码、亮度分位数和哈希。原片未分发。影片包含调色及特效，材料测量不具备实验室标定效力。
- 训练使用 60、88、130、235、242、291、305 秒的 19 个样区，共 156,878 个缩放后像素。复验使用 228、333、375 秒的 8 个样区，共 14,967 个像素。涉及不同车辆、角度与光照。近正视和掠视由画面粗分，同车型同步多机位仍缺失。[原始观测及输入摘要](evidence/observations.json) · [样区坐标与统计](observations.py)
- [三维材质缓冲](geometry.py)每个物理时刻独立投影。分别记录黑漆、玻璃、暗色非金属车轮表面、白门漆和视线与法线夹角的余弦。车轮分类是橡胶代理，不能保证排除所有黑色轮毂。车灯、天空和路面不充当漆面监督。材质变化只写入可见范围。主镜的实拍背景仍为每秒 24 张。训练统计每五个时刻取一帧，排除时刻 150–249，对应 24 Hz 的第 30–49 帧。留出在同一场景，不是跨模板测试。

## 每次实训与返工

| 配置 | 采用的技术 | 原速与慢放 | 去偏移误差 |
|---|---|---|---:|
| 联合母版 | 未调整 | [原速](../joint/joint.mp4) · [慢放](../joint/joint-slow.mp4) | 10.114 |
| 统一曝光 | 四种表面共享单一亮度映射 | [原速](outputs/exposure.mp4) · [慢放](outputs/exposure-slow.mp4) | 10.524 |
| 分区网络 | 类别和亮度条件 | [原速](outputs/material.mp4) · [慢放](outputs/material-slow.mp4) | 10.468 |
| 角度网络 | 加入视线与法线的余弦 | [原速](outputs/angular.mp4) · [慢放](outputs/angular-slow.mp4) | 10.138 |
| 全域正则 | 加入未观测亮度范围的斜率惩罚 | [原速](outputs/monotone.mp4) · [慢放](outputs/monotone-slow.mp4) | 10.501 |
| 分区归中 | 每个实拍样区独立减去中位数，训练零截距单调曲线 | [原速](outputs/centered.mp4) · [慢放](outputs/centered-slow.mp4) | 10.338 |
| 轮胎与白门 | 直接调节 YUV 亮度，保留色度和高光 | [原速](outputs/selective.mp4) · [慢放](outputs/selective-slow.mp4) | 9.754 |
| 零调整 | 同一 YUV 流程，残差归零 | [原速](outputs/neutral.mp4) · [慢放](outputs/neutral-slow.mp4) | 10.107 |
| 仅轮胎 | 移除白门曲线后再验 | [原速](outputs/tyre.mp4) · [慢放](outputs/tyre-slow.mp4) | 9.858 |

[首轮五屏](outputs/compare.mp4) · [首轮慢放](outputs/compare-slow.mp4) · [归中返工五屏](outputs/repeat-compare.mp4) · [返工慢放](outputs/repeat-compare-slow.mp4) · [接地画格](evidence/final-panel-249.jpg)

首轮网络在 GPU 2、3 训练，种子 260712，每路 650 步。角度网络和分区网络在未采样亮度处最低导数分别为 −0.394 与 −0.030，直接使用会反转明暗。导出前把残差收缩到全范围导数至少 0.55。增加全域斜率惩罚后原始最小导数为 0.578。虽然分位绝对误差由 46.868 降至 40.549，轮胎平均变暗 14.83 级，去偏移结果反而变差。初选角度网络只留作后续 H3 条件对照。

归中返工在 GPU 2 训练 500 步，种子 260713。每类 65 个可学习导数节点，经插值、积分、零点平移和有界函数构成单调映射。实测斜率 0.622–1.325。保留每帧当前材质的中位数。第一版经 RGB 来回转换，亮度偏移仍在。第二版直接处理 YUV 4:2:0 的亮度平面，轮胎超过 142 编码级不变，保留原色度。白门及轮胎两项是在复用的验证集上筛出的，最终再移除白门。零调整和仅轮胎用相同编码参数，原生片均为 CRF 9。

## 哪些变化可信

[初次复核](evidence/audit.json) · [每个样区独立归中](evidence/centered-audit.json) · [同编码对照](evidence/final-audit.json) · [高光与中位数](evidence/tyre.json) · [全部视频参数、大小与 SHA-256](evidence/final-delivery.json)

旧口径先计算第 3–97 百分位之间的 65 个亮度分位差，再去掉差向量中位数，取绝对值均值。严格口径先对每个实拍样区独立减去自身中位数，再取同材质中位分布和输出对比。各类等权。两者都按 8 位亮度级报告。

| 复用验证集 | 严格归中平均 | 轮胎 | 白门 | 材质中位数偏移 | 高光误差 | 最差帧边缘偏差 |
|---|---:|---:|---:|---:|---:|---:|
| 零调整 | 12.106 | 3.971 | 28.850 | 0.206 | 1.162 | 1.40 px |
| 轮胎与白门 | 11.894 | 2.996 | 29.124 | 0.208 | 3.290 | 3.60 px |
| 仅轮胎 | 11.858 | 2.989 | 28.864 | 0.197 | 1.163 | 5.20 px |

中位数偏移及高光误差对照原始联合母版，后者统计材质内母版亮度至少 155 的像素。边缘偏差取每第五帧中材质表面原始边缘到输出最近边缘的第 90 百分位，再跨帧取最大值。纹理变淡也会引起偏差，不能解释为几何位移。输出是经过编码的实际影片，白门即便没有应用曲线仍有很小编码差异。第 30–49 帧内玻璃有遮挡，证据较弱。

五个模型权重成功导出，首次两个训练进程在生成查找表时因张量类型不同失败，修正后重跑。五次成功训练计时约 18 秒，含训练准备，不含下载、渲染与解码。没有额外视频模型调用。八条四秒重渲染主片及其配套视频无声，原生 480 帧，原速展示取 96 帧，慢放完整保留 480 帧以每秒 30 帧播放。模型由脚本训练，代理选样、审片和决定返工。用户无新增操作，无真人盲审。费用未知，合格 0 秒，跨模板待验证。下一步需要未用于选型的新车轮近景、同车型多角度相机标定和同一编码条件下的表面跟踪。

## 复跑

使用 Rebar 的三维依赖和原始资产环境，Python、NumPy、OpenCV、FFmpeg、PyTorch 2.14.1+cu130。下列命令在本目录副本运行。拥有原片时才需执行 observations.py，否则使用已保存的聚合数据。训练命令在有空闲 GPU 的机器执行。

```bash
python geometry.py /tmp/forge-g26-geo
python observations.py "$LOCAL_REFERENCE" /tmp/forge-g26-geo evidence/observations.json
for mode in exposure material angular monotone; do python train.py evidence/observations.json "$mode" evidence; done
python apply.py /tmp/forge-g26-geo angular material exposure
python apply.py /tmp/forge-g26-geo monotone
python audit.py /tmp/forge-g26-geo
python compare.py /tmp/forge-g26-geo
python train-centered.py evidence/observations.json evidence
python centered.py /tmp/forge-g26-geo
python audit.py /tmp/forge-g26-geo --extended
python selective.py /tmp/forge-g26-geo
python audit.py /tmp/forge-g26-geo --extended --selective
python compare.py /tmp/forge-g26-geo --repeat
python selective.py /tmp/forge-g26-geo neutral
python selective.py /tmp/forge-g26-geo tyre
python audit.py /tmp/forge-g26-geo --extended --final
python compare.py /tmp/forge-g26-geo --final
```
