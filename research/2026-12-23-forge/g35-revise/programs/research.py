"""One bounded search over independent channels. Fit only on three seen seeds, never touch the gate."""
from pathlib import Path
import json,sys,runpy,itertools,hashlib
import numpy as np
D=Path(__file__).resolve().parents[2]
Q=D/'g35-revise';H=D/'g34-parts'
sys.path.insert(0,str(D/'g33-parent/programs'))
from score import read,write
def run():
    a=read(D/'g33-parent/evidence/scores.json')[:3]
    b=read(H/'evidence/scores.json')[:3]
    vote=read(H/'evidence/gate.json')['pairs'][:3]
    assert [r['seed'] for r in vote]==[9652971,9652972,9652973]
    old=read(H/'evidence/revision.json')['settings']
    penalties={reason:sum(reason in v['veto'] for v in vote)for reason in sorted(set(x for v in vote for x in v['veto']))}
    def mat(k):return [y['material'][k]-x['material'][k] for x,y in zip(a,b)]
    def exceeded(*keys):return any(penalties.get(k) for k in keys)
    # A local benefit is archived only when seen in two or more pairs.
    changes={k:mat(k) for k in ['tyre','glass','black','white']}
    locked=[k for k in ['tyre','glass'] if sum(v<-.02 for v in changes[k])>=2 and max(changes[k])<.3]
    reg=max(v['roll_registered']for v in vote)
    bad_early=exceeded('roll','roll-repaint','precontact-change','roll-registration','air')
    landing=exceeded('impact','slide','car','wheel','vault','door')
    outside=exceeded('outside-peak','outside-total') or sum(v['warm_delta']>=0 for v in vote)>=2
    if outside and not exceeded('lost-contact-warmth'):locked.append('spark')
    # Search a compact Pareto set, separately minimize predicted regressions and retreat
    # from active, visually distinct channels. Values are surrogates, not measured gains.
    grid={'tyre':[.12,.28,old['tyre']],'glass':[.12,.32,old['glass']],
          'paint':[.05,.14,old['paint']],'gear':[.30,.48,old['gear']],
          'spark':[.84,old['spark'],1.14],'contact':[.03,.16,old['contact']]}
    trials=[]
    for v in itertools.product(*grid.values()):
        c=dict(zip(grid,v))
        if any(c[k]<old[k]for k in locked):continue
        if bad_early and (c['paint']>.14 or c['glass']>.32 and 'glass' not in locked or c['gear']>.48):continue
        if landing and c['contact']>.16:continue
        if outside and c['spark']<old['spark']:continue
        if exceeded('lost-contact-warmth') and c['spark']>old['spark']:continue
        if all(v==old[k] for k,v in c.items()):continue
        dist=sum(max(0.,np.median(changes[k]))*c[k]/old[k]for k in ['tyre','glass'])
        dist+=max(0.,np.mean(changes['black']+changes['white']))*c['paint']/old['paint']
        move=(1+reg)*(c['gear']+.65*c['paint']+.3*c['glass']+.3*c['tyre'])+.80*c['contact']
        retreat=(1.4-c['gear'])**2+.6*(1.20-c['spark'])**2+.3*(.54-c['tyre'])**2+.15*(.62-c['glass'])**2
        trials.append((c,[float(dist),float(move),float(retreat)]))
    assert trials
    costs=np.array([v for c,v in trials])
    keep=np.array([not np.any(np.all(costs<=x,1)&np.any(costs<x,1))for x in costs])
    ix=np.where(keep)[0]
    scaled=(costs-costs.min(0))/np.maximum(np.ptp(costs,axis=0),1e-7)
    best=min(ix,key=lambda i:(max(scaled[i]),sum(scaled[i]),i))
    choice=trials[best][0]
    write(Q/'evidence/search.json',dict(indices=[0,1,2],observed_material_changes=changes,veto_counts=penalties,
         protected=locked,old=old,feasible=len(costs),front=[trials[i] for i in ix],selected=choice,
         early_failure=bad_early,landing_failure=landing,outside_failure=outside))
    runpy.run_path(str(H/'programs/write-rule.py'))['write'](Q,'revise',choice)
    # Switch the residual operator when absolute geometry replacement damages
    # motion. Keep the parent's low frequencies, inject only local detail.
    dst=Q/'programs/revise.py';src=dst.read_text();operators=[]
    if bad_early or landing:
        replacement=""" hardware_delta=chassis-parent
 hardware_low=F.avg_pool2d(hardware_delta.reshape(t,h,w,-1).permute(0,3,1,2),3,1,1,count_include_pad=False).permute(0,2,3,1).reshape_as(hardware_delta)
 # Reproject the high-frequency correction into the same parent prediction.
 detail=(hardware_delta-.80*hardware_low).clamp(-.65,.65)
 est=est+mech.clamp(0.,1.)*(clean0+detail-est)"""
        src=src.replace(' est=est+mech.clamp(0.,1.)*(chassis-est)',replacement)
        operators.append('parent-detail')
    if outside:
        src=src.replace('strength=(spark*min(1.,stage*2.5)).clamp(0.,1.)','strength=(spark*min(1.,stage*3.8)*(1. if step>2 else .65)).clamp(0.,1.)')
        operators.append('late-emission')
    if landing:
        src=src.replace("strike=contact.pow(.7)*p['contact']*stage","strike=contact.pow(1.3)*p['contact']*stage")
        operators.append('focus-contact')
    import difflib
    compile(src,dst.name,'exec')
    dst.write_text(src)
    (Q/'programs/revision.diff').write_text(''.join(difflib.unified_diff((H/'programs/parts.py').read_text().splitlines(True),src.splitlines(True),'parts.py','revise.py',n=1)))
    e=Q/'evidence/revision.json';r=read(e)
    r.update(module=hashlib.sha256(dst.read_bytes()).hexdigest(),operators=operators,preceding=hashlib.sha256((H/'programs/parts.py').read_bytes()).hexdigest())
    write(e,r)
    print('selection',choice,'locked',locked,'feasible',len(costs),'front',len(ix),flush=True)
if __name__=='__main__':run()
