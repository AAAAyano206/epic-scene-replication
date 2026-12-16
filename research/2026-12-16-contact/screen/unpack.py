"""Decode packed geometric buffers in the renderer's scratch directory."""
from pathlib import Path
import cv2 as cv, numpy as np, sys, os,subprocess as sp
cv.setNumThreads(1)
folder=Path(sys.argv[2]); mode=sys.argv[1]
if mode=='input':
 assert len((folder/'frames.txt').read_text().splitlines())==158
 for i in range(158):
  stem=folder/f'{i:03d}'
  g=cv.imread(str(stem)+'.aux.png',-1);assert g.shape==(600,1280,3) and g.dtype==np.uint16
  ((g[:,:,:2].astype('f')-32768)/64.).astype('<f2').tofile(stem.with_suffix('.mv'))
  (g[:,:,2].astype('f')/65535.).astype('<f4').tofile(stem.with_suffix('.depth'))
  rgba=np.ones((600,1280,4),'<f2')
  rgba[:,:,:3]=cv.imread(str(stem)+'.png')[:,:,::-1].astype('f')/255.
  rgba.tofile(stem.with_suffix('.rgba'))
elif mode=='encode':
 args=[os.environ.get('FFMPEG','ffmpeg'),'-v','error','-nostdin','-y','-f','rawvideo','-s','1920x900','-pix_fmt','bgr24','-r','24','-i','-','-an','-c:v','libx264','-crf','13','-threads','3','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart',str(folder/'sampled.mp4')]
 with sp.Popen(args,stdin=sp.PIPE) as proc:
  for i in range(158):
   raw=np.fromfile(folder/f'{i:03d}.out','<f2').reshape(900,1920,4)
   assert np.isfinite(raw).all()
   f=np.clip(raw[:,:,2::-1].astype('f')*255+.5,0,255).astype('uint8')
   proc.stdin.write(f.tobytes())
  proc.stdin.close();assert not proc.wait()
