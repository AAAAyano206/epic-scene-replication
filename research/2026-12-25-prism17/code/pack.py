"""Preserve originals plus context and 1:1 diagnostic crops. Never retouch the generated images."""
from pathlib import Path
import json,hashlib,cv2,numpy as np
D=Path(__file__).resolve().parents[1];F=D/'frames';P=D/'proof'
base=D.parent/'2026-12-25-braid/frames'
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def load(k,n):
    root=base if k in ['brstamp','prev'] else F
    if k=='prev':k='r16' if n in (4,5,8) else 'r15'
    return cv2.imread(str(root/k/f'{n:02}.png'))
def stamp(a,t):
    for c,w in [((8,9,10),3),((236,245,245),1)]:cv2.putText(a,t,(13,24),0,.60,c,w,cv2.LINE_AA)
    return a
def save(tag,rows):cv2.imwrite(str(P/(tag+'.jpg')),np.vstack([np.hstack(r) for r in rows]),[1,97])
def ready(k):return all((F/k/f'{n:02}.png').is_file() for n in range(1,7))
def whole(k):
    save(k,[[stamp(cv2.resize(load(k,n),(960,540),interpolation=3),k+' / '+str([0,38,90,142,180,270][n-1])+' deg') for n in (i,i+1)] for i in [1,3,5]])
def detail(keys,tag):
    regions=[(3,386,663,435,340),(6,1262,677,435,321),(1,884,495,435,210),(2,1054,554,435,257),(4,750,635,435,266),(5,806,688,435,274)]
    save(tag,[[stamp(load(k,n)[y:y+h,x:x+w].copy(),k) for k in keys] for n,x,y,w,h in regions])
index=[]
for f in sorted(F.glob('*/??.png')):
    m=json.loads(f.with_suffix('.json').read_text());assert m['view']==int(f.stem)
    assert cv2.imread(str(f)).shape==(1152,2048,3)
    if 'source' in m:assert digest(F/m['source']/f.name)==m['source_sha256']
    else:
        for spec in ['depth','object','material']:
            assert cv2.imread(str(f.parent/f"{spec}{m['view']}.png"),0).shape==(1152,2048)
    index.append(dict(file=str(f.relative_to(D)),sha256=digest(f),seconds=m['seconds'],category='sample' if 'source' in m else 'cycles'))
(D/'inventory.json').write_text(json.dumps(index,indent=1)+'\n')
print(len(index),sum(i['category']=='sample' for i in index),'samples',round(sum(i['seconds'] for i in index),2),'task seconds')
for k in sorted(f.name for f in F.iterdir() if f.is_dir()):
    if ready(k):
        whole(k)
        m=json.loads((F/k/'03.json').read_text())
        other={'pr17':['brstamp'],'pr17fit':['brstamp','pr17'],'uncleared':['pr17'],'pr18':['pr17fit'],'pr19':['pr18'],'pr24':['pr19'],'pr26':['pr24']}
        detail(other.get(k,['prev',m.get('source','pr18')])+[k],k+'-details')
