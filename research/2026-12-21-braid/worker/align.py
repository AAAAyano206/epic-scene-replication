"""Single-exposure luminance registration. Never interpolate or warp frames.
For a GPU calibration, run from the working directory with outputs/guide-120.mp4
and outputs/h3-120.mp4. Calibration predicts motion on the luma plane before
the final delivery codec. The final master is tested separately after decode.
"""
from pathlib import Path
import sys, numpy as np
import torch
from torch.nn import functional as F
from edge import decode
def align(raw,guide,gain):
    # Keep the model's low-frequency lighting and colour. Recover the
    # high-frequency residual of a physically rendered edge when H3 moves it.
    residual=guide-raw
    half=F.avg_pool2d(residual,2)
    detail=F.avg_pool2d(half,7,stride=1,padding=3,count_include_pad=False)
    detail=F.avg_pool2d(detail,5,stride=1,padding=2,count_include_pad=False)
    low=F.interpolate(detail,size=raw.shape[-2:],mode='bilinear',align_corners=False)
    diff=residual-low
    # Strong mismatches tend to be newly visible boundaries. Avoid double
    # edges by pinning those to the physical solution at the same time.
    alpha=gain+(1.-gain)*((diff.abs()-8.)/24.).clamp(0,1)
    return (raw+alpha*diff).clamp(0,255)
if __name__=='__main__':
    from flow import motion
    name=sys.argv[1];gain=float(sys.argv[2]);stats=[]
    a=decode('outputs/guide-120.mp4',690)
    b=decode('outputs/h3-120.mp4',690)
    with torch.inference_mode():
        for i in range(0,689,12):
            def read(z):return torch.tensor(z[i:i+13],device='cuda').float()
            guide=read(a);raw=read(b)
            x=align(raw[:,None],guide[:,None],gain)[:,0].round()
            u,ok=motion(guide);v,quality=motion(x)
            good=(ok>.84)&(quality>.84)&(u.norm(dim=-1)>0)
            err=(u-v).norm(dim=-1)*4
            stats+=torch.stack([good.sum(1),((err<=4.01)&good).sum(1),(err*good).sum(1),
                          (raw-x).abs().mean((1,2))[1:]],dim=1).cpu().tolist()
        arr=np.asarray(stats);assert len(arr)==689
        np.savetxt('logs/'+name+'.tsv',arr,fmt=['%d','%d','%.3f','%.4f'],delimiter='\t',header='moving\twithin_4px\tsummed_error_px\tchange_from_h3')
        print(name,arr[:,0].sum(),arr[:,1].sum()/arr[:,0].sum(),arr[:,2].sum()/arr[:,0].sum(),arr[:,3].mean())
