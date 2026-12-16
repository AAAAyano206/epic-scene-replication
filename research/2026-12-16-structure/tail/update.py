"""Apply localized corrections in the source-resolution pre-impact frames, deterministic from the V9.2 compositor."""
from pathlib import Path
import numpy as np,cv2,sys,json,hashlib,subprocess as sp
here=Path(__file__).resolve().parent;w=here.parent
sys.path.insert(0,str(w/'pass'))
import entry as stage
from entry import x,y,clip,smooth
def spoiler(i,m,f):
 # The far edge of the curved aerofoil used to carry pixels from the discarded black SUV.
 # Follow the real blade lower edge and retain the moving two-tone endplate below it.
 if i>24:return
 tip=[13,10,8,6,6,6,6,8,11,16,22,29,38,48,61,74,90,108,128,150,175,203,236,265,289][i]
 notch=[35,35,34,34,32,32,33,37,44,52,60,70,83,96,110,125,143,162,184,208,235,264,292,324,354][i]
 unit=1344/(1040/3)
 x0=tip*unit;xr=notch*unit;span=xr-x0
 top=np.interp(i,[0,7,12,18,21,24],[326,321,317,312,312,310])
 a=max(0,int(x0-50));b=min(1344,int(xr+span*.69))
 if a>=b:return
 region=np.s_[245:414,a:b]; xx=x[region];yy=y[region];u=(xx-x0)/span
 # The leading lip disappears behind the near C pillar.
 limit=top+np.interp(u,[-1.,0,.12,.36,.56,.7,.83,1,1.18],[18,9,4,6,11,25,37,43,54])
 # Rear glass edge progressively takes over at the mounting bracket.
 glass=394.-.44*(xx-xr)
 limit=np.minimum(limit,glass)
 if i>=22:limit-=4
 edge=np.interp(i,[0,12,18,22],[3,4.5,10,16])
 cutoff=smooth((yy-limit+edge)/(edge*2))
 m[region]*=cutoff
 if 12<=i<=21:
  roi=f[region]
  # Remove only yellow-white headlamp contamination within the aerofoil. Reconstruct from
  # the nearest clean blue endplate on the same row, matching the source exposure.
  high=smooth((roi[:,:,2]-112)/48)*smooth((roi[:,:,1]-122)/42)
  weight=high*smooth((yy-288)/16)*smooth((378-yy)/17)*smooth((1.05-u)/.15)
  if i==19:
   weight=np.maximum(weight,smooth((41-np.hypot(xx-600,yy-331))/14))
  tint=np.clip(1.-(yy-top)/75.,0.,1.)
  restore=np.float32([162,109,62])+tint[:,:,None]*np.float32([68,97,121])
  if i==19:
   # Match colour to the neighbouring blue blade along its small downward slope.
   rx=np.int32(np.clip(xx+55,0,1343));ry=np.int32(yy+5)
   restore=f[ry,rx].copy()
   weight=np.maximum(weight,smooth((656-xx)/28)*smooth((384-yy)/18))
  roi+=(restore-roi)*weight[:,:,None]
def contact(k,b,st):
 # The shadow lobes remain in the perspective of each wheel, and end before the wall.
 s=5.28/(st['projection_z_m']+.28);cx=st['centre_px'];cy=st['road_y_px']
 yx=np.s_[419:680,225:770];xx=x[yx];yy=y[yx];dx=(xx-cx)/s;dy=(yy-cy)/s
 weight=smooth((k-1)/6)
 matte=np.zeros_like(dx)
 for center in (-188,183):
  matte+=np.exp(-((dx-center)/48)**4-((dy-7)/10)**2)*.83
  matte+=np.exp(-((dx-center)/57)**2-((dy-31)/36)**2)*.34
 layer=b[yx].astype('f')
 # Restore the photographic scale of road grain in the area previously hidden by the vehicle.
 patch=stage.first[615:760,11:208].astype('f')
 diff=patch-cv2.GaussianBlur(patch,(0,0),1.35)
 grain=cv2.remap(diff,(xx+.18*yy)%196,(yy-.32*xx)%144,cv2.INTER_LINEAR)
 below=smooth((dy-3)/9)*smooth((xx-224)/63)*smooth((767-xx)/60)*smooth((670-yy)/64)
 layer+=grain*(below*weight*.66)[:,:,None]
 layer*=1-(weight*np.minimum(.94,matte)*smooth((dy+8)/5))[:,:,None]
 b[yx]=clip(layer)
def make():
 masks=np.load(w/'pass/roto.npz')['alpha'];cam=stage.grab(stage.fg);out=here/'entry.mp4'
 enc=sp.Popen(['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x768','-r','24','-i','-','-an','-c:v','libx264','-pix_fmt','yuv420p','-crf','12','-preset','fast','-threads','2','-movflags','+faststart',out],stdin=sp.PIPE)
 key=[]
 for i in range(46):
  b,state=stage.paint(46-i);contact(46-i,b,state);key.append(state)
  ok,f=cam.read();assert ok
  m=masks[i].astype('f')/255.
  blue=f.astype('f')*np.float32([.949,.943,.917])+np.float32([1.,1.,.7])
  spoiler(i,m,blue)
  shade=cv2.GaussianBlur(cv2.resize(m,(168,96)),(13,13),3)
  sh=smooth((y-513)/156)*cv2.resize(shade,(1344,768))
  if i<11:sh=np.maximum(sh,np.exp(-((y-689-5*i-.32*(x-99-9*i))/47)**2)*smooth((640-x)/380)*smooth((x+11-5*i)/62))
  dst=b.astype('f')*(1-.77*sh[:,:,None])
  enc.stdin.write(clip(dst+(blue-dst)*m[:,:,None]).tobytes())
 cam.release();enc.stdin.close();assert enc.wait()==0
 (here/'entry.json').write_text(json.dumps(dict(frames=key,inputs={f.name:stage.hashfile(f)for f in (stage.origin,stage.fg,w/'pass/roto.npz',w/'pass/entry.py',here/'update.py')},output=stage.hashfile(out)),indent=1)+'\n')
if __name__=='__main__':make()
