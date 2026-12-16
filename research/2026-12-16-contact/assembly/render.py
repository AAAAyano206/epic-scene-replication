"""Assemble the port sequence into the complete five-minute feature, on the original sound clock."""
from pathlib import Path
from edition import timed,file as version,captions,programme
import argparse,sys,json,os,subprocess as sp
here=Path(__file__).resolve().parents[1]
root=here.parents[1]
prior=here.parent/'2026-12-16-structure'
sys.path.insert(0,str(here.parent/'2026-12-15-recast'))
import assemble as a
f=a.f
runtime=root/'.runtime/contact10/cache'
out=here/'outputs'
logs=here/'logs'
def read(p):return json.loads(p.read_text())
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
def plan():
 rows=read(prior/'tail/edit.json')
 for number,entries in read(here/'assembly'/version('changes.json')).items():
  row=rows[int(number)-1]
  path=here/entries['source']
  row.update(entries,kind='x',take=path.stem,count=row['frames'],grade=entries.get('grade',0),
             source=str(path.relative_to(root)),flip=False,left=0)
  assert path.is_file()
 assert all(x['at']+x['frames']==y['at'] for x,y in zip(rows,rows[1:]))
 assert sum(x['frames'] for x in rows)==7200
 return rows
def mux(parts,audio,target,directory,start=0,seconds=300):
 assert (start,seconds)==(0,300)
 manifest=directory/'timeline.ffconcat'
 manifest.write_text("ffconcat version 1.0\n"+''.join("file '"+str(p.resolve())+"'\n" for p in parts))
 sp.run([*f.FFMPEG,'-y','-f','concat','-safe','0','-i',manifest,'-i',audio,'-map','0:v','-map','1:a:0','-c','copy','-movflags','+faststart','-metadata','title=第二轨    SECOND TRACK',target],check=True)
def render():
 rows=plan();edit=here/'assembly'/version('edit.json')
 for d in [logs,out,runtime/'shots']:d.mkdir(parents=True,exist_ok=True)
 save(edit,rows);f.load_edit(edit)
 old=read(prior/'tail/edit.json');meta=read(prior/'logs/quay.json')
 for before,row,item in zip(old,rows,meta['shots']):
  if before!=row:continue
  src=root/'.runtime/structure9/tail-cache/shots'/item['file']
  dst=runtime/'shots'/item['file']
  if src.exists() and not dst.exists():os.link(src,dst)
 f.HERE=here;f.OUTPUTS=runtime;f.LOGS=runtime;f.RUNTIME=runtime
 f.mux_video=mux
 f.build(argparse.Namespace(edit=edit,dialogue=captions,gfx=root/'.runtime/recast/gfx',audio=programme,runtime=runtime,partial=None))
 for ext in ('','-screen'):(runtime/('second-track'+ext+'.mp4')).replace(out/version('contact'+ext+'.mp4'))
 (runtime/'finish.json').replace(logs/version('contact.json'))
if __name__=='__main__':render()
