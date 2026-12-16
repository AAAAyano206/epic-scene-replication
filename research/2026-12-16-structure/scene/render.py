"""Rasterize the solved surface at 768 x 432, then run NGX on the measured colour, motion and depth."""
from pathlib import Path
import sys,json,time,os,subprocess as sp
from types import SimpleNamespace
from concurrent.futures import ProcessPoolExecutor
import numpy as np,cv2
root=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(root/'skills/vehicle-splats'),str(root/'skills/splat-dlss')]
import world
sys.modules['geometry']=SimpleNamespace(BREAKWATER_CUTS=[0],ARCADE_CUTS=[])
import input as api
api.CUTS=[0,144]
cv2.setNumThreads(1)
d=Path('take');d.mkdir(exist_ok=True);w,h=768,432;ow,oh=1152,648
def write(i):
 t=time.monotonic()
 _,cam,W,H,v,old,p,reset=world.scene(i)
 assert W*h==H*w and reset==(i==0)
 c=api.scale(cam,w/W);pr=api.scale(p,w/W)
 rgb,z,m,missing=api.temporal(v,old,c,pr,w,h,api.jitter(i),reset)
 assert np.isfinite(m).all() and np.max(abs(m))<65504 and np.ptp(z)>1e-5
 f=d/f'{i:03d}';rgba=np.ones((h,w,4),'<f2');rgba[:,:,:3]=rgb
 rgba.tofile(f.with_suffix('.rgba'));z.astype('<f4').tofile(f.with_suffix('.depth'));m.astype('<f2').tofile(f.with_suffix('.mv'))
 api.to_png(f.with_suffix('.png'),rgb)
 f.with_suffix('.json').write_text(json.dumps(dict(frame=i,missing=missing,points=len(v),motion_max=float(np.linalg.norm(m,axis=2).max()),motion_pixels=int((np.linalg.norm(m,axis=2)>.05).sum()),depth=[float(z.min()),float(z.max())],**world._state(i))))
 return i,round(time.monotonic()-t,3)
def encode(n):
 import imageio_ffmpeg as ff
 def enc(name):
  return sp.Popen([ff.get_ffmpeg_exe(),'-v','error','-y','-f','rawvideo','-s',f'{ow}x{oh}','-r','24','-pix_fmt','bgr24','-i','-','-c:v','libx264','-crf','16','-preset','veryfast','-threads','2','-pix_fmt','yuv420p','-movflags','+faststart',name+'.mp4'],stdin=sp.PIPE)
 raw=enc('bilinear');clean=enc('dlss');rows=[]
 for i in range(n):
  f=d/f'{i:03d}';a=np.fromfile(f.with_suffix('.out'),'<f2').reshape(oh,ow,4)
  assert np.isfinite(a).all()
  out=(a[:,:,2::-1].astype('f').clip(0,1)*255+.5).astype('uint8')
  src=cv2.resize(cv2.imread(str(f.with_suffix('.png'))),(ow,oh),interpolation=cv2.INTER_LINEAR)
  raw.stdin.write(src.tobytes());clean.stdin.write(out.tobytes())
  rows.append(json.loads(f.with_suffix('.json').read_text()))
  if i in (0,2,6,10,14,18,23,35,47,71,95,143):cv2.imwrite('dlss-%03d.png'%i,out)
 for proc in raw,clean:proc.stdin.close();assert proc.wait()==0
 Path('frames.json').write_text(json.dumps(rows,indent=1))
if __name__=='__main__':
 n=int(os.environ.get('FRAMES',144))
 if sys.argv[1]=='paint':
  api.write_manifest(d,list(range(n)))
  with ProcessPoolExecutor(max_workers=3) as p:
   for i,t in p.map(write,range(n)):
    if i%6==0:print(i,t,flush=True)
 else:encode(n)
