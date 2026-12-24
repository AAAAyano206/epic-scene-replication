# K1 / K2 的深度输入（来源与方法）

- `depth_01..06.png`：六个 R7 机位（01 front, 02 f34, 03 side, 04 r34, 05 rear, 06 oside）的 **Blender Cycles Depth 真实相机 Z** 导出的 8-bit 逆深度图（1024×576），**不是彩色图**。用于 Krea2 depth-control 条件（K1 全 6 张、K2 的 04/05）。
- 导出脚本：[../code/k1_depth.py](../code/k1_depth.py)（`blender -b -P code/k1_depth.py -- --root <assets> --out out/k1_depth`，输出 `depth_0001..0006.exr`，Compositor File Output，`use_pass_z=True`）。**只有原始 GLB + 地平面；不含 R7 新加制动盘/中心盖几何**，机位与 R7 六机位相同。
- EXR→PNG：[../code/k1_depth_to_png.py](../code/k1_depth_to_png.py)。实测方法：z<=0→600 m；clip 到 [4,600]；inv=1/z；1–99 百分位 normalize→0..1；near=255 亮、far=0 暗；8-bit PNG。
- 调用（去敏）：在逐轮私有工作目录中跑 Krea2 ComfyUI 原生 runtime（`runtime.py <jobs.json>`，headless、同进程加载 turbo-bf16 / qwen3vl 4b bf16 / qwen_image_vae；不启动服务、不改共享文件）。jobs 每项含 `prompt,width=1024,height=576,seed=1287,model=turbo-bf16,encoder=bf16`；K1 每项另加 `depth=k1-depth/depth_NN.png,strength=1.0`。K1 与 K2 深度图同文件；K2 无 depth 对照只删 `depth`/`strength` 两个字段。
- 六个 K1 job 的 metadata 中 `depth_passes=8`（控制通路执行）。K2 的 04/05 同为 8；无 depth 对照为 `{}`。
- 私有运行路径、机器地址、权重路径不入库：这里只给相对输入与公开脚本。
