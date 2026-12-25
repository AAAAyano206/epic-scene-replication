"""Make labelled proofs directly from the saved PNG outputs. No retouching."""
from pathlib import Path
import json,hashlib,shutil,sys
import cv2,numpy as np
root=Path(__file__).resolve().parents[1]
def grid(items,c=2):
 return np.vstack([np.hstack(items[i:i+c]) for i in range(0,len(items),c)])
def label(im,desc):
 a=np.zeros((34,im.shape[1],3),np.uint8)+22
 cv2.putText(a,desc,(12,23),cv2.FONT_HERSHEY_SIMPLEX,.56,(215,227,220),1,cv2.LINE_AA)
 return np.vstack([a,im])
def save(title,im):cv2.imwrite(str(root/'proof'/(title+'.jpg')),im,[1,96])
def pack(src,tag):
 dst=root/'frames'/tag
 shutil.copytree(Path(src)/tag,dst,dirs_exist_ok=True)
 log=json.loads((dst/'views.json').read_text())
 rows=[];details=[]
 for i,row in enumerate(log['views']):
  im=cv2.imread(str(dst/f'{i+1:02}.png'))
  assert im.shape==(810,1440,3)
  desc=f"{tag.upper()}    {i+1:02}   /   {row['yaw']} deg"
  rows.append(label(cv2.resize(im,(720,405),interpolation=cv2.INTER_AREA),desc))
  x,y=[(720,302),(550,517),(352,467),(930,493),(716,451),(778,465)][i]
  details.append(label(im[y-132:y+132,x-211:x+211],desc+'    1:1'))
 save(tag,grid(rows));save(tag+'-details',grid(details))
def inventory():
 rec=[]
 for f in sorted((root/'frames').glob('*/*.png')):
  tag=f.parent.name;v=json.loads((f.parent/'views.json').read_text())
  rec.append(dict(image=str(f.relative_to(root)),sha256=hashlib.sha256(f.read_bytes()).hexdigest(),size=v['size'],angle=v['views'][int(f.stem)-1]['yaw'],lighting=v['lighting']))
 (root/'inventory.json').write_text(json.dumps(rec,indent=1)+'\n')
if __name__=='__main__':
 for tag in sys.argv[2:]:pack(sys.argv[1],tag)
 inventory()
