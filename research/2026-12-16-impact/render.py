"""Render a single continuous six-second 3DGS sequence. Feed real raster depth and motion into NGX."""
import json,os,sys,math,time,subprocess as sp,hashlib,importlib.util
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import cv2,numpy as np
B=Path(__file__).resolve().parent;ROOT=B.parents[1];S=ROOT/'skills/splat-dlss'
sys.path[:0]=[str(B/'geometry'),str(ROOT/'skills/vehicle-splats'),str(S)]
import impact_scene as scene
# input.py normally references the older dual-scene registry. Supply only the current take.
from types import SimpleNamespace
sys.modules['geometry']=SimpleNamespace(BREAKWATER_CUTS=[0],ARCADE_CUTS=[])
import input as api
api.CUTS=[0,144]
from field import color,draw
cv2.setNumThreads(1);out=Path('take');out.mkdir(exist_ok=True);ow,oh=1920,1080
def paint(i):
 t=time.monotonic()
 lab,cam,w,h,v,old,prior,cut=scene.scene(i)
 assert w*oh==ow*h and cut==(i==0)
 c=api.scale(cam,1280/w);p=api.scale(prior,1280/w)
 j=api.jitter(i);rgb,depth,motion,missing=api.temporal(v,old,c,p,1280,720,j,cut)
 assert np.isfinite(motion).all() and np.abs(motion).max()<65504 and np.ptp(depth)>1e-5, (i,depth.min(),depth.max(),np.abs(motion).max())
 key=out/f'{i:03}'
 rgba=np.ones((720,1280,4),'<f2');rgba[:,:,:3]=rgb;rgba.tofile(key.with_suffix('.rgba'))
 depth.astype('<f4').tofile(key.with_suffix('.depth'));motion.astype('<f2').tofile(key.with_suffix('.mv'))
 def save(name,v):
  assert cv2.imwrite(str(key.with_suffix('.'+name+'.png')),np.uint8(np.clip(v[:,:,::-1]*255+.5,0,255)),[cv2.IMWRITE_PNG_COMPRESSION,1])
 native=color(draw(v,ow,oh,api.scale(cam,ow/w)));save('native',native)
 plain=color(draw(v,1280,720,c));save('low',plain)
 if i in [0,36,52,61,65,69,75,85,110,143]:
  ss=color(draw(v,ow*2,oh*2,api.scale(cam,2*ow/w)))
  save('ref',cv2.resize(ss,(ow,oh),interpolation=cv2.INTER_AREA))
  cv2.imwrite(str(key.with_suffix('.flow.png')),cv2.applyColorMap(np.uint8(np.clip(np.linalg.norm(motion,axis=2)*4,0,255)),cv2.COLORMAP_INFERNO))
  cv2.imwrite(str(key.with_suffix('.depth.png')),cv2.applyColorMap(cv2.normalize(depth,None,0,255,cv2.NORM_MINMAX,cv2.CV_8U),cv2.COLORMAP_TURBO))
 data=dict(frame=i,xyz_count=len(v),missing=missing,depth_span=[float(depth.min()),float(depth.max())],motion_max=float(np.linalg.norm(motion,axis=2).max()),motion_nonzero=int(np.count_nonzero(np.linalg.norm(motion,axis=2)>.05)),seconds=round(time.monotonic()-t,3),positions=scene._state(i))
 key.with_suffix('.json').write_text(json.dumps(data,default=float))
 return (i,round(data['seconds'],2),missing)
def finish(n):
 import imageio_ffmpeg as ff
 def writer(path):
  return sp.Popen([ff.get_ffmpeg_exe(),'-hide_banner','-loglevel','error','-y','-f','rawvideo','-s','1920x1080','-pix_fmt','bgr24','-r','24','-i','-','-c:v','libx264','-crf','16','-threads','3','-preset','fast','-pix_fmt','yuv420p','-movflags','+faststart',path],stdin=sp.PIPE)
 encodes={name:writer(name+'.mp4') for name in ['native','dlss','lanczos']};stats=[]
 for i in range(n):
  key=out/f'{i:03}'
  read=lambda k:cv2.imread(str(key.with_suffix('.'+k+'.png')))
  rgb=np.fromfile(key.with_suffix('.out'),'<f2').reshape(oh,ow,4)
  assert np.isfinite(rgb).all()
  img={'dlss':np.ascontiguousarray((rgb[:,:,2::-1].astype('f').clip(0,1)*255+.5).astype('uint8')),'native':read('native'),'lanczos':cv2.resize(read('low'),(ow,oh),interpolation=cv2.INTER_LANCZOS4)}
  row=json.loads(key.with_suffix('.json').read_text());stats.append(row)
  for k,v in img.items():encodes[k].stdin.write(v.tobytes())
  if key.with_suffix('.ref.png').exists():
   ref=read('ref')
   row['psnr']={k:round(cv2.PSNR(a,ref),4) for k,a in img.items()}
   shot=np.hstack([cv2.resize(img[k],(544,306),interpolation=cv2.INTER_AREA) for k in ['native','lanczos','dlss']])
   cv2.imwrite(f'trio-{i:03}.jpg',shot,[cv2.IMWRITE_JPEG_QUALITY,95])
 for proc in encodes.values():proc.stdin.close();assert proc.wait()==0
 Path('frames.json').write_text(json.dumps(stats,indent=1))
 print({k:round(np.mean([r['psnr'][k] for r in stats if 'psnr' in r]),3) for k in encodes})
if __name__=='__main__':
 n=144
 if sys.argv[1]=='paint':
  a=time.monotonic();api.write_manifest(out,list(range(n)))
  with ProcessPoolExecutor(max_workers=5) as pool:
   for x in pool.map(paint,range(n),chunksize=4):
    if x[0]%12==0:print(x,flush=True)
  print('paint time',time.monotonic()-a)
 elif sys.argv[1]=='encode':finish(n)
