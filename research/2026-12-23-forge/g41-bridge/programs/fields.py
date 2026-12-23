"""Build control fields at H3 block resolution, without modifying decoded frames."""
from pathlib import Path
import numpy as np,cv2 as cv,json,hashlib
cv.setNumThreads(1)
Q=Path(__file__).resolve().parents[1]
D=Q.parent
def reduce(data,scale):
    small=np.zeros((107,24,42),'f')
    for t in range(96):
        x=np.pad(data[t].astype('f')/scale,((72,72),(0,0)))
        small[t]=cv.resize(x,(42,24),interpolation=cv.INTER_AREA)
    return np.stack([small[t*107//32:((t+1)*107+31)//32].max(0) for t in range(32)])
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def make():
    src={'surface':D/'g34-parts/evidence/fields.npz','memory':D/'g40-memory/evidence/memory.npz',
         'geometry':D/'g37-asset/evidence/chassis.npz','old':D/'g34-parts/evidence/surface.npz'}
    with np.load(src['surface']) as z:data={k:z[k] for k in z.files}
    mem=reduce(np.load(src['memory'])['confidence'],255.)
    geo=reduce(np.load(src['geometry'])['mask'],1.)
    old=np.load(src['old'])['old']
    data['memory']=np.clip(mem*12.,0,1)
    data['old']=np.clip(old*4.,0,1)
    # Use the actually visible new assembly. Exclude the contact manifold.
    data['parts'][3]=np.where((geo>.09)&(data['contact']<.003),geo,0)
    data['parts'][3,:8]=0;data['parts'][3,19:]=0
    # The contact field is unchanged. A stop in the motion cannot be hidden
    # by allowing a program to fade the sliding vehicle into new scenery.
    assert 0<geo.max()<=1 and mem.max()>0
    q=Q/'evidence/fields.npz'
    np.savez_compressed(q,**data)
    report=dict(inputs={k:sha(v)for k,v in src.items()},fields=sha(q),shape=list(mem.shape),
       active={k:int(np.count_nonzero(v))for k,v in data.items()},
       active_parts=[int(np.count_nonzero(a))for a in data['parts']],
       protected_by_memory=int(((data['memory']>.001)&(data['parts'].sum(0)>0)).sum()))
    assert report['protected_by_memory']>0
    (Q/'evidence/fields.json').write_text(json.dumps(report,indent=1)+'\n')
    print(report['active_parts'],report['protected_by_memory'])
if __name__=='__main__':make()
