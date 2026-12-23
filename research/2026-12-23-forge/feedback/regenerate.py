"""Second bounded search. Only the development seed can affect a proposal."""
import numpy as np,cv2 as cv,hashlib,json,difflib,sys,itertools
from pathlib import Path
from location import audit,D,E
P=D/'feedback'
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def run(cache):
    prior=json.loads((P/'learned-0.json').read_text())
    curr=audit('pulse-0',cache)
    rows=curr['rows']
    severity=np.zeros(107)
    for a,b in zip(prior['rows'],rows):
        t=b['frame']
        severity[t]=max(b['cluster'],.5*a['cluster'])
    if severity.max()<48:raise SystemExit('no clustered unsupported highlights; no patch')
    # Safety margin around each observed error; never use any development-image pixels as reference.
    target=(severity>36).astype('f')
    costs=[]
    for radius,q in itertools.product(range(1,6),(.4,.6,.8,1.)):
        gate=cv.dilate(np.clip(severity/256,0.,1.).astype('f')[:,None],np.ones((2*radius+1,1),'u1')).ravel()
        score=float((target*(1-gate*q)**2).sum()+.008*gate.sum()+.015*(q**2)*gate.sum())
        costs.append((score,radius,q))
    loss,radius,q=min(costs)
    gate=cv.dilate(np.clip(severity/256,0.,1.).astype('f')[:,None],np.ones((2*radius+1,1),'u1')).ravel()
    z=dict(np.load(E/'pulse.npz'))
    risk=np.zeros_like(z['impulse'])
    for t in range(96):
        if gate[t]<=0:continue
        car=cv.imread(str(cache/f'support-{t:03d}.png'),-1)[:,:,0]==1
        car=cv.resize(car.astype('u1'),(448,208),interpolation=cv.INTER_NEAREST)
        zone=cv.dilate(car,np.ones((21,21),'u1')).astype('f')
        protect=cv.dilate((z['impulse'][t,24:-24]>3).astype('u1'),np.ones((19,19),'u1'))
        risk[t,24:-24]=(255*gate[t]*zone*(1-protect)).astype('u1')
    assert risk.any()
    np.savez_compressed(P/'reject.npz',**z,exclusion=risk)
    src=D/'rsi/candidate.py';old=src.read_text()
    body=f""" # Only constrain unsupported hot zones, outside the projected impact.
 forbidden=exclusion*(1.-impulse.sqrt())*{q}*min(1.,stage*2.5)
 lock=lock+(1.-lock)*forbidden
 emit(log,event='reject',step=step,mean=float(forbidden.mean()),peak=float(forbidden.max()))
"""
    new=old.replace('route=4','route=5').replace("'damage','impulse')","'damage','impulse','exclusion')").replace('history,impulse=[','history,impulse,exclusion=[').replace(' correction=(baseline',body+' correction=(baseline')
    assert 'impulse,exclusion=' in new and 'route=5' in new and 'event=\'reject\'' in new
    compile(new,'guard.py','exec')
    dest=P/'guard.py';dest.write_text(new)
    (P/'revision.diff').write_text(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),'rsi/candidate.py','feedback/guard.py',n=1)))
    log=dict(source=sha(src),result=sha(dest),condition=sha(P/'reject.npz'),seed=9652271,critic=sha(P/'location.py'),
        development_inputs=['learned-0','pulse-0'],peak=float(severity.max()),attempts=len(costs),loss=loss,radius=radius,strength=q,
        frames=np.flatnonzero(gate).tolist())
    (P/'selection.json').write_text(json.dumps(log,indent=2)+'\n');print(log)
if __name__=='__main__':run(Path(sys.argv[1]))
