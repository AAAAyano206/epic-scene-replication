# 车辆边缘可见性检查

## 用途

逐帧检测视频中的前景车辆，检查画面最左侧目标车是否接近或越过左边界。输出完整检测框、风险区间、最小边距、漏检区间和低置信区间，供模型审片与人工复核使用。

这项检查不能识别特定车型身份，也不能凭检测框证明车身从未被裁切。检测框左边界小于或等于画面边缘时记为 `predicted_clipped`，在画面内但接近边缘时记为 `border_risk`。没有检测到合格车辆时记为 `missed`，保持“漏检”和“预测裁切”分离。

## 输入与输出

- 输入为本地 MP4。视频不会上传。
- 输出为 JSON，包含输入 SHA-256、模型版本、阈值、逐帧全部检测框、按左到右排序的 `foreground` 三车框、不确定原因和汇总区间。
- 默认从每帧最大的三个前景车辆中选取最左侧车辆作为目标，适用于本项目的左黑、中红、右银构图。
- 在选取前执行跨类别非极大值抑制（Non-Maximum Suppression，NMS），同一辆车即使同时被判为 `car` 和 `truck` 也只保留最高置信框，避免重复框挤占三车名额。
- 当一帧已有三个高置信候选时，低置信框不参与三车选取，避免路牌等误检挤掉真车。高置信候选不足三个时会回退使用低置信候选，以保留夜景弱检测，同时把该帧标记为不确定。

## 运行

使用已有 OpenCV 4.10 或更新版本的 Python 环境。首次下载约 8.7 MiB 的 OpenCV Zoo YOLOX-S INT8 权重，脚本会校验固定 SHA-256，权重保存在被忽略的 `.runtime/`。

```sh
python3 skills/_shared/vehicle-visibility/download_model.py
python3 skills/_shared/vehicle-visibility/check_visibility.py \
  path/to/video.mp4 path/to/visibility.json
```

夜间片可把检测阈值降至 `--confidence 0.12`，同时保留默认 `--uncertain-confidence 0.35`，让弱检测进入不确定帧。每个新模板必须人工查看风险区间附近原帧，不能只用自动汇总判定通过。

## 模型与边界

模型来自 [OpenCV Model Zoo 的 YOLOX](https://github.com/opencv/opencv_zoo/tree/main/models/object_detection_yolox)，使用 COCO 的 `car`、`bus` 和 `truck` 类，OpenCV Zoo 采用 Apache-2.0 许可。固定模型文件为块量化版 `object_detection_yolox_2022nov_int8bq.onnx`，SHA-256 为 `dcaae0aaa2fea4167f89235ee340eb869d3707b25712218d4c7ce921ac90e2ba`。

- COCO 类别不会区分红车、黑车和银车。目标选择依赖构图规则，不等同身份跟踪。
- 框是检测器估计，贴边意味着高风险。框离边界有余量也不能证明保险杠、后视镜等所有部件完整。
- 远处背景车可能进入检测结果。面积和垂直位置过滤只针对车队位于画面下半部的镜头。
- 夜间、强眩光、遮挡和生成画面畸变会增加漏检。低置信和目标数量不等于三辆的帧会列入 `uncertain_ranges`。
- 结论必须与连续帧审片、提示词和首尾帧约束共同使用。

