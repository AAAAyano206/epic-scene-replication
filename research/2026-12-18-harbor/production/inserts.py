"""Material and performance tests. Keep actual source speed and full handles."""
from pathlib import Path
import cv2 as cv,numpy as np,subprocess as sp,json,hashlib
from rims import correct,H
cv.setNumThreads(1)
def test():
    d=H/'outputs'
    name='wheel-review'
    out=d/(name+'.mp4')
    f=cv.VideoCapture(str(H/'takes/h081.mp4'))
    proc=sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x1536','-r','24','-i','-','-i',str(H/'takes/h081.mp4'),'-map','0:v','-map','1:a?','-c:a','aac','-b:a','192k','-filter_threads','1','-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-threads','3','-preset','fast','-crf','15','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-movflags','faststart',str(out)],stdin=sp.PIPE)
    for j in range(107):
        ok,frame=f.read();assert ok
        revised=correct(frame.copy(),j)
        proc.stdin.write(np.vstack([frame,revised]).tobytes())
    f.release();proc.stdin.close();assert proc.wait()==0
    f=cv.VideoCapture(str(out));key=[]
    while True:
        ok,img=f.read()
        if not ok:break
        key.append(hashlib.sha256(img).hexdigest())
    assert len(key)==len(set(key))==107
    (H/'evidence/wheel-review.json').write_text(json.dumps(dict(decoded=len(key),unique=len(set(key)),sha256=hashlib.sha256(out.read_bytes()).hexdigest()),indent=2)+'\n')
if __name__=='__main__':test()
