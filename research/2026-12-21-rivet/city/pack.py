"""Combine two measurements only for a distant, non-contact facade layer."""
from pathlib import Path
import cv2 as cv, numpy as np, subprocess as sp, hashlib,json
D=Path(__file__).resolve().parents[1]
Q=D.parents[1]/'.runtime/rivet'
cv.setNumThreads(1)
def half(x):
 return cv.resize(x,(672,312),interpolation=cv.INTER_AREA)
def run():
 f=Q/'assets/city.mp4'
 p=sp.Popen(['ffmpeg','-nostdin','-y','-loglevel','error','-f','rawvideo','-pix_fmt','bgr24','-s','672x624','-r','120','-i','-','-c:v','libx264','-crf','11','-threads','2','-preset','veryfast','-g','24','-bf','0','-pix_fmt','yuv420p',str(f)],stdin=sp.PIPE)
 gain=np.clip((.65-np.linspace(0,1,312)[:,None])/.16,0,1)
 rows=[]
 for i in range(690):
  def read(group,depth=False):
   a=cv.imread(str(Q/'city'/group/'frames'/(f'{i:04d}'+('.depth'if depth else '')+'.png')),-1)
   assert a.shape[:2]==(624,1344)
   return a
  photo=half(read('final'))[:,:,:3]
  gs=half(read('gaussian'))
  z=read('gaussian',True)
  valid=half(((z>470)&(z<65535)).astype('f'))
  w=cv.GaussianBlur(gs[:,:,3].astype('f')/255*valid,(17,17),4)
  weight=.23*w
  # Gaussian projection provides broad lighting. Photographs supply fine detail.
  soft=cv.GaussianBlur(gs[:,:,:3],(19,19),5)
  rgb=(photo*(1.-weight[:,:,None])+soft*weight[:,:,None]).clip(0,255).astype('uint8')
  mix=gain*(.51+.21*w)*min(1.,(i+1)/18.,(690-i)/18.)
  frame=np.vstack((rgb,cv.cvtColor(np.uint8(255*mix),cv.COLOR_GRAY2BGR)))
  p.stdin.write(frame.tobytes())
  rows.append((i,w.mean(),(weight*gain).mean(),mix.mean()))
 p.stdin.close();assert p.wait()==0
 np.savetxt(D/'evidence/plates.tsv',rows,fmt=['%d','%.6f','%.6f','%.6f'],delimiter='\t',header='frame\tdepth_supported_alpha\tgs_weight_before_wall_mask\tcombined_alpha_before_wall_mask')
 print(f.stat().st_size,hashlib.sha256(f.read_bytes()).hexdigest(),np.mean(rows,0))
if __name__=='__main__':run()
