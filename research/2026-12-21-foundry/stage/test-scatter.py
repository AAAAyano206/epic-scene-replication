"""Mechanical and timebase invariants of the supplemental fragment pass."""
from fragments import Scatter, basis, np, Path
import json
D=Path(__file__).resolve().parents[1]
P=D.parents[1]/'.runtime/foundry/solve'
def check():
    model=Scatter(P)
    st=np.load(P/'physics/state.npz')['state']
    glass=np.load(P/'structure/structure-cache.npz')
    side=glass['fracture_frame'][-2:,2:6].ravel()
    assert sorted(map(int,side))==sorted(i for i,k,n,p in model.sources if k==1)
    assert {i for i,k,n,p in model.sources if k==0}=={6784,7064}
    for i,k,n,p in model.sources:
        assert p[2]>.0
        if k==2 and n==5:
            poses=st[i,[11,12]]
            low=min((a[:3]+basis(a) @ [x,y,1.47])[2] for a in poses for x in (-.61,.61)for y in (-.85,.64))
            assert low<.069
    assert min(model.samples)==6784
    for t,(ids,p,v) in model.samples.items():
        assert np.all(np.isfinite(p)) and np.all(np.isfinite(v))
        assert np.all(p[:,2]>.0089) and np.all(model.birth[ids]<=t)
    info={'seed':872044,'count':len(model.birth),'types':['contact','tempered','spark'],
         'contacts':model.sources,'final_visible_or_culled':len(model.samples[7679][0]),'floor_check':True}
    (D/'evidence/scatter.json').write_text(json.dumps(info,indent=2)+'\n')
    print('Checked',len(model.samples),'ticks and',len(model.birth),'fragments.')
if __name__=='__main__':check()
