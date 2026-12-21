# 四秒镜头的生成记录

所有运行在私有工作目录执行。依赖与上一轮相同，要求兼容 MiniMax-H3 的 SGLang、CUDA、PyTorch、NumPy、FFmpeg 以及带 env.sh、generate_video.py、模型权重的 H3_BASE。不要在共享服务上注入钩子。仅在独占的空闲显卡、本地回环地址和可用端口运行。模型安装和私有缓存没有打包。

1. 将本实验目录作为工作目录。把 [Rivet 同车型物理母片](../../2026-12-21-rivet/outputs/taurus-physics.mp4) 的前 480 帧复制到 assets/colour.mp4。将灰模 120 帧每秒文件复制到 assets/grey.mp4。两者都是 1344×624。也可直接使用本轮提供的 evidence/colour-120.mp4 和 matte/guide-120.mp4 作为对应输入。用 [输入散列](../evidence/inputs.txt) 校验。实拍化图片保留在 prompts。
2. `bash worker/prepare.sh colour grey` 逐五帧采样，画幅上下各复制 72 行边界像素，保留物理第 0、5 到 475 帧。模型按 17n+5 对齐到 107 帧，最后 11 帧引导使用末帧延长，输出只截取前 96 帧。图片同比例适配后也作相同外扩。
3. 以显卡 2 为例，执行 `RESIDENT_VAE=1 OMP_NUM_THREADS=2 bash worker/launch.sh video 2 43750 44612`。每工位保持串行。启动器将兼容性代码放在独立目录，不能复用同一目录中的端口标记。检查服务健康后提交。其他显卡的服务端口为 43610 加显卡序号乘 70。
4. 运行例见下方。每条只接收一次，logs 下保留该条配置、起止、服务回执和有引导时的逐步记录。重复运行需换独立目录。回执请留在私有环境。
5. 运行 `bash edit/export.sh takes/c1.mp4 outputs/c.mp4` 等导出静音文件。显示 A/B/C/D 的命令为 `python edit/review.py compare a b c d`。逐帧检查使用 `python edit/review.py audit evidence/ids.npz p g a b c d c2 b2 c3`。对照字幕用 macOS 华文黑体和 Arial。检查生成服务退出后清理本次工作目录 ramdir 所列专用缓存。

```bash
bash worker/take.sh 2 a1s colour 14 0.48 9652242 colour
bash worker/take.sh 3 c1 free 14 0.48 9652242 photo
bash worker/take.sh 3 c2 free 14 0.48 9652242 photo end
bash worker/take.sh 3 b1 grey 14 0.48 9652242 photo
bash worker/take.sh 2 b2 grey 14 0.48 9652242 photo end true
bash worker/take.sh 2 c3 free 14 0.48 9652242 photo end false timing
```

## 变量

A/B 均在去噪时使用 H3 的视频编码器逐段编码完整引导，并把预测样本拉向该表示。权重图全零，即空间一致，强度从约 0.86 降至 0.48，另带低频修正。B 也可能把灰色当作材质复现。此处复用原有引导实现，没有训练新网络。C/C2 完全绕过整段引导，时间和机位以首帧、描述和结果复核控制，未给相机矩阵或精确轨迹。C2 的尾帧作用在模型内部第 106 帧，放映时不会拿这张参考图替换第 95 帧。

B2 仅在前 7 步加入灰模修正。用相对采样进度 p，强度为 max(0, 1 − p/0.48) 的 1.25 次方，乘以 0.36 倍原始偏差与 0.28 倍低频偏差之和。日志中的 alpha 字段为共用的强引导计算值，B2 实际执行以 early 分支和残差为准。

C3 与 C2 唯一主动变化为文本文件从 lens 改为 timing。工位 3 启动早，C、C2、B 使用原版整段读取实现。工位 2 重启后用分块读取和同一数据顺序，额外支持 B2 的提前释放。没有重新训练模型。
