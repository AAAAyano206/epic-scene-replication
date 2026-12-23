"""Cache the whole incoming state and guided velocity on the research host, before the solver update."""
from pathlib import Path
D=Path(__file__).resolve().parents[2]
def record():
    src=(D/'rsi/candidate.py').read_text()
    tail=""" cache=Path((HOME/'ramdir').read_text().strip())/str(spec['seed'])
 cache.mkdir(exist_ok=True)
 values=[target.contiguous().view(torch.uint8).cpu().numpy(),velocity.contiguous().view(torch.uint8).cpu().numpy()]
 out=cache/f'{step:02d}.npz'
 with out.open('xb') as f:np.savez(f,x=values[0],v=values[1])
 emit(log,event='parent',step=step,digest=hashlib.sha256(out.read_bytes()).hexdigest(),dtypes=[str(x.dtype) for x in (target,velocity)])
"""
    new=src.replace(' if step==count-1:control=None',tail+' if step==count-1:control=None')
    assert new!=src
    compile(new,'parent.py','exec')
    (D/'g27-anchor/programs/parent.py').write_text(new)
if __name__=='__main__':record()
