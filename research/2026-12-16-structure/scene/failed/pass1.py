"""Fit effective pillar shortening to a continuous H3 plate. No time retiming or optical flow."""
from pathlib import Path
import cv2,numpy as np, json,hashlib,subprocess as sp,sys
from fieldmap import read,base as w
cv2.setNumThreads(1);sol=read();here=Path(__file__).resolve().parent
marks=json.loads((here/'register.json').read_text())
def curve(records,i):
 t=[int(k) for k in records];a=np.array(list(records.values())).T
 return np.asarray([np.interp(i,t,q) for q in a],'f')
def pose(key,i):
 a=curve(marks[key],i).reshape(4,2)
 return a*3 if key=='glass' else a*2.5+[300,0]
def norm(v):return np.linalg.norm(v,axis=-1)
def damage():
 p=sol['p'].reshape(-1,6,3,2,3)
 h=norm(p[:,3:5,2]-p[:,3:5,0]).mean(1)
 s=norm(p[:,3:5,2,0]-p[:,3:5,2,1]).mean(1)
 # Camera-space projection uses the station heights, not the yaw of the spinning rig.
 return np.c_[np.maximum(0,h[0]-h),np.maximum(0,s[0]-s)]
shortening=damage()
def load_at(i):
 # Register side landing and peak roof load to the SAME two observed events in the H3 take.
 j=np.interp(i,[60,61,77,100,126,225],[0,.3,2.,9.,16.434,115.434])
 a=int(j);return j,shortening[a]+(j-a)*(shortening[a+1]-shortening[a])
def interpstep(x,left,right):
 v=np.clip((x-left)/(right-left),0.,1.);return v*v*(3-2*v)
def compress(im,i,short):
 a,b,c,d=pose('glass',i)
 u=(b-a)/norm(b-a);v=np.array([-u[1],u[0]],'f')
 if (c-b)@v<0:v=-v
 # Vehicle-to-film scale is calculated from the projected roof cross member, with conservative coupling.
 width=norm(b-a);scale=width/1.44
 g=np.stack([xx-a[0],yy-a[1]],axis=-1);x=(g@u)/width;y=(g@v)/width
 # kinematic constraints: the lower contact edge and distant road do not move.
 ramp=interpstep(y,-.025,.47)*(1-interpstep(y,.50,1.32))
 window=interpstep(x,-.29,.025)*(1-interpstep(x,.99,1.29))
 delta=np.minimum(short[:2],.82)
 shift=(delta[0]+(delta[1]-delta[0])*interpstep(x,0.,.94))*scale*.205
 m=shift*window*ramp
 l=window*interpstep(y,-.14,.05)*(1-interpstep(y,.38,.67))*min(float(short[2]),.22)*scale*.18*(.5-x)
 # Reverse sample on a small regular grid then bicubic resample once, without any temporal blending.
 mx=cv2.resize(m*v[0]+l*u[0],(1344,768),interpolation=cv2.INTER_CUBIC)
 my=cv2.resize(m*v[1]+l*u[1],(1344,768),interpolation=cv2.INTER_CUBIC)
 target=cv2.remap(im,fullx+mx,fully+my,cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE)
 return target,float(m.max())
yy,xx=np.mgrid[1.5:768:4,1.5:1344:4].astype('f');fully,fullx=np.mgrid[:768,:1344].astype('f')
def tray(im,i,panel):
 # The pale hallucinated mass between the front tyres changes size at contact.
 # Anchor a dark undertray there. Protect the wheel flanks and leave existing suspension detail at rest.
 if i<105 or i>148:return im
 quad=pose('tray',i).astype('f');h,k=panel.shape[:2]
 matrix=cv2.getPerspectiveTransform(np.array([[0,0],[k-1,0],[k-1,h-1],[0,h-1]],'f'),quad)
 layer=cv2.warpPerspective(panel,matrix,(1344,768),borderMode=cv2.BORDER_REPLICATE)
 mat=np.zeros((768,1344),'f');cv2.fillConvexPoly(mat,np.int32(quad),1)
 m=cv2.GaussianBlur(mat,(0,0),5)*interpstep(i,105,115)*(1-interpstep(i,136,148))
 # Preserve the sky outside the plate and dark foreground running gear.
 m*=interpstep(im[:,:,0].astype('f')-im[:,:,2],5,30)*(1-interpstep(im[:,:,2].astype('f'),142,184))
 m=m[:,:,None]*.89
 return np.uint8(np.clip(im*(1-m)+layer*m,0,255))
def main():
 path=w/'wall/held.mp4';out=w/'outputs/impact-held.mp4'
 assert path.is_file()
 panel=cv2.imread(str(here/'undertray.png'));assert panel is not None
 cap=cv2.VideoCapture(str(path),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1])
 assert cap.get(7)==226 and cap.get(5)==24
 enc=sp.Popen(['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x768','-r','24','-i','-','-c:v','libx264','-preset','fast','-crf','13','-threads','2','-pix_fmt','yuv420p','-movflags','+faststart',out],stdin=sp.PIPE)
 rows=[]
 for i in range(226):
  ok,im=cap.read();assert ok
  j,deflection=load_at(i);disp=0
  if i>=61:
   im,disp=compress(tray(im,i,panel),i,deflection)
  rows.append(dict(frame=i,solve_sample=round(j,4),shortening_m=deflection.tolist(),peak_projected_px=round(disp,3),failed=int((~sol['active'][int(j)]).sum())))
  enc.stdin.write(im.tobytes())
 assert not cap.read()[0];cap.release();enc.stdin.close();assert enc.wait()==0
 def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
 (w/'logs/impact.json').write_text(json.dumps(dict(source=sha(path),solver=sha(w/'solver/outputs/rollover.npz'),texture=sha(here/'undertray.png'),output=sha(out),frames=rows),indent=1))
if __name__=='__main__':main()
