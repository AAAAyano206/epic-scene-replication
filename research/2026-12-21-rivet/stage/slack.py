"""Shared tracking and overhead cable path. Keep the two simulated hooks fixed, recover missing rope length."""
from pathlib import Path
import numpy as np,json
def recover(w,check=True):
 a=w['hooks'][:690].astype(float)
 d=a[:,:,1]-a[:,:,0];length=np.linalg.norm(d,axis=-1);rest=w['rope_rest'][None,:]
 side=np.stack((-d[:,:,1],d[:,:,0],d[:,:,2]*0),-1)/length[:,:,None]
 side[:,0]*=-1
 base=np.linspace(a[:,:,0],a[:,:,1],37,axis=2)
 shape=np.sin(np.linspace(0,np.pi,37))[None,None,:,None]
 # Initially sag towards the road. When the road supports the rope, allow
 # lateral deflection outwards, without moving either attachment or the car.
 def arc(amp):
  h=amp[:,:,None,None]*shape
  r=base+side[:,:,None,:]*np.maximum(h-.31*shape,0.)
  r[:,:,:,2]-=np.minimum(h[:,:,:,0],.415)
  return r
 def dist(x):return np.linalg.norm(np.diff(x,axis=2),axis=-1).sum(axis=2)
 lo=np.zeros_like(length);hi=lo+4.
 for j in range(27):
  mid=(lo+hi)*.5
  low=dist(arc(mid))<rest
  lo=np.where(low,mid,lo);hi=np.where(low,hi,mid)
 curve=arc(lo)
 def gap(body,half):
  diff=body-w['pos'][:690,3,None,None]
  local=np.einsum('tijk,tkl->tijl',diff,w['rot'][:690,3])
  return float(np.linalg.norm((abs(local)-np.asarray(half)).clip(min=0),axis=-1).min())
 # Sample between nodes as well as at the 37 rendering vertices.
 sampled=np.concatenate([curve[:,:,:-1]*(1-t)+curve[:,:,1:]*t for t in np.linspace(0,1,9)],axis=2)
 stats=dict(original_max_shortfall_m=float((rest-dist(w['rope_points'][:690])).max()),max_length_error_m=float(abs(dist(curve)-np.maximum(length,rest)).max()),min_centre_height_m=float(curve[:,:,:,2].min()),min_police_box_clearance_m=gap(sampled,[.97,2.48,.76]),max_hook_drift_m=float(np.abs(curve[:,:,[0,-1]]-a).max()))
 if check:assert stats['min_police_box_clearance_m']>.022 and stats['max_length_error_m']<.00001 and stats['max_hook_drift_m']<1e-6
 w['rope_points'][:690]=curve
 return stats
if __name__=='__main__':
 print(recover(dict(np.load(Path(__file__).resolve().parents[2]/'2026-12-21-recoil/solve/world.npz'))))
