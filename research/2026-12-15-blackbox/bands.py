"""Reproject the G63 team stripes on the rigid debris pass. Camera calibration from the original plate."""
import cv2, numpy as np, runpy, subprocess as sp
from pathlib import Path
root=Path(__file__).resolve().parent
m=runpy.run_path(str(root.parent/'2026-12-15-crossing/paint.py'))
layer=m['layer']
def paint(name,src,planes):
    out=root/'outputs/optics'/f'{name}.mp4'
    v=cv2.VideoCapture(str(src))
    p=sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x768','-r','24','-i','-','-an','-c:v','libx264','-threads','2','-crf','12','-preset','veryfast','-pix_fmt','yuv420p',out],stdin=sp.PIPE)
    for i in range(int(v.get(7))):
        ok,f=v.read();assert ok
        for plane,gain in planes: layer(f,plane,i,gain(i))
        p.stdin.write(f.tobytes())
    p.stdin.close();assert p.wait()==0
    v.release()
if __name__=='__main__':
    gain=lambda i:np.interp(i,[0,42,65,78,96,120,143],[.77,.74,.6,.15,.07,.02,0])
    paint('banded-roll',root/'outputs/impact/roll.mp4',[(m['hood47'],gain),(m['roof47'],lambda i:gain(i)*min(1,(i-12)/14))])
