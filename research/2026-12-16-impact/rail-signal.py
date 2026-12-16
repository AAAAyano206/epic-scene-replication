"""Unproject a monocular signal still into a limited-baseline 3D Gaussian scene.
Depth is a learned estimate, camera displacement is virtual; no multi-view capture is implied.
"""
import argparse,os,sys,json,time,subprocess as sp,hashlib
from pathlib import Path
import numpy as np
import cv2
from functools import lru_cache
P=Path(__file__).resolve().parent;R=P.parents[1];D=P/'outputs';L=P/'logs';L.mkdir(exist_ok=True)
sys.path[:0]=[str(R/'skills/vehicle-splats'),str(R/'skills/splat-dlss')]
cv2.setNumThreads(1)
def hashfile(p):
 return hashlib.sha256(p.read_bytes()).hexdigest()
def estimate():
 import torch
 from transformers import AutoImageProcessor,AutoModelForDepthEstimation
 from PIL import Image
 torch.set_num_threads(2)
 m=R/'.runtime/splats/dav2'
 t=time.monotonic();a=Image.open(D/'rail-establish.png').convert('RGB')
 processor=AutoImageProcessor.from_pretrained(m,local_files_only=True,use_fast=False)
 model=AutoModelForDepthEstimation.from_pretrained(m,local_files_only=True).eval()
 v=processor(images=a,return_tensors='pt',size={'height':644,'width':644}).pixel_values
 with torch.inference_mode():
  y=model(v).predicted_depth
  disp=torch.nn.functional.interpolate(y[:,None],size=(a.height,a.width),mode='bicubic',align_corners=False)[0,0].numpy()
 raw=disp.astype('f')
 out=D/'disparity.npy';np.save(out,raw)
 (L/'estimation.json').write_text(json.dumps(dict(input=hashfile(D/'rail-establish.png'),weights=hashfile(m/'model.safetensors'),shape=raw.shape,output=hashfile(out),model='Depth Anything V2 Small',processor=644,elapsed=round(time.monotonic()-t,2)),indent=2))
 cv2.imwrite(str(P/'shots/depth-signal.jpg'),cv2.applyColorMap(cv2.normalize(raw,None,0,255,cv2.NORM_MINMAX,cv2.CV_8U),cv2.COLORMAP_INFERNO))
@lru_cache(None)
def signal():
 from field import K0
 image=cv2.imread(str(D/'rail-establish.png'))[:,:,::-1]
 raw=np.load(D/'disparity.npy')
 h,w=raw.shape; assert image.shape[:2]==(h,w)
 lo,hi=np.percentile(raw,(1,99));depth=1/(.03+.31*np.clip((raw-lo)/(hi-lo),0,1))
 f=w*.83
 y,x=np.mgrid[:h,:w].astype('f')
 v=np.zeros((w*h,14),'f')
 v[:,0]=((x+.5-w/2)*depth/f).ravel()
 v[:,1]=((y+.5-h/2)*depth/f).ravel()
 v[:,2]=depth.ravel()
 v[:,3]=.995;v[:,4:7]=v[:,2:3]/f*np.array([.48,.48,.085],'f')
 v[:,7]=1
 v[:,11:14]=((image.astype('f')/255.-.5)/K0).reshape(-1,3)
 return v,w,h
def render():
 from types import SimpleNamespace
 sys.modules['geometry']=SimpleNamespace(BREAKWATER_CUTS=[0],ARCADE_CUTS=[])
 import input as api
 from field import draw,color
 api.CUTS=[0];dest=Path('signal');dest.mkdir(exist_ok=True);api.write_manifest(dest,list(range(36)))
 v,w,h=signal();xyz=np.ascontiguousarray(v[:,:3]);stats=[]
 def camera(i):
  t=(i-17.5)/35.
  m=np.array([1,0,0,-.103*t,0,1,0,.009*t,0,0,1,-.25*t,w*.83,w*.83,w*.5,h*.5,.04,150.],'f')
  m[12:16]*=1280/w*1.101;m[14:16]=[640+6*t,360];return m
 # Pulse the actual lens splats in world space, keeping the hood, pole and road dark.
 from field import K0
 y,x=np.mgrid[:h,:w]
 radial=((x-374)/141)**2+((y-270)/143)**2
 rgb0=v[:,11:14].copy()*K0+.5
 weight=(np.clip((1-radial)*9,0,1).reshape(-1)*(rgb0[:,0]>1.38*rgb0[:,1]))[:,None]
 for i in range(36):
  power=.2+.8*(.5+.5*np.cos(2*np.pi*(i-2)/18.))**.40
  v[:,11:14]=(rgb0*(1-(1-power)*weight)-.5)/K0
  base=dest/f'{i:03d}';cam=camera(i)
  rgb,depth,mv,missing=api.temporal(v,xyz,cam,camera(max(0,i-1)),1280,720,api.jitter(i),i==0)
  rgba=np.ones((720,1280,4),'<f2');rgba[:,:,:3]=rgb;rgba.tofile(base.with_suffix('.rgba'))
  depth.astype('<f4').tofile(base.with_suffix('.depth'));mv.astype('<f2').tofile(base.with_suffix('.mv'))
  stats.append([i,len(v),missing,float(np.linalg.norm(mv,axis=2).max())])
  if i in (0,17,35):
   a=color(draw(v,1920,1080,api.scale(cam,1.5)))
   cv2.imwrite(str(base.with_suffix('.native.png')),np.uint8(np.clip(a[:,:,::-1]*255+.5,0,255)))
  if i%6==0:print(stats[-1],flush=True)
 (L/'signal-geometry.json').write_text(json.dumps(stats))
def finish():
 import imageio_ffmpeg
 proc=sp.Popen([imageio_ffmpeg.get_ffmpeg_exe(),'-hide_banner','-loglevel','error','-y','-f','rawvideo','-s','1920x1080','-pix_fmt','bgr24','-r','24','-i','-','-c:v','libx264','-crf','14','-threads','2','-preset','fast','-pix_fmt','yuv420p','-movflags','+faststart','signal.mp4'],stdin=sp.PIPE)
 psnr={}
 for i in range(36):
  p=Path('signal')/f'{i:03d}';v=np.fromfile(p.with_suffix('.out'),'<f2').reshape(1080,1920,4)
  assert np.isfinite(v).all()
  img=np.ascontiguousarray((v[:,:,2::-1].astype('f').clip(0,1)*255+.5).astype('uint8'))
  if i in (0,17,35):
   native=cv2.imread(str(p.with_suffix('.native.png')))
   psnr[i]=round(cv2.PSNR(img,native),3)
  proc.stdin.write(img.tobytes())
 proc.stdin.close();assert proc.wait()==0
 print(psnr);print(hashfile(Path('signal.mp4')))
if __name__=='__main__':{'estimate':estimate,'render':render,'finish':finish}[sys.argv[1]]()
