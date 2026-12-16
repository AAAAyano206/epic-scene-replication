"""Build the viewing script and reproducible timing counts from the actual conform."""
import csv
import json
import os
import statistics as stat
from pathlib import Path
import hashlib
import subprocess as sp
from collections import defaultdict

folder=Path(__file__).resolve().parents[1]
root=folder.parents[1]
prev=folder.parent/'2026-12-16-contact'
def read(p):
    return json.loads(p.read_text())
def store(name,data):
    (folder/'evidence'/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
def time(n):
    return f'{n//1440:02}:{n//24%60:02}:{n%24:02}'
shots=read(folder/'edit/plan.json')
with (prev/'sync/captions.tsv').open() as src:
    lines=list(csv.DictReader(src,delimiter='\t'))
doc=['# 《第二轨》15 版放映台本','',
     '时码依次为分、秒、帧。每秒 24 帧，入点包含，出点不含。对白列按开口时刻归属。★ 表示源片的取帧数与正片帧数不同。每行是一段剪辑指令，相邻同源的行在节奏统计时合并。画面列记录剪辑意图，限制见[审片结论](README.md)。','',
     '| 序号 | 入点–出点 | 帧数 | 画面 | 对白 | 源片与帧区间 | 摄影处理 |',
     '| ---: | --- | ---: | --- | --- | --- | --- |']
modes={"crane":"同一连续机位",'lock':'固定','pass':'擦镜','follow':'跟车','wide':'远景','wheel':'轮胎','impact':'撞击'}
idx=0
for i,x in enumerate(shots,1):
    a=x['at']
    b=a+x['frames']
    assert a==idx
    idx=b
    words=' '.join(c['role']+'「'+c['text']+'」' for c in lines if a<=round(float(c['start'])*24)<b)
    ref=os.path.relpath(root/x['source'],folder)
    flag=' ★' if x['count']!=x['frames'] else ''
    desc=modes[x['style']]+('，水平翻转' if x.get('flip') else '')
    doc.append(f"| {i} | {time(a)}–{time(b)} | {b-a}{flag} | {x['beat']} | {words} | [{x['take']}]({ref}) {x['first']}–{x['first']+x['count']} | {desc} |")
assert idx==7200 and len(shots)==141
(folder/'timeline.md').write_text('\n'.join(doc)+'\n')
