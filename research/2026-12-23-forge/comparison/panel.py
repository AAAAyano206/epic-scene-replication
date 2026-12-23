"""Synchronize four single continuous shots by their real decoded timestamps."""
import cv2 as cv,numpy as np,subprocess as sp,sys
from pathlib import Path
cv.setNumThreads(1)
D=Path(__file__).resolve().parents[1];B=D.parent/'2026-12-23-rebar';O=D/'outputs'
def panel(name,items,fps=24):
    caps=[cv.VideoCapture(str(f))for f,title in items]
    w,h=840,390
    assert all(abs(c.get(7)/c.get(5)-4)<.01 for c in caps)
    rt=[c.get(5) for c in caps]; k=[-1]*4;images=[None]*4
    proc=sp.Popen(['ffmpeg','-v','error','-y','-nostdin','-f','rawvideo','-s',f'{2*w}x{2*(h+50)}','-r',str(fps),'-pix_fmt','bgr24','-i','-','-c:v','libx264','-crf','14','-preset','veryfast','-threads','3','-pix_fmt','yuv420p','-movflags','+faststart',str(O/(name+'.mp4'))],stdin=sp.PIPE)
    for t in range(4*fps):
        block=np.full(((h+50)*2,2*w,3),(30,21,14),'u1')
        for j,((_,title),cap) in enumerate(zip(items,caps)):
            target=min(int(cap.get(7))-1,int(t*rt[j]/fps+.5))
            while k[j]<target:
                ok,f=cap.read();assert ok
                images[j]=cv.resize(f,(w,h),interpolation=cv.INTER_AREA);k[j]+=1
            x=w*(j%2);y=(h+50)*(j//2)
            block[y+50:y+50+h,x:x+w]=images[j]
            cv.putText(block,title,(x+22,y+33),cv.FONT_HERSHEY_DUPLEX,.72,[(235,235,230),(206,225,113),(143,215,249),(244,194,170)][j],1,cv.LINE_AA)
            cv.putText(block,f'{t/fps:.3f}s  /  {int(rt[j])} fps',(x+w-224,y+33),cv.FONT_HERSHEY_DUPLEX,.59,(180,180,175),1,cv.LINE_AA)
        proc.stdin.write(block.tobytes())
    proc.stdin.close();assert proc.wait()==0
    sp.run(['ffmpeg','-loglevel','error','-y','-nostdin','-i',str(O/(name+'.mp4')),'-vf',f'setpts=N/({fps/4}*TB)','-r',str(fps/4),'-threads','3','-c:v','libx264','-preset','veryfast','-crf','14','-pix_fmt','yuv420p','-movflags','+faststart',str(O/(name+'-slow.mp4'))],check=True)
if __name__=='__main__':
    for seed in sys.argv[1:]:
        panel('paired-'+seed,[(O/(g+'-'+seed+'.mp4'),label) for g,label in [('base','A   /   HANDCRAFTED'),('learned','B   /   LEARNED GATE'),('pulse','C   /   RSI IMPULSE'),('joint','D   /   IMPULSE + MATERIAL')]])
