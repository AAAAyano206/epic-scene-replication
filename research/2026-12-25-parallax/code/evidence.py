"""Package independent, unretouched frames. Crops are diagnostics only."""
from pathlib import Path
import json,cv2,numpy as np,hashlib
D=Path(__file__).resolve().parents[1];F=D/'frames';T=D/'proof'
OLD=D.parent/'2026-12-25-helios/frames'
def img(k,i):
    return cv2.imread(str((OLD if k in ['optics','film'] else F)/k/f'{i:02}.png'))
def mark(img,s):
    for col,wt in [((12,16,19),3),((232,249,255),1)]:
        cv2.putText(img,s,(10,26),0,.62,col,wt,cv2.LINE_AA)
    return img
def dump(name,rows):
    cv2.imwrite(str(T/(name+'.jpg')),np.vstack([np.hstack(r) for r in rows]),[cv2.IMWRITE_JPEG_QUALITY,96])
def six(k):
    dump(k,[[mark(cv2.resize(img(k,n),(896,504),interpolation=cv2.INTER_AREA),str([0,38,90,142,180,270][n-1])+' deg / '+k) for n in (i,i+1)] for i in (1,3,5)])
def crops(keys,name):
    boxes=[(3,1364,675,391,332),(2,1430,671,391,325),(1,926,466,391,242),(4,492,535,391,236),(5,829,637,391,267)]
    dump(name,[[mark(img(k,i)[y:y+h,x:x+w].copy(),k) for k in keys] for i,x,y,w,h in boxes])
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
index=[]
for f in sorted(F.glob('*/??.png')):
    m=json.loads(f.with_suffix('.json').read_text())
    assert cv2.imread(str(f)).shape==(1152,2048,3)
    if 'source' in m: assert digest(F/m['source']/f.name)==m['source_sha256']
    index.append(dict(file=str(f.relative_to(D)),category='sample' if 'source' in m else 'cycles',sha256=digest(f),seconds=m['seconds']))
(D/'inventory.json').write_text(json.dumps(index,indent=1)+'\n')
for key in ['r6','r7','r8','holdout','r9','r10','newseed','brake']:
    if (F/key/'06.png').exists():
        six(key); crops(['optics',{'r6':'pxload','r7':'pxbody','r8':'pxfull','holdout':'pxfull','r9':'pxfull','r10':'pxveil','newseed':'pxveil','brake':'pxbrake'}[key],key],key+'-details')
if (F/'r7').exists():crops(['optics','r6','r7'],'all')
if (F/'r8').exists():crops(['optics','r6','r7','r8'],'all')
if (F/'r9'/'06.png').exists():crops(['r7','r8','r9'],'signal')
if (F/'r10'/'06.png').exists():
    crops(['optics','r8','r10'],'evolution')
    line=[]
    for k in ['r6','r7','r8','r9','r10']:
        orig=img(k,3)
        line.append([mark(orig[668:990,404:750].copy(),k),orig[668:990,1391:1737].copy(),img(k,1)[453:775,922:1268].copy(),img(k,5)[616:938,851:1197].copy()])
    dump('rounds',line)
print(len(index),'images',round(sum(k['seconds'] for k in index),2),'task seconds')
