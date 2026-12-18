# 《双索·留一条路》制作记录

[三机位同刻检查](outputs/three.mp4) · [主镜](outputs/main.mp4) · [主镜无声](outputs/silent.mp4) · [原版在上，新版在下](outputs/before-after.mp4) · [独立移动机位](outputs/dolly.mp4) · [低机位](outputs/witness.mp4) · [两机位早期检查](outputs/verify-two.mp4)

## 第一批 · 保留动作，更换街面

**问题**　在不替换车辆、不更改接触、机位和速度的条件下，让商店、车漆与湿地在同一个空间里反光，能否改善双撞的观感？如果把原来能读懂的碰撞挡住，或者道路、窗户随相机飘动，退回改布景。

- 输入为 [Switchyard](../2026-12-17-switchyard/README.md) 的 51 至 55 秒，取第 1224 至 1319 帧，24 帧每秒，单视角 1344 × 588。旧牵引车仍为 G63。警八、警九与库体的直接接触发生在片内 1.167 秒与 2.058 秒。未使用外部电影的画面或音频。
- [先前街角试验](atlas/README.md) 仍有低位空洞。此版由自托管 MiniMax-H3-Image 生成六张 1344 × 768 店面与楼面，沿三维街区外墙铺设。Blender 4.5.18、Cycles、OptiX、每像素 18 个样本。路面分区反光、车漆、路标与楼面共同变化，属于整组制作对比，不能将观感差别单独归于模型。原有烟尘来自前轮素材。这组无视频重绘、无插帧、未启用深度学习超级采样。
- 主镜看得到库角先撞近侧警车，再穿过散开的摊架击中远车。低角度在第二次接触时被扬尘遮挡。首层的暖光和地面反光更丰富，但同一间店铺连续重复，地面白色箭头太亮，斑马线边缘有厚度。第一版退回修路标和橱窗。外观还未达到 [Crosshaul](../2026-12-17-crosshaul/README.md) 的实拍感。
- [脚本与参数](production/) · [本轮场景提示词和种子](prompts/) · [生成的立面](stills/) · [逐镜哈希及解码检查](evidence/) · [G63 资产署名与许可](../2026-12-17-switchyard/vehicles/ATTRIBUTION.md)。本轮包含该车型的衍生内容沿用 CC BY-NC-SA 4.0，限非商业使用。
- 这次立面提交 6 次，6 张返回，4 秒三种角度共享同一事件，不能按 12 秒合格成片记账。实付未知。审片为制作方抽查与解码检查，无独立观众通过记录、无独立指定导演模型结果。外观合格秒数暂为 0，跨模板待验证。

### 复跑

依 [前轮环境](../2026-12-17-switchyard/rerun.md) 准备资产、Blender 和烟尘序列。下列命令在项目根目录运行，首个参数为可用的本机 GPU 序号，按需更换。先从街道空镜生成的立面已随本轮提供。复跑不需要额外提交图像任务。

```bash
p=research/2026-12-18-harbor
export VERSION=5 START=1224 END=1320 SPP=18
bash "$p/production/render.sh" 0 main
bash "$p/production/render.sh" 0 dolly dolly
bash "$p/production/render.sh" 0 witness witness
# 将 .runtime/harbor/frames 下的三个镜头目录链接到 .runtime/harbor 下同名位置
for camera in main dolly witness; do
  ln -s "frames/$camera" ".runtime/harbor/$camera"
done
python "$p/production/negative.py" main dolly witness before-after:base:main three:main:dolly:witness
ffmpeg -v error -i "$p/outputs/main.mp4" -c:v copy -an "$p/outputs/silent.mp4"
```

## 后续批次的准备

[皮卡模型、座位与轮组验证](trucks/README.md) · [五分钟剪辑台本和原创声轨](editorial/README.md) · [制作计划与验收条件](../../docs/production-plan/README.md)

两台皮卡共用有出处的双排座基础网格，具有各自的涂装、左侧驾驶位和拖点。试装图只检验装配。新车需另算动力学，旧车双撞时间只用于临时音轨。五分钟计划中的第 94 镜锁定为连续十三秒，单独接受碰撞和机位复核。当前表内镜头数、声轨时长和首帧数量均不能作为成片时长。
