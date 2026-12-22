"""Post-hoc diagnostic only. Refit the same grid-point subset on all three takes."""
import numpy as np,json,hashlib,sys
from pathlib import Path
D=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(D/'worker'))
from measure import flow_at
def test(root):
    grid=np.mgrid[354:505:5,324:391:5].reshape(2,-1).T.astype('f')
    n=len(grid)
    paths={};all_keep=np.ones(n,bool)
    for key in ['repeat','memory','adapt']:
        file=root/f'{key}-flow.npz'
        ev=D/('g6' if key=='memory' else 'g7')/'evidence'
        assert hashlib.sha256(file.read_bytes()).hexdigest()==json.loads((ev/(key+'-probe.json')).read_text())['flow_sha256']
        flow=np.load(file)['grid'].astype('f')/32
        p=grid.copy();paths[key]=[]
        for i in range(40,55):
            v=flow_at(flow[i,0],p);p+=v
            err=np.linalg.norm(flow_at(flow[i,1],p)+v,axis=1)
            all_keep&=(err<2.5)&(p[:,0]>0)&(p[:,0]<1344)&(p[:,1]>0)&(p[:,1]<624)
            paths[key].append(p.copy())
    assert all_keep.sum()>=12
    x=np.c_[grid[all_keep],np.ones(all_keep.sum())]
    vals={}
    for k,seq in paths.items():
        errs=[]
        for p in seq:
            y=p[all_keep];fit=x @ np.linalg.lstsq(x,y,rcond=None)[0]
            errs.append(float(np.percentile(np.linalg.norm(y-fit,axis=1),90)))
        vals[k]=dict(median=float(np.median(errs)),sequence=errs)
    res=dict(full=n,common=int(all_keep.sum()),coverage=all_keep.mean(),by_name=vals)
    print(n,all_keep.sum(),{k:round(v['median'],4) for k,v in vals.items()})
    (D/'g7/evidence/common.json').write_text(json.dumps(res,indent=2)+'\n')
if __name__=='__main__':test(Path(sys.argv[1]))
