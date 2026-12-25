"""Copy actual stills verbatim and label the evidence without altering the individual pictures."""
import sys,json,hashlib,shutil
from pathlib import Path
import cv2,numpy as np
base=Path(__file__).resolve().parents[1]
def read(tag,i):return cv2.imread(str(base/'frames'/tag/f'{i:02}.png'))
def label(im,s):
 bg=np.full((34,im.shape[1],3),(30,27,25),np.uint8)
 cv2.putText(bg,s,(11,23),0,.53,(206,235,232),1,cv2.LINE_AA)
 return np.vstack([bg,im])
def sheet(items,name,cols=2):
 while len(items)%cols:items.append(np.zeros_like(items[0]))
 cv2.imwrite(str(base/'proof'/(name+'.jpg')),np.vstack([np.hstack(items[i:i+cols]) for i in range(0,len(items),cols)]),[1,95])
def copy(path,tag):
 dst=base/'frames'/tag;dst.mkdir(exist_ok=True)
 panels=[];parts=[]
 for p in sorted((path/tag).glob('*/*.png')):
  i=int(p.stem);meta=json.loads(p.with_suffix('.json').read_text())
  if (p.parent/'diagnostic.json').is_file():meta['inspection']=json.loads((p.parent/'diagnostic.json').read_text())
  if (p.parent/'retake.json').is_file():
   config=json.loads((p.parent/'retake.json').read_text())
   meta['applied_exposure_ev']=round(config['ev'],4)
   meta['look']=config['look']
  assert meta['stage']==tag
  shutil.copyfile(p,dst/p.name)
  (dst/(p.stem+'.json')).write_text(json.dumps(meta,indent=1)+'\n')
  im=read(tag,i)
  assert im.shape[:2]==(meta['height'],meta['width'])
  s=tag.upper()+'   /   '+p.stem+('     '+str(meta['angle'])+' deg' if 'inspection' not in meta else '     Inspection')
  panels.append(label(cv2.resize(im,(720,405),interpolation=cv2.INTER_AREA),s))
  x,y=[(.50,.48),(.49,.59),(.251,.68),(.72,.64),(.5,.686),(.51,.515),(.50,.52),(.60,.60)][i-1]
  h,w=im.shape[:2];x,y=int(x*w),int(y*h)
  parts.append(label(im[y-133:y+133,x-225:x+225],s+'   1:1'))
 assert len(parts)
 cols=1 if len(parts)==1 else 3 if len(parts)==3 else 2
 sheet(panels,tag,cols);sheet(parts,tag+'-details',cols)
def manifest():
 rows=[]
 for path in sorted((base/'frames').glob('*/*.png')):
  r=json.loads(path.with_suffix('.json').read_text())
  rows.append(dict(path=str(path.relative_to(base)),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),width=r['width'],height=r['height'],seconds=r['seconds'],samples=r['samples'],view=r['view'],sky=r['sky']))
 (base/'inventory.json').write_text(json.dumps(rows,indent=1)+'\n')
 print(len(rows),'stills',len(set(r['sha256'] for r in rows)),'hashes')
if __name__=='__main__':
 for tag in sys.argv[2:]:copy(Path(sys.argv[1]),tag)
 manifest()
