"""Retain the frozen G27 gate and add surface/registration vetoes. No compensation across goals."""
from pathlib import Path
import numpy as np,cv2 as cv,json,sys,hashlib
D=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D/'g27-anchor/programs'))
from gate import check
cv.setNumThreads(1)
F={'parent':'g33-parent','parts':'g34-parts','revise':'g35-revise','finish':'g36-finish'}
def read(p):return json.loads(p.read_text())
def write(p,x):p.write_text(json.dumps(x,indent=1,allow_nan=False)+'\n')
def evaluate(family):
    q=D/F[family];e=q/'evidence'
    ids=np.load(D/'g31-light/evidence/parts-24hz.npz')['material']
    under=np.load(D/'g33-parent/evidence/chassis.npz')['mask']
    src=read(D/'g26-material/evidence/observations.json')['real']
    refs={}
    for i in [1,2,3,4]:
        vals=np.asarray([r['luma']for r in src if r['hold']and r['group']==i])
        refs[i]=np.median(vals-vals[:,32,None],0)
    def sample(tag):
        v=cv.VideoCapture(str(q/'outputs'/(tag+'.mp4')))
        vals={k:[]for k in refs}; a=[]
        for t in range(96):
            ok,bgr=v.read();assert ok
            for k in refs:
                mask=(ids[t]==k)&~under[t]
                if k==3 and t<54:continue
                if mask.sum()>=30:vals[k].append(bgr[mask][::7])
            if 29<=t<=45 and under[t].sum()>200:
                y=cv.cvtColor(bgr,cv.COLOR_BGR2GRAY)
                m=cv.erode(under[t].astype('u1'),np.ones((3,3),'u1'))>0
                lap=cv.Laplacian(y,cv.CV_32F)
                a.append([float(y[m].mean()),float(np.abs(lap[m]).mean()),float((cv.Canny(y,34,95)[m]>0).mean())])
        v.release()
        errors=[]
        for k in refs:
            x=np.concatenate(vals[k]).astype('f')@[.114,.587,.299]
            quant=np.percentile(x,np.linspace(3,97,65))
            errors.append(float(np.abs(quant-quant[32]-refs[k]).mean()))
        return dict(zip(['black','glass','tyre','white'],errors),under=np.median(a,axis=0).tolist())
    out=[]
    for i in range(6):
        tag=f'{family}-{i}'
        m=read(e/f'{tag}-extra.json')['metrics']
        out.append(dict(index=i,tag=tag,seed=read(e/f'{tag}-settings.json')['seed'],metrics=m,material=sample(tag)))
    write(e/'scores.json',out)
def verdict(family):
    e=D/F[family]/'evidence'
    data=read(e/'scores.json');parents=read(D/F['parent']/'evidence/scores.json')
    alignment=read(e/'motion.json')
    def candidate(row,p):
        assert row['seed']==p['seed']
        k=row['index'];a,b=p['metrics'],row['metrics']
        reasons,gain=check(a,b)
        u,v=p['material'],row['material']
        for key in ['tyre','black','white','glass']:
            if v[key]>u[key]+.5:reasons.append(key+'-distribution')
        if v['under'][1]<.90*u['under'][1]:reasons.append('lost-underbody-detail')
        reg=alignment[k]['roll']
        if reg['p95_max']>.50 or reg['coverage_min']<.85:reasons.append('roll-registration')
        return dict(index=k,seed=p['seed'],development=k<3,veto=reasons,gain=gain,
                    warm_delta=b['unsupported_total']-a['unsupported_total'],
                    impact_delta=b['impact']-a['impact'],roll_registered=reg['p95_max'],
                    tyre_delta=v['tyre']-u['tyre'])
    pairs=[candidate(r,p) for r,p in zip(data,parents)]
    eligible=not any(x['veto']for x in pairs)and all(x['gain']for x in pairs[3:])
    write(e/'gate.json',dict(pairs=pairs,eligible_for_visual_review=eligible,promoted=False))
    print(family,[(p['veto'],p['gain'])for p in pairs])
if __name__=='__main__':
    evaluate(sys.argv[1])
    if sys.argv[1]!='parent':verdict(sys.argv[1])
