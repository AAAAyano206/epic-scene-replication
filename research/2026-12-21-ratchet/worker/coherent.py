"""One exposure curve and the same camera throughout, including both endpoint images."""
from pathlib import Path
import cv2 as cv, numpy as np,sys,subprocess as sp
R=Path(__file__).resolve().parents[1]
p=Path(sys.argv[1])
cv.setNumThreads(1)
corrected=len(sys.argv)>2 and sys.argv[2]=='rigid'
mode='rigid' if corrected else 'coherent'
video=cv.VideoCapture(str(R/('rigid' if corrected else 'curb')/'locked.mp4'))
enc=sp.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pixel_format','bgr24','-s','1344x624','-r','24','-i','-','-c:v','libx264','-threads','3','-crf','12','-pix_fmt','yuv420p',str(p/(mode+'.mp4'))],stdin=sp.PIPE)
y,x=np.mgrid[-1:1:624j,-1:1:1344j].astype('f')
vignette=(1.-.12*(x*x+y*y))[:,:,None]
curve=np.interp(np.arange(256),[0,20,45,85,125,170,220,255],[5,13,31,62,104,166,222,241]).astype('f')
for i in range(96):
 ok,im=video.read();assert ok
 a=curve[im]
 # A soft shoulder and halation only from bright sources. No displacement of panels.
 sat=(a-a.mean(axis=2,keepdims=True))*.12
 glow=cv.GaussianBlur(np.maximum(a-160,0.),(0,0),6)
 grade=(a+sat+.18*glow)*vignette
 inshadow=np.clip(1.-grade.mean(axis=2,keepdims=True)/135.,0.,1.)
 grade+=inshadow*np.array([4.,1.,-2.])
 enc.stdin.write(np.clip(grade,0,255).astype('uint8').tobytes())
enc.stdin.close();assert enc.wait()==0
video.release()
for n,name in ([(0,'fixed'),(95,'settled')] if corrected else [(0,'aligned'),(95,'finish')]):
 sp.run(['ffmpeg','-loglevel','error','-y','-i',str(p/(mode+'.mp4')),'-vf',f"select='eq(n,{n})',pad=1344:768:0:72,fillborders=top=72:bottom=72:mode=smear",'-frames:v','1','-threads','1',str(p/(name+'.png'))],check=True)
