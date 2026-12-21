"""Per-exposure camera-independent motion agreement via GPU multiscale patch search.
This measures segment continuity, it does not resample delivered pictures.
"""
import os, torch, json, sys
from pathlib import Path
from torch.nn import functional as F
import numpy as np
from edge import decode
torch.set_num_threads(1)
def motion(a):
 # Quarter-resolution high-pass patches, +/- 24 full resolution pixels.
 a=F.avg_pool2d(a[:,None],4,4)
 a=a-F.avg_pool2d(a,9,1,4,count_include_pad=False)
 x=a[:-1,:,8:-8:4,8:-8:4]
 def patch(y):
  return F.normalize(F.unfold(y,7,stride=4).transpose(1,2),dim=-1,eps=1e-5)
 ref=patch(a[:-1,:,8:-8,8:-8])
 cost=[]
 for y in range(-6,7):
  for x in range(-6,7):
   region=a[1:,:,8+y:a.shape[2]-8+y,8+x:a.shape[3]-8+x]
   cost.append((ref*patch(region)).sum(-1)-.0008*(abs(x)+abs(y)))
 score,index=torch.stack(cost,dim=2).max(-1)
 return torch.stack([index%13-6,index//13-6],dim=2).float(),score
for j in (sys.argv[1:] if __name__=='__main__' else []):
 if j in ('v-impact-native','t-impact-native','impact-native','h3-120','raw-120','soft','firm','medium','print','first'):
  a=decode(Path(os.getenv('GUIDE_PATH','outputs/guide-120.mp4')),690)
  b=decode(Path('outputs')/(j+'.mp4'),690)
 else:
  a=decode(Path('clips')/('pass'+j[-1]+'.mp4'))
  b=decode(Path('takes')/(j+'.mp4'))
 stats=[]
 with torch.inference_mode():
  for first in range(0,len(a)-1,12):
   def run(v):return motion(torch.tensor(v[first:first+13],device='cuda').float())
   u,ok=run(a);v,quality=run(b)
   # Quantized motion agreement on high-confidence moving textured patches.
   good=(ok>.84)&(quality>.84)&(u.norm(dim=-1)>0)
   err=(u-v).norm(dim=-1)*4
   stats+=torch.stack([good.sum(1),((err<=4.01)&good).sum(1),(err*good).sum(1)],dim=1).cpu().tolist()
 assert len(stats)==len(a)-1
 arr=np.asarray(stats)
 np.savetxt('logs/'+j+'-motion.tsv',arr,fmt=['%d','%d','%.3f'],delimiter='\t',header='confident_moving\twithin_4px\tsummed_error_px')
 summary=dict(job=j,pairs=len(arr),moving_patches=int(arr[:,0].sum()),within_four=float(arr[:,1].sum()/max(1,arr[:,0].sum())))
 print(summary,flush=True)
