"""Conform original shots at 24 fps. New action ranges are single takes, at unity speed."""
from pathlib import Path
import argparse,sys,json,os,hashlib,subprocess as sp
here=Path(__file__).resolve().parents[1]
root=here.parents[1];impact=here.parent/'2026-12-16-impact'
sys.path.insert(0,str(here.parent/'2026-12-15-recast'))
import assemble as a
f=a.f
runtime=root/'.runtime/structure9/port-cache';out=here/'outputs';logs=here/'logs'
def read(p):return json.loads(p.read_text())
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
def plan():
 rows=read(here/'finish/edit.json')
 assert rows[87]['at']==4760 and rows[87]['frames']==46 and rows[88]['at']==4806
 rows[87].update(take='entry-wide',source=str((here/'pass/entry-wide.mp4').relative_to(root)),beat='蓝车掠过同一道黄墩，白条车直奔坡脚',width=1638,height=768,top=0,left=0,grade=0,kind='ix')
 assert all(x['at']+x['frames']==y['at'] for x,y in zip(rows,rows[1:]))
 assert sum(x['frames'] for x in rows)==7200
 return rows
def render():
 rows=plan();edit=here/'pass/edit.json';save(edit,rows);f.load_edit(edit)
 u=runtime; cache=u/'shots';cache.mkdir(parents=True,exist_ok=True)
 old=read(here/'finish/edit.json');meta=read(here/'logs/release.json')
 mapping={json.dumps(v,sort_keys=True):item for v,item in zip(old,meta['shots'])}
 for i,row in enumerate(rows,1):
  item=mapping.get(json.dumps(row,sort_keys=True))
  if not item:continue
  src=root/'.runtime/structure9/final-cache/shots'/item['file']
  dst=cache/(f'{i:03d}-'+src.name.split('-',1)[1])
  if src.exists() and not dst.exists():os.link(src,dst)
 f.HERE=here;f.OUTPUTS=u;f.LOGS=u;f.RUNTIME=u
 f.build(argparse.Namespace(edit=edit,dialogue=here/'sound/captions.tsv',gfx=root/'.runtime/recast/gfx',audio=here/'sound/outputs/mix.wav',runtime=u,partial=None))
 for ext in ('','-screen'):(u/('second-track'+ext+'.mp4')).replace(out/('port'+ext+'.mp4'))
 (u/'finish.json').replace(logs/'port.json')
if __name__=='__main__':render()
