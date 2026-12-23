"""Display actual seed-independent control maps for the same main camera."""
import numpy as np,cv2 as cv,subprocess as sp
from pathlib import Path
cv.setNumThreads(1)
D=Path(__file__).resolve().parents[1]
v=cv.VideoCapture(str(D.parent/'2026-12-23-rebar/outputs/support.mp4'))
A,B=[np.load(D/'evidence'/(k+'.npz'))['damage'] for k in ['base','learned']]
p=sp.Popen(['ffmpeg','-nostdin','-loglevel','error','-y','-f','rawvideo','-pixel_format','bgr24','-video_size','1536x424','-framerate','24','-i','-','-an','-threads','3','-c:v','libx264','-preset','fast','-crf','16','-pix_fmt','yuv420p','-movflags','+faststart',str(D/'outputs/condition.mp4')],stdin=sp.PIPE)
for i in range(96):
    ok,f=v.read();assert ok
    out=np.full((424,1536,3),(30,22,15),np.uint8)
    for j,(name,field) in enumerate([('A   /   HANDCRAFTED',A),('B   /   LEARNED RISK',B)]):
        img=cv.resize(f,(768,356),interpolation=cv.INTER_AREA)
        q=cv.resize(field[i,24:-24],(768,356))
        c=cv.applyColorMap(q,cv.COLORMAP_TURBO)
        a=(q[...,None]/255)**.55*.68
        out[54:410,j*768:(j+1)*768]=img*(1-a)+a*c
        cv.putText(out,name,(18+j*768,36),cv.FONT_HERSHEY_DUPLEX,.8,(230,240,240),1,cv.LINE_AA)
        cv.putText(out,f'F{i:02d}   /   {i/24:.3f} s',(561+j*768,36),cv.FONT_HERSHEY_DUPLEX,.59,(193,202,203),1,cv.LINE_AA)
    p.stdin.write(out.tobytes())
p.stdin.close();assert p.wait()==0
sp.run(['ffmpeg','-nostdin','-loglevel','error','-y','-i',str(D/'outputs/condition.mp4'),'-vf','setpts=N/(6*TB)','-r','6','-c:v','libx264','-crf','15','-threads','2','-movflags','+faststart',str(D/'outputs/condition-slow.mp4')],check=True)
