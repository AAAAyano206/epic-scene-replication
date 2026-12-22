"""Build Prism virtual lighting and projection inputs. Run in the worker cwd."""
import numpy as np, cv2 as cv, hashlib, json, sys
from pathlib import Path
cv.setNumThreads(1)
def sha(p):
 with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def ramp(x):
 u=np.clip(x,0.,1.)
 return u*u*(3-2*u)
# Image-space silhouette landmarks on G10 motion, 448x208 proxy.
edges=np.array([
 [25,178,105,206,79,269,66,293,90,293,140,263,160,199,187,181,152],
 [31,150,146,179,76,230,64,293,66,281,104,255,157,175,182,152,174],
 [35,123,145,185,72,229,58,294,66,281,122,235,167,158,177,134,167],
 [38,112,147,175,85,222,60,291,67,287,122,251,157,139,174,113,167],
 [40,103,119,168,92,218,62,299,77,281,135,254,166,136,174,111,158],
 [42,91,114,176,96,226,65,295,83,282,144,247,172,105,171,91,152],
 [44,80,112,160,99,223,69,294,84,282,145,242,178,98,166,81,154],
 [48,83,105,139,90,218,66,290,83,282,141,227,175,94,163,83,148],
 [55,76,97,135,83,211,62,293,75,285,135,218,171,89,158,77,143],
 [63,65,94,139,77,212,59,302,77,287,132,210,169,80,151,63,141],
 [75,69,98,142,77,220,57,303,79,294,137,218,169,84,151,69,138],
 [89,80,95,149,75,236,54,314,72,298,136,229,169,92,156,80,142],
 [95,89,95,155,74,242,54,320,73,305,137,236,169,100,155,89,142]])
def interp(t,table):
 return np.array([np.interp(t,table[:,0],v) for v in table.T[1:]],'f')*3
def build(mode):
 level=['flat','depth','shell'].index(mode)+1
 base=np.memmap('clips/motion.rgb','u1','r',shape=(107,768,1344,3))
 p=Path('clips',mode+'.rgb')
 target=np.memmap(p,'u1','w+',shape=base.shape)
 target[:]=base
 a=np.load('panels.npz');xy=a['xy'];hist=np.load('history.npz')
 pose=np.load('hold-input.npz');road=np.genfromtxt('hold.csv',names=True,delimiter=',')
 # Work in RGB on the unpadded frame. The first and last conditioning images never change.
 Y,X=np.mgrid[0:624,0:1344].astype('f')
 stats=[]; previews=[]
 for t in range(25,95):
  k=5*t
  f=base[t,72:696].astype('f')
  matte=np.zeros(X.shape,np.uint8);poly=interp(t,edges).reshape(-1,2)
  cv.fillPoly(matte,[np.int32(poly)],255)
  m=cv.GaussianBlur(matte,(31,31),7).astype('f')/255
  mask=ramp((t-25)/5)*ramp((95-t)/9)
  # Broad chromaticity of facade at left and sky at right drives the practical bounce.
  L=np.mean(f[12:106,10:300],(0,1));R=np.mean(f[8:88,1150:1328],(0,1))
  warm=(L+10)/(L.mean()+10);sky=(R+10)/(R.mean()+10)
  u=poly[:,0].mean();v=poly[:,1].mean()
  # Two reflection cards: foreground receives street reflections, asphalt receives spill.
  lum=cv.cvtColor(f,cv.COLOR_RGB2GRAY)
  spec=ramp((lum-14)/72)*(1-ramp((lum-188)/56))
  def band(x):return np.exp(-.5*((x+.22*(Y-v)-u-195*np.sin((t-32)*.211))/99)**2)
  wash=band(X)
  delta=m[:,:,None]*((spec*wash)[:,:,None]*(36*sky)+(spec*(1-wash))[:,:,None]*(10*warm-21))
  # Relight existing glass and panels, avoiding saturated lamps.
  raw=f+delta
  if level>=2:
   # Differential pinhole projection of light cards only. No second RGB outline.
   fx=1120.; shift=.48*np.sin((t-28)*.151)
   depth=11.+3.8*np.clip((X-u)/540+.5,0,1)
   road_z=np.clip(fx*2.25/np.maximum(Y-146,20),4,65)
   near=band(X+fx*shift*(1/depth-1/42.))
   far=band(X+fx*shift*(1/road_z-1/42.))
   # Wet-road reflection plate from current frame, attenuated with distance.
   mirror=cv.remap(f,X,np.clip(2*(v+58)-Y,0,623),cv.INTER_LINEAR)
   mir=cv.GaussianBlur(mirror,(11,47),2.7,sigmaY=11)
   gain=ramp((Y-355)/160)*(1-m)*far*ramp((42-road_z)/35)
   raw+=((near-wash)*m*spec)[:,:,None]*(36*sky-10*warm+21)
   raw+=(mir-f)*(.33*gain[:,:,None])
  crush=float(hist['roof_history_m'][t]); lift=0.;cx=cy=None
  if level==3:
   # Project a body-local roof support strip through roll, using only post-contact
   # plastic history. Never animate old side damage from the roof channel.
   rot=pose['rotation'][k];pos=pose['position_m'][k]
   if crush>0:
    A=interp(t,np.array([[40,254,169],[42,237,173],[44,207,175],[48,174,172],[55,158,171],[63,151,167],[75,162,165],[89,182,168],[95,190,168]]))
    # Road contact from the 120 Hz mesh, relative to its own rigid centre.
    P=np.array([road[x][k] for x in ['contact_x_m','contact_y_m','contact_z_m']])
    if np.all(np.isfinite(P)):
     local=rot.T @ (P-pos)
     anchor=pos+rot @ np.array([0.,local[1],local[2]])
     A+=np.array([36.,-6.])*(P-anchor)[0]
    cx,cy=map(float,A)
    axis=rot @ np.array([0.,0.,crush])
    du=1120*(axis[0]+.24*axis[1])/11.6;dv=-1120*axis[2]/11.6
    lift=float(dv)
    # Project deformation into the roof rail, pin the road edge and preserve wheels.
    dx=X-cx;dy=Y-cy
    rail=np.exp(-.5*((dx/168)**2+((dy+53)/32)**2))*ramp(-dy/26)*m
    q=cv.remap(raw,X+float(du)*rail,Y+float(dv)*rail,cv.INTER_CUBIC,borderMode=cv.BORDER_REFLECT_101)
    shadow=np.exp(-.5*((dx/158)**2+((dy-4)/12)**2))*(1-ramp((lum-60)/90))
    raw=q*(1-.56*min(crush/.09,1.)*shadow[:,:,None])
   # Local co-moving old-door texture, retain live low frequency lighting.
   if 31<t<=38 and hist['freeze'][t,3]:
    def quad(i):
     line=xy[i,3].astype('f')
     return np.array([line[0],line[-1],xy[i,0,-1],xy[i,0,0]],'f')
    src=quad(31);dst=quad(t)
    if cv.isContourConvex(dst) and cv.contourArea(dst)>1800:
     H=cv.getPerspectiveTransform(src,dst)
     tex=base[31,72:696].astype('f')
     hp=lambda b:b-cv.GaussianBlur(b,(17,17),3.6)
     fixed=cv.warpPerspective(hp(tex),H,(1344,624))
     door=np.zeros_like(m);cv.fillConvexPoly(door,np.int32(dst),1)
     weight=cv.GaussianBlur(door,(17,17),3)*ramp((39-t)/2)
     raw+=.78*weight[:,:,None]*(fixed-hp(raw))
  rgb=np.clip(f+mask*(raw-f),0,255).round().astype('u1')
  target[t,72:696]=rgb
  diff=cv.absdiff(rgb,f.astype('u1'))
  stats.append([t,int(np.any(diff,axis=2).sum()),round(float(diff.mean()),4),round(crush,5),round(lift,3),cx,cy])
  if t in [33,38,42,47,63]:
   previews.append(cv.resize(np.hstack([x[130:600,130:1070] for x in [f.astype('u1'),rgb,cv.convertScaleAbs(diff,alpha=4)]]),(1140,190),interpolation=cv.INTER_AREA))
 target.flush()
 cv.imwrite(mode+'.jpg',np.vstack(previews)[:,:,::-1])
 Path(mode+'.json').write_text(json.dumps(dict(mode=mode,source=sha('clips/motion.rgb'),result=sha(p),columns=['frame','pixels','mae','crush_m','vertical_px','cx','cy'],stats=stats),indent=1)+'\n')
 print(mode,sha(p))
if __name__=='__main__':build(sys.argv[1])
