# P1 R33–R36 复核与复跑

直接打开 [review.html](review.html)。保留旁边的 `frames`、`proof` 目录。网页不依赖本地服务，拖动中线会裁切两张原图的显示范围。点击原图链接可取消缩放。GitHub 代码页会展示网页源码。只看图片可打开[六角图](proof/six.jpg)、[街道](proof/r36h.jpg)、[三角窗](proof/pillar.jpg)。

## 1　验证输入

所有命令从仓库根目录执行。用 Python 3、NumPy、OpenCV、OpenEXR。三维端使用 Linux x64、Blender 4.5.3、Cycles 与 CUDA。代码执行原生三维渲染，使用 Cycles 内置去噪。没有静帧生成模型、提示词、局部绘图或图像后期调色。AgX 是渲染时的显示变换。

```sh
P=research/2026-12-25-optics33
python3 "$P/code/gate.py" --self-test
python3 "$P/code/inversecoat.py" --self-test
python3 "$P/code/wheelstate.py" --self-test
python3 "$P/code/evidence.py"
python3 "$P/code/compare.py"
python3 "$P/code/windows.py"
```

[外部来源](README.md)与[输入判定](log/observations.json)分开保留。gate 检查证据类型，无法保证陈述为真。八类输入必须同时有实测依据，使用不同实车的数据或单纯建模均不视为通过。外部资产由使用者在有权使用的环境中独立准备。上一轮的相机拟合短边、色调映射、漆面法线准确度会影响结果。

## 2　重算相对光场

可直接使用 [R34 的拟合结果](log/turntable.json)进行三维实验。如要重算，先按 [R6–R10](../2026-12-25-parallax/README.md) 生成六份 560 × 375 的相机标定缓冲。使用 `pxcal1` 至 `pxcal6` 下各自的 Position、Normal、IndexMA 单独 EXR 文件。照片为第一套的 00、01、02、07、08、11，保存在 `PHOTOS`。随机种子 3301。

```sh
python3 "$P/code/fitfield.py" "$P/config/cameras.json" "$PHOTOS" "$BUFFERS" /tmp/p1-body.json
python3 "$P/code/fitfield.py" "$P/config/cameras.json" "$PHOTOS" "$BUFFERS" /tmp/p1-turntable.json turntable
```

平均误差应计算 `views` 下各折的 `mae`，不可把 `shared_field_internal_mae` 当作完全留出。R34 仅检验六个机位内部的响应。正式渲染由独立高动态范围全景（High Dynamic Range Image，HDRI）提供方向性照明。

## 3　组装和渲染

在私有目录准备 `blender-4.5.3-linux-x64/blender`、`assets/huracan.glb`、`assets/abandoned_parking_8k.hdr` 和 `assets/urban_street_03_8k.hdr`。同一目录下准备 `helios/assets`，其中有机库全景 `sky16.hdr` 与 `sky.hdr`、[轮胎资料](../2026-12-25-parallax/README.md)解包所得 Diffuse.jpg、Rough.jpg 和 nor_gl.jpg。运行前核对车型与文件哈希。依赖移植清单见 [dependencies.json](config/dependencies.json)，31 个文件均逐一校验，保留早期实验原件。

```sh
python3 "$P/code/assemble.py" "$PRIVATE/helios/still"
cd "$PRIVATE/helios/still"
ln -s ../assets assets
bash code/run.sh r33 2 128 1600 assets/sky16.hdr -18 .45
bash code/run.sh r34 2 128 1600 assets/sky16.hdr -18 .45
bash code/run.sh r35 2 128 1600 assets/sky16.hdr -18 .45
bash code/run.sh r35b 2 128 1600 assets/sky16.hdr -18 .45
bash code/run.sh r36d 6 144 1920 ../../assets/abandoned_parking_8k.hdr 42 .25
bash code/run.sh r36h 6 144 1920 ../../assets/urban_street_03_8k.hdr 62 .35
bash code/run.sh r36i 6 144 1920 ../../assets/urban_street_03_8k.hdr 62 .35
bash code/run.sh r36j 6 144 1920 ../../assets/urban_street_03_8k.hdr -4 .35
```

每条命令只传一个机位编号。输出在 `work/组名/编号`。换机位时用 1 至 6，检查角度为 7、8。更换参数前使用新工作目录，避免覆盖旧结果。若使用 CPU，给命令加 `STILL_DEVICE=CPU STILL_THREADS=13`。其余配置可查 PNG 旁同名 JSON。基准的 7、8 对应 hold。后续版本的外景每张记录入口曝光 `exposure` 和实际 `applied_exposure_ev`。检查机位以 `inspection`、`cam_to_world` 为准。R36C 开始的法线程序在原顶点处调整法线，保护硬边，单次增量限幅约 3°。记录的角度中位数取自限幅前。R36D 的内外层分离以近似舱心为径向原点。R36F/G 的左右三角窗是同一前挡对象上的独立连通区域。

每次渲染使用同一三维车身重新建场。六机位采用 50 mm、f/8、种子 42。没有单独移动轮胎和座椅来迎合特定视角。复现校验见[重新组装输出](frames/remount/06.png)及[原始 R36D](frames/r36d/06.png)。重新组装从公开脚本、参数和私有资产运行，两个原始文件的像素差最多 1 个八位色阶。GPU 并行与去噪的差异仍可能改变字节哈希。

## 4　判读

[对照程序](code/compare.py)从原始 PNG 读取固定坐标。三角窗用 06 图的 x 1172–1302、y 568–624，统计 RGB 均值大于 204 的像素比例。后部用 05 图的 x 670–1249、y 787–883，统计均值小于 16 的比例。数值只描述该区域的亮度分布，不能判断真实度。R36 A–G 检查全部 8 个位置的相机矩阵、图幅、采样、环境、载荷和下沉量。H–J 有意改变街道或方向。所有外景均为投影和实景照明研究，不能视为对一整条街区完成了实测重建。
