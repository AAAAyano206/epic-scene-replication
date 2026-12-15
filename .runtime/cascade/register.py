from pathlib import Path
import json
base=Path('research/2026-12-14-harbor-cascade')
def load(n):return json.loads((base/f'logs/{n}.json').read_text())
tim=load('timing')
sel=tim['selected_seconds']
other=tim['seconds']-sel
info=load('delivery')
files=load('files')
assert info['decoded']==480 and len(info['adjacent_duplicates'])==0
count=info['shots']
def edit(path,key,line):
 p=Path(path)
 s=p.read_text()
 assert s.count(key)==1,key
 if '2026-12-14-harbor-cascade' in s or 'harbor-cascade/SKILL.md' in s:
  return
 p.write_text(s.replace(key,key+line,1))
edit('README.md','## 当前进展\n\n',f"""**2026-12-14 · 《港城追逐 · 连锁》**　[播放 20 秒成片]({base}/outputs/cascade.mp4)　·　[移走蓝车的半速对照]({base}/outputs/control.mp4)　·　[补拍取舍]({base}/shots/angles.jpg)　·　[可编辑三维工程]({base}/outputs/final.blend)　·　[本轮报告]({base}/README.md)

**六辆周边车全部参与连环碰撞，电影级近景写实未通过。** 十车同场计算，得到 11 对直接接触。只移走蓝色 SUV，黄车再次撞到黑车晚了 0.773 个物理秒。片尾一版黑车仍然侧翻，另一版已落回四轮。新增吸能结构、梁格形变、机盖与后视镜脱落、店面和屋顶。主片 {count} 个镜头，局部钣金、玻璃、轮组和路人仍有动画感。只验证了一个路口。

### 上一轮港城六

""")
edit('PROJECT_PROGRESS.md','| --- | --- | --- | --- | --- |\n',f"""| 2026-12-14 | [港城七 · 连锁]({base}/README.md) | [20 秒成片]({base}/outputs/cascade.mp4)，十车联立，6 辆新增车全部卷入，9 个车端永久压缩超过 15 毫米。去掉蓝车后，黄车再撞黑车晚 0.773 秒，[黑车片尾姿态改变]({base}/outputs/control.mp4)。抽检网格相交 20/56 → 0/56，电影级未通过 | 入片渲染 {sel:,.2f} 秒，试拍、对照和换下帧 {other:,.2f} 秒，新增 H3 0 次 | 有分件与实测数据后，验证结构破坏反作用、异构车型和不同路口 |\n""")
e=base.name
edit('research/README.md','| --- | --- | --- | --- |\n',f"""| 2026-12-14 | [港城七 · 连锁]({e}/README.md) | 六辆后车是否都能进入同一碰撞链，并达到近景写实要求？ | [20 秒成片]({e}/outputs/cascade.mp4) · [去车复算]({e}/outputs/control.mp4) · [镜头取舍]({e}/shots/angles.jpg) |\n""")
edit('skills/README.md','| --- | --- | --- |\n',"""| 三维实验工具 | 10 车联立、前后吸能结构、梁格车损、可脱面板和街区细化。移走一辆车重算并核对机位，已验证一个路口 | [港城追逐 · 连锁](harbor-cascade/SKILL.md) |\n""")
t=f"""## 港城七 · 《港城追逐 · 连锁》

[本轮报告](../{base}/README.md)　·　[完整清单](../{base}/logs/files.json)　·　[逐帧来源](../{base}/logs/frames.json)　·　[成片核验](../{base}/logs/delivery.json)

本机留存，生成视频、三维工程和音轨均不进版本库。打开 final.blend 可以从头播放三维时间线。主片另有后期调色与混音。unit.blend 仅供局部补拍。control-locked.blend 为独立执行的去车对照。

| 文件 | 字节 | SHA-256 |
| --- | ---: | --- |
"""
for n in ['cascade.mp4','control.mp4','final.blend','locked.blend','unit.blend','control-locked.blend','mix.wav']:
 path=str(base/'outputs'/n)
 f=files[path]
 t+=f"| [{n}](../{path}) | {f['bytes']:,} | `{f['sha256']}` |\n"
edit('assets/manifest.md','# 本地素材清单\n\n',t+'\n')
print(sel,other,count,tim['successful_png'])
