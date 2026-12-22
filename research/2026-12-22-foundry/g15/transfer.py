"""Post-fit diagnostic on the held-out seed. No refitting or acceptance decisions."""
from evolve import HERE,D,read,save,records,support,sha
import re
import numpy as np

def measure():
    source=records();recipe=read(HERE/'programs/recipe.json')
    op=HERE/'programs/revise.py'
    assert recipe['program']==sha(op) and recipe['expression'] in op.read_text()
    # Parse the actual emitted coefficients, never evaluate a string as code.
    terms=re.findall(r'\((-?\d+\.\d+)\*([a-z0-9.]+)\)',recipe['expression'])
    assert [k for _,k in terms]==recipe['winning_terms']==['1.0','plastic','risk']
    intercept,plastic,weight=[float(a) for a,_ in terms]
    risk=float(re.search(r'risk=([0-9.]+)',op.read_text()).group(1))
    assert abs(risk-recipe['risk'])<1.e-6
    e=HERE/'evidence';h=np.load(D/'g13/programs/history.npz')
    frames=list(range(31,55))
    # All three calibration pairs must be reproducible for this simplification.
    assert all(row['repeat']['panel']==row['repeat']['roof']==0. for row in source)
    assert all(row['signal']['frames'][i]['panel' if i<=38 else 'roof']>.000125
               for row in source for i in frames)
    constant=float(np.mean([1.-row['support'][i] for row in source for i in frames]))
    prediction=np.clip(intercept+plastic*h['plastic'][frames,4]+weight*risk,0.,1.)
    result=dict(estimate='missing support fraction, not a quality grade',frames=frames,
                program=recipe['program'],training_mean=constant,prediction=prediction.tolist(),held_out={})
    gate=read(e/'gate.json')
    jobs=read(e/'jobs.json')
    for key,role in [('parent','parent'),('child','candidate')]:
        name=gate[key];diag=read(e/(name+'-diagnosis.json'))
        old=read(e/'old-surface.json')[role]
        assert old['sha256']==diag['media']['sha256']==jobs[name]['output']
        assert jobs[name]['seed']==9652259
        valid=support(old,diag)
        target=np.array([1.-valid[i] for i in frames])
        error={}
        for window,idx in [('all',slice(None)),('early',slice(None,8)),('late',slice(8,None))]:
            error[window]=dict(learned=float(np.abs(prediction-target)[idx].mean()),
                               constant=float(np.abs(constant-target)[idx].mean()))
        result['held_out'][name]=dict(target=target.tolist(),mae=error)
        print(name,error)
    save(e/'transfer.json',result)
if __name__=='__main__':measure()
