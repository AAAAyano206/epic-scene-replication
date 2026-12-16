# V14 影视车辆资产

本目录只回答一个问题：在保持 V13 ModernGL 几何接口、轮心和结构语义不变的前提下，能否去掉黑车和黄车一眼可见的积木、穿插和纯色块问题，并提供可供裂纹、灯光和材质着色直接使用的分件资产？

## 直接输入

- 黑车机械内核继续读取 `research/2026-12-16-structure/vehicle/outputs/chase-suv.glb`。原始 Tevy SUV 为 CC0 1.0；V14 删除上半旧壳、旧玻璃、车顶架、扰流板与后视镜，重新构建单层方盒外覆盖件。
- 黄车改用 `2019 Lamborghini Huracán EVO` 高模。[原作](https://skfb.ly/pBZKS)由 Galaxy Car Showroom 发布，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 署名，转换了坐标、分件、灯、车漆和轮组，来源见[清单](outputs/yellow-supercar/manifest.json)，许可为 CC BY 4.0。固定公开仓库提交为 `5948d1307f673e98aedae591c0d78c834f184713`，源 GLB SHA-256 为 `7414ca134f854086f91d829f1b96bdf01d16f6d5b06d8ad0382989b862871f68`。
- 检索到的 88.8 万三角形 G-Class 高模虽然页面标注 CC BY 4.0，但下载端要求登录，不能成为无人值守可复跑依赖，本轮未抓取、未复制。

## 黑车重建

黑车保留 `x±1.03、y=-2.20..2.34、z=0..1.92`、前后轴 `+1.47/-1.43` 和轮心 `|x|=.87,z=.369`。V14 不叠加第二个盒状车顶，而是删除原上壳后建立一层连续弧顶及以下可辨零件：

- 四块独立门皮、真实门缝、A/B/C 柱、腰线、门把手、后视镜壳和镜面；
- 六块结构玻璃、倾斜前风挡和两根雨刷；结构后窗直接安装在尾门外皮，六块孔位之外另补尾侧窗、D 柱和后延厢顶，把驾驶室完整封到车尾；
- 只保留上半部的四个轮眉，避免完整圆环穿进车门和地面；
- 分层圆形前灯、日行灯圈、灯罩、贴身后灯罩、与机盖/轮拱连续的圆角前脸和金属开放格栅；
- 单层连续弧顶、弧面机盖、圆滑覆盖件边缘和前后贯通双白条；
- 每轮 56 块胎纹、十辐轮毂、轮圈唇、制动盘与原有卡钳；
- 前后车桥、差速器、控制臂、减振筒、底护板、双排气管和尾嘴；
- 有胎面、胎侧、罩壳、金属圈和空白徽标位的 **0.70 米直径**后备胎。

这些零件是影视几何，不是厂商 CAD 或安全仿真输入。结构求解仍以 V13 笼体和逐帧损伤为准。

## 接口

`outputs/<vehicle>/render-mesh.npz` 保持 V13 字段：`position`、`normal`、`uv0`、`surface_id`、`source_material_id`、`part_id`、`damage_zone_id`。坐标仍为 `+X` 右、`+Y` 车头、`+Z` 上、地面 `z=0`。四轮仍用 `fl/fr/rl/rr`，新增胎纹、轮辐、轮圈和制动盘跟随相同轮心。

稳定材质编号如下：玻璃 `2`、轮胎 `3`、轮圈 `4`、制动 `5`、前灯 `6`、后灯 `7`。黄车同时导出 **61 张源纹理**及 `texture-manifest.json`，材质与纹理绑定到 `source_material_id`；单一 VAO 调色板仍可作低成本回退。

黑车的 `glass-surfaces.json` 显式记录六块玻璃。每面都以 `bottom_left`、`bottom_right`、`top_left`、`top_right` 命名四角，并给出局部法线、`part_id`、`surface_id=2`、源材质编号和结构通道，不依赖数组绕序猜测。

黄车保留授权高模原有的封闭车顶、细密车身曲面和纹理；V14 补充灯只是一条贴合原尾部的小尺寸光学细条，不再用伸出车身的大红色块覆盖原模型。

## 复跑与验证

```bash
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 .runtime/gl/bin/python \
  research/2026-12-16-breakwater/asset/build.py black-suv
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 .runtime/gl/bin/python \
  research/2026-12-16-breakwater/asset/build.py yellow-supercar
python3 research/2026-12-16-breakwater/asset/test_assets.py
```

当前复跑结果：黑车 **146,064** 个展开顶点、**48,688** 个三角形、**163** 个独立零件；黄车 **231,651** 个展开顶点、**77,217** 个三角形、**50** 个独立零件。五项资产测试通过。脚本不会启动常驻进程。黄车源文件见 [huracan.glb](huracan.glb)，黑车机械内核沿用[上一阶段资产](../../2026-12-16-structure/vehicle/outputs/chase-suv.glb)；研究目录包含转换结果、源纹理、许可和哈希，不包含未经许可的素材。

末次渲染在 [stage.py](../scene/stage.py) 把两侧脚踏板移到轮间安装点，在 [coachwork.py](../scene/coachwork.py) 补前盖翻边、轮眉与防护件。清单数字只计转换后的基础车网格。修正了前脸装饰件名称误匹配车轮标签的问题，格栅、徽标与把手固定在车体上。高面数和结构分件不保证达到影视资产验收。
