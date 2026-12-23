"""Fail closed. Prior improvements and structure survival cannot offset motion vetoes."""
from pathlib import Path
import sys,json,statistics
import build
from build import D,G
def read(p):return json.loads(p.read_text())
versions=['split','finish','tune','refine']
def result(tag):
    root=D/'g33-parent/evidence'
    ref=read(root/'scores.json')
    prev={v:read(D/f'g42-evolve/evidence/{v}/scores.json')for v in ('adapt','retain','direct')}
    prev['bridge']=read(D/'g41-bridge/evidence/scores.json')
    prev['parts']=read(D/'g34-parts/evidence/scores.json')
    prev['revise']=read(D/'g35-revise/evidence/scores.json')
    for v in versions[:versions.index(tag)]:prev[v]=read(build.folder(v)/'evidence'/v/'scores.json')
    e=build.folder(tag)/'evidence'
    gate=read(e/tag/'gate.json')['pairs']
    scores=read(e/tag/'scores.json')
    anchor=read(e/f'{tag}-anchors.json')['summary']
    g=read(e/f'{tag}-transfer.json')['runs']
    target=read(D/'g42-evolve/evidence/direct-transfer.json')['runs']
    rows=[]
    for i,r in enumerate(scores):
        assert all(t[i]['seed']==r['seed'] for t in [target,g,gate,ref,*prev.values()])
        reasons=gate[i]['veto'].copy()
        if not gate[i]['gain'] and i>=3:reasons.append('no-landing-win')
        ratio=g[i]['projection']/target[i]['projection']
        if ratio<.95:reasons.append('structure-loss')
        for k,minframes,limit in [('roll',8,.50),('contact',6,.85),('slide',40,.5),('wheel',6,.75)]:
            z=anchor[i][k]
            if z['usable']<minframes or z['coverage']<.8 or z['p95_of_p95'] is None:reasons.append('weak-'+k)
            elif z['p95_of_p95']>limit:reasons.append('motion-'+k)
        if anchor[i]['wheel_count']<8 or (anchor[i]['wheel_center_proxy'] or 0)>.5:reasons.append('wheel-centre')
        lost=[]
        for field,margins in [('metrics',dict(roll=.5,impact=.5,slide=.5,unsupported_peak=24,unsupported_total=40)),('material',dict(black=.5,white=.5,glass=.5,tyre=.5))]:
            for k,tol in margins.items():
                best=min(prev,key=lambda v:prev[v][i][field][k]);val=prev[best][i][field][k]
                if val+tol<ref[i][field][k] and r[field][k]>val+tol:lost.append([k,best,val,r[field][k]])
        rows.append(dict(seed=r['seed'],transfer_ratio=ratio,forgone=lost,veto=reasons,admissible=not reasons and not lost))
    report=dict(tag=tag,eligible=all(r['admissible']for r in rows),rows=rows,visual_review_required=True)
    (e/f'{tag}-guard.json').write_text(json.dumps(report,indent=1)+'\n')
    print(tag,'admissible',sum(r['admissible']for r in rows),'of 6')
if __name__=='__main__':result(sys.argv[1])
