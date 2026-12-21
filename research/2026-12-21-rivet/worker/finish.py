"""One-to-one per-exposure colour with a learned local residual and a separate 24 fps shutter print."""
from student import network,predict
import numpy as np,torch,sys,hashlib,time,json,subprocess as sp,cv2 as cv
from pathlib import Path
from torch.nn import functional as F
cv.setNumThreads(1)
torch.set_num_threads(1)
W,H=1344,624
def encoder(file,hz,crf):
 return sp.Popen(['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-s','1344x624','-pix_fmt','rgb24','-r',str(hz),'-i','-','-filter_threads','1','-vf','scale=out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-preset','fast','-threads','3','-crf',str(crf),'-bf','0','-g','120','-video_track_timescale','24000','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-movflags','+faststart',str(file)],stdin=sp.PIPE)
def rgb(x):
 return x.mul(255).round().clamp(0,255).byte().permute(0,2,3,1).contiguous().cpu().numpy()
def sha(file):
 with Path(file).open('rb') as fd:return hashlib.file_digest(fd,'sha256').hexdigest()
@torch.inference_mode()
def run(key):
 start=time.monotonic()
 log=json.loads(Path(f'logs/{key}.json').read_text())
 n=log['frames'];assert n%5==0 and log['fps']==120
 roll=key in ('impact','t-impact','v-impact')
 first=log['first']
 scene_start={int(x.split()[0])*5-first for x in Path('story/cuts.tsv').read_text().splitlines()[1:]}
 source=f'outputs/{key}.mp4';assert sha(source)==log['sha256']
 model='worker/firm.npz';params=np.load(model);net=network();net.load_state_dict({k:torch.from_numpy(params[k])for k in params.files});net.eval()
 x=torch.linspace(-1,1,W,device='cuda');y=torch.linspace(-1,1,H,device='cuda')
 vignette=1.-.096*(x[None,None,None,:]**2+.53*y[None,None,:,None]**2)**1.35
 proc=sp.Popen(['ffmpeg','-nostdin','-v','error','-threads','2','-i',source,'-filter_threads','1','-threads','1','-pix_fmt','rgb24','-f','rawvideo','-'],stdout=sp.PIPE)
 name=f'outputs/{key}-native.mp4';normal=f'outputs/{key}-base.mp4'
 a=encoder(name,120,15 if roll else 18);b=encoder(normal,24,15)
 photos=[];metrics=[];prev=None
 def read(k):
  raw=proc.stdout.read(H*W*3*k);assert len(raw)==H*W*3*k
  return torch.from_numpy(np.frombuffer(raw,np.uint8).copy()).cuda().reshape(k,H,W,3).permute(0,3,1,2).float()/255
 nextframe=read(1)
 for i in range(0,n,10):
  count=min(10,n-i)
  batch=read(count if i+count<n else count-1)
  original=torch.cat([nextframe,batch])
  inp=original[:count]
  nextframe=original[-1:]
  earlier=torch.cat([prev if prev is not None else inp[:1],inp[:-1]])
  later=torch.cat([inp[1:],nextframe])
  prev=inp[-1:]
  for h in range(count):
   if i+h in scene_start:earlier[h]=inp[h]
   if i+h+1 in scene_start:later[h]=inp[h]
  # Residual inference uses local differences. No previous frame RGB is added to the master.
  residual=predict(net,*[F.avg_pool2d(t,2) for t in (earlier,inp,later)])
  residual=F.interpolate(residual,size=(H,W),mode='bilinear',align_corners=False)
  fine=inp-F.avg_pool2d(inp,5,1,2,count_include_pad=False)
  stable=inp+residual*.68+fine*.045
  # Modest bloom only for practical lights and high specular values.
  pale=F.avg_pool2d((stable-.72).clamp(0,.26),8)
  bloom=F.interpolate(F.avg_pool2d(pale,5,1,2,count_include_pad=False),size=(H,W),mode='bilinear',align_corners=False)
  scene=(stable+bloom*.205)*vignette
  # Smooth print shoulder. Avoid hard clipping on the road and sky.
  scene=.012+scene*(1.046-.09*scene)
  scene=torch.lerp(scene.mean(1,keepdim=True),scene,.914)
  pixels=rgb(scene)
  a.stdin.write(pixels.tobytes())
  # Exposure samples at opening, centre and closing. Limit bright edge doubling.
  film=scene[::5]
  if not roll:
   m=scene[1::5];l=scene[2::5];span=(l-film).abs().amax(1,keepdim=True)
   w=.22*torch.exp(-6.4*span)
   film=m+w*(film+l-2*m)
  small=rgb(film)
  b.stdin.write(small.tobytes())
  if i%120==0:
   photos.append(cv.resize(small[0][:,:,::-1],(288,134),interpolation=3))
   metrics.append([i,float(residual.abs().mean()),float((scene-inp).abs().mean())])
  if i%1200==0:print(key,i,round(time.monotonic()-start,1),flush=True)
 for flow in (a,b):flow.stdin.close();assert flow.wait()==0
 assert proc.wait()==0
 while len(photos)%5:photos.append(photos[0]*0)
 cv.imwrite(f'logs/{key}-print.jpg',np.vstack([np.hstack(photos[j:j+5])for j in range(0,len(photos),5)]))
 log.update(model=sha(model),seconds=time.monotonic()-start,native_sha256=sha(name),film_sha256=sha(normal),metrics=metrics,device=torch.cuda.get_device_name())
 Path(f'logs/{key}-print.json').write_text(json.dumps(log,indent=1)+'\n')
 print(key,'done',log['seconds'],flush=True)
if __name__=='__main__':
 for key in sys.argv[1:]:run(key)
