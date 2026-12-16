"""Same-time visual evidence for four continuity questions, kept independent of technical scoring."""
from pathlib import Path
import cv2,numpy as np,json,sys
cv2.setNumThreads(1)
here=Path(__file__).resolve().parent
edl=json.loads((here.parent.parent/'2026-12-15-blackbox/edit.json').read_text())
cap=cv2.VideoCapture(sys.argv[2],cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2]);assert cap.isOpened()
shots=[[13,14,21],[54,59,64],[94,95,96],[90,112,114],[47,115,118]]
canvas=np.zeros((len(shots)*208,3*394,3),np.uint8)
for i,group in enumerate(shots):
 for j,idx in enumerate(group):
    row=edl[idx-1];f=row['at']+row['frames']//2
    cap.set(1,f);ok,frame=cap.read();assert ok
    y=i*208;x=j*394
    label=f'V4 #{idx:03d}  t={f/24:.3f}s  f{f}'
    cv2.putText(canvas,label,(x+8,y+18),cv2.FONT_HERSHEY_SIMPLEX,.5,(180,236,243),1,cv2.LINE_AA)
    canvas[y+23:y+203,x+3:x+387]=cv2.resize(frame,(384,180),interpolation=cv2.INTER_AREA)
cap.release()
assert cv2.imwrite(str(here/(sys.argv[1]+'-cuts.jpg')),canvas,[1,95])
