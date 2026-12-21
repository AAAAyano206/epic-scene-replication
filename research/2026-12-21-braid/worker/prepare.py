"""Make overlapping same-time axial guides. Indices are exposure indices, not 24 fps film frames."""
from pathlib import Path
import cv2 as cv,numpy as np,subprocess as sp,json,hashlib
cv.setNumThreads(1)
D=Path(__file__).resolve().parents[1];Q=D.parents[1]/'.runtime/braid'
C=Q/'clips'; C.mkdir(exist_ok=True)
maps=np.load(Q/'masks.npy',mmap_mode='r')
source=D/'outputs/guide-120.mp4'
ropes=np.load(Q/'rope.npy',mmap_mode='r')
assert len(ropes)==len(maps)==690
specs=[]
for k,(device,start) in enumerate(zip([2,3,3,2,3],[0,133,266,399,532])):
 name='pass'+str(k+1)
 seg=C/(name+'.mp4')
 sp.run(['ffmpeg','-v','error','-nostdin','-y','-threads','2','-ss',str(start/120),'-i',source,'-frames:v','158','-filter_threads','1','-fps_mode','passthrough','-c:v','libx264','-preset','veryfast','-crf','13','-threads','3',seg],check=True)
 cap=cv.VideoCapture(str(seg))
 assert int(cap.get(7))==158
 for i in [0,157]:
  cap.set(1,i);ok,im=cap.read();assert ok
  cv.imwrite(str(C/f'{name}-{i}.png'),cv.copyMakeBorder(im,72,72,0,0,cv.BORDER_REPLICATE))
 cap.release()
 conditions=[]
 for j,(identity,depth,contact) in enumerate([cv.split(a)for a in maps[start:start+158]]):
  edges=cv.morphologyEx(identity,cv.MORPH_GRADIENT,np.ones((3,3),np.uint8))>0
  obj=identity>0
  protect=.10*obj+.16*(identity==204)+.14*(1.-depth/255.)+.48*contact/255.
  protect=np.maximum(protect,.99*ropes[start+j].astype('f')/255.)
  previous=maps[max(0,start+j-1),:,:,0]
  change=cv.dilate((previous!=identity).astype('uint8'),np.ones((5,5),'uint8'))
  protect=np.maximum(protect,.94*change)
  protect=np.maximum(protect,.98*edges)
  protect=cv.GaussianBlur(protect.astype('f'),(5,5),.85)
  # Neighbouring windows share 25 exposures. Converge to the same physical
  # latents near each handover and retain a unique exposure per frame.
  guard=min(j if k else 99,157-j if k<4 else 99)
  protect=1.-(1.-protect)*np.clip((guard-12.)/15.,.0,1.)
  conditions.append(np.pad(np.rint(255*protect).astype('uint8'),((24,24),(0,0)),mode='edge'))
 np.savez_compressed(C/(name+'.npz'),condition=np.stack(conditions))
 spec=dict(name=name,clip=seg.name,map=name+'.npz',first=start,frames=158,anchor=.59,device=device,steps=6,seed=9652242+k,shift=3.8)
 (C/f'{device}.json').write_text(json.dumps(spec)+'\n')
 specs.append(spec)
 print(name,start,flush=True)
(D/'prompts/segments.json').write_text(json.dumps(specs,indent=2)+'\n')
