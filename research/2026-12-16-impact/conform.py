"""Conform original shots at 24 fps. New action ranges are single takes, at unity speed."""
from pathlib import Path
import argparse,sys,json,os,hashlib,subprocess as sp
here=Path(__file__).resolve().parent
root=here.parents[1];rail=here.parent/'2026-12-16-rail'
sys.path.insert(0,str(here.parent/'2026-12-15-recast'))
import assemble as a
f=a.f
runtime=root/'.runtime/impact8/cache';out=here/'outputs';logs=here/'logs'
def read(p):return json.loads(p.read_text())
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
def fresh(n,first,length,reason,grade=0,top=68):
 w,h,t=(1920,900,60) if n=='signal' else (1344,630,top)
 if n=='roll-wide':w,h,t=1638,768,0
 src={'quay-held':'damage','grind-corrected':'damage','brake-v2':'crossing','brake-v4':'crossing','dock-held':'quay','divide-held':'mirror','link-final':'stripe','exit-held':'junction','push-held':'press'}.get(n,'outputs')
 return dict(source=str((here/src/(n+'.mp4')).relative_to(root)),take=n,kind='viii',at=0,first=first,count=length,frames=length,width=w,height=h,top=t,left=0,grade=grade,flip=False,beat=reason)
def plan():
 old=read(rail/'revision.json');rows=old.copy()
 for start,end,items in read(here/'replacements.json'):
  starts={v['at']:i for i,v in enumerate(rows)}|{7200:len(rows)}
  at=start;parts=[]
  for v in items:
   if isinstance(v[0],int):
    idx,first,n,why,*changes=v
    item=dict(old[idx-1],first=first,count=n,frames=n,beat=why)
    if changes:item.update(changes[0])
   else:item=fresh(*v)
   parts.append(dict(item,at=at));at+=item['frames']
  assert at==end,(start,end,at)
  rows[starts[start]:starts[end]]=parts
 assert all(x['at']+x['frames']==y['at'] for x,y in zip(rows,rows[1:]))
 assert sum(x['frames'] for x in rows)==7200
 assert all(x['count']==x['frames'] and not x['flip'] for x in rows if x['kind']=='viii')
 return rows
def render():
 rows=plan();edit=here/'edit.json';save(edit,rows);f.load_edit(edit)
 u=runtime; cache=u/'shots';cache.mkdir(parents=True,exist_ok=True)
 old=read(rail/'revision.json');meta=read(rail/'logs/revision.json')
 mapping={json.dumps(v,sort_keys=True):item for v,item in zip(old,meta['shots'])}
 for i,row in enumerate(rows,1):
  item=mapping.get(json.dumps(row,sort_keys=True))
  if not item:continue
  src=root/'.runtime/rail/cache/revision/shots'/item['file']
  dst=cache/(f'{i:03d}-'+src.name.split('-',1)[1])
  if src.exists() and not dst.exists():os.link(src,dst)
 f.HERE=here;f.OUTPUTS=u;f.LOGS=u;f.RUNTIME=u
 f.build(argparse.Namespace(edit=edit,dialogue=here/'sound/captions.tsv',gfx=root/'.runtime/recast/gfx',audio=here/'sound/outputs/mix.wav',runtime=u,partial=None))
 for ext in ('','-screen'):(u/('second-track'+ext+'.mp4')).replace(out/('impact'+ext+'.mp4'))
 (u/'finish.json').replace(logs/'finish.json')
if __name__=='__main__':render()
