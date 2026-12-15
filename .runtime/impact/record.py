"""Refresh the local experiment links and copy only measured costs into the indexes."""
from pathlib import Path
import json
d=Path('research/2026-12-14-harbor-impact')
data=json.loads((d/'logs/delivery.json').read_text())
costs=data['render_passes']
def money(ks):
    return round(sum(costs[k]['seconds'] for k in ks),2)
def count(ks):
    return sum(costs[k]['count'] for k in ks)
main=['take','pickups']
trials=['layouts','layouts2','contact','dressed']
assert count(main)==422 and count(trials)==91
def put(path,marker,insert):
    p=Path(path)
    t=p.read_text()
    assert marker in t, marker
    if insert not in t:
        p.write_text(t.replace(marker,marker+insert,1))

put(d/'README.md','## 制作、声音和耗时\n\n',f'''- **1 条成片**。主渲染 384 帧用时 {money(['take']):,.2f} 秒，修订后补渲 38 帧用时 {money(['pickups']):,.2f} 秒。4 轮取景与材质检查另计 91 帧、{money(trials):,.2f} 秒。上述 {count(main+trials)} 帧的逐帧渲染回执合计 **{money(main+trials):,.2f} 秒**。相机布置、资产预览、首次及重复搜索、失败求解、工程构建、转码和审片不在上述计时内。主片补拍属于画面修改，未重复计入 16 秒交付时长。\n''')
put('README.md','## 当前进展\n\n','''**2026-12-14 · 《港城追逐》**　[播放 16 秒完整成片](research/2026-12-14-harbor-impact/outputs/breakaway.mp4)　·　[车辆替换前后](research/2026-12-14-harbor-impact/shots/models.jpg)　·　[碰撞与翻滚](research/2026-12-14-harbor-impact/shots/impact.jpg)　·　[实验报告](research/2026-12-14-harbor-impact/README.md)

黑车、银车、公交已换为可近拍的分件模型。4 辆车参与碰撞求解，217 块碎片单独计算。移开黄车，黑车没有翻覆。修正黄车车头间隙、公交牌照穿插和黑车落地高度后补渲 38 帧。14 个镜头共用同一三维时间线，未让 H3 重绘。**单场动作成立，电影级写实与跨模板稳定性尚未通过。** 下一轮先验证换路后的二次碰撞与周边车辆独立避让。

### 上一轮港城四阶段

''')
p=Path('README.md')
t=p.read_text().replace('**决策**　用三维工程锁定镜头、速度和动作，只在剪辑环节选用通过复核的生成片段。后续先替换近景配车，验证多车碰撞与观众能否读懂动作，再考虑批量生成。','**当时的决策**　用三维工程锁定镜头、速度和动作，只在剪辑环节选用通过复核的生成片段。新一轮已完成配车替换与四车碰撞，未做独立观众盲测。')
p.write_text(t)
put('PROJECT_PROGRESS.md','| --- | --- | --- | --- | --- |\n',f'''| 2026-12-14 | [港城五 · 连环碰撞]({d}/README.md) | [16 秒成片]({d}/outputs/breakaway.mp4)，3 辆换模，4 辆物理碰撞，217 块碎件，14 镜头。移走黄车或黑车起点横移 ±20 厘米，翻覆均消失 | 主片和补渲 {money(main):,.2f} 秒，预览 {money(trials):,.2f} 秒。新增 H3 0 次 | 换路重算，扩大独立反应车流，补碰撞表面细节 |\n''')
put('research/README.md','| --- | --- | --- | --- |\n','''| 2026-12-14 | [港城五 · 连环碰撞](2026-12-14-harbor-impact/README.md) | 四车接触能否驱动翻覆，移开黄车还会翻吗？ | [16 秒成片](2026-12-14-harbor-impact/outputs/breakaway.mp4) · [车辆替换](2026-12-14-harbor-impact/shots/models.jpg) · [对照复算](2026-12-14-harbor-impact/logs/counterfactual.json) |\n''')
put('skills/README.md','| --- | --- | --- |\n','''| 三维实验工具 | 一条直街，四车撞击、车身压缩、翻滚、碎片、接触修订和逐帧合成。留出路型待验证 | [港城连环碰撞](harbor-impact/SKILL.md) |\n''')
files=''.join(f'| [{n}](../{d}/outputs/{n}) | {info["bytes"]:,} | `{info["sha256"]}` |\n' for n,info in data['files'].items())
put('assets/manifest.md','# 本地素材清单\n\n',f'''## 港城五 · 《港城追逐》

[本轮报告](../{d}/README.md)　·　[交付核验](../{d}/logs/delivery.json)　·　[车源](../skills/harbor-impact/motors-sources.md)　·　[公交](../skills/harbor-impact/coach.md)　·　[声音来源](../{d}/logs/mix.json)

本地成片为 1280 × 576、24 帧/秒、16 秒、H.264 与 AAC 双声道。播放用 MP4，重拍用 `breakaway-final.blend`。保留主工程用于对照。外部参考片仅分段审看，没有写入成片。主工程、修订工程和下列媒体均不入 Git。

| 文件 | 字节 | SHA-256 |
| --- | ---: | --- |
{files}
''')
print(money(main), money(trials), money(main+trials))
