"""Generate two new controls with an identical road shadow and heat model.
Only F adds a local post-buckling displacement around the window opening."""
import sys,cv2 as cv,numpy as np,subprocess as sp,shutil
from pathlib import Path
import condition,contact,bay,panel,grind
from support import D,C
def build(root):
    ev=root/'evidence';o=root/'outputs'
    ev.mkdir(parents=True,exist_ok=True);o.mkdir(parents=True,exist_ok=True)
    movie=cv.VideoCapture(str(C/'outputs/glide.mp4'));frames=[movie.read()[1] for i in range(96)];movie.release()
    changed=panel.prep(frames,.94,10)
    dest={}
    for n in ['heat','fold']:
        dest[n]=sp.Popen(['ffmpeg','-loglevel','error','-nostdin','-y','-f','rawvideo','-s','1344x624','-r','24','-pix_fmt','bgr24','-i','-','-an','-c:v','libx264','-preset','fast','-threads','2','-crf','13','-pix_fmt','yuv420p','-movflags','+faststart',str(o/(n+'-guide.mp4'))],stdin=sp.PIPE)
    for i,f in enumerate(frames):
        raw=grind.shadow(i,bay.apply(i,changed.get(i,f)))
        for n,proc in dest.items():
            pic=raw.copy()
            if i>=39:
                pic=contact.transfer(i,pic,1.)
                if n=='fold':pic=grind.bend(i,pic)
                pic,_=contact.sparks(i,pic,1.)
                pic=grind.scrape(i,pic)
            proc.stdin.write(pic.tobytes())
            if i==95:cv.imwrite(str(ev/(n+'-end.png')),cv.copyMakeBorder(pic,72,72,0,0,cv.BORDER_REPLICATE))
    condition.E=ev
    for name,proc in dest.items():
        proc.stdin.close();assert proc.wait()==0
        condition.fields(name,1.)
if __name__=='__main__':build(Path(sys.argv[1]) if len(sys.argv)>1 else D)
