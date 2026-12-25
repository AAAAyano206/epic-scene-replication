"""Same cameras, sources and seeds. A residual against the reference render is not a realism score."""
from pathlib import Path
import json,numpy as np,cv2
D=Path(__file__).resolve().parents[1]
def load(k,i):
    return cv2.imread(str(D/'frames'/k/f'{i:02}.png'))
def diff(k,base):
    res={}
    for i in range(1,7):
        a=load(k,i);b=load(base,i)
        parent=json.loads((D/'frames'/base/f'{i:02}.json').read_text())['source']
        s=cv2.imread(str(D/'frames'/parent/f'material{i}.png'),0)
        err=np.abs(a.astype('float32')-b)
        res[i]={}
        for label,mask in [('paint',s==2),('rubber',s==7),('wheel',s==5),('windshield',s==10),('label',s==40),('mould',s==39)]:
            if mask.sum()<50:continue
            if label=='paint':mask=cv2.erode(mask.astype('uint8'),np.ones((11,11),'uint8'))>0
            if mask.sum()<50:continue
            z=err[mask]
            res[i][label]=dict(mae=round(float(z.mean()),4),p95=round(float(np.percentile(z,95)),3),pixels=len(z))
    print(k,base,{n:round(np.median([v[n]['mae'] for v in res.values() if n in v]),3) for n in ('paint','rubber','wheel')})
    return res
if __name__=='__main__':
    record={}
    for k,base in [('r14','r13'),('stamp','r13'),('r15','stamp'),('r15','r13')]:
        if (D/'frames'/k/'06.png').is_file():record[k+'-'+base]=diff(k,base)
    (D/'regions.json').write_text(json.dumps(record,indent=1)+'\n')
