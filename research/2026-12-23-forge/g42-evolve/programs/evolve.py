"""Read only three development seeds, emit a new sampler, leave the checks alone."""
import json,sys,hashlib,itertools,statistics
from pathlib import Path
import numpy as np
Q=Path(__file__).resolve().parents[1]
D=Q.parent
A=D/'g41-bridge'
sys.path.insert(0,str(A/'programs'))
from build import emit,sha
def read(p):return json.loads(p.read_text())
def run(name):
    assert name in ('adapt','retain')
    prior='bridge' if name=='adapt' else 'adapt'
    previous=A if prior=='bridge' else Q
    ref=previous/'evidence' if prior=='bridge' else previous/'evidence'/prior
    input_params=read(previous/'evidence'/(prior+'-revision.json'))
    cfg=input_params['parameters']
    ops=list(input_params['operators'])
    old=read(D/'g33-parent/evidence/scores.json')[:3]
    trial=read(ref/'scores.json')[:3]
    pairs=read(ref/'gate.json')['pairs'][:3]
    assert all([x['seed']for x in rows]==[9652971,9652972,9652973] for rows in (old,trial,pairs))
    statistics_before={k:[round(x['metrics'][k]-o['metrics'][k],5)for x,o in zip(trial,old)]
       for k in ('roll','impact','slide','unsupported_total','unsupported_peak','supported_total','wheel','door')}
    failures={reason:sum(reason in p['veto'] for p in pairs)for reason in sorted(set.union(*(set(p['veto'])for p in pairs)))}
    def any_bad(*keys):return any(k in failures for k in keys)
    new=[]
    # Derive a spatial trust radius from the worst displacement and the frozen
    # 0.5 px ceiling. Match each rejection to the affected temporal band.
    peak=max(p['roll_registered'] for p in pairs)
    scale=max(.12,min(.84,.42/max(peak,.01)))
    peak_err=max(t['metrics']['roll_mae'] for t in trial)
    early=any_bad('roll','roll-registration','roll-repaint','precontact-change','air','wheel')
    landing=any_bad('impact','car','vault','door') or sum(p['gain'] for p in pairs)<2
    sliding=any_bad('slide','temporal') or max(statistics_before['slide'])>.32
    glare=any_bad('outside-peak','outside-total','lost-contact-warmth')
    if early:
        new.extend(['collar','conservative'] if name=='adapt' else ['no-air','trim-motion'])
    if landing:new.append('local-contact')
    if sliding:new.append('slide-lock')
    if any_bad('new-edges','precontact-change'):new.append('late-only')
    if any_bad('lost-underbody-detail','soft'):new.append('highpass')
    if name=='retain' and not set(new)-set(ops):
        new.append('trim-motion' if 'trim-motion' not in ops else 'conservative')
    # Generate a bounded family of candidate functions and rank their risks.
    # The surrogate scores are NOT video scores. Each round samples one choice.
    gains=statistics_before['unsupported_total']
    keep_light=sum(y['material']['black']<x['material']['black'] for x,y in zip(old,trial))>=2
    keep_glow=sum(a< -40 for a in gains)>=2 and not glare
    trials=[]
    for roll,feedback,impact,emission,slide in itertools.product([.16,.40,.68,1.],[.04,.10,.22],[.08,.31,.64,.88],[.22,.53,.81],[.06,.28,.65]):
        c=dict(cfg)
        c.update(roll=round(roll*min(1.,cfg['roll']*1.4),5),
                 feedback=feedback,contact=impact,emission=emission,slide=slide)
        if early and c['roll']>min(.84,scale*1.35):continue
        if keep_glow and emission<.5:continue
        if sliding and slide>.28:continue
        if glare and emission>.6:continue
        if landing and impact<.3:continue
        if early:
            c.update(step_limit=max(.10,round(cfg['step_limit']*.78,5)),body=round(cfg['body']*.61,5),
                     vision=round(cfg['vision']*.42,5),old=.99)
        if not keep_light and early:c['light']=max(.12,round(cfg['light']*.75,5))
        risk=(peak+.22*peak_err)*c['roll']*(.4+feedback)/max(.1,cfg['roll'])
        risk+=(1+max(0,max(statistics_before['slide'])))*slide*.55
        risk+=.55*feedback+.4*impact+.1*emission
        retreat=(1.-c['roll'])**2+.35*(.28-feedback)**2+.50*(.86-emission)**2+.25*(.62-slide)**2
        unmet=(impact-(.74 if landing else cfg['contact']))**2+(emission-(.45 if glare else cfg['emission']))**2
        trials.append((c,[risk,retreat,unmet]))
    assert trials
    costs=np.array([t[1]for t in trials])
    ids=[j for j,v in enumerate(costs)if not np.any(np.all(costs<=v,1)&np.any(costs<v,1))]
    norm=(costs-costs.min(0))/np.maximum(np.ptp(costs,axis=0),1e-6)
    idx=min(ids,key=lambda i:(max(norm[i]),sum(norm[i]),i))
    cfg=trials[idx][0]
    ops=list(dict.fromkeys(ops+new))
    emit(name,cfg,ops,previous/'programs'/(prior+'.py'))
    decision=dict(prior=prior,name=name,used_seeds=[r['seed']for r in pairs],failure_counts=failures,deltas=statistics_before,
                  maximum_registered=peak,gain_protection=dict(light=keep_light,glow=keep_glow),
                  operators=ops,settings=cfg,remaining=len(trials),pareto_count=len(ids),surrogate_costs=trials[idx][1],
                  actual_generated_configurations=1,source_sha=sha(ref/'gate.json'))
    (Q/'evidence'/(name+'-choice.json')).write_text(json.dumps(decision,indent=1)+'\n')
    print(prior,'->',name,failures,ops,cfg,flush=True)
if __name__=='__main__':run(sys.argv[1])
