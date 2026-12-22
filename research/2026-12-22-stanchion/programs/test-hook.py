from pathlib import Path
from types import SimpleNamespace
import torch,sys,json,tempfile
from intervention import Controller
class Packed(torch.nn.Module):
    def forward(self,x):return x,None
def test(name):
    torch.manual_seed(3185)
    device='cuda' if torch.cuda.is_available() else 'cpu'
    model=SimpleNamespace(blocks=[SimpleNamespace(attn=SimpleNamespace(tp_size=1,head_dim=64,qkv_proj=Packed())) for _ in range(50)])
    path=Path('clips')/(name+'.py')
    with tempfile.TemporaryDirectory() as tmp,torch.inference_mode():
        log=Path(tmp)/'test'
        c=Controller(path,path.with_suffix('.attn.npz'),log)
        pos=torch.arange(32256,device=device)+202
        orig=torch.randn(32800,384,device=device,dtype=torch.bfloat16)
        mask=torch.ones(len(orig),dtype=torch.bool,device=device)
        mask[pos[c.z['rows'].to(device)]]=False
        for step in range(14):
            c.begin(model,pos,step)
            for layer in (12,24,36):
                y,_=model.blocks[layer].attn.qkv_proj(orig.clone())
                assert torch.equal(y[mask],orig[mask]) and torch.equal(y[:,:256],orig[:,:256])
                if step in (0,1,13):assert torch.equal(orig,y)
        c.close();events=[json.loads(x) for x in log.read_text().splitlines()]
        assert len(events)==33 and min(e['changed'] for e in events)>0
        assert all(not b.attn.qkv_proj._forward_hooks for b in model.blocks)
        print(json.dumps(dict(device=device,program=c.meta['program'],state=c.meta['state'],hooks=len(events),
              untouched=int(mask.sum()),qk_unchanged=True,peak=max(e['maximum_relative'] for e in events),cleaned=True)))
if __name__=='__main__':test(sys.argv[1])
