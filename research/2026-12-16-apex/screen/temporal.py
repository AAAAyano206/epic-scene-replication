"""Keep 632 independent projections and also expose 158 centered cinema frames at 24 Hz."""
from pathlib import Path
from collections import deque
import os,sys,cv2 as cv, numpy as np,subprocess as sp
cv.setNumThreads(1)
folder=Path(sys.argv[2])
def write(rate,name,crf):
    args=[os.environ.get('FFMPEG','ffmpeg'),'-loglevel','error','-y','-nostdin','-f','rawvideo','-s','1920x900','-pix_fmt','bgr24','-r',str(rate),'-i','-','-an','-pix_fmt','yuv420p','-c:v','libx264','-threads','3','-preset','veryfast','-crf',str(crf),'-movflags','+faststart',name]
    return sp.Popen(args,stdin=sp.PIPE)
def unpack():
    assert len((folder/'frames.txt').read_text().splitlines())==632
    for i in range(632):
        stem=folder/f'{i:03d}'
        g=cv.imread(str(stem)+'.aux.png',-1)
        assert g.shape==(600,1280,3) and g.dtype==np.uint16
        ((g[:,:,:2].astype('f')-32768)/64.).astype('<f2').tofile(stem.with_suffix('.mv'))
        (g[:,:,2].astype('f')/65535.).astype('<f4').tofile(stem.with_suffix('.depth'))
        rgba=np.ones((600,1280,4),'<f2')
        rgba[:,:,:3]=cv.imread(str(stem)+'.png')[:,:,::-1].astype('f')/255.
        rgba.tofile(stem.with_suffix('.rgba'))
def encode():
    past=deque(maxlen=3)
    with write(96,'highspeed.mp4',14) as hires,write(24,'expose.mp4',13) as pr:
        for i in range(632):
            rgba=np.fromfile(folder/f'{i:03d}.out','<f2').reshape(900,1920,4)
            assert np.isfinite(rgba).all()
            im=np.ascontiguousarray(np.clip(rgba[:,:,2::-1].astype('f')*255+.5,0,255).astype('uint8'))
            if i==0:past.append(im)
            past.append(im)
            hires.stdin.write(im.data)
            if i%4==1:
                # Integrate three exposure taps in approximate linear light.
                lin=sum(np.square(p.astype('f'))*w for p,w in zip(past,(.22,.56,.22)))
                frame=np.sqrt(lin).round().astype('uint8')
                pr.stdin.write(frame.data)
        for writer in (hires,pr):
            writer.stdin.close()
            assert writer.wait()==0
if __name__=='__main__':
    {'unpack':unpack,'encode':encode}[sys.argv[1]]()
