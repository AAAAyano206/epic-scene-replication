"""Compare rolling candidates only on motion blocks valid in every candidate."""
from flow import motion
from edge import decode
import torch, json, sys
import numpy as np
from pathlib import Path
from torch.nn import functional as F
def run():
 start=133;n=158
 keys=['master','rail']
 images=[decode('outputs/print-120.mp4',690)[start:start+n].copy(),
         decode('outputs/h3-120.mp4',690)[start:start+n].copy(),
         decode('takes/rail2.mp4',n)]
 police=np.load('clips/police.npz')['police']
 assert police.shape==(158,208,448)
 rows=[];totals={}
 with torch.inference_mode():
  for j in range(0,n-1,10):
   vectors=[motion(torch.tensor(pic[j:j+11],device='cuda').float()) for pic in images]
   valid=torch.stack([r[1]>.84 for r in vectors]).all(0)&(vectors[0][0].norm(dim=-1)>0)
   u=vectors[0][0]
   p=F.interpolate(torch.tensor(police[j:j+len(u),None],device='cuda').float(),size=(156,336),mode='area')
   obj=F.unfold(p[:,:,8:-8,8:-8],7,stride=4).mean(1)>.35
   batch=[]
   for sel in (valid,valid&obj):
    batch.append(sel.sum(1))
    for v,_ in vectors[1:]:
     error=(u-v).norm(dim=-1)*4
     batch.extend([(error*sel).sum(1),((error<=4.01)&sel).sum(1)])
   rows.extend(torch.stack(batch,1).cpu().tolist())
 a=np.array(rows)
 assert len(a)==157
 for name,b in [('all',a),('inversion',a[44:71]),('slide',a[71:]),('interior',a[16:-16])]:
  totals[name]={}
  for col,region in [(0,'all'),(5,'police')]:
   z=b[:,col:col+5].sum(0)
   totals[name][region]={'samples':int(z[0]),**{k:{'mean_px':float(z[1+2*i]/z[0]),'within_four_px':float(z[2+2*i]/z[0])}for i,k in enumerate(keys)}}
 Path('logs/paired.json').write_text(json.dumps(totals,indent=2)+'\n')
 np.savetxt('logs/paired.tsv',a,fmt='%.4f',delimiter='\t',header='samples\tmaster_sum\tmaster_hits\trail_sum\trail_hits\tcop_samples\tcop_master_sum\tcop_master_hits\tcop_rail_sum\tcop_rail_hits')
 print(totals['all'])
if __name__=='__main__':run()
