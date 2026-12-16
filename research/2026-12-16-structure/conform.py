"""Conform original shots at 24 fps. New action ranges are single takes, at unity speed."""
from pathlib import Path
import argparse,sys,json,os,hashlib,subprocess as sp
here=Path(__file__).resolve().parent
root=here.parents[1];impact=here.parent/'2026-12-16-impact'
sys.path.insert(0,str(here.parent/'2026-12-15-recast'))
import assemble as a
f=a.f
runtime=root/'.runtime/structure9/cache';out=here/'outputs';logs=here/'logs'
def read(p):return json.loads(p.read_text())
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
def plan():
 rows=read(impact/'edit.json')
 for entry in read(here/'replacements.json'):
  i=entry['number']-1
  if entry.get('retain',False):continue
  old=rows[i]
  assert old['at']==entry['at']
  item={k:v for k,v in entry.items() if k not in ['number','at']}
  item['source']=str((here/item['source']).relative_to(root))
  rows[i]=dict(old,**item)
 assert all(x['at']+x['frames']==y['at'] for x,y in zip(rows,rows[1:]))
 assert sum(x['frames'] for x in rows)==7200
 return rows
def render():
 rows=plan();edit=here/'edit.json';save(edit,rows);f.load_edit(edit)
 u=runtime; cache=u/'shots';cache.mkdir(parents=True,exist_ok=True)
 old=read(impact/'edit.json');meta=read(impact/'logs/finish.json')
 mapping={json.dumps(v,sort_keys=True):item for v,item in zip(old,meta['shots'])}
 for i,row in enumerate(rows,1):
  item=mapping.get(json.dumps(row,sort_keys=True))
  if not item:continue
  src=root/'.runtime/impact8/cache/shots'/item['file']
  dst=cache/(f'{i:03d}-'+src.name.split('-',1)[1])
  if src.exists() and not dst.exists():os.link(src,dst)
 f.HERE=here;f.OUTPUTS=u;f.LOGS=u;f.RUNTIME=u
 f.build(argparse.Namespace(edit=edit,dialogue=here/'sound/captions.tsv',gfx=root/'.runtime/recast/gfx',audio=here/'sound/outputs/mix.wav',runtime=u,partial=None))
 for ext in ('','-screen'):(u/('second-track'+ext+'.mp4')).replace(out/('structure'+ext+'.mp4'))
 (u/'finish.json').replace(logs/'finish.json')
if __name__=='__main__':render()
