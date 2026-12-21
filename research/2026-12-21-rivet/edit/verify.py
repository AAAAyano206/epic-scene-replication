"""Decode all five tracks, compare all native impact samples and timeline stamps."""
from build import *
import numpy as np, cv2 as cv
cv.setNumThreads(1)
def check(path,n,hz,audio=False):
 f=O/path
 r=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(f)]))
 v=r['streams'][0];assert int(v['nb_frames'])==n and abs(float(v['duration'])-n/hz)<1e-5,(path,v['duration'])
 assert (v['width'],v['height'])==(1344,624)
 assert v['avg_frame_rate']==str(hz)+'/1',(f,v['avg_frame_rate'])
 if audio:
  a=r['streams'][1]
  assert a['channels']==2 and a['sample_rate']=='48000' and abs(float(a['duration'])-300)<.001
 stamps=sp.check_output(['ffprobe','-v','error','-select_streams','v','-show_entries','packet=pts','-of','csv=p=0',str(f)])
 pts=np.fromstring(stamps.decode().strip(),dtype=np.int64,sep='\n')
 assert len(pts)==n and pts[0]==0 and np.all(np.diff(pts)==24000//hz), (path,np.unique(np.diff(pts)))
 # Hash unscaled decoded YUV frames, including full chroma planes.
 ff=['ffmpeg','-nostdin','-v','error','-xerror','-threads','3','-i',str(f),'-map','0:v:0','-fps_mode','passthrough','-c:v','rawvideo','-threads','1','-f','framehash','-hash','adler32','-']
 s=sp.check_output(ff).decode().splitlines()
 h=[row.split(',')[-1].strip() for row in s if not row.startswith('#')]
 assert len(h)==n
 dup=[i for i in range(1,n) if h[i]==h[i-1]]
 print(path,n,hz,len(dup),flush=True)
 return dict(file=path,sha256=sha(f),bytes=f.stat().st_size,frames=n,fps=hz,seconds=n/hz,audio=audio,adjacent_equal_candidates=dup,pts_step=24000//hz),h
def sheet(title='rivet.mp4',out=E):
 film=cv.VideoCapture(str(O/title),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
 cuts=np.loadtxt(D/'story/cuts.tsv',skiprows=1,usecols=[0,1],dtype=int)
 assert cuts.shape==(97,2) and (cuts[:-1,1]==cuts[1:,0]).all()
 marks=set((cuts.sum(1)//2).tolist());tiles=[]
 for j in range(7200):
  assert film.grab()
  if j in marks:
   a=cv.resize(film.retrieve()[1],(288,134),interpolation=3)
   cv.putText(a,f'{j//1440}:{(j//24)%60:02d}.{(j%24):02d}',(5,16),0,.41,(60,218,255),1,cv.LINE_AA)
   tiles.append(a)
 film.release()
 for j in range(0,len(tiles),25):
  rows=tiles[j:j+25]
  while len(rows)%5:rows.append(rows[-1]*0)
  cv.imwrite(str(out/f'coverage-{1+j//25}.jpg'),np.vstack([np.hstack(rows[k:k+5])for k in range(0,len(rows),5)]),[cv.IMWRITE_JPEG_QUALITY,92])
def audit():
 records=[];data={}
 for filename,n,hz in [('slow.mp4',690,24),('impact-120.mp4',690,120),('physics-120.mp4',690,120),('rivet.mp4',7200,24),('rivet-120.mp4',36000,120)]:
  x,h=check(filename,n,hz,n>=7200);records.append(x);data[filename]=h
 assert data['rivet-120.mp4'][32165:32855]==data['impact-120.mp4']==data['slow.mp4']
 (E/'delivery.json').write_text(json.dumps(dict(media=records,impact_equal_decoded=690,first_native=32165,hash='adler32 of decoded YUV'),indent=2)+'\n')
 sheet()
if __name__=='__main__':audit()
