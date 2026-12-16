"""Extract conditioning frames from two prior, original takes in this round."""
import cv2
from pathlib import Path
d=Path(__file__).resolve().parent/'outputs'
for name,source,i in [('turn-out','fork',145),('fork-out','fork',119),('touch-out','push',145)]:
 c=cv2.VideoCapture(str(d/(source+'.mp4')),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1]); c.set(1,i);ok,im=c.read();assert ok
 assert cv2.imwrite(str(d/(name+'.png')),im);c.release()
