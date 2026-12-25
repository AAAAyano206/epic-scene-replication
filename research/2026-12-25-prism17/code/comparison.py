"""Index paired outputs, retaining full resolution details."""
import numpy as np, cv2, json
from pathlib import Path
d=Path(__file__).resolve().parents[1];frames=d/'frames'
def save(rows,tag):
    cv2.imwrite(str(d/'proof'/(tag+'.jpg')),np.vstack([np.hstack(r) for r in rows]),[1,97])
def cap(a,k):
    b=a.copy()
    for col,t in [((0,0,0),3),((81,239,252),1)]:cv2.putText(b,k,(10,23),0,.62,col,t,cv2.LINE_AA)
    return b
def read(k,i):
    path=frames/k/f'{i:02}.png'
    if k=='alt':path=d/f'checks/p19alt{i}-0{i}.png'
    a=cv2.imread(str(path));assert a is not None,path
    return a
save([[cap(cv2.resize(read(k,i),(840,472),interpolation=cv2.INTER_AREA),k) for k in ('pr19','alt')] for i in [2,4]],'alt')
order=['pr19']+[f'r{n}' for n in range(20,26) if (frames/f'r{n}').exists()]
def details(keys,tag):
    rows=[]
    for i,x,y,w,h in [(3,399,683,396,303),(1,875,484,396,208),(2,938,531,396,202),(4,955,555,396,298),(5,826,743,396,206),(8,925,730,396,194)]:
        rows.append([cap(read(k,i)[y:y+h,x:x+w],k) for k in keys])
    save(rows,tag)
details(order,'contact')
if (frames/'seed21').exists():details(['r20','r21','seed20','seed21'],'recheck') if (frames/'seed21/02.png').exists() else save([[cap(read(k,i)[y:y+287,x:x+428],k) for k in ('r20','r21','seed20','seed21')] for i,x,y in [(1,788,451),(3,388,680),(4,298,691),(8,695,681)]],'recheck')
if (frames/'r26').is_dir():
    details(['r21','r22','r25','r26'],'rounds')
    save([[cap(read(k,i)[y:y+305,x:x+410],k) for k in ['r25','pr26','r26']] for i,x,y in [(3,385,675),(3,1365,675),(6,1269,670),(6,280,676)]],'lips')
    save([[cap(cv2.resize(read('r26',i),(842,474),interpolation=cv2.INTER_AREA),str(i)) for i in [7,8]]],'extra')
