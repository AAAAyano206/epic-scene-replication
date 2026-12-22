"""Compile a new corrective vector equation by greedy residual fitting on 3-D controls.
The only supervision is a proxy, never the independent acceptance decision.
"""
import numpy as np, json, hashlib, cv2 as cv, sys
from pathlib import Path
from fields import D,build
cv.setNumThreads(1)
def sha(file):
    with open(file,'rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def cues(a,target,flow):
    # Observed temporal motion error on persistent 3-D points. Optical flow in output pixels.
    q=np.load(flow)['grid'].astype('f')/32
    yy,xx=np.mgrid[:48,:84];grid=np.stack([xx*16+7.5,yy*16+7.5-72],-1)
    for t in range(7,28):
        i=int(round(t*3.4)); pts=target[i]
        def sample(flow,pos):
            return cv.remap(flow,((pos-.25)/6).astype('f').reshape(1,-1,2),None,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)[0]
        move=sample(q[i,0],pts); back=sample(q[i,1],pts+move)
        trust=np.exp(-np.linalg.norm(move+back,axis=1)/3.)
        goal=target[i+1]-target[i]
        # Remove mean translation because a small tracking error can belong to the camera.
        diff=goal-move
        diff=(diff-np.median(diff,0)).clip(-14,14)
        dist=(grid[:,:,None,:]-pts)/[58,41]
        weights=np.exp(-.5*(dist**2).sum(-1))*trust
        a['error'][t]=weights@diff/(1+weights.sum(-1,keepdims=True))
def fit(a,y,previous=None):
    vec=['body','roof','rear','axle','wear','motion','error']
    mods=[k for k in a if a[k].shape[-1]==1]
    # Grow arithmetic trees. The previous generation's discoveries can be extended.
    names=[(v,) for v in vec]
    if previous:
        names+=list(map(tuple,previous))
    names=list(dict.fromkeys(names+[(v,m) for v in vec for m in mods]))
    idx=(a['confidence'][...,0]>.18) & (np.arange(32)[:,None,None]>=7)
    parts={k:v[idx].astype(float) for k,v in a.items()}
    def term(expr):
        out=parts[expr[0]]
        for name in expr[1:]:out=out*parts[name]
        return out.ravel()
    goal=y[idx].astype(float).ravel()
    used=[];res=goal.copy();hist=[]
    for step in range(10):
        best=0;winner=None
        for op in names:
            if op in used:continue
            feat=term(op);size=np.sum(feat*feat)
            improvement=np.sum(feat*res)**2/(size+5.)/(1+.08*len(op))
            if improvement>best:best,winner=improvement,op
        if not winner:break
        used.append(winner)
        if len(winner)<4:
            names.extend([winner+(m,) for m in mods if winner+(m,) not in names])
        X=np.stack([term(k) for k in used],1)
        coef=np.linalg.solve(X.T@X+np.eye(len(used))*3,X.T@goal).clip(-3,3)
        res=goal-X@coef
        hist.append([list(winner),round(float(np.mean(res**2)**.5),4)])
    code=' + '.join('('+str(round(float(c),6))+' * '+' * '.join(name)+')' for c,name in zip(coef,used))
    return code,dict(terms=used,search_history=hist,explored_terms=len(names),
                     zero_field_rmse=float(np.mean(goal**2)**.5),fit_rmse=float(np.mean(res**2)**.5))
def make(stage,slug,diagnosis,flow,prev=None):
    out=D/stage/'programs';out.mkdir(parents=True,exist_ok=True)
    raw=json.loads(Path(diagnosis).read_text())
    scores={p['code']:p['severity']/100 for p in raw['ranked_problems']}
    a,target,marks=build()
    cues(a,target,flow)
    rear=scores['rear_identity_continuity']
    roof=scores['roof_contact_readability']
    wheel=scores['wheel_structure_continuity']
    wear=scores['old_damage_continuity']
    prior=None
    if prev:
        prior=json.loads(Path(prev).read_text())
    # Nonlinear desired motion. Fit compact source code on this observation, not an index into presets.
    vis=a['confidence']
    support=np.sqrt(a['contact'])
    y=(a['rear']*rear+a['axle']*wheel)*np.sqrt(vis)
    y+=a['body']*(.66+roof*support)+a['roof']*(.85+roof*.6)*np.sqrt(vis)
    y+=a['wear']*wear*(1-a['history']*.75)+a['error']*(.45+rear)*vis
    y-=a['motion']*support*roof*.50
    if prior is not None:
        from revise import revise
        from camera import adjust
        target=adjust(target,marks,out/"camera.json")
        # Subtract the observation consumed by the old algorithm before adding any gated feedback.
        y-=a["error"]*(.45+rear)*vis
        y=revise(a,y,target,raw,prior,flow)
    code,record=fit(a,y,prior['terms'] if prior else None)
    path=out/(slug+'.expr')
    path.write_text(code+'\n')
    fp=out/(slug+'.field.npz')
    np.savez_compressed(fp,**a,limit=25.)
    record.update(source=raw['media']['sha256'],
                  diagnosis=sha(diagnosis),flow=sha(flow),expression=sha(path),field=sha(fp),
                  severity=scores,changed_from=prior['expression'] if prior else None)
    (out/(slug+'.json')).write_text(json.dumps(record,indent=2)+'\n')
    print(code);print(record['explored_terms'],record['zero_field_rmse'],record['fit_rmse'])
if __name__=='__main__':make(*sys.argv[1:])
