"""One continuous junction view, no cropping, for checking both touchdowns."""
import numpy as np
from boom import mat
def hero(state,t,events,original=None):
    return np.array([342.,610.,21.]),np.array([334.,646.,1.]),30.0,0.
if __name__=='__main__':
    from pathlib import Path
    import json
    D=Path(__file__).resolve().parents[1]
    st=np.load(D/'solve/physics/state.npz')['state']
    p=hero(None,0,None)
    M=mat(*p)
    r={}
    for j,start in [(11,6784),(12,7069)]:
        x=(st[start:7680,j,:3]+[0,0,1.]-M[:3,3])@M[:3,:3]
        uv=.5+x[:,:2]/-x[:,2:3]*p[2]/[36,-15.75]
        r['police'+str(j-3)]={'first_frame':start,'last_frame':7679,'min_uv':uv.min(0).tolist(),'max_uv':uv.max(0).tolist()}
        assert uv.min()>.06 and uv.max()<.94
    print(r)
    (D/'evidence/longview.json').write_text(json.dumps(r,indent=2)+'\n')
