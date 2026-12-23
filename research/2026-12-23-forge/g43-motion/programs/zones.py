"""Subpatch control atlas and fixed, texture-independent supports. Input is Rebar foreground, never generated RGB."""
from pathlib import Path
import hashlib,sys,json
import numpy as np
import cv2 as cv
cv.setNumThreads(1)
G=Path(__file__).resolve().parents[1]
D=G.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def pack(z):
    # H3 pack order is t,h,w,c,p,q. Each 96-channel row owns 4 spatial cells.
    return z.reshape(32,24,2,42,2).transpose(0,1,3,2,4).reshape(-1,4).copy()
def down(x):
    return cv.resize(np.pad(x.astype('f'),((72,72),(0,0))),(84,48),interpolation=cv.INTER_AREA)
def pool(x):
    return np.stack([x[i*107//32:((i+1)*107+31)//32].max(0) for i in range(32)])
def main(root):
    asset=D/'g37-asset/evidence/asset-buffer.npz'
    material=D/'g31-light/evidence/parts-24hz.npz'
    memory=D/'g40-memory/evidence/memory.npz'
    impulse=D/'evidence/pulse.npz'
    chassis=np.load(asset)['mask'];mat=np.load(material)['material'];mem=np.load(memory)['confidence']
    pressure=np.load(impulse)['contact']
    data={k:np.zeros((107,48,84),'f')for k in ('metal','margin','rubber','glass','paint','protected','angle','front','impact','alloy')}
    aperture=np.zeros_like(data['metal'])
    frames=[]
    for t in range(96):
        file=root/f'support-{t:03d}.png'
        obj,part,_,_=cv.split(cv.imread(str(file),-1))
        car=obj==1
        door=car&(part==64)
        wheel=(car&(part==0))|(mat[t]==3)
        actual=car&(chassis[t]>0)
        edge=cv.distanceTransform(car.astype('u1'),cv.DIST_L2,5)
        impact=cv.resize(pressure[t],(1344,768),interpolation=cv.INTER_LINEAR)[72:-72]>.5
        avoid=wheel|door|(obj==2)|impact
        safe=cv.distanceTransform((~avoid).astype('u1'),cv.DIST_L2,5)
        weighted=np.clip((np.minimum(safe,edge)-3)/17.,0,1)
        inside=cv.dilate(actual.astype('u1'),np.ones((15,15),'u1'))>0
        data['metal'][t]=down(inside*weighted)
        data['alloy'][t]=down(actual)
        data['impact'][t]=down(impact)
        data['margin'][t]=down((edge<10)&car)
        data['protected'][t]=down(door|impact|(obj==2)|wheel)
        data['front'][t]=down(car)
        data['rubber'][t]=down(wheel&(edge>5))
        data['glass'][t]=down((mat[t]==2)&(edge>9))
        data['paint'][t]=down(np.isin(mat[t],[1,4])&~actual&~avoid&(edge>10))
        data['angle'][t]=down(mem[t]/255.)
        aperture[t]=down((edge>13)&(safe>10))
        frames.append(dict(t=t,mask=sha(file),metal=int(actual.sum()),rim=int(wheel.sum()),contact=int((impact&car).sum())))
    z={k:pool(x)for k,x in data.items()}
    exclude=(z['margin']>.17)|(z['protected']>.085)|(z['angle']>.075)
    temporal=np.arange(32)[:,None,None]
    z['structure']=np.where(~exclude&(temporal>=8)&(temporal<=12),np.minimum(z['metal']*2.3,1.),0.)
    z['paintable']=np.where(~exclude&(temporal>=7)&(temporal<25),pool(aperture),0.)
    z['hard']=exclude.astype('f')
    out=G/'evidence/zones.npz'
    z={k:pack(v.astype('f'))for k,v in z.items()}
    assert all(v.shape==(32256,4)for v in z.values())
    assert 0<np.sum(z['structure']) and not np.any(z['structure']*z['hard'])
    np.savez_compressed(out,**z)
    summary=dict(sources={str(p.relative_to(D)):sha(p)for p in [asset,material,memory,impulse]},sha=sha(out),cells={k:int((v>0).sum())for k,v in z.items()},
        metal_by_bin=np.count_nonzero(z['structure'].reshape(32,-1),axis=1).tolist(),frames=frames)
    (G/'evidence/zones.json').write_text(json.dumps(summary,indent=1)+'\n')
    print(summary['cells'],summary['metal_by_bin'])
if __name__=='__main__':main(Path(sys.argv[1]))
