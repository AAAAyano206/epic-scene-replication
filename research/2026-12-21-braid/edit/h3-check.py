"""Check source-to-delivery cadence, scene joins, soundtrack and collision replay."""
from audit import *
def send(f):return sp.check_output(['ffmpeg','-v','error','-nostdin','-i',f,'-map','0:a','-c:a','copy','-f','hash','-hash','sha256','-']).decode().strip()
def inspect_high():
 assert json.loads((E/'high.json').read_text())['world_sha256']==sha(REC/'solve/world.npz')
 images=[];keys=set()
 for i,img,key in decode(O/'high.mp4',24,690):
  keys.add(key)
  if i in [0,55,72,86,105,124,145,177,203,220,245,300,370,480,555,689]:images.append(tile(img,f'{i} / {i/24:.2f}s'))
 assert len(keys)==690
 grid(images,'high.jpg',4)
def check():
 a,b=frame('hit'),frame('lead');m=(b-a)*5;n=rows()[-1]['last']
 assert (a,b,m,n)==(753,891,690,1520)
 delivery=O/'chapter.mp4';master=O/'h3-120.mp4';replay=O/'h3-slow.mp4'
 keys=[];small=[];views={};frames=[0,70,85,125,145,175,205,265,400,550,685]
 for i,img,key in decode(master,120,m):
  keys.append(key)
  if i%5==0:small.append(cv.resize(img,(336,156),interpolation=3))
 assert len(set(keys))==m
 for i,img,key in decode(replay,24,m):assert key==keys[i]
 err=[];cuts=[];ind=[a-2,a-1,a,a+1,b-2,b-1,b,b+1]
 for i,img,key in decode(delivery,24,n):
  if i in ind:cuts.append(tile(img,f'{i} / {i/24:.3f}s'))
  if a<=i<b:
   err.append(float(cv.absdiff(small[i-a],cv.resize(img,(336,156),interpolation=3)).mean()))
   if (i-a)*5 in frames:views[(i-a)*5]=tile(img,f'H3 / {i/24:.3f}s')
 assert len(err)==138 and max(err)<3
 grid(cuts,'h3-cuts.jpg',4)
 for path,label in [('print-120','guide'),('raw-120','raw')]:
  cap=cv.VideoCapture(str(O/(path+'.mp4')),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
  for i in range(m):
   assert cap.grab()
   if i in frames:views[(label,i)]=tile(cap.retrieve()[1],f'{label} / {i}')
  cap.release()
 for j,subset in enumerate([frames[:6],frames[6:]]):
  grid([z for i in subset for z in (views['guide',i],views['raw',i],views[i])],f'h3-comparison-{j+1}.jpg',3)
 audio=send(delivery)
 assert audio==send(REC/'outputs/recoil.mp4')
 evidence=dict(film_frames=n,collision_start=a,collision_end_exclusive=b,matched_frames=len(err),max_mean_abs_error=max(err),distinct_exposures=len(set(keys)),slow_decoded_equal=m,audio_stream=audio,files=[meta(p)for p in [delivery,master,replay,O/'raw-120.mp4',O/'print-120.mp4',O/'high.mp4']])
 (E/'h3-media.json').write_text(json.dumps(evidence,indent=1)+'\n')
 print('matched',len(err),'max MAE',max(err))
if __name__=='__main__':
 inspect_high()
 if '--high' not in sys.argv:check()
