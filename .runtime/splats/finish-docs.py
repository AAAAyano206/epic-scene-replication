import json
from pathlib import Path
base='research/2026-12-14-vehicle-splats'
b=Path(base)
p=b/'README.md'
s=p.read_text().replace('COSTS_HERE','''| 项目 | 实测记录 |
| --- | --- |
| 图像输入 | 内置 ImageGen 成功 4/4，生成 2 次、编辑 2 次、失败重试 0 次，工具耗时约 154 秒。 |
| 本地推理和建模 | 4 张相对深度，5 组高斯拟合。读入已训练的实车资产，没有新训练或 H3 调用 |
| 入片帧 | [海港](logs/film.json) 216.43 秒 + [高架下](logs/arcade.json) 382.52 秒，共 **598.95 秒**，按两份逐帧计时相加。两段各成功导出 1 次 |
| 验证与返工 | [展台](logs/studio.json) 354.49 秒。[未配准的夜景](logs/arcade-cameras.json)另渲 192 帧、347.62 秒，因视觉间距淘汰。中间版编码曾因配准清单还未生成而中止，配准版已单独编码并验收。局部试帧、安装、打包和人工调参未完整计时 |
| 成片校验 | [逐项记录](logs/delivery.json)中 4 个 MP4 均逐帧解码通过，合片 360 帧，邻帧无全同，综合响度 −16.1 LUFS，真峰值 −2.3 dBFS。海港和高架下正式帧的透明度小于 0.01 的像素总数均为 0 |
| 片长 | 展台和合片不重复计入片长 |''')
s=s.replace('外观位置变动时','外观位置变动时').replace('海港按镜头编排；夜景','海港按镜头编排。夜景').replace('输入对照另见上文原图、配准前后和去车抽帧','外观对照另见上文原图、配准前后和去车抽帧').replace('最近距离中位数','最近距离中位数').replace('七次车辆接触](shots/contact.jpg)','七次车辆接触中的部分对照](shots/contact.jpg)').replace('[七次车辆接触中的部分对照](shots/contact.jpg)最近距离中位数','七次车辆接触的最近距离中位数').replace('另有三个车身接地时刻。','另有三个车身接地时刻。[五个时刻的修正前后对比](shots/contact.jpg)。')
s=s.replace('[三车离线交互检视器](outputs/inspect.html)','[三车离线交互检视器](outputs/inspect.html) · [检视器预览](shots/inspect.jpg)')
p.write_text(s)
def after(file,key,new):
 p=Path(file)
 s=p.read_text()
 assert key in s
 if new.strip().splitlines()[0] not in s:p.write_text(s.replace(key,key+new,1))
after('README.md','## 当前进展\n\n','''**2026-12-14 · 直接用三维高斯拍车**　[15 秒双场景样片](research/2026-12-14-vehicle-splats/outputs/splat-reel.mp4)　·　[离线旋转三辆实车](research/2026-12-14-vehicle-splats/outputs/inspect.html)　·　[去车对照](research/2026-12-14-vehicle-splats/shots/removal.jpg)　·　[实验报告](research/2026-12-14-vehicle-splats/README.md)

**车辆与环境都能直接使用三维高斯泼溅（3D Gaussian Splatting，3DGS），电影级车损仍未通过。** 三台实拍扫描车共 165,280 个高斯。海港 7 秒分开编辑前景和街道，撞击时切换受损模型。高架下 8 秒用扫描车重放上一轮的物理姿态和压缩量，连续翻滚和落地。七次车车接触的高斯中心最近距离中位数经外观配准从 24.0 降到 1.3 厘米。没有重算撞击力。两条路共享渲染与车辆，地面和镜头仍需人工标定。

''')
after('PROJECT_PROGRESS.md','| --- | --- | --- | --- | --- |\n','''| 2026-12-14 | [直接 3DGS · 海港与高架](research/2026-12-14-vehicle-splats/README.md) | [15 秒双场景](research/2026-12-14-vehicle-splats/outputs/splat-reel.mp4)，[三辆实车可绕拍](research/2026-12-14-vehicle-splats/outputs/inspect.html)。独立高斯与直接渲染可复用，七次碰撞的外观间距中位数 24.0→1.3 厘米。海港换损坏状态，夜景重放原仿真，未通过结构破坏和电影级验收 | 入片帧 598.95 秒，替换前夜景 347.62 秒，展台 354.49 秒，ImageGen 4 次，H3 0 次 | 同车分件和多角度街区，连续变形与去车重算后再验反向机位 |
''')
d=json.loads((b/'logs/files.json').read_text())
files=['splat-reel.mp4','breakwater.mp4','arcade.mp4','turntable.mp4','inspect.html','assembled-035.ply','assembled-116.ply','arcade-062.ply','arcade-114.ply']
rows=[]
for n in files:
 a=next(v for v in d if v['path']==base+'/outputs/'+n)
 rows.append('| [{}](../{}) | {:,} | `{}` |'.format(n,a['path'],a['bytes'],a['sha256']))
after('assets/manifest.md','# 本地素材清单\n\n','''## 直接 3DGS · 海港与高架

[实验与许可说明](../research/2026-12-14-vehicle-splats/README.md)　·　[输入与输出](../research/2026-12-14-vehicle-splats/logs/files.json)　·　[扫描和权重原址](../research/2026-12-14-vehicle-splats/logs/downloads.json)　·　[成片解码](../research/2026-12-14-vehicle-splats/logs/delivery.json)

原始车来自 [Neel Gajera / Beta Splatting Showcase](https://huggingface.co/neelgajera09/beta-splatting-showcase-models)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。本次重新定标、变形、布光和投影。三维文件、离线检视器、输入与视频留在本机。

| 文件 | 字节 | SHA-256 |
| --- | ---: | --- |
'''+'\n'.join(rows)+'\n\n')
p=Path('skills/vehicle-splats/SKILL.md')
s=p.read_text().replace('"$p" "$s/check.py" join','"$p" "$s/review.py"\n"$p" "$s/check.py" join')
p.write_text(s)
