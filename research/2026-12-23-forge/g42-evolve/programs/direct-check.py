"""Frozen historical guard: an apparently better mean never erases a prior veto."""
from pathlib import Path
import sys,json,hashlib
Q=Path(__file__).resolve().parents[1]
D=Q.parent
sys.path.insert(0,str(D/'g33-parent/programs'))
from score import read,write,check
locations={'parent':'g33-parent','parts':'g34-parts','revise':'g35-revise','bridge':'g41-bridge','adapt':'g42-evolve','retain':'g42-evolve','direct':'g42-evolve'}
def folder(key):
    e=D/locations[key]/'evidence'
    return e/key if key in ('adapt','retain','direct')else e
def main():
    samples={k:read(folder(k)/'scores.json') for k in locations}
    tested=['bridge','adapt','retain','direct']
    margins=dict(roll=.5,impact=.5,slide=.5,unsupported_peak=24,unsupported_total=40)
    history=['parts','revise']
    records=[]
    for tag in tested:
        checkgate=read(folder(tag)/'gate.json')
        rows=[]
        for i,p in enumerate(checkgate['pairs']):
            orig=samples['parent'][i]
            now=samples[tag][i]
            assert all(s[i]['seed']==p['seed'] for s in samples.values())
            prior_benefits=[]
            for k,tol in margins.items():
                root=orig['metrics'][k]
                best=min(history,key=lambda h:samples[h][i]['metrics'][k])
                value=samples[best][i]['metrics'][k]
                if value+tol<root and now['metrics'][k]>value+tol:
                    prior_benefits.append([k,best,value,now['metrics'][k]])
            for k in ('glass','tyre','black','white'):
                best=min(history,key=lambda h:samples[h][i]['material'][k])
                value=samples[best][i]['material'][k]
                if value+.5<orig['material'][k] and now['material'][k]>value+.5:
                    prior_benefits.append([k,best,value,now['material'][k]])
            reasons=list(p['veto'])
            if not p['gain'] and i>=3:reasons.append('no-landing-win')
            rows.append(dict(seed=p['seed'],veto=reasons,forgone=prior_benefits,admissible=not reasons and not prior_benefits))
        history.append(tag)
        records.append(dict(version=tag,results=rows,eligible=all(r['admissible'] for r in rows)))
    assert read(Q/'evidence/history.json')['rounds']==records[:-1]
    write(Q/'evidence/direct-history.json',dict(rounds=records,archived=history,production=None,visual_review_required=True))
    print([(m['version'],m['eligible'],sum(r['admissible'] for r in m['results']))for m in records])
if __name__=='__main__':main()
