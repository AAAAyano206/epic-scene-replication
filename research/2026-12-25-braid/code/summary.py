"""Combine only full frames for review. Select by the actual primary-ray material buffer."""
from pathlib import Path
import json,numpy as np,cv2
D=Path(__file__).resolve().parents[1]
F=D/'frames';S=D/'proof'
def load(k,i):return cv2.imread(str(F/k/f'{i:02}.png'))
def mask(i):return cv2.imread(str(F/'brstamp'/f'material{i}.png'),0)
def put(a,v):
    for c,w in [((0,0,0),3),((247,247,245),1)]:cv2.putText(a,v,(11,24),0,.61,c,w,cv2.LINE_AA)
    return a
def panel(file,grid):
    cv2.imwrite(str(S/(file+'.jpg')),np.vstack([np.hstack(row) for row in grid]),[1,97])
def scale(img,s):return cv2.resize(img,(s,s*9//16),interpolation=cv2.INTER_AREA)
def select(i):return 'r16' if np.isin(mask(i),[31,32,33,34,35,36,40]).any() else 'r15'
tags=[0,38,90,142,180,270,318,221]
files={}
for i,ang in enumerate(tags,1):
    k=select(i)
    assert (F/'r16'/f'{i:02}.png').is_file()==(k=='r16')
    files[ang]=dict(source=k,path=f'frames/{k}/{i:02}.png')
(D/'selected.json').write_text(json.dumps(files,indent=1)+'\n')
def whole(i):
    k=select(i)
    return put(scale(load(k,i),960),k+' / '+str(tags[i-1])+' deg')
panel('r16',[[whole(i),whole(i+1)] for i in [1,3,5]])
panel('extra',[[whole(7),whole(8)]])
stats={};proof=[];local=[]
for i,x,y in [(4,1703,827),(5,1024,835),(8,330,812)]:
    m=mask(i);ref=load('brstamp',i)
    ids=np.isin(m,[31,32,33]);data={}
    for k in ['r15','r16','seed15','seed16']:
        a=load(k,i)
        raw=np.abs(a[ids].astype('float32')-ref[ids])
        data[k]=dict(base_mae=round(float(raw.mean()),3),pixels=int(ids.sum()))
    stats[i]=data
    def slot(k,dx):
        return put(load(k,i)[y-105:y+101,x-dx:x+dx].copy(),k)
    proof.append([slot(k,247) for k in ['brstamp','r15','r16']])
    local.append([slot(k,235) for k in ['seed15','seed16']])
panel('r16-details',proof);panel('plate-second',local)
(D/'carrier.json').write_text(json.dumps(stats,indent=1)+'\n')
print(stats)
panel('route',[[put(load(k,i)[y:y+252,x:x+466].copy(),k+'  /  '+str(tags[i-1])+' deg') for k in group] for i,x,y,group in [(1,800,480,['r11','r12','r13']),(3,387,708,['r13','r14','r15']),(2,1154,564,['r13','r14','r15']),(4,1470,692,['brstamp','r15','r16']),(5,790,687,['r11','r12','r16'])]])
