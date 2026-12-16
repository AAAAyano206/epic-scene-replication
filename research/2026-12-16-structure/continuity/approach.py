"""Project the front of the same pursuit vehicle in the preceding moving camera, from its actual collision take."""
from pathlib import Path
import numpy as np,cv2,json,hashlib,subprocess as sp
w=Path(__file__).resolve().parents[1];prev=w.parent/'2026-12-16-impact';root=w.parents[1]
cv2.setNumThreads(1)
rear=w.parent/'2026-12-15-redline/outputs/takes/40-rejoin.mp4'
front=prev/'outputs/pin.mp4'
def grab(p):
 c=cv2.VideoCapture(str(p),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1]);assert int(c.get(5))==24
 return c
def ease(t):return t*t*(3-2*t)
def ramp(x):return ease(np.clip(x,0.,1.))
def build():
 c=grab(front);_,a=c.read();c.release()
 assert a.shape==(768,1344,3)
 # Full-resolution front surface, bonnet, glass, pillars, mirrors, wheel silhouettes and undercut.
 outline=np.float32([[270,139],[282,134],[497,134],[515,163],[521,207],[535,205],[550,210],[551,226],[545,231],[519,231],[530,278],[542,289],[544,402],[530,421],[527,438],[518,444],[485,444],[478,434],[476,392],[328,394],[322,408],[293,408],[282,391],[259,393],[252,432],[244,442],[203,442],[193,433],[189,398],[185,328],[188,297],[201,278],[205,257],[215,248],[220,237],[241,237],[242,230],[220,230],[216,222],[218,210],[244,205],[245,218]])
 mask=np.zeros(a.shape[:2],np.uint8);cv2.fillPoly(mask,[np.int32(np.round(outline*4/3))],255)
 # Four stations on the measured front fascia; optical depth goes from bumper to windscreen.
 sy=np.array([134,217,247,320,392,444],'f')
 dz=np.array([1.54,1.12,.14,0,.07,.47],'f')
 # Metric scale, with source perspective removed station by station.
 fl=1020.;track=2.02;src_z=6.15;half=178.
 out=w/'outputs/approach.mp4'
 enc=sp.Popen(['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-s','1344x768','-r','24','-pix_fmt','bgr24','-i','-','-an','-c:v','libx264','-threads','2','-preset','fast','-crf','13','-pix_fmt','yuv420p','-movflags','+faststart',out],stdin=sp.PIPE)
 c=grab(rear);c.set(1,41);rows=[]
 rng=np.random.default_rng(9172);yy,xx=np.mgrid[197:630,398:909].astype('f')
 for j in range(66):
  ok,im=c.read();assert ok
  t=j/65;d=28.3-13.8*t;wid=fl*track/d
  x=np.interp(j,[0,16,30,49,65],[696,672,666,663,665])+2.1*np.sin(t*6)
  y=np.interp(j,[0,16,30,49,65],[385,382,380,377,375])+.69*(wid-57)+.67*np.sin(j*.59)
  # Perspective: maintain distinct longitudinal distances at the bumper, bonnet and cabin.
  py=y-(444-sy)*wid/(half*2)*(1+dz/src_z)/(1+dz/d)
  srcy=np.interp(yy,py,sy).astype('f')
  dep=np.interp(srcy,sy,dz).astype('f')
  srcx=(xx-x)*(half*2)/wid*(1+dep/d)/(1+dep/src_z)+362+dep*3.5*(t-.3)
  alpha=cv2.remap(mask,srcx*4/3,srcy*4/3,cv2.INTER_LINEAR).astype('f')/255.
  alpha[(yy<py[0])|(yy>py[-1])]=0
  # Preserve the original nearer flanks and mirrors if the rear car closes the projected gap.
  left=np.interp(j,[0,13,30,45,65],[630,609,587,584,594])
  right=np.interp(j,[0,13,30,45,65],[778,770,747,738,729])
  seam=ramp((xx-left)/5)*ramp((right-xx)/5)
  seam=np.maximum(seam,ramp((340-yy)/22))
  alpha*=seam
  alpha=cv2.GaussianBlur(alpha,(0,0),.81)
  car=cv2.remap(a,srcx*4/3,srcy*4/3,cv2.INTER_LINEAR).astype('f')
  haze=.32-.135*t
  car=car*(1-haze)+np.float32([181,167,151])*haze
  fringe=.23+.23*np.sin(j*.231)
  car+=np.exp(-((srcy-192)/40)**2)[:,:,None]*(4+fringe*9)
  car=cv2.GaussianBlur(car,(0,0),1.08-.30*t)
  roi=im[197:630,398:909].astype('f')
  # Drop the contact pool on the moving road. Preserve its surface texture and reflected light.
  sh=np.exp(-((xx-x)/(.59*wid))**4-((yy-y)/(.128*wid))**2)*seam
  # Carry broken tyre and lamp reflections into the live road with vertical sampling of the same exposure.
  ry=(444-(yy-y)/wid*305).astype('f')
  rx=srcx+2.6*np.sin(.2*yy+.9*j)
  echo=cv2.remap(a,rx*4/3,ry*4/3,cv2.INTER_LINEAR).astype('f')
  echo=cv2.GaussianBlur(echo,(0,0),3.4,8.)
  wet=ramp((yy-y)/6)*np.exp(-((yy-y)/(.56*wid))**2)*np.exp(-((xx-x)/(.52*wid))**6)*seam
  wet*=.65+.20*im[197:630,398:909,1].astype('f')/255.
  roi=roi*(1-wet[:,:,None])+echo*wet[:,:,None]
  roi*=1-(.49+.30*t)*sh[:,:,None]
  lampy=np.interp(279,sy,py)
  layer=roi*(1-alpha[:,:,None])+car*alpha[:,:,None]
  for side in [-1,1]:
   k=x+side*wid*.315
   r2=((xx-k)**2+(yy-lampy)**2)
   glare=np.exp(-r2/(.0036*wid**2))*107+np.exp(-r2/(.022*wid**2))*26
   pool=ramp((yy-y)/14)*np.exp(-((xx-k)/(.082*wid))**2-((yy-y)/(.95*wid))**2)
   layer+=((glare+pool*57)*seam)[:,:,None]*np.float32([.77,.91,1.])
  mist=ramp((yy-y+.17*wid)/(.15*wid))*np.exp(-((xx-x)/(.61*wid))**4-((yy-y)/(.18*wid))**2)*seam
  layer+=mist[:,:,None]*np.float32([12,11,10])*(.86+.14*np.sin(j*.37))
  layer+=rng.normal(0,1.8,alpha.shape)[:,:,None]*alpha[:,:,None]
  im[197:630,398:909]=np.uint8(np.clip(layer+.5,0,255))
  enc.stdin.write(im.tobytes());rows.append(dict(master=4536+j,source=j+41,asset='stripe',distance_m=round(d,4),projected_front_width_px=round(wid,2),ground=[round(x,2),round(y,2)]))
 c.release();enc.stdin.close();assert enc.wait()==0
 (w/'logs/approach.json').write_text(json.dumps(dict(inputs={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [rear,front]},camera_focal_px=fl,front_width_m=track,output_sha256=hashlib.sha256(out.read_bytes()).hexdigest(),frames=rows),indent=1))
if __name__=='__main__':build()
