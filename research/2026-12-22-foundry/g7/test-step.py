from pathlib import Path
import sys,json
import torch
from relations_step import initialize,apply
def test(name):
    torch.set_num_threads(2)
    torch.manual_seed(51)
    p=Path('clips')/(name+'.npz')
    device='cuda' if torch.cuda.is_available() else 'cpu'
    job=initialize(p)
    assert job is not None
    x=torch.randn((32256,96),device=device);z=x*0
    out=[]
    for t in range(14):
        y,m=apply(job,x,z,.6,t,z,torch.roll(x,5,0))
        assert torch.equal(y[:5*1008],z[:5*1008])
        out.append(m)
    assert max(r['changed'] for r in out)>0
    assert torch.equal(y[29*1008:],z[29*1008:])
    print(json.dumps(dict(device=device,program=name,trial=out)))
if __name__=='__main__':test(sys.argv[1])
