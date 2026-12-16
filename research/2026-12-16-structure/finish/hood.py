"""Rebuild the two painted bands under a common, time-varying wet-hood reflection field."""
from pathlib import Path
import hashlib,json,cv2,numpy as np,subprocess as sp
cv2.setNumThreads(1)
w=Path(__file__).resolve().parents[1];d=w/'finish'
# Full frame coordinates. Rear and front limits of upper lid and its vertical lip.
keys={
 62:(392,453,371,350,417,416,432), 72:(383,447,370,342,411,416,432),
 82:(376,439,369,329,401,415,432),90:(368,433,367,317,390,415,433),
 97:(353,421,366,298,374,415,433),104:(339,409,366,274,352,416,433),
 110:(316,393,366,247,327,417,435),114:(298,376,366,215,304,418,437),
 117:(276,358,367,193,281,419,440),121:(238,333,367,153,249,421,444),
 126:(190,294,368,95,196,424,449)}
def smooth(v):
 v=np.clip(v,0,1);return v*v*(3-2*v)
def paint(frame,i):
 if not 62<=i<=126:return frame
 a,b,y1,c,e,y2,y3=[np.interp(i,list(keys),q) for q in zip(*keys.values())]
 roi=frame[340:459,:520].astype('f');y,x=np.mgrid[340:459,:520].astype('f')
 t=np.clip((y-y1)/(y2-y1),0,1);depth=1-(1-t)**1.48
 left=a+(c-a)*depth;right=b+(e-b)*depth;u=(x-left)/(right-left)
 upper=smooth((y-y1+1.4)/2.1)*(1-smooth((y-y2+1)/1.9))
 lower=smooth((y-y2-2.2)/2.5)*(1-smooth((y-y3+1.8)/2.8))
 zone=smooth((u+.22)/.12)*(1-smooth((u-1.09)/.13))*smooth((y-y1+3)/2.4)*(1-smooth((y-y3+1)/3.))
 blue=roi[:,:,0];lum=cv2.cvtColor(roi,cv2.COLOR_BGR2GRAY)
 base=roi.copy()
 # Suppress the old white imprint within the calibrated envelope. Keep the local dark lacquer.
 floor=np.float32([20.,9.,5.])+np.clip(lum[:,:,None],0,35)*np.float32([.69,.48,.23])
 erase=zone*smooth((blue-42)/55.)
 base+=erase[:,:,None]*(np.minimum(floor,roi)-roi)
 # Same sky field on both bands, plus attenuated fine variation from the photographed plate.
 high=lum-cv2.GaussianBlur(lum,(0,0),2.25)
 broad=cv2.GaussianBlur(np.clip(lum,0,150),(0,0),7)
 stripe=smooth((u+.005)/.028)*(1-smooth((u-.438)/.027))+smooth((u-.521)/.027)*(1-smooth((u-.971)/.03))
 # Glancing light changes as the vehicle yaws. Do not let highlights print a second logo.
 light=(112.-.8*(i-62))*(.88+.22*(1-depth)+.15*np.exp(-((t-.91)/.09)**2))
 light+=.17*broad+np.clip(high,-21,21)*.43
 light*=1-.17*np.exp(-((u-.26-.22*t-.003*(i-62))/.13)**2)
 front=(.88+.16*np.cos(np.pi*(y-y2)/(y3-y2)))
 lit=np.clip((upper+front*lower),0,1)
 pigment=light[:,:,None]*np.float32([1.18,1.,.81])
 layer=base+(pigment-base)*(stripe*lit)[:,:,None]
 # Recess and its small wet specular line follow the lip. Leave the two light units untouched.
 seam=np.exp(-((y-y2-1)/1.4)**2)*zone
 layer*=1-.54*seam[:,:,None]
 frame[340:459,:520]=np.uint8(np.clip(layer+.5,0,255))
 return frame
def run():
 src=w/'light/pair-relit.mp4';dst=d/'pair-final.mp4'
 cap=cv2.VideoCapture(str(src),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1])
 out=sp.Popen(['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x768','-r','24','-i','-','-i',src,'-map','0:v','-map','1:a?','-c:v','libx264','-crf','13','-threads','2','-preset','fast','-c:a','copy','-pix_fmt','yuv420p','-movflags','+faststart',dst],stdin=sp.PIPE)
 rows=[]
 for i in range(158):
  ok,b=cap.read();assert ok
  orig=b.copy();paint(b,i)
  assert np.array_equal(orig[459:],b[459:])
  out.stdin.write(b.tobytes())
  if i in (62,82,100,114,121,126):
   rows.append(np.hstack([r[315:491,:564] for r in [orig,b]]))
 assert not cap.read()[0];cap.release();out.stdin.close();assert out.wait()==0
 cv2.imwrite(str(d/'panels.jpg'),np.vstack(rows),[cv2.IMWRITE_JPEG_QUALITY,96])
 (d/'paint.json').write_text(json.dumps(dict(controls=keys,input=hashlib.sha256(src.read_bytes()).hexdigest(),output=hashlib.sha256(dst.read_bytes()).hexdigest(),count=158,first=62,last=126),indent=1))
if __name__=='__main__':run()
