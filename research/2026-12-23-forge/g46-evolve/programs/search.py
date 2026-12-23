"""Empirical multi-objective controller. The only search labels are earlier development videos."""
from pathlib import Path
import sys,json,hashlib,itertools,collections
import numpy as np
J=Path(__file__).resolve().parents[1];D=J.parent;G=D/'g43-motion'
sys.path.insert(0,str(G/'programs'))
import build
def read(p):return json.loads(p.read_text())
def data(n):
    q=build.folder(n)
    if n=='direct':q=D/'g42-evolve'
    path=q/'evidence'
    e=path/n
    a=read((G if n=='direct' else q)/'evidence'/f'{n}-anchors.json')['summary'][:3]
    geom=read(path/f'{n}-transfer.json')['runs'][:3]
    photo=read(e/'scores.json')[:3]
    gate=read(e/'gate.json')['pairs'][:3]
    assert all([p['seed']for p in rows]==[9652971,9652972,9652973]for rows in (photo,gate,geom))
    return a,geom,photo,gate
def features(n):
    a,g,s,v=data(n)
    def p(row,k):
        x=row[k]['p95_of_p95']
        return x if x is not None and row[k]['usable']>=3 else 50.
    vectors=[]
    for i in range(3):
        m=s[i]['metrics'];mat=s[i]['material']
        vectors.append([g[i]['projection'],p(a[i],'roll'),p(a[i],'wheel'),p(a[i],'contact'),p(a[i],'slide'),m['roll'],m['impact'],m['slide'],
                        m['unsupported_total'],np.mean([mat[k]for k in ('tyre','glass','black','white')]),m['flicker_proxy']])
    return np.asarray(vectors,dtype='d'),dict(collections.Counter(item for row in v for item in row['veto']))
def decide(tag):
    assert tag in ('tune','refine')
    stages=['split','finish']+(['tune']if tag=='refine' else [])
    prev=stages[-1]
    current,reasons=features(prev);direct,_=features('direct')
    baseline,_=features('split')
    photo,_=features('finish')
    # Reference bounds are fixed. The proxy objectives rank proposals; they cannot promote a film.
    q=build.folder(prev)
    entry=read(q/'evidence'/f'{prev}-revision.json')
    parent=entry['config']
    before=np.median(current,axis=0)
    retained=np.min(current[:,0]/direct[:,0])
    risk=np.max(current[:,1:5]/np.maximum(.15,direct[:,1:5]),axis=0)
    # Estimate the paired material and structure responses from measured variants.
    response=np.median(photo-baseline,axis=0)
    bridge=np.median(direct-baseline,axis=0)
    recipe=[]
    if retained<1 or before[0]<np.median(direct[:,0]):recipe.append('gain')
    if reasons.get('roll-registration') or max(risk[:2])>.7:recipe.append('temporal')
    if reasons.get('slide') or risk[3]>.65:recipe.append('hold-slide')
    if reasons.get('impact') or risk[2]>.55:recipe.append('roof-buffer')
    if response[9]>0 or response[10]>.03:recipe.append('lambert')
    if tag=='refine':
        if retained<.98:
            recipe+=['tangent','core']
        elif risk[0]>.50:recipe+=['cut-halo']
        else:recipe+=['recenter']
        if risk[3]>.6:recipe+=['metals-only']
        if before[9]>np.median(photo[:,9]):recipe+=['lambert']
    # Search over the independently measured tangent and photometry axes.
    pol=np.maximum(np.median(direct,axis=0),1.e-5)
    base=np.median(baseline,axis=0)
    trial=[]
    for projection,skin,trim,innovation,near in itertools.product([0.,.17,.36,.57,.78,.98],[.06,.36,.70,1.,1.35],[.16,.52,.84,1.],[.0,.035,.09],[0.,.24,.55]):
        c=dict(build.DEFAULT)
        c.update(projection=projection,skin=skin,temporal=trim,innovation=innovation,near=near,
                 history=.02 if risk[3]>.6 else .23,metal=.998,stretch=1.85 if retained<.96 else 1.14,
                 lamp=.6,detail=.23,contact=.23 if retained<.90 else .08)
        change=(build.DEFAULT['projection']-projection)/build.DEFAULT['projection']
        estimate=base+bridge*change+response*skin
        if len(stages)>2:
            # Measured error of the preceding rule in the same response model.
            prevpred=base+bridge*((.68-parent['projection'])/.68)+response*parent['skin']
            proximity=np.exp(-2*abs(projection-parent['projection'])-abs(skin-parent['skin']))
            estimate+=.72*proximity*(before-prevpred)
        # Prioritize preserving structure. Penalize leakage at the leading/trailing bin.
        ratio=estimate[0]/pol[0]*(.94+.06*trim)
        if retained<.95 and projection>.57:continue
        if retained<.88 and trim<.52:continue
        if risk[3]>.8 and skin>1.:continue
        if reasons.get('roll-repaint') and innovation>.04:continue
        if response[9]<0 and skin<.30:continue
        if tag=='refine' and abs(projection-parent['projection'])<.06:continue
        loss=[max(0.,1.01-ratio)+.025*abs(near-.24),
              float(np.max(estimate[1:5]/pol[1:5]))+.18*trim+.9*innovation+.06*near,
              float(np.max(estimate[5:8]/pol[5:8]))+.04*trim+.30*innovation,
              estimate[9]/pol[9]+.005*abs(skin-1.)+.002*abs(near-.24),
              estimate[8]/pol[8]+.035*skin+.15*innovation+.03*near]
        trial.append((c,loss))
    assert trial
    y=np.array([t[1]for t in trial])
    frontier=[i for i,v in enumerate(y)if not ((y<=v).all(1)&(y<v).any(1)).any()]
    norm=(y-y.min(0))/np.maximum(1.e-8,np.ptp(y,axis=0))
    weights=np.array([1.85 if retained<.98 else 1.15,1.,1.,.76,.68])
    k=min(frontier,key=lambda i:(max(weights*norm[i]),sum(weights*norm[i]),i))
    chosen=trial[k][0]
    ops=list(dict.fromkeys(recipe))
    if tag=='refine' and retained<.95:
        # Following a failed geometry intervention, keep the direct core and
        # protect its temporal fringe. This is an operator, not a scoring change.
        ops=list(dict.fromkeys(ops+['core']))
    build.emit(tag,prev,chosen,ops)
    out=dict(source=prev,development=[9652971,9652972,9652973],reasons=reasons,
             transfer_worst_ratio=retained,guard_ratio=risk.tolist(),measurements=before.tolist(),
             response_surface=response.tolist(),response_metal=bridge.tolist(),config=chosen,operators=ops,
             enumerated=1080,remaining=len(y),frontier=len(frontier),index=k,objectives=y[k].tolist(),
             measured_configurations=1,previous_sha=build.sha(q/'evidence'/prev/'scores.json'))
    (J/'evidence'/f'{tag}-choice.json').write_text(json.dumps(out,indent=1)+'\n')
    print(tag,ops,chosen,len(y),len(frontier),flush=True)
if __name__=='__main__':decide(sys.argv[1])
