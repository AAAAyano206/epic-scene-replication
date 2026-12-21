"""Record the discarded windshield, plate and rollover without including external reference material."""
from pathlib import Path
import numpy as np, cv2 as cv, subprocess as sp,json,hashlib
D=Path(__file__).resolve().parents[1];Q=D.parents[1]/'.runtime/rivet'
cv.setNumThreads(1)
def frame(path,i):
 c=cv.VideoCapture(str(path),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
 c.set(cv.CAP_PROP_POS_FRAMES,i);ok,image=c.read();c.release()
 assert ok
 return image
def grid(items,file,width):
 rows=[]
 for shots in items:
  a=[cv.resize(frame(p,i),(width,round(width*624/1344)),interpolation=cv.INTER_AREA)for p,i in shots]
  rows.append(np.hstack(a))
 cv.imwrite(str(D/'evidence'/file),np.vstack(rows),[cv.IMWRITE_JPEG_QUALITY,94])
def main():
 for name in ['control','probe','pilot']:
  path=D/'takes'/f'{name}.mp4'
  src=Q/'outputs'/path.name
  if not src.exists():src.write_bytes(path.read_bytes())
  assert hashlib.sha256(src.read_bytes()).hexdigest()==json.loads((D/'evidence'/(name+'.json')).read_text())['sha256']
  sp.run(['ffmpeg','-v','error','-y','-i',str(src),'-c','copy','-map_metadata','-1','-metadata','comment=Rivet. Discarded preproduction test.','-movflags','+faststart',str(path)],check=True)
 grid([[(D/'takes/control.mp4',k),(D/'outputs/physics-120.mp4',k),(D/'outputs/impact-120.mp4',k)]for k in (0,72,124,177,203,345,555,689)],'roll.jpg',456)
 pairs=[]
 for name,n in [('quay',927),('chase',258),('bends',244),('viaduct',205),('funnel',155)]:
  pairs.append([(Q/'outputs'/(prefix+name+'-base.mp4'),n) for prefix in ('','r-')])
 grid(pairs,'retakes.jpg',560)
 for prefix in ['','r-']:
  p=Q/'outputs'/(prefix+'chase-base.mp4')
  assert p.exists()
 sp.run(['ffmpeg','-nostdin','-v','error','-y','-ss','9.5','-i',str(Q/'outputs/chase-base.mp4'),'-ss','9.5','-i',str(Q/'outputs/r-chase-base.mp4'),'-t','2.8','-filter_complex','[0:v]scale=720:-2[a];[1:v]scale=720:-2[b];[a][b]hstack','-threads','2','-c:v','libx264','-crf','15','-movflags','+faststart',str(D/'takes/retake.mp4')],check=True)
if __name__=='__main__':main()
