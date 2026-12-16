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
old=read(prev/'assembly/guard-edit.json')
with (prev/'sync/captions.tsv').open() as src:
    lines=list(csv.DictReader(src,delimiter='\t'))
doc=['# 《第二轨》11 版放映台本','',
     '时码依次为分、秒、帧。每秒 24 帧，入点包含，出点不含。对白列按开口时刻归属。★ 表示源片的取帧数与正片帧数不同。每行是一段剪辑指令，相邻同源的行在节奏统计时合并。画面列记录剪辑意图，限制见[审片结论](README.md)。','',
     '| 序号 | 入点–出点 | 帧数 | 画面 | 对白 | 源片与帧区间 | 摄影处理 |',
     '| ---: | --- | ---: | --- | --- | --- | --- |']
modes={'lock':'固定','pass':'擦镜','follow':'跟车','wide':'远景','wheel':'轮胎','impact':'撞击'}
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
def pace(rows,a,b):
    segments=[]
    for r in rows:
        span=min(b,r['at']+r['frames'])-max(a,r['at'])
        if span<=0: continue
        if segments and segments[-1][0]==r['source']:
            segments[-1][1]+=span
        else:
            segments.append([r['source'],span])
    n=[x[1] for x in segments]
    assert sum(n)==b-a
    return dict(source_runs=len(n),mean_seconds=round(stat.mean(n)/24,4),median_seconds=round(stat.median(n)/24,4),
                under_one_second=sum(t<24 for t in n),at_most_1_5_seconds=sum(t<=36 for t in n))
spans=[(0,7200),(1301,6041),(1477,2791),(4220,4454),(5408,5759)]
report={f'{a}-{b}':{'10.2':pace(old,a,b),'11':pace(shots,a,b)} for a,b in spans}
report['production']=dict(rows=len(shots),rebuilt=sum(x['frames']for x in shots if not x['original']),
                          shutter=sum(x['frames']for x in shots if x['style']!='lock'),impulses=sum(len(x['events'])for x in shots),
                          new_takes=sum(x['frames']for x in shots if 'velocity/takes/' in x['source']),lines=len(lines))
store('pace.json',report)
used=defaultdict(list)
for r in shots:
    used[r['source']].append([r['first'],r['first']+r['count'],r['at'],r['at']+r['frames']])
def media(f):
    with f.open('rb') as stream:
        sha=hashlib.file_digest(stream,'sha256').hexdigest()
    v=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=height,width,r_frame_rate,duration,nb_frames','-of','json',f]))['streams'][0]
    return dict(sha256=sha,**v)
store('sources.json',{p:dict(**media(root/p),source_in_out_program_in_out=times) for p,times in sorted(used.items())})
events=defaultdict(list)
for log in (folder/'takes').glob('*.events'):
    for raw in log.read_text().splitlines():
        k,seed,t,info=raw.split()
        events[(k,seed)].append((int(t),info))
materials={};clock=[]
for (k,seed),pairs in sorted(events.items()):
    (a,state),(b,digest)=sorted(pairs)
    assert state=='start' and b>a
    name=k+('.mp4' if int(seed)>=773000 else '.png')
    f=folder/'takes'/name
    assert name not in materials
    entry=media(f)
    assert entry['sha256']==digest
    materials[name]=dict(seed=int(seed),seconds=b-a,**entry)
    clock+=[a,b]
assert len(materials)==21
data=dict(first_start_to_last_finish=max(clock)-min(clock),image_seconds=sum(x['seconds'] for k,x in materials.items() if k.endswith('.png')),video_seconds=sum(x['seconds'] for k,x in materials.items() if k.endswith('.mp4')),files=materials)
store('generation.json',data)
print(report['production'],list(data.items())[:3],len(used))
