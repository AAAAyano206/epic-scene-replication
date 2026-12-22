"""Build a sparse graph on H3's 32x24x42 output token lattice."""
from pathlib import Path
import numpy as np, json,sys,hashlib
D=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def make(stage,slug,learned=None,modifier=None):
    src=D/'g6/programs/memory.state.npz'
    raw=np.load(src,allow_pickle=False)
    def pack(a):
        return (a//4032)*1008+(a%4032//84//2)*42+(a%84//2)
    d,s=pack(raw['dst']),pack(raw['src'])
    part=np.searchsorted([4,8,22],raw['part'],side='right')
    w=raw['weight'].astype(float)
    uq,inv=np.unique(np.stack((d,s,part),axis=1),return_inverse=True,axis=0)
    inv=inv.ravel()
    den=np.zeros(len(uq));np.maximum.at(den,inv,w)
    d,s,part=uq.T
    # Most reliable same-object correspondence at each target, up to three peers.
    bins={}
    for i,x in enumerate(d):bins.setdefault(x,[]).append(i)
    selected=[]
    for x,inds in bins.items():
        rank=sorted(inds,key=lambda i:-den[i])
        j=part[rank[0]]
        selected.extend([i for i in rank if part[i]==j][:3])
    idx=np.array(selected)
    d,s,part,wt=[v[idx] for v in (d,s,part,den)]
    stamp=np.clip(np.rint(d//1008*17/5).astype(int),0,95)
    rows,back=np.unique(d,return_inverse=True)
    back=back.ravel()
    phase=stamp[np.unique(d,return_index=True)[1]]
    p=part[np.unique(d,return_index=True)[1]]
    a=np.full((96,4),.65)
    if learned:
        a=np.load(learned,allow_pickle=False)['strength'].astype(float)
    if modifier is not None:a=modifier(a)
    assert a.shape==(96,4) and np.isfinite(a).all() and a.min()>=0 and a.max()<=1
    assert np.all(d//1008!=s//1008) and min(d.min(),s.min())>=0 and max(d.max(),s.max())<32256
    path=D/stage/'programs';path.mkdir(exist_ok=True,parents=True)
    data=dict(rows=rows.astype('i8'),src=s.astype('i8'),back=back.astype('i8'),weight=wt.astype('f'),
        strength=a[phase,p].astype('f'),stamp=phase.astype('i8'),part=p.astype('i8'))
    out=path/(slug+'.attn.npz')
    np.savez_compressed(out,**data)
    info=dict(source=sha(src),state=sha(out),learned=sha(learned) if learned else None,rows=len(rows),edges=len(s),
      count_by_part=np.bincount(p,minlength=4).tolist(),mean_by_part=[float(a[phase[p==j],j].mean()) for j in range(4)],layers=[12,24,36])
    (path/(slug+'-graph.json')).write_text(json.dumps(info,indent=2)+'\n')
    print(info['rows'],info['edges'],info['count_by_part'],info['mean_by_part'])
if __name__=='__main__':make(*sys.argv[1:])
