"""Fit the full camera into 832x480 and append alignment controls outside the cut."""
from pathlib import Path
import subprocess as sp, cv2 as cv, numpy as np, sys, hashlib
cv.setNumThreads(1)
base=Path(__file__).resolve().parents[1]
out=Path(sys.argv[1]);out.mkdir(exist_ok=True,parents=True)
for hint in [sys.argv[2] if len(sys.argv)>2 else 'new']:
    assert hint in ('contact','new')
    origin=base/'structure'/'contact' if hint=='contact' else base/'structure'
    video=cv.VideoCapture(str(origin/'depth.mp4'))
    target=out/(hint+'.mp4')
    writer=sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','832x480','-r','30','-i','-','-an','-c:v','libx264','-threads','2','-preset','fast','-pix_fmt','yuv444p','-crf','5','-movflags','+faststart',str(target)],stdin=sp.PIPE)
    for i in range(129):
        if i<120:
            ok,img=video.read()
            assert ok and img.shape[:2]==(624,1344)
            frame=np.zeros((480,832,3),np.uint8)
            frame[47:433]=cv.resize(img,(832,386),interpolation=cv.INTER_NEAREST if hint=='seg' else cv.INTER_AREA)
        writer.stdin.write(frame.tobytes())
    assert not video.grab()
    writer.stdin.close();assert writer.wait()==0
    video.release()
    print(hint,hashlib.sha256(target.read_bytes()).hexdigest())
