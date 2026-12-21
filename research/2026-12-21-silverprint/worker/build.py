"""Create VAE conditions with a controlled photometry switch, no motion resampling."""
import numpy as np,cv2 as cv,sys,hashlib,json,subprocess as sp
from pathlib import Path
cv.setNumThreads(1)
d=Path(__file__).resolve().parents[1]
cache=Path(sys.argv[1])
cache.mkdir(exist_ok=True,parents=True)
ids=np.load(d.parent/'2026-12-21-fourway/evidence/ids.npz')['ids']
T=json.loads((d/'evidence/photometry.json').read_text())
def cut(file,n):
 im=cv.imread(str(d/'prompts'/file))
 h,w=im.shape[:2];a=[]
 for i in range(2):
  for j in range(n):
   raw=im[i*h//2+2:(i+1)*h//2-2,j*w//n+2:(j+1)*w//n-2]
   a.append(cv.resize(raw,(1344,624),interpolation=cv.INTER_LANCZOS4))
 return a
begin,end=cut('ends.png',1);keyframes=dict(zip((0,14,25,35,47,95),[begin,*cut('action.png',2),end]))
cv.imwrite(str(cache/'photo.png'),begin);cv.imwrite(str(cache/'end.png'),end)
def writer(name):
 return sp.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pixel_format','bgr24','-s','1344x624','-r','24','-i','-','-c:v','libx264','-threads','2','-crf','12','-pix_fmt','yuv420p',str(cache/(name+'.mp4'))],stdin=sp.PIPE)
def luma(im):return cv.cvtColor(im,cv.COLOR_BGR2GRAY)
def groups(rgb,i):
 h,w=rgb.shape[:2]; id=ids[i];v=luma(rgb)
 car=id==4;sky=(id==0)&(np.arange(h)[:,None]<130)
 return {'street':sky,'road':(id==0)&~sky,'metal':id==3,'dark':car&(v<69),'window':car&(v>=69)&(v<130),'white':car&(v>=130)}
def curves(path):
 stats={k:[] for k in T['regions']}
 cap=cv.VideoCapture(str(path))
 for i in range(96):
  ok,img=cap.read();assert ok
  if i%4:continue
  for k,m in groups(img,i).items():
   if m.sum()>256:stats[k].append(np.percentile(luma(img)[m],T['quantiles']))
 cap.release()
 return {k:np.median(v,axis=0) for k,v in stats.items()}
def apply(img,i,luts):
 v=luma(img)
 correction=np.zeros(img.shape,'f')
 for k,mask in groups(img,i).items():correction[mask]=luts[k][v[mask]]
 delta=cv.GaussianBlur(correction,(9,9),1.8)
 return np.uint8(np.clip(img+delta,0,255))
def transfer(v):
 luts={}
 for k,src in v.items():
  rule=T['regions'][k];target=np.array(rule['luma'])
  y=np.arange(256)
  # These are proxy regions, not a material reconstruction. Limit excursions,
  # protect the original highlight roll-off and keep the illumination temporally fixed.
  delta=np.interp(y,src,target-src).clip(-47,43)
  shift=np.array(rule['bgr_minus_y']).clip(-12,12)
  val=delta[:,None]+shift[None,:]
  luts[k]=(.64*val*np.clip(np.minimum(y,255-y)/29.,0.,1.)[:,None]).astype('f')
 return luts
path=d.parent/'2026-12-21-ratchet/rigid/locked.mp4' if len(sys.argv)<3 else Path(sys.argv[2])
source=curves(path);lut=transfer(source)
names=['plain','print'] if len(sys.argv)<4 else sys.argv[3:]
raw=cv.VideoCapture(str(path))
enc={n:writer(n) for n in names}
for i in range(96):
 ok,im=raw.read();assert ok
 graded=apply(im,i,lut)
 for key,output in enc.items():
  rgb=im if key=='plain' else graded
  # VAE guide only. Native frames at the six contacts carry the photographic references.
  anchor=min(keyframes,key=lambda f:abs(f-i))
  if abs(i-anchor)<=1 and key!='dense':rgb=keyframes[anchor]
  output.stdin.write(rgb.tobytes())
raw.release()
for e in enc.values():e.stdin.close();assert e.wait()==0
(cache/'inputs.json').write_text(json.dumps({k:hashlib.sha256((cache/(k+'.mp4')).read_bytes()).hexdigest() for k in names},indent=2))
