"""MuJoCo replay and small initial-condition perturbations, no roll couple."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import numpy as np,json,hashlib,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'2026-12-23-spindle/free/programs'))
import hook
def solve(v):
    args=[6.5,5.96,.32,-.55,.46,.6,8700,1.]
    if v[0] is not None:args[v[0]]=v[1]
    return hook.sample(args)
if __name__=='__main__':
    d=Path(sys.argv[1]);d.mkdir(parents=True,exist_ok=True)
    cases=[(None,0),(1,30.)]+[(ix,x) for ix,ref,epsilon in [(0,6.5,.15),(1,5.96,.015),(2,.32,.01),(4,.46,.025),(6,8700,225)] for x in (ref-epsilon,ref+epsilon)]
    with ProcessPoolExecutor(3) as pool: results=list(pool.map(solve,cases))
    args=results[0]['inputs'];hook.sample(args,d)
    out=d/'evidence';state=np.genfromtxt(out/'states.csv',delimiter=',',names=True)
    assert np.ptp(state['door'][84:])<1e-8 and not results[1]['roof']
    print(json.dumps(dict(cases=results,states=hashlib.sha256((out/'states.csv').read_bytes()).hexdigest(),slide=float(state['y'][475]-state['y'][240])),indent=1))
