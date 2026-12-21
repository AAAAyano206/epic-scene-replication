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
def main():
 table=rows();n=table[-1]['last'];a,b=frame('hit'),frame('lead');m=(b-a)*5
 info=json.loads((E/'render.json').read_text())
 assert info['world_sha256']==sha(REC/'solve/world.npz')
 digests=[];tiles=[];samples=[];mini=[];error=[]
 for i,img,key in decode(O/'impact-120.mp4',120,m):
  digests.append(key)
  if i%5==0:mini.append(cv.resize(img,(336,156),interpolation=3))
 assert len(set(digests))==m
 for i,img,key in decode(O/'slow.mp4',24,m):
  assert key==digests[i],i
  if i%max(1,m//20)==0 and len(samples)<20:samples.append(tile(img,f'{i} / {i/24:.2f}s'))
 grid(samples,'slow.jpg',4)
 shots={k:r['key'] for r in table for k in [r['start'],(r['start']+r['last'])//2,r['last']-1]}
 for i,img,key in decode(O/'emulsion.mp4',24,n):
  if a<=i<b:error.append(np.mean(cv.absdiff(mini[i-a],cv.resize(img,(336,156),interpolation=3))))
  if i in shots:tiles.append(tile(img,f'{i/24:.2f}s  {shots[i]}'))
 assert max(error)<3,max(error)
 for j in range(0,len(tiles),18):grid(tiles[j:j+18],f'proof-{1+j//18}.jpg',3)
 for _ in decode(O/'screen.mp4',24,n):pass
 side=[]
 assert json.loads((E/'side.json').read_text())['world_sha256']==info['world_sha256']
 for i,img,key in decode(O/'side.mp4',24,m):
  if i in [0,72,90,113,138,155,177,188,204,215,229,244,264,287,340,368,426,486,555,689]:side.append(tile(img,f'{i} / {i/24:.2f}s'))
 grid(side,'profile.jpg',4)
 files=list(dict.fromkeys([path(r)for r in table]+[REC/'outputs/recoil.mp4']+sorted(O.glob('*.mp4'))+sorted((D/'takes').glob('*.mp4'))))
 report=dict(decoded_equal=m,rate_120_frames=m,film_frames=n,full_to_master_max_mean_abs_error=float(max(error)),sources=[meta(z)for z in files])
 (E/'media.json').write_text(json.dumps(report,indent=1)+'\n')
if __name__=='__main__':main()
