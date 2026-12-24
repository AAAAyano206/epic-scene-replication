#!/usr/bin/env python3
"""G2 v6: per-seed registration to *visible lower silhouette* of the seed's own G1 base output.

Inputs: decoded G1 base-s{1,2,3}.mp4 (for colour exclusions), roll_eval per-frame clock,
explicit analyst-traced silhouette anchor polylines at raw frames 40,44,48,51,54,56.
Outputs one [32256] float32 weight mask per seed (32 temporal x 24 y x 42 x token grid).
This is geometric/temporal registration, NOT thresholded encoder weights. It does not claim
that a visible support edge is a measured force/contact or that top beams deform.
"""
from pathlib import Path
import json, math, hashlib, cv2, numpy as np
ROOT=Path(__file__).resolve().parents[3]; R=ROOT/'research/2026-12-24-g53'; OUT=ROOT/'.runtime/g53/g2v6'; OUT.mkdir(parents=True,exist_ok=True)
# Analyst-traced lower visible car-outline tangency band in raw 1344x768 pixels.
# Points follow the bottom silhouette of the base output; tail lamp/white plate pixels protected by HSV below.
A={
1:{
40:[(730,480),(800,500),(864,525),(928,550),(992,575),(1040,595),(1090,610),(1120,600)],
44:[(760,485),(832,510),(900,530),(960,550),(1020,560),(1070,548),(1100,520)],
48:[(800,465),(832,500),(900,515),(960,525),(1030,535),(1100,535),(1180,510),(1240,480)],
51:[(840,480),(900,500),(960,520),(990,548),(1060,550),(1120,542),(1220,520),(1260,490)],
54:[(780,470),(840,500),(900,525),(960,540),(1020,550),(1080,556),(1160,555),(1230,545)],
56:[(800,470),(860,500),(920,525),(980,540),(1040,552),(1100,558),(1170,560),(1240,550)]},
2:{
40:[(760,490),(832,510),(900,540),(960,570),(1020,600),(1080,625),(1140,632),(1180,612)],
44:[(760,500),(832,525),(900,548),(960,568),(1020,585),(1080,592),(1110,585),(1160,560)],
48:[(760,490),(832,510),(900,525),(960,535),(1010,540),(1070,532),(1160,510),(1240,485)],
51:[(800,490),(860,510),(920,528),(980,545),(1040,545),(1120,540),(1220,530),(1270,510)],
54:[(800,470),(860,495),(920,520),(980,545),(1040,555),(1100,565),(1170,570),(1240,555)],
56:[(800,475),(860,500),(920,525),(960,535),(1020,548),(1100,560),(1180,560),(1240,550)]},
3:{
40:[(712,520),(760,530),(820,545),(880,565),(920,585),(980,600),(1060,604),(1120,610),(1180,600)],
44:[(700,478),(768,510),(832,530),(900,550),(960,572),(1024,595),(1088,612),(1115,608),(1150,580)],
48:[(690,445),(760,495),(820,520),(880,535),(940,548),(1000,560),(1050,572),(1100,550),(1160,520),(1220,480)],
51:[(790,470),(850,495),(900,512),(960,532),(1000,545),(1050,548),(1120,528),(1180,495),(1240,460)],
54:[(800,480),(860,505),(920,525),(980,545),(1040,560),(1100,565),(1180,570),(1240,560)],
56:[(820,490),(880,520),(940,550),(1000,560),(1060,565),(1120,570),(1200,575),(1250,560)]}}
K=[40,44,48,51,54,56]
def resample(pts,N=160):
 p=np.asarray(pts,float); seg=np.linalg.norm(np.diff(p,axis=0),axis=1); cum=np.r_[0,np.cumsum(seg)]; q=np.linspace(0,cum[-1],N)
 return np.c_[np.interp(q,cum,p[:,0]),np.interp(q,cum,p[:,1])]
def anchors(s,f,omit=None):
 ks=[k for k in K if k!=omit]
 if f<=ks[0]: return resample(A[s][ks[0]])
 if f>=ks[-1]: return resample(A[s][ks[-1]])
 lo=max(k for k in ks if k<f); hi=min(k for k in ks if k>f); a=resample(A[s][lo]); b=resample(A[s][hi]); return a*(1-(f-lo)/(hi-lo))+b*((f-lo)/(hi-lo))
def color_masks(frame):
 b,g,r=[frame[:,:,i].astype(float) for i in range(3)]; hsv=cv2.cvtColor(frame,cv2.COLOR_BGR2HSV); h,sat,v=[hsv[:,:,i].astype(float) for i in range(3)]
 red=(((r>105)&(r>g*1.45)&(r>b*1.30)) | ((sat>115)&(v>95)&((h<9)|(h>173))))
 white=((np.minimum(np.minimum(r,g),b)>120)&((np.maximum(np.maximum(r,g),b)-np.minimum(np.minimum(r,g),b))<42))
 return red,white
def build(s,omit=None):
 path=R/'takes'/f'g1-base-s{s}.mp4'; cap=cv2.VideoCapture(str(path)); frames=[]
 while True:
  ok,fr=cap.read()
  if not ok: break
  frames.append(fr)
 assert len(frames)>=107
 meta=json.loads((OUT.parent/'mask/physics_residual_meta.json').read_text()); tok={t['token']:t for t in meta['tokens']}
 W=np.zeros((32,24,42),np.float32); prohibit=np.zeros_like(W,dtype=bool)
 # only actual event window F39..55 = tokens 12..16. No weight in prefix/future outside.
 for t in range(12,17):
  fr0,fr1=int(tok[t]['frame_start']),int(tok[t]['frame_end'])
  for f in range(fr0,fr1+1):
   pts=anchors(s,f,omit); red,white=color_masks(frames[f]);
   # Cell-resolution registration: activate latent cells crossed by traced lower-silhouette pixels only.
   ex=(pts[:,0]//32).astype(int); ey=(pts[:,1]//32).astype(int); ok=(ex>=0)&(ex<42)&(ey>=0)&(ey<24); ex=ex[ok]; ey=ey[ok]
   # Count anchor hits per cell; keep a binary geometric gate (not encoder amplitude / not a threshold sweep).
   W[t,ey,ex]=np.maximum(W[t,ey,ex],1.0)
   # appearance protection is computed only for the cells on the annotated lower rim
   for ix,iy in set(zip(ex.tolist(),ey.tolist())):
    x0,x1=ix*32,(ix+1)*32; y0,y1=iy*32,(iy+1)*32
    rf=float(red[y0:y1,x0:x1].mean()); wf=float(white[y0:y1,x0:x1].mean())
    if rf>0.08 or wf>0.08: prohibit[t,iy,ix]=True
# exclusion only when color-protected pixels are in cells that otherwise got registered weight
 removed=int(((W>0)&prohibit).sum()); W[prohibit]=0
 info={'seed':s,'shape':[32,24,42],'tokens':[12,13,14,15,16],'frames':[39,55],'rows':int((W>0).sum()),'weight_sum':float(W.sum()),'weight_min_positive':float(W[W>0].min()),'weight_max':float(W.max()),'excluded_overlap_cells':removed,'hits_per_cell_binary':True,
  'per_token':{str(t):{'rows':int((W[t]>0).sum()),'sum':float(W[t].sum()),'y_min':int(np.where(W[t]>0)[0].min()),'y_max':int(np.where(W[t]>0)[0].max()),'x_min':int(np.where(W[t]>0)[1].min()),'x_max':int(np.where(W[t]>0)[1].max())} for t in range(12,17) if (W[t]>0).any()}}
 return W,info
if __name__=='__main__':
 allinfo={}; arrays={}
 for s in [1,2,3]:
  W,info=build(s); arrays[s]=W
  p=OUT/f'physics_residual_weight_g2_v6_registered_s{s}.npz'; np.savez_compressed(p,weights=W.reshape(-1)); info['weight_file_sha256']=hashlib.sha256(p.read_bytes()).hexdigest(); allinfo[str(s)]=info; print(s,info['rows'],round(info['weight_sum'],3),'excl',info['excluded_overlap_cells'],info['per_token'],info['weight_file_sha256'][:12])
 (OUT/'registered_mask_meta.json').write_text(json.dumps({'schema':'g53-g2-seed-registered-lower-silhouette-v6.0.0','note':'Analyst-traced visible lower silhouette anchor polylines, actual seed base output; not hidden render geometry or force measurement; not thresholded encoder weights; HSV-excluded red lamps and bright neutral plate/label cells.','anchors':A,'seeds':allinfo},indent=2))
