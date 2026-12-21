"""Decode the delivered films. Test actual timestamps, replay identity and shot correspondence."""
from picture import *
def meta(f):
 s=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=codec_type,duration,codec_name,nb_frames,avg_frame_rate,width,height,sample_rate,channels','-of','json',f]))['streams']
 return dict(file=f.relative_to(D.parent).as_posix(),sha256=sha(f),streams=s)
def decode(f,hz,count):
 frames=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v','-show_entries','frame=pts_time','-of','json',f]))['frames']
 stamps=np.array([float(row['pts_time'])for row in frames])
 assert len(stamps)==count and max(abs(stamps-np.arange(count)/hz))<.000002,(f,stamps[:3],len(stamps))
 cap=cv.VideoCapture(str(f),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
 assert abs(cap.get(5)-hz)<.001,(f,cap.get(5))
 seen=[];prev=None;identical=[]
 for i in range(count):
  ok,img=cap.read();assert ok
  code=hashlib.sha256(img).hexdigest();seen.append(code)
  if code==prev:identical.append(i)
  prev=code
  yield i,img,code
 assert not cap.read()[0];cap.release()
 print(f.name,count,'identical neighbors',identical[:7])
 assert not identical
def grid(tiles,name,cols):
 while len(tiles)%cols:tiles.append(tiles[-1]*0)
 mat=np.vstack([np.hstack(tiles[i:i+cols])for i in range(0,len(tiles),cols)])
 cv.imwrite(str(E/name),mat,[cv.IMWRITE_JPEG_QUALITY,93])
def tile(img,label):
 a=cv.resize(img,(344,160),interpolation=cv.INTER_AREA)
 for width,color in [(3,(7,7,7)),(1,(146,241,241))]:cv.putText(a,label,(7,19),0,.46,color,width,cv.LINE_AA)
 return a
