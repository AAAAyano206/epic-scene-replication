"""Build a restricted H3 sampler patch from measured errors and a paper-metadata screen."""
import numpy as np,json,itertools,hashlib,difflib,sys
from pathlib import Path
D=Path(__file__).resolve().parents[1];E=D/'evidence';B=D.parent/'2026-12-23-rebar'
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(name):return json.loads((E/name).read_text())
def propose():
    source=B/'programs/constraint.py'
    research=read('literature.json')
    assert research['weak_input']=='no-events'
    paper=next(r for r in research['ranked'] if {'force','motion','control'}.issubset(r['hits']))
    # The proposal sees development seed 0 only. Both other pairs remain sealed.
    review=read('learned-0-review.json')
    pulse=np.load(E/'pulse.npz')['impulse'].max((1,2))[:96]/255
    err=np.array([r['car'] or 0. for r in review['rows']])
    air=review['stats']['max_orange_air']
    severity=np.clip((err-2.)/6.,0,1)
    goal=np.clip((.5+.5*severity)*np.sqrt(pulse),0,1)
    # Local expression grammar. No web text, title or untrusted code can enter the evaluator.
    pool=[]
    for power,decay,context in itertools.product([.5,.75,1.,1.5],[.0,.12,.24,.36,.48],[0.,.1,.2,.3]):
        q=pulse**power
        r=q+decay*np.r_[0.,q[:-1]]*(1-q)
        y=r*(1-context+context*severity)
        loss=float(np.mean((y-goal)**2)+.002*decay**2)
        pool.append([loss,power,decay,context])
    best,power,decay,context=min(pool)
    # The frame statistic is used for calibration only. Inference uses online residual energy.
    gain=min(.85,.3+float(np.median(severity[39:54]))*.55)
    expr=f""" pulse=impulse.clamp(0.,1.).pow({power})
 prior=torch.cat([torch.zeros_like(pulse[:h*w]),pulse[:-h*w]],0)
 energy=raw.square().mean(1,keepdim=True).sqrt().clamp(max=1.)
 event=(pulse+{decay}*prior*(1.-pulse))*(1.-{context}+{context}*energy)
 boost=({gain:.6f}*event*stage).clamp(0.,1.)
 lock=lock+(1.-lock)*boost
 emit(log,event='pressure',step=step,mean=float(boost.mean()),peak=float(boost.max()))
"""
    old=source.read_text()
    new=old.replace('route=3','route=4').replace("('identity','contact','damage')","('identity','contact','damage','impulse')").replace('ident,touch,history=','ident,touch,history,impulse=')
    new=new.replace(' correction=(baseline',expr+' correction=(baseline')
    assert new!=old and 'impulse=' in new and 'route=4' in new
    compile(new,'candidate.py','exec')
    out=D/'rsi/candidate.py';out.write_text(new)
    (D/'rsi/algorithm.diff').write_text(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),'original/constraint.py','candidate/constraint.py')))
    record=dict(used_seed=9652271,diagnosis=review['stats'],issue='low event sensitivity in proxy; impulse-window gate',
      reading=paper['url'],restricted_search=True,attempts=len(pool),objective='frame proxy, not a visual score',best=best,power=power,decay=decay,context=context,gain=gain,
      source=h(source),candidate=h(out),frozen_review=h(D/'rsi/audit.py'),unfixed_orange_air_pixels=air)
    (E/'proposal.json').write_text(json.dumps(record,indent=2)+'\n')
    print(record)
if __name__=='__main__':propose()
