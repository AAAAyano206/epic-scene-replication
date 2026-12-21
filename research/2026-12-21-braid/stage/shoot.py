"""Render sequential, independent 120 Hz exposures, with no temporal image filters."""
from project import *
import json,hashlib
E=D/'evidence';O=D/'outputs'
def smooth(u):
 a=np.clip(u,0.,1.);return a*a*(3-2*a)
def dolly(x,width):
 k=round(3*width);g=np.exp(-.5*(np.arange(-k,k+1)/width)**2);g/=g.sum()
 v=np.arange(k)[:,None]
 pad=np.concatenate([x[0]+(v-k)*(x[18]-x[0])/18,x,x[-1]+(v+1)*(x[-1]-x[-19])/18])
 return np.column_stack([np.convolve(col,g,'valid')for col in pad.T])
def setup():
 w=dict(np.load(REC/'solve/world.npz'));events=json.loads((REC/'solve/report.json').read_text())['events']
 from slack import recover
 check=recover(w)
 check.update(world_sha256=hashlib.sha256((REC/'solve/world.npz').read_bytes()).hexdigest(),
              cable_sha256=hashlib.sha256(w['rope_points'][:690].tobytes()).hexdigest())
 (E/'cables.json').write_text(json.dumps(check,indent=2)+'\n')
 p=w['pos'];r=w['rot'];f=np.arange(len(p))
 delta=np.gradient(p,axis=0)
 hit=events['vault_police_contact'];lift=events['police_lift']or hit+15
 w['wear']=smooth((f-(events['police_side']or hit+30))/16.)
 w['damage']=smooth((f-hit+1)/10)
 roll=np.sum(delta*r[:,:,:,1],axis=2)/[.394,.394,1.,.351]
 roll[lift:,3]=roll[lift,3]*np.exp(-(f[lift:]-lift)/149.)
 w['spin']=np.cumsum(roll,axis=0)
 w["events"]=debris.build(w,events)
 return w,events
def rail(w,e):
 p=w['pos'];f=np.arange(len(p));t=(f-e['vault_police_contact'])/120
 cop=dolly(p[:,3,:],31);vault=dolly(p[:,2,:],29)
 # Trailing dolly: stay level and let the impact move the car through frame.
 mix=(.43-.21*smooth((t+.45)/1.48))*(1.-smooth((t-.32)/1.42))
 anchor=cop*(1-mix[:,None])+vault*mix[:,None]
 anchor[:,2]=.96+.53*(1-smooth((t+.53)/1.91))
 close=smooth((t+.14)/4.6);early=1-smooth((t+.96)/2.)
 eye=anchor+np.column_stack((5.75+early*2.4+1.3*close,-10.3+3.58*close-2.24*early,1.48+4.53*early-1.04*close))
 eye[:,0]=12.55-np.logaddexp(0.,12.55-eye[:,0])
 w["camvel"]=np.gradient(eye,axis=0)*120
 return eye,anchor,30.5+close*10.8
def tonemap(im):
 # Local optical diffusion on the highlights only, before a mild print curve.
 mask=cv.resize(im,(336,156),interpolation=cv.INTER_AREA)
 light=cv.GaussianBlur(cv.subtract(mask,(152.,152.,152.,0.)),(15,15),4)
 im=cv.addWeighted(im,1.,cv.resize(light,(im.shape[1],im.shape[0])),.19,0)
 return cv.LUT(im,look)
look=np.stack([np.interp(np.arange(256),[0,16,47,98,155,204,255],y)for y in [[3,7,32,98,173,222,250],[3,6,33,98,174,223,251],[2,5,29,94,172,223,250]]],1).astype('uint8')[None]
def frames(scene,w,e,seq,cams):
 for i in seq:
  eye,aim,lens=[v[i]for v in cams]
  pic=scene.draw(w,i,(eye,aim,lens))
  yield tonemap(cv.resize(pic,(1344,624),interpolation=cv.INTER_AREA))
def preview(seq):
 w,e=setup();s=Scene(2016,936);s.has_bank=True;cam=rail(w,e)
 tiles=[]
 for i,im in zip(seq,frames(s,w,e,seq,cam)):
  cv.imwrite(str(Q/f'v{i}.jpg'),im,[cv.IMWRITE_JPEG_QUALITY,96])
  thumb=cv.resize(im,(392,182),interpolation=cv.INTER_AREA)
  cv.putText(thumb,str(i),(6,18),0,.55,(0,212,255),1,cv.LINE_AA)
  tiles.append(thumb)
 if len(tiles)%2:tiles.append(tiles[-1]*0)
 cv.imwrite(str(Q/'review.jpg'),np.vstack([np.hstack(tiles[i:i+2])for i in range(0,len(tiles),2)]))
def take():
 start=time.monotonic();w,e=setup();s=Scene(2016,936);s.has_bank=True;cam=rail(w,e)
 s.record=True;layers=[];cables=[]
 n=5*int(next(l.split('\t')[4] for l in (D/'edit/cuts.tsv').read_text().splitlines()if l.startswith('hit\t')))
 assert n>e['police_stopped']+60
 opts=['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r','120','-i','-','-filter_threads','1','-vf','scale=out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-threads','3','-preset','fast','-bf','0','-crf','15','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-video_track_timescale','24000','-metadata','comment=City of Helsinki Helsinki 3D+ 2017 CC BY 4.0. Reprojected Gaussians. https://creativecommons.org/licenses/by/4.0/', '-movflags','+faststart',O/'guide-120.mp4']
 with sp.Popen(opts,stdin=sp.PIPE)as proc:
  for i,im in enumerate(frames(s,w,e,range(n),cam)):
   proc.stdin.write(im.tobytes());layers.append(s.mask);cables.append(s.cable)
   if not i%100:print(i,n,round(time.monotonic()-start,2),flush=True)
  proc.stdin.close();assert proc.wait()==0
 np.save(Q/'rope.npy',np.stack(cables))
 np.save(Q/'masks.npy',np.stack(layers))
 sp.run(['ffmpeg','-nostdin','-v','error','-y','-i',O/'guide-120.mp4','-c:v','copy','-bsf:v','setts=pts=5*PTS:dts=5*DTS:duration=5*DURATION,h264_metadata=tick_rate=48/1','-video_track_timescale','24000','-movflags','+faststart',Q/'guide-slow.mp4'],check=True)
 np.savetxt(E/'camera.tsv',np.column_stack([np.arange(n),cam[0][:n],cam[1][:n],cam[2][:n]]),fmt=['%d']+['%.6f']*7,delimiter='\t',header='frame\tx\ty\tz\ttarget_x\ttarget_y\ttarget_z\tlens_mm')
 (E/'render.json').write_text(json.dumps(dict(backend=s.ctx.info['GL_RENDERER'],frames=n,seconds=round(time.monotonic()-start,2),hz=120,world_sha256=hashlib.sha256((REC/'solve/world.npz').read_bytes()).hexdigest()),indent=2)+'\n')
if __name__=='__main__':
 if len(sys.argv)>1:preview([int(s)for s in sys.argv[1:]])
 else:take()
