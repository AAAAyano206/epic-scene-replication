"""Compare neutral and tyre conditions in identical 3-D projections on the worker."""
from pathlib import Path
import re,json,sys
import numpy as np

def view(name):
    key=re.search('[a-f0-9-]{36}',Path('logs',name+'.receipt').read_text())[0]
    path=Path(Path('ramdir').read_text().strip())/(key+'.raw')
    assert path.stat().st_size==107*768*1344*3
    return np.memmap(path,'u1','r',shape=(107,768,1344,3))[:96,72:-72]
def export(geo,dest):
    # Publish only visible tyre coordinates. Never export a reference frame.
    rows={}
    for i in range(96):
        with np.load(geo/f'{5*i:03d}.npz') as p:
            x,y=p['pos']
            yy,xx=np.where(p['roi'][:,:,0]==3)
            rows[str(i)]=np.stack([yy+y,xx+x]).astype('uint16')
    np.savez_compressed(dest/'wheel-pixels.npz',**rows)
    obs=json.loads((dest.parents[1]/'g26-material/evidence/observations.json').read_text())
    refs=[r['luma'] for r in obs['real'] if r['hold'] and r['group']==3]
    refs=np.asarray(refs)
    (dest/'target.json').write_text(json.dumps(np.median(refs-refs[:,32,None],0).tolist())+'\n')
def worker():
    target=np.array(json.loads(Path('target.json').read_text()))
    def score(x):
        luma=np.concatenate(x).astype('f')@[.299,.587,.114]
        q=np.percentile(luma,np.linspace(3,97,65))
        return float(np.abs(q-q[32]-(target-target[32])).mean())
    out=[]
    for seed in range(3,6):
        a,b=[view(z+'-'+str(seed)) for z in ('neutral','tyre')]
        frames=[];sets=[[],[]]
        with np.load('wheel-pixels.npz') as idx:
            for i in range(96):
                y,x=idx[str(i)]
                delta=np.abs(a[i].astype('int16')-b[i])
                inside=int(delta[y,x].sum())
                active=i>=54 and x.size>=30
                if active:
                    for arr,video in zip(sets,[a,b]):arr.append(video[i,y,x][::7])
                frames.append(dict(frame=i,changed=int(np.any(delta,2).sum()),sample=active,
                                   size=x.size,wheel_sum=inside,other_sum=int(delta.sum())-inside))
        usable=[r for r in frames if r['sample']]
        size=sum(r['size'] for r in usable);total=sum(r['wheel_sum'] for r in usable)
        out.append(dict(index=seed,first=next((r['frame']for r in frames if r['changed']),None),
           changed_roll_frames=sum(bool(r['changed'])for r in frames[31:39]),frames=frames,
           neutral_mae=score(sets[0]),tyre_mae=score(sets[1]),wheel_delta=total/(size*3),
           other_delta=sum(r['other_sum'] for r in usable)/((len(usable)*624*1344-size)*3),
           samples=len(usable)))
    print(json.dumps(out,indent=1))
if __name__=='__main__':
    if len(sys.argv)>1:export(Path(sys.argv[1]),Path(__file__).resolve().parents[1]/'evidence')
    else:worker()
