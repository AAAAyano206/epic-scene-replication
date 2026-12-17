# 碰撞慢放的超分辨率

只给碰撞慢放使用 NVIDIA Deep Learning Super Sampling（DLSS）Super Resolution。光线追踪使用 Blender Cycles 和 OptiX。每个原生时刻都有独立的颜色、深度和运动向量，深度按照相机近远裁面转成硬件深度，运动向量按当前像素指向上一帧转换。每个时刻应用八相位 Halton 投影抖动。第 6098 格重置时域历史，第二撞沿用同一份历史。没有生成中间帧。

输入是 1280 × 560 线性多层 OpenEXR，输出是 1920 × 840。对高对比遮挡边缘，按当前曝光与时域结果的相对色差抑制历史，保留 13% 到 59% 的 DLSS 结果。再经 Blender AgX 还原、统一调色和五倍慢放。这种混合可能软化轮辐和碎玻璃，不能把 1920 像素说成原生拍摄宽度。

[run-stream.sh](run-stream.sh) 按顺序喂给同一个 NVIDIA NGX 实例。[stream_pack.py](stream_pack.py) 在磁盘上保留同帧半精度颜色的硬链接，只有对应输出完整落盘后才清理可消耗的源文件。[grade-stream.py](grade-stream.py) 每批 72 帧做约束与显示变换。运行依赖为已授权的 DLSS SDK、NGX Linux 运行库、Vulkan、OpenEXR、OpenCV、NumPy、编译器和[仓内 NGX 调用程序](../../../skills/splat-dlss/ngx.cpp)。专有 SDK 和驱动未再分发。实际运行参数见[复跑说明](../rerun.md)。
