"""Regenerate C/D controls together, changing only the door material gains."""
from pathlib import Path
import cv2 as cv,numpy as np,subprocess as sp,sys,shutil
import condition,contact,bay,panel
from support import C,D
def build(root):
    ev=root/'evidence';o=root/'outputs'
    ev.mkdir(parents=True,exist_ok=True);o.mkdir(parents=True,exist_ok=True)
    movie=cv.VideoCapture(str(C/'outputs/glide.mp4'));frames=[movie.read()[1] for i in range(96)];movie.release()
    changed=panel.prep(frames,.94,10)
    proc=sp.Popen(['ffmpeg','-loglevel','error','-nostdin','-y','-f','rawvideo','-s','1344x624','-r','24','-pix_fmt','bgr24','-i','-','-an','-c:v','libx264','-preset','fast','-threads','2','-crf','13','-pix_fmt','yuv420p','-movflags','+faststart',str(o/'panel-guide.mp4')],stdin=sp.PIPE)
    for i,f in enumerate(frames):
        pic=bay.apply(i,changed.get(i,f))
        if i>=39:pic,_=contact.sparks(i,contact.transfer(i,pic,1.),1.)
        proc.stdin.write(pic.tobytes())
    proc.stdin.close();assert proc.wait()==0
    cv.imwrite(str(ev/'panel-end.png'),cv.copyMakeBorder(pic,72,72,0,0,cv.BORDER_REPLICATE))
    shutil.copyfile(o/'panel-guide.mp4',o/'lock-guide.mp4')
    shutil.copyfile(ev/'panel-end.png',ev/'lock-end.png')
    condition.E=ev
    for name in ['panel','lock']:condition.fields(name,1.)
    # A single ablation in clean video latent prediction. Keep identical V heads.
    z=dict(np.load(ev/'lock.material.npz'))
    z['gain'][z['part']==3]*=1.85
    np.savez_compressed(ev/'lock.material.npz',**z)
if __name__=='__main__':build(Path(sys.argv[1]) if len(sys.argv)>1 else D)
