"""Compile exact half-open frame ranges, source requirements and immutable review flags."""
import csv, json, hashlib
from pathlib import Path
from collections import Counter

D=Path(__file__).resolve().parent
def read(name):
    with (D/name).open() as f:return list(csv.DictReader(f,delimiter='\t'))
def write(name,rows):
    with (D/name).open('w',newline='') as stream:
        wr=csv.DictWriter(stream,fieldnames=rows[0].keys(),delimiter='\t',lineterminator='\n')
        wr.writeheader();wr.writerows(rows)
def tc(f):
    return f'{f//1440:02d}:{f//24%60:02d}+{f%24:02d}'
rows=read('beats.tsv')
assert len(rows)==102
bounds=[float(r['start_s'])*24 for r in rows]+[300*24]
assert all(v==int(v) for v in bounds)
bounds=list(map(int,bounds))
assert bounds[0]==0 and all(b>a for a,b in zip(bounds,bounds[1:]))
assert bounds[73:74]==[215*24] and bounds[93:96]==[261*24,274*24,279*24]
high={2,6,9,15,20,21,24,27,28,30,31,32,35,36,38,39,40,44,45,46,48,49,50,51,54,55,56,57,60,61,64,67,68,72,74,78,79,80,81,83,84,87,88,89,93,94,95,96,97,98,99,102}
role={'B':'蓝车左座','Y':'黄车左座','H':'高位','P':'街边','W':'巡逻车与街具','R':'后跟','F':'迎面','D':'单镜解算','M':'机械近景'}
feature=[]
for i,(r,a,b) in enumerate(zip(rows,bounds,bounds[1:]),1):
    key=f'h{i:03d}'
    variant=('物理解算主镜' if i==94 else '需空间复核' if i in high else '独立补镜')
    request=13 if i==94 else int((D/'prompts'/(key+'.args')).read_text().split()[2])
    assert request*24>=b-a
    if i!=94:
        assert 4<=request<=7
        assert all((D/'prompts'/(key+ext)).stat().st_size>38 for ext in ['-image.txt','.txt'])
    if r['look']!='-':assert (D.parent.parent/'2026-12-17-crosshaul'/'takes'/(r['look']+'.mp4')).exists()
    state='蓝车完整' if i<49 else '白色护栏接触后出现双痕' if i==49 else '蓝车左前轮眉双痕'
    feature.append(dict(shot=key,act=1+sum(i>x for x in (16,35,57,73)),in_frame=a,out_frame=b,in_tc=tc(a),out_tc=tc(b),frames=b-a,request_s=request,shot_class=variant,view=role[r['view']],damage=state,look_only=r['look'],action=r['action'],check=r['carry']))
compact=[dict(r,in_frame=r['in_frame']-5160,out_frame=r['out_frame']-5160,in_tc=tc(r['in_frame']-5160),out_tc=tc(r['out_frame']-5160)) for r in feature[73:95]]
assert sum(r['frames'] for r in compact)==1536 and sum(r['frames'] for r in feature)==7200
assert [r['frames'] for r in compact if r['shot']=='h094']==[312]
write('feature.tsv',feature)
write('short.tsv',compact)
stats=dict(fps=24,feature_frames=7200,feature_shots=len(feature),short_frames=1536,short_shots=len(compact),
           h3_candidate_count=len(feature)-1,h3_requested_seconds_if_all_submitted=sum(r['request_s'] for r in feature if r['shot']!='h094'),
           category_counts=dict(Counter(r['shot_class'] for r in feature)),contact_seconds_300=[267.1666667,268.0583333],
           note='Editorial design only. Not a record of actual generation, use, approval or spend.')
(D/'edit-audit.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2)+'\n')
print(stats)
