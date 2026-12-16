"""Recut the three reported V5 defects using clean action from retained rushes."""
from pathlib import Path
import sys, argparse, json, os, collections, subprocess as sp
b=Path(__file__).resolve().parent
root=b.parents[1]; prev=b.parent/'2026-12-15-recast'; u=root/'.runtime/pickup'
sys.path.insert(0,str(prev))
import assemble as a
f=a.f
def read(path):return json.loads(path.read_text())
def dump(path,x):path.write_text(json.dumps(x,indent=2,ensure_ascii=False)+'\n')
old=read(prev/'edit.json')
cut=[dict(x) for x in old]
def use(n,source,first,count,why,**fields):
 t=old[n-1]
 cut[n-1]=dict(old[source-1],at=t['at'],frames=t['frames'],first=first,count=count,beat=why)
 cut[n-1].update(fields)
def move(n,delta):
 r,s=cut[n-1:n+1]
 r['frames']+=delta
 s['at']+=delta
 s['frames']-=delta
# Hold on both pursuers through the order, then match her eyeline across the insert.
use(19,19,0,42,'白条、双灯对着镜头压过来，让黄车的命令先入画')
use(20,22,0,27,'她站在黄车外双手拿起橙色硬箱，车顶在身后',top=0)
use(22,22,49,95,'手心合拢后，她提同一只箱子转身放进敞开的副驾',top=67)
move(20,-18)
move(21,-16)
# Split the original dual-car tracking shot either side of the driver's reaction.
use(30,30,59,46,'红车在左，黄车在右，两台车驶向高架')
use(32,30,105,39,'接回两车进入高架阴影，黄车靠右分开，跟住红车')
# Establish the pass, then cover the two roads separately. Do not use junction-b at all.
use(42,41,108,50,'白条超过红车，向黄车追去，拉开纵向距离')
use(45,47,0,77,'黄车已经把追兵带上高处，切到红车独自在水岸道路上',top=62)
use(47,65,0,66,'红车从岸边驶入下穿通道，入口上沿一直在车顶外',grade=202)
use(65,65,67,63,'接回隧道内部的红车，保留湿地反光和暖灯')
def verify():
 clock=0; seen=collections.defaultdict(set);changed=[];report=[]
 for i,(r,o) in enumerate(zip(cut,old),1):
  assert clock==r['at'] and 0<r['frames']<=r['count']
  inp=set(range(r['first'],r['first']+r['count']));key=r.get('origin',r['source'])
  assert not (seen[key]&inp) and min(inp)>=0,(i,key)
  seen[key]|=inp
  assert r['take'] not in ('18-braid','spare','junction-b')
  if r!=o:
   info=f.source_probe(root/r['source'])
   assert max(inp)<info['frames']
   changed.append(i)
   report.append(dict(shot=i,from_frame=clock,to_frame_exclusive=clock+r['frames'],v5=o,revision=r,source=info))
  clock+=r['frames']
 assert clock==7200 and len(cut)==139
 dump(b/'edit.json',cut)
 dump(b/'logs/replacements.json',report)
 print('changed',changed,flush=True)
 return changed
def tilt():
 (b/'outputs').mkdir(exist_ok=True)
 (b/'logs').mkdir(exist_ok=True)
 # Reframe the untouched input, moving the viewport up with the actor as she rises.
 # No retiming, frame blending, pixel synthesis or face warping.
 clip=b/'outputs/lift.mp4'
 source=root/old[21]['source']
 vf="crop=1344:630:0:'40*(1+cos(PI*clip((n-7)/18,0,1)))'"
 sp.run(['ffmpeg','-v','error','-nostdin','-y','-threads','1','-i',str(source),'-map','0:v:0','-frames:v','27','-vf',vf,'-an','-c:v','libx264','-threads','2','-preset','ultrafast','-qp','0',str(clip)],check=True)
 info=f.source_probe(clip);assert info['frames']==27 and info['size']==[1344,630]
 dump(b/'logs/lift.json',dict(input=old[21]['source'],input_info=f.source_probe(source),original_frames=[0,27],filter=vf,output=info))
 cut[19].update(source=str(clip.relative_to(root)),take='lift',origin=old[21]['source'])
def render(changed):
 # The previous film and caches are read only. Copy immutable cache entries via hardlinks.
 cache=u/'shots';cache.mkdir(exist_ok=True,parents=True)
 source_cache=root/'.runtime/recast'
 log=read(prev/'logs/finish.json')
 for item in log['shots']:
  src=source_cache/'shots'/item['file'];dst=cache/src.name
  if item['shot'] not in changed and src.exists() and not dst.exists():os.link(src,dst)
 assert len(f.gfx_inventory(source_cache/'gfx'))==1020
 f.HERE=b; f.OUTPUTS=b/'outputs'; f.LOGS=b/'logs'; f.RUNTIME=u
 f.build(argparse.Namespace(edit=b/'edit.json',dialogue=prev/'captions.tsv',gfx=source_cache/'gfx',audio=prev/'outputs/mix.wav',runtime=u,partial=None))
 for suf in ('','-screen'):
  (f.OUTPUTS/('second-track'+suf+'.mp4')).replace(f.OUTPUTS/('pickup'+suf+'.mp4'))
if __name__=='__main__':
 tilt()
 ids=verify()
 if '--render' in sys.argv:render(ids)
