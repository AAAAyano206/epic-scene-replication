# 同车资产核查和数据署名

## 哪一个包能直接进六机位

**本次可核实的完整包为 0。** 品牌不限。要能追溯到同一台物理车辆，核对外壳与车轮、透明玻璃后完整驾驶舱、底盘及悬架，并配有同车实拍用于配准和验证。接受可由照片重新求解的机位。只有来源网页、有限元网格、另一辆同款车的内饰图，均不足以证明同车覆盖。以下只陈述本次能核实的范围，不推断所有供应渠道均缺数据。

| 候选及一手资料 | 已取得的证据 | 未核实，决定 |
|---|---|---|
| [MS3D Smart Fortwo 2016](https://www.ms3d.net/scan-data-store) | 托管文件 101,668,187 字节，读取末 1 MiB 核 ZIP 中央目录。仅一个 132,151,084 字节的 STL 及许可文本 | 没有随包照片或标定。未解压，不推断 STL 内部覆盖，停在包检查 |
| [MS3D BMW 430i](https://www.ms3d.net/scan-data-store) | 下载页显示单份 371,598,615 字节的 WIRE 车身数据 | 仅核文件元数据，未获配套内外、底部扫描和实拍的证据 |
| [3DRealCar](https://github.com/xiaobiaodu/3DRealCar_Toolkit/) | 有真实多视图、相机信息和外观重建 | 未能确认同车驾驶舱和底部覆盖 |
| [Infiniti Q60](https://www.balonbay.com/portfolio/3d-laser-scanning-2017-infiniti-q60) | 底部、后部及行李厢扫描案例 | 缺完整驾驶舱的证据和可取用的配套原始资料 |
| [Honda Accord 拆车研究](https://static.nhtsa.gov/nhtsa/downloads/CAFE/2017-25_Final/811666.pdf#page=55) | 报告记录整车表面、内部、底部和拆件的实测方法 | 未在报告找到可直接导入的扫描和配套相机原图包 |
| [Toyota Tacoma](https://www.sema.org/news-media/enews/2024/05/24-toyota-tacoma-3d-scan-data-now-available) | 工程扫描目录列出车架、悬架、车轮等 | 访问受限，驾驶舱和配套实拍也待核实 |
| [AutoReverse](https://www.taysad.org.tr/file/120420230909574-service-descriptions.pdf#page=7) 与 [Precise3DM](https://precise3dm.com/blogs/full-vehicle-automotive-benchmarking-and-teardown-case-study/) | 服务覆盖内、外和底盘 | 尚无可直接使用的同车文件及实拍授权 |

[目录实测](log/packages.json)只含来源标题、文件清单、末段哈希和目录声明的校验值。用 `python3 code/audit.py RAW` 读取 MS3D 官方链接的两份托管页 0.html、1.html 及 Smart 的 1 MiB 尾段 smart.zip。未传播第三方车辆文件或会话地址。

[同车清单检查](code/asset.py)的 `check(record, root)` 验证采集号、文件存在、散列、来源及照片覆盖和标定声明。运行 `python3 code/asset.py` 是合成样例自检。上述候选没有交付完整清单，未把自检冒充实车验收。允许的许可标志只用于初筛，其他授权需另行核对。清单通过后仍须渲染断面，核查底面开口、轮内侧与悬架、左右座椅、方向盘与中控，重投影到同车照片检查车身、车窗与轮轴。最终还需六个机位逐张审看。

## 可公开的实验材料

- [MERL BRDF Database](https://zenodo.org/records/8101681)，Matusik, Pfister, Brand, McMillan, *A Data-Driven Reflectance Model* (2003)。本目录中基于该库的采样、学习结果、数值表、材质图及其比较图按 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) 发布。改变包括角度重采样、拟合、光源模拟、渲染与排版。[六份输入摘要与散列](log/materials.json)。仅作材料样本，不能当成某台车的测量值。
- [The Málaga Urban Dataset](https://w3.ual.es/~jlblanco/datasets/malaga-urban-dataset/), Blanco-Claraco, Moreno-Dueñas and González-Jiménez，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。使用 Extract 04 校正双目序列，处理包括位姿估计、三维重建、合成新视图和实拍缩图比较。原始数据向数据提供方获取。

## 扩大到皮卡后的优先候选

**首选查验 2021 Ford F-150 Hybrid SuperCrew。** [供应方逐项列出的扫描范围](https://cadgaragepro.com/products/ford-f-150-14th-gen-full-vehicle-f150-21-full/)包括车轮、前排与后排、中控、车架、车桥、传动轴、排气及备胎，列明共 29,076,702 个三角形。次选 [Ford Ranger PX MkII Wildtrak](https://cadgaragepro.com/products/ford-ranger-t6-px-mkii-full-vehicle-ranger-px2-full/)，页面还列出左舵方向盘和门板。两页都说明样图由文件渲染。当前核实到的是供应方的几何覆盖声明，未取得实物扫描文件和同车实拍。不能用这些展示图训练后再当相机照片验收。未下单，也未代发询价。

下一次直接核原始交付清单。最少需要一个可关联的采集编号、带比例尺的三区扫描、同车相机文件和可核对的照片。还要把至少六个分布在前后左右的实拍机位隔离出来，不参与训练和选择。若有曝光、色板或环境光探针，可另做车漆逆向渲染的绝对标定。
