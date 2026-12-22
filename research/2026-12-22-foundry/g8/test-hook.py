"""Verify intervention boundaries on simulated packed video + unrelated rows."""
import sys,torch,json,tempfile
from types import SimpleNamespace
from pathlib import Path
from intervention import Controller
torch.set_num_threads(2)
torch.manual_seed(51)
def test(job):
    base=Path('clips')
    device='cuda' if torch.cuda.is_available() else 'cpu'
    model=SimpleNamespace(blocks=[SimpleNamespace(attn=torch.nn.Identity()) for i in range(50)])
    with tempfile.TemporaryDirectory() as tmp,torch.inference_mode():
        log=Path(tmp)/'events'
        h=Controller(base/(job+'.py'),base/(job+'.attn.npz'),log)
        pos=torch.arange(32256,device=device)+201
        rows=torch.randn(32800,256,dtype=torch.bfloat16,device=device)
        valid=torch.zeros(len(rows),dtype=torch.bool,device=device)
        valid[pos[h.z['rows'].to(device)]]=True
        for step in range(14):
            h.begin(model,pos,step)
            for lay in (12,24,36):
                y=model.blocks[lay].attn(rows.clone())
                assert torch.equal(y[~valid],rows[~valid])
                if step in (0,1,13):assert torch.equal(y,rows)
        h.close()
        assert all(not x.attn._forward_hooks for x in model.blocks)
        z=[json.loads(i) for i in log.read_text().splitlines()]
        assert len(z)==33 and any(x['changed']>0 for x in z)
        print(json.dumps(dict(device=device,hooks=len(z),state=z[0]['state'],program=z[0]['program'],
            untouched_rows=int((~valid).sum()),max_update=max(x['maximum_relative'] for x in z),cleaned=True)))
if __name__=='__main__':test(sys.argv[1])
