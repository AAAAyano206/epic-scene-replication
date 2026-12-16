"""Retain the entire roll at its photographed aspect; expand only the empty edges of the frame."""
from pathlib import Path
import cv2,subprocess as sp,numpy as np
w=Path(__file__).resolve().parent
cv2.setNumThreads(1)
src=w/'fragments/outputs/pin-fragments.mp4';dest=w/'outputs/roll-wide.mp4'
cap=cv2.VideoCapture(str(src),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1])
assert (int(cap.get(3)),int(cap.get(4)),int(cap.get(7)))==(1344,768,226)
# One static horizontal mapping. The central 1000 source pixels have no reprojection.
# Match the scope frame without scaling or dropping any of the tyre/road contact area.
width=1638;side=(width-1344)/2
y,x=np.mgrid[:768,:width].astype('f');x=x-side
stretch=(np.maximum(abs(x-671.5)-500,0)/(671.5+side-500))**2
xx=x-np.sign(x-671.5)*side*stretch
assert np.diff(xx[0]).min()>0 and np.max(np.abs(xx[:,320:1318]-x[:,320:1318]))<.001
p=sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1638x768','-r','24','-i','-','-an','-c:v','libx264','-pix_fmt','yuv420p','-crf','12','-preset','fast','-threads','2','-movflags','+faststart',str(dest)],stdin=sp.PIPE)
for i in range(226):
 ok,im=cap.read();assert ok
 wide=cv2.remap(im,xx,y,cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE)
 assert np.array_equal(wide[:,320:1318],im[:,173:1171])
 p.stdin.write(wide.tobytes())
cap.release();p.stdin.close();assert p.wait()==0
