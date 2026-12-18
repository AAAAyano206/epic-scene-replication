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

## 第一批返工 · 让白线贴地

[上下同步检查](outputs/revised.mp4) · [主镜](outputs/wet-main.mp4) · [低机位](outputs/wet-witness.mp4)

按先前相同的时钟、摄影机与渲染采样，使用 VERSION=7，输出目录改为 wet-main 与 wet-witness。将白线落回路表，取消标线的投影阴影，加入磨损。新增店铺过梁、挑檐与地砖接缝。两条 96 帧画面和一条同步片均通过全片解码、声画长度与相邻重复帧检查。只重复利用已生成的六幅立面，没有新增模型请求。没有独立观众实测。

独立审片任务指定 GPT-6.3-Astra。该代理在没有看制作说明的情况下检查了前一版无声片 96 帧及对照关键帧。没有独立的后端回执，也没有连续原速人工播放记录。它在 1.25 至 1.75 秒指出车尾抬升过于平顺，在 1.88 至 2.25 秒不能确定是库体还是散架构件造成第二次侧翻。此前制作方对第二撞可读性的判断过于乐观，予以撤回。

本版在 0.79 秒与 1.17 秒逐帧查看，斑马线白板感减轻，窗下有了遮檐。2.08 秒第二辆车与摊架仍然重叠。保留湿地、路标和店面改动，双撞的画面因果仍退回，下一轮需要把街具避开接触视线，按皮卡状态重新模拟。没有把旧车结果计入新车进度。

### 换车试装的兼容性

本机 Blender 5.3.1 可以加载原始皮卡，渲染机的 Blender 4.5.18 报 EXT_meshopt_compression 不可用。用 [解码脚本](trucks/decode.js) 和 meshoptimizer 1.3.0 展开同一网格的顶点和索引，保留量化、层级、轮组和材质参数，输出 pickup-legacy.glb。移除该版本不支持的 KTX2 烘焙遮蔽图和胎纹法线，改用现场遮蔽和程序橡胶材质。旧版本的适配文件与原始 CC0 模型同时保留。启用 SCUFF=1 时在蓝车左前轮眉添加两道贴着圆弧的浅底漆磨痕，仅用于擦碰后的时段。

## 第一批慢放复查 · 岗亭挡住了什么

[原速](outputs/wet-main.mp4) · [五倍慢放，静音](outputs/street-slow.mp4) · [逐帧处理回执](evidence/ngx-street.txt) · [解码证据](evidence/street-slow.json)

沿用旧车和同一摄影机，单独检查街面翻修后，能否从慢放里看清两次撞击的接触关系。源片取 51.800 至 53.600 秒，末端不含。Blender 4.5.18 输出 216 个 1280 × 560 的线性 OpenEXR，时间间隔 1/120 秒。NVIDIA 深度学习超级采样（Deep Learning Super Sampling，DLSS）在 216 帧上均返回成功。以当前曝光和时域重建的线性残差控制混合比例，再由 AgX 调色，导出 1920 × 840、每秒 24 帧、9 秒。没有补帧，使用 1, 2, …, 216 的逐张曝光顺序。超分辨率仅用于这项对照。

**退回旧版机位与街具布置。** 第 40 至 55 帧岗亭占据黄车附近视线，到第 158 帧前后另一辆警车与金库的接触仍被遮住。216 帧均可解码且画面散列不同，不能据此判定动作清楚。后续重算改变拦截车进入时机，让撞翻的警车带倒岗亭。独立人类观众未验收，实付未知，跨模板待验证。

复查时先在空闲设备用 `NGX=1 HZ=120 WIDTH=1280 HEIGHT=560 START=6216 END=6432 VERSION=7` 调用 [渲染入口](production/render.sh)，再用 [超分辨率处理](production/resolve.sh) 和 [母版编码](production/rushes.py)。必须有可用设备、许可运行库及旧版场景。不要把这段和新版皮卡主镜相接。
