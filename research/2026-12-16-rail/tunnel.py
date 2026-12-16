"""Track the driver's profile and replace the impossible second road with a side wall.
Single specific take. Pixel positions are calibrated on cab-c at 1344x768 only.
"""
import cv2,numpy as np,subprocess as sp
from pathlib import Path
p=Path(__file__).resolve().parent; d=p/'outputs'
cv2.setNumThreads(1)
def shape(points):
 m=np.zeros((768,1344),np.uint8)
 cv2.fillPoly(m,[np.int32(points)],255)
 return m
# Profile, roof, sill and quarter window. Full fixed-camera take.
profile=np.float32([(580,181),(589,193),(598,210),(604,225),(609,246),(609,259),(604,270),(602,280),(604,294),(609,301),(617,311),(630,329),(635,339),(636,347),(632,353),(622,358),(617,360),(625,379),(623,385),(616,393),(615,398),(620,405),(619,411),(611,418),(608,427),(608,441),(605,445)])
roof=[(1047,463),(1078,453),(1002,210),(974,194),(945,183),(909,175),(866,170),(790,170),(670,176)]
other=np.maximum(shape([(1055,154),(1061,145),(1272,0),(1344,0),(1344,353),(1252,293)]),shape([(1041,236),(1187,331),(1151,363),(1100,441)]))
other=np.maximum(other,shape([(0,145),(115,181),(0,263)]))
other=np.maximum(other,shape([(280,256),(334,214),(312,301)]))
other=cv2.GaussianBlur(other,(0,0),2.2).astype('f')/255.
Y,X=np.mgrid[:768,:1344].astype('f')
rng=np.random.default_rng(1708)
texture=rng.normal(0,1,(230,1600)).astype('f')
texture=cv2.resize(cv2.GaussianBlur(texture,(0,0),5.,.8),(6400,768))
def side(t):
 # Perspective projection on a wall parallel to travel. Exposure integrates horizontal motion.
 z=(X-800.)/1050.
 u=(X-800.)/(1+.092*z) + t*186.
 v=(Y-339.)/(1+.092*z)
 q=(u+415.)%1520.-760.
 lamp=np.exp(-.5*(q/245.)**2)
 seams=1.-.14*np.exp(-((u%610.-305.)/38.)**2)
 value=seams*(.65+lamp*.62)*(.94-.16*np.tanh((v-5.)/34.))
 value+=.09*np.sin((u/530.)+2.6)+.04*np.sin(u/41.)
 value+=.22*np.exp(-((v+74.)/7)**2)-.29*np.exp(-((v-59.)/11.)**2)
 value-=.12*np.exp(-((v+22.)/3.)**2)
 value+=.62*np.exp(-.5*(q/151.)**2-.5*((v+121.)/11.)**2)
 value+=.7*np.exp(-.5*((q-320.)/55.)**2-.5*((v-16.)/10.)**2)
 value+=.25*cv2.remap(texture,u.astype('f'),Y,cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP)
 value=cv2.GaussianBlur(value,(0,0),10.,sigmaY=5.)
 return np.clip(value[:,:,None]*np.float32([47,88,144])+np.float32([8,5,2]),0,255)
def run():
 c=cv2.VideoCapture(str(d/'cab-c.mp4'),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1])
 out=d/'tunnel.mp4'
 proc=sp.Popen(['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x768','-r','24','-i','-','-c:v','libx264','-crf','13','-pix_fmt','yuv420p','-preset','fast','-threads','2','-movflags','+faststart',str(out)],stdin=sp.PIPE)
 snapshots=[]
 for i in range(158):
  ok,f=c.read();assert ok
  gray=cv2.cvtColor(f,cv2.COLOR_BGR2GRAY)
  if i==0:first=gray.copy()
  # Match original features to each frame directly so errors do not accumulate.
  pts,valid,err=cv2.calcOpticalFlowPyrLK(first,gray,profile,None,winSize=(17,17),maxLevel=2)
  shift=np.clip(pts-profile,-10.,10.);shift[(valid[:,0]==0)|(err[:,0]>15)]=0.
  edge=profile+shift;edge[:,0]-=0.45
  m=shape([*edge,*roof]);m=cv2.GaussianBlur(m,(0,0),1.15).astype('f')/255.
  win=np.maximum(m,other)
  # Side mirror, wheel gaps and front windshield need warm reflections, too.
  glass=(X>1100)&(Y<472)&(Y>.53*(X-1100)+306)&(f[:,:,0]>88)&(f[:,:,0]>f[:,:,2])
  win=np.maximum(win,cv2.GaussianBlur(glass.astype('f'),(0,0),1.1)*.88)
  wall=side(i);a=f.astype('f')
  # Preserve static fine droplets on the glass only, suppress large original lines.
  droplets=np.clip(a-cv2.GaussianBlur(a,(0,0),1.2),-9.,13.)
  wall+=droplets*.47
  pattern=(X-460.+i*186.)%1520.-760.
  incident=.79+.19*np.exp(-.5*(pattern/264.)**2)
  cabin=a*incident[:,:,None]*np.float32([.88,.98,1.09])
  result=wall*win[:,:,None]+cabin*(1.-win[:,:,None])
  img=np.uint8(np.clip(result+.5,0,255));proc.stdin.write(img.tobytes())
  if i in (0,42,76,118):snapshots.append(cv2.resize(img,(630,360),interpolation=cv2.INTER_AREA))
 c.release();proc.stdin.close();assert proc.wait()==0
 cv2.imwrite(str(p/'shots/tunnel.jpg'),np.vstack([np.hstack(snapshots[:2]),np.hstack(snapshots[2:])]))
if __name__=='__main__':run()
