# 港城实验一　同一座街区能不能反复拍

**能反复拍，写实近景只通过了一部分。** 红车换成授权网格后，前轮拱、引擎盖的曲面和车窗分界都清楚了。黑车、银车和公交仍是程序建模，车窗、灯组和车身接缝在近景露出简化痕迹。继续堆背景楼栋解决不了这个问题。

[打开主工程](outputs/port.blend) · [程序车对照工程](outputs/procedural.blend) · [六个取景](../2026-12-14-harbor-views/README.md) · [返工记录](#返工记录)

![左列为程序车，右列为授权网格。每行的机位、灯光、时刻相同](shots/asset-vs-code.jpg)

## 验证问题

同一份能修改的三维街区，能否反复输出从屋顶到轮胎的镜头，并在不重写摄影机与动作的情况下换掉主车模型？

## 输入和授权

[四段参考的时间码](../2026-12-14-reference-review/README.md)。看街区参考 [00:01–00:19](https://www.bilibili.com/video/BV18LyPz9EeR/?t=1) 的屋顶、路口、店面和湿路，参照室内短片 [00:33](https://www.bilibili.com/video/BV1k9yNz2E6b/?t=33) 用工程视图验证几何。没有把参考片画面、人物或音轨输入生成器。镜头、车流和主街均为本项目原创，没有对应的电影原片，原片分辨率和逐像素还原率不适用。

- 前景为虚构的 Port Meridian，36 栋临街建筑，两个横街路口，24 棵树、28 名步行者、13 辆路边停放车辆和 20 辆行驶车辆。建筑按材质合并，单改一扇窗需要改生成参数或编辑网格。
- 外围借用 [利斯公开地图](https://www.openstreetmap.org/#map=16/55.9765/-3.1690) 中的 841 栋建筑轮廓与 3,955 段道路。高程、立面和中央街区没有做实地测绘。地图数据 © OpenStreetMap contributors，按 [ODbL 1.0](https://www.openstreetmap.org/copyright) 提供。[查询、时间和源哈希](logs/geo-source.json) · [导入统计](logs/geo-build-harbor.json)
- 主车是 Unity Fan 原作、Khronos Group 整理的 [Car Concept](https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/CarConcept)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。移除标志、车牌、雨刷和轴杆，重做车漆、玻璃、内饰和轮组动画。商标不在授权范围内。[来源与哈希](../../skills/harbor-city/vehicle-assets.md)
- 沥青、铺地和两组天空光均来自 [Poly Haven](https://polyhaven.com/license)，CC0。使用 2K 贴图和高动态范围图像（High Dynamic Range Image，HDRI）。[七份文件链接及哈希](logs/materials.json)

## 配置和结果

Blender 4.5.3 LTS，Cycles，Apple M5 Metal，种子 137。Python 接口 bpy 建场，米制，车头朝局部正 Y，Z 轴向上。主工程有 11 台相机、1,644 个对象、541,681 个不重复网格面，当前帧实例及修改器展开后约 265 万个三角面。重新打开后 188 个材质数据块，未发现缺失的外部贴图。保存前 254 个材质含导入后已弃用的材质。[构建参数及哈希](logs/port.json) · [重开核验](../2026-12-14-harbor-transfer/logs/edit-audit.json)

同一时刻 2.000 秒，第 48 帧，文件中第 49 帧。两条路线均使用 1280 × 720、16 采样、同一组天空、路面、车流与相机。只改变主车网格及相应零件材质。程序建模对照仍使用相同的真实路面和天空。无文本生成请求，无生成提示词。复现见[场景工具](../../skills/harbor-city/SKILL.md)。

| 核验项 | 结果 |
| --- | --- |
| 主工程构建并打包 | 10.08 秒，37,264,504 字节 |
| 程序车工程构建并打包 | 27.24 秒，与其他渲染并行，不能据此推断两种建模方法的速度差 |
| 两个程序车机位 | 2/2 实渲，合计 9.84 秒。授权版两张计入实验二 |
| 红、黑、银、公交 | 4/4 能按颜色和体型区分，未验证具体量产车型 |
| 车轮 | 16 轮 × 144 帧，真实轮组顶点到路面最大偏差 1.577 毫米。未模拟轮胎变形 |
| 人物 | 远景背景，不可核对面部身份。没有把人物计入可识别主体 |

## 返工记录

1. [初版悬空](shots/rejected-contact.png) 和 [错误的轮轴重绑定](shots/rejected-pivot.png)。最初用整车包围盒对齐路面，后一次修改改变了导入节点姿态。最终保留原轮组局部轴，按实际轮胎顶点定高，用实测近似半径 0.414 米计算自转。[逐轮回执](logs/contact.json)
2. [早期远景](shots/rejected-skyline.png) 的端墙空白。补后墙窗、檐带、落水管、屋脊和烟囱，修正店招方向。远景仍可辨出重复屋面。
3. 银车座椅穿出车顶，改座椅高度。红车后方补光在漆面留下大红点，修正了光源可见性和功率。[异常反光](../2026-12-14-harbor-views/shots/rejected-reflection.png) · [返工后](../2026-12-14-harbor-views/shots/rain.png)

本项 H3 请求 0 次、失败重试 0 次。重开近景的条件是有与主车同等细节的配车、公交和可验证的车内资产，再做相同两组机位的盲评。
