"""Retain all measurements. No automatic promotion from a single objective, or from the best seed."""
from pathlib import Path
import json,sys,hashlib
D=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D/'g33-parent/programs'))
from score import F,read,write,check
def run():
    names=['parent','parts','revise']
    scores={n:read(D/F[n]/'evidence/scores.json') for n in names}
    gates={n:read(D/F[n]/'evidence/gate.json')for n in names[1:]}
    records=[];leader='parent';verified=[]
    for n in names[1:]:
        checks=[]
        for i in range(6):
            row=scores[n][i];base=scores[leader][i]
            assert row['seed']==base['seed']
            reasons,win=check(base['metrics'],row['metrics'])
            reasons=sorted(set(reasons+gates[n]['pairs'][i]['veto']))
            if i>=3 and not win:reasons.append('no-landing-win')
            # A later version must retain materially useful local gains of a rejected trial as well.
            if n=='revise':
                old=scores['parts'][i];orig=scores['parent'][i]
                for k,margin in [('unsupported_peak',24),('unsupported_total',40),('roll',.5),('impact',.5),('slide',.5)]:
                    a,b,c=[q['metrics'][k]for q in (orig,old,row)]
                    if b+margin<a and c>b+margin:reasons.append('lost-'+k)
                for k in ['glass','white','tyre','black']:
                    a,b,c=[q['material'][k]for q in (orig,old,row)]
                    if b+.5<a and c>b+.5:reasons.append('lost-'+k)
            checks.append(dict(index=i,seed=row['seed'],blocked=reasons))
        if not any(r['blocked']for r in checks):
            verified.append(n)
            leader=n
        records.append(dict(name=n,rows=checks,screen_leader=leader))
    write(D/F['revise']/'evidence/archive.json',dict(rounds=records,eligible_for_visual_review=verified,
          initial='parent',production=None,requires_human_review=True,gate_sha256=hashlib.sha256((D/'g27-anchor/programs/gate.py').read_bytes()).hexdigest()))
    print(json.dumps(records))
if __name__=='__main__':run()
